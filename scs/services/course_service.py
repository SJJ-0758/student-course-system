"""课程、课表、成绩与名单的查询服务。"""

from __future__ import annotations

import sqlite3
from datetime import datetime

from ..models import WEEKDAY_NAMES, SelectionWindow, times_overlap
from ..repository import SqliteEnrollmentRepository


def window_for(db: sqlite3.Connection) -> SelectionWindow:
    return SqliteEnrollmentRepository(db).get_window()


def list_all_courses(db: sqlite3.Connection) -> list[dict]:
    rows = db.execute(
        "SELECT c.*, t.name AS teacher_name FROM course c "
        "JOIN teacher t ON t.teacher_id = c.teacher_id "
        "ORDER BY c.weekday, c.start_period, c.course_id"
    ).fetchall()
    return [dict(row) for row in rows]


def get_course(db: sqlite3.Connection, course_id: str) -> dict | None:
    row = db.execute(
        "SELECT c.*, t.name AS teacher_name FROM course c "
        "JOIN teacher t ON t.teacher_id = c.teacher_id WHERE c.course_id = ?",
        (course_id,),
    ).fetchone()
    return dict(row) if row else None


def student_courses_view(
    db: sqlite3.Connection, student_id: str, now: datetime | None = None
) -> dict:
    """组合课程列表、已选状态和各类校验结果，供学生页面直接渲染。"""
    now = now or datetime.now()
    window = SqliteEnrollmentRepository(db).get_window()
    window_open = window.is_open(now)

    row = db.execute(
        "SELECT student_id, name, class_name, max_credits FROM student WHERE student_id = ?",
        (student_id,),
    ).fetchone()
    student = dict(row) if row else {}
    max_credits = float(student.get("max_credits", 0))

    course_rows = db.execute(
        "SELECT c.*, t.name AS teacher_name FROM course c "
        "JOIN teacher t ON t.teacher_id = c.teacher_id "
        "WHERE c.active = 1 ORDER BY c.weekday, c.start_period, c.course_id"
    ).fetchall()
    enrolled_rows = db.execute(
        "SELECT c.*, t.name AS teacher_name FROM enrollment e "
        "JOIN course c ON c.course_id = e.course_id "
        "JOIN teacher t ON t.teacher_id = c.teacher_id "
        "WHERE e.student_id = ? ORDER BY c.weekday, c.start_period",
        (student_id,),
    ).fetchall()
    selected = [dict(r) for r in enrolled_rows]
    selected_ids = {item["course_id"] for item in selected}
    total_credits = sum(float(item["credit"]) for item in selected)

    courses: list[dict] = []
    for raw in course_rows:
        item = dict(raw)
        item["weekday_label"] = WEEKDAY_NAMES.get(item["weekday"], f"周{item['weekday']}")
        item["time_label"] = f"{item['weekday_label']} 第{item['start_period']}-{item['end_period']}节"
        item["remaining"] = max(0, item["max_capacity"] - item["current_count"])
        item["selected"] = item["course_id"] in selected_ids
        item["conflict_courses"] = [
            other["course_name"]
            for other in selected
            if other["course_id"] != item["course_id"]
            and times_overlap(
                other["weekday"],
                other["start_period"],
                other["end_period"],
                item["weekday"],
                item["start_period"],
                item["end_period"],
            )
        ]
        item["credit_after"] = total_credits + float(item["credit"])
        item["credit_exceeded"] = item["credit_after"] > max_credits + 1e-9
        item["is_full"] = item["remaining"] <= 0

        if item["selected"]:
            item["status"] = "selected"
            item["status_label"] = "已选"
            item["status_reason"] = ""
        elif not window_open:
            item["status"] = "window_closed"
            item["status_label"] = "未开放"
            item["status_reason"] = "当前不在选课时间窗"
        elif item["is_full"]:
            item["status"] = "full"
            item["status_label"] = "已满"
            item["status_reason"] = "课程人数已满"
        elif item["conflict_courses"]:
            item["status"] = "conflict"
            item["status_label"] = "时间冲突"
            item["status_reason"] = "与已选《" + "》《".join(item["conflict_courses"]) + "》冲突"
        elif item["credit_exceeded"]:
            item["status"] = "credit"
            item["status_label"] = "学分超限"
            item["status_reason"] = (
                f"选后总学分 {item['credit_after']:g}，超过上限 {max_credits:g}"
            )
        else:
            item["status"] = "available"
            item["status_label"] = "可选"
            item["status_reason"] = ""
        courses.append(item)

    return {
        "student": student,
        "courses": courses,
        "selected": selected,
        "selected_count": len(selected),
        "selected_ids": selected_ids,
        "total_credits": total_credits,
        "max_credits": max_credits,
        "window": window,
        "window_open": window_open,
    }


def student_schedule(db: sqlite3.Connection, student_id: str) -> list[dict]:
    rows = db.execute(
        "SELECT c.course_id, c.course_name, c.credit, c.weekday, c.start_period, "
        "c.end_period, c.classroom, t.name AS teacher_name, e.score, e.created_at "
        "FROM enrollment e JOIN course c ON c.course_id = e.course_id "
        "JOIN teacher t ON t.teacher_id = c.teacher_id "
        "WHERE e.student_id = ? ORDER BY c.weekday, c.start_period, c.course_id",
        (student_id,),
    ).fetchall()
    result = []
    for row in rows:
        item = dict(row)
        item["weekday_label"] = WEEKDAY_NAMES.get(item["weekday"], f"周{item['weekday']}")
        item["time_label"] = f"{item['weekday_label']} 第{item['start_period']}-{item['end_period']}节"
        result.append(item)
    return result


def student_grades(db: sqlite3.Connection, student_id: str) -> list[dict]:
    rows = db.execute(
        "SELECT c.course_id, c.course_name, c.credit, t.name AS teacher_name, e.score "
        "FROM enrollment e JOIN course c ON c.course_id = e.course_id "
        "JOIN teacher t ON t.teacher_id = c.teacher_id "
        "WHERE e.student_id = ? ORDER BY c.course_id",
        (student_id,),
    ).fetchall()
    return [dict(row) for row in rows]


def teacher_courses(db: sqlite3.Connection, teacher_id: str) -> list[dict]:
    rows = db.execute(
        "SELECT c.*, t.name AS teacher_name FROM course c "
        "JOIN teacher t ON t.teacher_id = c.teacher_id "
        "WHERE c.teacher_id = ? ORDER BY c.weekday, c.start_period, c.course_id",
        (teacher_id,),
    ).fetchall()
    result = []
    for row in rows:
        item = dict(row)
        item["weekday_label"] = WEEKDAY_NAMES.get(item["weekday"], f"周{item['weekday']}")
        item["time_label"] = f"{item['weekday_label']} 第{item['start_period']}-{item['end_period']}节"
        result.append(item)
    return result


def roster(db: sqlite3.Connection, course_id: str) -> list[dict]:
    rows = db.execute(
        "SELECT e.student_id, s.name, s.class_name, e.score, e.created_at "
        "FROM enrollment e JOIN student s ON s.student_id = e.student_id "
        "WHERE e.course_id = ? ORDER BY e.student_id",
        (course_id,),
    ).fetchall()
    return [dict(row) for row in rows]
