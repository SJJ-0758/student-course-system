"""管理员业务：账号、课程、时间窗、统计、导出与日志。"""

from __future__ import annotations

import sqlite3
from datetime import datetime
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

from ..errors import AdminError
from ..models import format_time
from .auth_service import ROLE_TABLES, hash_password

WEEKDAY_NAMES = {1: "周一", 2: "周二", 3: "周三", 4: "周四", 5: "周五", 6: "周六", 7: "周日"}


# ---------- 日志 ----------
def add_log(
    db: sqlite3.Connection,
    actor_type: str,
    actor_id: str,
    action: str,
    detail: str = "",
) -> None:
    db.execute(
        "INSERT INTO operation_log(actor_type, actor_id, action, detail, created_at) "
        "VALUES (?, ?, ?, ?, ?)",
        (actor_type, actor_id, action, detail, format_time(datetime.now())),
    )


def recent_logs(db: sqlite3.Connection, limit: int = 200) -> list[dict]:
    rows = db.execute(
        "SELECT * FROM operation_log ORDER BY log_id DESC LIMIT ?", (limit,)
    ).fetchall()
    return [dict(row) for row in rows]


# ---------- 账号 ----------
def list_students(db: sqlite3.Connection) -> list[dict]:
    return [
        dict(row)
        for row in db.execute(
            "SELECT s.student_id, s.name, s.class_name, s.max_credits, "
            "(SELECT COUNT(*) FROM enrollment e WHERE e.student_id = s.student_id) AS enrolled_count "
            "FROM student s ORDER BY s.student_id"
        ).fetchall()
    ]


def list_teachers(db: sqlite3.Connection) -> list[dict]:
    return [
        dict(row)
        for row in db.execute(
            "SELECT t.teacher_id, t.name, t.department, "
            "(SELECT COUNT(*) FROM course c WHERE c.teacher_id = t.teacher_id) AS course_count "
            "FROM teacher t ORDER BY t.teacher_id"
        ).fetchall()
    ]


def _check_password(password: str) -> None:
    if not password or len(password) < 6:
        raise AdminError("WEAK_PASSWORD", "密码长度不能少于 6 位。")


def create_student(
    db: sqlite3.Connection,
    actor_id: str,
    student_id: str,
    name: str,
    class_name: str,
    max_credits: float,
    password: str,
) -> None:
    student_id, name = student_id.strip(), name.strip()
    if not student_id or not name:
        raise AdminError("INVALID_INPUT", "学号和姓名不能为空。")
    _check_password(password)
    try:
        max_credits = float(max_credits)
    except (TypeError, ValueError) as exc:
        raise AdminError("INVALID_INPUT", "学分上限必须是数字。") from exc
    if max_credits <= 0:
        raise AdminError("INVALID_INPUT", "学分上限必须大于 0。")
    if db.execute("SELECT 1 FROM student WHERE student_id = ?", (student_id,)).fetchone():
        raise AdminError("DUPLICATE_USER", "该学号已存在。")
    db.execute(
        "INSERT INTO student(student_id, name, password_hash, class_name, max_credits) "
        "VALUES (?, ?, ?, ?, ?)",
        (student_id, name, hash_password(password), class_name.strip(), max_credits),
    )
    add_log(db, "admin", actor_id, "新增学生账号", f"{student_id} {name}")


def update_student(
    db: sqlite3.Connection,
    actor_id: str,
    student_id: str,
    name: str,
    class_name: str,
    max_credits: float,
) -> None:
    row = db.execute("SELECT * FROM student WHERE student_id = ?", (student_id,)).fetchone()
    if row is None:
        raise AdminError("NOT_FOUND", "学生账号不存在。")
    try:
        max_credits = float(max_credits)
    except (TypeError, ValueError) as exc:
        raise AdminError("INVALID_INPUT", "学分上限必须是数字。") from exc
    if max_credits <= 0:
        raise AdminError("INVALID_INPUT", "学分上限必须大于 0。")
    name = name.strip()
    if not name:
        raise AdminError("INVALID_INPUT", "姓名不能为空。")
    db.execute(
        "UPDATE student SET name = ?, class_name = ?, max_credits = ? WHERE student_id = ?",
        (name, class_name.strip(), max_credits, student_id),
    )
    add_log(db, "admin", actor_id, "编辑学生账号", f"{student_id} {name}")


