# -*- coding: utf-8 -*-
"""盲盒图鉴 IP 分类规划（隐社制作组命名单一真源）。

参照 https://www.ysjp.xyz/edf/ip.html「POP MART 泡泡玛特 IP」分组与顺序；
隐社未收录但库内已有的 POP MART IP 沿用其英文主名，风格与隐社对齐并排在隐社 IP 之后。
"""
from __future__ import annotations

# 隐社 POP MART 分组顺序（IP 列表页顺序，含可对应系列的全明星 / 蜡笔小新）
YINSHE_POPMART_IPS = (
    "CHAKA", "Dimoo", "HACIPUPU", "Hirono小野", "Kubo", "LABUBU", "LiLiOS",
    "樱桃小丸子", "Merodi", "MIGO", "Molly", "Nyota", "PINO JELLY", "PUCKY毕奇",
    "Skullpanda", "Sweet Bean 小甜豆", "TINYTINY", "星星人Twinkle Twinkle", "Zsiga",
    "POP MART全明星", "蜡笔小新",
)

# 隐社未收录但库内已有的 POP MART IP（去中文译名后缀，保留英文主名）
EXTRA_POPMART_IPS = (
    "CRYBABY", "PEACH RIOT", "AZURA", "BUNNY", "RIBODIARY", "其他联名",
)

IP_CATEGORY_ORDER = YINSHE_POPMART_IPS + EXTRA_POPMART_IPS

# 旧分类名 -> 隐社口径名
LEGACY_IP_ALIASES = {
    "CHAKA 烛卡": "CHAKA",
    "DIMOO 迪莫": "Dimoo",
    "HACIPUPU": "HACIPUPU",
    "HIRONO 小野": "Hirono小野",
    "KUBO 库博": "Kubo",
    "LABUBU / 精灵天团": "LABUBU",
    "LILIOS 鲤鲤": "LiLiOS",
    "MERODI 美罗蒂": "Merodi",
    "MOLLY 茉莉": "Molly",
    "NYOTA": "Nyota",
    "PINO JELLY 品诺果冻": "PINO JELLY",
    "PUCKY 毕奇": "PUCKY毕奇",
    "SKULLPANDA": "Skullpanda",
    "SWEET BEAN 小甜豆": "Sweet Bean 小甜豆",
    "星星人": "星星人Twinkle Twinkle",
    "ZSIGA 嘎子姐": "Zsiga",
    "联名与其他": "其他联名",
    "CRYBABY 哭娃": "CRYBABY",
    "PEACH RIOT 叛桃": "PEACH RIOT",
    "AZURA": "AZURA",
    "BUNNY 芭妮": "BUNNY",
    "RIBODIARY 瑞宝日记": "RIBODIARY",
}

# 按隐社 IP 目录重归属的限定 / 全 IP 系列（popmart 品牌内 seriesNo）
SERIES_IP_OVERRIDES = {
    190: "POP MART全明星",  # 2026 圣诞限定「心愿达成」毛绒挂件
    191: "POP MART全明星",  # 2026 马年限定「马力全开」
    192: "POP MART全明星",  # 2026 快乐开涮毛绒挂件（全IP火锅）
    193: "蜡笔小新",        # 蜡笔小新 日常系列
}


def normalize_ip_category(value: str, brand: str = "popmart", series_no: int | None = None) -> str:
    """将单个系列 IP 分类归一到隐社口径；非 popmart 品牌保持原值。"""
    text = str(value or "").strip()
    if brand != "popmart":
        return text
    if series_no is not None and series_no in SERIES_IP_OVERRIDES:
        return SERIES_IP_OVERRIDES[series_no]
    return LEGACY_IP_ALIASES.get(text, text)


def ordered_ip_categories(names) -> list[str]:
    """按隐社 IP 顺序排列分类名；未登记项按名称排在末尾。"""
    index = {name: idx for idx, name in enumerate(IP_CATEGORY_ORDER)}
    return sorted(set(names), key=lambda name: (index.get(name, len(index)), name))


def normalize_ip_categories(dataset: dict) -> dict:
    """原地归一化数据集内 popmart 系列的 IP 分类并同步顶层 categories 元数据。"""
    payload = dataset.get("popmart") or {}
    series_list = payload.get("series") or []
    counts: dict[str, int] = {}
    for series in series_list:
        name = normalize_ip_category(series.get("ipCategory"), "popmart", series.get("seriesNo"))
        series["ipCategory"] = name
        counts[name] = counts.get(name, 0) + 1
    if "categories" in payload:
        payload["categories"] = [{"name": name, "count": counts[name]}
                                 for name in ordered_ip_categories(counts) if counts[name]]
    return dataset
