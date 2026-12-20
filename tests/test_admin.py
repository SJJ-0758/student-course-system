from __future__ import annotations

from datetime import datetime, timedelta
from io import BytesIO

from openpyxl import load_workbook


def test_admin_pages_available(client, login):
    login("admin", "admin", "admin123")
    for path, keyword in [
        ("/admin/", "工作台"),
        ("/admin/users", "账号管理"),
        ("/admin/courses", "课程管理"),
        ("/admin/window", "选课时间管控"),
        ("/admin/stats", "选课数据统计"),
        ("/admin/logs", "操作日志"),
    ]:
        resp = client.get(path)
        assert resp.status_code == 200
        assert keyword in resp.get_data(as_text=True)


def test_admin_add_edit_and_delete_student(client, login, db):
    login("admin", "admin", "admin123")
    resp = client.post(
        "/admin/users/student/add",
        data={
            "student_id": "2999000001",
            "name": "测试学生",
            "class_name": "测试1班",
            "max_credits": 24,
            "password": "abc12345",
        },
        follow_redirects=True,
    )
    assert "学生账号已创建" in resp.get_data(as_text=True)
    row = db.execute(
        "SELECT * FROM student WHERE student_id = '2999000001'"
    ).fetchone()
    assert row["name"] == "测试学生"
    assert row["password_hash"] != "abc12345"

    resp = client.post(
        "/admin/users/student/2999000001/edit",
        data={"name": "测试学生改", "class_name": "测试2班", "max_credits": 20},
        follow_redirects=True,
    )
    assert "账号信息已更新" in resp.get_data(as_text=True)
    row = db.execute(
        "SELECT * FROM student WHERE student_id = '2999000001'"
    ).fetchone()
    assert row["name"] == "测试学生改" and row["class_name"] == "测试2班"

    resp = client.post(
        "/admin/users/student/2999000001/delete", follow_redirects=True
    )
    assert "账号已删除" in resp.get_data(as_text=True)
    assert (
        db.execute("SELECT 1 FROM student WHERE student_id = '2999000001'").fetchone()
        is None
    )


def test_admin_cannot_delete_student_with_enrollments(client, login, db):
    login("admin", "admin", "admin123")
    resp = client.post(
        "/admin/users/student/2024102058/delete", follow_redirects=True
    )
    assert "选课记录" in resp.get_data(as_text=True)
    assert (
        db.execute("SELECT 1 FROM student WHERE student_id = '2024102058'").fetchone()
        is not None
    )


def test_admin_add_edit_delete_teacher_and_delete_guard(client, login, db):
    login("admin", "admin", "admin123")
    resp = client.post(
        "/admin/users/teacher/add",
        data={
            "teacher_id": "T1099",
            "name": "测试教师",
            "department": "测试学院",
            "password": "abc12345",
        },
        follow_redirects=True,
    )
    assert "教师账号已创建" in resp.get_data(as_text=True)
    resp = client.post(
        "/admin/users/teacher/T1099/edit",
        data={"name": "测试教师改", "department": "新学院"},
        follow_redirects=True,
    )
    assert "账号信息已更新" in resp.get_data(as_text=True)
    row = db.execute("SELECT * FROM teacher WHERE teacher_id = 'T1099'").fetchone()
    assert row["name"] == "测试教师改"

    resp = client.post("/admin/users/teacher/T1099/delete", follow_redirects=True)
    assert "账号已删除" in resp.get_data(as_text=True)

    # T1001 仍负责 C001 等课程，不能直接删除
    resp = client.post("/admin/users/teacher/T1001/delete", follow_redirects=True)
    assert "负责" in resp.get_data(as_text=True)
    assert db.execute("SELECT 1 FROM teacher WHERE teacher_id = 'T1001'").fetchone()


def test_admin_reset_password(app, client, login, db):
    login("admin", "admin", "admin123")
    resp = client.post(
        "/admin/users/student/2024102060/reset-password", follow_redirects=True
    )
    assert "密码已重置" in resp.get_data(as_text=True)

    other = app.test_client()
    resp = other.post(
        "/login",
        data={"role": "student", "user_id": "2024102060", "password": "123456"},
        follow_redirects=True,
    )
    assert "可选课程" in resp.get_data(as_text=True)


