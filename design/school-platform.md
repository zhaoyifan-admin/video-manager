# 校务平台设计（school 子系统）

> 状态：P0–P5 已实施（2026-12-03）；实施差异与验收方式见文末「8. 实施落地说明」。
> 定位：作为现有 `video-manager` 平台的**新子系统** `/school`，复用统一认证、RBAC、多租户与审计底座。
> 决策基线：①现有平台新子系统；②大学/中学用统一模型 + 配置开关；③本轮只交付设计；④管理端 + 师生查看端。
> 核查基线：本报告所有字段、函数签名与挂载逻辑均来自对当前仓库的实际核查，见文末「核查依据」。

---

## 1. 结论与架构选择

**采用「多租户的子系统分区 + 统一业务模型 + 类型配置开关」，不建独立账号体系，不为大学/中学复制代码。**

核心判断：校务平台与现有平台同构——「学校 = 客户」「通知可见范围 = 数据权限 + 受众表」「章程版本 = 带生效期的配置」，底座几乎不用重写。

1. **学校复用 `sys_customer`**：每所学校是 `sys_customer` 一行，学校专属属性放 `school_profile` 扩展表。另建租户主体表会产生双租户主键，破坏现有 `customer_id` 贯穿 users / role / menu / 审计的链路。
2. **认证走方案 A**：`/school/login` 自有 standalone 页面，调用平台同一套 `/api/auth/login` 与 `/api/captcha/*`，共享签名 Cookie（`user_id`），不新建账号体系。
3. **大学/中学统一模型**：组织用自关联树 `school_org(org_type)`，大学是「学院→专业→班级」、中学是「年级→班级」；课程表同时支持班级课表与个人课表两种粒度；差异由 `school_profile.school_type` + 功能开关控制。
4. **通知可见范围自建受众模型**：现有 `scope_clause()` 只表达「谁能作为 owner」，无法表达「发给谁」；学院/年级/班级映射为 `sys_dept` 节点后可复用 `visible_dept_ids()`，角色受众走 `sys_user_role`。

### 分层结构

```
backend/
├── core/                       # 平台内核（复用，不重写）
│   ├── customer_context.py     # customer_id / sub_code 推导、订阅校验
│   ├── security.py             # @require_perm / @data_scope
│   ├── audit.py                # scope_clause / visible_dept_ids / 三类审计
│   └── modules/system/         # 客户、角色、菜单、部门、配置
└── school/                     # 新增：校务子系统后端
    ├── app.py                  # 应用工厂（参照 backend/property/app.py）
    ├── auth.py / common.py / responses.py
    ├── schema.sql              # 校务业务表
    └── routes/
        ├── __init__.py         # 蓝图注册
        ├── auth.py  menus.py   # 身份 / 菜单
        ├── notice.py           # 校园通知
        ├── regulation.py       # 章程通告
        ├── schedule.py         # 课程表
        ├── organization.py     # 组织架构（学院/年级/班级）
        └── profile.py          # 学校档案与类型配置
apps/school/                    # 新增：校务前端（复制 property 改造）
├── vite.config.ts              # base '/school/'，端口 9003
└── src/
    ├── views/                  # LoginPage standalone + 管理/查看页
    ├── router/ stores/ components/ composables/ utils/
packages/shared/src/index.ts    # 新增 SCHOOL_API_BASE = '/school/api'
```

### 与现有平台的集成点（落地时不可遗漏）

| 集成点 | 文件 | 动作 |
|---|---|---|
| 子系统注册 | `sys_subsystem` | seed 一行 `sub_code='school'`、`sub_path='/school/'` |
| 后端挂载 | `backend/app.py:subsystem_mounts()` | **无需改代码**，自动发现 `backend/school/app.py` |
| 平台开发代理 | `apps/platform/vite.config.ts:subsystemProxy` | 增加 `'/school'`（server/preview 共用） |
| 子系统白名单 | `backend/core/customer_context.py:58-68` | `("video","property")` → 加 `"school"`；`/school/` 路径分支 |
| 登录白名单 | `backend/video/routes/auth.py:160` | `("main","video","property")` → 加 `"school"` |
| 订阅授权 | `sys_customer_subsystem` | 每所学校写 `(customer_id, 'school')` |
| 菜单权限 | `sys_menu` / `sys_menu_component` | `sub_code='school'`、`visible_flag=0`、权限码 `school:*` |
| 缓存失效 | `sys_config.permission_version` | seed 后递增 |

