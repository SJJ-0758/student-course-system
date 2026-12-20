"""登录、密码与账号服务。"""

from __future__ import annotations

import sqlite3
from datetime import datetime

from werkzeug.security import check_password_hash, generate_password_hash

from ..errors import AuthError
from ..models import format_time

ROLE_TABLES = {
    "student": ("student", "student_id"),
    "teacher": ("teacher", "teacher_id"),
    "admin": ("admin", "admin_id"),
}


def hash_password(password: str, method: str | None = None) -> str:
    if method:
        return generate_password_hash(password, method=method)
    return generate_password_hash(password)


def find_user(db: sqlite3.Connection, role: str, user_id: str) -> dict | None:
    if role not in ROLE_TABLES:
        return None
    table, pk = ROLE_TABLES[role]
    row = db.execute(
        f"SELECT * FROM {table} WHERE {pk} = ?",  # 表名来自白名单常量
        (user_id,),
    ).fetchone()
    return dict(row) if row else None


def authenticate(db: sqlite3.Connection, role: str, user_id: str, password: str) -> dict | None:
    user = find_user(db, role, user_id)
    if user is None:
        return None
    if not check_password_hash(user["password_hash"], password):
        return None
    name = user.get("name") or user_id
    return {"id": user_id, "role": role, "name": name, "raw": user}


def change_password(
    db: sqlite3.Connection,
    role: str,
    user_id: str,
    old_password: str,
    new_password: str,
) -> None:
    if role not in ROLE_TABLES:
        raise AuthError("INVALID_ROLE", "角色无效。")
    if len(new_password) < 6:
        raise AuthError("WEAK_PASSWORD", "新密码长度不能少于 6 位。")
    user = find_user(db, role, user_id)
    if user is None:
        raise AuthError("USER_NOT_FOUND", "账号不存在。")
    if not check_password_hash(user["password_hash"], old_password):
        raise AuthError("WRONG_PASSWORD", "原密码不正确。")
    table, pk = ROLE_TABLES[role]
    db.execute(
        f"UPDATE {table} SET password_hash = ? WHERE {pk} = ?",
        (hash_password(new_password), user_id),
    )
    db.execute(
        "INSERT INTO operation_log(actor_type, actor_id, action, detail, created_at) "
        "VALUES (?, ?, ?, ?, ?)",
        (role, user_id, "修改密码", "用户修改了本人登录密码", format_time(datetime.now())),
    )
