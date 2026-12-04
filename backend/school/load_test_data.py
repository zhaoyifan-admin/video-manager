"""导入/回滚智慧校园测试数据。

运行（项目根目录）：
  .venv/bin/python backend/school/load_test_data.py
  .venv/bin/python backend/school/load_test_data.py rollback

SQL 文件使用 utf8mb4 且语句以 `;` 结尾；按分号切分逐条执行，兼容无 mysql CLI 的环境。
"""
import os
import sys

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BACKEND_DIR)
sys.path.insert(0, os.path.join(BACKEND_DIR, "video"))

import config  # noqa: E402
import pymysql  # noqa: E402


def execute_sql_file(path):
    with open(path, encoding="utf-8") as handle:
        script = handle.read()
    statements = []
    current = []
    for line in script.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("--"):
            continue
        current.append(line)
        if stripped.endswith(";"):
            statements.append("\n".join(current))
            current = []
    if current:
        statements.append("\n".join(current))

    conn = pymysql.connect(**config.DB_CONFIG, autocommit=False)
    try:
        with conn.cursor() as cur:
            for index, statement in enumerate(statements, 1):
                try:
                    cur.execute(statement)
                except Exception as exc:
                    print(f"FAIL statement #{index}: {statement[:300]}", file=sys.stderr)
                    raise
            print(f"OK: {len(statements)} statements executed from {os.path.basename(path)}")
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def main():
    action = sys.argv[1] if len(sys.argv) > 1 else "load"
    if action == "rollback":
        path = os.path.join(BACKEND_DIR, "rollback_campus_test_data.sql")
    elif action == "load":
        path = os.path.join(BACKEND_DIR, "seed_campus_test_data.sql")
    else:
        raise SystemExit("用法：load_test_data.py [load|rollback]")
    execute_sql_file(path)


if __name__ == "__main__":
    main()
