# -*- coding: utf-8 -*-
"""装机脚本选择确认程序。

在交互菜单中选择要装机的系统（可多选），确认执行计划后按「公共预设 -> 所选系统」
顺序执行 backend/install/bundles/ 下归类后的 SQL，并可选执行校务种子与全库校验。

    py install.py                          # 交互选择系统
    py install.py --systems main,video     # 免交互安装指定系统
    py install.py --all                    # 安装全部系统
    py install.py --common-only            # 仅执行公共预设
    py install.py --dry-run --all          # 仅打印执行计划
    py install.py --rollback --systems property
"""

from __future__ import annotations

import argparse
import importlib.util
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "backend" / "install"))
import catalog  # noqa: E402

ROOT = catalog.ROOT_DIR
BACKEND = catalog.BACKEND_DIR
BUNDLES = catalog.BUNDLE_DIR


# ---------------------------------------------------------------- 输出

def info(msg: str) -> None:
    print(msg, flush=True)


def step(msg: str) -> None:
    info(f"\n>>> {msg}")


def ok(msg: str) -> None:
    info(f"    [OK] {msg}")


def warn(msg: str) -> None:
    info(f"    [!]  {msg}")


def die(msg: str) -> None:
    info(f"\n[FAIL] {msg}")
    sys.exit(1)


# ---------------------------------------------------------------- 选择

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="装机脚本选择确认程序（按系统归类）")
    p.add_argument("--systems", default=None,
                   help="要装机的系统，逗号分隔：main,video,property,school")
    p.add_argument("--all", action="store_true", help="选择全部系统")
    p.add_argument("--common-only", action="store_true", help="只执行公共预设，不装任何子系统")
    p.add_argument("--rollback", action="store_true", help="执行对应系统的回滚脚本（危险操作）")
    p.add_argument("--dry-run", action="store_true", help="只展示执行计划，不实际执行")
    p.add_argument("--yes", action="store_true", help="跳过二次确认")
    p.add_argument("--skip-seed", action="store_true", help="跳过校务种子数据灌入")
    for name in ("mysql-host", "mysql-port", "mysql-user", "mysql-password"):
        p.add_argument(f"--{name}", default=None)
    return p


def parse_systems(text: str, rollback: bool = False) -> list[str]:
    choices = [item.strip().lower() for item in text.split(",") if item.strip()]
    if not choices:
        raise ValueError("未选择任何系统")
    index_map = {str(i): key for i, key in enumerate(catalog.SYSTEM_KEYS, 1)}
    alias_map = {**{key: key for key in catalog.SYSTEM_KEYS},
                 "平台": "main", "视频": "video", "物业": "property", "校务": "school",
                 "智慧校园": "school", "a": "__all__", "all": "__all__",
                 "c": "__common__", "common": "__common__"}
    result: list[str] = []
    for choice in choices:
        token = index_map.get(choice, alias_map.get(choice, choice))
        if token == "__all__":
            return (["common"] if rollback else []) + list(catalog.SYSTEM_KEYS)
        if token == "__common__":
            return ["common"] if rollback else []
        if token not in catalog.SYSTEMS:
            raise ValueError(f"无法识别的系统：{choice}")
        if token not in result:
            result.append(token)
    return result


def choose_systems() -> tuple[list[str], bool]:
    """交互式选择系统，返回 (选中的系统列表, 是否回滚模式)。"""
    info("=" * 68)
    info("  装机脚本确认程序 · 按系统归类")
    info("=" * 68)
    info("  请选择要装机的系统（可多选，用逗号分隔，例如 1,3）：")
    for index, key in enumerate(catalog.SYSTEM_KEYS, 1):
        meta = catalog.SYSTEMS[key]
        info(f"    {index}) {meta['label']:<16} [{key}]  {meta['description']}")
    info("    A) 全部系统    C) 公共预设（装机=仅公共 / 回滚=公共预设）    R) 回滚模式    Q) 退出")
    info("-" * 68)
    rollback = False
    while True:
        raw = input("  你的选择 [A]: ").strip()
        if not raw:
            raw = "A"
        if raw.upper() in ("Q", "QUIT", "EXIT"):
            info("已取消。")
            sys.exit(0)
        if raw.upper() in ("R", "ROLLBACK"):
            rollback = True
            info("  [模式] 已切换为回滚模式；请继续选择要回滚的系统。")
            continue
        try:
            return parse_systems(raw, rollback), rollback
        except ValueError as exc:
            warn(str(exc))


def plan(selected: list[str], rollback: bool) -> list[dict]:
    """生成执行计划：装机恒先跑公共预设；回滚仅作用于所选分组（逆序）。"""
    groups = list(reversed(selected)) if rollback else ["common"] + selected
    steps: list[dict] = []
    for group in groups:
        sources = catalog.group_rollbacks(group) if rollback else catalog.group_sources(group)
        steps.append({
            "group": group,
            "label": "公共预设" if group == "common" else catalog.SYSTEMS[group]["label"],
            "bundle": f"rollback_{group}.sql" if rollback else f"{group}.sql",
            "sources": sources,
            "post_commands": [] if rollback or group == "common" else catalog.SYSTEMS[group]["post_commands"],
        })
    return steps


