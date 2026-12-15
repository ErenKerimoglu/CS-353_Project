"""Named-query loader.

Every file app/sql/*.sql contains blocks like

    -- @search_trips
    SELECT ... WHERE origin_city = :origin_city;

Each block is one SQL statement. `:name` parameters are converted to psycopg's `%(name)s`
(casts such as `::date` are left alone, `%` is escaped). Ids must be unique over all files.
"""
import re
from pathlib import Path

SQL_DIR = Path(__file__).resolve().parent / "sql"
_ID_RE = re.compile(r"^--\s*@(\w+)\s*$", re.M)
_PARAM_RE = re.compile(r"(?<![:\w]):(\w+)")

QUERIES: dict[str, str] = {}
SOURCES: dict[str, str] = {}


def _strip_comments(text: str) -> str:
    """Remove `-- ...` comments that are not inside a quoted string."""
    out = []
    for line in text.splitlines():
        in_str, cut = False, len(line)
        for i, ch in enumerate(line):
            if ch == "'":
                in_str = not in_str
            elif not in_str and line.startswith("--", i):
                cut = i
                break
        out.append(line[:cut].rstrip())
    return "\n".join(ln for ln in out if ln.strip())


def _convert(text: str) -> str:
    body = _strip_comments(text).strip()
    body = body.replace("%", "%%")
    return _PARAM_RE.sub(r"%(\1)s", body)


def load_queries(sql_dir: Path = SQL_DIR) -> dict[str, str]:
    QUERIES.clear()
    SOURCES.clear()
    for path in sorted(sql_dir.glob("*.sql")):
        parts = _ID_RE.split(path.read_text(encoding="utf-8"))
        for i in range(1, len(parts), 2):
            qid, text = parts[i], _convert(parts[i + 1])
            if qid in QUERIES:
                raise RuntimeError(f"query id '{qid}' defined twice ({SOURCES[qid]} and {path.name})")
            if not text:
                raise RuntimeError(f"query '{qid}' in {path.name} is empty")
            QUERIES[qid] = text
            SOURCES[qid] = path.name
    return QUERIES


def get_query(qid: str) -> str:
    try:
        return QUERIES[qid]
    except KeyError:
        raise KeyError(f"unknown query id '{qid}' – is it in backend/app/sql/*.sql ?") from None