> **部署铁律**：改动 `backend/app.py` 或表结构后必须重启 5000 端口 Flask；Vite 自动 reload，Flask 不会。

---

## 2. 数据模型

### 2.1 租户与学校档案

复用 `sys_customer` 作为租户主体，学校类型与学制配置放扩展表。

```sql
-- 学校档案（每所学校 = sys_customer 一行）
CREATE TABLE IF NOT EXISTS school_profile (
  id              INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id     INT UNSIGNED NOT NULL COMMENT '指向 sys_customer.id',
  school_code     VARCHAR(64) NOT NULL COMMENT '学校编码，稳定键',
  school_name     VARCHAR(128) NOT NULL COMMENT '学校全称',
  school_type     VARCHAR(32) NOT NULL DEFAULT 'middle' COMMENT 'university 大学 / middle 中学 / primary 小学 / vocational 职校',
  education_system TINYINT UNSIGNED NOT NULL DEFAULT 3 COMMENT '学制年数：大学4/5，中学3',
  term_type       VARCHAR(20) NOT NULL DEFAULT 'semester' COMMENT 'semester 两学期 / trimester 三学期',
  week_start      TINYINT NOT NULL DEFAULT 1 COMMENT '周起始日：1 周一 / 7 周日',
  principal_user_id INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '校长 user_id',
  status          TINYINT(1) NOT NULL DEFAULT 1,
  remark          VARCHAR(255) NOT NULL DEFAULT '',
  created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  UNIQUE KEY uk_school_customer (customer_id),
  UNIQUE KEY uk_school_code (school_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='学校档案：租户属性与类型配置';

-- 功能开关：大学/中学差异靠配置，不靠代码分支
CREATE TABLE IF NOT EXISTS school_feature (
  id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id   INT UNSIGNED NOT NULL,
  feature_key   VARCHAR(64) NOT NULL COMMENT '如 org.college / org.grade / schedule.by_person / schedule.by_class',
  enabled_flag  TINYINT(1) NOT NULL DEFAULT 1,
  config_json   JSON NULL COMMENT '功能专属配置，如课表节次定义',
  UNIQUE KEY uk_school_feature (customer_id, feature_key)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='学校功能开关：类型差异的配置来源';
```

**类型差异映射**（学校创建时按类型写入默认开关，后续可改）：

| 配置项 | 大学 | 中学 |
|---|---|---|
| `org.college` / `org.major` | 1 | 0 |
| `org.grade` / `org.class` | 1（班级仍存在） | 1 |
| `schedule.by_person` | 1（走班、学分制） | 0 |
| `schedule.by_class` | 0 | 1（行政班） |
| `notice.read_receipt` | 1 | 1 |

### 2.2 组织架构（统一树）

大学与中学共用一张自关联树，`org_type` 区分层级。同时每个组织节点对应一个 `sys_dept.id`，以便复用 `visible_dept_ids()` 做可见范围过滤。

```sql
CREATE TABLE IF NOT EXISTS school_org (
  id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id   INT UNSIGNED NOT NULL COMMENT '租户隔离',
  org_type      VARCHAR(32) NOT NULL COMMENT 'college 学院 / major 专业 / grade 年级 / class 班级 / dept 行政部门',
  parent_id     INT UNSIGNED NOT NULL DEFAULT 0,
  ancestor_path VARCHAR(500) NOT NULL DEFAULT '' COMMENT '/1/5/23/ 路径，与 sys_dept 同款',
  org_name      VARCHAR(128) NOT NULL,
  org_code      VARCHAR(64) NOT NULL DEFAULT '',
  dept_id       INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '对应 sys_dept.id，用于复用部门树可见性',
  sort_no       INT NOT NULL DEFAULT 0,
  status        TINYINT(1) NOT NULL DEFAULT 1,
  created_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY idx_customer_type (customer_id, org_type, status),
  KEY idx_parent (parent_id),
  UNIQUE KEY uk_customer_code (customer_id, org_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='学校组织架构：统一自关联树';

CREATE TABLE IF NOT EXISTS school_term (
  id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id   INT UNSIGNED NOT NULL,
  term_name     VARCHAR(64) NOT NULL COMMENT '如 2026-2027 学年第一学期',
  start_date    DATE NOT NULL,
  end_date      DATE NOT NULL,
  status        TINYINT(1) NOT NULL DEFAULT 1 COMMENT '1 当前启用',
  UNIQUE KEY uk_customer_term (customer_id, term_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='学期';
```

