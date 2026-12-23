"""通知实时推送 Hub：SSE 长连接的进程内注册表。

当前 Flask 为单进程部署，连接注册表常驻本进程内存即可；未来迁移多 worker
（gunicorn 等）时需替换为 Redis pub/sub 广播，subscribe/publish 接口保持不变。

可见性口径与 notices._user_visible_clause 对齐：
- 平台全局公告（customer_id=1 且 sub_code 空）：全部在线连接；
- 本客户公告 sub_code 空：本客户所有系统的在线连接；
- 本客户公告带 sub_code：仅该系统的在线连接。
"""
import json
import queue
import threading

_lock = threading.Lock()
_subs = {}  # Queue -> {"user_id", "customer_id", "sub_code"}


def subscribe(user_id, customer_id, sub_code):
    """登记一条 SSE 连接，返回其专属事件队列（最多缓存 32 条，满了直接丢弃）。"""
    q = queue.Queue(maxsize=32)
    with _lock:
        _subs[q] = {
            "user_id": user_id,
            "customer_id": int(customer_id or 0),
            "sub_code": sub_code or "",
        }
    return q


def unsubscribe(q):
    """注销连接（SSE 生成器 finally 中调用）。"""
    with _lock:
        _subs.pop(q, None)


def _visible(cid, sub, meta):
    """公告是否对一条连接可见（对齐用户端可见性切片）。"""
    if cid == 1 and not sub:
        return True
    if meta["customer_id"] != cid:
        return False
    return not sub or meta["sub_code"] == sub


def publish_notice(notice_row):
    """向公告可见范围内的在线连接推一条 SSE new 事件（纯内存扇出，不触库）。"""
    if not notice_row:
        return
    cid = int(notice_row.get("customer_id") or 0)
    sub = notice_row.get("sub_code") or ""
    payload = {
        "type": "new",
        "id": notice_row.get("id"),
        "title": notice_row.get("title") or "",
        "noticeType": notice_row.get("notice_type") or "NOTICE",
    }
    line = f"event: new\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"
    with _lock:
        targets = [q for q, meta in _subs.items() if _visible(cid, sub, meta)]
    for q in targets:
        try:
            q.put_nowait(line)
        except queue.Full:
            pass


def online_count():
    """当前在线 SSE 连接数（排障用）。"""
    with _lock:
        return len(_subs)
