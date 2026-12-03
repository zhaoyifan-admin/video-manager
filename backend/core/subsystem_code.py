"""系统标识单一真源。

主系统的正式标识为 ``main``。空值表示调用方未指定，读取时归一为
``main``；其余编码一律使用 ``sys_subsystem`` 登记的真实子系统编码
（video / property）。不再保留任何历史别名兼容分支。

``sys_subsystem`` 只登记真实子系统，不含主系统；前端切换器的主系统卡片
也使用本标识。

本模块刻意保持零外部依赖，供 rbac / customer_context / support 等
互相隔离的模块共同引用而不产生循环导入。
"""
from __future__ import annotations

MAIN_CODE = "main"
MAX_LEN = 64


def normalize(value) -> str:
    """空值归一为主系统；其余编码原样返回，不做别名替换。"""
    code = str(value or "").strip()[:MAX_LEN]
    return MAIN_CODE if not code else code


def is_main(value) -> bool:
    """是否为主系统标识。"""
    return normalize(value) == MAIN_CODE
