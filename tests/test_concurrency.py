from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

from scs.db import connect_db, init_schema
from scs.repository import SqliteEnrollmentRepository
from scs.services.enrollment_service import EnrollmentService


def test_parallel_enrollment_never_overbooks(run_dir):
    database = run_dir / "concurrent.sqlite3"
    setup = connect_db(str(database))
    init_schema(setup)

    now = datetime.now().replace(microsecond=0)
    start = (now - timedelta(hours=1)).strftime("%Y-%m-%d %H:%M")
    end = (now + timedelta(hours=1)).strftime("%Y-%m-%d %H:%M")
    setup.execute(
        "INSERT INTO teacher(teacher_id, name, password_hash, department) "
        "VALUES ('T1', '张老师', 'x', '计算机学院')"
    )
    setup.execute(
        "INSERT INTO course(course_id, course_name, credit, teacher_id, weekday, "
        "start_period, end_period, classroom, max_capacity, current_count, active) "
        "VALUES ('C1', '并发测试课', 3, 'T1', 1, 1, 2, '教101', 3, 0, 1)"
    )
    for index in range(10):
        setup.execute(
            "INSERT INTO student(student_id, name, password_hash, class_name, max_credits) "
            "VALUES (?, ?, 'x', '测试班', 25)",
            (f"S{index:02d}", f"学生{index}"),
        )
    setup.execute(
        "INSERT INTO system_config(key, value) VALUES ('selection_start', ?), "
        "('selection_end', ?)",
        (start, end),
    )
    setup.close()

    def worker(student_id: str) -> str:
        connection = connect_db(str(database))
        try:
            service = EnrollmentService(SqliteEnrollmentRepository(connection))
            service.enroll(student_id, "C1", now=now)
            return "ok"
        except Exception as exc:  # 返回错误码或异常类型，便于断言
            return getattr(exc, "code", type(exc).__name__)
        finally:
            connection.close()

    with ThreadPoolExecutor(max_workers=10) as pool:
        results = list(pool.map(worker, [f"S{index:02d}" for index in range(10)]))

    assert results.count("ok") == 3
    assert results.count("COURSE_FULL") == 7

    check = connect_db(str(database))
    assert check.execute("SELECT COUNT(*) AS n FROM enrollment").fetchone()["n"] == 3
    assert (
        check.execute("SELECT current_count FROM course WHERE course_id = 'C1'").fetchone()[
            "current_count"
        ]
        == 3
    )
    check.close()
