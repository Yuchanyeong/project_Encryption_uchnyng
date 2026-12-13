"""서비스 A: 전자제품 쇼핑몰 (http://localhost:5001)

교재(SSO) 데모의 쇼핑몰처럼 서비스 B 와는 완전히 독립된 서비스이고, 로그인만 Keycloak 으로 공유한다.

해결하는 문제
  ① 쇼핑몰 DB 가 유출되면 배송지 · 연락처가 그대로 노출된다
     → 배송 정보는 ECDH(6강 p.9–10) 공유키 + AES-256-GCM 으로 암호화. 열 수 있는 것은 주문자와 판매자(배송센터)뿐,
       쇼핑몰 DB 에는 암호문만 저장된다.
  ② 주문 금액 · 수량 조작, "그런 주문 안 했다" (부인)
     → 주문 조건 + 배송정보 암호문 지문에 ECDSA 서명 (6강 p.13–22). 조작하면 검증 실패.

인증: Keycloak SSO (client: service-a, ID 토큰 ES256)
실행: .venv/bin/python -m service_a.app
"""
from __future__ import annotations

import json
import pathlib
import threading
import time

from flask import abort, flash, redirect, render_template, request, session, url_for

from common import e2e, ecdsa, protocol
from common.ec import E23_1_1, SECP256K1, mul, point_hex
from common.jwt_inspect import verify_with_own_crypto
from common.oidc import jwks_uri, log_event, login_required
from common.webapp import create_base_app

APP_DIR = pathlib.Path(__file__).parent
C = SECP256K1

SERVICE = {
    "short": "Service A",
    "title": "전자제품 쇼핑몰",
    "color": "#2457d6",
    "soft": "#eaf0ff",
    "nav": [("/", "홈"), ("/shop", "상품"), ("/orders", "내 주문"), ("/seller", "판매자 화면"),
            ("/admin/db", "쇼핑몰 DB"), ("/wallet", "내 키"), ("/lecture", "수치 예제")],
    "other_url": "http://localhost:5002/",
    "other_label": "서비스 B (디지털 중고거래 안전결제)",
}

app = create_base_app(__name__, APP_DIR, service=SERVICE, client_id="service-a",
                      client_secret="service-a-secret", secret_key="service-a-dev-secret-key",
                      cookie_name="a_session")

PRODUCTS = [
    {"id": "laptop", "name": "울트라북 14", "icon": "💻", "price": 1290000},
    {"id": "earbuds", "name": "무선 이어폰 Pro", "icon": "🎧", "price": 239000},
    {"id": "monitor", "name": "27인치 4K 모니터", "icon": "🖥️", "price": 459000},
]
BY_ID = {p["id"]: p for p in PRODUCTS}

LOCK = threading.RLock()
KEYS: dict[str, tuple] = {}          # sub → (d, Q)   사용자 키 (실습용: 서버 메모리)
SELLER = {}                          # 판매자(배송센터) 키 (d_S, Q_S)
ORDERS: list[dict] = []              # 쇼핑몰 DB: 주문 조건 + 배송정보 암호문 + 서명 (평문 배송정보 없음)


def user_key(sub: str):
    with LOCK:
        if sub not in KEYS:
            KEYS[sub] = ecdsa.keygen(C)              # d ∈ [1, n-1], Q = dG
        return KEYS[sub]


def seller_key():
    with LOCK:
        if not SELLER:
            SELLER["d"], SELLER["Q"] = ecdsa.keygen(C)
        return SELLER["d"], SELLER["Q"]


# ---------------- 암호 처리 ----------------
def aad_of(o: dict) -> bytes:
    return protocol.order_aad(o["id"], o["sub"], o["product_id"], o["total"])


def signed_message(o: dict) -> bytes:
    return protocol.order_message(o["id"], o["sub"], o["product_id"], o["qty"], o["total"],
                                  o["nonce"], o["ct"], o["created_at"])


def verify_order(o: dict) -> dict:
    m = signed_message(o)
    res = ecdsa.verify(C, o["Q"], ecdsa.hash_to_int(C, m), o["r"], o["s"])
    res["m"] = m.decode()
    return res


