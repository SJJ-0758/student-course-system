"""登录、退出、修改密码。"""

from __future__ import annotations

from flask import (
    Blueprint,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from ..auth import ROLE_HOME, ROLE_LABELS
from ..db import get_db
from ..errors import AuthError
from ..services.auth_service import authenticate, change_password

bp = Blueprint("auth", __name__)


def _safe_next(target: str | None) -> str | None:
    if target and target.startswith("/") and not target.startswith("//"):
        return target
    return None


@bp.route("/")
def index():
    if g.user is None:
        return redirect(url_for("auth.login"))
    return redirect(url_for(ROLE_HOME[g.user["role"]]))


@bp.route("/login", methods=["GET", "POST"])
def login():
    if g.user is not None:
        return redirect(url_for(ROLE_HOME[g.user["role"]]))

    role = request.values.get("role", "student")
    user_id = request.values.get("user_id", "").strip()
    if role not in ROLE_LABELS:
        role = "student"

    if request.method == "POST":
        password = request.form.get("password", "")
        user = authenticate(get_db(), role, user_id, password)
        if user is None:
            flash("账号或密码错误，请检查后重试。", "error")
        else:
            session.clear()
            session["uid"] = user["id"]
            session["role"] = user["role"]
            session["name"] = user["name"]
            flash(f"欢迎，{user['name']}（{ROLE_LABELS[role]}）！", "success")
            return redirect(_safe_next(request.args.get("next")) or url_for(ROLE_HOME[role]))
    return render_template("auth/login.html", role=role, user_id=user_id)


@bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("已退出登录。", "success")
    return redirect(url_for("auth.login"))


@bp.route("/change-password", methods=["GET", "POST"])
def change_password_page():
    if g.user is None:
        return redirect(url_for("auth.login"))
    if request.method == "POST":
        old_password = request.form.get("old_password", "")
        new_password = request.form.get("new_password", "")
        confirm = request.form.get("confirm_password", "")
        if new_password != confirm:
            flash("两次输入的新密码不一致。", "error")
        else:
            try:
                change_password(
                    get_db(), g.user["role"], g.user["id"], old_password, new_password
                )
            except AuthError as exc:
                flash(exc.message, "error")
            else:
                flash("密码修改成功，下次登录请使用新密码。", "success")
                return redirect(url_for(ROLE_HOME[g.user["role"]]))
    return render_template("auth/change_password.html")
