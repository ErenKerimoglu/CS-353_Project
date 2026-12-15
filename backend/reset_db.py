"""Drop and re-create the database from db/*.sql (for people who run PostgreSQL without Docker).

    python reset_db.py                 # uses DATABASE_URL
    python reset_db.py --test          # uses TEST_DATABASE_URL
"""
import os
import sys

from dotenv import load_dotenv

from app.dbsetup import recreate_database

load_dotenv()

if __name__ == "__main__":
    key = "TEST_DATABASE_URL" if "--test" in sys.argv else "DATABASE_URL"
    url = os.environ.get(key, "postgresql://mttbms:mttbms@localhost:5432/mttbms")
    recreate_database(url)
    print(f"database re-created: {url.rsplit('/', 1)[-1]}")
