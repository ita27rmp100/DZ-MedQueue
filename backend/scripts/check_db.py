"""Check SELECT 1 on the configured databases without leaking connection details."""

import sys

from sqlalchemy import text

from app.core import database
from app.core.config import get_settings


def check_target(label: str, dsn: str) -> bool:
    """Run SELECT 1 and print only OK or ERREUR followed by the exception type."""
    engine = database.get_engine_for_dsn(dsn)
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except Exception as exc:
        print(f"{label}: ERREUR {type(exc).__name__}")
        return False
    print(f"{label}: OK")
    return True


def main() -> int:
    settings = get_settings()
    ok = True
    try:
        ok = check_target("DEV", settings.database_url)
        test_dsn = settings.test_database_url
        if test_dsn is not None:
            ok = check_target("TEST", test_dsn) and ok
        else:
            print("TEST: NON_DEFINIE")
    finally:
        database.dispose_engines()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
