#!/bin/bash
# Loads the database scripts in a fixed order (run by the postgres image on first start).
set -e
# trip times are Turkish local time, so CURRENT_DATE / CURRENT_TIMESTAMP must be too
psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
     -c "ALTER DATABASE \"$POSTGRES_DB\" SET timezone TO 'Europe/Istanbul'"
run() { echo "loading $1"; psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f "$1"; }
run /db/schema.sql
run /db/advanced.sql
run /db/seed.sql
for f in /db/seed_*.sql; do
  [ -e "$f" ] && run "$f"
done
echo "MTTBMS database ready"