def delete_student(db: sqlite3.Connection, actor_id: str, student_id: str) -> None:
    row = db.execute("SELECT name FROM student WHERE student_id = ?", (student_id,)).fetchone()
    if row is None:
        raise AdminError("NOT_FOUND", "学生账号不存在。")
    count = db.execute(
        "SELECT COUNT(*) AS n FROM enrollment WHERE student_id = ?", (student_id,)
    ).fetchone()["n"]
    if count:
        raise AdminError("IN_USE", f"该学生仍有 {count} 条选课记录，请先退课后再删除。")
    db.execute("DELETE FROM student WHERE student_id = ?", (student_id,))
    add_log(db, "admin", actor_id, "删除学生账号", f"{student_id} {row['name']}")


def create_teacher(
    db: sqlite3.Connection,
    actor_id: str,
    teacher_id: str,
    name: str,
    department: str,
    password: str,
) -> None:
    teacher_id, name = teacher_id.strip(), name.strip()
    if not teacher_id or not name:
        raise AdminError("INVALID_INPUT", "工号和姓名不能为空。")
    _check_password(password)
    if db.execute("SELECT 1 FROM teacher WHERE teacher_id = ?", (teacher_id,)).fetchone():
        raise AdminError("DUPLICATE_USER", "该工号已存在。")
    db.execute(
        "INSERT INTO teacher(teacher_id, name, password_hash, department) VALUES (?, ?, ?, ?)",
        (teacher_id, name, hash_password(password), department.strip()),
    )
    add_log(db, "admin", actor_id, "新增教师账号", f"{teacher_id} {name}")


def update_teacher(
    db: sqlite3.Connection,
    actor_id: str,
    teacher_id: str,
    name: str,
    department: str,
) -> None:
    if db.execute("SELECT 1 FROM teacher WHERE teacher_id = ?", (teacher_id,)).fetchone() is None:
        raise AdminError("NOT_FOUND", "教师账号不存在。")
    name = name.strip()
    if not name:
        raise AdminError("INVALID_INPUT", "姓名不能为空。")
    db.execute(
        "UPDATE teacher SET name = ?, department = ? WHERE teacher_id = ?",
        (name, department.strip(), teacher_id),
    )
    add_log(db, "admin", actor_id, "编辑教师账号", f"{teacher_id} {name}")


def delete_teacher(db: sqlite3.Connection, actor_id: str, teacher_id: str) -> None:
    row = db.execute("SELECT name FROM teacher WHERE teacher_id = ?", (teacher_id,)).fetchone()
    if row is None:
        raise AdminError("NOT_FOUND", "教师账号不存在。")
    count = db.execute(
        "SELECT COUNT(*) AS n FROM course WHERE teacher_id = ?", (teacher_id,)
    ).fetchone()["n"]
    if count:
        raise AdminError("IN_USE", f"该教师仍负责 {count} 门课程，请先调整课程后再删除。")
    db.execute("DELETE FROM teacher WHERE teacher_id = ?", (teacher_id,))
    add_log(db, "admin", actor_id, "删除教师账号", f"{teacher_id} {row['name']}")


def reset_password(
    db: sqlite3.Connection, actor_id: str, role: str, user_id: str, new_password: str = "123456"
) -> None:
    if role not in ROLE_TABLES:
        raise AdminError("INVALID_ROLE", "角色无效。")
    _check_password(new_password)
    table, pk = ROLE_TABLES[role]
    if db.execute(f"SELECT 1 FROM {table} WHERE {pk} = ?", (user_id,)).fetchone() is None:
        raise AdminError("NOT_FOUND", "账号不存在。")
    db.execute(
        f"UPDATE {table} SET password_hash = ? WHERE {pk} = ?",
        (hash_password(new_password), user_id),
    )
    add_log(db, "admin", actor_id, "重置密码", f"{role}:{user_id} 密码已重置")


