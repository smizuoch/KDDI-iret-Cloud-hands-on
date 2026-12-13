import hmac
import os

from dotenv import load_dotenv
from flask import Flask, Response, request

load_dotenv()


def _check_basic_auth():
    """Cloud Run 上でだけ、ベーシック認証をかける（運営が設定する。受講生は触らない）。

    BASIC_AUTH_USER・BASIC_AUTH_PASSWORD が両方あれば確かめる。
    両方なく、Cloud Run の上でもなければ（受講生のPC）、認証しない。
    それ以外（設定の抜け）は、誰でも開ける状態にならないよう閉じる。
    """
    user = os.environ.get("BASIC_AUTH_USER")
    password = os.environ.get("BASIC_AUTH_PASSWORD")

    if not user and not password and not os.environ.get("K_SERVICE"):
        return None
    if not user or not password:
        return Response("認証の設定がありません。運営に連絡してください。", 503)

    auth = request.authorization
    if (
        auth is not None
        and auth.type == "basic"
        and hmac.compare_digest((auth.username or "").encode(), user.encode())
        and hmac.compare_digest((auth.password or "").encode(), password.encode())
    ):
        return None
    return Response(
        "ID とパスワードが必要です。", 401, {"WWW-Authenticate": 'Basic realm="42Tokyo handson"'}
    )


def create_app():
    app = Flask(__name__)
    app.secret_key = os.environ.get("FLASK_SECRET_KEY", "dev-secret-key-change-me")
    app.before_request(_check_basic_auth)

    from .routes import bp

    app.register_blueprint(bp)

    return app
