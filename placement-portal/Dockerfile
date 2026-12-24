# 1. Build the React app and install the Node server's packages
FROM node:22-bookworm-slim AS node
WORKDIR /app
COPY frontend/package*.json frontend/
RUN npm ci --prefix frontend
COPY frontend frontend
RUN npm run build --prefix frontend
COPY realtime/package*.json realtime/
RUN npm ci --omit=dev --prefix realtime

# 2. One small image that runs Django and Node together
FROM python:3.12-slim-bookworm
ENV PYTHONUNBUFFERED=1
WORKDIR /app
COPY --from=node /usr/local/bin/node /usr/local/bin/node
COPY backend/requirements.txt backend/
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend backend
COPY realtime realtime
COPY start.sh .
COPY --from=node /app/realtime/node_modules realtime/node_modules
COPY --from=node /app/frontend/dist frontend/dist
CMD ["bash", "start.sh"]
