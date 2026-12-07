"""数据库访问层：复用视频子系统的连接池实现。

`video/db.py` 已经解决了「PyMySQL 握手开销」与「请求内连接复用」两个问题，
school 子系统直接复用同一份实现，避免在同一个进程里维护两套连接池。

`backend/video` 不是 Python 包（无 __init__.py），主入口 app.py 通过
sys.path 把它加入搜索路径。本模块自行补齐该路径，因此 school 子系统
既能被主入口挂载，也能独立运行调试。
"""
from __future__ import annotations

import os
import sys

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VIDEO_BACKEND_DIR = os.path.join(BACKEND_DIR, "video")

for _path in (BACKEND_DIR, VIDEO_BACKEND_DIR):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from db import close_request_conn, execute, get_conn, query  # noqa: E402

__all__ = ["query", "execute", "get_conn", "close_request_conn"]
