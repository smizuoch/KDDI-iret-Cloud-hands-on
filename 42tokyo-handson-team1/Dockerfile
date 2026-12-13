# Cloud Run 用コンテナ定義（たたき）
FROM python:3.12-slim AS base

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Cloud Run は環境変数 PORT（既定 8080）で待ち受ける必要がある。
# run:app = run.py の app（create_app() の結果）。
# SQLite(products.db) を使うため workers は 1、並列は threads で確保する。
CMD exec gunicorn --bind ":${PORT:-8080}" --workers 1 --threads 8 --timeout 120 run:app


# ローカル（受講生のPC）用：コンテナの中で gcloud にログインできるよう、Google Cloud CLI を入れる。
#   docker build --target local -t miyage-yokocho-handson-local .
FROM base AS local

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl gnupg \
    && curl -fsSL https://packages.cloud.google.com/apt/doc/apt-key.gpg \
       | gpg --dearmor -o /usr/share/keyrings/cloud.google.gpg \
    && echo "deb [signed-by=/usr/share/keyrings/cloud.google.gpg] https://packages.cloud.google.com/apt cloud-sdk main" \
       > /etc/apt/sources.list.d/google-cloud-sdk.list \
    && apt-get update \
    && apt-get install -y --no-install-recommends google-cloud-cli \
    && rm -rf /var/lib/apt/lists/*


# Cloud Run 用（最後の段）。gcloud run deploy --source . は最後の段を使うので、gcloud は入れない。
FROM base AS cloudrun
