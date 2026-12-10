#!/bin/sh
set -eu
: "${DATABASE_URL:?Configure persistent PostgreSQL}"
: "${STREAMLIT_SERVER_COOKIE_SECRET:?Configure a unique random Streamlit cookie secret}"
if [ "${#STREAMLIT_SERVER_COOKIE_SECRET}" -lt 32 ]; then
  printf '%s\n' 'STREAMLIT_SERVER_COOKIE_SECRET must contain at least 32 characters.' >&2
  exit 1
fi
export LEARNING_GAP_ENV=production
python -m database init
exec python -m streamlit run app.py --server.address "${LEARNING_GAP_BIND_ADDRESS:-0.0.0.0}" --server.port "${PORT:-8502}" \
  --server.headless true --server.enableXsrfProtection true --server.enableCORS true
