"""表元数据模型：解析列定义、装配公共字段、生成 DDL。

设计要点
--------
1. 业务表只在 `schema_def.py` 里声明**业务列**，公共字段由本模块统一追加，
   保证 180 张表的租户键、审计字段、逻辑删除语义完全一致。
2. 元数据是单一事实源：DDL 生成、CRUD 蓝图工厂、前端表单字段三处共用，
   避免「表已建但接口缺字段」这类漂移。
3. 租户键沿用平台语义，用 `customer_id`（对齐 sys_customer.id），
   不引入独立 tenant_id，与 platform / video / property 三个子系统保持一致。
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

# 解析一行列定义：name TYPE [NOT NULL] [DEFAULT x] ['注释']
_COLUMN_RE = re.compile(
    r"^(?P<name>[a-z_][a-z0-9_]*)\s+"
    r"(?P<type>[A-Z]+(?:\(\d+(?:,\s*\d+)?\))?(?:\s+UNSIGNED)?)"
    r"(?P<notnull>\s+NOT\s+NULL)?"
    r"(?P<nullable>\s+NULL)?"
    r"(?P<default>\s+DEFAULT\s+(?:'[^']*'|\"[^\"]*\"|[^\s]+))?"
    r"(?:\s+'(?P<comment>[^']*)')?\s*$"
)


@dataclass(frozen=True)
class Column:
    """一列的元数据。"""

    name: str
    sql_type: str
    comment: str = ""
    required: bool = False
    # DEFAULT 子句的原始 SQL 表达式（不含 DEFAULT 关键字），空表示无默认值
    default: str = ""
    # 参与列表查询的过滤字段（等值过滤，逗号分隔多值）
    filterable: bool = False
    # 列表默认排序方向：asc / desc / None
    sortable: bool = False
    # 前端表单控件：input / textarea / number / select / date / datetime / switch
    widget: str = "input"
    # select 控件的字典编码
    dict_code: str = ""
    # 该列是否在详情页作为「扩展字段」折叠展示
    advanced: bool = False
    # 枚举选项：(取值, 中文含义)；由列注释中的枚举说明解析而来
    options: tuple[tuple[str, str], ...] = ()
    # 表格 / 表单展示用的中文标签（已剥离注释里的枚举说明）
    label: str = ""

    def ddl(self) -> str:
        parts = [f"  `{self.name}`", self.sql_type]
        if self.required:
            parts.append("NOT NULL")
        if self.default:
            parts.append(f"DEFAULT {self.default}")
        return " ".join(parts)


@dataclass
class Index:
    """一个索引。"""

    name: str
    columns: list[str]
    unique: bool = False


@dataclass
class Table:
    """一张业务表的完整定义。"""

    name: str
    label: str
    domain: str
    columns: list[Column]
    indexes: list[Index] = field(default_factory=list)
    # 该表是否为「主数据」（字典 / 配置类），主数据不做逻辑删除硬约束
    master: bool = False
    # 唯一键列（同一租户内唯一）
    unique_keys: list[list[str]] = field(default_factory=list)
    # 默认排序字段
    default_sort: str = "id"
    default_order: str = "desc"

    @property
    def prefix(self) -> str:
        return self.name.split("_", 1)[0]

    def column(self, name: str) -> Column | None:
        for col in self.columns:
            if col.name == name:
                return col
        return None

    @property
    def business_columns(self) -> list[Column]:
        return [c for c in self.columns if c.name not in COMMON_COLUMN_NAMES]


# ---------------------------------------------------------------------------
# 公共字段：所有业务表必备
# ---------------------------------------------------------------------------
COMMON_COLUMNS: list[Column] = [
    Column("id", "BIGINT UNSIGNED", "主键"),
    Column("customer_id", "INT UNSIGNED", "租户 ID，对齐 sys_customer.id", required=True, default="0"),
    Column("campus_id", "INT UNSIGNED", "校区 ID", required=True, default="0"),
    Column("org_id", "INT UNSIGNED", "归属组织 ID", required=True, default="0"),
    Column("create_by", "INT UNSIGNED", "创建人", default="0"),
    Column("create_time", "DATETIME", "创建时间"),
    Column("update_by", "INT UNSIGNED", "更新人", default="0"),
    Column("update_time", "DATETIME", "更新时间"),
    Column("del_flag", "TINYINT(1)", "逻辑删除：0 否 1 是", required=True, default="0"),
    Column("remark", "VARCHAR(500)", "备注", default="''"),
    Column("ext_json", "JSON", "扩展字段，承载学段差异"),
]

COMMON_COLUMN_NAMES = {c.name for c in COMMON_COLUMNS}


# ---------------------------------------------------------------------------
# 列注释中的枚举说明解析
# ---------------------------------------------------------------------------
# 列注释承担了两个职责：既说明字段含义，又常常附带枚举取值说明，例如
#   attend_type VARCHAR(32) NOT NULL 'PRESENT 出勤 / LATE 迟到 / ABSENT 缺勤'
# 直接把注释当标签会让表头变成一长串英文枚举。这里把两者拆开：
#   - 注释前半段的「字段语义」作为中文标签
#   - 注释里的 `代码 中文名` 序列解析为枚举选项，供 select 控件与列表展示使用

#: 枚举项格式：`代码 中文名`（代码为全大写标识符，中文名可含空格）
_ENUM_ITEM_RE = re.compile(r"^(?P<code>[A-Z][A-Z0-9_]*)\s+(?P<label>\S.*)$")

#: 纯代码枚举项（注释里只写代码没写中文名）
_PURE_CODE_RE = re.compile(r"^[A-Z][A-Z0-9_]*$")

#: 纯代码枚举的中文兜底词典（覆盖数据权限范围、流程状态等高频取值）
_CODE_LABELS = {
    "ALL": "全部", "CAMPUS": "本校区", "ORG_CHILD": "本部门及下级",
    "ORG": "本部门", "CLASS": "本班", "TEACH_CLASS": "授课班级",
    "SELF": "仅本人", "CUSTOM": "自定义",
    "DRAFT": "草稿", "PENDING": "待处理", "SUBMITTED": "已提交",
    "APPROVED": "已通过", "REJECTED": "已驳回", "CANCELED": "已取消",
    "FINISHED": "已完成", "CLOSED": "已关闭", "ACTIVE": "启用",
    "INACTIVE": "停用", "STOPPED": "已停用", "PUBLISHED": "已发布",
    "DAY": "按日", "MONTH": "按月", "YEAR": "按年", "NEVER": "不重置",
    "DAILY": "每日", "WEEKLY": "每周", "SEMESTER": "两学期",
    "TRIMESTER": "三学期", "MIDDLE": "中学", "UNIVERSITY": "大学",
    "PRIMARY": "小学", "VOCATIONAL": "职校",
}

#: 注释里的枚举说明通常以「：」引出字段语义，如 `通知级别：ALL 全部 / IMPORTANT 重要`
_ENUM_PREFIX_SEP = "："

#: 常见列名后缀 → 中文标签后缀。用于在缺少显式语义时推导标签。
_SUFFIX_LABELS = {
    "type": "类型",
    "status": "状态",
    "source": "来源",
    "method": "方式",
    "mode": "模式",
    "level": "级别",
    "category": "分类",
    "grade": "等级",
    "flag": "标识",
    "code": "编码",
    "name": "名称",
    "no": "编号",
    "date": "日期",
    "time": "时间",
    "way": "方式",
    "result": "结果",
    "scope": "范围",
    "reason": "原因",
    "role": "角色",
    "role_type": "角色类型",
    "cycle": "周期",
    "policy": "策略",
    "action": "操作",
    "remark": "备注",
    "address": "地址",
    "phone": "电话",
    "email": "邮箱",
    "amount": "金额",
    "price": "价格",
    "qty": "数量",
    "count": "数量",
    "score": "分数",
    "result_type": "结果类型",
    "dimension": "维度",
    "direction": "方向",
    "urgency": "紧急程度",
    "priority": "优先级",
    "urgency_level": "紧急程度",
}

#: 列名前缀 → 中文前缀（按最长匹配优先）。用于把 `attend_type` 推成「考勤类型」。
_PREFIX_LABELS = {
    "attend": "考勤", "attendance": "考勤", "check": "签到", "leave": "请假",
    "award": "奖惩", "punish": "处分", "aid": "资助", "psych": "心理",
    "moral": "德育", "evaluate": "综合素质", "evaluation": "综合素质",
    "guard": "监护", "guardian": "监护", "dorm": "宿舍", "bed": "床位",
    "course": "课程", "class": "班级", "term": "学期", "period": "节次",
    "exam": "考试", "score": "成绩", "textbook": "教材", "workload": "工作量",
    "lesson": "听课", "program": "培养方案", "schedule": "排课",
    "enroll": "报名", "admit": "录取", "plan": "计划",
    "project": "项目", "achievement": "成果", "lab": "实验室",
    "thesis": "论文", "supervisor": "导师", "employ": "就业", "recruit": "招聘",
    "employee": "员工", "position": "岗位", "contract": "合同",
    "transfer": "异动", "payroll": "薪酬", "performance": "考核",
    "title": "职称", "training": "培训",
    "building": "楼栋", "floor": "楼层", "space": "空间", "room": "房间",
    "booking": "预约", "energy": "能耗", "equipment": "设备",
    "item": "物品", "asset": "资产", "category": "分类", "transaction": "变动",
    "maintain": "维保", "supplier": "供应商",
    "requirement": "需求", "purchase": "采购", "receipt": "验收", "repair": "报修",
    "clean": "保洁", "green": "绿化", "canteen": "餐饮", "stall": "档口",
    "dish": "菜品", "menu": "菜单", "line": "线路", "stop": "站点",
    "vehicle": "车辆", "traffic": "班车",
    "notice": "公告", "board": "公告栏", "topic": "话题", "comment": "回复",
    "report": "举报", "sensitive": "敏感词", "alumnus": "校友",
    "book": "图书", "copy": "副本", "lend": "借阅", "reader": "读者",
    "seat": "座位",
    "account": "账户", "card": "卡", "topup": "充值", "txn": "交易",
    "subsidy": "补贴", "limit": "限额", "merchant": "商户", "reconcile": "对账",
    "device": "设备", "visitor": "访客", "patrol": "巡更", "hazard": "隐患",
    "emergency": "应急", "incident": "事件", "access": "门禁",
    "instance": "实例", "task": "任务", "definition": "定义", "node": "节点",
    "activity": "活动", "signup": "报名", "vol": "志愿", "union": "组织",
    "club": "社团", "member": "成员",
    "fee": "收费", "bill": "账单", "payment": "缴费", "arrears": "欠费",
    "voucher": "凭证", "budget": "预算", "reimburse": "报销",
    "indicator": "指标", "warn": "预警", "dashboard": "看板",
    "message": "消息", "template": "模板", "channel": "通道",
    "resource": "资源", "question": "题目", "homework": "作业", "wrong": "错题",
    "qa": "答疑", "online": "在线",
    "campus": "校区", "org": "组织", "user": "用户", "role": "角色",
    "menu": "菜单", "dict": "字典", "config": "配置", "job": "定时任务",
    "code_rule": "编码规则", "file": "附件", "data_scope": "数据权限",
    "holiday": "节假日", "calendar": "日历", "schedule_period": "作息",
    "meal": "餐次", "safety": "安全", "energy_reading": "能耗",
    # 无专属业务前缀的通用列，按列名整体给中文名
    "status": "状态", "type": "类型", "scope": "范围", "level": "级别",
    "person": "人员", "school": "学校", "template_type": "模板类型",
    "equip": "设备", "meter": "仪表", "assessment": "考核方式",
    "member_role": "成员角色", "approver": "审批人", "applicant": "申请人",
    "reporter": "举报人", "operator": "操作人", "handler": "处理人",
    "reviewer": "审核人", "creator": "创建人", "auditor": "稽核人",
    "attend_type": "考勤类型", "check_source": "签到来源",
    "check_method": "签到方式", "check_type": "签到类型",
    "charge_cycle": "收费周期", "settle_cycle": "结算周期",
    "term_pattern": "学期制", "seq_reset": "流水号重置周期",
    "notify_level": "通知级别", "member_type": "成员类型",
    "campus_type": "校区类型", "org_type": "组织类型",
    "person_type": "人员类型", "template_type": "模板类型",
    "school_type": "学校类型", "scope_type": "范围类型",
    "meter_type": "仪表类型", "equip_type": "设备类型",
    "stall_type": "档口类型", "dish_type": "菜品类型",
    "meal_type": "餐次类型", "line_type": "线路类型",
    "stop_type": "站点类型", "vehicle_type": "车辆类型",
    "member_role": "成员角色", "dimension": "统计维度",
    "direction": "收支方向", "urgency": "紧急程度", "level_name": "等级名称",
    "unit_nature": "单位性质", "charge_cycle": "收费周期",
    "compare_type": "对比方式", "person_no": "工号 / 学号",
    "floor_name": "楼层名称", "capacity": "容纳人数",
}


def _derive_label(column_name: str) -> str:
    """由列名推导中文标签（列注释里没有显式语义时使用）。

    优先级：全名查表 → 「前缀 + 后缀」拼接 → 单独后缀 → 单独前缀。
    """
    # 1. 全名直接命中
    if column_name in _PREFIX_LABELS:
        return _PREFIX_LABELS[column_name]
    if column_name in _SUFFIX_LABELS:
        return _SUFFIX_LABELS[column_name]

    parts = column_name.split("_")
    if len(parts) < 2:
        return column_name

    # 2. 前缀 + 后缀：attend_type → 考勤类型
    prefix_label = ""
    prefix_size = 0
    for size in range(len(parts) - 1, 0, -1):
        prefix = "_".join(parts[:size])
        if prefix in _PREFIX_LABELS:
            prefix_label = _PREFIX_LABELS[prefix]
            prefix_size = size
            break
    if prefix_label:
        rest = parts[prefix_size:]
        tail = _SUFFIX_LABELS.get("_".join(rest))
        if tail:
            return f"{prefix_label}{tail}"
        return prefix_label

    # 3. 仅后缀命中：xxx_status → xxx状态
    tail = _SUFFIX_LABELS.get("_".join(parts[-2:])) or _SUFFIX_LABELS.get(parts[-1])
    if tail:
        base = _derive_label("_".join(parts[:-1])) if len(parts) > 1 else ""
        if base and base != "_".join(parts[:-1]):
            return f"{base}{tail}"
        return tail
    return column_name


def parse_enum_options(comment: str) -> tuple[str, tuple[tuple[str, str], ...]]:
    """从列注释中解析枚举说明。

    返回 `(字段语义, 枚举选项)`：
    - 字段语义是注释里描述字段本身的文字（不含枚举取值）
    - 枚举选项是 `((取值, 中文含义), ...)`

    识别两种写法：
        'PRESENT 出勤 / LATE 迟到 / ABSENT 缺勤'      → 语义为空
        '通知级别：ALL 全部 / IMPORTANT 重要'            → 语义为「通知级别」
    """
    if not comment or " / " not in comment:
        return comment, ()

    # 先剥离「语义：枚举」前缀
    semantic = ""
    body = comment
    if _ENUM_PREFIX_SEP in comment:
        head, _, tail = comment.partition(_ENUM_PREFIX_SEP)
        head = head.strip()
        body = tail.strip()
        if head and not _ENUM_ITEM_RE.match(head):
            semantic = head

    options: list[tuple[str, str]] = []
    for part in body.split("/"):
        item = part.strip()
        if not item:
            continue
        matched = _ENUM_ITEM_RE.match(item)
        if matched:
            options.append((matched.group("code"), matched.group("label").strip()))
            continue
        # 纯代码写法（没有中文名），用代码兜底词典翻译
        if _PURE_CODE_RE.match(item):
            options.append((item, _CODE_LABELS.get(item, item)))
            continue
        # 混入非枚举文字（如「容纳人数 / 座位数」），整体不视为枚举
        return comment, ()

    if len(options) < 2:
        return comment, ()
    return semantic, tuple(options)


def parse_columns(spec: str) -> list[Column]:
    """解析多行列定义文本。

    每行格式：`name TYPE [NOT NULL] ['注释']`
    空行与以 # 开头的行被忽略。

    注释里的枚举说明会被拆出：字段语义作为中文标签，
    `代码 中文名` 序列作为枚举选项（供 select 控件使用）。
    """
    cols: list[Column] = []
    for raw in spec.strip().splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        matched = _COLUMN_RE.match(line)
        if not matched:
            raise ValueError(f"列定义无法解析：{raw!r}")
        comment = matched.group("comment") or ""
        semantic, options = parse_enum_options(comment)
        if options:
            # 注释里带枚举说明：语义前缀优先，否则按列名推导中文标签
            label = semantic or _derive_label(matched.group("name"))
        elif comment and " / " in comment:
            # 注释形如「学期 / MONTH 月 / ...」，部分项没有中文名，
            # 整体不构成枚举表，改用列名推导的标签
            label = _derive_label(matched.group("name"))
        else:
            label = semantic or comment or matched.group("name")
        cols.append(
            Column(
                name=matched.group("name"),
                sql_type=" ".join(matched.group("type").split()),
                comment=comment,
                required=bool(matched.group("notnull")),
                default=(matched.group("default") or "").replace("DEFAULT ", "", 1).strip(),
                options=options,
                label=label,
            )
        )
    return cols


def build_table(
    name: str,
    label: str,
    domain: str,
    spec: str,
    *,
    indexes: list[Index] | None = None,
    unique_keys: list[list[str]] | None = None,
    master: bool = False,
    default_sort: str = "id",
    default_order: str = "desc",
) -> Table:
    """由列定义文本装配成完整表定义（自动追加公共字段）。"""
    business = parse_columns(spec)
    seen = {c.name for c in business}
    common = [c for c in COMMON_COLUMNS if c.name not in seen]
    cols = common + business
    return Table(
        name=name,
        label=label,
        domain=domain,
        columns=cols,
        indexes=indexes or [],
        unique_keys=unique_keys or [],
        master=master,
        default_sort=default_sort,
        default_order=default_order,
    )


def render_ddl(table: Table) -> str:
    """渲染一张表的 CREATE TABLE 语句。"""
    lines: list[str] = []
    for col in table.columns:
        piece = col.ddl()
        if col.name == "id":
            piece += " NOT NULL AUTO_INCREMENT"
        elif col.name == "create_time":
            piece += " NOT NULL DEFAULT CURRENT_TIMESTAMP"
        elif col.name == "update_time":
            piece += " NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"
        elif col.required and "DEFAULT" not in piece:
            # 未显式声明默认值时，按类型补一个可用的默认值
            upper = col.sql_type.upper()
            if "INT" in upper or "DECIMAL" in upper or "FLOAT" in upper or "DOUBLE" in upper:
                piece += " DEFAULT 0"
            elif upper.startswith("VARCHAR") or upper.startswith("CHAR"):
                piece += " DEFAULT ''"
            elif "JSON" in upper or "TEXT" in upper or "BLOB" in upper:
                # JSON / TEXT / BLOB 列不允许带默认值，只能去掉 NOT NULL
                piece = piece.replace(" NOT NULL", "")
            else:
                # 日期时间类允许为空，去掉 NOT NULL 才能配合 DEFAULT NULL
                piece = piece.replace(" NOT NULL", "") + " DEFAULT NULL"
        lines.append(piece)

    lines.append("  PRIMARY KEY (`id`)")

    for keys in table.unique_keys:
        cols = ", ".join(f"`{k}`" for k in keys)
        lines.append(f"  UNIQUE KEY `uk_{table.name}_{'_'.join(keys)}` ({cols})")

    # 租户隔离索引：所有表的查询入口都带 customer_id + del_flag
    lines.append("  KEY `idx_cust_del` (`customer_id`, `del_flag`)")

    for idx in table.indexes:
        cols = ", ".join(f"`{c}`" for c in idx.columns)
        kind = "UNIQUE KEY" if idx.unique else "KEY"
        lines.append(f"  {kind} `{idx.name}` ({cols})")

    body = ",\n".join(lines)
    return (
        f"CREATE TABLE IF NOT EXISTS `{table.name}` (\n{body}\n)"
        f" ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='{table.label}';"
    )


def render_rollback(table: Table) -> str:
    """渲染回滚语句。"""
    return f"DROP TABLE IF EXISTS `{table.name}`;"
