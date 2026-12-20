"""选课业务的数据访问层。

核心写操作（占名额、写选课记录、写日志）在同一个 BEGIN IMMEDIATE 事务内完成，
避免并发提交导致超员或重复选课。
"""

from __future__ import annotations

import sqlite3
from datetime import datetime
from typing import Protocol

from .errors import EnrollmentError
from .models import Course, SelectionWindow, format_time, parse_window_time


class EnrollmentRepository(Protocol):
    def get_window(self) -> SelectionWindow: ...
    def get_course(self, course_id: str) -> Course | None: ...
    def get_enrolled_courses(self, student_id: str) -> list[Course]: ...
    def is_enrolled(self, student_id: str, course_id: str) -> bool: ...
    def get_credit_limit(self, student_id: str) -> float: ...
    def reserve_enrollment(self, student_id: str, course_id: str, now: datetime) -> str: ...
    def release_enrollment(self, student_id: str, course_id: str, now: datetime) -> bool: ...


class SqliteEnrollmentRepository:
    def __init__(self, db: sqlite3.Connection):
        self.db = db

    # ---------- 查询 ----------
    def get_window(self) -> SelectionWindow:
        rows = self.db.execute(
            "SELECT key, value FROM system_config "
            "WHERE key IN ('selection_start', 'selection_end')"
        ).fetchall()
        config = {row["key"]: row["value"] for row in rows}
        try:
            start = parse_window_time(config["selection_start"])
            end = parse_window_time(config["selection_end"])
        except (KeyError, ValueError):
            return SelectionWindow(None, None)
        return SelectionWindow(start, end)

    def _course_from_row(self, row: sqlite3.Row) -> Course:
        return Course(
            course_id=row["course_id"],
            course_name=row["course_name"],
            credit=float(row["credit"]),
            teacher_id=row["teacher_id"],
            weekday=int(row["weekday"]),
            start_period=int(row["start_period"]),
            end_period=int(row["end_period"]),
            classroom=row["classroom"] or "",
            max_capacity=int(row["max_capacity"]),
            current_count=int(row["current_count"]),
            active=int(row["active"]),
            teacher_name=row["teacher_name"] if "teacher_name" in row.keys() else "",
        )

    def get_course(self, course_id: str) -> Course | None:
        row = self.db.execute(
            "SELECT c.*, t.name AS teacher_name FROM course c "
            "JOIN teacher t ON t.teacher_id = c.teacher_id "
            "WHERE c.course_id = ?",
            (course_id,),
        ).fetchone()
        return self._course_from_row(row) if row else None

    def get_enrolled_courses(self, student_id: str) -> list[Course]:
        rows = self.db.execute(
            "SELECT c.*, t.name AS teacher_name FROM enrollment e "
            "JOIN course c ON c.course_id = e.course_id "
            "JOIN teacher t ON t.teacher_id = c.teacher_id "
            "WHERE e.student_id = ? ORDER BY c.weekday, c.start_period",
            (student_id,),
        ).fetchall()
        return [self._course_from_row(row) for row in rows]

    def is_enrolled(self, student_id: str, course_id: str) -> bool:
        row = self.db.execute(
            "SELECT 1 FROM enrollment WHERE student_id = ? AND course_id = ?",
            (student_id, course_id),
        ).fetchone()
        return row is not None

    def get_credit_limit(self, student_id: str) -> float:
        row = self.db.execute(
            "SELECT max_credits FROM student WHERE student_id = ?", (student_id,)
        ).fetchone()
        if row is None:
            raise EnrollmentError("STUDENT_NOT_FOUND", "学生账号不存在。")
        return float(row["max_credits"])

    # ---------- 写操作 ----------
    def _insert_log(
        self, actor_type: str, actor_id: str, action: str, detail: str, now: datetime
    ) -> sqlite3.Cursor:
        return self.db.execute(
            "INSERT INTO operation_log(actor_type, actor_id, action, detail, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (actor_type, actor_id, action, detail, format_time(now)),
        )

    def reserve_enrollment(self, student_id: str, course_id: str, now: datetime) -> str:
        """原子占名额并写入选课记录；返回 ok / full / duplicate / unavailable。"""
        course_name = course_id
        try:
            self.db.execute("BEGIN IMMEDIATE")
            row = self.db.execute(
                "SELECT course_name, active FROM course WHERE course_id = ?", (course_id,)
            ).fetchone()
            if row is None or int(row["active"]) != 1:
                self.db.rollback()
                return "unavailable"
            course_name = row["course_name"]
            updated = self.db.execute(
                "UPDATE course SET current_count = current_count + 1 "
                "WHERE course_id = ? AND active = 1 AND current_count < max_capacity",
                (course_id,),
            )
            if updated.rowcount == 0:
                self.db.rollback()
                return "full"
            self.db.execute(
                "INSERT INTO enrollment(student_id, course_id, created_at) VALUES (?, ?, ?)",
                (student_id, course_id, format_time(now)),
            )
            self._insert_log(
                "student",
                student_id,
                "选课",
                f"选课成功：{course_id} {course_name}",
                now,
            )
            self.db.commit()
            return "ok"
        except sqlite3.IntegrityError:
            self.db.rollback()
            return "duplicate"
        except Exception:
            self.db.rollback()
            raise

    def release_enrollment(self, student_id: str, course_id: str, now: datetime) -> bool:
        """原子删除选课记录并释放名额。"""
        course_name = course_id
        try:
            self.db.execute("BEGIN IMMEDIATE")
            row = self.db.execute(
                "SELECT c.course_name FROM enrollment e "
                "JOIN course c ON c.course_id = e.course_id "
                "WHERE e.student_id = ? AND e.course_id = ?",
                (student_id, course_id),
            ).fetchone()
            if row is None:
                self.db.rollback()
                return False
            course_name = row["course_name"]
            deleted = self.db.execute(
                "DELETE FROM enrollment WHERE student_id = ? AND course_id = ?",
                (student_id, course_id),
            )
            if deleted.rowcount == 0:
                self.db.rollback()
                return False
            self.db.execute(
                "UPDATE course SET current_count = "
                "CASE WHEN current_count > 0 THEN current_count - 1 ELSE 0 END "
                "WHERE course_id = ?",
                (course_id,),
            )
            self._insert_log(
                "student",
                student_id,
                "退课",
                f"退课成功：{course_id} {course_name}",
                now,
            )
            self.db.commit()
            return True
        except Exception:
            self.db.rollback()
            raise
