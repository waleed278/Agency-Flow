#!/bin/sh
set -eu

psql -v ON_ERROR_STOP=1 \
    --username "$POSTGRES_USER" \
    --dbname postgres \
    --set=db_password="$N8N_DB_PASSWORD" <<'SQL'

CREATE ROLE n8n LOGIN PASSWORD :'db_password';
CREATE DATABASE n8n OWNER n8n;

SQL