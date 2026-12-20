"""演示数据（seed.py 与测试共用）。"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta

from .models import format_time
from .services.auth_service import hash_password

PASSWORDS = {
    "admin": ("admin123", "教务处管理员"),
    "student": ("stu123", "演示学生"),
    "teacher": ("teach123", "演示教师"),
}

STUDENTS = [
    ("2024102058", "梁达锋", "密码科学与技术1班", 25),
    ("2024102059", "陈晨", "密码科学与技术1班", 25),
    ("2024102060", "王悦", "密码科学与技术2班", 25),
    ("2024102061", "赵磊", "网络空间安全1班", 25),
]

TEACHERS = [
    ("T1001", "张明", "计算机学院"),
    ("T1002", "李华", "网络空间安全学院"),
]

COURSES = [
    ("C001", "软件工程", 3.0, "T1001", 1, 1, 2, "教101", 40),
    ("C002", "数据结构", 4.0, "T1002", 1, 3, 4, "教102", 45),
    ("C003", "操作系统", 3.5, "T1001", 2, 1, 2, "教201", 35),
    ("C004", "计算机网络", 3.0, "T1002", 3, 3, 4, "教202", 40),
    ("C005", "数据库原理", 3.0, "T1001", 4, 5, 6, "教301", 30),
    ("C006", "人工智能导论", 2.0, "T1002", 1, 1, 2, "教103", 50),
    ("C007", "密码学", 3.0, "T1001", 5, 3, 4, "教302", 2),
    ("C008", "大学英语", 2.0, "T1002", 2, 3, 4, "教104", 45),
    ("C009", "编译原理", 3.0, "T1002", 1, 3, 4, "教105", 30),
]

ENROLLMENTS = [
    ("2024102058", "C002", 88.0),
    ("2024102058", "C005", 92.0),
    ("2024102058", "C007", None),
    ("2024102059", "C001", 85.0),
    ("2024102059", "C004", 90.0),
    ("2024102059", "C008", 78.0),
    ("2024102059", "C007", 81.0),
    ("2024102060", "C002", 76.0),
    ("2024102060", "C006", 80.0),
    ("2024102061", "C003", None),
    ("2024102061", "C008", 83.0),
]


def populate(
    db: sqlite3.Connection,
    now: datetime | None = None,
    hash_method: str | None = None,
) -> None:
    """写入演示数据；调用前应保证数据库为空。"""
    now = now or datetime.now()
    student_hash = hash_password(PASSWORDS["student"][0], hash_method)
    teacher_hash = hash_password(PASSWORDS["teacher"][0], hash_method)
    admin_hash = hash_password(PASSWORDS["admin"][0], hash_method)

    db.execute(
        "INSERT INTO admin(admin_id, name, password_hash) VALUES (?, ?, ?)",
        ("admin", PASSWORDS["admin"][1], admin_hash),
    )
    for teacher_id, name, department in TEACHERS:
        db.execute(
            "INSERT INTO teacher(teacher_id, name, password_hash, department) VALUES (?, ?, ?, ?)",
            (teacher_id, name, teacher_hash, department),
        )
    for student_id, name, class_name, max_credits in STUDENTS:
        db.execute(
            "INSERT INTO student(student_id, name, password_hash, class_name, max_credits) "
            "VALUES (?, ?, ?, ?, ?)",
            (student_id, name, student_hash, class_name, max_credits),
        )
    for course_id, name, credit, teacher_id, weekday, start, end, room, capacity in COURSES:
        db.execute(
            "INSERT INTO course(course_id, course_name, credit, teacher_id, weekday, "
            "start_period, end_period, classroom, max_capacity, current_count, active) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 1)",
            (course_id, name, credit, teacher_id, weekday, start, end, room, capacity),
        )

    base = now - timedelta(days=3)
    for offset, (student_id, course_id, score) in enumerate(ENROLLMENTS):
        created = base + timedelta(hours=offset)
        db.execute(
            "INSERT INTO enrollment(student_id, course_id, score, created_at) "
            "VALUES (?, ?, ?, ?)",
            (student_id, course_id, score, format_time(created)),
        )
    db.execute(
        "UPDATE course SET current_count = "
        "(SELECT COUNT(*) FROM enrollment e WHERE e.course_id = course.course_id)"
    )

    start = (now - timedelta(days=1)).strftime("%Y-%m-%d %H:%M")
    end = (now + timedelta(days=30)).strftime("%Y-%m-%d %H:%M")
    db.execute(
        "INSERT INTO system_config(key, value) VALUES ('selection_start', ?), "
        "('selection_end', ?)",
        (start, end),
    )
    db.execute(
        "INSERT INTO operation_log(actor_type, actor_id, action, detail, created_at) "
        "VALUES ('admin', 'admin', '系统初始化', '导入演示数据', ?)",
        (format_time(now),),
    )
