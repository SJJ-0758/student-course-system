# 学生选课系统（SCS）

软件工程实验课程设计：面向学生、教师、管理员三端的 B/S 选课系统。系统以实验 1 的选题“学生选课系统”为主线，落实实验 2 需求清单中的 FR001~FR401 核心功能，并遵循实验 4 的三层架构与实验 5 的类图/E-R 图设计。

## 技术栈

- Python 3.10+
- Flask 3（服务端渲染 Jinja2 模板）
- SQLite（开发/实验环境，标准库 `sqlite3`）
- Werkzeug 密码哈希（`generate_password_hash`）
- openpyxl（导出选课名单 `.xlsx`）
- pytest + coverage（单元测试、集成测试与覆盖率）

## 目录结构

```text
scs/
├─ run.py                 # 开发服务器入口
├─ seed.py                # 重置数据库并导入演示数据
├─ start.ps1              # 本机一键启动脚本
├─ start.cmd              # 绕过执行策略的启动包装
├─ vendor/pylib/          # 本机随项目附带的 Python 依赖（Flask、pytest、openpyxl）
├─ requirements.txt
├─ pytest.ini
├─ scs/                   # 应用包
│  ├─ __init__.py         # create_app 工厂、蓝图注册、错误页
│  ├─ auth.py             # 会话加载、login_required / roles_required
│  ├─ db.py               # 连接、初始化、teardown
│  ├─ schema.sql          # 表结构与约束
│  ├─ demo_data.py        # 演示账号、课程、选课记录
│  ├─ models.py           # Course / SelectionWindow、时间冲突判断
│  ├─ errors.py           # 统一业务异常
│  ├─ repository.py       # 选课仓储（含事务与日志）
│  ├─ routes/             # auth / student / teacher / admin 四组蓝图
│  ├─ services/           # 业务逻辑（选课、课程查询、账号、管理员）
│  ├─ templates/          # Jinja2 页面
│  └─ static/style.css
└─ tests/
   ├─ fakes.py                    # 内存版仓储
   ├─ test_enrollment_service.py  # 选课规则单元测试
   ├─ test_web_flow.py            # 学生端流程
   ├─ test_permissions.py         # 角色隔离
   ├─ test_admin.py               # 管理员、导出、日志
   └─ test_concurrency.py         # 10 线程并发选课不超员
```

## 功能清单

| 需求 | 实现情况 |
| --- | --- |
| FR001 用户登录 | 学生/教师/管理员三种身份登录，错误提示，会话登录 |
| FR002 角色权限隔离 | `roles_required` 后端拦截，越权返回 403；菜单按角色展示 |
| FR003 修改密码 | 校验原密码、新密码不少于 6 位，密码哈希存储 |
| FR004 退出登录 | 清空 session 并返回登录页 |
| FR101 课程浏览 | 展示课程名、学分、教师、星期节次、教室、已选/容量/剩余 |
| FR102 选课操作 | 依次校验时间窗、重复选课、容量、时间冲突、学分上限后原子占位 |
| FR103 退课操作 | 仅在时间窗内退课，释放名额，写入日志 |
| FR104 课表查询 | 展示本人已选课程与时间安排 |
| FR105 成绩查询 | 只读展示本人成绩（演示数据提供，未录入显示“未录入”） |
| FR201 授课课程查看 | 教师只看到本人课程 |
| FR202 选课名单查看 | 教师查看本人课程的选课学生（学号、姓名、班级、成绩） |
| FR301 用户账号管理 | 管理员新增、编辑、删除学生/教师账号，重置密码 |
| FR302 课程信息管理 | 新增、编辑、删除课程；维护教师、时间、教室、容量 |
| FR303 选课时间管控 | 管理员设置开始/结束时间，学生端与后端同时校验 |
| FR304 选课数据统计 | 每门课程已选人数、已满课程统计 |
| FR305 报表导出 | 按课程导出选课名单为 Excel `.xlsx` |
| FR401 操作日志 | 记录选课、退课、课程/账号变动、时间窗设置等，界面只读 |

非功能需求方面：密码不落地明文；关键写操作使用事务与唯一约束/容量条件更新；10 线程并发选课测试验证不会超员；选课、退课等业务规则全部在服务层完成，页面按钮状态只是提示。

## 快速开始

### 1. 安装依赖

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. 初始化演示数据

```powershell
python seed.py
```

`seed.py` 会删除旧的 `instance/scs.sqlite3` 并重新创建表、导入演示账号、9 门课程、11 条选课记录以及一个从“当前时间前一天”到“当前时间后 30 天”的选课时间窗。

### 3. 启动

```powershell
python run.py
```

默认访问地址：<http://127.0.0.1:5000>。可用环境变量修改端口：

```powershell
$env:SCS_PORT = "5055"
python run.py
```

### 本机快捷启动

本项目已创建 Python 3.12 虚拟环境 `.venv`，并已安装 `requirements.txt` 中的依赖；同时附带 `vendor\pylib` 作为备用。`.cmd` 会自动绕过 PowerShell 执行策略，并优先使用 `.venv\Scripts\python.exe`：

```powershell
.\start.cmd -Port 5055
```

如果直接运行 `.ps1` 被系统执行策略拦截，可使用：

```powershell
powershell -ExecutionPolicy Bypass -File .\start.ps1 -Port 5055
```

然后访问 <http://127.0.0.1:5055>。