> 组织节点与 `sys_dept` 的映射在新增节点时同事务创建对应部门行，保证 `dept_id` 始终有效。

### 2.3 校园通知

通知本身 + 受众表 + 已读回执。发布范围用受众行表达，不用单个逗号字段，便于索引与权限过滤。

```sql
CREATE TABLE IF NOT EXISTS school_notice (
  id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id   INT UNSIGNED NOT NULL,
  title         VARCHAR(200) NOT NULL,
  content_md    MEDIUMTEXT NOT NULL COMMENT 'Markdown 正文',
  category      VARCHAR(64) NOT NULL DEFAULT 'general' COMMENT '通知分类，走字典',
  publisher_id  INT UNSIGNED NOT NULL,
  publish_at    DATETIME NULL COMMENT 'NULL=草稿；定时发布由读取时惰性生效',
  expire_at     DATETIME NULL COMMENT '过期时间',
  top_flag      TINYINT(1) NOT NULL DEFAULT 0,
  status        VARCHAR(20) NOT NULL DEFAULT 'DRAFT' COMMENT 'DRAFT/PUBLISHED/WITHDRAWN',
  withdraw_at   DATETIME NULL,
  created_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  KEY idx_customer_status (customer_id, status, publish_at),
  KEY idx_publisher (publisher_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='校园通知主体';

CREATE TABLE IF NOT EXISTS school_notice_audience (
  id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  notice_id     INT UNSIGNED NOT NULL,
  target_type   VARCHAR(32) NOT NULL COMMENT 'ALL/ORG/ROLE/USER',
  target_id     INT UNSIGNED NOT NULL DEFAULT 0 COMMENT 'ORG=school_org.id；ROLE=sys_role.id；USER=users.id',
  exclude_flag  TINYINT(1) NOT NULL DEFAULT 0 COMMENT '1=排除该受众，用于"全院除某班"',
  KEY idx_notice (notice_id),
  KEY idx_target (target_type, target_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='通知受众：一条通知多行，ANY 命中即可见';

CREATE TABLE IF NOT EXISTS school_notice_read (
  id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  notice_id     INT UNSIGNED NOT NULL,
  user_id       INT UNSIGNED NOT NULL,
  read_at       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uk_notice_user (notice_id, user_id),
  KEY idx_user (user_id, read_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='通知已读回执';
```

**可见性判定**（读取时，参数化 SQL）：

```
可见 = 客户隔离(customer_id=当前)
    AND status='PUBLISHED'
    AND (publish_at IS NULL OR publish_at<=NOW())
    AND (expire_at IS NULL OR expire_at>NOW())
    AND (
      存在 audience 行 target_type='ALL'
      OR 用户 org_id ∈ audience(target_type='ORG') 的 org 子树
      OR 用户 role_id ∈ audience(target_type='ROLE')
      OR 用户 id ∈ audience(target_type='USER')
    )
    AND 未被 exclude_flag 命中
```

其中「org 子树」用 `school_org.ancestor_path` 匹配；用户所属组织从 `school_org_member(user_id, org_id)` 取（多组织身份，如既属班级又属社团）。

### 2.4 章程通告

章程是长期制度文件，核心是**版本化 + 生效期**，当前版本唯一。

