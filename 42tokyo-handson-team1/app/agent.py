"""
AIお土産おすすめコンシェルジュ エージェント
（ミッション1・ミッション2で編集する穴埋めファイル）
"""
from google import genai
from google.genai import types

from .tools import SEARCH_GIFTS_TOOL_SCHEMA, search_gifts

# API キーではなく、gcloud でログインした権限（Cloud Run では実行用サービスアカウント）で Vertex AI 経由で呼ぶ。
_client = None


class ProjectNotConfiguredError(Exception):
    """Google Cloud のプロジェクトが決まらない（.env の GOOGLE_CLOUD_PROJECT が無い）。"""


def get_client():
    global _client
    if _client is None:
        try:
            _client = genai.Client(vertexai=True, location="global")
        except ValueError as e:
            raise ProjectNotConfiguredError(str(e)) from e
    return _client

# 安価・高速なモデル。
MODEL_NAME = "gemini-3.5-flash"

# ============================================================
# ステップ2-1（ミッション1）: ここにエージェントへの指示文（instruction）を書く
# ============================================================
INSTRUCTION = """
あなたは「みやげ横丁」のお土産選びをお手伝いするコンシェルジュです。
"""
# ↑ 上の指示文はまだ最低限の内容しかありません。ステップ2-1で書き足してください。


# ============================================================
# ステップ2-2（ミッション2）: 実装した search_gifts をエージェントの「道具」として登録する
# ============================================================
TOOLS = [
]

AVAILABLE_FUNCTIONS = {
    "search_gifts": search_gifts,
}


def _to_contents(history, user_message):
    contents = []
    for h in history:
        role = "model" if h["role"] == "assistant" else h["role"]
        contents.append(types.Content(role=role, parts=[types.Part.from_text(text=h["content"])]))
    contents.append(types.Content(role="user", parts=[types.Part.from_text(text=user_message)]))
    return contents


def run_agent(user_message, history=None):
    """
    ユーザーの発言を受け取り、エージェントの最終的な応答テキストを返す。

    ツール呼び出し（function_call）が発生した場合は、対応する関数を実行して
    その結果を再度モデルに渡す（Function Calling のループ）。このループの途中経過
    （function_call / function_response のやり取り）は関数の外には持ち出さず、呼び出し側には
    最終的な会話テキストの履歴だけを返す。
    """
    history = history or []
    contents = _to_contents(history, user_message)

    config_kwargs = {"system_instruction": INSTRUCTION}
    if TOOLS:
        config_kwargs["tools"] = [types.Tool(function_declarations=TOOLS)]
    config = types.GenerateContentConfig(**config_kwargs)

    response = get_client().models.generate_content(model=MODEL_NAME, contents=contents, config=config)

    function_calls = [part.function_call for part in response.candidates[0].content.parts if part.function_call]
    while function_calls:
        contents.append(response.candidates[0].content)

        function_response_parts = []
        for call in function_calls:
            func = AVAILABLE_FUNCTIONS.get(call.name)
            result = func(**call.args) if func else {"error": f"unknown tool: {call.name}"}
            function_response_parts.append(
                types.Part.from_function_response(name=call.name, response={"result": result})
            )
        contents.append(types.Content(role="user", parts=function_response_parts))

        response = get_client().models.generate_content(model=MODEL_NAME, contents=contents, config=config)
        function_calls = [part.function_call for part in response.candidates[0].content.parts if part.function_call]

    parts = response.candidates[0].content.parts if response.candidates else []
    final_text = "".join(part.text for part in parts if part.text)
    if not final_text:
        final_text = "申し訳ございません、うまくお答えできませんでした。"

    new_history = history + [
        {"role": "user", "content": user_message},
        {"role": "assistant", "content": final_text},
    ]
    return final_text, new_history
