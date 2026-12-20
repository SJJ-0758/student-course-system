"""管理员业务（FR301~FR305、FR401）。"""

from __future__ import annotations

from datetime import datetime
from io import BytesIO

from flask import (
    Blueprint,
    abort,
    flash,
    g,
    redirect,
    render_template,
    request,
    send_file,
    url_for,
)

from ..auth import roles_required
from ..db import get_db
from ..errors import AdminError
from ..models import WEEKDAY_NAMES, parse_window_time
from ..services import admin_service
from ..services.course_service import get_course, list_all_courses, window_for
from ..services.auth_service import find_user

bp = Blueprint("admin", __name__, url_prefix="/admin")


@bp.app_context_processor
def inject_weekdays():
    return {"weekdays": WEEKDAY_NAMES}


@bp.route("/")
@roles_required("admin")
def dashboard():
    db = get_db()
    stats = admin_service.statistics(db)
    window = window_for(db)
    return render_template(
        "admin/dashboard.html",
        stats=stats,
        window=window,
        window_open=window.is_open(datetime.now()),
        logs=admin_service.recent_logs(db, 5),
    )


# ---------- 账号管理 ----------
@bp.route("/users")
@roles_required("admin")
def users():
    db = get_db()
    return render_template(
        "admin/users.html",
        students=admin_service.list_students(db),
        teachers=admin_service.list_teachers(db),
    )


@bp.route("/users/student/add", methods=["POST"])
@roles_required("admin")
def add_student():
    form = request.form
    try:
        admin_service.create_student(
            get_db(),
            g.user["id"],
            form.get("student_id", ""),
            form.get("name", ""),
            form.get("class_name", ""),
            form.get("max_credits", 25),
            form.get("password", ""),
        )
    except AdminError as exc:
        flash(exc.message, "error")
    else:
        flash("学生账号已创建。", "success")
    return redirect(url_for("admin.users"))


@bp.route("/users/teacher/add", methods=["POST"])
@roles_required("admin")
def add_teacher():
    form = request.form
    try:
        admin_service.create_teacher(
            get_db(),
            g.user["id"],
            form.get("teacher_id", ""),
            form.get("name", ""),
            form.get("department", ""),
            form.get("password", ""),
        )
    except AdminError as exc:
        flash(exc.message, "error")
    else:
        flash("教师账号已创建。", "success")
    return redirect(url_for("admin.users"))


@bp.route("/users/<role>/<user_id>/edit", methods=["GET", "POST"])
@roles_required("admin")
def edit_user(role: str, user_id: str):
    if role not in ("student", "teacher"):
        abort(404)
    db = get_db()
    user = find_user(db, role, user_id)
    if user is None:
        abort(404)
    if request.method == "POST":
        form = request.form
        try:
            if role == "student":
                admin_service.update_student(
                    db,
                    g.user["id"],
                    user_id,
                    form.get("name", ""),
                    form.get("class_name", ""),
                    form.get("max_credits", 25),
                )
            else:
                admin_service.update_teacher(
                    db, g.user["id"], user_id, form.get("name", ""), form.get("department", "")
                )
        except AdminError as exc:
            flash(exc.message, "error")
        else:
            flash("账号信息已更新。", "success")
            return redirect(url_for("admin.users"))
    return render_template("admin/user_form.html", role=role, user=user)


@bp.route("/users/<role>/<user_id>/delete", methods=["POST"])
@roles_required("admin")
def delete_user(role: str, user_id: str):
    if role not in ("student", "teacher"):
        abort(404)
    try:
        if role == "student":
            admin_service.delete_student(get_db(), g.user["id"], user_id)
        else:
            admin_service.delete_teacher(get_db(), g.user["id"], user_id)
    except AdminError as exc:
        flash(exc.message, "error")
    else:
        flash("账号已删除。", "success")
    return redirect(url_for("admin.users"))


@bp.route("/users/<role>/<user_id>/reset-password", methods=["POST"])
@roles_required("admin")
def reset_password(role: str, user_id: str):
    if role not in ("student", "teacher"):
        abort(404)
    try:
        admin_service.reset_password(get_db(), g.user["id"], role, user_id, "123456")
    except AdminError as exc:
        flash(exc.message, "error")
    else:
        flash("密码已重置为 123456，请提醒用户尽快修改。", "success")
    return redirect(url_for("admin.users"))


# ---------- 课程管理 ----------
@bp.route("/courses")
@roles_required("admin")
def courses():
    db = get_db()
    return render_template(
        "admin/courses.html",
        courses=list_all_courses(db),
        teachers=admin_service.list_teachers(db),
    )


@bp.route("/courses/add", methods=["POST"])
@roles_required("admin")
def add_course():
    try:
        admin_service.create_course(get_db(), g.user["id"], request.form)
    except AdminError as exc:
        flash(exc.message, "error")
    else:
        flash("课程已创建。", "success")
    return redirect(url_for("admin.courses"))


@bp.route("/courses/<course_id>/edit", methods=["GET", "POST"])
@roles_required("admin")
def edit_course(course_id: str):
    db = get_db()
    course = get_course(db, course_id)
    if course is None:
        abort(404)
    if request.method == "POST":
        try:
            admin_service.update_course(db, g.user["id"], course_id, request.form)
        except AdminError as exc:
            flash(exc.message, "error")
        else:
            flash("课程信息已更新。", "success")
            return redirect(url_for("admin.courses"))
    return render_template(
        "admin/course_form.html", course=course, teachers=admin_service.list_teachers(db)
    )


@bp.route("/courses/<course_id>/delete", methods=["POST"])
@roles_required("admin")
def delete_course(course_id: str):
    try:
        admin_service.delete_course(get_db(), g.user["id"], course_id)
    except AdminError as exc:
        flash(exc.message, "error")
    else:
        flash("课程已删除。", "success")
    return redirect(url_for("admin.courses"))


# ---------- 选课时间窗 ----------
@bp.route("/window", methods=["GET", "POST"])
@roles_required("admin")
def window():
    db = get_db()
    if request.method == "POST":
        try:
            start = parse_window_time(request.form.get("start", ""))
            end = parse_window_time(request.form.get("end", ""))
            admin_service.set_window(db, g.user["id"], start, end)
        except (ValueError, AdminError) as exc:
            flash(getattr(exc, "message", str(exc)), "error")
        else:
            flash("选课时间窗已保存。", "success")
            return redirect(url_for("admin.window"))
    current = window_for(db)
    return render_template(
        "admin/window.html",
        window=current,
        window_open=current.is_open(datetime.now()),
        start_value=current.start.strftime("%Y-%m-%dT%H:%M") if current.start else "",
        end_value=current.end.strftime("%Y-%m-%dT%H:%M") if current.end else "",
    )


# ---------- 统计、导出、日志 ----------
@bp.route("/stats")
@roles_required("admin")
def stats():
    return render_template("admin/stats.html", stats=admin_service.statistics(get_db()))


@bp.route("/export/<course_id>")
@roles_required("admin")
def export(course_id: str):
    db = get_db()
    try:
        content = admin_service.export_roster_xlsx(db, course_id)
    except AdminError as exc:
        flash(exc.message, "error")
        return redirect(url_for("admin.stats"))
    admin_service.add_log(db, "admin", g.user["id"], "导出名单", f"导出课程 {course_id} 选课名单")
    return send_file(
        BytesIO(content),
        as_attachment=True,
        download_name=f"roster_{course_id}.xlsx",
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


@bp.route("/logs")
@roles_required("admin")
def logs():
    return render_template("admin/logs.html", logs=admin_service.recent_logs(get_db(), 500))