def print_plan(steps: list[dict], rollback: bool, args: argparse.Namespace) -> None:
    info("\n" + "=" * 68)
    info("  执行计划（" + ("回滚" if rollback else "装机") + "）")
    info("=" * 68)
    for index, item in enumerate(steps, 1):
        info(f"  {index}. {item['label']}  ->  backend/install/bundles/{item['bundle']}"
             f"（{len(item['sources'])} 个源脚本）")
        if item["post_commands"]:
            for cmd in item["post_commands"]:
                info(f"     + 附加步骤：{cmd['label']}")
    if not rollback and not args.skip_seed:
        info("  + 执行后校验：backend/scripts/scan_customer_zero.py")
    info("=" * 68)


def confirm(rollback: bool, args: argparse.Namespace) -> None:
    if args.yes:
        return
    prompt = ("  ⚠ 回滚会删除对应结构/数据，确认继续？输入 YES 确认："
              if rollback else "  确认按上述计划执行？[y/N]: ")
    answer = input(prompt).strip().lower()
    if rollback:
        if answer != "yes":
            info("已取消。")
            sys.exit(0)
    elif answer not in ("y", "yes"):
        info("已取消。")
        sys.exit(0)


# ---------------------------------------------------------------- 数据库连接

def load_db_config(args: argparse.Namespace) -> tuple[dict, str]:
    cfg = {"host": "127.0.0.1", "port": 3306, "user": "root",
           "password": "", "database": catalog.DB_NAME}
    config_file = BACKEND / "config.py"
    if config_file.is_file():
        spec = importlib.util.spec_from_file_location("_vm_install_db_cfg", config_file)
        module = importlib.util.module_from_spec(spec)
        try:
            spec.loader.exec_module(module)
            cfg.update({k: v for k, v in module.DB_CONFIG.items() if k in cfg})
        except Exception as exc:
            warn(f"读取 backend/config.py 失败（{exc}），使用默认连接参数")
    cfg["host"] = args.mysql_host or cfg["host"]
    cfg["port"] = int(args.mysql_port or cfg["port"])
    cfg["user"] = args.mysql_user or cfg["user"]
    cfg["database"] = catalog.DB_NAME

    if args.mysql_password:
        cfg["password"], source = args.mysql_password, "命令行参数"
    elif os.environ.get("MYSQL_PWD"):
        cfg["password"], source = os.environ["MYSQL_PWD"], "环境变量 MYSQL_PWD"
    elif cfg["password"] and cfg["password"] != "你的MySQL密码":
        source = "backend/config.py"
    else:
        import getpass
        try:
            cfg["password"] = getpass.getpass(f"  请输入 MySQL {cfg['user']} 密码: ")
        except (EOFError, KeyboardInterrupt):
            die("未获取到 MySQL 密码")
        source = "交互输入"
    if not cfg["password"]:
        die("MySQL 密码不能为空。可用 --mysql-password 指定。")
    ok(f"MySQL 连接：{cfg['user']}@{cfg['host']}:{cfg['port']}/{cfg['database']}（密码来源：{source}）")
    return cfg, source


def split_sql(text: str) -> list[str]:
    """拆分 SQL 为单条语句（处理 --/# 行注释、引号与字符串内分号）。"""
    statements, buf = [], []
    in_single = in_double = in_backtick = False
    i, length = 0, len(text)
    while i < length:
        ch = text[i]
        nxt = text[i + 1] if i + 1 < length else ""
        if not (in_single or in_double or in_backtick) and (
                ch == "#" or (ch == "-" and nxt == "-")):
            end = text.find("\n", i)
            if end == -1:
                break
            i = end
            continue
        if ch == "'" and not in_double and not in_backtick:
            if in_single and nxt == "'":
                buf.append("''")
                i += 2
                continue
            in_single = not in_single
        elif ch == '"' and not in_single and not in_backtick:
            in_double = not in_double
        elif ch == "`" and not in_single and not in_double:
            in_backtick = not in_backtick
        if ch == ";" and not (in_single or in_double or in_backtick):
            statement = "".join(buf).strip()
            if statement:
                statements.append(statement)
            buf = []
        else:
            buf.append(ch)
        i += 1
    tail = "".join(buf).strip()
    if tail:
        statements.append(tail)
    return statements


