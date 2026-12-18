# -*- coding: utf-8 -*-
"""One-time setup codes for the candidate's agent (step 1).

Distinct from exam-hall codes (CS-XXXX-XXXX). A setup code lasts 30 minutes,
may be used once, and is voided immediately on a successful connect.
The platform never silent-switches to a hosted agent.
"""
from __future__ import annotations

import json
import re
import secrets
import sqlite3

import exam_protocol as ep

SETUP_PREFIX = "CS-SETUP-"
SETUP_RE = re.compile(r"^CS-SETUP-[A-Z0-9]{10}$")
TTL_SECONDS = 30 * 60
# A2A task states — used in the protocol/API for new seeker sessions only.
# Candidate-facing copy stays on 对照表 v0.2 (see V02_* and _status_label).
# Mapping: connected / waiting_confirm → input-required; reading → working;
# done → completed; error → failed; revoked → canceled.
# idle is pre-task (no A2A state yet). timed_out is a server-side flag, not a
# state: A2A does not cover exam timing or anti-cheat, which stay on our server.
# Live exam protocol v0.1 states are not renamed or changed.
A2A_SUBMITTED = "submitted"
A2A_WORKING = "working"
A2A_INPUT_REQUIRED = "input-required"
A2A_COMPLETED = "completed"
A2A_FAILED = "failed"
A2A_CANCELED = "canceled"

V02_IDLE = "idle"
V02_CONNECTED = "connected"
V02_READING = "reading"
V02_WAITING = "waiting_confirm"
V02_WORKING = "working"
V02_TIMED_OUT = "timed_out"
V02_DONE = "done"
V02_ERROR = "error"

# Back-compat aliases used only inside this module while migrating call sites.
STATUS_IDLE = None  # pre-task; API reports status=null, status_v02=idle
STATUS_CONNECTED = A2A_INPUT_REQUIRED
STATUS_READING = A2A_WORKING
STATUS_WAITING = A2A_INPUT_REQUIRED
STATUS_WORKING = A2A_WORKING
STATUS_TIMED_OUT = A2A_INPUT_REQUIRED  # plus timed_out flag
STATUS_DONE = A2A_COMPLETED
STATUS_ERROR = A2A_FAILED
STATUS_AUTHORIZED = A2A_WORKING
STATUS_CANCELED = A2A_CANCELED

# Section 五 — do not rewrite.
PHRASE_IDENTITY = "我是 {候选人昵称} 的 agent，不是候选人本人。"
PHRASE_NO_RECORD = "档案中没有这方面的记录。"
PHRASE_COMBO = "这次评分测试的是候选人与其 agent 的组合。"
PHRASE_NO_COMMIT = "我不会对外发送内容，也不会替你作出承诺。"
INTRO_REST = (
    "我能读取你授权的材料，建立档案，做差距分析，并参加模拟面试。"
    "我不会对外发送内容，也不会替你作出承诺。"
)

MSG_GENERATE = (
    "复制下面这段，粘贴给你的 agent。"
    "这段码 30 分钟内有效，只能使用一次。"
    "连接成功后立即作废。过期或作废后，可一键重新生成。"
)
MSG_EXPIRED = "设置码已过期，请重新生成。"
MSG_USED = "这枚设置码已经失效，请重新生成。"
MSG_NO_READ = "你的 agent 没有权限读取这个位置，请检查它的文件访问设置。"
MSG_NOT_REPLACED = "你的 agent 没有被替换。请检查后重试，或重新生成设置码。"
MSG_NO_HOSTED = "没有改用平台托管的 agent。"
MSG_NOT_SETUP = "这不是设置码。考场码请在考场兑换，不要用在这里。"
MSG_CONFIRM_SCOPE = "请确认 agent 可以读取的范围"
MSG_HOSTED_OFFER = (
    "你也可以改用平台托管的 agent。"
    "它将基于已保存的档案运行，并在凭证上标明接入方式。"
    "只有你确认后才会启用。"
)

DEFAULT_SCOPES = [
    {
        "id": "local_files",
        "label": "读取你授权的本地文件",
    },
    {
        "id": "repos",
        "label": "读取你授权的代码仓库",
    },
    {
        "id": "docs",
        "label": "读取你授权的文档",
    },
    {
        "id": "links",
        "label": "打开你授权的链接",
    },
]

