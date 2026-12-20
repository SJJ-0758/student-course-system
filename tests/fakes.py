from __future__ import annotations

from collections import defaultdict
from dataclasses import replace
from datetime import datetime

from scs.errors import EnrollmentError
from scs.models import Course, SelectionWindow


def make_course(
    course_id: str = "C1",
    *,
    name: str | None = None,
    weekday: int = 1,
    start: int = 1,
    end: int = 2,
    credit: float = 3.0,
    capacity: int = 40,
    count: int = 0,
    active: int = 1,
) -> Course:
    return Course(
        course_id=course_id,
        course_name=name or f"课程{course_id}",
        credit=credit,
        teacher_id="T1",
        weekday=weekday,
        start_period=start,
        end_period=end,
        classroom="教101",
        max_capacity=capacity,
        current_count=count,
        active=active,
        teacher_name="张老师",
    )


class FakeEnrollmentRepository:
    """内存版仓储，用于单元测试选课规则，不依赖数据库。"""

    def __init__(self, start: datetime | None, end: datetime | None):
        self.window = SelectionWindow(start, end)
        self.courses: dict[str, Course] = {}
        self.enrollments: dict[str, set[str]] = defaultdict(set)
        self.credit_limits: dict[str, float] = {}
        self.logs: list[tuple[str, str]] = []
        self.reserve_result: str | None = None
        self.release_result: bool | None = None

    # 测试数据准备
    def add_student(self, student_id: str, limit: float = 25) -> None:
        self.credit_limits[student_id] = float(limit)

    def add_course(self, course: Course) -> None:
        self.courses[course.course_id] = course

    def select(self, student_id: str, course: Course) -> None:
        self.enrollments[student_id].add(course.course_id)
        self.courses[course.course_id] = replace(
            course, current_count=course.current_count + 1
        )
        self.logs.append(("选课", course.course_id))

    # 仓储协议
    def get_window(self) -> SelectionWindow:
        return self.window

    def get_course(self, course_id: str) -> Course | None:
        return self.courses.get(course_id)

    def get_enrolled_courses(self, student_id: str) -> list[Course]:
        return [
            self.courses[course_id]
            for course_id in self.enrollments.get(student_id, set())
            if course_id in self.courses
        ]

    def is_enrolled(self, student_id: str, course_id: str) -> bool:
        return course_id in self.enrollments.get(student_id, set())

    def get_credit_limit(self, student_id: str) -> float:
        if student_id not in self.credit_limits:
            raise EnrollmentError("STUDENT_NOT_FOUND", "学生账号不存在。")
        return self.credit_limits[student_id]

    def reserve_enrollment(self, student_id: str, course_id: str, now: datetime) -> str:
        if self.reserve_result is not None:
            return self.reserve_result
        course = self.courses.get(course_id)
        if course is None or not course.active:
            return "unavailable"
        if course_id in self.enrollments.get(student_id, set()):
            return "duplicate"
        if course.current_count >= course.max_capacity:
            return "full"
        self.courses[course_id] = replace(course, current_count=course.current_count + 1)
        self.enrollments[student_id].add(course_id)
        self.logs.append(("选课", course_id))
        return "ok"

    def release_enrollment(self, student_id: str, course_id: str, now: datetime) -> bool:
        if self.release_result is not None:
            return self.release_result
        if course_id not in self.enrollments.get(student_id, set()):
            return False
        self.enrollments[student_id].remove(course_id)
        course = self.courses[course_id]
        self.courses[course_id] = replace(
            course, current_count=max(0, course.current_count - 1)
        )
        self.logs.append(("退课", course_id))
        return True
