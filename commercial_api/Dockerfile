FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir fastapi uvicorn pydantic
COPY app.py /app/app.py
ENV PORT=8080 \
    HELIOSTACK_CACHE_TTL_SEC=3600
EXPOSE 8080
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080"]