# ---------- 课程 ----------
def _parse_course_form(form) -> dict:
    try:
        credit = float(form.get("credit", ""))
        weekday = int(form.get("weekday", ""))
        start_period = int(form.get("start_period", ""))
        end_period = int(form.get("end_period", ""))
        max_capacity = int(form.get("max_capacity", ""))
    except (TypeError, ValueError) as exc:
        raise AdminError("INVALID_INPUT", "学分、星期、节次、容量必须填写数字。") from exc
    course_id = (form.get("course_id") or "").strip()
    course_name = (form.get("course_name") or "").strip()
    teacher_id = (form.get("teacher_id") or "").strip()
    classroom = (form.get("classroom") or "").strip()
    if not course_id or not course_name:
        raise AdminError("INVALID_INPUT", "课程号和课程名不能为空。")
    if credit <= 0:
        raise AdminError("INVALID_INPUT", "学分必须大于 0。")
    if weekday not in WEEKDAY_NAMES:
        raise AdminError("INVALID_INPUT", "星期必须在 1-7 之间。")
    if not (1 <= start_period <= 12 and 1 <= end_period <= 12):
        raise AdminError("INVALID_INPUT", "节次必须在 1-12 之间。")
    if end_period < start_period:
        raise AdminError("INVALID_INPUT", "结束节次不能早于开始节次。")
    if max_capacity <= 0:
        raise AdminError("INVALID_INPUT", "最大容量必须大于 0。")
    if not teacher_id:
        raise AdminError("INVALID_INPUT", "请选择授课教师。")
    return {
        "course_id": course_id,
        "course_name": course_name,
        "credit": credit,
        "teacher_id": teacher_id,
        "weekday": weekday,
        "start_period": start_period,
        "end_period": end_period,
        "classroom": classroom,
        "max_capacity": max_capacity,
    }


def create_course(db: sqlite3.Connection, actor_id: str, form) -> None:
    data = _parse_course_form(form)
    if db.execute("SELECT 1 FROM course WHERE course_id = ?", (data["course_id"],)).fetchone():
        raise AdminError("DUPLICATE_COURSE", "课程号已存在。")
    if not db.execute(
        "SELECT 1 FROM teacher WHERE teacher_id = ?", (data["teacher_id"],)
    ).fetchone():
        raise AdminError("TEACHER_NOT_FOUND", "授课教师不存在。")
    db.execute(
        "INSERT INTO course(course_id, course_name, credit, teacher_id, weekday, "
        "start_period, end_period, classroom, max_capacity, current_count, active) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 1)",
        (
            data["course_id"],
            data["course_name"],
            data["credit"],
            data["teacher_id"],
            data["weekday"],
            data["start_period"],
            data["end_period"],
            data["classroom"],
            data["max_capacity"],
        ),
    )
    add_log(
        db,
        "admin",
        actor_id,
        "新增课程",
        f"{data['course_id']} {data['course_name']} 容量{data['max_capacity']}",
    )


def update_course(db: sqlite3.Connection, actor_id: str, course_id: str, form) -> None:
    old = db.execute("SELECT * FROM course WHERE course_id = ?", (course_id,)).fetchone()
    if old is None:
        raise AdminError("NOT_FOUND", "课程不存在。")
    data = _parse_course_form({**dict(old), **dict(form), "course_id": course_id})
    if not db.execute(
        "SELECT 1 FROM teacher WHERE teacher_id = ?", (data["teacher_id"],)
    ).fetchone():
        raise AdminError("TEACHER_NOT_FOUND", "授课教师不存在。")
    if data["max_capacity"] < old["current_count"]:
        raise AdminError(
            "INVALID_INPUT",
            f"最大容量不能小于当前已选人数（{old['current_count']}）。",
        )
    db.execute(
        "UPDATE course SET course_name = ?, credit = ?, teacher_id = ?, weekday = ?, "
        "start_period = ?, end_period = ?, classroom = ?, max_capacity = ? "
        "WHERE course_id = ?",
        (
            data["course_name"],
            data["credit"],
            data["teacher_id"],
            data["weekday"],
            data["start_period"],
            data["end_period"],
            data["classroom"],
            data["max_capacity"],
            course_id,
        ),
    )
    add_log(db, "admin", actor_id, "编辑课程", f"{course_id} {data['course_name']}")


