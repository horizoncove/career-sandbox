# -*- coding: utf-8 -*-
"""Job-seeker archive upload, storage, and retrieval (protocol 04 / validator v0.2).

Separate from the exam-hall demo archive (exam_archives / DEMO_ARCHIVE).
The server always re-runs the official archive_validator.check; only entries
that pass are marked usable and eligible for interview search.
"""
from __future__ import annotations

import json
import re
import sqlite3

import archive_validator as av
import exam_protocol as ep

MAX_ARCHIVE_BYTES = 512 * 1024
MAX_ENTRIES = 500
SEEKER_PREFIX = "sarch_"
LEVELS = ("verified", "source_linked", "self_declared")

# Official section-2 prompt from protocol 04 v0.1 (verbatim). Used for the
# one-click packet handed to the seeker agent.
AGENT_PROMPT = """你要为候选人构建一份“求职档案”（archive.json）。档案是证据集合，不是简历。

输入：候选人授权你读取的材料（本地文件、仓库、文档、链接）。只读取这些材料，不读取其它文件、账号或密钥。

规则：
1. 只从材料中提取信息。材料里没有的内容，不得补全、推测或改写成更好的说法。
2. 每个条目（entry）必须包含：id（ev_ 开头的随机短码）、type、text（一句话概括）、level、source、excerpt。
   - level = verified：有可独立核验的来源（链接、文件路径加哈希）且摘录来自该来源。
   - level = source_linked：有来源，但来源不可公开核验（例如内部文档）。
   - level = self_declared：只有候选人口头或文字声明，没有材料支撑。必须如实标注。
3. excerpt 必须是原文逐字摘录，不超过 300 字符。不得改写、合并或翻译后冒充原文。
4. claims 中每条陈述必须引用 evidence_ids。陈述中出现的任何数字、日期、公司名、职位名，必须能在所引条目的 excerpt 中找到。找不到就删掉该数字，或把整条放入 unsupported。
5. 无法找到证据的内容，放入 unsupported，并写明“未找到什么”。诚实的缺口比编造的完整更有价值。
6. 不得把“我们”的成果写成“我”的成果。只有材料明确显示个人贡献时，才能写“我负责……”。
7. 不得包含密钥、密码、身份证号、银行卡号、住址等敏感信息。遇到时删除并在 unsupported 中注明“已删除敏感信息”，不要复述它。
8. 输出 JSON，结构见下方 schema。不要输出 JSON 以外的内容。

完成后，运行校验：python archive_validator.py archive.json。若有 errors，逐条修正后再提交；warnings 如实保留。

输出结构：
{
  "candidate_handle": "...",
  "built_at": "ISO8601 UTC",
  "entries": [ { "id", "type", "text", "level", "source", "excerpt" } ],
  "claims": [ { "claim_id", "text", "evidence_ids": [], "req_ids": [] } ],
  "unsupported": [ { "text", "req_ids": [] } ]
}
"""


def empty_counts() -> dict:
    return {
        "total": 0,
        "usable": 0,
        "by_level": {k: 0 for k in LEVELS},
        "usable_by_level": {k: 0 for k in LEVELS},
    }


def _error_text(err) -> str:
    if isinstance(err, str):
        return err
    if isinstance(err, dict):
        return str(err.get("message") or err)
    return str(err)


def enrich_result(obj: dict, raw: dict) -> dict:
    """Add entry counts and usable ids around official check() output."""
    errors = list(raw.get("errors") or [])
    warnings = list(raw.get("warnings") or [])
    failed_idxs = set()
    for err in errors:
        m = re.match(r"entries\[(\d+)\]", _error_text(err))
        if m:
            failed_idxs.add(int(m.group(1)))
    counts = empty_counts()
    usable_ids, failed_ids = [], []
    entries = obj.get("entries") if isinstance(obj, dict) else None
    if not isinstance(entries, list):
        entries = []
    for i, entry in enumerate(entries):
        if not isinstance(entry, dict):
            counts["total"] += 1
            continue
        eid = str(entry.get("id") or "").strip()
        level = str(entry.get("level") or "").strip()
        counts["total"] += 1
        if level in LEVELS:
            counts["by_level"][level] += 1
        if i in failed_idxs or not eid:
            if eid and eid not in failed_ids:
                failed_ids.append(eid)
        else:
            if eid:
                usable_ids.append(eid)
                counts["usable"] += 1
                if level in LEVELS:
                    counts["usable_by_level"][level] += 1
    out = dict(raw)
    out["ok"] = bool(raw.get("ok"))
    out["errors"] = errors
    out["warnings"] = warnings
    out["entry_counts"] = counts
    out["usable_entry_ids"] = usable_ids
    out["failed_entry_ids"] = failed_ids
    return out

