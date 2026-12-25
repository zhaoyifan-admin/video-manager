# 中型管理系统（多子系统平台）

一套以「平台 + 子系统」组织的本地 / 局域网管理系统。平台（主系统）提供统一登录、动态菜单、RBAC 权限与多客户管理；视频、物业、智慧校园三个子系统按统一范式挂在各自 URL 前缀下，共享同一签名会话与账号体系。新增子系统按 `backend/<name>/` + `apps/<name>/` 建立目录即可接入。

技术栈：

- **后端**：Python Flask（DispatcherMiddleware 挂载子系统）+ PyMySQL + MySQL 8.0；平台内核位于 `backend/core/`
- **前端**：pnpm workspace + turbo monorepo，Vue3 + TypeScript + Pinia + Vue Router + vue-i18n；平台与物业 / 校务使用 Element Plus + `@zhaoyifannan/tvue` + Tailwind CSS v4，视频子系统为 Netflix 暗红风格 Tailwind 实现

## 架构与 URL 分区

唯一外层入口为 `backend/app.py`（WSGI），平台与各子系统由它统一托管：

| 系统 | 前端目录 | 后端目录 | URL 前缀 | dev 端口 | 说明 |
|---|---|---|---|---|---|
| 平台（主系统） | `apps/platform` | `backend/core/`（内核） | `/` | 9000 | 登录、控制台、`/api/auth/*`、`/api/system/*`、`/api/logs/*` |
| 视频子系统 | `apps/video` | `backend/video/` | `/video/` | 9001 | 业务接口在 `/video/api/*` |
| 物业子系统 | `apps/property` | `backend/property/` | `/property/` | 9002 | 业务接口在 `/property/api/*` |
| 智慧校园子系统 | `apps/school` | `backend/school/` | `/school/` | 9003 | 业务接口在 `/school/api/*` |

- 各前端 `.env` 采用 Vben 式三层分层（`.env` → `.env.development` / `.env.production` 依次覆盖），`VITE_PORT` 均 `strictPort`，端口被占用直接报错不静默漂移
- 生产态：`pnpm build` 由 turbo 依次产出四个应用的 `dist/`，全部由 Flask 同源托管，前端请求走相对路径直连，无代理层
- 开发态：平台 dev server 内置子系统代理（`apps/platform/vite.config.ts` 的 `subsystemProxy`），未启动对应 dev server 时返回 502 明确提示；**新增子系统必须在此同时补 server / preview 代理**

## 功能概览

### 平台控制台（`/`）

- **基座**：统一登录（含 aj-captcha 行为验证码，文字点选 / 滑块拼图双题型）、后端下发菜单与权限码、动态路由（`sys_menu_component.component_path` + `import.meta.glob`）、按钮级 `v-permission`
- **组织与权限**：用户 / 角色 / 菜单 / 部门 / 岗位 CRUD，多角色、Excel 导入导出、密码策略；角色归属（`sys_role.created_scope`）区分主系统建立与子系统自建（后者属子系统隐私，主系统不可见）
- **多客户**：客户 CRUD、子系统订阅（订阅 + 菜单权限双条件）、客户维度数据权限 `data_scope`（ALL / DEPT_TREE / DEPT / CUSTOM / SELF，多角色取最宽）
- **基础设施**：字典（类型 / 项，缓存翻译）、参数 `sys_config`、通知公告（草稿 / 定时发布 / 撤回、已读回执）
- **审计**：操作 / 登录 / 异常三类日志（只增不改），敏感字段递归脱敏落库，平台写操作与登录自动埋点；审计总开关 `sys_config.audit_enabled`
- **国际化**：`sys_language` 单一来源，译文按语言独立分表 `sys_i18n_<lang>_*`

### 视频子系统（`/video/`）

- 视频增删查改、关键词搜索、多标签、影视类型、分页、多维度排序、合集筛选、批量操作
- 播放页：收藏、续播（按用户进度）、WebVTT 字幕、编码不兼容提示（ffprobe 探测）；播放计数按「用户 + 视频 + 天」去重
- 审核闭环：上传 → 待审核 → 管理员通过 / 驳回（必填理由）→ 重新送审，全程 `video_audit_logs` 留痕
- 存储：自定义保存目录（外接硬盘）、目录浏览、批量导入、存储体检（源文件丢失巡检）、批量路径重定位；路径白名单 + `realpath` 防穿越
- 封面：后台异步 ffmpeg 抽帧，首屏占位图自动补图

