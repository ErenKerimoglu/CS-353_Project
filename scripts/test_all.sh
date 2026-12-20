#!/usr/bin/env bash
# Run every test of the project and print a summary (the numbers of the report's testing chapter).
#
#   scripts/test_all.sh                  reset DB -> pytest -> start servers -> Playwright -> summary
#   scripts/test_all.sh --screenshots    also save the loyalty screenshots of the user manual
#
# Needs a running PostgreSQL (docker compose up -d), the back-end requirements, and `npm install` in frontend/
# and e2e/ (once: cd e2e && npx playwright install chromium).
# DATABASE_URL / TEST_DATABASE_URL come from the environment or backend/.env.
# !! The development database is reset to the sample data.
set -uo pipefail
cd "$(dirname "$0")/.."
ROOT=$PWD

case "${1:-}" in
  "") ;;
  --screenshots) export SCREENSHOTS=1 ;;
  *) echo "usage: scripts/test_all.sh [--screenshots]" >&2; exit 2 ;;
esac

if [ -z "${PYTHON:-}" ]; then
  PYTHON=python3
  [ -x "$ROOT/backend/.venv/bin/python" ] && PYTHON=$ROOT/backend/.venv/bin/python
fi
export PYTHON

TMP=$(mktemp -d)
PIDS=()
cleanup() {
  for p in ${PIDS[@]+"${PIDS[@]}"}; do kill "$p" 2>/dev/null; done
  wait 2>/dev/null
  rm -rf "$TMP"
}
trap cleanup EXIT
trap 'exit 130' INT TERM

die() { echo "ERROR: $1" >&2; exit 1; }

# Checks the body, not only the status: on macOS the AirPlay Receiver also answers on port 5000 (with 403).
api_up() { curl -s -m 3 http://127.0.0.1:5000/api/health | grep -q '"db": *true'; }
web_up() { curl -s -m 3 -o /dev/null http://localhost:5173/; }
wait_for() {                                    # wait_for <check> <pid> <name> <log>
  for _ in $(seq 1 60); do
    "$1" && return 0
    kill -0 "$2" 2>/dev/null || break
    sleep 0.5
  done
  tail -20 "$4" >&2
  die "$3 did not start"
}

[ -d frontend/node_modules ] || die "run 'npm install' in frontend/ first"
[ -d e2e/node_modules ] || die "run 'npm install' in e2e/ first"
# a server that is already running may use another database or older code
api_up && die "a back end is already running on port 5000 - stop it first"
web_up && die "a front end is already running on port 5173 - stop it first"

echo "== 1/4 reset the development database"
(cd backend && "$PYTHON" reset_db.py) || die "cannot reset the database - is PostgreSQL running?"

echo "== 2/4 API and concurrency tests (pytest)"
(cd backend && "$PYTHON" -m pytest --junitxml="$TMP/pytest.xml")
PYTEST=$?

echo "== 3/4 start the servers"
(cd backend && exec "$PYTHON" -c "from app import create_app; create_app().run(host='127.0.0.1', port=5000, threaded=True)") \
  >"$TMP/api.log" 2>&1 &
PIDS+=($!)
wait_for api_up $! "the back end" "$TMP/api.log"
(cd frontend && exec node node_modules/vite/bin/vite.js --port 5173 --strictPort) >"$TMP/web.log" 2>&1 &
PIDS+=($!)
wait_for web_up $! "the front end" "$TMP/web.log"

echo "== 4/4 end-to-end tests (Playwright)"
(cd e2e && npx playwright test --reporter=list) | tee "$TMP/e2e.log"
E2E=$?

echo
echo "== Summary"
"$PYTHON" - "$TMP/pytest.xml" <<'PY'
import collections, sys
import xml.etree.ElementTree as ET
try:
    cases = list(ET.parse(sys.argv[1]).getroot().iter("testcase"))
except (OSError, ET.ParseError):
    sys.exit("pytest wrote no result file")
total, bad = collections.Counter(), collections.Counter()
for c in cases:
    module = c.get("classname", "").split(".")[-1]                      # test_c_booking -> part C
    part = module.split("_")[1]
    key = f"Part {part.upper()}" if len(part) == 1 else module
    total[key] += 1
    bad[key] += any(c.find(t) is not None for t in ("failure", "error"))
for key in sorted(total):
    print(f"  {key:<18}{total[key]:>4} tests  {bad[key]} failed")
print(f"  {'pytest total':<18}{sum(total.values()):>4} tests  {sum(bad.values())} failed")
PY
echo "  Playwright:"
grep -E '^ +[0-9]+ (passed|failed|flaky|skipped|did not run)' "$TMP/e2e.log"

if [ "$PYTEST" -eq 0 ] && [ "$E2E" -eq 0 ]; then echo "ALL PASSED"; else echo "FAILED"; exit 1; fi
