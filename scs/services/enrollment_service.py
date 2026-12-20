"""选课核心业务规则（FR102/FR103）。

校验顺序：
1. 选课时间窗；
2. 课程存在且启用、未重复选课；
3. 容量；
4. 与已选课程的时间冲突；
5. 学分上限；
6. 原子占名额并写入选课记录。
"""

from __future__ import annotations

from datetime import datetime

from ..errors import EnrollmentError
from ..models import Course, SelectionWindow, times_overlap
from ..repository import EnrollmentRepository


class EnrollmentService:
    def __init__(self, repo: EnrollmentRepository):
        self.repo = repo

    def window(self) -> SelectionWindow:
        return self.repo.get_window()

    def _ensure_open(self, now: datetime, action: str) -> None:
        window = self.repo.get_window()
        if not window.is_set:
            raise EnrollmentError("SELECTION_CLOSED", f"管理员尚未设置选课时间，无法{action}。")
        if not window.is_open(now):
            raise EnrollmentError(
                "SELECTION_CLOSED",
                f"当前不在选课开放时间内（{window.text()}），无法{action}。",
            )

    def enroll(self, student_id: str, course_id: str, now: datetime | None = None) -> Course:
        now = now or datetime.now()
        self._ensure_open(now, "选课")

        course = self.repo.get_course(course_id)
        if course is None or not course.active:
            raise EnrollmentError("COURSE_NOT_FOUND", "课程不存在或已停用。")
        if self.repo.is_enrolled(student_id, course_id):
            raise EnrollmentError("ALREADY_ENROLLED", "你已选择该课程，不能重复选课。")
        if course.is_full:
            raise EnrollmentError("COURSE_FULL", f"课程《{course.course_name}》人数已满，选课失败。")

        selected = self.repo.get_enrolled_courses(student_id)
        conflicts = [
            item
            for item in selected
            if times_overlap(
                item.weekday,
                item.start_period,
                item.end_period,
                course.weekday,
                course.start_period,
                course.end_period,
            )
        ]
        if conflicts:
            names = "、".join(f"《{item.course_name}》" for item in conflicts)
            raise EnrollmentError(
                "TIME_CONFLICT",
                f"所选课程与已选课程 {names} 上课时间冲突。",
            )

        total_credits = sum(item.credit for item in selected) + course.credit
        limit = self.repo.get_credit_limit(student_id)
        if total_credits > limit + 1e-9:
            raise EnrollmentError(
                "CREDIT_LIMIT_EXCEEDED",
                f"选课后总学分为 {total_credits:g}，超过个人学分上限 {limit:g}。",
            )

        result = self.repo.reserve_enrollment(student_id, course_id, now)
        if result == "full":
            raise EnrollmentError("COURSE_FULL", f"课程《{course.course_name}》人数已满，选课失败。")
        if result == "duplicate":
            raise EnrollmentError("ALREADY_ENROLLED", "你已选择该课程，不能重复选课。")
        if result == "unavailable":
            raise EnrollmentError("COURSE_NOT_FOUND", "课程不存在或已停用。")
        if result != "ok":
            raise EnrollmentError("ENROLL_FAILED", "选课失败，请稍后重试。")
        return self.repo.get_course(course_id) or course

    def drop(self, student_id: str, course_id: str, now: datetime | None = None) -> None:
        now = now or datetime.now()
        self._ensure_open(now, "退课")
        if not self.repo.is_enrolled(student_id, course_id):
            raise EnrollmentError("NOT_ENROLLED", "你尚未选择该课程，无法退课。")
        if not self.repo.release_enrollment(student_id, course_id, now):
            raise EnrollmentError("NOT_ENROLLED", "你尚未选择该课程，无法退课。")
