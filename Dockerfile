# A1 on a server (Render). The page is built first, then the backend serves it.

FROM node:22-slim AS page
WORKDIR /a1/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /a1
COPY backend/ backend/
RUN pip install ./backend
COPY --from=page /a1/frontend/dist frontend/dist
RUN mkdir -p data
# The listening model of voice mode, downloaded once here, where it is fast.
RUN python backend/scripts/get_models.py
CMD ["python", "backend/scripts/serve.py"]