```sql
CREATE TABLE IF NOT EXISTS school_regulation (
  id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id   INT UNSIGNED NOT NULL,
  title         VARCHAR(200) NOT NULL,
  category      VARCHAR(64) NOT NULL COMMENT '学校章程/教学制度/学生手册/...',
  org_id        INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '0=全校；非0=适用组织',
  current_version INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '当前生效版本 id',
  status        TINYINT(1) NOT NULL DEFAULT 1 COMMENT '1 启用 / 0 废止整份章程',
  created_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY idx_customer_category (customer_id, category, status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='章程主体：元信息 + 当前版本指针';

CREATE TABLE IF NOT EXISTS school_regulation_version (
  id              INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  regulation_id   INT UNSIGNED NOT NULL,
  version_no      VARCHAR(32) NOT NULL COMMENT '如 V1.0 / 2026修订版',
  content_md      MEDIUMTEXT NOT NULL,
  attachment_json JSON NULL COMMENT '附件文件列表',
  effective_from  DATE NOT NULL COMMENT '生效日期',
  effective_to    DATE NULL COMMENT '废止日期；NULL=长期有效',
  change_note     VARCHAR(500) NOT NULL DEFAULT '' COMMENT '本次修订说明',
  status          VARCHAR(20) NOT NULL DEFAULT 'DRAFT' COMMENT 'DRAFT/ACTIVE/ARCHIVED',
  created_by      INT UNSIGNED NOT NULL,
  created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY idx_regulation (regulation_id, effective_from),
  KEY idx_status (status, effective_from, effective_to)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='章程版本：历史不可改，只增';
```

**生效规则**：同一 `regulation_id` 最多一个 `ACTIVE` 版本；新版本生效时旧版本自动转 `ARCHIVED` 并回填 `effective_to`，在同事务内更新 `school_regulation.current_version`。查询按「`effective_from<=今天` 且 (`effective_to IS NULL` 或 `effective_to>今天`)」取当前版本，历史版本只读可查。

### 2.5 课程表

学期 → 节次定义 → 课程安排。支持班级课表与个人课表两种粒度，冲突检测在写入时强制。

```sql
CREATE TABLE IF NOT EXISTS school_period (
  id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id   INT UNSIGNED NOT NULL,
  term_id       INT UNSIGNED NOT NULL,
  period_name   VARCHAR(32) NOT NULL COMMENT '第1节 / 早读 / 晚自习',
  start_time    TIME NOT NULL,
  end_time      TIME NOT NULL,
  sort_no       INT NOT NULL DEFAULT 0,
  UNIQUE KEY uk_term_period (term_id, period_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='节次时间定义';

CREATE TABLE IF NOT EXISTS school_course (
  id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id   INT UNSIGNED NOT NULL,
  course_code   VARCHAR(64) NOT NULL,
  course_name   VARCHAR(128) NOT NULL,
  credit        DECIMAL(4,1) NOT NULL DEFAULT 0 COMMENT '学分，大学用',
  status        TINYINT(1) NOT NULL DEFAULT 1,
  UNIQUE KEY uk_customer_course (customer_id, course_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='课程字典';

CREATE TABLE IF NOT EXISTS school_schedule (
  id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id   INT UNSIGNED NOT NULL,
  term_id       INT UNSIGNED NOT NULL,
  course_id     INT UNSIGNED NOT NULL,
  teacher_id    INT UNSIGNED NOT NULL,
  class_org_id  INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '班级课表粒度：school_org.id',
  room          VARCHAR(64) NOT NULL DEFAULT '' COMMENT '教室',
  weekday       TINYINT NOT NULL COMMENT '1-7',
  period_id     INT UNSIGNED NOT NULL,
  week_mask     VARCHAR(32) NOT NULL DEFAULT 'ALL' COMMENT 'ALL / ODD / EVEN / 1-16 或逗号周列表',
  start_week    INT NOT NULL DEFAULT 1,
  end_week      INT NOT NULL DEFAULT 20,
  status        TINYINT(1) NOT NULL DEFAULT 1,
  created_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY idx_term_class (customer_id, term_id, class_org_id, weekday, period_id),
  KEY idx_teacher (teacher_id, term_id, weekday, period_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='课程安排：班级粒度排课';

CREATE TABLE IF NOT EXISTS school_schedule_person (
  id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  schedule_id   INT UNSIGNED NOT NULL,
  user_id       INT UNSIGNED NOT NULL COMMENT '走班选课的个人课表粒度',
  KEY idx_schedule (schedule_id),
  UNIQUE KEY uk_schedule_user (schedule_id, user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='个人课表关联：大学走班制启用';

CREATE TABLE IF NOT EXISTS school_schedule_change (
  id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  schedule_id   INT UNSIGNED NOT NULL,
  change_type   VARCHAR(32) NOT NULL COMMENT 'SWAP 调换 / CANCEL 停课 / ADD 加课',
  before_json   JSON NULL COMMENT '变更前快照',
  after_json    JSON NULL COMMENT '变更后快照',
  reason        VARCHAR(255) NOT NULL DEFAULT '',
  operator_id   INT UNSIGNED NOT NULL,
  created_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY idx_schedule (schedule_id, created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='调课记录：只增不改';
```