def test_admin_course_crud_and_validation(client, login, db):
    login("admin", "admin", "admin123")
    resp = client.post(
        "/admin/courses/add",
        data={
            "course_id": "C010",
            "course_name": "软件测试",
            "credit": "2.5",
            "teacher_id": "T1001",
            "weekday": "5",
            "start_period": "1",
            "end_period": "2",
            "classroom": "教401",
            "max_capacity": "30",
        },
        follow_redirects=True,
    )
    assert "课程已创建" in resp.get_data(as_text=True)
    row = db.execute("SELECT * FROM course WHERE course_id = 'C010'").fetchone()
    assert row["course_name"] == "软件测试" and row["current_count"] == 0

    # 结束节次早于开始节次
    resp = client.post(
        "/admin/courses/add",
        data={
            "course_id": "C011",
            "course_name": "非法课程",
            "credit": "2",
            "teacher_id": "T1001",
            "weekday": "1",
            "start_period": "4",
            "end_period": "2",
            "classroom": "教401",
            "max_capacity": "30",
        },
        follow_redirects=True,
    )
    assert "结束节次不能早于开始节次" in resp.get_data(as_text=True)
    assert db.execute("SELECT 1 FROM course WHERE course_id = 'C011'").fetchone() is None

    resp = client.post(
        "/admin/courses/C010/edit",
        data={
            "course_name": "软件测试与质量",
            "credit": "3",
            "teacher_id": "T1001",
            "weekday": "5",
            "start_period": "3",
            "end_period": "4",
            "classroom": "教402",
            "max_capacity": "35",
        },
        follow_redirects=True,
    )
    assert "课程信息已更新" in resp.get_data(as_text=True)
    row = db.execute("SELECT * FROM course WHERE course_id = 'C010'").fetchone()
    assert row["course_name"] == "软件测试与质量" and row["max_capacity"] == 35

    resp = client.post("/admin/courses/C010/delete", follow_redirects=True)
    assert "课程已删除" in resp.get_data(as_text=True)
    assert db.execute("SELECT 1 FROM course WHERE course_id = 'C010'").fetchone() is None

    # C001 已有学生选课，不能直接删除
    resp = client.post("/admin/courses/C001/delete", follow_redirects=True)
    assert "不能直接删除" in resp.get_data(as_text=True)


def test_admin_course_capacity_cannot_be_below_current_count(client, login, db):
    login("admin", "admin", "admin123")
    resp = client.post(
        "/admin/courses/C007/edit",
        data={
            "course_name": "密码学",
            "credit": "3",
            "teacher_id": "T1001",
            "weekday": "5",
            "start_period": "3",
            "end_period": "4",
            "classroom": "教302",
            "max_capacity": "1",
        },
        follow_redirects=True,
    )
    assert "最大容量不能小于当前已选人数" in resp.get_data(as_text=True)
    assert db.execute("SELECT max_capacity FROM course WHERE course_id = 'C007'").fetchone()[
        "max_capacity"
    ] == 2


def test_admin_set_window_and_validation(client, login, db):
    login("admin", "admin", "admin123")
    now = datetime.now().replace(second=0, microsecond=0)
    start = (now - timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M")
    end = (now + timedelta(days=2)).strftime("%Y-%m-%dT%H:%M")
    resp = client.post(
        "/admin/window", data={"start": start, "end": end}, follow_redirects=True
    )
    assert "选课时间窗已保存" in resp.get_data(as_text=True)
    config = {
        row["key"]: row["value"]
        for row in db.execute("SELECT key, value FROM system_config").fetchall()
    }
    assert config["selection_start"] == start.replace("T", " ")
    assert config["selection_end"] == end.replace("T", " ")

    resp = client.post(
        "/admin/window",
        data={"start": end, "end": start},
        follow_redirects=True,
    )
    assert "结束时间必须晚于开始时间" in resp.get_data(as_text=True)


def test_admin_export_roster_xlsx(client, login, db):
    login("admin", "admin", "admin123")
    resp = client.get("/admin/export/C001")
    assert resp.status_code == 200
    assert resp.mimetype == (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    workbook = load_workbook(BytesIO(resp.data))
    sheet = workbook.active
    rows = list(sheet.iter_rows(values_only=True))
    assert "C001" in rows[0][0] and "软件工程" in rows[0][0]
    assert rows[2][0] == "学号"
    data = {row[0]: row for row in rows[3:] if row[0]}
    assert "2024102059" in data
    assert data["2024102059"][1] == "陈晨"

    log = db.execute(
        "SELECT detail FROM operation_log WHERE action = '导出名单' ORDER BY log_id DESC LIMIT 1"
    ).fetchone()
    assert log is not None and "C001" in log["detail"]


def test_admin_stats_and_logs(client, login):
    login("admin", "admin", "admin123")
    resp = client.get("/admin/stats")
    text = resp.get_data(as_text=True)
    assert "密码学" in text and "已满" in text

    resp = client.get("/admin/logs")
    text = resp.get_data(as_text=True)
    assert "系统初始化" in text

    # 日志页面只读：没有删除入口，POST 也不可用
    assert client.post("/admin/logs").status_code == 405
