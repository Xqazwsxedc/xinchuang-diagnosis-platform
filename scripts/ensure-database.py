import re
import sys
from pathlib import Path


def load_env(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        match = re.match(r"^([A-Z0-9_]+)=(.*)$", line.strip())
        if match:
            values[match.group(1)] = match.group(2)
    return values


def main() -> int:
    env_path = Path(__file__).resolve().parent.parent / "deploy" / "windows" / ".env"
    values = load_env(env_path)
    database = values.get("DB_NAME", "xc_diagnosis")
    if not re.fullmatch(r"[A-Za-z0-9_]+", database):
        print("[ERROR] DB_NAME contains unsupported characters.")
        return 1
    try:
        import pymysql
    except ImportError:
        print("[ERROR] Python package pymysql is missing.")
        print("Install it with: python -m pip install pymysql")
        return 2

    try:
        connection = pymysql.connect(
            host=values.get("DB_HOST", "127.0.0.1"),
            port=int(values.get("DB_PORT", "3306")),
            user=values.get("DB_USERNAME", "root"),
            password=values.get("DB_PASSWORD", ""),
            connect_timeout=5,
            autocommit=True,
        )
        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    f"CREATE DATABASE IF NOT EXISTS `{database}` "
                    "DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
                )
        finally:
            connection.close()
    except Exception as exc:
        print(f"[ERROR] Could not create or access database {database}: {exc}")
        return 1

    print(f"[PASS] Database {database} is ready.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
