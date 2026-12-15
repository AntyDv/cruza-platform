set -eu

: "${CRUZA_APP_USER:?Missing CRUZA_APP_USER}"
: "${CRUZA_APP_PASSWORD:?Missing CRUZA_APP_PASSWORD}"

psql \
  --username "$POSTGRES_USER" \
  --dbname "$POSTGRES_DB" \
  --set=ON_ERROR_STOP=1 \
  --set=app_user="$CRUZA_APP_USER" \
  --set=app_password="$CRUZA_APP_PASSWORD" <<'SQL'

SELECT format(
    'CREATE ROLE %I LOGIN PASSWORD %L',
    :'app_user',
    :'app_password'
)
\gexec

SELECT format(
    'GRANT CONNECT ON DATABASE %I TO %I',
    current_database(),
    :'app_user'
)
\gexec

SELECT format(
    'GRANT USAGE, CREATE ON SCHEMA public TO %I',
    :'app_user'
)
\gexec

SQL