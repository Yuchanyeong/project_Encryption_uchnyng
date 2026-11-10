"""서비스 B: Adaptor Signature 공정 교환 마켓 (http://localhost:5002)

- 인증: Keycloak SSO (client: service-b, ID 토큰 RS256)
- 기능: 7강 Adaptor Signature 시나리오
    Buyer(Client Agent, 로그인 사용자)  ↔  Seller(Server Agent 🤖)  ↔  Escrow(Ideal System)
  "결과물을 받으면 돈이 나가고, 돈이 나가면 결과물을 받는다" (Atomicity, 7강 p.5)
실행: .venv/bin/python -m service_b.app
"""
from __future__ import annotations

import hashlib
import os
import pathlib
import threading
import time

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from flask import abort, flash, redirect, render_template, request, session, url_for

from common import adaptor, ecdsa
from common.ec import SECP256K1, mul, point_hex
from common.jwt_inspect import verify_with_own_crypto
from common.oidc import jwks_uri, log_event, login_required
from common.webapp import create_base_app

APP_DIR = pathlib.Path(__file__).parent
C = SECP256K1

SERVICE = {
    "short": "Service B",
    "title": "Adaptor Signature 공정 교환 마켓",
    "color": "#0f8a5f",
    "soft": "#e6f6ef",
    "nav": [("/", "홈"), ("/market", "마켓"), ("/orders", "내 주문"), ("/ledger", "Escrow 원장")],
    "other_url": "http://localhost:5001/",
    "other_label": "서비스 A (서명 게시판)",
}

app = create_base_app(__name__, APP_DIR, service=SERVICE, client_id="service-b",
                      client_secret="service-b-secret", secret_key="service-b-dev-secret-key",
                      cookie_name="b_session")

# Seller(Server Agent)가 파는 결과물. 해시(commitment)는 구매 전에 공개된다.
PRODUCTS = [
    {"id": 1, "name": "논문 초록 영문 번역", "price": 300, "icon": "🌐",
     "artifact": "Abstract: We implement single sign-on for two web services with Keycloak and verify "
                 "ECDSA and adaptor signatures from scratch on secp256k1."},
    {"id": 2, "name": "매출 데이터 분석 리포트", "price": 500, "icon": "📊",
     "artifact": "[리포트] 3분기 매출 12.4% 증가. 주요 요인: 신규 구독 +31%, 이탈률 4.2%→3.1%. "
                 "권장 조치: 연간 요금제 할인 확대."},
    {"id": 3, "name": "Python 코드 리뷰 결과", "price": 400, "icon": "🧑‍💻",
     "artifact": "[코드 리뷰] 1) secrets 대신 random 사용 → 교체 필요  2) 예외를 삼키는 except: pass 제거  "
                 "3) SQL 문자열 결합 → 파라미터 바인딩으로 변경."},
]
for p in PRODUCTS:
    p["commitment"] = hashlib.sha256(p["artifact"].encode()).hexdigest()

STEPS = [
    (1, "Escrow 예치", "Buyer", "7강 p.8"),
    (2, "Setup: Statement 교환", "Seller ↔ Buyer", "7강 p.16"),
    (3, "PreSign", "Buyer", "7강 p.9, p.17"),
    (4, "PreVerify + 암호화된 결과물 전달", "Seller", "7강 p.10, p.18"),
    (5, "Adapt + Escrow 에 서명 제출", "Seller", "7강 p.11, p.19"),
    (6, "서명 검증 · 지급 · s 공개", "Escrow", "7강 p.12"),
    (7, "Extract + 복호화", "Buyer", "7강 p.13–15, p.20"),
]

LOCK = threading.RLock()
WALLETS: dict[str, dict] = {}     # sub -> {d, Q, balance, name}
SELLER = {"name": "Seller Agent 🤖", "balance": 0}
ESCROW = {"locked": 0}
ORDERS: list[dict] = []
LEDGER: list[dict] = []           # Escrow(Ideal System) 공개 원장


def wallet(sub: str, name: str = "") -> dict:
    with LOCK:
        if sub not in WALLETS:
            d, Q = ecdsa.keygen(C)
            WALLETS[sub] = {"d": d, "Q": Q, "balance": 3000, "name": name}
        return WALLETS[sub]


def ledger(order_id: int, event: str, **data) -> None:
    LEDGER.append({"t": time.strftime("%H:%M:%S"), "order": order_id, "event": event, "data": data})


def aes_key_from_t(t: int) -> bytes:
    """t 로 결과물을 암호화할 대칭키: K_sym = SHA-256(t 의 32바이트 표현) → AES-256-GCM."""
    return hashlib.sha256(t.to_bytes(32, "big")).digest()


@app.template_global()
def hx(x, keep=10):
    if x is None:
        return "-"
    s = format(x, "x") if isinstance(x, int) else str(x)
    return s if len(s) <= 2 * keep + 1 else f"{s[:keep]}…{s[-keep:]}"