### 物业子系统（`/property/`）

空间档案、资产管理、收费账单、客户与菜单管理等模块；侧栏菜单统一由主系统 `sys_menu` 下发，路由后端化（`component_props` / `route_hidden`），具备子系统自有的账号角色管理（`property-admin` 模板角色）。

### 智慧校园子系统（`/school/`）

由 `backend/school/domains/` 按业务域组织（学工 / 教务 / 财务 / 人事 / 一卡通 / 门户 / 数据看板等 25 个台账域），188 张业务表由 `school/gen_schema.py` 生成（**禁止手改 `sql/school/schema_school.sql`**），菜单 / 按钮 / 组件唯一事实源为 `school/seed_def.py`（`seed.py` 灌入）；账号角色管理与 `school-admin` 模板角色同物业范式。

## 目录结构

```
video-manager/
├── backend/                        # ★ 后端（主系统 + 各子系统）
│   ├── app.py                      # ★ 唯一外层入口（WSGI）：平台 + DispatcherMiddleware 挂载子系统
│   ├── config.py / config.example.py  # ★ 全系统共用配置（含数据库密码，不入库）
│   ├── requirements.txt            # 全系统共用 Python 依赖
│   ├── core/                       # 平台内核：rbac / cache / audit / security / captcha / i18n_store
│   │   │                           #   customer_context / subsystem_admin / subsystem_code
│   │   └── modules/system/         # /api/system 接口：users / roles / menus / depts / posts /
│   │                               #   customers / subsystems / dictionaries / configs / notices …
│   ├── video/                      # 视频子系统后端（routes/、schema.sql、storage.py、tests/）
│   ├── property/                   # 物业子系统后端（routes/：assets、billing、dashboard、system_admin…）
│   ├── school/                     # 智慧校园后端（domains/ 业务域、gen_schema.py、seed.py、seed_def.py）
│   ├── sql/                        # ★ 按系统归类的装机 SQL（common/main/video/property/school）
│   │   ├── common/                 # 公共预设基线 base_schema.sql + 跨系统前滚/回滚
│   │   └── <system>/               # 各系统专属 schema_*.sql / rollback_*.sql 成对存放
│   ├── scripts/                    # 校验工具：scan_customer_zero.py 等只读巡检
│   ├── INSTALL.md                  # ★ 装机与数据库迁移规范（SQL 脚本唯一索引，A 类 29 步）
│   ├── CUSTOMER_API_CONTRACT.md    # ★ 多客户 / 角色 / 数据权限 / 审计契约（现行口径）
│   └── MENU_COMPONENT_CONTRACT.md  # ★ 菜单组件标识注册表契约
├── apps/                           # ★ pnpm monorepo 前端应用
│   ├── platform/                   # 平台前端（登录 + 控制台，Element Plus + tvue）
│   ├── video/                      # 视频子系统前端（Netflix 暗红风格）
│   ├── property/                   # 物业子系统前端
│   ├── school/                     # 智慧校园子系统前端
│   └── 各 app 均含：vite.config.ts / .env 分层 / src/{api,router,stores,views,locales,…}
├── packages/shared/                # 跨应用 TS 类型与常量
├── install.py                      # ★ 装机脚本选择确认程序（按系统选择并二次确认）
├── setup.py                        # ★ 新电脑一键安装程序（幂等，可重复运行）
├── install.bat                     # Windows 双击入口（调用 install.py）
├── package.json / pnpm-workspace.yaml / turbo.json / tsconfig.base.json
└── pyproject.toml                  # Python 项目元数据（uv 管理，requires-python >= 3.12）
```

## 新电脑一键安装（推荐）

### 前置条件（系统级软件，只装一次）

| 软件 | 版本 | 说明 |
|---|---|---|
| Python | 3.12+ | 安装时勾选 `Add python.exe to PATH` |
| Node.js | 22.12+（engines 约束） | 自带 npm |
| MySQL | 8.0+ | 服务已启动，知道 root 密码 |
| ffmpeg / ffprobe | 可选 | 缺了也能跑，只是不抽封面、播放页不做编码探测 |

