"""重置数据库并写入演示数据。

用法：python seed.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from scs import create_app  # noqa: E402
from scs import db as db_module  # noqa: E402
from scs.demo_data import populate  # noqa: E402


def main() -> None:
    app = create_app()
    database = app.config["DATABASE"]
    for suffix in ("", "-wal", "-shm"):
        path = database + suffix
        if os.path.exists(path):
            os.remove(path)
    with app.app_context():
        connection = db_module.get_db()
        db_module.init_schema(connection)
        populate(connection)
    print(f"演示数据已写入：{database}")


if __name__ == "__main__":
    main()
