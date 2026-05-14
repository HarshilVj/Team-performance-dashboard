FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    STREAMLIT_SERVER_HEADLESS=true \
    STREAMLIT_SERVER_ADDRESS=0.0.0.0 \
    STREAMLIT_SERVER_PORT=8501

WORKDIR /app

COPY pyproject.toml requirements.txt ./
COPY config ./config
COPY src ./src
COPY app.py README.md ./

RUN python -m pip install --upgrade pip \
    && python -m pip install -e . \
    && mkdir -p /app/var

EXPOSE 8501
VOLUME ["/app/var"]

CMD ["streamlit", "run", "app.py"]
