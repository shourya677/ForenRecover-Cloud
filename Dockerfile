FROM node:26-bookworm-slim AS frontend-build

WORKDIR /build/frontend

COPY frontend/package.json frontend/package-lock.json ./

RUN npm ci --include=dev --no-audit --no-fund

COPY frontend/index.html frontend/vite.config.js ./
COPY frontend/src ./src
COPY frontend/public ./public

ENV VITE_FORENRECOVER_MODE=cloud-demo

RUN npm run build


FROM python:3.13-slim-bookworm AS runtime

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PIP_DISABLE_PIP_VERSION_CHECK=1
ENV FORENRECOVER_MODE=cloud-demo

WORKDIR /app

COPY requirements.txt ./

RUN python -m pip install --no-cache-dir -r requirements.txt \
    && python -m pip check

RUN groupadd --gid 10001 forenrecover \
    && useradd --uid 10001 --gid 10001 \
       --no-create-home --shell /usr/sbin/nologin forenrecover \
    && mkdir -p /app/lab/recovery_workspace \
    && chown -R 10001:10001 /app/lab

COPY backend/__init__.py ./backend/__init__.py
COPY backend/app ./backend/app
COPY forensics ./forensics
COPY recovery ./recovery

COPY scripts/generate_synthetic_cases.py ./scripts/generate_synthetic_cases.py
COPY scripts/start_cloud.py ./scripts/start_cloud.py

COPY reports/recovery_acceptance_report.json ./reports/recovery_acceptance_report.json

COPY --from=frontend-build /build/frontend/dist ./frontend/dist

USER 10001:10001

EXPOSE 10000

CMD ["python", "-m", "scripts.start_cloud"]