**冲突检测**（写入/调换前在后端强制，不靠前端校验）：同一 `term_id + weekday + period_id` 且周次有交集时：
- 同一 `class_org_id` 不得有两条（班级冲突）
- 同一 `teacher_id` 不得有两条（教师冲突）
- 同一 `room` 不得有两条（教室冲突，room 非空时）
返回 409 + 冲突明细，前端展示冲突项。

**查看口径**：
- 班级课表：`class_org_id = 用户所属班级` + 该班级所有学生的个人课表（若启用走班）
- 教师课表：`teacher_id = 当前用户`
- 学生课表：班级课表 + `school_schedule_person.user_id = 当前用户`
- 家长课表：按关联学生的课表读（家长端启用时）

### 2.6 组织成员与家长关联

```sql
CREATE TABLE IF NOT EXISTS school_org_member (
  id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id   INT UNSIGNED NOT NULL,
  org_id        INT UNSIGNED NOT NULL,
  user_id       INT UNSIGNED NOT NULL,
  member_type   VARCHAR(32) NOT NULL COMMENT 'STUDENT/TEACHER/ADMIN',
  status        TINYINT(1) NOT NULL DEFAULT 1,
  UNIQUE KEY uk_org_user (org_id, user_id, member_type),
  KEY idx_user (user_id, status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='组织成员：一人可属多个组织';

CREATE TABLE IF NOT EXISTS school_parent_student (
  id            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  customer_id   INT UNSIGNED NOT NULL,
  parent_user_id INT UNSIGNED NOT NULL,
  student_user_id INT UNSIGNED NOT NULL,
  relation      VARCHAR(32) NOT NULL DEFAULT 'parent' COMMENT 'father/mother/guardian',
  status        TINYINT(1) NOT NULL DEFAULT 1,
  UNIQUE KEY uk_parent_student (parent_user_id, student_user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='家长-学生关联（家长端启用时使用）';
```

---

## 3. 接口清单

统一前缀 `/school/api`，响应契约 `code === 0` 为成功（`{code, msg, data}`）。所有接口强制 `customer_id` 隔离；管理接口需对应 `school:*` 权限码 + `@data_scope`；查看接口只需登录 + 受众/可见范围过滤。

### 3.1 身份与菜单（复用平台）

| 接口 | 方法 | 权限 | 说明 |
|---|---|---|---|
| `/school/api/auth/me` | GET | 登录 | 返回 `customerId`/`subPermissions`/`schoolType`/`orgIds` |
| `/school/api/system/menus` | GET | 登录 | `sub_code='school'` 菜单树，含 `componentPath` |
| `/school/api/auth/logout` | POST | 登录 | 清会话 |

登录与验证码仍走平台 `/api/auth/login`、`/api/captcha/get|check`，请求体带 `subsystem='school'`。

### 3.2 学校档案与组织（管理端）

| 接口 | 方法 | 权限码 | 说明 |
|---|---|---|---|
| `/school/api/profile` | GET | `school:profile:list` | 本校档案 + 类型 + 功能开关 |
| `/school/api/profile` | PUT | `school:profile:update` | 改类型/学制/学期制/开关 |
| `/school/api/orgs` | GET | `school:org:list` | 组织树（按类型过滤） |
| `/school/api/orgs` | POST | `school:org:create` | 新增节点；同步建 `sys_dept` |
| `/school/api/orgs/{id}` | PUT | `school:org:update` | 改名称/排序/状态 |
| `/school/api/orgs/{id}` | DELETE | `school:org:delete` | 有子节点或成员时拒绝 |
| `/school/api/orgs/{id}/members` | GET/POST | `school:org:member` | 成员查询与指派 |
| `/school/api/terms` | GET/POST/PUT | `school:term:manage` | 学期管理 |

