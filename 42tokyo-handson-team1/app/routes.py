import google.auth.exceptions
from flask import Blueprint, jsonify, render_template, request, session
from google.genai import errors as genai_errors

from .agent import ProjectNotConfiguredError, run_agent
from .tools import _load_products

bp = Blueprint("main", __name__)


@bp.route("/")
def index():
    products = _load_products()
    return render_template("index.html", products=products)


@bp.route("/chat")
def chat_page():
    return render_template("chat.html")


@bp.route("/api/chat", methods=["POST"])
def chat_api():
    data = request.get_json(silent=True) or {}
    user_message = data.get("message", "").strip()
    if not user_message:
        return jsonify({"error": "message is required"}), 400

    history = session.get("history", [])
    try:
        reply_text, new_history = run_agent(user_message, history)
    except ProjectNotConfiguredError:
        return jsonify({
            "error": "Google Cloud のプロジェクトが設定されていません。.env の GOOGLE_CLOUD_PROJECT を確認してから、コンテナを起動し直してください。",
        }), 503
    except (google.auth.exceptions.DefaultCredentialsError, google.auth.exceptions.RefreshError):
        return jsonify({
            "error": "Google Cloud にログインしていません。手順書のとおり `gcloud auth application-default login` を実行してから、コンテナを起動し直してください。",
        }), 503
    except genai_errors.ClientError:
        return jsonify({
            "error": "Google Cloud の権限がないか、設定が正しくありません。ログインしたアカウントに「Agent Platform ユーザー」の権限が付いているか、.env の GOOGLE_CLOUD_PROJECT が正しいかを運営に確認してください。",
        }), 503
    except genai_errors.ServerError:
        return jsonify({
            "error": "AIエージェントとの通信でエラーが発生しました。しばらく待ってから再度お試しください。",
        }), 502

    session["history"] = new_history

    return jsonify({"reply": reply_text})


@bp.route("/api/chat/reset", methods=["POST"])
def chat_reset():
    session.pop("history", None)
    return jsonify({"ok": True})
