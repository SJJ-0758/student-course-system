"""会话加载与权限装饰器（FR002 角色权限隔离）。"""

from __future__ import annotations

from functools import wraps

from flask import abort, flash, g, redirect, request, session, url_for

ROLE_HOME = {
    "student": "student.courses",
    "teacher": "teacher.courses",
    "admin": "admin.dashboard",
}
ROLE_LABELS = {"student": "学生", "teacher": "教师", "admin": "管理员"}


def load_logged_in_user() -> None:
    uid = session.get("uid")
    role = session.get("role")
    if uid and role in ROLE_HOME:
        g.user = {
            "id": uid,
            "role": role,
            "name": session.get("name") or uid,
        }
    else:
        g.user = None


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            flash("请先登录。", "error")
            return redirect(url_for("auth.login", next=request.full_path))
        return view(*args, **kwargs)

    return wrapped


def roles_required(*roles: str):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if g.user is None:
                flash("请先登录。", "error")
                return redirect(url_for("auth.login", next=request.full_path))
            if g.user["role"] not in roles:
                abort(403)
            return view(*args, **kwargs)

        return wrapped

    return decorator