### 3.3 校园通知

| 接口 | 方法 | 权限码 | 说明 |
|---|---|---|---|
| `/school/api/notices` | GET | `school:notice:list` | 管理端列表（含草稿），分页 + 筛选 |
| `/school/api/notices` | POST | `school:notice:create` | 发布；受众多行同事务写入 |
| `/school/api/notices/{id}` | GET | `school:notice:list` | 详情（含受众） |
| `/school/api/notices/{id}` | PUT | `school:notice:update` | 编辑（仅 DRAFT 可改） |
| `/school/api/notices/{id}/withdraw` | PUT | `school:notice:withdraw` | 撤回 |
| `/school/api/notices/{id}/read` | POST | 登录 | 标记已读（幂等 UPSERT） |
| `/school/api/notices/visible` | GET | 登录 | **查看端**：当前用户可见通知，受众规则过滤 |
| `/school/api/notices/visible/{id}` | GET | 登录 | 查看端详情，自动记已读 |
| `/school/api/notices/visible/unread-count` | GET | 登录 | 未读数，首页角标 |

### 3.4 章程通告

| 接口 | 方法 | 权限码 | 说明 |
|---|---|---|---|
| `/school/api/regulations` | GET | `school:regulation:list` | 管理端列表 |
| `/school/api/regulations` | POST | `school:regulation:create` | 新建章程 + 首版本 |
| `/school/api/regulations/{id}` | GET | `school:regulation:list` | 详情，含版本列表 |
| `/school/api/regulations/{id}/versions` | POST | `school:regulation:version` | 新增版本；事务内切换 ACTIVE |
| `/school/api/regulations/{id}/versions/{vid}` | GET | `school:regulation:list` | 版本详情（只读） |
| `/school/api/regulations/visible` | GET | 登录 | 查看端：按 `org_id` + 生效期过滤 |
| `/school/api/regulations/visible/{id}` | GET | 登录 | 查看端当前生效版本正文 |

### 3.5 课程表

| 接口 | 方法 | 权限码 | 说明 |
|---|---|---|---|
| `/school/api/schedules` | GET | `school:schedule:list` | 管理端列表（按学期/班级/教师筛选） |
| `/school/api/schedules` | POST | `school:schedule:create` | 新增安排；**后端强制冲突检测** |
| `/school/api/schedules/{id}` | PUT | `school:schedule:update` | 改安排；冲突检测 + 写 `change` 记录 |
| `/school/api/schedules/{id}` | DELETE | `school:schedule:delete` | 删除；写 change 记录 |
| `/school/api/schedules/{id}/swap` | POST | `school:schedule:swap` | 两节调换；事务内冲突检测 |
| `/school/api/schedules/periods` | GET/POST | `school:schedule:manage` | 节次定义 |
| `/school/api/schedules/view/class` | GET | 登录 | 班级课表（按学期+周次） |
| `/school/api/schedules/view/teacher` | GET | 登录 | 教师课表 |
| `/school/api/schedules/view/student` | GET | 登录 | 学生课表（班级 + 个人） |
| `/school/api/schedules/view/parent` | GET | 登录 | 家长端：按关联学生（家长端启用时） |

### 3.6 权限码汇总

```
school:profile:list / school:profile:update
school:org:list / school:org:create / school:org:update / school:org:delete / school:org:member
school:term:manage
school:notice:list / school:notice:create / school:notice:update / school:notice:withdraw
school:regulation:list / school:regulation:create / school:regulation:version
school:schedule:list / school:schedule:create / school:schedule:update / school:schedule:delete / school:schedule:swap / school:schedule:manage
```

均为 `sys_menu` 中的 BUTTON 行，`sub_code='school'`，默认只授学校管理员角色；查看端接口不设权限码，只校验登录 + 受众。

---

## 4. 页面与路由清单

`apps/school` 采用深色侧栏（参照主系统/物业），`/school/login` 为独立 standalone 页面。组件标识按 `componentPath` 注册表驱动（该子系统从一开始就走登记驱动，不再手写 `componentMap`）。