空机器可用 winget 一次补齐（MySQL 还需在 Installer 里完成初始化并记住 root 密码）：

```powershell
winget install Python.Python.3.13 OpenJS.NodeJS.LTS Gyan.FFmpeg
```

### 一条命令

```powershell
# 方式一：双击 install.bat
# 方式二：命令行（首次只问一次 MySQL root 密码）
py setup.py
# 完全免交互：
py setup.py --mysql-password 你的MySQL密码 --admin-password 你的强密码 --with-ffmpeg
```

安装程序幂等：可反复运行，不覆盖已有 `config.py` 自定义配置、不清空数据、不重复建超管；验收用 Flask `test_client` 进程内完成，不占用 8000/9000 端口。自动完成的步骤：

1. 环境检查（Python / Node / MySQL 端口）
2. 创建 `backend/video/venv` 并按 `backend/requirements.txt` 安装依赖
3. 由 `config.example.py` 生成 `backend/config.py`（填数据库密码 + 随机 64 位 SECRET_KEY）
4. 执行 `backend/sql/common/base_schema.sql` 建库建表（幂等补列，存量数据不动）
5. 补建超管 `admin`（已存在则跳过，不覆盖密码）
6. 根目录 `pnpm install` + `pnpm build`（turbo 产出四个前端）
7. 检查 ffmpeg（`--with-ffmpeg` 时 winget 安装）、创建运行目录
8. 冒烟验收（首页 / SPA 回退 / 静态资源 / 接口 / 登录态）

> **注意**：`setup.py` 只执行基线 `sql/common/base_schema.sql`；多客户 / 菜单组件 / 物业 / 校务等 A 类装机脚本需按 `backend/INSTALL.md` §三 的 24 步顺序补跑（新装库全跑，全部幂等）。跑完执行 `python3 backend/scripts/scan_customer_zero.py` 校验，结论须为「全库合规，无 customer_id=0」。

### 装完之后

```powershell
backend\video\venv\Scripts\python backend\app.py
```

打开 `http://127.0.0.1:8000/` 进入平台登录（默认超管 `admin / admin123`，**上线后立即改密**），登录后从控制台进入各子系统。

### 常用参数

| 参数 | 说明 |
|---|---|
| `--mysql-host / --mysql-port / --mysql-user` | 非默认连接（默认 `127.0.0.1 / 3306 / root`） |
| `--mysql-password` | 不填时依次读 `MYSQL_PWD` 环境变量、已有 `config.py`，最后交互询问 |
| `--admin-password` | 首次创建超管时的密码 |
| `--with-ffmpeg` | 缺 ffmpeg 时用 winget 安装 |
| `--skip-frontend` / `--no-verify` | 排错时跳过前端构建 / 跳过冒烟验收 |

## 配置说明（backend/config.py）

| 配置 | 说明 |
|---|---|
| `DB_CONFIG.password` | MySQL 密码 |
| `SECRET_KEY` | 会话签名密钥，≥32 位随机值；占位符会在启动时直接报错 |
| `MEDIA_ROOTS` | 额外的媒体根目录白名单（视频子系统使用） |
| `ALLOWED_VIDEO_EXTS` | 允许入库的视频扩展名 |
| `CAPTCHA_ENABLED` / `CAPTCHA_TYPE` | 登录行为验证码开关与题型（clickWord / blockPuzzle） |
| `REGISTRATION_ENABLED` | 是否开放注册；关闭后由管理员建账号 |
| `MAX_VIDEOS_PER_USER` | 单用户视频数上限，0 不限 |
| `DEBUG` | 开发调试开关，局域网 / 公网部署务必保持 `False` |
| `CORS_ORIGINS` | 允许跨域来源；同源部署留空 |

## 开发指南

```powershell
pnpm install                # workspace 统一安装（锁文件唯一：根 pnpm-lock.yaml）
pnpm dev                    # turbo 并行启动全部前端（platform 9000 / video 9001 / property 9002 / school 9003）
pnpm dev:platform           # 只启动平台
pnpm build                  # 依次构建四个前端到各 app 的 dist/
pnpm typecheck              # turbo 全量 vue-tsc 类型检查
```