@app.template_global()
def ph(P, keep=10):
    return "O" if P is None else f"(x={hx(P[0], keep)}, y={hx(P[1], keep)})"


# ---------------- 화면 ----------------
@app.route("/")
@login_required
def index():
    u = session["user"]
    jwt = verify_with_own_crypto(session["id_token"], jwks_uri())
    w = wallet(u["sub"], u["preferred_username"])
    mine = [o for o in ORDERS if o["buyer_sub"] == u["sub"]]
    return render_template("index.html", jwt=jwt, w=w, n_orders=len(mine), steps=STEPS)


@app.route("/market")
@login_required
def market():
    u = session["user"]
    return render_template("market.html", products=PRODUCTS, w=wallet(u["sub"], u["preferred_username"]))


@app.route("/orders")
@login_required
def orders():
    sub = session["user"]["sub"]
    return render_template("orders.html", orders=[o for o in reversed(ORDERS) if o["buyer_sub"] == sub])


@app.route("/ledger")
@login_required
def ledger_view():
    return render_template("ledger.html", ledger=list(reversed(LEDGER)), seller=SELLER, escrow=ESCROW)


@app.route("/buy/<int:pid>", methods=["POST"])
@login_required
def buy(pid):
    u = session["user"]
    prod = next((p for p in PRODUCTS if p["id"] == pid), None)
    if prod is None:
        abort(404)
    w = wallet(u["sub"], u["preferred_username"])
    with LOCK:
        oid = len(ORDERS) + 1
        order = {"id": oid, "product": prod, "buyer_sub": u["sub"], "buyer": u["preferred_username"],
                 "mode": request.form.get("mode", "honest"), "step": 0, "status": "진행 중",
                 "created": time.strftime("%H:%M:%S"), "log": {}}
        ORDERS.append(order)
    log_event("ORDER_CREATED", f"#{oid} {prod['name']} ({order['mode']})")
    if request.form.get("auto"):
        while order["step"] < 7 and order["status"] == "진행 중":
            advance(order, w)
    return redirect(url_for("order_view", oid=oid))


def get_order(oid: int) -> dict:
    if not 1 <= oid <= len(ORDERS) or ORDERS[oid - 1]["buyer_sub"] != session["user"]["sub"]:
        abort(404)
    return ORDERS[oid - 1]


@app.route("/orders/<int:oid>")
@login_required
def order_view(oid):
    o = get_order(oid)
    return render_template("order.html", o=o, steps=STEPS, w=wallet(o["buyer_sub"]), C=C)


@app.route("/orders/<int:oid>/next", methods=["POST"])
@login_required
def order_next(oid):
    o = get_order(oid)
    if o["status"] == "진행 중" and o["step"] < 7:
        advance(o, wallet(o["buyer_sub"]))
    return redirect(url_for("order_view", oid=oid) + f"#step{o['step']}")


@app.route("/orders/<int:oid>/cheat", methods=["POST"])
@login_required
def order_cheat(oid):
    """공격 시뮬레이션: Seller 가 t 없이 pre-signature ŝ 를 그대로 Escrow 에 제출."""
    o = get_order(oid)
    L = o["log"]
    if "presign" not in L:
        abort(400)
    res = ecdsa.verify(C, o["Q"], L["e"], L["presign"]["r"], L["presign"]["s_hat"])
    ledger(oid, "REJECTED", who="Seller", s=hx(L["presign"]["s_hat"], 6), reason="ECDSA 검증 실패")
    L["cheat"] = res
    flash("Escrow 가 거부했습니다: pre-signature ŝ 는 유효한 ECDSA 서명이 아니므로 t 없이는 돈을 가져갈 수 없습니다.", "bad")
    return redirect(url_for("order_view", oid=oid) + "#cheat-result")


@app.route("/orders/<int:oid>/refund", methods=["POST"])
@login_required
def order_refund(oid):
    """타임아웃 환불: Escrow 정산 전이면 Buyer 에게 반환 (슬라이드 범위 밖, 데모용 단순화)."""
    o = get_order(oid)
    with LOCK:
        if 1 <= o["step"] < 6 and "환불" not in o["status"] and o["status"] != "잔액 부족":
            wallet(o["buyer_sub"])["balance"] += o["product"]["price"]
            ESCROW["locked"] -= o["product"]["price"]
            o["status"] = "환불됨"
            ledger(oid, "REFUND", amount=o["product"]["price"], to=o["buyer"])
            flash("Escrow 에 묶여 있던 금액을 환불했습니다.", "ok")
    return redirect(url_for("order_view", oid=oid))


