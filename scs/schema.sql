-- 学生选课系统（SCS）数据库结构（SQLite）
-- 设计对应实验 2 的需求清单与实验 5 的 E-R 图，并对课程时间字段做了细化。

CREATE TABLE IF NOT EXISTS student (
    student_id   TEXT PRIMARY KEY,
    name         TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    class_name   TEXT NOT NULL DEFAULT '',
    max_credits  REAL NOT NULL DEFAULT 25 CHECK (max_credits > 0)
);

CREATE TABLE IF NOT EXISTS teacher (
    teacher_id    TEXT PRIMARY KEY,
    name          TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    department    TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS admin (
    admin_id      TEXT PRIMARY KEY,
    name          TEXT NOT NULL DEFAULT '管理员',
    password_hash TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS course (
    course_id     TEXT PRIMARY KEY,
    course_name   TEXT NOT NULL,
    credit        REAL NOT NULL CHECK (credit > 0),
    teacher_id    TEXT NOT NULL REFERENCES teacher(teacher_id) ON DELETE RESTRICT,
    weekday       INTEGER NOT NULL CHECK (weekday BETWEEN 1 AND 7),
    start_period  INTEGER NOT NULL CHECK (start_period BETWEEN 1 AND 12),
    end_period    INTEGER NOT NULL CHECK (end_period BETWEEN 1 AND 12),
    classroom     TEXT NOT NULL DEFAULT '',
    max_capacity  INTEGER NOT NULL CHECK (max_capacity > 0),
    current_count INTEGER NOT NULL DEFAULT 0,
    active        INTEGER NOT NULL DEFAULT 1,
    CHECK (end_period >= start_period),
    CHECK (current_count >= 0 AND current_count <= max_capacity)
);

CREATE TABLE IF NOT EXISTS enrollment (
    enrollment_id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id    TEXT NOT NULL REFERENCES student(student_id) ON DELETE CASCADE,
    course_id     TEXT NOT NULL REFERENCES course(course_id) ON DELETE CASCADE,
    score         REAL CHECK (score IS NULL OR (score >= 0 AND score <= 100)),
    created_at    TEXT NOT NULL,
    UNIQUE (student_id, course_id)
);

CREATE TABLE IF NOT EXISTS system_config (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS operation_log (
    log_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    actor_type TEXT NOT NULL,
    actor_id   TEXT NOT NULL,
    action     TEXT NOT NULL,
    detail     TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_course_teacher ON course(teacher_id);
CREATE INDEX IF NOT EXISTS idx_course_time ON course(weekday, start_period, end_period);
CREATE INDEX IF NOT EXISTS idx_enrollment_course ON enrollment(course_id);
CREATE INDEX IF NOT EXISTS idx_log_created ON operation_log(created_at);
