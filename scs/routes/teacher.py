"""教师业务（FR201~FR202）。"""

from __future__ import annotations

from flask import Blueprint, abort, g, render_template

from ..auth import roles_required
from ..db import get_db
from ..services.course_service import get_course, roster, teacher_courses

bp = Blueprint("teacher", __name__, url_prefix="/teacher")


@bp.route("/")
@roles_required("teacher")
def courses():
    rows = teacher_courses(get_db(), g.user["id"])
    return render_template("teacher/courses.html", rows=rows)


@bp.route("/course/<course_id>/students")
@roles_required("teacher")
def course_students(course_id: str):
    db = get_db()
    course = get_course(db, course_id)
    if course is None:
        abort(404)
    if course["teacher_id"] != g.user["id"]:
        abort(403)
    students = roster(db, course_id)
    return render_template("teacher/roster.html", course=course, students=students)
