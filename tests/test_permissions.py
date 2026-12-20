from __future__ import annotations


def test_anonymous_user_is_redirected_to_login(client):
    resp = client.get("/student/")
    assert resp.status_code == 302
    assert "/login" in resp.headers["Location"]

    resp = client.post("/student/enroll", data={"course_id": "C004"})
    assert resp.status_code == 302
    assert "/login" in resp.headers["Location"]


def test_student_cannot_access_admin_pages(client, login):
    login("student", "2024102058", "stu123")
    for path in ("/admin/", "/admin/users", "/admin/courses", "/admin/stats", "/admin/logs"):
        assert client.get(path).status_code == 403

    resp = client.post(
        "/admin/users/student/add",
        data={
            "student_id": "2999999999",
            "name": "越权",
            "class_name": "X",
            "max_credits": 25,
            "password": "123456",
        },
    )
    assert resp.status_code == 403


def test_teacher_cannot_access_student_or_admin_pages(client, login):
    login("teacher", "T1001", "teach123")
    assert client.get("/student/").status_code == 403
    assert client.get("/admin/").status_code == 403


def test_admin_cannot_access_student_pages(client, login):
    login("admin", "admin", "admin123")
    assert client.get("/student/").status_code == 403
    assert client.get("/teacher/").status_code == 403


def test_teacher_only_sees_own_course_roster(client, login):
    login("teacher", "T1001", "teach123")
    resp = client.get("/teacher/")
    assert resp.status_code == 200
    assert "软件工程" in resp.get_data(as_text=True)

    # C001 由 T1001 授课，陈晨已选
    resp = client.get("/teacher/course/C001/students")
    assert resp.status_code == 200
    text = resp.get_data(as_text=True)
    assert "陈晨" in text and "2024102059" in text

    # C002 由 T1002 授课，越权访问应被拦截
    resp = client.get("/teacher/course/C002/students")
    assert resp.status_code == 403


def test_teacher_without_login_redirected(client):
    resp = client.get("/teacher/")
    assert resp.status_code == 302
    assert "/login" in resp.headers["Location"]
