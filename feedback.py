# -*- coding: utf-8 -*-
"""Public message board: people report problems and leave suggestions.

Messages are plain text stored as data and escaped on render. No file upload,
no credentials, no account required. Per-IP rate limited; older than 90 days is
purged so the board does not grow forever.
"""
from __future__ import annotations

import hashlib
import re
import secrets
import sqlite3

KINDS = ("问题", "建议", "其他")
MAX_BODY = 500
MAX_NAME = 24
KEEP_DAYS = 90


def init_schema(c: sqlite3.Connection) -> None:
    c.executescript("""
CREATE TABLE IF NOT EXISTS feedback_messages(
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL DEFAULT '',
  kind TEXT NOT NULL,
  body TEXT NOT NULL,
  created_at TEXT NOT NULL,
  ip_hash TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_feedback_created ON feedback_messages(created_at);
""")
    purge_old(c)


def _ts(offset: int = 0) -> str:
    import time
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() + offset))


def purge_old(c: sqlite3.Connection) -> None:
    c.execute("DELETE FROM feedback_messages WHERE created_at < ?", (_ts(-KEEP_DAYS * 86400),))


def validate(body) -> tuple[dict, list]:
    errors = []
    body = body if isinstance(body, dict) else {}
    name = re.sub(r"\s+", " ", str(body.get("name") or "")).strip()[:MAX_NAME]
    kind = str(body.get("kind") or "问题").strip()
    if kind not in KINDS:
        errors.append("类型必须是 问题 / 建议 / 其他")
        kind = "问题"
    text = str(body.get("body") or "").strip()
    if len(text) < 4:
        errors.append("内容至少 4 个字")
    if len(text) > MAX_BODY:
        errors.append("内容超过 %d 字" % MAX_BODY)
        text = text[:MAX_BODY]
    if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", text):
        errors.append("内容包含不可见控制字符")
        text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text)
    return {"name": name, "kind": kind, "body": text}, errors


def add(c: sqlite3.Connection, body, ip_hash: str = "") -> dict:
    data, errors = validate(body)
    if errors:
        raise ValueError("；".join(errors[:4]))
    msg_id = "fb_" + secrets.token_hex(8)
    c.execute(
        "INSERT INTO feedback_messages(id,name,kind,body,created_at,ip_hash) "
        "VALUES(?,?,?,?,?,?)",
        (msg_id, data["name"], data["kind"], data["body"], _ts(), ip_hash),
    )
    return {"ok": True, "id": msg_id, "created_at": _ts()}


def recent(c: sqlite3.Connection, limit: int = 50) -> list:
    try:
        limit = max(1, min(100, int(limit)))
    except Exception:
        limit = 50
    rows = c.execute(
        "SELECT id,name,kind,body,created_at FROM feedback_messages "
        "ORDER BY created_at DESC, rowid DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]


def handle_http(handler) -> bool:
    import app
    p = handler._path()
    method = handler.command
    if p != "/api/v1/feedback":
        return False
    if method in ("GET", "HEAD"):
        if not app.rate_ok(handler._ip(), 60, 60):
            return handler._json({"error": "too many requests"}, 429)
        limit = 50
        try:
            from urllib.parse import parse_qs, urlparse
            limit = int((parse_qs(urlparse(handler.path).query).get("limit") or ["50"])[0])
        except Exception:
            pass
        with app.db() as c:
            purge_old(c)
            return handler._json({"ok": True, "messages": recent(c, limit)})
    if method == "POST":
        if not app.rate_ok(handler._ip(), 6, 60):
            return handler._json({"error": "留言太频繁，稍后再试"}, 429)
        body = handler._body()
        ip_hash = hashlib.sha256(handler._ip().encode()).hexdigest()[:16]
        with app.db() as c:
            try:
                return handler._json(add(c, body, ip_hash=ip_hash))
            except ValueError as e:
                return handler._json({"error": str(e)}, 400)
    return False
