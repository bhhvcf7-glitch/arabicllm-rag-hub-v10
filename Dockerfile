FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml README.md ./
COPY raghub ./raghub
RUN pip install --no-cache-dir .
RUN useradd --create-home --uid 10001 rag && mkdir /app/data && chown -R rag:rag /app/data
USER rag
ENV RAG_DATA_DIR=/app/data
EXPOSE 8000
CMD ["uvicorn","raghub.main:app","--host","0.0.0.0","--port","8000"]