def seller_decrypt(o: dict) -> dict:
    """판매자(배송센터) 쪽 복호화: S = d_S · Q_U."""
    d_S, _ = seller_key()
    return e2e.decrypt(C, d_S, o["Q"], o["nonce"], o["ct"], aad_of(o))


def won(n: int) -> str:
    return f"{n:,}원"


@app.template_global()
def hx(x, keep=12):
    s = format(x, "x") if isinstance(x, int) else str(x)
    return s if len(s) <= 2 * keep + 1 else f"{s[:keep]}…{s[-keep:]}"


@app.template_global()
def pt(P):
    return "O (무한원점)" if P is None else f"({P[0]}, {P[1]})"


@app.template_global()
def ph(P, keep=10):
    return "O (무한원점)" if P is None else f"(x={hx(P[0], keep)}, y={hx(P[1], keep)})"


app.jinja_env.globals["won"] = won


# ---------------- 화면 ----------------
@app.route("/")
@login_required
def index():
    jwt = verify_with_own_crypto(session["id_token"], jwks_uri())
    mine = [o for o in ORDERS if o["sub"] == session["user"]["sub"]]
    return render_template("index.html", jwt=jwt, n_all=len(ORDERS), n_mine=len(mine))


@app.route("/shop")
@login_required
def shop():
    return render_template("shop.html", products=PRODUCTS)


@app.route("/order/<pid>", methods=["GET", "POST"])
@login_required
def order(pid):
    prod = BY_ID.get(pid)
    if prod is None:
        abort(404)
    u = session["user"]
    if request.method == "POST":
        qty = max(1, min(5, int(request.form.get("qty", "1") or 1)))
        ship = {k: request.form.get(k, "").strip() for k in ("name", "phone", "address", "memo")}
        if not ship["name"] or not ship["address"]:
            flash("받는 사람과 주소를 입력하세요.", "bad")
            return redirect(url_for("order", pid=pid))
        d_U, Q_U = user_key(u["sub"])
        _, Q_S = seller_key()
        with LOCK:
            o = {"id": len(ORDERS) + 1, "sub": u["sub"], "buyer": u["preferred_username"],
                 "product_id": pid, "qty": qty, "total": prod["price"] * qty,
                 "created_at": int(time.time()), "Q": Q_U, "tampered": None}
            # ① ECDH + AES-GCM: S = d_U · Q_S → K → 배송정보 암호문 (평문은 저장하지 않음)
            enc = e2e.encrypt(C, d_U, Q_S, json.dumps(ship, ensure_ascii=False), aad_of(o))
            o.update({"nonce": enc["nonce"], "ct": enc["ct"], "orig_ct": enc["ct"], "orig_total": o["total"]})
            # ② ECDSA: 주문 조건 + SHA-256(암호문) 에 서명
            sig = ecdsa.sign(C, d_U, ecdsa.hash_to_int(C, signed_message(o)))
            o.update({"r": sig["r"], "s": sig["s"]})
            ORDERS.append(o)
        log_event("ORDER_SEALED", f"#{o['id']} {prod['name']} ×{qty} (배송정보 암호화 + 주문 서명)")
        flash(f"주문 #{o['id']} 완료. 배송 정보는 암호화되어 판매자만 열 수 있고, 주문서에는 서명이 붙었습니다.", "ok")
        return redirect(url_for("order_detail", oid=o["id"]))
    return render_template("order_form.html", p=prod, u=u)


@app.route("/orders")
@login_required
def my_orders():
    sub = session["user"]["sub"]
    rows = [(o, BY_ID[o["product_id"]], verify_order(o)["valid"])
            for o in reversed(ORDERS) if o["sub"] == sub]
    return render_template("orders.html", rows=rows)


def get_order(oid: int) -> dict:
    if not 1 <= oid <= len(ORDERS):
        abort(404)
    return ORDERS[oid - 1]


