FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 MPLCONFIGDIR=/tmp/matplotlib
COPY requirements-installer.txt requirements.txt constraints-release.txt ./
RUN python -m pip install --no-cache-dir -r requirements-installer.txt \
    && python -m pip install --no-cache-dir -r requirements.txt
COPY .streamlit/ .streamlit/
COPY app.py config.toml ./
COPY agents/ agents/
COPY ai/ ai/
COPY database/ database/
COPY datasets/ datasets/
COPY engine/ engine/
COPY evaluation/ evaluation/
COPY frontend/ frontend/
COPY deployment/start.sh deployment/start.sh
RUN mkdir -p /tmp/matplotlib && chown -R 10001:10001 /tmp/matplotlib
USER 10001
EXPOSE 8502
CMD ["sh", "deployment/start.sh"]