- 后端启动：`python3 backend/app.py`（8000 端口）；改后端 Python 代码后须**重启 Flask 进程**（`DEBUG=False` 不自动重载）
- 生产 / 局域网长期运行：`cd backend && venv 的 python -m waitress --host=0.0.0.0 --port=8080 app:application`
- 新增子系统步骤：`backend/<name>/` 建后端包（`app.py` 提供 `create_app()`）→ `apps/<name>/` 建前端应用 → `backend/app.py` 按范式挂载 → `apps/platform/vite.config.ts` 的 `subsystemProxy` 补 server / preview 代理 → `sys_subsystem` 登记并配菜单

## 多客户与权限模型（要点）

详细契约见 `backend/CUSTOMER_API_CONTRACT.md`（唯一现行口径）、组件注册表见 `backend/MENU_COMPONENT_CONTRACT.md`：

- **有迹可查铁律**：任何业务数据必须有真实主体归属，`customer_id=0` 禁止出现；平台自用数据归 `sys_customer.id=1`；日志主体未知落 NULL；`scan_customer_zero.py` 全库校验
- **角色归属铁律**：真源为 `sys_role(customer_id, sub_code, created_scope)`；`sub_code='main'` ⇔ `customer_id=1`；子系统自建角色（`created_scope`=子系统编码）属子系统隐私，主系统不下发、直访 403
- **客户上下文**：只信任 `users.customer_id`，禁止以请求参数里的 `customerId` 鉴权；非超管跨客户 / 未订阅子系统一律 403
- **权限缓存**：权限 / 角色 / 订阅写操作后递增 `sys_config.permission_version` 并清缓存，前端 `auth.refreshMe()` 即时生效
- **登录约束**：登录必须至少绑定一个启用角色

## 装机脚本规范

全部建表 / 迁移 / 回滚脚本以 `backend/INSTALL.md` 为唯一索引：

- 命名 `schema_<主题>.sql` + 配套 `rollback_<主题>.sql`；脚本头写清作用 / 幂等性 / 依赖 / 回滚 / 校验
- 一律用 `information_schema` 判列 + `PREPARE/EXECUTE` 保证幂等；LIKE 通配符写 `%%`（PyMySQL 占位符）
- 新装库按 §三 29 步顺序全跑；存量库先跑 `scan_customer_zero.py` 摸底，再按 §四 场景表补跑
- `sql/school/schema_school.sql` 为生成物，重新生成：`cd backend && python3 -m school.gen_schema`
- 每次变更后统一校验：全库扫描 → 权限版本递增 → 组件路径存在性 → 跨客户越权自测

### 按系统选择与执行（推荐）

```powershell
py install.py                       # 交互选择要装机的系统（可多选 / 全部 / 仅公共预设 / 回滚）
py install.py --systems main,video  # 免交互安装指定系统
py install.py --all --dry-run       # 预览全部系统的执行计划
```

脚本按「公共预设 + 各系统」归类合并到 `backend/install/bundles/`，分组与顺序由 `backend/install/catalog.py` 单一真源维护；修改源脚本后执行 `python3 backend/install/build_bundles.py` 重建合并文件。详见 `backend/INSTALL.md` §六。

## 测试

```powershell
cd backend/video
venv/bin/python tests/test_core.py   # Windows: venv\Scripts\python tests\test_core.py
```

覆盖：路径白名单、审核绕过防护、播放计数去重、续播、驳回通知已读、权限、看板、排序与合集、存储体检与重定位预览、批量导入路径校验。测试账号用 `__test_` 前缀，结束后外键级联清理。校务回归另见 `backend/scripts/verify_school_system_admin.py`。

## 迁移到其他电脑（含历史数据）

1. 新机先按「一键安装」跑通基线，再按 `INSTALL.md` 补齐 A 类脚本
2. 旧机导出：`mysqldump -u root -p video_manager > video_manager.sql`；新机导入；安装程序幂等不会清空已有数据
3. 拷贝 `backend/video/uploads/`、`backend/video/thumbs/` 及外接硬盘媒体目录
4. 绝对路径变了：用「站点管理 → 存储体检 → 批量路径重定位」整体替换前缀（只换路径不触发重新审核）；新目录不在白名单时登记 `MEDIA_ROOTS`
5. 想保留登录态：把旧机 `config.py` 的 `SECRET_KEY` 抄到新机，核对数据库密码后重跑 `py setup.py` 验收