> 说明：`.venv` 和 `vendor\pylib` 都是 Windows + Python 3.12 的本机依赖；换到其他电脑或其他 Python 版本时，请改用 `pip install -r requirements.txt` 安装依赖。

### PyCharm 配置

在 PyCharm 中选择 **Settings → Project → Python Interpreter → Add Interpreter → Existing environment**，解释器选择：

```text
D:\桌面\学生选课系统\.venv\Scripts\python.exe
```

不要选择 `D:\pyth\python.exe`（Python 3.15）。Python 3.15 与 PyCharm 2025.1 自带的 pip 24.3.1 不兼容，安装包时会报：

```text
AttributeError: module 'typing' has no attribute 'no_type_check_decorator'
```

换成上面的 Python 3.12 虚拟环境后，PyCharm 中的包安装和运行即可正常使用。

## 演示账号

| 身份 | 账号 | 密码 | 说明 |
| --- | --- | --- | --- |
| 管理员 | `admin` | `admin123` | 账号、课程、时间窗、统计、导出、日志 |
| 教师 | `T1001` | `teach123` | 张明，负责软件工程等课程 |
| 教师 | `T1002` | `teach123` | 李华，负责数据结构等课程 |
| 学生 | `2024102058` | `stu123` | 梁达锋，已选数据结构、数据库原理、密码学 |
| 学生 | `2024102059` | `stu123` | 陈晨 |
| 学生 | `2024102060` | `stu123` | 王悦，可用“密码学”验证已满课程场景 |
| 学生 | `2024102061` | `stu123` | 赵磊 |

演示数据中的“密码学”（C007）容量为 2，且已被梁达锋、陈晨选满，可直接演示“已满”拦截；“编译原理”（C009）与梁达锋已选的“数据结构”同为周一 3-4 节，可直接演示“时间冲突”拦截。

## 测试

使用项目虚拟环境运行：

```powershell
.\.venv\Scripts\python.exe -m pytest
```

或者先激活虚拟环境：

```powershell
.\.venv\Scripts\Activate.ps1
python -m pytest
```

测试覆盖：

- `test_enrollment_service.py`：选课时间窗、容量、时间冲突、学分上限、重复选课、退课等规则的单元测试（使用内存版仓储，不依赖数据库）；
- `test_web_flow.py`：登录、选课/退课全链路、各类失败提示、课表、成绩、修改密码；
- `test_permissions.py`：未登录重定向、学生/教师/管理员越权拦截、教师只能访问本人课程名单；
- `test_admin.py`：账号增删改、课程增删改与校验、时间窗、统计、Excel 导出、日志只读；
- `test_concurrency.py`：10 个线程同时抢 3 个名额，只有 3 个成功，数据库选课记录与 `current_count` 一致。

覆盖率（本机当前结果）：

```powershell
python -m coverage run --source=scs -m pytest
python -m coverage report -m
```

当前结果：**48 项测试全部通过，语句覆盖率约 89%**。

## 并发与一致性设计

1. `reserve_enrollment` 在 `BEGIN IMMEDIATE` 事务中先执行带条件的容量更新：

   ```sql
   UPDATE course SET current_count = current_count + 1
   WHERE course_id = ? AND active = 1 AND current_count < max_capacity;
   ```

   只有 `rowcount == 1` 才继续插入 `enrollment` 并写日志，否则回滚并返回“已满”。因此即使多个请求同时通过服务层前置校验，也只有一个能拿到最后一个名额。

2. `UNIQUE(student_id, course_id)` 约束与业务层的重复选课校验共同防止重复选课。
3. 退课在事务内删除记录并递减 `current_count`，日志与业务数据同事务提交。
4. SQLite 启用外键、`busy_timeout=10000` 与 WAL 模式；10 线程并发测试已验证。

## 简化与未实现说明

为控制本次实验范围，以下内容做了简化或暂未实现，后续可在报告中说明：

- **成绩录入未实现**：学生端只读查询成绩；演示数据直接提供成绩。FR105 只要求查询，成绩录入/修改可视为教务系统职责或后续扩展。
- **数据库使用 SQLite**：便于单机实验和测试；实验 4 中提到的 MySQL 可通过仓储层替换（`SqliteEnrollmentRepository` 对应接口）。
- **没有学生自助注册、找回密码、邮箱/短信验证**：账号由管理员维护，初始密码由管理员设置或重置为 `123456`。
- **未实现 CSRF Token**：课程实验以核心业务为主，生产部署前应在所有 POST 表单加入 CSRF 校验。
- **删除保护**：已有选课记录的学生/课程、仍负责课程的教师不能直接删除，需先退课或调整课程；这是为保证 `current_count` 与选课记录一致而做的取舍。
- **移动端适配**：按实验 2 的需求，本期以 PC 浏览器（Chrome/Edge）为主。
- **导出范围**：仅实现单门课程选课名单的 Excel 导出，未实现全部课程汇总报表。
- **日志**：日志只读、无删除入口；未实现日志归档/分页，最多展示最近 500 条。

## 主要页面

- 登录：`/login`
- 学生：`/student/`、`/student/schedule`、`/student/grades`
- 教师：`/teacher/`、`/teacher/course/<course_id>/students`
- 管理员：`/admin/`、`/admin/users`、`/admin/courses`、`/admin/window`、`/admin/stats`、`/admin/logs`