SCHEMA = """
CREATE TABLE IF NOT EXISTS seeker_archives (
  id TEXT PRIMARY KEY,
  user_id INTEGER NOT NULL,
  candidate_handle TEXT,
  built_at TEXT,
  payload TEXT NOT NULL,
  validation_json TEXT NOT NULL,
  error_count INTEGER NOT NULL DEFAULT 0,
  warning_count INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_seeker_archives_user ON seeker_archives(user_id, updated_at);

CREATE TABLE IF NOT EXISTS seeker_archive_entries (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  archive_id TEXT NOT NULL,
  evidence_id TEXT NOT NULL,
  type TEXT,
  text TEXT,
  level TEXT,
  source TEXT,
  excerpt TEXT,
  usable INTEGER NOT NULL DEFAULT 0,
  error_json TEXT,
  created_at TEXT NOT NULL,
  UNIQUE(archive_id, evidence_id)
);
CREATE INDEX IF NOT EXISTS idx_seeker_archive_entries_arch
  ON seeker_archive_entries(archive_id, usable);
"""


def init_schema(c: sqlite3.Connection) -> None:
    c.executescript(SCHEMA)
    cols = [r["name"] for r in c.execute("PRAGMA table_info(exam_archive_items)")]
    if "usable" not in cols:
        c.execute(
            "ALTER TABLE exam_archive_items ADD COLUMN usable INTEGER NOT NULL DEFAULT 1"
        )
    if "level" not in cols:
        c.execute("ALTER TABLE exam_archive_items ADD COLUMN level TEXT")