# ---------------- 프로토콜 단계 ----------------
def advance(o: dict, w: dict) -> None:
    L, prod, step = o["log"], o["product"], o["step"] + 1
    with LOCK:
        if step == 1:   # Buyer → Escrow 예치
            if w["balance"] < prod["price"]:
                o["status"] = "잔액 부족"
                flash(f"잔액이 부족합니다 (잔액 {w['balance']} coin, 가격 {prod['price']} coin).", "bad")
                return
            w["balance"] -= prod["price"]
            ESCROW["locked"] += prod["price"]
            o["Q"] = w["Q"]
            # 서명할 메시지 m: "이 escrow 금액을 Seller 에게 지급하라" (7강의 거래 트랜잭션)
            o["m"] = f"escrow#{o['id']}|pay {prod['price']} coin|from {o['buyer']}|to seller-agent"
            ledger(o["id"], "DEPOSIT", amount=prod["price"], buyer=o["buyer"], m=o["m"])
            L["deposit"] = True

        elif step == 2:  # Seller: witness t, statement T = tG / Buyer: Q, m 전달
            t, T = adaptor.seller_setup(C)
            o["_t"] = t                                   # Seller 만 아는 비밀
            L["T"] = T
            L["e"] = ecdsa.hash_to_int(C, o["m"].encode())

        elif step == 3:  # Buyer PreSign: R = kT, r = x_R mod n, ŝ = k^-1(e + r d)
            ps = adaptor.presign(C, w["d"], L["e"], L["T"])
            if o["mode"] == "forged_R":                   # 악의적 Buyer: R 을 kT 가 아닌 점으로 바꿔치기
                fake = mul(C, ecdsa.rand_scalar(C), C.G)
                ps = dict(ps, R=fake, r=fake[0] % C.n)
            ps.pop("k")                                   # k 는 Buyer 의 비밀, 저장하지 않음
            L["presign"] = ps

        elif step == 4:  # Seller PreVerify → 통과하면 Enc_t(artifact) 전달
            pv = adaptor.preverify(C, o["Q"], L["e"], L["T"], L["presign"])
            L["preverify"] = pv
            if not pv["valid"]:
                # Seller 가 거래를 거부했으므로 Escrow 는 예치금을 Buyer 에게 돌려준다
                o["status"] = "Seller 거래 중단 (PreVerify 실패) · 예치금 환불"
                ledger(o["id"], "ABORT", reason="PreVerify 실패: Seller 는 결과물을 보내지 않음")
                w["balance"] += prod["price"]
                ESCROW["locked"] -= prod["price"]
                ledger(o["id"], "REFUND", amount=prod["price"], to=o["buyer"])
                o["step"] = step
                return
            nonce = os.urandom(12)
            ct = AESGCM(aes_key_from_t(o["_t"])).encrypt(nonce, prod["artifact"].encode(), None)
            L["cipher"] = {"nonce": nonce.hex(), "ct": ct.hex()}

        elif step == 5:  # Seller Adapt: s = ŝ t^-1 → (r, s, m) 를 Escrow 에 제출
            s = adaptor.adapt(C, L["presign"]["s_hat"], o["_t"])
            L["adapt"] = {"r": L["presign"]["r"], "s": s}
            ledger(o["id"], "SUBMIT", who="Seller", r=hx(L["presign"]["r"], 6), s=hx(s, 6))

        elif step == 6:  # Escrow: 일반 ECDSA 검증 → 통과하면 Seller 에게 지급, s 공개
            r, s = L["adapt"]["r"], L["adapt"]["s"]
            v = ecdsa.verify(C, o["Q"], L["e"], r, s)
            L["escrow_verify"] = v
            if not v["valid"]:
                o["status"] = "Escrow 거부"
                return
            ESCROW["locked"] -= prod["price"]
            SELLER["balance"] += prod["price"]
            ledger(o["id"], "PAID", amount=prod["price"], to="Seller Agent", r=hex(r), s=hex(s))

        elif step == 7:  # Buyer Extract: 원장에 공개된 s 로 t = ŝ s^-1, 복호화
            s_pub = int(next(x for x in reversed(LEDGER)
                             if x["order"] == o["id"] and x["event"] == "PAID")["data"]["s"], 16)
            t = adaptor.extract(C, L["presign"]["s_hat"], s_pub, L["T"])
            pt = AESGCM(aes_key_from_t(t)).decrypt(bytes.fromhex(L["cipher"]["nonce"]),
                                                   bytes.fromhex(L["cipher"]["ct"]), None).decode()
            L["extract"] = {"s_pub": s_pub, "t": t, "tG_eq_T": mul(C, t, C.G) == L["T"],
                            "plaintext": pt,
                            "commit_ok": hashlib.sha256(pt.encode()).hexdigest() == prod["commitment"]}
            o["status"] = "완료"
        o["step"] = step
    log_event("ADAPTOR_STEP", f"주문 #{o['id']} 단계 {step} ({STEPS[step - 1][1]})")


if __name__ == "__main__":
    app.run(host="localhost", port=5002, debug=False, threaded=True)