def find_mysql_cli() -> str | None:
    found = shutil.which("mysql")
    if found:
        return found
    if os.name == "nt":
        for drive in "CDEFGH":
            for pattern in (f"{drive}:\\Program Files\\MySQL\\*\\bin\\mysql.exe",
                            f"{drive}:\\Program Files (x86)\\MySQL\\*\\bin\\mysql.exe"):
                for path in __import__("glob").glob(pattern):
                    if Path(path).is_file():
                        return path
    for path in ("/usr/local/mysql/bin/mysql", "/opt/homebrew/bin/mysql", "/usr/bin/mysql"):
        if Path(path).is_file():
            return path
    return None


def apply_bundle(bundle: Path, cfg: dict, mysql_cli: str | None) -> None:
    text = bundle.read_text(encoding="utf-8")
    if mysql_cli:
        env = os.environ.copy()
        env["MYSQL_PWD"] = cfg["password"]
        with bundle.open("r", encoding="utf-8") as handle:
            result = subprocess.run(
                [mysql_cli, "-h", cfg["host"], "-P", str(cfg["port"]), "-u", cfg["user"],
                 "--default-character-set=utf8mb4", cfg["database"]],
                stdin=handle, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                text=True, errors="replace", env=env,
            )
        if result.returncode == 0:
            ok(f"已执行 {bundle.name}（mysql 客户端）")
            return
        die(f"执行 {bundle.name} 失败：{(result.stderr or '').strip()[:600]}")

    try:
        import pymysql
    except ImportError:
        die("未找到 mysql 客户端且未安装 pymysql；请先执行 py setup.py 初始化环境。")
    conn = pymysql.connect(
        host=cfg["host"], port=cfg["port"], user=cfg["user"],
        password=cfg["password"], database=cfg["database"], charset="utf8mb4",
        autocommit=True, connect_timeout=8,
    )
    try:
        statements = split_sql(text)
        with conn.cursor() as cur:
            for index, statement in enumerate(statements, 1):
                try:
                    cur.execute(statement)
                    if cur.description:
                        cur.fetchall()
                except Exception as exc:
                    die(f"{bundle.name} 第 {index}/{len(statements)} 条语句失败：{exc}\n"
                        f"         片段：{statement[:140].replace(chr(10), ' ')}")
        ok(f"已执行 {bundle.name}（PyMySQL 逐句，{len(statements)} 条）")
    finally:
        conn.close()


def post_python() -> str:
    """附加步骤优先使用项目虚拟环境（依赖齐全），否则回退当前解释器。"""
    venv = ROOT / ".venv"
    candidate = (venv / "Scripts" / "python.exe" if os.name == "nt"
                 else venv / "bin" / "python")
    return str(candidate) if candidate.is_file() else sys.executable


def run_post_command(command: dict) -> None:
    step(f"附加步骤：{command['label']}")
    result = subprocess.run([post_python(), "-m", command["module"]],
                            cwd=command["cwd"])
    if result.returncode != 0:
        die(f"附加步骤执行失败：{command['label']}")
    ok(f"附加步骤完成：{command['label']}")


def run_audit() -> None:
    script = BACKEND / "scripts" / "scan_customer_zero.py"
    if not script.is_file():
        warn("未找到 scan_customer_zero.py，跳过全库校验")
        return
    step("全库合规校验（scan_customer_zero.py）")
    result = subprocess.run([post_python(), str(script)], cwd=str(ROOT))
    if result.returncode != 0:
        warn("全库扫描未通过，请按上述输出排查 customer_id=0 问题")
    else:
        ok("全库扫描完成")


# ---------------------------------------------------------------- 主流程

def main() -> None:
    args = build_parser().parse_args()
    if args.all:
        selected = (["common"] if args.rollback else []) + list(catalog.SYSTEM_KEYS)
    elif args.common_only:
        selected = ["common"] if args.rollback else []
    elif args.systems is not None:
        try:
            selected = parse_systems(args.systems, args.rollback)
        except ValueError as exc:
            die(str(exc))
    else:
        selected, args.rollback = choose_systems()

    steps = plan(selected, args.rollback)
    print_plan(steps, args.rollback, args)
    if args.dry_run:
        info("\n[DRY-RUN] 仅展示计划，未执行任何操作。")
        return
    confirm(args.rollback, args)

    cfg, _ = load_db_config(args)
    mysql_cli = find_mysql_cli()
    if not mysql_cli:
        warn("未找到 mysql 客户端，将使用 PyMySQL 逐句执行")

    for item in steps:
        step(f"{item['label']} -> {item['bundle']}")
        apply_bundle(BUNDLES / item["bundle"], cfg, mysql_cli)
        if not args.rollback:
            for command in item["post_commands"]:
                if args.skip_seed and command.get("seedOnly"):
                    continue
                run_post_command(command)

    if not args.rollback:
        run_audit()
        info("\n[DONE] 装机完成。启动后端：python3 backend/app.py（8000 端口）")
    else:
        info("\n[DONE] 回滚完成。请按需重启后端服务。")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        info("\n已取消。")
        sys.exit(130)
