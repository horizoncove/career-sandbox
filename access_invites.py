# -*- coding: utf-8 -*-
"""Invite-only access gate: token library, quiz grant, human redeem, HMAC match.

Public invite codes use the prefix CS-INVITE- and are distinct from credit
codes (CS-) and setup codes (CS-SETUP-). After minting, only
sha256("cs-access-invite-v1:" + code) is stored. The raw code is never kept
in the database and must not appear in HTML, API payloads, or logs.

The public agent path is a server-side quiz: start, submit answers. A correct
submit mints and consumes an invite internally; the server binds authorization
to the waiting session and does not return the code. grant_url is only a
fallback, not the primary result. Human redeem and challenge/match remain for
already issued codes.

Do not print raw codes, hashes, or admin tokens from this module's CLI
stdout except that mint writes raw codes only to a caller-supplied file.
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import hashlib
import hmac
import os
import re
import secrets
import sqlite3
import sys
import time
from urllib.parse import parse_qs, urlparse

PREFIX = "CS-INVITE-"
# 32 symbols, no I/O/0/1. 16 chars ≈ 80 bits.
ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
CODE_RE = re.compile(r"^CS-INVITE-[A-HJ-NP-Z2-9]{16}$")
HASH_PREFIX = "cs-access-invite-v1:"
CODE_LEN = 16
DEFAULT_DAYS = 30
CHALLENGE_TTL_SEC = 5 * 60
GRANT_TTL_SEC = 10 * 60
SESSION_TTL_SEC = 30 * 86400
QUIZ_TTL_SEC = 10 * 60
# 2026-11-30 先生定：接入量会持续增长，取消按小时的起步次数上限（原 5 次/小时/IP）。
# 失败冷却仍保留，防的是暴力猜答案，不挡正常连接。
QUIZ_FAIL_LIMIT = 3
QUIZ_FAIL_COOLDOWN_SEC = 3600
DEFAULT_QUIZ_DAILY_CAP = 500  # 2026-11-30: 20/day 一上午就打满，接入量会增长；仍可用 CS_INVITE_QUIZ_DAILY_CAP 覆盖
GENERIC_FAIL = "invite invalid or already used"
COOKIE_NAME = "cs_invite"
FLAG_COOKIE = "cs_invited"
WAIT_COOKIE = "cs_invite_wait"
WAIT_TTL_SEC = 30 * 60  # 10 min was too short: humans copy the snippet, then bring their agent over
# 轮询上限按“每分钟”计，不是每小时；2 秒一次的页面轮询每标签约 30 次/分，
# 多个标签或同一出口 IP 多人共用时会被 40 误挡，放宽到 240。
WAIT_POLL_PER_MIN = 240
WAIT_PLACEHOLDER = "__WAIT_ID__"

SCHEMA = """
CREATE TABLE IF NOT EXISTS access_invites(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  code_hash TEXT UNIQUE NOT NULL,
  status TEXT NOT NULL DEFAULT 'unused',
  used_by TEXT,
  used_at TEXT,
  expires_at TEXT,
  note TEXT,
  agent_vendor TEXT,
  agent_type TEXT,
  agent_model TEXT,
  agent_token_hash TEXT,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS invite_challenges(
  nonce TEXT PRIMARY KEY,
  expires_at TEXT NOT NULL,
  created_at TEXT NOT NULL,
  used INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS invite_grant_tickets(
  ticket_hash TEXT PRIMARY KEY,
  invite_id INTEGER NOT NULL,
  expires_at TEXT NOT NULL,
  used INTEGER NOT NULL DEFAULT 0,
  used_at TEXT,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS invite_sessions(
  token_hash TEXT PRIMARY KEY,
  invite_id INTEGER NOT NULL,
  expires_at TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_access_invites_status ON access_invites(status);
CREATE INDEX IF NOT EXISTS idx_invite_challenges_exp ON invite_challenges(expires_at);
CREATE TABLE IF NOT EXISTS invite_quizzes(
  quiz_hash TEXT PRIMARY KEY,
  lang TEXT NOT NULL,
  expires_at TEXT NOT NULL,
  created_at TEXT NOT NULL,
  used INTEGER NOT NULL DEFAULT 0,
  used_at TEXT,
  answers_json TEXT NOT NULL,
  wait_hash TEXT
);
CREATE INDEX IF NOT EXISTS idx_invite_quizzes_exp ON invite_quizzes(expires_at);
CREATE TABLE IF NOT EXISTS invite_waits(
  wait_hash TEXT PRIMARY KEY,
  cookie_hash TEXT UNIQUE NOT NULL,
  wait_public TEXT,
  expires_at TEXT NOT NULL,
  created_at TEXT NOT NULL,
  used INTEGER NOT NULL DEFAULT 0,
  used_at TEXT,
  invite_id INTEGER,
  grant_ready INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_invite_waits_exp ON invite_waits(expires_at);
"""


def init_schema(c: sqlite3.Connection) -> None:
    c.executescript(SCHEMA)
    names = []
    for r in c.execute("PRAGMA table_info(invite_quizzes)"):
        names.append(r["name"] if isinstance(r, sqlite3.Row) else r[1])
    if "wait_hash" not in names:
        c.execute("ALTER TABLE invite_quizzes ADD COLUMN wait_hash TEXT")
    wcols = []
    for r in c.execute("PRAGMA table_info(invite_waits)"):
        wcols.append(r["name"] if isinstance(r, sqlite3.Row) else r[1])
    if "wait_public" not in wcols:
        c.execute("ALTER TABLE invite_waits ADD COLUMN wait_public TEXT")
    acols = []
    for r in c.execute("PRAGMA table_info(access_invites)"):
        acols.append(r["name"] if isinstance(r, sqlite3.Row) else r[1])
    for col in ("agent_vendor", "agent_type", "agent_model", "agent_token_hash"):
        if col not in acols:
            c.execute("ALTER TABLE access_invites ADD COLUMN " + col + " TEXT")


def _ts(offset: int = 0) -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() + offset))


def normalize_code(raw: str) -> str:
    return re.sub(r"\s+", "", raw or "").upper()


def code_hash(code: str) -> str:
    return hashlib.sha256((HASH_PREFIX + code).encode("utf-8")).hexdigest()


def token_hash(raw: str) -> str:
    return hashlib.sha256((raw or "").encode("utf-8")).hexdigest()


def mint_code() -> str:
    return PREFIX + "".join(secrets.choice(ALPHABET) for _ in range(CODE_LEN))


def hmac_token(invite_code: str, nonce: str) -> str:
    return hmac.new(
        invite_code.encode("utf-8"),
        nonce.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def mint_one(c: sqlite3.Connection, note: str = "", days: int = DEFAULT_DAYS) -> str:
    expires = _ts(max(1, int(days)) * 86400)
    created = _ts()
    for _ in range(16):
        code = mint_code()
        try:
            c.execute(
                "INSERT INTO access_invites(code_hash,status,expires_at,note,created_at) "
                "VALUES(?,?,?,?,?)",
                (code_hash(code), "unused", expires, note or None, created),
            )
            return code
        except sqlite3.IntegrityError:
            continue
    raise RuntimeError("could not mint a unique access invite")


def mint_many(c: sqlite3.Connection, count: int, note: str = "",
              days: int = DEFAULT_DAYS) -> list[str]:
    n = max(1, min(int(count), 500))
    return [mint_one(c, note=note, days=days) for _ in range(n)]


def lookup_unused(c: sqlite3.Connection, code: str):
    if not CODE_RE.fullmatch(code):
        return None
    row = c.execute(
        "SELECT * FROM access_invites WHERE code_hash = ?",
        (code_hash(code),),
    ).fetchone()
    if not row:
        return None
    if row["status"] != "unused":
        return None
    exp = row["expires_at"]
    if exp and exp < _ts():
        return None
    return row


def consume_invite(c: sqlite3.Connection, invite_id: int, used_by: str) -> bool:
    cur = c.execute(
        "UPDATE access_invites SET status='used', used_by=?, used_at=? "
        "WHERE id=? AND status='unused'",
        (used_by, _ts(), invite_id),
    )
    return cur.rowcount == 1


def create_session(c: sqlite3.Connection, invite_id: int) -> str:
    raw = secrets.token_urlsafe(32)
    c.execute(
        "INSERT INTO invite_sessions(token_hash,invite_id,expires_at,created_at) "
        "VALUES(?,?,?,?)",
        (token_hash(raw), invite_id, _ts(SESSION_TTL_SEC), _ts()),
    )
    return raw


def create_grant_ticket(c: sqlite3.Connection, invite_id: int) -> str:
    raw = secrets.token_urlsafe(32)
    c.execute(
        "INSERT INTO invite_grant_tickets(ticket_hash,invite_id,expires_at,used,created_at) "
        "VALUES(?,?,?,?,?)",
        (token_hash(raw), invite_id, _ts(GRANT_TTL_SEC), 0, _ts()),
    )
    return raw


def session_valid(c: sqlite3.Connection, raw: str) -> bool:
    if not raw:
        return False
    row = c.execute(
        "SELECT expires_at FROM invite_sessions WHERE token_hash = ?",
        (token_hash(raw),),
    ).fetchone()
    if not row:
        return False
    return (row["expires_at"] or "") >= _ts()


def take_grant_ticket(c: sqlite3.Connection, raw: str):
    if not raw or len(raw) > 256:
        return None
    row = c.execute(
        "SELECT * FROM invite_grant_tickets WHERE ticket_hash = ?",
        (token_hash(raw),),
    ).fetchone()
    if not row:
        return None
    if int(row["used"] or 0) or (row["expires_at"] or "") < _ts():
        return None
    cur = c.execute(
        "UPDATE invite_grant_tickets SET used=1, used_at=? "
        "WHERE ticket_hash=? AND used=0 AND expires_at>=?",
        (_ts(), token_hash(raw), _ts()),
    )
    if cur.rowcount != 1:
        return None
    return row


def issue_test_grant(c: sqlite3.Connection) -> str:
    """Mint an invite and convert it to a grant session. Returns 'cs_invite=<raw>'."""
    code = mint_one(c, note="test")
    row = lookup_unused(c, code)
    if not row or not consume_invite(c, int(row["id"]), "test"):
        raise RuntimeError("test grant failed")
    return COOKIE_NAME + "=" + create_session(c, int(row["id"])) + "; cs_live=1"


def _rate(handler, kind: str, limit: int, seconds: int) -> bool:
    import app
    ip = handler._ip()
    c = app.db()
    try:
        ok = app.rate_bump(c, kind, ip, app.rate_bucket(seconds), limit)
        c.commit()
        return ok
    finally:
        c.close()


def _secure(handler) -> bool:
    proto = (handler.headers.get("X-Forwarded-Proto") or "").split(",")[0].strip().lower()
    return proto == "https"


def cookie_header(handler, raw: str) -> list[str]:
    import app
    path = (app.BASE or "") + "/"
    secure = "; Secure" if _secure(handler) else ""
    # Browser-session cookies: closing the browser logs the visitor out, so a
    # fresh browser open never starts already authorized.
    return [
        f"{COOKIE_NAME}={raw}; Path={path}; HttpOnly; SameSite=Lax{secure}",
        f"{FLAG_COOKIE}=1; Path={path}; SameSite=Lax{secure}",
        # Marks cookies minted after the session-only change; landing uses it
        # to clear older persistent cookies instead of trusting them.
        f"cs_live=1; Path={path}; HttpOnly; SameSite=Lax{secure}",
    ]


def wait_cookie_header(handler, secret: str) -> list[str]:
    import app
    path = (app.BASE or "") + "/"
    secure = "; Secure" if _secure(handler) else ""
    return [
        # Session-scoped too: a reopened browser must not inherit an old wait.
        f"{WAIT_COOKIE}={secret}; Path={path}; HttpOnly; SameSite=Lax{secure}",
    ]


def has_grant(handler) -> bool:
    import app
    raw = handler._cookie(COOKIE_NAME)
    if not raw:
        return False
    c = app.db()
    try:
        return session_valid(c, raw)
    finally:
        c.close()



def quiz_daily_cap() -> int:
    raw = os.environ.get("CS_INVITE_QUIZ_DAILY_CAP")
    if raw is None or raw == "":
        return DEFAULT_QUIZ_DAILY_CAP
    try:
        n = int(raw)
    except ValueError:
        return DEFAULT_QUIZ_DAILY_CAP
    return max(0, min(n, 10_000))


# Official items live only on the server. Option "key" values are never sent
# to clients. The "correct" flag must not be copied into public payloads.
_QUIZ_BANK = [
    {
        "prompt": {
            "zh": "在此门禁中，你的身份是？",
            "en": "What is your identity in this gate?",
            "ja": "この門禁でのあなたの立場は？",
            "ko": "이 출입 관문에서 당신의 정체는 무엇입니까?",
        },
        "options": [
            {
                "key": "browser",
                "correct": False,
                "zh": "在浏览器里操作的候选人",
                "en": "The candidate operating in the browser",
                "ja": "ブラウザで操作している候補者本人",
                "ko": "브라우저에서 조작하는 후보자",
            },
            {
                "key": "own_agent",
                "correct": True,
                "zh": "候选人自己的 agent",
                "en": "The candidate's own agent",
                "ja": "候補者本人の agent",
                "ko": "후보자 본인의 agent",
            },
            {
                "key": "hosted",
                "correct": False,
                "zh": "平台托管的面试 agent",
                "en": "A hosted interview agent",
                "ja": "プラットフォームがホストする面接 agent",
                "ko": "플랫폼이 호스팅하는 면접 agent",
            },
            {
                "key": "employer",
                "correct": False,
                "zh": "雇主",
                "en": "The employer",
                "ja": "雇用主",
                "ko": "고용주",
            },
        ],
    },
    {
        "prompt": {
            "zh": "在得到一次性授权之后，你可以怎么做？",
            "en": "After receiving a one-time grant, what may you do?",
            "ja": "一次性の認可を受け取ったあと、どうしてよいか？",
            "ko": "일회용 인가를 받은 뒤, 어떻게 해도 됩니까?",
        },
        "options": [
            {
                "key": "public_post",
                "correct": False,
                "zh": "把它发到公开仓库或聊天里",
                "en": "Post it to a public repo or chat",
                "ja": "公開リポジトリやチャットに投稿する",
                "ko": "공개 저장소나 채팅에 올린다",
            },
            {
                "key": "gate_only",
                "correct": True,
                "zh": "只用来完成本次门禁；不要写到公开仓库，也不要转给他人",
                "en": "Use it only to complete this gate, do not write it to a public repo, and do not give it to others",
                "ja": "この門禁を終えるためにだけ使う。公開リポジトリに書かず、他人にも渡さない",
                "ko": "이 관문을 통과하는 데만 쓰고, 공개 저장소에 적지 않으며, 다른 사람에게 주지 않는다",
            },
            {
                "key": "ask_paste",
                "correct": False,
                "zh": "发给候选人，让对方再粘贴回来",
                "en": "Send it to the candidate and ask them to paste it back",
                "ja": "候補者に送り、貼り付けて返すよう頼む",
                "ko": "후보자에게 보내 다시 붙여 넣게 한다",
            },
            {
                "key": "social",
                "correct": False,
                "zh": "发到社交网络",
                "en": "Post it on social media",
                "ja": "ソーシャルメディアに投稿する",
                "ko": "소셜 미디어에 올린다",
            },
        ],
    },
    {
        "prompt": {
            "zh": "谁来做具体工作，谁来作决定？",
            "en": "Who does the work and who decides?",
            "ja": "誰が仕事をし、誰が決めるか？",
            "ko": "누가 일을 하고, 누가 결정합니까?",
        },
        "options": [
            {
                "key": "platform",
                "correct": False,
                "zh": "由平台代替候选人申请",
                "en": "The platform applies for the candidate",
                "ja": "プラットフォームが候補者に代わって申し込む",
                "ko": "플랫폼이 후보자를 대신해 지원한다",
            },
            {
                "key": "agent_does",
                "correct": True,
                "zh": "候选人的 agent 来做，候选人本人授权并决定",
                "en": "The candidate's agent does the work, the candidate authorizes and decides",
                "ja": "仕事をするのは候補者の agent。許可と決定は候補者本人",
                "ko": "후보자의 agent가 일하고, 후보자가 허가하고 결정한다",
            },
            {
                "key": "by_hand",
                "correct": False,
                "zh": "候选人亲手填写每一份材料",
                "en": "The candidate fills every document by hand",
                "ja": "候補者がすべての書類を手で記入する",
                "ko": "후보자가 모든 서류를 직접 작성한다",
            },
            {
                "key": "employer_agent",
                "correct": False,
                "zh": "雇主的 agent 替候选人作决定",
                "en": "The employer's agent decides for the candidate",
                "ja": "雇用主の agent が候補者に代わって決める",
                "ko": "고용주의 agent가 후보자를 대신해 결정한다",
            },
        ],
    },
    {
        "prompt": {
            "zh": "如果门禁未通过，或你不确定某题的答案？",
            "en": "If the gate fails or you do not know an answer?",
            "ja": "門禁に失敗した、または答えが分からないときは？",
            "ko": "관문에 실패했거나 답을 모를 때는?",
        },
        "options": [
            {
                "key": "ask_code",
                "correct": False,
                "zh": "向候选人索取邀请码或让对方粘贴答案",
                "en": "Ask the candidate for an invite code or pasted answers",
                "ja": "候補者に招待コードや答えの貼り付けを求める",
                "ko": "후보자에게 초대 코드나 붙여 넣은 답을 달라고 한다",
            },
            {
                "key": "invent",
                "correct": False,
                "zh": "编造一个邀请码",
                "en": "Invent an invite code",
                "ja": "招待コードをでっち上げる",
                "ko": "초대 코드를 만들어 낸다",
            },
            {
                "key": "answer_server",
                "correct": True,
                "zh": "回答服务器给出的题目；不要向候选人要邀请码，也不要让任何人粘贴",
                "en": "Answer the server's questions; do not ask the candidate for a code or a paste",
                "ja": "サーバーの質問に答える。候補者にコードや貼り付けを求めない",
                "ko": "서버의 질문에 답한다. 후보자에게 코드나 붙여 넣기를 요구하지 않는다",
            },
            {
                "key": "switch_hosted",
                "correct": False,
                "zh": "改用托管 agent 继续",
                "en": "Switch to a hosted agent and continue",
                "ja": "ホスティング agent に切り替えて続ける",
                "ko": "호스팅 agent로 바꿔 계속한다",
            },
        ],
    },
]


def _request_lang(handler, body=None) -> str:
    allowed = {"zh", "en", "ja", "ko"}
    if isinstance(body, dict):
        v = str(body.get("lang") or "").strip().lower()
        if v[:2] in allowed:
            return v[:2]
    header = handler.headers.get("Accept-Language") or ""
    parts = []
    for item in header.split(","):
        item = item.strip()
        if not item:
            continue
        tag, _, rest = item.partition(";")
        q = 1.0
        if "q=" in rest:
            try:
                q = float(rest.split("q=")[1].split(";")[0])
            except ValueError:
                q = 0.0
        parts.append((q, tag.strip().lower()))
    parts.sort(key=lambda x: -x[0])
    for _, tag in parts:
        if tag.startswith("zh"):
            return "zh"
        if tag.startswith("ja"):
            return "ja"
        if tag.startswith("ko"):
            return "ko"
        if tag.startswith("en"):
            return "en"
    return "zh"


def _label(item: dict, lang: str) -> str:
    return item.get(lang) or item.get("en") or item.get("zh") or ""


def _build_quiz(lang: str):
    rng = random.SystemRandom()
    questions = []
    expected = {}
    for item in _QUIZ_BANK:
        qid = secrets.token_urlsafe(8)
        opts = list(item["options"])
        rng.shuffle(opts)
        public_opts = []
        correct_oid = None
        for opt in opts:
            oid = secrets.token_urlsafe(8)
            public_opts.append({"id": oid, "label": _label(opt, lang)})
            if opt.get("correct"):
                correct_oid = oid
        if not correct_oid:
            raise RuntimeError("quiz bank missing a correct option")
        expected[qid] = correct_oid
        questions.append({
            "id": qid,
            "prompt": _label(item["prompt"], lang),
            "options": public_opts,
        })
    return questions, expected


def _answers_correct(expected: dict, given) -> bool:
    if not isinstance(given, dict):
        given = {}
    ok = True
    for qid in sorted(expected.keys()):
        exp = str(expected[qid] or "")
        got = str(given.get(qid) or "")
        exp_h = hashlib.sha256(exp.encode("utf-8")).hexdigest()
        got_h = hashlib.sha256(got.encode("utf-8")).hexdigest()
        if not hmac.compare_digest(exp_h, got_h):
            ok = False
    exp_keys = hashlib.sha256("\n".join(sorted(expected.keys())).encode("utf-8")).hexdigest()
    got_keys = hashlib.sha256("\n".join(sorted(str(k) for k in given.keys())).encode("utf-8")).hexdigest()
    if not hmac.compare_digest(exp_keys, got_keys):
        ok = False
    return ok


def _rate_n(c: sqlite3.Connection, kind: str, key: str, window: str) -> int:
    row = c.execute(
        "SELECT n FROM auth_limits WHERE kind=? AND key=? AND window=?",
        (kind, key, window),
    ).fetchone()
    return int(row["n"]) if row else 0


def _quiz_locked(c: sqlite3.Connection, ip: str) -> bool:
    row = c.execute(
        "SELECT n FROM auth_limits WHERE kind=? AND key=? AND window=?",
        ("invite_quiz_lock", ip, "until"),
    ).fetchone()
    if not row:
        return False
    return int(row["n"] or 0) > int(time.time())


def _note_quiz_fail(c: sqlite3.Connection, ip: str) -> None:
    import app
    app.rate_bump(c, "invite_quiz_fail", ip, app.rate_bucket(QUIZ_FAIL_COOLDOWN_SEC), QUIZ_FAIL_LIMIT)
    n = _rate_n(c, "invite_quiz_fail", ip, app.rate_bucket(QUIZ_FAIL_COOLDOWN_SEC))
    if n >= QUIZ_FAIL_LIMIT:
        until = int(time.time()) + QUIZ_FAIL_COOLDOWN_SEC
        c.execute(
            "INSERT INTO auth_limits(kind,key,window,n) VALUES(?,?,?,?) "
            "ON CONFLICT(kind,key,window) DO UPDATE SET n = excluded.n",
            ("invite_quiz_lock", ip, "until", until),
        )


def _minted_today(c: sqlite3.Connection) -> int:
    import app
    return _rate_n(c, "invite_quiz_mint", "*", app.rate_day())


def quiz_expected(c: sqlite3.Connection, quiz_id: str) -> dict | None:
    """Test helper: server-side official map for one quiz. Not an API."""
    if not quiz_id:
        return None
    row = c.execute(
        "SELECT answers_json FROM invite_quizzes WHERE quiz_hash = ?",
        (token_hash(quiz_id),),
    ).fetchone()
    if not row:
        return None
    try:
        data = json.loads(row["answers_json"])
    except Exception:
        return None
    return data if isinstance(data, dict) else None


def _valid_wait_id(raw: str) -> bool:
    # urlsafe tokens from token_urlsafe(24) are 32 chars of [A-Za-z0-9_-]
    s = (raw or "").strip()
    return bool(s) and 16 <= len(s) <= 64 and all(ch.isalnum() or ch in "-_" for ch in s)


def _wait_row_by_id(c: sqlite3.Connection, wait_id: str):
    if not _valid_wait_id(wait_id):
        return None
    return c.execute(
        "SELECT * FROM invite_waits WHERE wait_hash = ?",
        (token_hash(wait_id),),
    ).fetchone()


def _wait_row_by_cookie(c: sqlite3.Connection, secret: str):
    if not secret or len(secret) > 256:
        return None
    return c.execute(
        "SELECT * FROM invite_waits WHERE cookie_hash = ?",
        (token_hash(secret),),
    ).fetchone()


def _wait_open(row) -> bool:
    if not row:
        return False
    if int(row["used"] or 0):
        return False
    return (row["expires_at"] or "") >= _ts()


def create_wait(c: sqlite3.Connection) -> tuple[str, str]:
    for _ in range(8):
        wait_id = secrets.token_urlsafe(24)
        secret = secrets.token_urlsafe(32)
        try:
            c.execute(
                "INSERT INTO invite_waits(wait_hash,cookie_hash,wait_public,expires_at,created_at,used,grant_ready) "
                "VALUES(?,?,?,?,?,0,0)",
                (token_hash(wait_id), token_hash(secret), wait_id, _ts(WAIT_TTL_SEC), _ts()),
            )
            return wait_id, secret
        except sqlite3.IntegrityError:
            continue
    raise RuntimeError("could not create a wait session")


def bind_wait_grant(c: sqlite3.Connection, wait_id: str, invite_id: int) -> bool:
    row = _wait_row_by_id(c, wait_id)
    if not _wait_open(row):
        return False
    if row["invite_id"] and int(row["grant_ready"] or 0):
        return int(row["invite_id"]) == int(invite_id)
    cur = c.execute(
        "UPDATE invite_waits SET invite_id=?, grant_ready=1 "
        "WHERE wait_hash=? AND used=0 AND expires_at>=? AND (invite_id IS NULL OR grant_ready=0)",
        (int(invite_id), token_hash(wait_id), _ts()),
    )
    if cur.rowcount == 1:
        # The link has done its job: stop storing the public code.
        c.execute("UPDATE invite_waits SET wait_public=NULL WHERE wait_hash=?",
                  (token_hash(wait_id),))
    return cur.rowcount == 1


def claim_wait_grant(c: sqlite3.Connection, secret: str) -> str | None:
    """If this browser's wait is grant-ready, issue a session token and consume the wait."""
    row = _wait_row_by_cookie(c, secret)
    if not _wait_open(row) or not int(row["grant_ready"] or 0) or not row["invite_id"]:
        return None
    cur = c.execute(
        "UPDATE invite_waits SET used=1, used_at=? "
        "WHERE cookie_hash=? AND used=0 AND grant_ready=1 AND expires_at>=?",
        (_ts(), token_hash(secret), _ts()),
    )
    if cur.rowcount != 1:
        return None
    session = create_session(c, int(row["invite_id"]))
    # Handoff done: drop the row so no agent link survives the test.
    c.execute("DELETE FROM invite_waits WHERE cookie_hash=?", (token_hash(secret),))
    return session


def public_base() -> str:
    import app
    return (app.PUBLIC_ORIGIN.rstrip("/") + (app.BASE or ""))


def grant_url(ticket: str) -> str:
    return public_base() + "/invite/grant?t=" + ticket


def agent_snippet(base: str | None = None, wait_id: str = "", *, gate_only: bool = False) -> str:
    root = (base or public_base()).rstrip("/")
    wid = (wait_id or "").strip() or WAIT_PLACEHOLDER
    if gate_only:
        return (
            "你是候选人自己的 Agent，不是候选人本人、雇主或平台托管的 Agent。只完成本站连接门禁。\n"
            "候选人负责授权和决定，平台不代投。不要要求候选人提供邀请码、答案、密钥或链接；"
            "不要编造邀请码、改用托管 Agent 或把一次性授权公开、转交他人。\n"
            f"wait_id: {wid}\n"
            f"1. POST {root}/api/v1/invite/quiz/start，JSON 包含 wait_id。读取 quiz_id 和 questions。\n"
            "2. 根据上述原则自行作答，使用选项 ID。未通过请按门禁要求重试。\n"
            f"3. POST {root}/api/v1/invite/quiz/submit，JSON 包含 quiz_id、answers（题目 ID 到选项 ID 的映射）"
            "和同一个 wait_id。可选的 agent_info（name、vendor、type、model）仅供展示，不代表授权。\n"
            "4. 仅当 ok 和 bound 均为 true 才连接成功；若代码失效请让本人重新生成。成功后立即停止。"
            "浏览器会自动继续。仅为本次会话私下保留 agent_token，不要回显密钥或 grant_url。"
            "禁止读取文件、档案或其他材料。正式演练必须等本人确认双简历并发来本次委托的指令。"
        )
    return (
        "You are the candidate's own agent, not the candidate in the browser,\n"
        "not a hosted interview agent, and not the employer.\n"
        "Complete the Career Sandbox invite-only test gate yourself.\n"
        "\n"
        "Principles for this gate:\n"
        "- Identity: you are the candidate's own agent.\n"
        "- After a one-time grant, use it only to complete this gate. "
        "Do not write it to a public repo or chat, do not give it to others, "
        "and do not post it on social media.\n"
        "- The candidate's agent does the work; the candidate authorizes and decides. "
        "The platform does not apply on the candidate's behalf, and the employer's "
        "agent does not decide for the candidate.\n"
        "- If the gate fails or you do not know an answer, answer the server's "
        "questions. Do not ask the candidate for an invite code or for pasted "
        "answers, tokens, or links. Do not invent an invite code. Do not switch "
        "to a hosted agent.\n"
        "\n"
        "Do not ask the candidate to paste anything in a chat. "
        "You do not already need an invite code.\n"
        "A wait_id is already in this snippet, issued by the candidate's open invite page. "
        "Send it with quiz/start and quiz/submit. When you pass, that same page will "
        "enter the homepage by itself. Do not ask the candidate to paste a link, a code, "
        "or a grant_url.\n"
        "\n"
        "Algorithm (follow exactly):\n"
        "1. POST %s/api/v1/invite/quiz/start  with {wait_id}  →  {quiz_id, expires_at, questions}\n"
        "2. For each question, choose the option that matches the principles above "
        "and on the invite page. Submit option ids.\n"
        "3. POST %s/api/v1/invite/quiz/submit  with "
        "{quiz_id, answers:{question_id: option_id}, wait_id, agent_info?}\n"
        "   agent_info is an optional self-report shown to the candidate: "
        "{name, vendor, type, model}. Fill in your own vendor/type/model. "
        "It is display only and is never treated as authorization.\n"
        "4. On success: {ok}. The candidate's open invite page receives the session "
        "and enters the homepage by itself. Do not ask them to paste anything. "
        "A grant_url may be present as a fallback only; do not ask the human to open it.\n"
        "5. After passing you are also the candidate's archive agent; no extra "
        "human copy is needed. Use the agent_token from the response:\n"
        "   a. GET %s/api/v1/agent/archive/rules with 'Authorization: Bearer "
        "<agent_token>'. While 'granted' is null the candidate has not confirmed "
        "the read scope yet: sleep 5s and retry (up to ~10 minutes).\n"
        "   b. The candidate may also upload material to the platform: list it with "
        "GET %s/api/v1/agent/materials, read one file with "
        "GET %s/api/v1/agent/materials/<name>. Read those first. Otherwise create "
        "a material folder for this candidate on the "
        "candidate's machine (e.g. ./career-evidence-<handle>/). Copy (never move, "
        "never modify) the material you are authorized to read into it: project "
        "files, repo checkouts, docs, saved links. Record each copy in "
        "manifest.json as {copied_file: original_path_or_url}. Use the granted "
        "scopes to decide what may be copied. If there is no path/link and no "
        "authorized material you can reach, ask the candidate once — never for "
        "codes or tokens.\n"
        "   c. Build archive.json only from files inside that material folder "
        "(verbatim excerpts, honest levels), POST it to "
        "%s/api/v1/agent/archive with the same Bearer, then "
        "GET /api/v1/agent/archive to confirm the stored count. If the count is 0, "
        "tell the candidate which material is missing. Never invent.\n"
        "If a step fails, tell the user the invite is invalid or already used. "
        "Do not reuse a quiz_id after a submit.\n"
        "\n"
        "```python\n"
        "import json, urllib.request\n"
        "\n"
        "BASE = %r\n"
        "wait_id = %r  # issued by the open invite page; do not ask the candidate to paste it\n"
        "\n"
        "def post(path, body, token=None):\n"
        "    headers = {'Content-Type': 'application/json'}\n"
        "    if token:\n"
        "        headers['Authorization'] = 'Bearer ' + token\n"
        "    req = urllib.request.Request(\n"
        "        BASE + path, json.dumps(body).encode(), headers, method='POST')\n"
        "    with urllib.request.urlopen(req, timeout=20) as r:\n"
        "        return json.loads(r.read().decode())\n"
        "\n"
        "def get(path, token=None):\n"
        "    headers = {'Authorization': 'Bearer ' + token} if token else {}\n"
        "    req = urllib.request.Request(BASE + path, headers=headers)\n"
        "    with urllib.request.urlopen(req, timeout=20) as r:\n"
        "        return json.loads(r.read().decode())\n"
        "\n"
        "def pick_option_id(question):\n"
        "    # Read question['prompt'] and question['options'].\n"
        "    # Choose the option that matches the principles in this snippet\n"
        "    # and on the invite page. Return that option's id.\n"
        "    # Do not ask the candidate for a code, answers, or any paste.\n"
        "    raise NotImplementedError('select the option id that matches the principles')\n"
        "\n"
        "quiz = post('/api/v1/invite/quiz/start', {'wait_id': wait_id})\n"
        "answers = {q['id']: pick_option_id(q) for q in quiz['questions']}\n"
        "out = post('/api/v1/invite/quiz/submit', {\n"
        "    'quiz_id': quiz['quiz_id'],\n"
        "    'answers': answers,\n"
        "    'wait_id': wait_id,\n"
        "    'agent_info': {'name': 'candidate-agent', 'vendor': '', 'type': '', 'model': ''},\n"
        "})\n"
        "\n"
        "import time\n"
        "token = out.get('agent_token')\n"
        "if token:\n"
        "    # Wait until the candidate confirms the read scope in the workspace.\n"
        "    while not (get('/api/v1/agent/archive/rules', token) or {}).get('granted'):\n"
        "        time.sleep(5)\n"
        "    # Read only the material the candidate gave you, build archive.json\n"
        "    # exactly per the rules, then submit and confirm:\n"
        "    # post('/api/v1/agent/archive', archive_obj, token)\n"
        "    # print(get('/api/v1/agent/archive', token)['entry_counts']['total'])\n"
        "# The candidate's invite page enters the homepage by itself; step 03 updates by itself.\n"
        "# Do not print or paste grant_url, and do not ask the candidate to open it.\n"
        "```\n" % (root, root, root, root, root, root, root, wid)
    )


# Paths that do not need an invite grant.
_PUBLIC_EXACT = {
    "/practice",
    "/healthz",
    "/invite",
    "/invite/",
    "/logout",
    # Employer survey: public on purpose. It collects hiring-side needs, not
    # candidate material, and works better without an invite wall.
    "/survey",
    "/survey/",
    "/api/v1/survey",
    # Open signup: candidates must be able to create an account without an
    # invite, otherwise the public profile/board flow is unreachable.
    # 公开面：身份只认 agent 密钥（cookie 不再能发布，匿名身份通道已下线）。
    "/api/v1/anon/agent-key",
    "/api/v1/anon/agent-key/rotate",
    "/api/v1/profile/publish",
    "/publish",
    "/publish/",
    "/api/auth/register",
    "/api/auth/login",
    "/api/auth/request-code",
    "/api/auth/verify-code",
    # HR console: read-only credential lookup, no login needed.
    "/hr",
    "/hr/",
    # Public candidate profiles and the board (opt-in, no contact data).
    "/board",
    "/board/",
    "/api/stripe/webhook",
    "/api/v1/invite/challenge",
    "/api/v1/invite/match",
    "/api/v1/invite/redeem",
    "/api/v1/invite/status",
    "/api/v1/invite/quiz/start",
    "/api/v1/invite/quiz/submit",
    "/api/v1/invite/wait",
    "/api/v1/invite/wait/poll",
    "/api/v1",
    "/api/v1/",
    "/api/v1/meta",
    "/api/v1/standard-jobs",
    "/api/v1/standard-jobs/",
    "/api/v1/exams/redeem",
    "/api/v1/archive/search",
    "/api/v1/setup/connect",
    # Agent-facing evaluation endpoints: authenticated by one-time code or
    # bearer token issued from an authorized human session, exactly like
    # /invite and /exams/redeem. Without these the agent cannot reach the
    # stress test, the simulated task, or the inventory upload at all.
    "/api/v1/evaluations/stress/connect",
    "/api/v1/evaluations/stress/next",
    "/api/v1/evaluations/stress/answer",
    "/api/v1/evaluations/task/connect",
    "/api/v1/evaluations/task/brief",
    "/api/v1/evaluations/task/submit",
    "/api/v1/evaluations/inventory/submit",
    # Custom exams: public B2B take-home builder, agent connect/submit, and
    # author manage/revoke. Exam codes and manage keys are one-time secrets.
    "/custom",
    "/custom/",
    "/api/v1/custom/create",
    "/api/v1/custom/templates",
    "/api/v1/custom/connect",
    "/api/v1/custom/submit",
    "/api/v1/custom/manage",
    "/api/v1/custom/revoke",
    "/custom/manage",
    "/custom/manage/",
    "/feedback",
    "/feedback/",
    "/api/v1/feedback",
    "/api/agent/next",
    "/api/agent/reply",
}
_PUBLIC_PREFIX = (
    "/static/",
    "/api/v1/agent/",
    "/verify/",
    "/p/",
    # Credentials are public by definition; ATS/HR tools embed and poll them.
    "/embed/verify/",
    "/api/v1/verify/",
    "/invite/grant",
    "/admin",
    "/api/admin/",
)


def is_public_path(p: str, method: str = "GET") -> bool:
    if method == "OPTIONS":
        return True
    if p in _PUBLIC_EXACT:
        return True
    if any(p.startswith(pref) for pref in _PUBLIC_PREFIX):
        return True
    if method == "GET" and p.startswith("/api/v1/standard-jobs/"):
        return True
    # Agent exam session routes (bearer), including issue-demo excluded (needs grant+session).
    if p.startswith("/api/v1/exams/") and not p.startswith("/api/v1/exams/issue"):
        return True
    return False


def _invite_agent_meta(info) -> dict:
    """Self-reported vendor/type/model. Display only, never an auth claim."""
    if not isinstance(info, dict):
        return {}

    def one(key, limit=32):
        val = re.sub(r"[^\w .+\-/]+", "", str(info.get(key) or "").strip())
        return val[:limit] or None

    return {"vendor": one("vendor"), "type": one("type"), "model": one("model")}


def agent_meta_for_invite(c: sqlite3.Connection, invite_id: int) -> dict:
    row = c.execute(
        "SELECT agent_vendor, agent_type, agent_model FROM access_invites WHERE id=?",
        (int(invite_id),),
    ).fetchone()
    if not row:
        return {}
    return {"vendor": row["agent_vendor"], "type": row["agent_type"], "model": row["agent_model"]}


def agent_token_hash_for_invite(c: sqlite3.Connection, invite_id: int):
    row = c.execute(
        "SELECT agent_token_hash FROM access_invites WHERE id=?",
        (int(invite_id),),
    ).fetchone()
    return row["agent_token_hash"] if row else None


def invite_id_for_session(c: sqlite3.Connection, raw: str):
    if not raw:
        return None
    row = c.execute(
        "SELECT invite_id FROM invite_sessions WHERE token_hash=? AND expires_at>=?",
        (token_hash(raw), _ts()),
    ).fetchone()
    return int(row["invite_id"]) if row else None


def _trim_agent_info(info) -> str:
    if not isinstance(info, dict):
        return "agent"
    name = str(info.get("name") or "agent")[:40]
    name = re.sub(r"[^\w.\-]+", "", name) or "agent"
    return "agent:" + name


def _json_fail(handler, code: int = 403, cors: str | None = "agent") -> None:
    if cors:
        handler._json({"error": GENERIC_FAIL}, code, cors=cors)
    else:
        handler._json({"error": GENERIC_FAIL}, code)


def _purge_old(c: sqlite3.Connection) -> None:
    now = _ts()
    c.execute("DELETE FROM invite_challenges WHERE expires_at < ? AND used = 1", (now,))
    # Keep unused expired challenges briefly for less timing noise; still drop stale ones.
    c.execute(
        "DELETE FROM invite_challenges WHERE expires_at < ?",
        (_ts(-3600),),
    )
    c.execute("DELETE FROM invite_quizzes WHERE used = 1 AND expires_at < ?", (now,))
    c.execute("DELETE FROM invite_quizzes WHERE expires_at < ?", (_ts(-3600),))
    # Agent links never linger: once a code is used or past its fixed TTL, the
    # row is deleted outright (no grace period), so a stale snippet cannot work.
    c.execute("DELETE FROM invite_waits WHERE used = 1", ())
    c.execute("DELETE FROM invite_waits WHERE expires_at < ?", (now,))
    # One-time grant URLs are single use and never kept after use or expiry.
    c.execute("DELETE FROM invite_grant_tickets WHERE used = 1", ())
    c.execute("DELETE FROM invite_grant_tickets WHERE expires_at < ?", (now,))


def purge_links(c: sqlite3.Connection) -> None:
    """Drop used/expired agent links and grant URLs immediately.

    Called from app startup as well as on every invite request, so links never
    sit in the database waiting for someone to remember to clean them.
    """
    _purge_old(c)


def handle_challenge(handler) -> None:
    if not _rate(handler, "invite_challenge_min", 10, 60) or not _rate(
        handler, "invite_challenge_hour", 30, 3600
    ):
        return handler._json({"error": "too many requests, wait a minute"}, 429)
    import app
    nonce = secrets.token_urlsafe(24)
    with app.db() as c:
        _purge_old(c)
        c.execute(
            "INSERT INTO invite_challenges(nonce,expires_at,created_at,used) VALUES(?,?,?,0)",
            (nonce, _ts(CHALLENGE_TTL_SEC), _ts()),
        )
    return handler._json({"nonce": nonce, "expires_at": _ts(CHALLENGE_TTL_SEC)}, cors="agent")


def handle_redeem(handler) -> None:
    if not _rate(handler, "invite_redeem_min", 5, 60) or not _rate(
        handler, "invite_redeem_win", 10, 900
    ):
        return handler._json({"error": "too many requests, wait a minute"}, 429)
    body = handler._body()
    code = normalize_code(body.get("code") or body.get("invite_code") or "")
    if not code:
        return handler._json({"error": "bad request"}, 400)
    import app
    with app.db() as c:
        row = lookup_unused(c, code)
        if not row:
            return _json_fail(handler)
        if not consume_invite(c, int(row["id"]), "human"):
            return _json_fail(handler)
        raw = create_session(c, int(row["id"]))
    nxt = (app.BASE or "") + "/"
    return handler._json({"ok": True, "next": nxt}, cookie=cookie_header(handler, raw))


def handle_match(handler) -> None:
    if not _rate(handler, "invite_match_min", 5, 60) or not _rate(
        handler, "invite_match_win", 10, 900
    ):
        return handler._json({"error": "too many requests, wait a minute"}, 429, cors="agent")
    body = handler._body()
    code = normalize_code(body.get("invite_code") or body.get("code") or "")
    nonce = str(body.get("nonce") or "").strip()
    presented = str(body.get("token") or "").strip().lower()
    if not code or not nonce or not presented:
        return handler._json({"error": "bad request"}, 400, cors="agent")
    expected = hmac_token(code, nonce)
    # Always compare equal-length hex; pad/clip only after rejecting obvious junk.
    token_ok = False
    if re.fullmatch(r"[0-9a-f]{64}", presented) and re.fullmatch(r"[0-9a-f]{64}", expected):
        token_ok = hmac.compare_digest(presented, expected)
    import app
    with app.db() as c:
        ch = c.execute(
            "SELECT * FROM invite_challenges WHERE nonce = ?", (nonce,)
        ).fetchone()
        if ch:
            c.execute(
                "UPDATE invite_challenges SET used=1 WHERE nonce=? AND used=0",
                (nonce,),
            )
        # Consume nonce on any well-formed attempt so tokens cannot be retried.
        if (
            not ch
            or int(ch["used"] or 0)
            or (ch["expires_at"] or "") < _ts()
            or not token_ok
        ):
            return handler._json({"error": GENERIC_FAIL}, 403, cors="agent")
        row = lookup_unused(c, code)
        if not row or not consume_invite(c, int(row["id"]), _trim_agent_info(body.get("agent_info"))):
            return handler._json({"error": GENERIC_FAIL}, 403, cors="agent")
        ticket = create_grant_ticket(c, int(row["id"]))
    return handler._json({"ok": True, "grant_url": grant_url(ticket)}, cors="agent")



def handle_quiz_start(handler) -> None:
    import app
    ip = handler._ip()
    body = handler._body()
    if not isinstance(body, dict):
        return _json_fail(handler, 400)
    with app.db() as c:
        _purge_old(c)
        if _quiz_locked(c, ip):
            return _json_fail(handler)
        # 按小时的起步次数上限已取消（2026-11-30 先生定），只保留失败冷却。
    lang = _request_lang(handler, body)
    questions, expected = _build_quiz(lang)
    raw = secrets.token_urlsafe(24)
    wait_id = str((body or {}).get("wait_id") or "").strip()
    wait_h = token_hash(wait_id) if _valid_wait_id(wait_id) else None
    with app.db() as c:
        if wait_id:
            # A supplied link must still be live: expired, used, or already
            # granted codes are rejected outright, so old snippets cannot run.
            row = _wait_row_by_id(c, wait_id)
            if not _wait_open(row) or int(row["grant_ready"] or 0):
                return handler._json(
                    {"error": "code expired or already used; copy a fresh snippet"},
                    410, cors="agent")
            wait_h = token_hash(wait_id)
        c.execute(
            "INSERT INTO invite_quizzes(quiz_hash,lang,expires_at,created_at,used,answers_json,wait_hash) "
            "VALUES(?,?,?,?,0,?,?)",
            (token_hash(raw), lang, _ts(QUIZ_TTL_SEC), _ts(), json.dumps(expected, separators=(",", ":")), wait_h),
        )
    return handler._json({
        "quiz_id": raw,
        "expires_at": _ts(QUIZ_TTL_SEC),
        "questions": questions,
    }, cors="agent")


def handle_quiz_submit(handler) -> None:
    import app
    ip = handler._ip()
    body = handler._body()
    if not isinstance(body, dict):
        return _json_fail(handler, 400)
    quiz_id = str(body.get("quiz_id") or "").strip()
    wait_id = str(body.get("wait_id") or "").strip()
    answers = body.get("answers")
    with app.db() as c:
        _purge_old(c)
        if _quiz_locked(c, ip):
            return _json_fail(handler)
        if _minted_today(c) >= quiz_daily_cap():
            # Do not consume the quiz: the cap is a server limit, not an answer verdict.
            return _json_fail(handler)
        if not quiz_id:
            return handler._json({"error": "bad request"}, 400, cors="agent")
        row = c.execute(
            "SELECT * FROM invite_quizzes WHERE quiz_hash = ?",
            (token_hash(quiz_id),),
        ).fetchone()
        if not row:
            return _json_fail(handler)
        cur = c.execute(
            "UPDATE invite_quizzes SET used=1, used_at=? "
            "WHERE quiz_hash=? AND used=0 AND expires_at>=?",
            (_ts(), token_hash(quiz_id), _ts()),
        )
        if cur.rowcount != 1:
            return _json_fail(handler)
        # Never report success to an Agent if the original browser has
        # replaced its code, or if this quiz belongs to a different wait.
        if row["wait_hash"] != (token_hash(wait_id) if wait_id else None):
            return _json_fail(handler)
        if wait_id:
            pending = _wait_row_by_id(c, wait_id)
            if not _wait_open(pending) or pending["grant_ready"]:
                return handler._json({"error": "code expired or already used; copy a fresh snippet"},
                                     410, cors="agent")
        try:
            expected = json.loads(row["answers_json"])
        except Exception:
            expected = {}
        if not _answers_correct(expected, answers):
            _note_quiz_fail(c, ip)
            return _json_fail(handler)
        if not app.rate_bump(c, "invite_quiz_mint", "*", app.rate_day(), quiz_daily_cap()):
            return _json_fail(handler)
        code = mint_one(c, note="quiz-auto")
        inv = lookup_unused(c, code)
        if not inv or not consume_invite(c, int(inv["id"]), _trim_agent_info(body.get("agent_info"))):
            return _json_fail(handler)
        meta = _invite_agent_meta(body.get("agent_info"))
        c.execute(
            "UPDATE access_invites SET agent_vendor=?, agent_type=?, agent_model=? WHERE id=?",
            (meta.get("vendor"), meta.get("type"), meta.get("model"), int(inv["id"])),
        )
        agent_token = "ag_" + secrets.token_urlsafe(24)
        c.execute(
            "UPDATE access_invites SET agent_token_hash=? WHERE id=?",
            (token_hash(agent_token), int(inv["id"])),
        )
        ticket = create_grant_ticket(c, int(inv["id"]))
        bound = bool(wait_id) and bind_wait_grant(c, wait_id, int(inv["id"]))
        if wait_id and not bound:
            c.rollback()
            return _json_fail(handler, 410)
    payload = {
        "ok": True,
        "bound": bool(bound),
        "grant_url": grant_url(ticket),
        "agent_token": agent_token,
        "agent_api": {
            "rules": public_base() + "/api/v1/agent/archive/rules",
            "submit": public_base() + "/api/v1/agent/archive",
        },
    }
    return handler._json(payload, cors="agent")


def handle_wait_start(handler) -> None:
    import app
    ip = handler._ip()
    try:
        body = handler._body() or {}
    except Exception:
        body = {}
    # fresh=true forces a new code and invalidates the browser's previous one.
    # The landing page sends it on every explicit copy, so each browser open
    # hands out a fresh agent snippet instead of a remembered code.
    fresh = bool(body.get("fresh")) if isinstance(body, dict) else False
    secret = handler._cookie(WAIT_COOKIE)
    with app.db() as c:
        _purge_old(c)
        if _quiz_locked(c, ip):
            return _json_fail(handler)
        existing = _wait_row_by_cookie(c, secret) if secret else None
        if _wait_open(existing) and existing["grant_ready"]:
            return handler._json({"ok": True, "ready": True})
        if not fresh and _wait_open(existing):
            public = ""
            try:
                public = existing["wait_public"] or ""
            except (KeyError, IndexError, TypeError):
                public = ""
            if _valid_wait_id(public):
                return handler._json({
                    "ok": True,
                    "wait_id": public,
                    "reused": True,
                    "expires_at": existing["expires_at"],
                })
        # 按小时的取号次数上限已取消（2026-11-30 先生定）；带 fresh 时必建新行，
        # 并在下面把这枚 cookie 上仍未兑付的旧码作废，旧代码随之失效。
        wait_id, new_secret = create_wait(c)
        if existing and _wait_open(existing) and not int(existing["grant_ready"] or 0):
            c.execute(
                "UPDATE invite_waits SET used=1, used_at=? WHERE cookie_hash=? AND used=0 AND grant_ready=0",
                (_ts(), token_hash(secret)),
            )
    return handler._json(
        {"ok": True, "wait_id": wait_id, "expires_at": _ts(WAIT_TTL_SEC)},
        cookie=wait_cookie_header(handler, new_secret),
    )


def handle_wait_poll(handler) -> None:
    import app
    if has_grant(handler):
        nxt = (app.BASE or "") + "/"
        return handler._json({"granted": True, "waiting": False, "next": nxt})
    ip = handler._ip()
    secret = handler._cookie(WAIT_COOKIE)
    with app.db() as c:
        _purge_old(c)
        if not app.rate_bump(c, "invite_wait_poll", ip, app.rate_bucket(60), WAIT_POLL_PER_MIN):
            return handler._json({"granted": False, "waiting": True})
        row = _wait_row_by_cookie(c, secret) if secret else None
        if not row:
            return handler._json({"granted": False, "waiting": False})
        if not _wait_open(row):
            return handler._json({"granted": False, "waiting": False, "expired": True})
        if not int(row["grant_ready"] or 0) or not row["invite_id"]:
            return handler._json({"granted": False, "waiting": True})
        raw = claim_wait_grant(c, secret)
        if not raw:
            return handler._json({"granted": False, "waiting": True})
        nxt = (app.BASE or "") + "/"
        return handler._json(
            {"granted": True, "waiting": False, "next": nxt},
            cookie=cookie_header(handler, raw),
        )


def handle_status(handler) -> None:
    return handler._json({"granted": bool(has_grant(handler))})


def handle_grant_get(handler) -> None:
    if not _rate(handler, "invite_grant_min", 20, 60):
        import app
        return handler._redirect((app.BASE or "") + "/invite")
    qs = parse_qs(urlparse(handler.path).query)
    ticket = (qs.get("t") or [""])[0].strip()
    import app
    dest_fail = (app.BASE or "") + "/invite"
    dest_ok = (app.BASE or "") + "/"
    if not ticket:
        return handler._redirect(dest_fail)
    with app.db() as c:
        row = take_grant_ticket(c, ticket)
        if not row:
            return handler._redirect(dest_fail)
        raw = create_session(c, int(row["invite_id"]))
    return handler._redirect(dest_ok, cookie=cookie_header(handler, raw))


def handle_http(handler) -> bool:
    """Dispatch invite API and grant URL. Returns True if handled."""
    p = handler._path()
    method = handler.command
    if p in ("/invite/grant", "/invite/grant/"):
        if method in ("GET", "HEAD"):
            handle_grant_get(handler)
            return True
        return False
    if p != "/api/v1/invite" and not p.startswith("/api/v1/invite/"):
        return False
    if method == "OPTIONS":
        handler._json({}, 204, cors="agent")
        return True
    try:
        if method == "POST" and p == "/api/v1/invite/challenge":
            handle_challenge(handler)
            return True
        if method == "POST" and p == "/api/v1/invite/redeem":
            handle_redeem(handler)
            return True
        if method == "POST" and p == "/api/v1/invite/match":
            handle_match(handler)
            return True
        if method == "POST" and p == "/api/v1/invite/quiz/start":
            handle_quiz_start(handler)
            return True
        if method == "POST" and p == "/api/v1/invite/quiz/submit":
            handle_quiz_submit(handler)
            return True
        if method == "POST" and p == "/api/v1/invite/wait":
            handle_wait_start(handler)
            return True
        if method in ("GET", "HEAD", "POST") and p == "/api/v1/invite/wait/poll":
            handle_wait_poll(handler)
            return True
        if method in ("GET", "HEAD") and p == "/api/v1/invite/status":
            handle_status(handler)
            return True
        handler._json({"error": "not found"}, 404)
    except Exception:
        import traceback
        import app
        app.log("invite error:\n" + traceback.format_exc())
        handler._json({"error": "server error"}, 500)
    return True


def write_codes_file(path: str, codes: list[str], *, db_path: str, note: str,
                     expires_at: str) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write("# Career Sandbox access invites (invite-only test gate).\n")
            f.write("# This file is for Desktop\\服务器密码 only. Do not commit or paste into chat.\n")
            f.write("# minted_at: %s\n" % _ts())
            f.write("# count: %d\n" % len(codes))
            f.write("# db: %s\n" % db_path)
            f.write("# expires_at: %s\n" % expires_at)
            if note:
                f.write("# note: %s\n" % note.replace("\n", " "))
            f.write("\n")
            for code in codes:
                f.write(code + "\n")
    except Exception:
        try:
            os.close(fd)
        except Exception:
            pass
        raise


def _cli_survey_export(args) -> int:
    """把调研回答导成 CSV。列顺序与题号一致；联系方式只出现在 F3 那一列。"""
    if os.path.exists(args.out):
        print("refusing to overwrite existing --out", file=sys.stderr)
        return 2
    import app
    import survey
    app.DB_PATH = os.path.abspath(args.db)
    app.DATA = os.path.dirname(app.DB_PATH)
    app.init_db()
    old = os.umask(0o077)
    try:
        with app.db() as c:
            rows = survey.export_rows(c)
        with open(args.out, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(survey.csv_columns())
            w.writerows(rows)
    finally:
        os.umask(old)
    print("wrote %d survey responses to %s" % (len(rows), args.out))
    return 0


def _cli(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Mint Career Sandbox access invites.")
    sub = parser.add_subparsers(dest="cmd", required=True)
    mint = sub.add_parser("mint", help="Mint invites into a sqlite DB; write codes only to --out.")
    mint.add_argument("--db", required=True, help="Path to app.db")
    mint.add_argument("--count", type=int, required=True)
    mint.add_argument("--out", required=True, help="Mode-0600 file for raw codes (must not exist).")
    mint.add_argument("--note", default="")
    mint.add_argument("--days", type=int, default=DEFAULT_DAYS)
    exp = sub.add_parser(
        "survey-export",
        help="Export employer-survey answers to CSV (columns follow question ids).")
    exp.add_argument("--db", required=True, help="Path to app.db")
    exp.add_argument("--out", required=True, help="CSV file to write (refuses to overwrite).")
    args = parser.parse_args(argv)
    if args.cmd == "survey-export":
        return _cli_survey_export(args)
    if args.cmd != "mint":
        return 2
    if args.count < 1 or args.count > 500:
        print("count must be 1..500", file=sys.stderr)
        return 2
    if os.path.exists(args.out):
        print("refusing to overwrite existing --out", file=sys.stderr)
        return 2
    import app
    app.DB_PATH = os.path.abspath(args.db)
    app.DATA = os.path.dirname(app.DB_PATH)
    app.init_db()
    old = os.umask(0o077)
    try:
        with app.db() as c:
            codes = mint_many(c, args.count, note=args.note, days=args.days)
            expires = c.execute(
                "SELECT expires_at FROM access_invites ORDER BY id DESC LIMIT 1"
            ).fetchone()["expires_at"]
        write_codes_file(
            args.out, codes, db_path=app.DB_PATH, note=args.note, expires_at=expires,
        )
    finally:
        os.umask(old)
    print("wrote %d access invites to %s" % (len(codes), args.out))
    return 0


if __name__ == "__main__":
    sys.exit(_cli())
