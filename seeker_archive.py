# -*- coding: utf-8 -*-
"""Job-seeker archive upload, storage, and retrieval (protocol 04 / validator v0.2).

Separate from the exam-hall demo archive (exam_archives / DEMO_ARCHIVE).
The server always re-runs the official archive_validator.check; only entries
that pass are marked usable and eligible for interview search.
"""
from __future__ import annotations

import json
import os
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
若候选人还没有给出任何材料路径或原文，先向他要一次（路径 / 仓库地址 / 文档链接 / 原文）。
如果他已授权你读取本地文件或仓库（例如你是他本机的 agent），也可以直接在授权目录里自行挑选可用证据，不必等清单；仍要逐字摘录并诚实标注 level。
如果你读不到对方的文件（例如你在云端运行），请他把材料原文贴给你。没有任何材料时，不要编造条目，只写 unsupported 并说明缺什么。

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


def _add_column(c: sqlite3.Connection, table: str, name: str, decl: str) -> None:
    cols = [r["name"] for r in c.execute("PRAGMA table_info(%s)" % table)]
    if name not in cols:
        c.execute("ALTER TABLE %s ADD COLUMN %s %s" % (table, name, decl))


def init_schema(c: sqlite3.Connection) -> None:
    c.executescript(SCHEMA)
    cols = [r["name"] for r in c.execute("PRAGMA table_info(exam_archive_items)")]
    if "usable" not in cols:
        c.execute(
            "ALTER TABLE exam_archive_items ADD COLUMN usable INTEGER NOT NULL DEFAULT 1"
        )
    if "level" not in cols:
        c.execute("ALTER TABLE exam_archive_items ADD COLUMN level TEXT")
    _add_column(c, "seeker_archive_entries", "decision", "TEXT NOT NULL DEFAULT 'pending'")
    _add_column(c, "seeker_archive_entries", "hidden", "INTEGER NOT NULL DEFAULT 0")
    _add_column(c, "seeker_archive_entries", "original_text", "TEXT")
    _add_column(c, "seeker_archive_entries", "demoted", "INTEGER NOT NULL DEFAULT 0")
    _add_column(c, "seeker_archive_entries", "decision_note", "TEXT")
    _add_column(c, "seeker_archive_entries", "counts_for_public", "INTEGER NOT NULL DEFAULT 1")
    _add_column(c, "seeker_archives", "fix_summary_json", "TEXT")
    _add_column(c, "seeker_archives", "confirmed_at", "TEXT")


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
    notes = _enforce_evidence_levels(obj)
    result = enrich_result(obj, av.check(obj))
    if notes:
        result.setdefault("warnings", [])
        result["warnings"].extend(notes)
    return result


# A "verified" entry must point at something a third party could check: a URL,
# a git commit, or a local file bound to a sha256. Plain paths and notes are
# kept as source_linked / self_declared so the hexagon cannot be maxed by labels.
VERIFIABLE_SOURCE_RE = re.compile(
    r"^(https?://[^\s]+|git:[^\s]+@[0-9a-fA-F]{7,40}|file:[^\s]+#sha256=[0-9a-fA-F]{64})$",
    re.I,
)


def source_is_verifiable(raw) -> bool:
    return bool(VERIFIABLE_SOURCE_RE.match(str(raw or "").strip()))


def _enforce_evidence_levels(obj: dict) -> list[str]:
    notes = []
    for i, entry in enumerate(obj.get("entries") or []):
        if not isinstance(entry, dict):
            continue
        if str(entry.get("level") or "") != "verified":
            continue
        if source_is_verifiable(entry.get("source")):
            continue
        has_source = bool(str(entry.get("source") or "").strip())
        entry["level_declared"] = "verified"
        entry["level_downgraded"] = True
        entry["level"] = "source_linked" if has_source else "self_declared"
        notes.append(
            "entries[%d]: 来源无法核验（需要 http(s) 链接、git:<repo>@<commit> 或 file:<路径>#sha256=<hash>），"
            "level 由 verified 降为 %s" % (i, entry["level"])
        )
    return notes


