from __future__ import annotations

from datetime import datetime, timedelta


def set_window(db, start: datetime, end: datetime) -> None:
    for key, value in (
        ("selection_start", start.strftime("%Y-%m-%d %H:%M")),
        ("selection_end", end.strftime("%Y-%m-%d %H:%M")),
    ):
        db.execute(
            "INSERT INTO system_config(key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )


def test_login_wrong_password_and_logout(client):
    resp = client.get("/login")
    assert resp.status_code == 200
    assert "登录" in resp.get_data(as_text=True)

    resp = client.post(
        "/login",
        data={"role": "student", "user_id": "2024102058", "password": "wrong-pass"},
        follow_redirects=True,
    )
    assert "账号或密码错误" in resp.get_data(as_text=True)

    resp = client.post(
        "/login",
        data={"role": "student", "user_id": "2024102058", "password": "stu123"},
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert "可选课程" in resp.get_data(as_text=True)
    assert "梁达锋" in resp.get_data(as_text=True)

    resp = client.post("/logout", follow_redirects=True)
    assert "登录" in resp.get_data(as_text=True)


def test_student_enroll_and_drop_flow(client, login, db):
    login("student", "2024102058", "stu123")
    before = db.execute(
        "SELECT current_count FROM course WHERE course_id = 'C004'"
    ).fetchone()["current_count"]

    resp = client.post(
        "/student/enroll", data={"course_id": "C004"}, follow_redirects=True
    )
    text = resp.get_data(as_text=True)
    assert "选课成功" in text
    row = db.execute(
        "SELECT * FROM enrollment WHERE student_id = '2024102058' AND course_id = 'C004'"
    ).fetchone()
    assert row is not None
    assert row["score"] is None
    assert (
        db.execute("SELECT current_count FROM course WHERE course_id = 'C004'").fetchone()[
            "current_count"
        ]
        == before + 1
    )
    log = db.execute(
        "SELECT action, detail FROM operation_log WHERE actor_id = '2024102058' "
        "AND action = '选课' ORDER BY log_id DESC LIMIT 1"
    ).fetchone()
    assert log is not None and "C004" in log["detail"]

    resp = client.post("/student/drop", data={"course_id": "C004"}, follow_redirects=True)
    assert "退课成功" in resp.get_data(as_text=True)
    assert (
        db.execute(
            "SELECT 1 FROM enrollment WHERE student_id = '2024102058' "
            "AND course_id = 'C004'"
        ).fetchone()
        is None
    )
    assert (
        db.execute("SELECT current_count FROM course WHERE course_id = 'C004'").fetchone()[
            "current_count"
        ]
        == before
    )


def test_student_duplicate_enroll_rejected(client, login, db):
    login("student", "2024102058", "stu123")
    resp = client.post(
        "/student/enroll", data={"course_id": "C002"}, follow_redirects=True
    )
    assert "不能重复选课" in resp.get_data(as_text=True)


def test_student_time_conflict_rejected(client, login, db):
    login("student", "2024102058", "stu123")
    # C002 已选（周一 3-4 节），C009 也是周一 3-4 节
    resp = client.post(
        "/student/enroll", data={"course_id": "C009"}, follow_redirects=True
    )
    assert "上课时间冲突" in resp.get_data(as_text=True)
    assert (
        db.execute(
            "SELECT 1 FROM enrollment WHERE student_id = '2024102058' "
            "AND course_id = 'C009'"
        ).fetchone()
        is None
    )


def test_student_full_course_rejected(client, login, db):
    login("student", "2024102060", "stu123")
    resp = client.post(
        "/student/enroll", data={"course_id": "C007"}, follow_redirects=True
    )
    assert "人数已满" in resp.get_data(as_text=True)
    assert (
        db.execute(
            "SELECT 1 FROM enrollment WHERE student_id = '2024102060' "
            "AND course_id = 'C007'"
        ).fetchone()
        is None
    )


def test_student_credit_limit_rejected(client, login, db):
    db.execute(
        "UPDATE student SET max_credits = 9 WHERE student_id = '2024102060'"
    )
    login("student", "2024102060", "stu123")
    # 王悦已选 C002(4) + C006(2) = 6 学分；C003 为 3.5 学分，9.5 > 9
    resp = client.post(
        "/student/enroll", data={"course_id": "C003"}, follow_redirects=True
    )
    assert "超过个人学分上限" in resp.get_data(as_text=True)
    assert (
        db.execute(
            "SELECT 1 FROM enrollment WHERE student_id = '2024102060' "
            "AND course_id = 'C003'"
        ).fetchone()
        is None
    )


def test_student_enroll_blocked_when_window_closed(client, login, db):
    now = datetime.now()
    set_window(db, now - timedelta(days=10), now - timedelta(days=5))
    login("student", "2024102058", "stu123")
    resp = client.post(
        "/student/enroll", data={"course_id": "C004"}, follow_redirects=True
    )
    text = resp.get_data(as_text=True)
    assert "不在选课开放时间内" in text
    assert (
        db.execute(
            "SELECT 1 FROM enrollment WHERE student_id = '2024102058' "
            "AND course_id = 'C004'"
        ).fetchone()
        is None
    )


def test_student_schedule_and_grades_pages(client, login):
    login("student", "2024102058", "stu123")
    resp = client.get("/student/schedule")
    assert resp.status_code == 200
    text = resp.get_data(as_text=True)
    assert "数据结构" in text and "数据库原理" in text

    resp = client.get("/student/grades")
    assert resp.status_code == 200
    text = resp.get_data(as_text=True)
    assert "92" in text and "未录入" in text


def test_change_password_flow(client, login):
    login("student", "2024102058", "stu123")
    resp = client.post(
        "/change-password",
        data={
            "old_password": "stu123",
            "new_password": "newpass123",
            "confirm_password": "newpass123",
        },
        follow_redirects=True,
    )
    assert "密码修改成功" in resp.get_data(as_text=True)

    client.post("/logout")
    resp = client.post(
        "/login",
        data={"role": "student", "user_id": "2024102058", "password": "stu123"},
        follow_redirects=True,
    )
    assert "账号或密码错误" in resp.get_data(as_text=True)

    resp = client.post(
        "/login",
        data={"role": "student", "user_id": "2024102058", "password": "newpass123"},
        follow_redirects=True,
    )
    assert "可选课程" in resp.get_data(as_text=True)
