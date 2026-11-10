"""Keycloak OIDC 연동 (서비스 A·B 공통).

흐름: Authorization Code Flow + PKCE(S256)
  /login                 → Keycloak 인증 화면으로 redirect (state, nonce, code_challenge 포함)
  /callback              → code 를 token 으로 교환, ID 토큰 서명·클레임 검증 후 로컬 세션 생성
  /logout                → 로컬 세션 삭제 + Keycloak end_session (RP-Initiated Logout)
  /frontchannel-logout   → 다른 서비스에서 로그아웃 시 Keycloak 이 iframe 으로 호출, 이 서비스 세션도 삭제
"""
from __future__ import annotations

import os
import time
from collections import deque
from functools import wraps
from urllib.parse import urlencode

from authlib.integrations.flask_client import OAuth
from flask import (Blueprint, current_app, g, redirect, render_template,
                   request, session, url_for)

KC_BASE = os.environ.get("KC_BASE", "http://localhost:8080")
REALM = os.environ.get("KC_REALM", "crypto-sso")
ISSUER = f"{KC_BASE}/realms/{REALM}"

# 화면 표시용 인증 이벤트 기록 (서비스별, 메모리)
EVENTS: deque = deque(maxlen=30)


def log_event(kind: str, detail: str = "") -> None:
    EVENTS.appendleft({"t": time.strftime("%H:%M:%S"), "kind": kind, "detail": detail})


def init_oidc(app, client_id: str, client_secret: str):
    oauth = OAuth(app)
    oauth.register(
        name="keycloak",
        client_id=client_id,
        client_secret=client_secret,
        server_metadata_url=f"{ISSUER}/.well-known/openid-configuration",
        client_kwargs={"scope": "openid profile email", "code_challenge_method": "S256"},
    )
    bp = Blueprint("oidc", __name__)

    @bp.route("/login")
    def login():
        session["next"] = request.args.get("next", "/")
        session["login_started"] = int(time.time())   # Keycloak 으로 보낸 시각
        log_event("LOGIN_REDIRECT", "로컬 세션 없음 → Keycloak 으로 이동")
        return oauth.keycloak.authorize_redirect(url_for("oidc.callback", _external=True))

    @bp.route("/callback")
    def callback():
        if "error" in request.args:
            log_event("LOGIN_ERROR", request.args.get("error", ""))
            return render_template("error.html", error=request.args.get("error"),
                                   desc=request.args.get("error_description", "")), 400
        token = oauth.keycloak.authorize_access_token()   # 서명·iss·aud·exp·nonce 검증 포함
        claims = token["userinfo"]
        nxt = session.pop("next", "/")
        started = session.pop("login_started", int(time.time()))
        session.clear()
        session["user"] = {k: claims.get(k) for k in (
            "sub", "preferred_username", "name", "email", "sid", "iss", "aud",
            "azp", "iat", "exp", "auth_time", "acr")}
        # Keycloak 은 이번 요청에서 비밀번호로 인증했으면 acr="1", SSO 쿠키로 통과했으면 acr="0" 을 넣는다.
        # acr 이 없을 때만 보조 기준으로 auth_time(초 단위)과 로그인 시작 시각을 비교한다.
        if claims.get("acr") in ("0", "1"):
            reused = claims["acr"] == "0"
        else:
            reused = bool(claims.get("auth_time")) and claims["auth_time"] < started
        session["user"]["sso_reused"] = reused
        session["user"]["login_started"] = started
        session["id_token"] = token["id_token"]
        session["login_at"] = int(time.time())
        log_event("LOGIN_OK",
                  f"{claims.get('preferred_username')} / sid={str(claims.get('sid'))[:8]}… / "
                  + ("기존 SSO 세션 재사용 (비밀번호 입력 없음)" if reused else "Keycloak 에서 새로 인증"))
        return redirect(nxt)

    @bp.route("/logout")
    def logout():
        id_token = session.get("id_token")
        user = session.get("user", {})
        session.clear()
        log_event("LOGOUT", f"{user.get('preferred_username')} → Keycloak end_session 호출")
        meta = oauth.keycloak.load_server_metadata()
        params = {"post_logout_redirect_uri": url_for("index", _external=True),
                  "client_id": client_id}
        if id_token:
            params["id_token_hint"] = id_token
        return redirect(f"{meta['end_session_endpoint']}?{urlencode(params)}")

    @bp.route("/frontchannel-logout")
    def frontchannel_logout():
        sid = request.args.get("sid")
        mine = session.get("user", {}).get("sid")
        if mine and (sid is None or sid == mine):
            session.clear()
            log_event("FRONTCHANNEL_LOGOUT", f"Keycloak 요청으로 세션 삭제 (sid={str(sid)[:8]}…)")
        return "ok"

    app.register_blueprint(bp)
    app.extensions["oidc_oauth"] = oauth

    @app.before_request
    def _load_user():
        g.user = session.get("user")

    @app.context_processor
    def _inject():
        return {"user": session.get("user"), "events": list(EVENTS),
                "service": current_app.config["SERVICE"], "issuer": ISSUER}

    return oauth


def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not session.get("user"):
            return redirect(url_for("oidc.login", next=request.full_path.rstrip("?")))
        return view(*args, **kwargs)
    return wrapper


def jwks_uri() -> str:
    return f"{ISSUER}/protocol/openid-connect/certs"
