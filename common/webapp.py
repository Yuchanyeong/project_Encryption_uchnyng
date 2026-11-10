"""Flask 앱 공통 생성 함수."""
from __future__ import annotations

import datetime as dt
import pathlib

from flask import Flask
from jinja2 import ChoiceLoader, FileSystemLoader

from .oidc import init_oidc

COMMON_TEMPLATES = pathlib.Path(__file__).parent / "templates"


def create_base_app(import_name: str, app_dir: pathlib.Path, *, service: dict,
                    client_id: str, client_secret: str, secret_key: str,
                    cookie_name: str) -> Flask:
    app = Flask(import_name)
    app.jinja_loader = ChoiceLoader([FileSystemLoader(str(app_dir / "templates")),
                                     FileSystemLoader(str(COMMON_TEMPLATES))])
    app.config.update(
        SECRET_KEY=secret_key,
        SESSION_COOKIE_NAME=cookie_name,   # localhost 는 포트가 달라도 쿠키를 공유하므로 이름을 분리
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SERVICE=service,
    )
    init_oidc(app, client_id, client_secret)

    @app.template_global()
    def fmt_time(ts):
        if not ts:
            return "-"
        return dt.datetime.fromtimestamp(int(ts)).strftime("%Y-%m-%d %H:%M:%S")

    return app