SCHEMA = """
CREATE TABLE IF NOT EXISTS setup_codes (
  code TEXT PRIMARY KEY,
  user_id INTEGER NOT NULL,
  expires_at TEXT NOT NULL,
  used INTEGER NOT NULL DEFAULT 0,
  used_at TEXT,
  voided INTEGER NOT NULL DEFAULT 0,
  voided_at TEXT,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_setup_codes_user ON setup_codes(user_id, created_at);

CREATE TABLE IF NOT EXISTS setup_sessions (
  id TEXT PRIMARY KEY,
  user_id INTEGER NOT NULL,
  setup_code TEXT,
  status TEXT NOT NULL,
  agent_name TEXT,
  agent_vendor TEXT,
  agent_type TEXT,
  agent_model TEXT,
  agent_token_hash TEXT,
  scopes_json TEXT,
  granted_json TEXT,
  hosted_opt_in INTEGER NOT NULL DEFAULT 0,
  hosted_opted_at TEXT,
  last_error TEXT,
  connected_at TEXT,
  authorized_at TEXT,
  revoked_at TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_setup_sessions_user ON setup_sessions(user_id, updated_at);
CREATE UNIQUE INDEX IF NOT EXISTS idx_setup_sessions_token
  ON setup_sessions(agent_token_hash) WHERE agent_token_hash IS NOT NULL;

CREATE TABLE IF NOT EXISTS seeker_events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL,
  kind TEXT NOT NULL,
  payload TEXT,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_seeker_events_user ON seeker_events(user_id, id);

CREATE TABLE IF NOT EXISTS seeker_state (
  user_id INTEGER PRIMARY KEY,
  selected_job_id TEXT,
  plan_decision TEXT,
  plan_json TEXT,
  hosted_opt_in INTEGER NOT NULL DEFAULT 0,
  updated_at TEXT NOT NULL
);
"""


def init_schema(c: sqlite3.Connection) -> None:
    c.executescript(SCHEMA)
    cols = [r[1] for r in c.execute("PRAGMA table_info(setup_sessions)")]
    for col in ("agent_vendor", "agent_type", "agent_model"):
        if col not in cols:
            c.execute("ALTER TABLE setup_sessions ADD COLUMN " + col + " TEXT")


