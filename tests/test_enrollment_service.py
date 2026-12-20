from __future__ import annotations

from datetime import datetime

import pytest

from scs.errors import EnrollmentError
from scs.models import SelectionWindow
from scs.services.enrollment_service import EnrollmentService
from tests.fakes import FakeEnrollmentRepository, make_course

START = datetime(2026, 9, 20, 8, 0)
END = datetime(2026, 10, 13, 23, 59)
NOW = datetime(2026, 9, 22, 10, 0)


def make_repo() -> FakeEnrollmentRepository:
    repo = FakeEnrollmentRepository(START, END)
    repo.add_student("S1", 25)
    repo.add_student("S2", 25)
    repo.add_course(make_course("C1", weekday=1, start=1, end=2, credit=3, capacity=40))
    return repo


def test_enroll_success_updates_count_and_writes_log():
    repo = make_repo()
    service = EnrollmentService(repo)

    course = service.enroll("S1", "C1", now=NOW)

    assert course.course_id == "C1"
    assert repo.is_enrolled("S1", "C1")
    assert repo.courses["C1"].current_count == 1
    assert ("选课", "C1") in repo.logs


def test_enroll_rejects_when_window_not_configured():
    repo = make_repo()
    repo.window = SelectionWindow(None, None)
    with pytest.raises(EnrollmentError) as exc:
        EnrollmentService(repo).enroll("S1", "C1", now=NOW)
    assert exc.value.code == "SELECTION_CLOSED"


@pytest.mark.parametrize(
    "now",
    [datetime(2026, 9, 19, 23, 59), datetime(2026, 10, 14, 0, 0)],
)
def test_enroll_rejects_outside_window(now):
    repo = make_repo()
    with pytest.raises(EnrollmentError) as exc:
        EnrollmentService(repo).enroll("S1", "C1", now=now)
    assert exc.value.code == "SELECTION_CLOSED"


@pytest.mark.parametrize("now", [START, END])
def test_enroll_allows_window_boundaries(now):
    repo = make_repo()
    EnrollmentService(repo).enroll("S1", "C1", now=now)
    assert repo.is_enrolled("S1", "C1")


def test_enroll_rejects_duplicate():
    repo = make_repo()
    course = repo.courses["C1"]
    repo.select("S1", course)
    with pytest.raises(EnrollmentError) as exc:
        EnrollmentService(repo).enroll("S1", "C1", now=NOW)
    assert exc.value.code == "ALREADY_ENROLLED"


def test_enroll_rejects_full_course():
    repo = make_repo()
    repo.add_course(make_course("C2", capacity=1, count=1))
    with pytest.raises(EnrollmentError) as exc:
        EnrollmentService(repo).enroll("S1", "C2", now=NOW)
    assert exc.value.code == "COURSE_FULL"


def test_enroll_rejects_time_conflict_including_shared_period():
    repo = make_repo()
    repo.select("S1", repo.courses["C1"])
    # C1 是周一 1-2 节；C2 是周一 2-3 节，第 2 节重叠，应判冲突。
    repo.add_course(make_course("C2", weekday=1, start=2, end=3))
    with pytest.raises(EnrollmentError) as exc:
        EnrollmentService(repo).enroll("S1", "C2", now=NOW)
    assert exc.value.code == "TIME_CONFLICT"
    assert "课程C1" in exc.value.message


def test_enroll_allows_non_overlapping_time():
    repo = make_repo()
    repo.select("S1", repo.courses["C1"])
    repo.add_course(make_course("C2", weekday=1, start=3, end=4))
    EnrollmentService(repo).enroll("S1", "C2", now=NOW)
    assert repo.is_enrolled("S1", "C2")


def test_enroll_rejects_credit_limit_exceeded():
    repo = make_repo()
    repo.add_student("S1", 5)
    repo.select("S1", repo.courses["C1"])  # 已选 3 学分
    repo.add_course(make_course("C2", weekday=2, credit=3))
    with pytest.raises(EnrollmentError) as exc:
        EnrollmentService(repo).enroll("S1", "C2", now=NOW)
    assert exc.value.code == "CREDIT_LIMIT_EXCEEDED"


def test_enroll_allows_exact_credit_limit():
    repo = make_repo()
    repo.add_student("S1", 6)
    repo.select("S1", repo.courses["C1"])  # 3 学分
    repo.add_course(make_course("C2", weekday=2, credit=3))
    EnrollmentService(repo).enroll("S1", "C2", now=NOW)
    assert repo.is_enrolled("S1", "C2")


def test_enroll_rejects_unknown_course():
    repo = make_repo()
    with pytest.raises(EnrollmentError) as exc:
        EnrollmentService(repo).enroll("S1", "NOPE", now=NOW)
    assert exc.value.code == "COURSE_NOT_FOUND"


def test_enroll_rejects_inactive_course():
    repo = make_repo()
    repo.add_course(make_course("C3", active=0))
    with pytest.raises(EnrollmentError) as exc:
        EnrollmentService(repo).enroll("S1", "C3", now=NOW)
    assert exc.value.code == "COURSE_NOT_FOUND"


@pytest.mark.parametrize(
    ("reserve_result", "code"),
    [
        ("full", "COURSE_FULL"),
        ("duplicate", "ALREADY_ENROLLED"),
        ("unavailable", "COURSE_NOT_FOUND"),
    ],
)
def test_enroll_maps_atomic_reserve_failures(reserve_result, code):
    repo = make_repo()
    repo.reserve_result = reserve_result
    with pytest.raises(EnrollmentError) as exc:
        EnrollmentService(repo).enroll("S1", "C1", now=NOW)
    assert exc.value.code == code


def test_enroll_rejects_missing_student():
    repo = make_repo()
    with pytest.raises(EnrollmentError) as exc:
        EnrollmentService(repo).enroll("GHOST", "C1", now=NOW)
    assert exc.value.code == "STUDENT_NOT_FOUND"


def test_drop_success_releases_seat_and_writes_log():
    repo = make_repo()
    repo.select("S1", repo.courses["C1"])
    assert repo.courses["C1"].current_count == 1
    EnrollmentService(repo).drop("S1", "C1", now=NOW)
    assert not repo.is_enrolled("S1", "C1")
    assert repo.courses["C1"].current_count == 0
    assert ("退课", "C1") in repo.logs


def test_drop_rejects_outside_window():
    repo = make_repo()
    repo.select("S1", repo.courses["C1"])
    with pytest.raises(EnrollmentError) as exc:
        EnrollmentService(repo).drop("S1", "C1", now=datetime(2026, 10, 20, 10, 0))
    assert exc.value.code == "SELECTION_CLOSED"


def test_drop_rejects_not_enrolled():
    repo = make_repo()
    with pytest.raises(EnrollmentError) as exc:
        EnrollmentService(repo).drop("S1", "C1", now=NOW)
    assert exc.value.code == "NOT_ENROLLED"


def test_drop_rejects_when_release_race_fails():
    repo = make_repo()
    repo.select("S1", repo.courses["C1"])
    repo.release_result = False
    with pytest.raises(EnrollmentError) as exc:
        EnrollmentService(repo).drop("S1", "C1", now=NOW)
    assert exc.value.code == "NOT_ENROLLED"