def accept_archive(c: sqlite3.Connection, user_id: int, obj: dict) -> dict:
    result = validate_payload(obj)
    if not result["ok"]:
        return summary_from_result(None, obj, result, stored=False)
    return store_archive(c, user_id, obj, result)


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
    summary = summary_from_result(archive_id, obj, result, stored=True, stored_at=now)
    prev = c.execute(
        "SELECT * FROM seeker_archives WHERE user_id=? AND error_count=0 AND id!=? "
        "ORDER BY updated_at DESC, created_at DESC, rowid DESC LIMIT 1",
        (user_id, archive_id),
    ).fetchone()
    fix = fix_summary(prev, obj, result) if prev else None
    if fix:
        c.execute("UPDATE seeker_archives SET fix_summary_json=? WHERE id=?",
                  (_json(fix), archive_id))
        summary["fix_summary"] = fix
    return summary


def current_archive(c: sqlite3.Connection, user_id: int) -> dict:
    row = c.execute(
        "SELECT * FROM seeker_archives WHERE user_id=? AND error_count=0 ORDER BY updated_at DESC, created_at DESC, rowid DESC LIMIT 1",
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
    out.update(archive_detail(c, row, obj, result))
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
            "WHERE archive_id=? AND usable=1 AND IFNULL(hidden,0)=0 "
            "AND IFNULL(counts_for_public,1)=1 GROUP BY level",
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


def search_seeker_entries(c: sqlite3.Connection, archive_id: str, query: str, limit: int,
                          include_hidden: bool = False) -> list[dict]:
    sql = (
        "SELECT evidence_id,type,excerpt,source,level,IFNULL(hidden,0) AS hidden "
        "FROM seeker_archive_entries WHERE archive_id=? AND usable=1"
    )
    if not include_hidden:
        sql += " AND IFNULL(hidden,0)=0"
    rows = c.execute(sql, (archive_id,)).fetchall()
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
        hidden = bool(row["hidden"]) if "hidden" in row.keys() else False
        item = {
            "evidence_id": row["evidence_id"],
            "type": row["type"],
            "snippet": snippet,
            "source": row["source"],
            "verified": (row["level"] == "verified"),
            "level": row["level"],
            "hidden": hidden,
        }
        if hidden:
            item["from_hidden"] = True
            item["hidden_label"] = "来自隐藏条目"
        scored.append((hits, item))
    scored.sort(key=lambda x: -x[0])
    return [s[1] for s in scored[:limit]]


MATERIAL_MAX_BYTES = 200 * 1024
MATERIAL_MAX_FILES = 100


def _materials_dir(user_id: int) -> str:
    import app
    path = os.path.join(app.DATA, "materials", str(int(user_id)))
    os.makedirs(path, exist_ok=True)
    return path


def _safe_material_name(raw: str) -> str:
    name = re.sub(r"[^\w.\-]+", "_", (raw or "").strip())[:80]
    if not name or name in (".", ".."):
        raise ep.ExamError("MATERIAL_NAME_INVALID", "文件名不合法", http=400)
    return name


def save_material(user_id: int, name: str, text) -> dict:
    clean = _safe_material_name(name)
    if not isinstance(text, str) or not text.strip():
        raise ep.ExamError("MATERIAL_EMPTY", "材料内容为空", http=400)
    blob = text.encode("utf-8")
    if len(blob) > MATERIAL_MAX_BYTES:
        raise ep.ExamError("MATERIAL_TOO_BIG", "单个材料超过 200KB", http=413)
    folder = _materials_dir(user_id)
    existing = [f for f in os.listdir(folder) if os.path.isfile(os.path.join(folder, f))]
    if clean not in existing and len(existing) >= MATERIAL_MAX_FILES:
        raise ep.ExamError("MATERIAL_LIMIT", "材料目录已满（100 个文件）", http=400)
    with open(os.path.join(folder, clean), "w", encoding="utf-8") as fh:
        fh.write(text)
    return {"ok": True, "name": clean, "bytes": len(blob)}


def list_materials(user_id: int) -> list[dict]:
    folder = _materials_dir(user_id)
    out = []
    for f in sorted(os.listdir(folder)):
        p = os.path.join(folder, f)
        if os.path.isfile(p):
            out.append({"name": f, "bytes": os.path.getsize(p)})
    return out


def read_material(user_id: int, name: str) -> dict:
    clean = _safe_material_name(name)
    p = os.path.join(_materials_dir(user_id), clean)
    if not os.path.isfile(p):
        raise ep.ExamError("MATERIAL_NOT_FOUND", "没有这份材料", http=404)
    with open(p, encoding="utf-8") as fh:
        text = fh.read()
    return {"ok": True, "name": clean, "text": text}


def _agent_session_by_token(c: sqlite3.Connection, raw: str):
    if not raw:
        return None
    return c.execute(
        "SELECT * FROM setup_sessions WHERE agent_token_hash=?",
        (ep.hash_secret(raw),),
    ).fetchone()


def _handle_agent_archive(handler, method: str, p: str):
    """Bearer routes so the candidate's agent can build and submit the archive
    itself, without the candidate copying anything into a chat."""
    import app
    raw = b""
    body = {}
    if method in ("POST", "PUT"):
        raw = ep.read_raw(handler, MAX_ARCHIVE_BYTES + 1)
        body = ep.parse_json_body(raw)
    path = p.rstrip("/")
    with app.db() as c:
        sess = _agent_session_by_token(c, handler._bearer())
        if not sess:
            raise ep.ExamError("AGENT_TOKEN_INVALID", "agent 令牌无效或已失效，请重新走门禁", http=401)
        uid = int(sess["user_id"])
        if path == "/api/v1/agent/materials":
            if method == "GET":
                out = {"ok": True, "materials": list_materials(uid)}
            elif method == "POST":
                data = body if isinstance(body, dict) else {}
                out = save_material(uid, str(data.get("name") or ""), data.get("text"))
            else:
                raise ep.ExamError("NOT_FOUND", "未知端点", http=404)
        elif path.startswith("/api/v1/agent/materials/"):
            if method != "GET":
                raise ep.ExamError("NOT_FOUND", "未知端点", http=404)
            out = read_material(uid, path.rsplit("/", 1)[-1])
        elif method == "GET" and path == "/api/v1/agent/archive/rules":
            scopes = ep.json_loads(sess["scopes_json"], []) or []
            granted = ep.json_loads(sess["granted_json"], None)
            out = {
                "ok": True,
                "rules": AGENT_PROMPT,
                "agent_name": sess["agent_name"],
                "scopes": scopes,
                "granted": granted,
                "note": "granted 为 null 表示候选人还没确认授权范围；先等待再重试，只读取 granted 范围。",
                "materials": {
                    "list": "/api/v1/agent/materials",
                    "read": "/api/v1/agent/materials/<name>",
                    "note": "候选人上传到平台的材料也在这里，优先逐字读取。",
                },
            }
        elif method == "GET" and path == "/api/v1/agent/archive":
            out = current_archive(c, uid)
        elif method == "POST" and path == "/api/v1/agent/archive":
            obj = parse_archive_body(raw, body)
            out = accept_archive(c, uid, obj)
        else:
            raise ep.ExamError("NOT_FOUND", "未知端点", http=404)
    return out, 200


def handle_dispatch(handler, method: str, p: str) -> bool:
    """Handle /api/v1/archives* workspace-session routes. True if consumed."""
    if p.startswith("/api/v1/agent/"):
        out, code = _handle_agent_archive(handler, method, p)
        ep._send_exam_json(handler, out, code)
        return True
    if p not in (
        "/api/v1/archives", "/api/v1/archives/", "/api/v1/archives/validate",
        "/api/v1/archives/entries",
    ):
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
            out = accept_archive(c, int(me["id"]), obj)
        elif method == "POST" and p == "/api/v1/archives/entries":
            out = apply_decisions(c, int(me["id"]), body)
        else:
            raise ep.ExamError("ANSWER_INVALID", "未知端点", http=404)
    # Send after the transaction commits so a follow-up GET can see the row.
    ep._send_exam_json(handler, out)
    return True




def text_supported_by_excerpt(text: str, excerpt: str) -> bool:
    """True if edited text is still supportable by the excerpt (rule 六.6)."""
    text = (text or "").strip()
    excerpt = excerpt or ""
    if not text:
        return True
    if not excerpt.strip():
        return False
    for _raw, q in av.extract_quantities(text):
        if not av.quantity_in(q, [excerpt]):
            return False
    def compact(s: str) -> str:
        return re.sub(r"\s+", "", s)
    if compact(text) in compact(excerpt):
        return True
    tokens = re.findall(r"[A-Za-z]{2,}|\d+|[一-龥々]{2,}", text)
    if not tokens:
        return True
    hits = 0
    low_ex = excerpt.lower()
    for tok in tokens:
        if tok.lower() in low_ex or tok in excerpt:
            hits += 1
    return hits >= max(1, int((len(tokens) * 4 + 4) / 5))


def decisions_map(c: sqlite3.Connection, archive_id: str) -> dict:
    out = {}
    if not archive_id:
        return out
    for row in c.execute(
        "SELECT evidence_id,decision,hidden,demoted,original_text,decision_note,"
        "counts_for_public,usable,text,level,excerpt,source,type "
        "FROM seeker_archive_entries WHERE archive_id=?",
        (archive_id,),
    ):
        out[row["evidence_id"]] = {
            "decision": row["decision"] or "pending",
            "hidden": bool(row["hidden"]),
            "demoted": bool(row["demoted"]),
            "original_text": row["original_text"],
            "decision_note": row["decision_note"],
            "counts_for_public": int(row["counts_for_public"] if row["counts_for_public"] is not None else 1),
            "usable": bool(row["usable"]),
            "text": row["text"],
            "level": row["level"],
            "excerpt": row["excerpt"],
            "source": row["source"],
            "type": row["type"],
        }
    return out


def archive_detail(c: sqlite3.Connection, row, obj: dict, result: dict) -> dict:
    amap = decisions_map(c, row["id"])
    entries = []
    for entry in obj.get("entries") or []:
        if not isinstance(entry, dict):
            continue
        eid = str(entry.get("id") or "").strip()
        meta = amap.get(eid) or {}
        item = {
            "id": eid,
            "type": entry.get("type") or meta.get("type"),
            "text": meta.get("text") if meta.get("text") is not None else entry.get("text"),
            "level": meta.get("level") or entry.get("level"),
            "source": entry.get("source") if entry.get("source") is not None else meta.get("source"),
            "excerpt": entry.get("excerpt") or meta.get("excerpt") or "",
            "usable": bool(meta.get("usable")) if "usable" in meta else eid in (result.get("usable_entry_ids") or []),
            "decision": meta.get("decision") or "pending",
            "hidden": bool(meta.get("hidden")),
            "demoted": bool(meta.get("demoted")),
            "original_text": meta.get("original_text"),
            "decision_note": meta.get("decision_note"),
            "counts_for_public": meta.get("counts_for_public", 0 if meta.get("hidden") else 1),
            "errors": [],
        }
        if item["hidden"]:
            item["hidden_label"] = "来自隐藏条目"
        entries.append(item)
    # Attach per-entry errors from validation.
    for err in result.get("errors") or []:
        m = re.match(r"entries\[(\d+)\]", _error_text(err))
        if not m:
            continue
        try:
            idx = int(m.group(1))
            entries[idx]["errors"].append(_error_text(err))
        except Exception:
            continue
    fix = None
    if row["fix_summary_json"] if "fix_summary_json" in row.keys() else None:
        fix = ep.json_loads(row["fix_summary_json"], None)
    return {
        "entries": entries,
        "claims": obj.get("claims") or [],
        "unsupported": obj.get("unsupported") or [],
        "fix_summary": fix,
        "payload": obj,
    }


def load_confirmed_archive(c: sqlite3.Connection, user_id: int) -> tuple[dict | None, dict]:
    """Return (payload, decisions_map) for the latest seeker archive, or (None, {})."""
    row = c.execute(
        "SELECT * FROM seeker_archives WHERE user_id=? AND error_count=0 ORDER BY updated_at DESC, created_at DESC, rowid DESC LIMIT 1",
        (user_id,),
    ).fetchone()
    if not row:
        return None, {}
    obj = ep.json_loads(row["payload"], {})
    amap = decisions_map(c, row["id"])
    # Overlay decision fields onto entries so gap_report can read them.
    entries = []
    for entry in obj.get("entries") or []:
        if not isinstance(entry, dict):
            continue
        item = dict(entry)
        eid = str(item.get("id") or "").strip()
        if eid in amap:
            item.update({
                "decision": amap[eid]["decision"],
                "hidden": amap[eid]["hidden"],
                "demoted": amap[eid]["demoted"],
                "usable": amap[eid]["usable"],
                "text": amap[eid]["text"] if amap[eid]["text"] is not None else item.get("text"),
                "level": amap[eid]["level"] or item.get("level"),
            })
        entries.append(item)
    obj = dict(obj)
    obj["entries"] = entries
    obj["_archive_id"] = row["id"]
    return obj, amap


def fix_summary(prev_row, new_obj: dict, new_result: dict) -> dict:
    prev_obj = ep.json_loads(prev_row["payload"], {}) if prev_row else {}
    prev_res = ep.json_loads(prev_row["validation_json"], {}) if prev_row else {}
    prev_failed = set(prev_res.get("failed_entry_ids") or [])
    new_failed = set(new_result.get("failed_entry_ids") or [])
    new_usable = set(new_result.get("usable_entry_ids") or [])
    prev_texts = {
        str(e.get("id") or ""): (e.get("text"), e.get("excerpt"), e.get("level"))
        for e in (prev_obj.get("entries") or []) if isinstance(e, dict)
    }
    changes = []
    fixed = 0
    for entry in new_obj.get("entries") or []:
        if not isinstance(entry, dict):
            continue
        eid = str(entry.get("id") or "").strip()
        if not eid:
            continue
        if eid in prev_failed and eid in new_usable:
            fixed += 1
            old = prev_texts.get(eid)
            changes.append({
                "id": eid,
                "action": "fixed",
                "before_text": old[0] if old else None,
                "after_text": entry.get("text"),
                "note": "已按平台校验报错修正",
            })
        elif eid in prev_texts:
            old = prev_texts[eid]
            if (entry.get("text"), entry.get("excerpt"), entry.get("level")) != old:
                changes.append({
                    "id": eid,
                    "action": "changed",
                    "before_text": old[0],
                    "after_text": entry.get("text"),
                })
    removed = [eid for eid in prev_texts if eid not in set(
        str(e.get("id") or "") for e in (new_obj.get("entries") or []) if isinstance(e, dict)
    ) and eid in prev_failed]
    for eid in removed:
        fixed += 1
        changes.append({"id": eid, "action": "removed", "before_text": prev_texts[eid][0], "note": "已删除未通过的条目"})
    return {
        "failed_before": len(prev_failed),
        "failed_after": len(new_failed),
        "fixed": fixed,
        "changes": changes,
    }


def apply_decisions(c: sqlite3.Connection, user_id: int, body: dict) -> dict:
    if not isinstance(body, dict):
        raise ep.ExamError("UPLOAD_INVALID", "请求体必须是 JSON 对象")
    current = c.execute(
        "SELECT * FROM seeker_archives WHERE user_id=? AND error_count=0 ORDER BY updated_at DESC, created_at DESC, rowid DESC LIMIT 1",
        (user_id,),
    ).fetchone()
    if not current:
        raise ep.ExamError("UPLOAD_INVALID", "还没有可确认的档案", http=404)
    archive_id = str(body.get("archive_id") or current["id"])
    if archive_id != current["id"]:
        raise ep.ExamError("UPLOAD_INVALID", "只能确认当前档案中的条目")
    items = body.get("decisions") or body.get("entries") or []
    if not isinstance(items, list) or not items:
        raise ep.ExamError("UPLOAD_INVALID", "请提供逐条决定")
    obj = ep.json_loads(current["payload"], {})
    by_id = {}
    for entry in obj.get("entries") or []:
        if isinstance(entry, dict) and entry.get("id"):
            by_id[str(entry["id"])] = entry
    now = ep.utc_iso()
    applied = []
    demoted = []
    for item in items:
        if not isinstance(item, dict):
            continue
        eid = str(item.get("id") or item.get("evidence_id") or "").strip()
        action = str(item.get("action") or item.get("decision") or "").strip()
        if eid not in by_id or action not in ("keep", "hide", "edit"):
            raise ep.ExamError("UPLOAD_INVALID", "条目或操作无效：%s" % (eid or action))
        entry = by_id[eid]
        note = None
        hidden = 1 if action == "hide" else 0
        demote = 0
        original = None
        text = entry.get("text")
        level = entry.get("level")
        if action == "edit":
            new_text = str(item.get("text") or "").strip()
            if not new_text:
                raise ep.ExamError("UPLOAD_INVALID", "修改后的文字不能为空")
            original = entry.get("text")
            text = new_text
            excerpt = entry.get("excerpt") or ""
            if not text_supported_by_excerpt(new_text, excerpt):
                if item.get("confirm_self_declared") or item.get("confirm_demote"):
                    level = "self_declared"
                    demote = 1
                    note = "改写的部分无法对上原文摘录，已标为「仅自我声明」。"
                    demoted.append(eid)
                else:
                    raise ep.ExamError(
                        "EXCERPT_MISMATCH",
                        "修改后的文字必须能在摘录中找到对应内容。如果对不上，这条将标为「仅自我声明」。",
                        http=409,
                    )
            entry["text"] = text
            entry["level"] = level
        if action == "hide":
            note = "隐藏的内容不会出现在公开凭证中，仍可用于不签发公开凭证的练习；练习记录会标注「来自隐藏条目」。若这一场将生成公开凭证，隐藏条目不计入分数，也不出现在公开页。"
        c.execute(
            "UPDATE seeker_archive_entries SET decision=?, hidden=?, original_text=?, "
            "demoted=?, decision_note=?, counts_for_public=?, text=?, level=? "
            "WHERE archive_id=? AND evidence_id=?",
            (
                action, hidden, original, demote, note,
                0 if hidden else 1, text, level, archive_id, eid,
            ),
        )
        applied.append({
            "id": eid, "action": action, "hidden": bool(hidden),
            "demoted": bool(demote), "text": text, "level": level,
            "decision_note": note,
        })
    obj["entries"] = list(by_id[k] if k in by_id else e for k, e in ((str(e.get("id")), e) for e in (obj.get("entries") or []) if isinstance(e, dict)))
    # Rebuild entries list in original order with updates.
    new_entries = []
    for entry in ep.json_loads(current["payload"], {}).get("entries") or []:
        if not isinstance(entry, dict):
            continue
        eid = str(entry.get("id") or "")
        new_entries.append(by_id.get(eid, entry))
    obj["entries"] = new_entries
    result = validate_payload(obj)
    confirmed = now if all(
        (r["decision"] or "pending") in ("keep", "edit", "hide")
        for r in c.execute(
            "SELECT decision FROM seeker_archive_entries WHERE archive_id=?", (archive_id,)
        )
    ) else None
    c.execute(
        "UPDATE seeker_archives SET payload=?, validation_json=?, error_count=?, "
        "warning_count=?, confirmed_at=?, updated_at=? WHERE id=?",
        (
            _json(obj), _json(result),
            len(result.get("errors") or []), len(result.get("warnings") or []),
            confirmed, now, archive_id,
        ),
    )
    try:
        import setup_codes
        setup_codes.log_event(c, user_id, "archive_decisions", {
            "archive_id": archive_id, "applied": [a["id"] + ":" + a["action"] for a in applied],
            "demoted": demoted,
        })
    except Exception:
        pass
    out = current_archive(c, user_id)
    out["applied"] = applied
    out["demoted_ids"] = demoted
    return out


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
