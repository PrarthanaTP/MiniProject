FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt requirements-vectors.txt ./
RUN pip install --no-cache-dir -r requirements-vectors.txt
# Bake the embedding model into the image so cold starts don't download it
RUN python -c "from sentence_transformers import SentenceTransformer as S; S('all-MiniLM-L6-v2')" || true
COPY app ./app
ENV DATA_DIR=/data DATABASE_URL=sqlite:////data/app.db
EXPOSE 8080
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080"]