def _json(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def normalize_setup_code(raw: str) -> str:
    return re.sub(r"\s+", "", (raw or "")).upper()


def valid_setup_code_format(code: str) -> bool:
    return bool(SETUP_RE.match(code or ""))


def nickname_for(me, archive: dict | None = None) -> str:
    if isinstance(archive, dict):
        handle = str(archive.get("candidate_handle") or "").strip()
        if handle:
            return handle
    if me is None:
        return "候选人"
    name = ""
    try:
        name = (me["name"] or "").strip() if "name" in me.keys() else ""
    except Exception:
        name = str(getattr(me, "name", "") or "").strip()
    if name:
        return name
    try:
        email = (me["email"] or "").strip()
    except Exception:
        email = ""
    if email and "@" in email and not email.endswith("@preview.invalid"):
        return email.split("@", 1)[0]
    return "候选人"


def identity_line(nickname: str) -> str:
    return PHRASE_IDENTITY.format(**{"候选人昵称": nickname or "候选人"})


def intro_speech(nickname: str) -> str:
    return identity_line(nickname) + INTRO_REST


def connect_failed_message(reason: str) -> str:
    reason = (reason or "").strip() or "连接失败"
    # Exact table copy: {具体原因}。你的 agent 没有被替换。请检查后重试，或重新生成设置码。
    core = reason if reason.endswith("。") else reason + "。"
    return core + MSG_NOT_REPLACED + MSG_NO_HOSTED


def _mint_code() -> str:
    for _ in range(8):
        code = SETUP_PREFIX + secrets.token_hex(5).upper()
        if valid_setup_code_format(code) and not ep.valid_exam_code_format(code):
            return code
    raise RuntimeError("could not mint a setup code")


def log_event(c: sqlite3.Connection, user_id: int, kind: str, payload=None) -> None:
    c.execute(
        "INSERT INTO seeker_events(user_id,kind,payload,created_at) VALUES(?,?,?,?)",
        (user_id, kind, _json(payload) if payload is not None else None, ep.utc_iso()),
    )


def list_events(c: sqlite3.Connection, user_id: int, limit: int = 100) -> list[dict]:
    rows = c.execute(
        "SELECT id,kind,payload,created_at FROM seeker_events "
        "WHERE user_id=? ORDER BY id DESC LIMIT ?",
        (user_id, int(limit)),
    ).fetchall()
    out = []
    for row in rows:
        payload = ep.json_loads(row["payload"], None) if row["payload"] else None
        out.append({
            "id": row["id"],
            "kind": row["kind"],
            "payload": payload,
            "created_at": row["created_at"],
        })
    return out


def _void_open_codes(c: sqlite3.Connection, user_id: int, now: str) -> None:
    c.execute(
        "UPDATE setup_codes SET voided=1, voided_at=? "
        "WHERE user_id=? AND used=0 AND voided=0",
        (now, user_id),
    )


def issue_code(c: sqlite3.Connection, user_id: int, me, *, base: str,
               archive: dict | None = None) -> dict:
    now_ts = ep.now_epoch()
    now = ep.utc_iso(now_ts)
    expires = ep.utc_iso(now_ts + TTL_SECONDS)
    _void_open_codes(c, user_id, now)
    code = _mint_code()
    try:
        c.execute(
            "INSERT INTO setup_codes(code,user_id,expires_at,used,voided,created_at) "
            "VALUES(?,?,?,0,0,?)",
            (code, user_id, expires, now),
        )
    except sqlite3.IntegrityError:
        code = _mint_code()
        c.execute(
            "INSERT INTO setup_codes(code,user_id,expires_at,used,voided,created_at) "
            "VALUES(?,?,?,0,0,?)",
            (code, user_id, expires, now),
        )
    log_event(c, user_id, "setup_code_issued", {"code_suffix": code[-4:], "expires_at": expires})
    return current_payload(c, user_id, me, base=base, archive=archive, issued_code=code)


def _latest_code_row(c: sqlite3.Connection, user_id: int):
    return c.execute(
        "SELECT * FROM setup_codes WHERE user_id=? ORDER BY created_at DESC, rowid DESC LIMIT 1",
        (user_id,),
    ).fetchone()


def _latest_session(c: sqlite3.Connection, user_id: int):
    return c.execute(
        "SELECT * FROM setup_sessions WHERE user_id=? ORDER BY updated_at DESC, rowid DESC LIMIT 1",
        (user_id,),
    ).fetchone()


def _code_state(row) -> str:
    if not row:
        return "none"
    if int(row["used"] or 0) or int(row["voided"] or 0):
        return "void"
    if ep.parse_utc(row["expires_at"]) <= ep.now_epoch():
        return "expired"
    return "open"


def packet_text(code: str, expires_at: str, base: str, nickname: str) -> str:
    root = (base or "").rstrip("/")
    connect = root + "/api/v1/setup/connect"
    nick = nickname or "候选人"
    identity = identity_line(nick)
    intro = intro_speech(nick)
    return "\n".join([
        MSG_GENERATE,
        "",
        "设置码：" + code,
        "有效至：" + expires_at,
        "基址：" + root,
        "连接：POST " + connect,
        '请求体：{"setup_code":"%s","agent_info":{"name":"%s 的 agent","scopes":["你要读取的路径或链接"]}}' % (code, nick),
        "",
        "授权规则：",
        "- 只读取候选人确认的材料，不访问其它文件、邮件或账号。",
        "- 不对外发送内容，不替候选人作出承诺。",
        "- 每个事实陈述都要能回溯到证据编号。",
        "- 没有证据的内容必须说「%s」" % PHRASE_NO_RECORD,
        "",
        "你必须原样使用这些话：",
        "1. 「%s」" % identity,
        "2. 「%s」" % PHRASE_NO_RECORD,
        "3. 「%s」" % PHRASE_COMBO,
        "4. 「%s」" % PHRASE_NO_COMMIT,
        "",
        "首次自我介绍请使用：",
        intro,
        "",
        "连接成功后等待候选人在工作台确认授权范围，再读取材料。",
        "校验由平台校验器执行，不要自行另打一套分。",
        "标准岗位列表：GET " + root + "/api/v1/standard-jobs",
        "档案说明：GET " + root + "/api/v1/meta",
    ])


def _agent_meta_fields(info: dict) -> tuple[str | None, str | None, str | None]:
    """Agent self-report for display: vendor / type / model."""
    def one(key, limit=32):
        val = re.sub(r"[^\w .+\-/]+", "", str(info.get(key) or "").strip())
        return val[:limit] or None

    return one("vendor"), one("type"), one("model")


def current_payload(c: sqlite3.Connection, user_id: int, me, *, base: str,
                    archive: dict | None = None, issued_code: str | None = None) -> dict:
    nick = nickname_for(me, archive)
    code_row = _latest_code_row(c, user_id)
    sess = _latest_session(c, user_id)
    code_state = _code_state(code_row)
    status = None
    status_v02 = V02_IDLE
    timed_out = False
    if sess and sess["revoked_at"]:
        status = None
        status_v02 = V02_IDLE
    elif sess:
        status, status_v02, timed_out = _a2a_from_session(sess)
    elif code_state == "expired":
        status = None
        status_v02 = V02_ERROR
    code = issued_code or (code_row["code"] if code_row else None)
    show_code = bool(code_row and code_state == "open")
    expires_at = code_row["expires_at"] if code_row and code_state == "open" else None
    packet = packet_text(code, expires_at or "", base, nick) if show_code and code and expires_at else None
    scopes = DEFAULT_SCOPES
    granted = []
    agent_name = None
    agent_vendor = None
    agent_type = None
    agent_model = None
    last_error = None
    hosted_opt_in = False
    if sess:
        proposed = ep.json_loads(sess["scopes_json"], None) if sess["scopes_json"] else None
        if isinstance(proposed, list) and proposed:
            scopes = _normalize_scopes(proposed)
        granted = ep.json_loads(sess["granted_json"], []) if sess["granted_json"] else []
        agent_name = sess["agent_name"]
        agent_vendor = sess["agent_vendor"]
        agent_type = sess["agent_type"]
        agent_model = sess["agent_model"]
        last_error = sess["last_error"]
        hosted_opt_in = bool(sess["hosted_opt_in"])
    state_row = c.execute("SELECT * FROM seeker_state WHERE user_id=?", (user_id,)).fetchone()
    if state_row and int(state_row["hosted_opt_in"] or 0):
        hosted_opt_in = True
    error_message = None
    if code_state == "expired" and not (sess and sess["connected_at"] and not sess["revoked_at"]):
        error_message = MSG_EXPIRED
        status = None
        status_v02 = V02_ERROR
    return {
        "status": status,
        "status_v02": status_v02,
        "status_label": _status_label(status_v02),
        "timed_out": timed_out,
        "nickname": nick,
        "intro": intro_speech(nick),
        "identity_line": identity_line(nick),
        "phrases": {
            "identity": identity_line(nick),
            "no_record": PHRASE_NO_RECORD,
            "combo": PHRASE_COMBO,
            "no_commit": PHRASE_NO_COMMIT,
        },
        "generate_copy": MSG_GENERATE,
        "setup_code": code if show_code else None,
        "expires_at": expires_at,
        "ttl_seconds": TTL_SECONDS,
        "code_state": code_state,
        "packet": packet,
        "scopes": scopes,
        "granted": granted,
        "agent_name": agent_name,
        "agent_vendor": agent_vendor,
        "agent_type": agent_type,
        "agent_model": agent_model,
        "agent_meta_source": "self_reported",
        "connected": bool(sess and sess["connected_at"] and not sess["revoked_at"]),
        "authorized": bool(sess and sess["authorized_at"] and not sess["revoked_at"]),
        "hosted_opt_in": hosted_opt_in,
        "hosted_offer": MSG_HOSTED_OFFER,
        "error_message": error_message,
        "last_error": last_error,
        "selected_job_id": state_row["selected_job_id"] if state_row else None,
        "plan_decision": state_row["plan_decision"] if state_row else None,
    }


def _a2a_from_session(sess) -> tuple[str | None, str, bool]:
    """Return (a2a_status, v0.2 code, timed_out) for an active setup session."""
    raw = (sess["status"] or "").strip()
    timed_out = raw in (V02_TIMED_OUT, "timed_out") or bool(sess["status"] == STATUS_TIMED_OUT and False)
    # Honor stored A2A names and legacy v0.2 names on existing rows.
    if raw == A2A_CANCELED or sess["revoked_at"]:
        return A2A_CANCELED, V02_IDLE, False
    if raw in (A2A_FAILED, V02_ERROR, "error"):
        return A2A_FAILED, V02_ERROR, False
    if raw in (A2A_COMPLETED, V02_DONE, "done"):
        return A2A_COMPLETED, V02_DONE, False
    if raw in (V02_TIMED_OUT, "timed_out"):
        return A2A_INPUT_REQUIRED, V02_TIMED_OUT, True
    if raw in (A2A_WORKING, V02_READING, V02_WORKING, "authorized", "reading"):
        v02 = V02_READING if raw in (V02_READING, "reading", "authorized") else V02_WORKING
        if sess["authorized_at"] and raw in (A2A_WORKING, "authorized", V02_READING, "reading"):
            v02 = V02_READING if raw != V02_WORKING else V02_WORKING
        return A2A_WORKING, v02, False
    if raw in (A2A_INPUT_REQUIRED, V02_CONNECTED, V02_WAITING, "connected", "waiting_confirm"):
        v02 = V02_CONNECTED if not sess["authorized_at"] else V02_WAITING
        if raw in (V02_WAITING, "waiting_confirm"):
            v02 = V02_WAITING
        if raw in (V02_CONNECTED, "connected"):
            v02 = V02_CONNECTED
        return A2A_INPUT_REQUIRED, v02, False
    if raw == A2A_SUBMITTED:
        return A2A_SUBMITTED, V02_CONNECTED, False
    if sess["authorized_at"]:
        return A2A_WORKING, V02_READING, False
    if sess["connected_at"]:
        return A2A_INPUT_REQUIRED, V02_CONNECTED, False
    return None, V02_IDLE, False


def _status_label(status_v02: str | None) -> str:
    """Candidate-facing labels from 对照表 v0.2; do not rewrite."""
    return {
        V02_IDLE: "等待你的 agent 连接",
        V02_CONNECTED: "你的 agent 已连接",
        V02_READING: "正在读取你授权的材料",
        V02_WAITING: "需要你确认",
        V02_WORKING: "正在完成任务",
        V02_TIMED_OUT: "已超时，可提交但将标记",
        V02_DONE: "已完成，等待你查看",
        V02_ERROR: "出了一点问题，原因如下",
        None: "等待你的 agent 连接",
    }.get(status_v02, "等待你的 agent 连接")


def _normalize_scopes(items) -> list[dict]:
    out = []
    seen = set()
    for item in items:
        if isinstance(item, str):
            label = item.strip()
            sid = re.sub(r"\W+", "_", label, flags=re.UNICODE).strip("_")[:40] or "scope"
        elif isinstance(item, dict):
            label = str(item.get("label") or item.get("id") or "").strip()
            sid = str(item.get("id") or label)[:40]
        else:
            continue
        if not label or sid in seen:
            continue
        seen.add(sid)
        out.append({"id": sid, "label": label})
    return out or list(DEFAULT_SCOPES)


def connect(c: sqlite3.Connection, raw_code: str, agent_info: dict | None,
            *, ip: str = "") -> dict:
    code = normalize_setup_code(raw_code)
    # Never redeem exam-hall codes here.
    if ep.valid_exam_code_format(code) or (code and not valid_setup_code_format(code)):
        raise ep.ExamError(
            "SETUP_CODE_INVALID",
            connect_failed_message(MSG_NOT_SETUP),
            http=400,
        )
    if not valid_setup_code_format(code):
        raise ep.ExamError(
            "SETUP_CODE_INVALID",
            connect_failed_message(MSG_NOT_SETUP),
            http=400,
        )
    row = c.execute("SELECT * FROM setup_codes WHERE code=?", (code,)).fetchone()
    if not row:
        raise ep.ExamError(
            "SETUP_CODE_INVALID",
            connect_failed_message("找不到这枚设置码"),
            http=400,
        )
    if int(row["used"] or 0) or int(row["voided"] or 0):
        raise ep.ExamError("SETUP_CODE_USED", MSG_USED, http=400)
    if ep.parse_utc(row["expires_at"]) <= ep.now_epoch():
        raise ep.ExamError("SETUP_CODE_EXPIRED", MSG_EXPIRED, http=400)
    now = ep.utc_iso()
    info = agent_info if isinstance(agent_info, dict) else {}
    agent_name = str(info.get("name") or "").strip() or "候选人的 agent"
    vendor, agent_type, model = _agent_meta_fields(info)
    scopes = _normalize_scopes(info.get("scopes") or DEFAULT_SCOPES)
    session_id = ep.new_id("sset_")
    token = "ag_" + secrets.token_urlsafe(24)
    claimed = c.execute(
        "UPDATE setup_codes SET used=1, used_at=?, voided=1, voided_at=? WHERE code=? AND used=0 AND voided=0",
        (now, now, code),
    )
    if not claimed.rowcount:
        raise ep.ExamError("SETUP_CODE_USED", MSG_USED, http=400)
    c.execute(
        "INSERT INTO setup_sessions("
        "id,user_id,setup_code,status,agent_name,agent_vendor,agent_type,agent_model,"
        "agent_token_hash,scopes_json,granted_json,hosted_opt_in,last_error,"
        "connected_at,created_at,updated_at) "
        "VALUES(?,?,?,?,?,?,?,?,?,?,?,0,NULL,?,?,?)",
        (
            session_id, row["user_id"], code, A2A_INPUT_REQUIRED, agent_name,
            vendor, agent_type, model,
            ep.hash_secret(token), _json(scopes), None, now, now, now,
        ),
    )
    log_event(c, row["user_id"], "agent_connected", {
        "session_id": session_id, "agent_name": agent_name, "ip": ip,
    })
    # Look up nickname from users if present.
    user = c.execute("SELECT * FROM users WHERE id=?", (row["user_id"],)).fetchone()
    nick = nickname_for(user, None)
    return {
        "ok": True,
        "status": A2A_INPUT_REQUIRED,
        "status_v02": V02_CONNECTED,
        "status_label": _status_label(V02_CONNECTED),
        "session_id": session_id,
        "agent_token": token,
        "intro": intro_speech(nick),
        "identity_line": identity_line(nick),
        "scope_prompt": "我需要读取：%s。我不会访问其它文件、邮件或账号。" % (
            "、".join(s["label"] for s in scopes)
        ),
        "waiting": "等待候选人在工作台确认授权范围。确认之前不要读取材料。",
        "hosted_substituted": False,
    }


def connect_from_invite(c: sqlite3.Connection, user_id: int, *,
                        agent_name: str = "", ip: str = "",
                        vendor: str | None = None, agent_type: str | None = None,
                        model: str | None = None,
                        token_hash: str | None = None) -> dict | None:
    """The invite gate already proved this candidate's own agent, so step 01 can
    ask for the read scope directly instead of demanding a second setup code.

    Idempotent: returns the existing connected session, and never re-creates one
    after the candidate revoked it.
    """
    sess = _latest_session(c, user_id)
    if sess:
        if sess["revoked_at"]:
            return None
        if sess["connected_at"]:
            return {"session_id": sess["id"], "already": True}
    now = ep.utc_iso()
    session_id = ep.new_id("sset_")
    c.execute(
        "INSERT INTO setup_sessions("
        "id,user_id,setup_code,status,agent_name,agent_vendor,agent_type,agent_model,"
        "agent_token_hash,scopes_json,granted_json,hosted_opt_in,last_error,"
        "connected_at,created_at,updated_at) "
        "VALUES(?,?,?,?,?,?,?,?,?,?,?,0,NULL,?,?,?)",
        (
            session_id, user_id, None, A2A_INPUT_REQUIRED,
            agent_name or "候选人的 agent", vendor, agent_type, model,
            token_hash, _json(list(DEFAULT_SCOPES)), None,
            now, now, now,
        ),
    )
    log_event(c, user_id, "agent_connected", {
        "session_id": session_id, "agent_name": agent_name or "候选人的 agent",
        "via": "invite", "ip": ip,
    })
    return {"session_id": session_id, "already": False}


def issue_agent_brief(c: sqlite3.Connection, user_id: int, me, *, base: str = "",
                      archive=None) -> dict:
    """Mint a fresh agent token and return one copy-paste block so an agent that
    already connected can fetch the rules and submit the archive by itself."""
    import seeker_archive
    sess = _latest_session(c, user_id)
    if not sess or not sess["connected_at"] or sess["revoked_at"]:
        raise ep.ExamError("SETUP_NOT_CONNECTED", "还没有 agent 连接，请先把设置码交给你的 agent。", http=400)
    token = "ag_" + secrets.token_urlsafe(24)
    now = ep.utc_iso()
    c.execute(
        "UPDATE setup_sessions SET agent_token_hash=?, updated_at=? WHERE id=?",
        (ep.hash_secret(token), now, sess["id"]),
    )
    granted = ep.json_loads(sess["granted_json"], None)
    scopes = _normalize_scopes(granted or ep.json_loads(sess["scopes_json"], DEFAULT_SCOPES))
    # public_base 只到站点前缀（…/career）；接口都在 /api/v1 下。
    root = base.rstrip("/") + "/api/v1"
    lines = [
        "你是候选人自己的 agent。现在为候选人完成职业档案（archive.json）。",
        "",
        "建档规则：",
        seeker_archive.AGENT_PROMPT,
        "",
        "接口（每次都带 Authorization: Bearer <token>）：",
        "- 读取授权范围与规则：GET " + root + "/agent/archive/rules",
        "- 提交档案：POST " + root + "/agent/archive",
        "- 查看当前档案：GET " + root + "/agent/archive",
        "token：" + token,
        "",
        "先 GET 规则接口；granted 为空表示候选人还没在工作台确认授权，等 5 秒重试。",
        "如果候选人还没给材料：向他要一次路径 / 仓库地址 / 文档链接 / 原文；"
        "你读不到对方文件时（例如在云端运行），请他贴原文。没有材料就只写 unsupported，不要编。",
        "拿到材料后先在候选人机器上建一个材料目录（如 ./career-evidence-<handle>/），"
        "把授权范围内可读的文件/仓库/文档复制进去（只复制不改原文件），"
        "写 manifest.json 记录每个文件的原路径或链接，再只从这个目录摘录建档。",
        "确认后读取候选人授权的材料：" + "、".join(s["label"] for s in scopes) + "。",
        "候选人没有提供的材料不要编造；写进 unsupported 并说明未找到什么。",
    ]
    return {"ok": True, "token": token, "brief": "\n".join(lines),
            "scopes": [s["id"] for s in scopes]}


def authorize(c: sqlite3.Connection, user_id: int, granted_ids: list) -> dict:
    sess = _latest_session(c, user_id)
    if not sess or not sess["connected_at"] or sess["revoked_at"]:
        raise ep.ExamError("SETUP_NOT_CONNECTED", "还没有 agent 连接，请先把设置码交给你的 agent。", http=400)
    scopes = _normalize_scopes(ep.json_loads(sess["scopes_json"], DEFAULT_SCOPES))
    allowed = {s["id"] for s in scopes}
    chosen = []
    for item in granted_ids or []:
        sid = str(item or "").strip()
        if sid in allowed and sid not in chosen:
            chosen.append(sid)
    if not chosen:
        raise ep.ExamError("SETUP_SCOPE_EMPTY", "请至少确认一项读取范围。", http=400)
    now = ep.utc_iso()
    c.execute(
        "UPDATE setup_sessions SET status=?, granted_json=?, authorized_at=?, "
        "last_error=NULL, updated_at=? WHERE id=?",
        (A2A_WORKING, _json(chosen), now, now, sess["id"]),
    )
    log_event(c, user_id, "authorization_granted", {"granted": chosen, "session_id": sess["id"]})
    return {
        "ok": True,
        "status": A2A_WORKING,
        "status_v02": V02_READING,
        "granted": chosen,
        "status_label": _status_label(V02_READING),
    }


def revoke(c: sqlite3.Connection, user_id: int) -> dict:
    now = ep.utc_iso()
    _void_open_codes(c, user_id, now)
    sess = _latest_session(c, user_id)
    deleted = 0
    if sess and not sess["revoked_at"]:
        c.execute(
            "UPDATE setup_sessions SET status=?, revoked_at=?, agent_token_hash=NULL, "
            "updated_at=? WHERE id=?",
            (A2A_CANCELED, now, now, sess["id"]),
        )
        deleted = 1
    log_event(c, user_id, "authorization_revoked", {
        "session_id": sess["id"] if sess else None,
        "deleted_copies": deleted,
        "note": "平台删除已保存的副本，并给出删除记录。你自己的 agent 是否已清除本地已读内容，需要你在那边确认；平台不能保证对方已经擦除。",
    })
    return {
        "ok": True,
        "status": A2A_CANCELED,
        "status_v02": V02_IDLE,
        "status_label": _status_label(V02_IDLE),
        "message": (
            "agent 立即停止读取。平台删除已保存的副本，并给出删除记录。"
            "你自己的 agent 是否已清除本地已读内容，需要你在那边确认；"
            "平台不能保证对方已经擦除。"
        ),
        "deleted_record": {"session_id": sess["id"] if sess else None, "at": now, "copies": deleted},
    }


def mark_read_denied(c: sqlite3.Connection, user_id: int, path: str = "") -> dict:
    """Surface the locked copy when an agent reports it cannot read a path."""
    sess = _latest_session(c, user_id)
    now = ep.utc_iso()
    if sess:
        c.execute(
            "UPDATE setup_sessions SET status=?, last_error=?, updated_at=? WHERE id=?",
            (A2A_FAILED, MSG_NO_READ, now, sess["id"]),
        )
    log_event(c, user_id, "read_denied", {"path": path, "message": MSG_NO_READ})
    return {"ok": False, "status": A2A_FAILED, "status_v02": V02_ERROR, "error_message": MSG_NO_READ}


def confirm_hosted(c: sqlite3.Connection, user_id: int, confirm: bool) -> dict:
    now = ep.utc_iso()
    row = c.execute("SELECT * FROM seeker_state WHERE user_id=?", (user_id,)).fetchone()
    if row:
        c.execute(
            "UPDATE seeker_state SET hosted_opt_in=?, updated_at=? WHERE user_id=?",
            (1 if confirm else 0, now, user_id),
        )
    else:
        c.execute(
            "INSERT INTO seeker_state(user_id,hosted_opt_in,updated_at) VALUES(?,?,?)",
            (user_id, 1 if confirm else 0, now),
        )
    sess = _latest_session(c, user_id)
    if sess:
        c.execute(
            "UPDATE setup_sessions SET hosted_opt_in=?, hosted_opted_at=?, updated_at=? WHERE id=?",
            (1 if confirm else 0, now if confirm else None, now, sess["id"]),
        )
    log_event(c, user_id, "hosted_opt_in" if confirm else "hosted_opt_out", {})
    return {
        "ok": True,
        "hosted_opt_in": bool(confirm),
        "message": MSG_HOSTED_OFFER if not confirm else "已确认使用平台托管的 agent。凭证上将标明接入方式。托管运行尚未在本轮开放。",
        "runtime_shipped": False,
    }


def set_selected_job(c: sqlite3.Connection, user_id: int, job_id: str) -> None:
    now = ep.utc_iso()
    row = c.execute("SELECT * FROM seeker_state WHERE user_id=?", (user_id,)).fetchone()
    if row:
        c.execute(
            "UPDATE seeker_state SET selected_job_id=?, updated_at=? WHERE user_id=?",
            (job_id, now, user_id),
        )
    else:
        c.execute(
            "INSERT INTO seeker_state(user_id,selected_job_id,hosted_opt_in,updated_at) VALUES(?,?,0,?)",
            (user_id, job_id, now),
        )
    log_event(c, user_id, "job_selected", {"job_id": job_id})


def set_plan_decision(c: sqlite3.Connection, user_id: int, decision: str, plan) -> None:
    now = ep.utc_iso()
    row = c.execute("SELECT * FROM seeker_state WHERE user_id=?", (user_id,)).fetchone()
    blob = _json(plan) if plan is not None else None
    if row:
        c.execute(
            "UPDATE seeker_state SET plan_decision=?, plan_json=?, updated_at=? WHERE user_id=?",
            (decision, blob, now, user_id),
        )
    else:
        c.execute(
            "INSERT INTO seeker_state(user_id,plan_decision,plan_json,hosted_opt_in,updated_at) "
            "VALUES(?,?,?,0,?)",
            (user_id, decision, blob, now),
        )
    log_event(c, user_id, "plan_" + decision, plan if isinstance(plan, dict) else {"plan": plan})


def get_state(c: sqlite3.Connection, user_id: int):
    return c.execute("SELECT * FROM seeker_state WHERE user_id=?", (user_id,)).fetchone()
