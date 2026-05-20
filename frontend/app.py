"""Flask frontend entry point.

Server-rendered Jinja2 templates with a tiny bit of vanilla JS for the chat
page. Every browser action goes through Flask, which calls the FastAPI
backend with the JWT it keeps in the user's session cookie.
"""

from __future__ import annotations

import uuid

from flask import Flask, redirect, render_template, request, url_for

import api_client
from config import Config
from routes.admin import admin_bp
from routes.auth import auth_bp
from routes.chat import chat_bp


def create_app() -> Flask:
    app = Flask(__name__, template_folder="templates", static_folder="static")
    app.config.from_object(Config)

    @app.before_request
    def _ensure_chat_session() -> None:
        from flask import session

        if "chat_session_id" not in session:
            session["chat_session_id"] = uuid.uuid4().hex

    @app.context_processor
    def _inject_globals() -> dict:
        return {
            "current_user": api_client.current_user(),
            "public_backend_url": app.config["PUBLIC_BACKEND_URL"],
        }

    @app.errorhandler(api_client.BackendError)
    def _handle_backend_error(err: api_client.BackendError):
        if err.status_code in (401, 403):
            api_client.logout()
            return redirect(url_for("auth.login", next=request.path))
        return render_template("error.html", error=str(err), status=err.status_code), err.status_code

    app.register_blueprint(auth_bp)
    app.register_blueprint(chat_bp)
    app.register_blueprint(admin_bp, url_prefix="/admin")

    @app.get("/")
    def root():
        return redirect(url_for("chat.index"))

    @app.get("/healthz")
    def healthz():
        return {"status": "ok"}

    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5173, debug=True)