@app.route("/orders/<int:oid>")
@login_required
def order_detail(oid):
    o = get_order(oid)
    mine = o["sub"] == session["user"]["sub"]
    _, Q_S = seller_key()
    dec = seller_decrypt(o)
    ship = json.loads(dec["plaintext"]) if dec["ok"] else None
    user_side = None
    if mine:      # 주문자 쪽에서 계산한 공유점 S = d_U · Q_S (판매자 쪽 S 와 같은지 보여 주기 위함)
        d_U, _ = user_key(o["sub"])
        S_u = e2e.shared_point(C, d_U, Q_S)
        user_side = {"S": S_u, "key": e2e.kdf(C, S_u).hex()}
    return render_template("order.html", o=o, p=BY_ID[o["product_id"]], mine=mine, Q_S=Q_S,
                           v=verify_order(o), dec=dec, ship=ship, user_side=user_side,
                           ct_hash=e2e.ciphertext_hash(o["nonce"], o["ct"]), C=C)


@app.route("/orders/<int:oid>/tamper", methods=["POST"])
@login_required
def tamper(oid):
    """공격 시뮬레이션: DB 를 장악한 공격자가 배송정보 암호문 또는 금액을 바꾼다 (서명은 그대로)."""
    o = get_order(oid)
    what = request.form.get("what")
    with LOCK:
        o["ct"], o["total"] = o["orig_ct"], o["orig_total"]
        if what == "ct":
            b = bytearray(bytes.fromhex(o["ct"]))
            b[0] ^= 0x01
            o["ct"], o["tampered"] = b.hex(), "ct"
            msg = "배송정보 암호문의 첫 bit 를 뒤집었습니다 (배송지 바꿔치기 시도)."
        elif what == "total":
            o["total"], o["tampered"] = max(1000, o["orig_total"] // 10), "total"
            msg = f"주문 금액을 {won(o['orig_total'])} → {won(o['total'])} 으로 조작했습니다."
        else:
            o["tampered"] = None
            msg = "원래 상태로 복구했습니다."
    log_event("ORDER_TAMPER" if o["tampered"] else "ORDER_RESTORE", f"#{oid} {what}")
    flash(msg, "bad" if o["tampered"] else "ok")
    return redirect(url_for("order_detail", oid=oid))


@app.route("/seller")
@login_required
def seller_view():
    """판매자(배송센터) 화면: 개인키 d_S 로 배송 정보를 복호화해 송장을 만든다."""
    rows = []
    for o in reversed(ORDERS):
        dec = seller_decrypt(o)
        rows.append((o, BY_ID[o["product_id"]], dec, json.loads(dec["plaintext"]) if dec["ok"] else None,
                     verify_order(o)["valid"]))
    return render_template("seller.html", rows=rows)


@app.route("/admin/db")
@login_required
def admin_db():
    """쇼핑몰 운영자(또는 DB 를 훔친 공격자)가 보는 화면."""
    return render_template("admin.html", rows=list(reversed(ORDERS)), BY_ID=BY_ID)


@app.route("/wallet")
@login_required
def wallet():
    d, Q = user_key(session["user"]["sub"])
    return render_template("wallet.html", d=d, Q=Q, Q_hex=point_hex(C, Q), C=C, Q_S=seller_key()[1])


@app.route("/lecture")
@login_required
def lecture():
    """6강 수치 예제를 실제 코드로 다시 계산: ECDH(p.10) + ECDSA(p.17-21)."""
    T = E23_1_1
    multiples = [(i, mul(T, i, T.G)) for i in range(1, 8)]
    d, Q = ecdsa.keygen(T, d=4)
    sig = ecdsa.sign(T, d, e=101 % T.n, k=3)
    ver = ecdsa.verify(T, Q, 101 % T.n, sig["r"], sig["s"])
    nA, nB = 3, 5
    PA, PB = mul(T, nA, T.G), mul(T, nB, T.G)
    ecdh = {"nA": nA, "nB": nB, "PA": PA, "PB": PB, "KA": mul(T, nA, PB), "KB": mul(T, nB, PA)}
    return render_template("lecture.html", T=T, multiples=multiples, d=d, Q=Q, sig=sig, ver=ver, ecdh=ecdh)


if __name__ == "__main__":
    app.run(host="localhost", port=5001, debug=False, threaded=True)