| 路由 | 页面 | 权限 | 说明 |
|---|---|---|---|
| `/school/login` | LoginPage | 公开 | 自有登录页，滑块/点选验证码 |
| `/school/` | DashboardPage | 登录 | 首页：未读数、今日课表、快捷入口 |
| `/school/notices` | NoticeManagePage | `school:notice:list` | 管理端通知列表（tvue-crud） |
| `/school/notices/create` | NoticeFormPage | `school:notice:create` | 发布：正文 + 受众选择器 |
| `/school/regulations` | RegulationManagePage | `school:regulation:list` | 章程列表 + 版本管理 |
| `/school/schedules` | ScheduleManagePage | `school:schedule:list` | 排课管理：周视图 + 冲突提示 |
| `/school/organizations` | OrganizationPage | `school:org:list` | 组织树 + 成员 |
| `/school/profile` | ProfilePage | `school:profile:list` | 学校档案 + 类型开关 |
| `/school/view/notices` | NoticeViewPage | 登录 | 查看端：可见通知列表 |
| `/school/view/regulations` | RegulationViewPage | 登录 | 查看端：章程与版本历史 |
| `/school/view/schedule` | ScheduleViewPage | 登录 | 查看端：周课表（班级/教师/学生自动切换） |

**前端约定**（项目铁律）：
- 表格统一 `@zhaoyifannan/tvue` 的 `tvue-crud`；`column.search:true` 必须绑定 `@search-change`/`@search-reset`，且 `done` 必须调用
- 列显隐用 `addDisplay/editDisplay/viewDisplay`，不用 `add:false`
- 样式优先 Tailwind utility class，不新增手写 CSS 规则块
- 国际化词条由 `sys_language` 注册表驱动，新增菜单按 `menu_code` 补 `sys_i18n_en_us_menu`

---

## 5. 实施计划（分阶段，每阶段单独交付确认）

| 阶段 | 内容 | 交付物 |
|---|---|---|
| **P0 底座** | 子系统注册、后端骨架、登录页、菜单 seed、平台代理与白名单 | 能从主系统切换器进入 `/school`，登录后可看到空菜单 |
| **P1 组织与档案** | `school_profile` / `school_feature` / `school_org` / `school_term` DDL + 管理接口 + 页面 | 能把一所学校配成大学或中学，维护组织树 |
| **P2 校园通知** | 通知/受众/回执 DDL + 管理端与查看端接口 + 页面 | 发布通知并按学院/班级/角色可见，已读统计 |
| **P3 章程通告** | 章程/版本 DDL + 版本切换事务 + 页面 | 章程版本可发布/归档，历史可查 |
| **P4 课程表** | 课表全套 DDL + 冲突检测 + 周视图页面 | 排课、调换、三视角查看 |
| **P5 家长端与打磨** | 家长关联、家长课表/通知、i18n、审计开关接入 | 完整可用 |

每阶段结束后重启 5000 Flask，跑 typecheck + build，再做接口回归。

---

## 6. 风险与设计边界

1. **通知受众 vs 数据范围**：`scope_clause()` 不适用，必须自建 audience 模型；`visible_dept_ids()` 可以复用，但前提是 `school_org.dept_id` 映射有效。组织节点删除/变更时必须同步 `sys_dept`。
2. **版本切换的原子性**：章程新版本生效必须同事务完成「旧版本 ARCHIVED + effective_to 回填 + 新版本 ACTIVE + current_version 更新」，否则会出现双 ACTIVE 或无 ACTIVE。
3. **课表冲突检测的性能**：当前设计用接口写入时检查（范围扫描），数据量到单校数万条时需要给 `(term_id, weekday, period_id)` 加复合索引并按周次分批查询，届时再评估是否引入排他锁。
4. **审计默认关闭**：现有 `audit_enabled` 默认 0，校务操作不会留痕；若需要操作追溯，需超管在日志页开启。
5. **家长端隐私**：家长只看关联学生的课表与面向家长的通知，不能看到全校名单；查看端所有接口都要按 `customer_id` + 关联关系过滤。

---

## 7. 核查依据

