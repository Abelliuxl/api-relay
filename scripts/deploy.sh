#!/usr/bin/env bash

set -euo pipefail

REMOTE_HOST="${REMOTE_HOST:?Set REMOTE_HOST, for example REMOTE_HOST=example-host}"
REMOTE_DIR="${REMOTE_DIR:-/opt/api-relay}"
SERVICE_NAME="${SERVICE_NAME:-api-relay}"
PORT="${PORT:-8094}"
APP_USER="${APP_USER:-ubuntu}"
ENV_FILE="${ENV_FILE:-${REMOTE_DIR}/api-relay.env}"

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

echo "Deploying ${ROOT_DIR} -> ${REMOTE_HOST}:${REMOTE_DIR}"

rsync -az --delete \
  --exclude ".git/" \
  --exclude ".DS_Store" \
  --exclude "__pycache__/" \
  --exclude "config.json" \
  --exclude "*.env" \
  "${ROOT_DIR}/" "${REMOTE_HOST}:${REMOTE_DIR}/"

ssh "${REMOTE_HOST}" "mkdir -p '${REMOTE_DIR}' && if [ ! -f '${REMOTE_DIR}/config.json' ]; then cp '${REMOTE_DIR}/config.example.json' '${REMOTE_DIR}/config.json'; fi"

ssh "${REMOTE_HOST}" "if [ ! -f '${ENV_FILE}' ]; then umask 077 && cat > '${ENV_FILE}' <<'EOF'
API_RELAY_ADMIN_USER=change-me
API_RELAY_ADMIN_PASSWORD=change-me
EOF
fi"

ssh "${REMOTE_HOST}" \
  "REMOTE_DIR='${REMOTE_DIR}' SERVICE_NAME='${SERVICE_NAME}' PORT='${PORT}' APP_USER='${APP_USER}' ENV_FILE='${ENV_FILE}' bash -s" <<'REMOTE'
set -euo pipefail
set -a
. "${ENV_FILE}"
set +a
cat > "/tmp/${SERVICE_NAME}.conf" <<EOF
[program:${SERVICE_NAME}]
command=python3 ${REMOTE_DIR}/api_relay.py --host 127.0.0.1 --port ${PORT} --config ${REMOTE_DIR}/config.json
directory=${REMOTE_DIR}
environment=API_RELAY_ADMIN_USER="${API_RELAY_ADMIN_USER}",API_RELAY_ADMIN_PASSWORD="${API_RELAY_ADMIN_PASSWORD}"
autostart=true
autorestart=true
user=${APP_USER}
redirect_stderr=true
stdout_logfile=/var/log/supervisor/${SERVICE_NAME}.log
stdout_logfile_maxbytes=10MB
stdout_logfile_backups=5
EOF
sudo mv "/tmp/${SERVICE_NAME}.conf" "/etc/supervisor/conf.d/${SERVICE_NAME}.conf"
sudo supervisorctl reread
sudo supervisorctl update
sudo supervisorctl restart "${SERVICE_NAME}"
sudo supervisorctl status "${SERVICE_NAME}"
REMOTE

echo "Deployment complete."
