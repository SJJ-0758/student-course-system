from __future__ import annotations

import os
import shutil
import sys
import uuid
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scs import create_app  # noqa: E402
from scs import db as db_module  # noqa: E402
from scs.demo_data import populate  # noqa: E402

FAST_HASH = "pbkdf2:sha256:1000"
TEST_ROOT = ROOT / ".test-data"


@pytest.fixture()
def run_dir():
    """测试工作目录。

    不使用 pytest 的 tmp_path，因为本环境下 Python 3.12 的 tempfile 目录以
    0700 创建后会被沙箱拒绝访问；这里用默认权限在 workspace 下建目录。
    """
    os.makedirs(TEST_ROOT, exist_ok=True)
    directory = TEST_ROOT / uuid.uuid4().hex
    os.makedirs(directory)
    try:
        yield directory
    finally:
        shutil.rmtree(directory, ignore_errors=True)


@pytest.fixture()
def app(run_dir):
    database = run_dir / "test.sqlite3"
    application = create_app(
        {
            "TESTING": True,
            "DATABASE": str(database),
            "SECRET_KEY": "test-secret",
        }
    )
    with application.app_context():
        populate(db_module.get_db(), hash_method=FAST_HASH)
    yield application


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def login(client):
    def _login(role: str, user_id: str, password: str):
        return client.post(
            "/login",
            data={"role": role, "user_id": user_id, "password": password},
            follow_redirects=True,
        )

    return _login


@pytest.fixture()
def db(app):
    with app.app_context():
        yield db_module.get_db()