| 结论 | 来源 |
|---|---|
| `sys_customer` 字段与租户模型 | `backend/schema_customer.sql:10-40` |
| `PLATFORM_CUSTOMER_ID=1`、订阅豁免 | `backend/core/customer_context.py:21,113-193` |
| 子系统挂载自动发现 | `backend/app.py:226-257` |
| `sys_subsystem` 字段与 seed | `backend/video/schema.sql:791-807,1257-1284` |
| `sys_menu` / `sys_menu_component` 字段 | `backend/video/schema.sql:501-523`、`backend/schema_menu_component.sql:6-17` |
| 平台动态路由按 `componentPath` | `apps/platform/src/router/dynamic.ts:14-28,113-118` |
| `scope_clause` / `visible_dept_ids` 实现 | `backend/core/audit.py:310-362,264-307` |
| `require_perm` / `data_scope` 装饰器 | `backend/core/security.py:54-80` |
| 统一响应 `ok/fail` | `backend/video/responses.py:5-10`、`backend/property/responses.py:5-10` |
| 方案 A 登录与 Cookie 共享 | `apps/property/src/api.ts`、`apps/property/src/views/LoginPage.vue`、`backend/property/auth.py:8` |
| 后端登录子系统白名单 | `backend/video/routes/auth.py:160` |
| 子系统风格与登录页铁律 | `.workbuddy/memory/MEMORY.md:24-27` |

---

## 8. 实施落地说明（2026-12-03）

P0–P5 已按本文分阶段全部落地，实际交付与设计的差异如下：

### 8.1 文件清单
- 后端：`backend/school/`（`app.py`、`auth.py`、`common.py`、`responses.py`、`routes/{auth,menus,dashboard,profile,organization,notice,regulation,schedule}.py`）；回归脚本 `backend/scripts/verify_school_system_admin.py`。
- 迁移：`backend/schema_school.sql`（全量幂等，含 15 张业务表 + 子系统/菜单/组件/订阅/权限 seed + 版本递增）、`backend/rollback_school.sql`。
- 前端：`apps/school/`（独立 Vite 应用，base `/school/`、dev 端口 9003、standalone 登录页、深色侧栏布局）；`packages/shared/src/index.ts` 新增 `SCHOOL_BASE_PATH`/`SCHOOL_API_BASE` 与 `CurrentUser.schoolType/orgIds`。
- 集成：`apps/platform/vite.config.ts` 的 `subsystemProxy` 加 `/school`；`backend/core/customer_context.py` 与 `backend/video/routes/auth.py` 白名单加 `school`；后端主入口靠 `sys_subsystem` 自动挂载 `/school`，无需改 `backend/app.py`。

### 8.2 与设计稿的差异
- 迁移做成**一个全量幂等脚本**而非每阶段一个脚本，便于一次执行后直接联调；回滚脚本同样是单文件。
- 通知状态在 `DRAFT/PUBLISHED/WITHDRAWN` 之外增加 `SCHEDULED`；发布方式由前端选择，定时发布读取时条件 UPDATE 惰性生效，无后台线程。
- 组织节点新增时同事务创建 `sys_dept`（`dept_code=SCHOOL-<cid>-<orgCode>`），删除时级联清理；家长关联接口挂在 `/api/parents`，管理入口放在组织页。
- 冲突检测返回 409 且 `data` 为冲突明细数组，前端自动在错误提示中展示每条冲突原因。
- 日志审计走子系统 `after_request`，模块码为 `school:<resource>`，仍受全局 `audit_enabled`（默认关闭）约束。

### 8.3 部署与验收
1. 执行 `mysql -u<user> -p<db> < backend/schema_school.sql`（可重复执行），然后**重启 5000 端口 Flask**（后端不热重载）。
2. `pnpm dev:school` 启动校务前端；平台切换器自动出现「校务平台」卡片（订阅/权限按客户配置）。
3. 回归脚本：`cd backend && ../.venv/bin/python scripts/verify_school_system_admin.py`（校务子系统自有管理功能 + 越权防护，进程内 test_client，不占端口；脚本写入的测试数据在结束时清理）。
4. 全仓校验：`pnpm typecheck`（5/5）与 `pnpm build`（4/4）均已通过。

### 8.4 首次使用顺序
学校档案（设为大学/中学）→ 组织架构与学期 → 节次与课程字典 → 排课 → 发布通知/章程。平台运营方（customer_id=1）在 seed 阶段已默认订阅校务平台；客户学校需在中控「订阅管理」勾选 `school` 并给管理员角色勾选 `school:*` 权限码。
