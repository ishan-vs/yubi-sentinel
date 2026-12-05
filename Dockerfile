FROM python:3.12-slim
WORKDIR /app
COPY requirements.lock .
RUN pip install --no-cache-dir --require-hashes -r requirements.lock
COPY src ./src
COPY data ./data
ENV PYTHONPATH=/app DATABASE_URL=sqlite:////app/data/yubi_sentinel.db
EXPOSE 8000
CMD ["uvicorn","src.backend.main:app","--host","0.0.0.0","--port","8000"]
