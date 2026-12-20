"""领域模型与时间工具。"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

WEEKDAY_NAMES = {
    1: "周一",
    2: "周二",
    3: "周三",
    4: "周四",
    5: "周五",
    6: "周六",
    7: "周日",
}


@dataclass(frozen=True)
class Course:
    course_id: str
    course_name: str
    credit: float
    teacher_id: str
    weekday: int
    start_period: int
    end_period: int
    classroom: str
    max_capacity: int
    current_count: int
    active: int = 1
    teacher_name: str = ""

    @property
    def remaining(self) -> int:
        return max(0, self.max_capacity - self.current_count)

    @property
    def weekday_label(self) -> str:
        return WEEKDAY_NAMES.get(self.weekday, f"周{self.weekday}")

    @property
    def time_label(self) -> str:
        return f"{self.weekday_label} 第{self.start_period}-{self.end_period}节"

    @property
    def is_full(self) -> bool:
        return self.current_count >= self.max_capacity


@dataclass(frozen=True)
class SelectionWindow:
    start: datetime | None
    end: datetime | None

    @property
    def is_set(self) -> bool:
        return self.start is not None and self.end is not None

    def is_open(self, now: datetime | None = None) -> bool:
        if not self.is_set:
            return False
        moment = now or datetime.now()
        return self.start <= moment <= self.end

    def text(self) -> str:
        if not self.is_set:
            return "未设置"
        return f"{self.start:%Y-%m-%d %H:%M} 至 {self.end:%Y-%m-%d %H:%M}"


def format_time(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%d %H:%M:%S")


def parse_window_time(value: str) -> datetime:
    """解析系统配置或 HTML datetime-local 的时间。"""
    value = (value or "").strip()
    for pattern in ("%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(value, pattern)
        except ValueError:
            continue
    raise ValueError(f"时间格式不正确：{value}")


def times_overlap(
    weekday_a: int,
    start_a: int,
    end_a: int,
    weekday_b: int,
    start_b: int,
    end_b: int,
) -> bool:
    """节次按闭区间比较，1-2 节与 2-3 节视为冲突。"""
    if weekday_a != weekday_b:
        return False
    return start_a <= end_b and start_b <= end_a
