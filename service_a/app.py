"""서비스 A: ECDSA 서명 게시판 (http://localhost:5001)

- 인증: Keycloak SSO (client: service-a, ID 토큰 ES256)
- 기능: 글을 쓰면 작성자의 secp256k1 키로 ECDSA 서명 (6강), 누구나 공개키로 검증, 변조 시 검증 실패
실행: .venv/bin/python -m service_a.app
"""
from __future__ import annotations

import json
import pathlib
import threading
import time

from flask import abort, flash, redirect, render_template, request, session, url_for

from common import ecdsa
from common.ec import E23_1_1, SECP256K1, mul, point_hex
from common.jwt_inspect import verify_with_own_crypto
from common.oidc import jwks_uri, log_event, login_required
from common.webapp import create_base_app

APP_DIR = pathlib.Path(__file__).parent
C = SECP256K1

SERVICE = {
    "short": "Service A",
    "title": "ECDSA 서명 게시판",
    "color": "#2457d6",
    "soft": "#eaf0ff",
    "nav": [("/", "홈"), ("/board", "서명 게시판"), ("/wallet", "내 서명 키"), ("/lecture", "교재 예제")],
    "other_url": "http://localhost:5002/",
    "other_label": "서비스 B (Adaptor 마켓)",
}

app = create_base_app(__name__, APP_DIR, service=SERVICE, client_id="service-a",
                      client_secret="service-a-secret", secret_key="service-a-dev-secret-key",
                      cookie_name="a_session")

# ---- 메모리 저장소 ----
LOCK = threading.RLock()
KEYS: dict[str, tuple[int, tuple[int, int]]] = {}   # sub -> (d, Q)
POSTS: list[dict] = []


def user_key(sub: str):
    with LOCK:
        if sub not in KEYS:
            KEYS[sub] = ecdsa.keygen(C)          # d ∈ [1, n-1], Q = dG
        return KEYS[sub]


def canonical_message(post: dict) -> bytes:
    """서명 대상 메시지 m: 글 번호·작성자·본문·작성 시각을 고정된 JSON 형식으로 직렬화."""
    return json.dumps({"id": post["id"], "author_sub": post["sub"], "content": post["content"],
                       "created_at": post["created_at"]},
                      ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def verify_post(post: dict) -> dict:
    m = canonical_message(post)
    e = ecdsa.hash_to_int(C, m)
    res = ecdsa.verify(C, post["Q"], e, post["r"], post["s"])
    res["m"] = m.decode()
    return res


@app.template_global()
def hx(x, keep=12):
    s = format(x, "x") if isinstance(x, int) else str(x)
    return s if len(s) <= 2 * keep + 1 else f"{s[:keep]}…{s[-keep:]}"


@app.template_global()
def pt(P):
    return "O (무한원점)" if P is None else f"({P[0]}, {P[1]})"


# ---- 화면 ----
@app.route("/")
@login_required
def index():
    jwt = verify_with_own_crypto(session["id_token"], jwks_uri())
    mine = [p for p in POSTS if p["sub"] == session["user"]["sub"]]
    return render_template("index.html", jwt=jwt, n_posts=len(POSTS), n_mine=len(mine))


@app.route("/board", methods=["GET", "POST"])
@login_required
def board():
    u = session["user"]
    if request.method == "POST":
        content = request.form.get("content", "").strip()
        if not content:
            flash("내용을 입력하세요.", "bad")
            return redirect(url_for("board"))
        d, Q = user_key(u["sub"])
        with LOCK:
            post = {"id": len(POSTS) + 1, "sub": u["sub"], "author": u["preferred_username"],
                    "content": content, "created_at": int(time.time()), "Q": Q, "tampered": False}
            m = canonical_message(post)
            e = ecdsa.hash_to_int(C, m)
            sig = ecdsa.sign(C, d, e)            # k 랜덤, r = x(kG) mod n, s = k^-1(e + d r) mod n
            post.update({"r": sig["r"], "s": sig["s"], "e": e, "kG": sig["kG"],
                         "original_content": content})
            POSTS.append(post)
        log_event("POST_SIGNED", f"#{post['id']} by {u['preferred_username']} (r={hx(sig['r'], 6)})")
        flash(f"글 #{post['id']} 을(를) ECDSA 로 서명해 등록했습니다.", "ok")
        return redirect(url_for("post_detail", pid=post["id"]))
    rows = [(p, verify_post(p)["valid"]) for p in reversed(POSTS)]
    return render_template("board.html", rows=rows)


def get_post(pid: int) -> dict:
    if not 1 <= pid <= len(POSTS):
        abort(404)
    return POSTS[pid - 1]


@app.route("/board/<int:pid>")
@login_required
def post_detail(pid):
    post = get_post(pid)
    return render_template("post.html", post=post, v=verify_post(post), C=C)


@app.route("/board/<int:pid>/tamper", methods=["POST"])
@login_required
def tamper(pid):
    """공격 시뮬레이션: 서명은 그대로 두고 저장된 본문만 바꾼다."""
    post = get_post(pid)
    with LOCK:
        if post["tampered"]:
            post["content"], post["tampered"] = post["original_content"], False
            msg = "본문을 원래대로 복구했습니다."
        else:
            post["content"], post["tampered"] = post["original_content"] + " (공격자가 몰래 수정함)", True
            msg = "본문을 변조했습니다. 서명은 그대로입니다. 검증 결과를 확인하세요."
    log_event("POST_TAMPER" if post["tampered"] else "POST_RESTORE", f"#{pid}")
    flash(msg, "bad" if post["tampered"] else "ok")
    return redirect(url_for("post_detail", pid=pid))


@app.route("/wallet")
@login_required
def wallet():
    d, Q = user_key(session["user"]["sub"])
    return render_template("wallet.html", d=d, Q=Q, Q_hex=point_hex(C, Q), C=C)


@app.route("/lecture")
@login_required
def lecture():
    """6강 p.17-21 ECDSA 수치 예제를 실제 코드로 다시 계산."""
    T = E23_1_1
    multiples = [(i, mul(T, i, T.G)) for i in range(1, 8)]
    d, Q = ecdsa.keygen(T, d=4)
    sig = ecdsa.sign(T, d, e=101 % T.n, k=3)
    ver = ecdsa.verify(T, Q, 101 % T.n, sig["r"], sig["s"])
    return render_template("lecture.html", T=T, multiples=multiples, d=d, Q=Q, sig=sig, ver=ver)


if __name__ == "__main__":
    app.run(host="localhost", port=5001, debug=False, threaded=True)
