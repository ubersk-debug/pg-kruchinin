FROM python:3.13-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    STREAMLIT_BROWSER_GATHER_USAGE_STATS=false \
    STREAMLIT_SERVER_HEADLESS=true \
    HOME=/home/library \
    LIBRARY_DB=/app/.library-data/library.sqlite3

WORKDIR /app

COPY requirements.txt ./
RUN grep -E '^(numpy|pandas|scikit-learn|joblib|matplotlib|Pillow|streamlit)==' requirements.txt > /tmp/requirements-app.txt \
    && python -m pip install --no-cache-dir --only-binary=:all: \
        --requirement /tmp/requirements-app.txt 'tzdata==2026.6' \
    && rm /tmp/requirements-app.txt \
    && python -c "import pandas, sklearn, streamlit; from zoneinfo import ZoneInfo; ZoneInfo('Asia/Yakutsk')"

COPY .streamlit/config.toml ./.streamlit/config.toml
COPY metric_details.py galaxy.py launch.py portal.py planning.py selection_model.py app.py library.py staff_views.py ./
COPY data/editions.json data/staff_seed.json data/priznaki.csv ./data/
COPY results/selection.csv results/metrics.json results/model.joblib ./results/

RUN groupadd --gid 10001 library \
    && useradd --uid 10001 --gid library --create-home --shell /usr/sbin/nologin library \
    && install -d -o library -g library -m 0700 /app/.library-data \
    && install -o library -g library -m 0600 /dev/null /app/.library-data/.keep

USER library

EXPOSE 8501
HEALTHCHECK --interval=15s --timeout=3s --start-period=20s --retries=3 \
    CMD ["python", "-c", "from urllib.request import urlopen; urlopen('http://127.0.0.1:8501/_stcore/health', timeout=2).close()"]

CMD ["python", "-m", "streamlit", "run", "app.py", "--server.address=0.0.0.0", "--server.port=8501"]