def _json(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def summary_from_result(archive_id: str | None, obj: dict | None, result: dict,
                        *, stored: bool, stored_at: str | None = None) -> dict:
    counts = result.get("entry_counts") or empty_counts()
    by = counts.get("by_level") or {}
    usable_by = counts.get("usable_by_level") or {}
    out = {
        "ok": bool(result.get("ok")),
        "stored": stored,
        "archive_id": archive_id,
        "candidate_handle": (obj or {}).get("candidate_handle") if isinstance(obj, dict) else None,
        "built_at": (obj or {}).get("built_at") if isinstance(obj, dict) else None,
        "errors": result.get("errors") or [],
        "warnings": result.get("warnings") or [],
        "entry_counts": {
            "total": counts.get("total", 0),
            "usable": counts.get("usable", 0),
            "verified": by.get("verified", 0),
            "source_linked": by.get("source_linked", 0),
            "self_declared": by.get("self_declared", 0),
            "usable_verified": usable_by.get("verified", 0),
            "usable_source_linked": usable_by.get("source_linked", 0),
            "usable_self_declared": usable_by.get("self_declared", 0),
            "by_level": {
                "verified": by.get("verified", 0),
                "source_linked": by.get("source_linked", 0),
                "self_declared": by.get("self_declared", 0),
            },
            "usable_by_level": {
                "verified": usable_by.get("verified", 0),
                "source_linked": usable_by.get("source_linked", 0),
                "self_declared": usable_by.get("self_declared", 0),
            },
        },
        "usable_entry_ids": result.get("usable_entry_ids") or [],
        "failed_entry_ids": result.get("failed_entry_ids") or [],
    }
    if stored_at:
        out["stored_at"] = stored_at
    if isinstance(obj, dict):
        out["unsupported"] = obj.get("unsupported") or []
        out["claim_count"] = len(obj.get("claims") or []) if isinstance(obj.get("claims"), list) else 0
    return out


def parse_archive_body(raw: bytes, body: dict) -> dict:
    if not raw:
        raise ep.ExamError("UPLOAD_INVALID", "请求体不能为空")
    if len(raw) > MAX_ARCHIVE_BYTES:
        raise ep.ExamError("UPLOAD_INVALID", "档案超过大小上限", http=413)
    # Accept either the archive object itself, or { "archive": { ... } }.
    obj = body
    if isinstance(body, dict) and "entries" not in body and isinstance(body.get("archive"), dict):
        obj = body["archive"]
    if not isinstance(obj, dict):
        raise ep.ExamError("UPLOAD_INVALID", "档案必须是 JSON 对象")
    entries = obj.get("entries")
    if isinstance(entries, list) and len(entries) > MAX_ENTRIES:
        raise ep.ExamError("UPLOAD_INVALID", "条目数量超过上限（%d）" % MAX_ENTRIES)
    return obj


def validate_payload(obj: dict) -> dict:
    return enrich_result(obj, av.check(obj))


def store_archive(c: sqlite3.Connection, user_id: int, obj: dict, result: dict) -> dict:
    now = ep.utc_iso()
    archive_id = ep.new_id(SEEKER_PREFIX)
    c.execute(
        "INSERT INTO seeker_archives("
        "id,user_id,candidate_handle,built_at,payload,validation_json,"
        "error_count,warning_count,created_at,updated_at) "
        "VALUES(?,?,?,?,?,?,?,?,?,?)",
        (
            archive_id, user_id,
            (obj.get("candidate_handle") if isinstance(obj.get("candidate_handle"), str) else "") or "",
            (obj.get("built_at") if isinstance(obj.get("built_at"), str) else "") or "",
            _json(obj), _json(result),
            len(result.get("errors") or []),
            len(result.get("warnings") or []),
            now, now,
        ),
    )
    usable = set(result.get("usable_entry_ids") or [])
    entry_errors: dict[str, list] = {}
    for err in result.get("errors") or []:
        m = re.match(r"entries\[(\d+)\]", _error_text(err))
        if not m:
            continue
        try:
            entry = (obj.get("entries") or [])[int(m.group(1))]
        except Exception:
            continue
        if not isinstance(entry, dict):
            continue
        eid = str(entry.get("id") or "").strip()
        if eid:
            entry_errors.setdefault(eid, []).append(_error_text(err))
    for entry in obj.get("entries") or []:
        if not isinstance(entry, dict):
            continue
        eid = str(entry.get("id") or "").strip()
        if not eid:
            continue
        # Skip invalid / duplicate ids that would violate UNIQUE; still recorded in validation_json.
        try:
            c.execute(
                "INSERT INTO seeker_archive_entries("
                "archive_id,evidence_id,type,text,level,source,excerpt,usable,error_json,created_at) "
                "VALUES(?,?,?,?,?,?,?,?,?,?)",
                (
                    archive_id, eid,
                    entry.get("type"),
                    entry.get("text"),
                    entry.get("level"),
                    None if entry.get("source") is None else str(entry.get("source")),
                    entry.get("excerpt") or "",
                    1 if eid in usable else 0,
                    _json(entry_errors.get(eid) or []),
                    now,
                ),
            )
        except sqlite3.IntegrityError:
            continue
    return summary_from_result(archive_id, obj, result, stored=True, stored_at=now)


def current_archive(c: sqlite3.Connection, user_id: int) -> dict:
    row = c.execute(
        "SELECT * FROM seeker_archives WHERE user_id=? ORDER BY updated_at DESC, created_at DESC LIMIT 1",
        (user_id,),
    ).fetchone()
    if not row:
        return {
            "ok": True,
            "stored": False,
            "archive_id": None,
            "errors": [],
            "warnings": [],
            "entry_counts": {
                "total": 0, "usable": 0,
                "verified": 0, "source_linked": 0, "self_declared": 0,
                "usable_verified": 0, "usable_source_linked": 0, "usable_self_declared": 0,
                "by_level": {"verified": 0, "source_linked": 0, "self_declared": 0},
                "usable_by_level": {"verified": 0, "source_linked": 0, "self_declared": 0},
            },
            "usable_entry_ids": [],
            "failed_entry_ids": [],
        }
    obj = ep.json_loads(row["payload"], {})
    result = ep.json_loads(row["validation_json"], {})
    out = summary_from_result(row["id"], obj, result, stored=True, stored_at=row["updated_at"])
    return out


def is_seeker_archive(c: sqlite3.Connection, archive_id: str) -> bool:
    if not archive_id:
        return False
    return bool(c.execute("SELECT 1 FROM seeker_archives WHERE id=?", (archive_id,)).fetchone())


def evidence_level_counts(c: sqlite3.Connection, archive_id: str) -> dict | None:
    """Counts of usable entries by evidence level, or None if no level fields exist."""
    if not archive_id:
        return None
    if is_seeker_archive(c, archive_id):
        counts = {k: 0 for k in LEVELS}
        for row in c.execute(
            "SELECT level, COUNT(*) AS n FROM seeker_archive_entries "
            "WHERE archive_id=? AND usable=1 GROUP BY level",
            (archive_id,),
        ):
            if row["level"] in counts:
                counts[row["level"]] = int(row["n"] or 0)
        return counts
    cols = [r["name"] for r in c.execute("PRAGMA table_info(exam_archive_items)")]
    if "level" not in cols:
        return None
    usable_sql = " AND IFNULL(usable,1)=1" if "usable" in cols else ""
    rows = c.execute(
        "SELECT level, COUNT(*) AS n FROM exam_archive_items "
        "WHERE archive_id=? AND level IS NOT NULL AND TRIM(level) != ''"
        + usable_sql + " GROUP BY level",
        (archive_id,),
    ).fetchall()
    if not rows:
        return None
    counts = {k: 0 for k in LEVELS}
    for row in rows:
        if row["level"] in counts:
            counts[row["level"]] = int(row["n"] or 0)
    return counts


def search_seeker_entries(c: sqlite3.Connection, archive_id: str, query: str, limit: int) -> list[dict]:
    rows = c.execute(
        "SELECT evidence_id,type,excerpt,source,level FROM seeker_archive_entries "
        "WHERE archive_id=? AND usable=1",
        (archive_id,),
    ).fetchall()
    tokens = [t for t in re.split(r"\s+", (query or "").strip()) if t]
    if not tokens:
        return []
    scored = []
    for row in rows:
        blob = " ".join([
            row["evidence_id"] or "", row["type"] or "", row["source"] or "", row["excerpt"] or "",
        ])
        hits = sum(1 for t in tokens if t.lower() in blob.lower() or t in blob)
        if not hits:
            continue
        snippet = row["excerpt"] or ""
        if len(snippet) > ep.SNIPPET_MAX:
            snippet = snippet[:ep.SNIPPET_MAX]
        scored.append((hits, {
            "evidence_id": row["evidence_id"],
            "type": row["type"],
            "snippet": snippet,
            "source": row["source"],
            "verified": (row["level"] == "verified"),
            "level": row["level"],
        }))
    scored.sort(key=lambda x: -x[0])
    return [s[1] for s in scored[:limit]]


def handle_dispatch(handler, method: str, p: str) -> bool:
    """Handle /api/v1/archives* workspace-session routes. True if consumed."""
    if p not in ("/api/v1/archives", "/api/v1/archives/", "/api/v1/archives/validate"):
        return False
    import app
    raw = b""
    body = {}
    if method in ("POST", "PUT"):
        raw = ep.read_raw(handler, MAX_ARCHIVE_BYTES + 1)
        body = ep.parse_json_body(raw)
    out = None
    with app.db() as c:
        me = handler._me(c)
        if not me:
            raise ep.ExamError("SESSION_INVALID", "请先免密进入工作台或登录后再上传档案", http=401)
        ip = handler._ip()
        if not app.rate_ok("seeker-archive:" + ip, 30, 3600):
            raise ep.ExamError("RATE_LIMITED", "请求过于频繁", retryable=True, http=429, retry_after=60)
        if method == "GET" and p in ("/api/v1/archives", "/api/v1/archives/"):
            out = current_archive(c, int(me["id"]))
        elif method == "POST" and p == "/api/v1/archives/validate":
            obj = parse_archive_body(raw, body)
            result = validate_payload(obj)
            out = summary_from_result(None, obj, result, stored=False)
        elif method == "POST" and p in ("/api/v1/archives", "/api/v1/archives/"):
            obj = parse_archive_body(raw, body)
            result = validate_payload(obj)
            # Store even when there are errors; only usable entries are searchable.
            out = store_archive(c, int(me["id"]), obj, result)
        else:
            raise ep.ExamError("ANSWER_INVALID", "未知端点", http=404)
    # Send after the transaction commits so a follow-up GET can see the row.
    ep._send_exam_json(handler, out)
    return True


def meta_block(base: str) -> dict:
    root = (base or "").rstrip("/")
    return {
        "upload": root + "/archives",
        "validate": root + "/archives/validate",
        "current": root + "/archives",
        "auth": "workspace session cookie after passwordless or login",
        "source_recrawl": "postponed",
        "validator_version": "0.2",
        "agent_prompt": AGENT_PROMPT,
    }
