from pathlib import Path

import google.auth.exceptions
from flask import Blueprint, abort, jsonify, render_template, request, session, url_for
from google.genai import errors as genai_errors

from .agent import ProjectNotConfiguredError, run_agent
from .tools import (
    ALLERGENS, CATEGORIES, MAX_LIMIT, MIN_LIMIT, _load_products,
    filter_products, in_stock, normalize_allergens, validate_limit,
)

bp = Blueprint("main", __name__)
PHOTO_IDS = {p.stem for p in (Path(__file__).parent / "static/products").glob("*.webp")}


@bp.route("/")
def index():
    args = request.args
    products = _load_products()
    try:
        limit = validate_limit(int(args.get("limit", MIN_LIMIT)))
        page = int(args.get("page", 1))
        if page < 1:
            raise ValueError
        budget = int(args["budget"]) if "budget" in args else None
        category = args.get("category") or None
        wrap = args.get("wrap", "")
        excluded = sorted(normalize_allergens(args.getlist("allergen")))
        matches = filter_products(
            products, allergens=excluded, budget=budget, category=category,
            individually_wrapped={"": None, "yes": True, "no": False}[wrap],
        )
    except (ValueError, KeyError):
        abort(400, description="絞り込み条件を確認してください。")

    total = len(matches)
    pages = max(1, (total + limit - 1) // limit)
    page = min(page, pages)
    start = (page - 1) * limit

    def page_url(number):
        return url_for("main.index", category=category, allergen=excluded,
                       wrap=wrap or None, budget=budget, limit=limit, page=number)

    template = "_results.html" if args.get("fragment") == "results" else "index.html"
    return render_template(
        template, products=matches[start:start + limit], total=total, start=start,
        page=page, pages=pages, page_url=page_url, photo_ids=PHOTO_IDS,
        limit=limit, min_limit=MIN_LIMIT, max_limit=MAX_LIMIT,
        categories=CATEGORIES, category=category, wrap=wrap,
        allergens=ALLERGENS, excluded=excluded, budget=budget,
        max_price=max((p["price"] for p in products if in_stock(p)), default=1),
    )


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