def delete_course(db: sqlite3.Connection, actor_id: str, course_id: str) -> None:
    row = db.execute("SELECT course_name FROM course WHERE course_id = ?", (course_id,)).fetchone()
    if row is None:
        raise AdminError("NOT_FOUND", "课程不存在。")
    count = db.execute(
        "SELECT COUNT(*) AS n FROM enrollment WHERE course_id = ?", (course_id,)
    ).fetchone()["n"]
    if count:
        raise AdminError("IN_USE", f"该课程已有 {count} 名学生选课，不能直接删除。")
    db.execute("DELETE FROM course WHERE course_id = ?", (course_id,))
    add_log(db, "admin", actor_id, "删除课程", f"{course_id} {row['course_name']}")


# ---------- 选课时间窗 ----------
def set_window(db: sqlite3.Connection, actor_id: str, start: datetime, end: datetime) -> None:
    if end <= start:
        raise AdminError("INVALID_INPUT", "结束时间必须晚于开始时间。")
    for key, value in (
        ("selection_start", start.strftime("%Y-%m-%d %H:%M")),
        ("selection_end", end.strftime("%Y-%m-%d %H:%M")),
    ):
        db.execute(
            "INSERT INTO system_config(key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )
    add_log(
        db,
        "admin",
        actor_id,
        "设置选课时间",
        f"{start:%Y-%m-%d %H:%M} 至 {end:%Y-%m-%d %H:%M}",
    )


# ---------- 统计与导出 ----------
def statistics(db: sqlite3.Connection) -> dict:
    courses = [
        dict(row)
        for row in db.execute(
            "SELECT c.*, t.name AS teacher_name FROM course c "
            "JOIN teacher t ON t.teacher_id = c.teacher_id "
            "ORDER BY c.weekday, c.start_period, c.course_id"
        ).fetchall()
    ]
    for item in courses:
        item["remaining"] = max(0, item["max_capacity"] - item["current_count"])
        item["is_full"] = item["remaining"] == 0
        item["weekday_label"] = WEEKDAY_NAMES.get(item["weekday"], f"周{item['weekday']}")
    total_enrollments = db.execute("SELECT COUNT(*) AS n FROM enrollment").fetchone()["n"]
    full_count = sum(1 for item in courses if item["is_full"])
    return {
        "courses": courses,
        "total_courses": len(courses),
        "total_enrollments": total_enrollments,
        "full_count": full_count,
        "total_students": db.execute("SELECT COUNT(*) AS n FROM student").fetchone()["n"],
        "total_teachers": db.execute("SELECT COUNT(*) AS n FROM teacher").fetchone()["n"],
    }


def export_roster_xlsx(db: sqlite3.Connection, course_id: str) -> bytes:
    from .course_service import get_course, roster

    course = get_course(db, course_id)
    if course is None:
        raise AdminError("NOT_FOUND", "课程不存在。")
    students = roster(db, course_id)

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "选课名单"
    sheet.append([f"{course['course_id']} {course['course_name']} 选课名单"])
    sheet.merge_cells(start_row=1, start_column=1, end_row=1, end_column=5)
    sheet["A1"].font = Font(bold=True, size=14)
    sheet.append(
        [
            f"授课教师：{course['teacher_name']}",
            f"时间：{WEEKDAY_NAMES.get(course['weekday'], '')} 第{course['start_period']}-{course['end_period']}节",
            f"地点：{course.get('classroom') or ''}",
            f"已选/容量：{course['current_count']}/{course['max_capacity']}",
            "",
        ]
    )
    sheet.append(["学号", "姓名", "班级", "成绩", "选课时间"])
    header_row = sheet[3]
    fill = PatternFill("solid", fgColor="DDEBF7")
    for cell in header_row:
        cell.font = Font(bold=True)
        cell.fill = fill
    for student in students:
        sheet.append(
            [
                student["student_id"],
                student["name"],
                student["class_name"],
                student["score"] if student["score"] is not None else "",
                student["created_at"],
            ]
        )
    widths = {"A": 16, "B": 12, "C": 20, "D": 10, "E": 22}
    for column, width in widths.items():
        sheet.column_dimensions[column].width = width
    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()
