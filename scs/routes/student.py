"""学生业务（FR101~FR105）。"""

from __future__ import annotations

from flask import Blueprint, flash, g, redirect, render_template, request, url_for

from ..auth import roles_required
from ..db import get_db
from ..errors import EnrollmentError
from ..repository import SqliteEnrollmentRepository
from ..services.course_service import (
    student_courses_view,
    student_grades,
    student_schedule,
)
from ..services.enrollment_service import EnrollmentService

bp = Blueprint("student", __name__, url_prefix="/student")


def _service() -> EnrollmentService:
    return EnrollmentService(SqliteEnrollmentRepository(get_db()))


@bp.route("/")
@roles_required("student")
def courses():
    view = student_courses_view(get_db(), g.user["id"])
    return render_template("student/courses.html", **view)


@bp.route("/enroll", methods=["POST"])
@roles_required("student")
def enroll():
    course_id = (request.form.get("course_id") or "").strip()
    try:
        course = _service().enroll(g.user["id"], course_id)
    except EnrollmentError as exc:
        flash(exc.message, "error")
    else:
        flash(f"选课成功：《{course.course_name}》", "success")
    return redirect(url_for("student.courses"))


@bp.route("/drop", methods=["POST"])
@roles_required("student")
def drop():
    course_id = (request.form.get("course_id") or "").strip()
    try:
        _service().drop(g.user["id"], course_id)
    except EnrollmentError as exc:
        flash(exc.message, "error")
    else:
        flash("退课成功，名额已释放。", "success")
    return redirect(url_for("student.courses"))


@bp.route("/schedule")
@roles_required("student")
def schedule():
    rows = student_schedule(get_db(), g.user["id"])
    return render_template("student/schedule.html", rows=rows)


@bp.route("/grades")
@roles_required("student")
def grades():
    rows = student_grades(get_db(), g.user["id"])
    return render_template("student/grades.html", rows=rows)
