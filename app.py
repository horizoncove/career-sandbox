# -*- coding: utf-8 -*-
"""Career Sandbox — 线上 MVP 后端（Python 标准库，无第三方依赖）。

部署：/opt/career-sandbox/app.py，systemd/PM2 指向它，nginx 把 /career/ 反代过来。
存储：SQLite（data/app.db）。模型：任意 OpenAI 兼容接口（默认 DeepSeek）。
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import io
import zipfile
import zlib
import json
import os
import re
import secrets
import signal
import smtplib
import socket
import sqlite3
import sys
import threading
import time
import traceback
import urllib.error
import urllib.request
from email.message import EmailMessage
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import access_invites
import agent_identity
import custom_exams
import evaluations
import standard_jobs
import exam_protocol
import feedback
import i18n
import jobs_samples
import portfolio
import practice
import seeker_flow
import survey
import ui
import workflows

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
DB_PATH = os.path.join(DATA, "app.db")
BASE = os.environ.get("CS_BASE", "/career").rstrip("/")  # nginx 前缀，可为空
ui.BASE = BASE
PORT = int(os.environ.get("CS_PORT", "3219"))
HOST = os.environ.get("CS_HOST", "127.0.0.1")
SESSION_DAYS = 30

# Optional mail for login codes. If unset, request-code still stores a hash but does not send.
SMTP_HOST = os.environ.get("SMTP_HOST", "")
try:
    SMTP_PORT = int(os.environ.get("SMTP_PORT") or "587")
except ValueError:
    SMTP_PORT = 587
SMTP_USER = os.environ.get("SMTP_USER", "")
SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "")
SMTP_FROM = os.environ.get("SMTP_FROM", "") or os.environ.get("MAIL_FROM", "")
SMTP_STARTTLS = (os.environ.get("SMTP_STARTTLS") or "1").strip().lower() not in ("0", "false", "no")

# ---------------------------------------------------------------- env / LLM
def load_env() -> None:
    p = os.path.join(HERE, ".env")
    if not os.path.exists(p):
        return
    for line in open(p, encoding="utf-8"):
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip())


load_env()
LLM_URL = os.environ.get("CS_LLM_URL", "https://api.deepseek.com/chat/completions")
LLM_KEY = os.environ.get("CS_LLM_KEY", "")
LLM_MODEL = os.environ.get("CS_LLM_MODEL", "deepseek-chat")
PUBLIC_ORIGIN = os.environ.get("CS_ORIGIN", "https://zhidaoflow.cn").rstrip("/")
ADMIN_TOKEN = os.environ.get("CS_ADMIN_TOKEN", "")
GOOGLE_ID = os.environ.get("GOOGLE_CLIENT_ID", "")
GOOGLE_SECRET = os.environ.get("GOOGLE_CLIENT_SECRET", "")
APPLE_ID = os.environ.get("APPLE_CLIENT_ID", "")
APPLE_SECRET = os.environ.get("APPLE_CLIENT_SECRET", "")
LINKEDIN_ID = os.environ.get("LINKEDIN_CLIENT_ID", "")
LINKEDIN_SECRET = os.environ.get("LINKEDIN_CLIENT_SECRET", "")
WECHAT_ID = os.environ.get("WECHAT_APP_ID", "")
WECHAT_SECRET = os.environ.get("WECHAT_APP_SECRET", "")
OAUTH_COLS = ("google_sub", "apple_sub", "linkedin_sub", "wechat_openid", "wechat_unionid")
STRIPE_KEY = os.environ.get("STRIPE_SECRET_KEY", "")
STRIPE_WEBHOOK = os.environ.get("STRIPE_WEBHOOK_SECRET", "")
STRIPE_PLANS = {
    "pack": {"credits": 60, "price": os.environ.get("STRIPE_PRICE_PACK", ""), "label": "60 credits"},
    "pass": {"credits": 400, "price": os.environ.get("STRIPE_PRICE_PASS", ""), "label": "season pass"},
}


def log(*a) -> None:
    print(time.strftime("%Y-%m-%d %H:%M:%S"), *a, flush=True)


def llm(system: str, user: str, max_tokens: int = 1200, temperature: float = 0.4) -> str:
    """调用 OpenAI 兼容接口；没配 key 抛 LLMOff。"""
    if not LLM_KEY:
        raise LLMOff("no key")
    payload = json.dumps({
        "model": LLM_MODEL,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "messages": [{"role": "system", "content": system},
                     {"role": "user", "content": user}],
    }).encode()
    req = urllib.request.Request(LLM_URL, data=payload, method="POST", headers={
        "Content-Type": "application/json",
        "Authorization": "Bearer " + LLM_KEY,
    })
    with urllib.request.urlopen(req, timeout=110) as r:
        data = json.loads(r.read().decode())
    return (data["choices"][0]["message"]["content"] or "").strip()


class LLMOff(Exception):
    pass


# ---------------------------------------------------------------- rate limit
_RATE: dict[str, list[float]] = {}


def rate_ok(ip: str, limit: int = 40, window: int = 60) -> bool:
    """粗粒度：单 IP 每分钟 limit 次 POST。"""
    now_ts = time.time()
    arr = [t for t in _RATE.get(ip, []) if now_ts - t < window]
    if len(arr) >= limit:
        _RATE[ip] = arr
        return False
    arr.append(now_ts)
    _RATE[ip] = arr
    return True


def llm_json(system: str, user: str, max_tokens: int = 1200) -> dict:
    """要 JSON；容忍模型加 ```json 围栏。"""
    raw = llm(system + "\n只输出一个 JSON 对象，不要解释、不要 markdown 代码围栏。", user, max_tokens)
    raw = re.sub(r"^```(?:json)?|```$", "", raw.strip(), flags=re.M).strip()
    i, j = raw.find("{"), raw.rfind("}")
    if i < 0 or j <= i:
        raise ValueError("model did not return JSON")
    return json.loads(raw[i:j + 1])


# ---------------------------------------------------------------- DB
SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  email TEXT UNIQUE NOT NULL,
  pw TEXT NOT NULL,
  name TEXT, university TEXT,
  credits INTEGER NOT NULL DEFAULT 20,
  plan TEXT NOT NULL DEFAULT 'FREE',
  plan_exp TEXT,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions(
  token TEXT PRIMARY KEY, user_id INTEGER NOT NULL, expires TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS profiles(
  user_id INTEGER PRIMARY KEY,
  base_resume TEXT, target_role TEXT,
  weakness TEXT DEFAULT '[]', highlights TEXT DEFAULT '[]',
  byoa_url TEXT, byoa_model TEXT, byoa_key TEXT,
  updated_at TEXT
);
CREATE TABLE IF NOT EXISTS jobs(
  id TEXT PRIMARY KEY, user_id INTEGER, title TEXT, company TEXT,
  jd TEXT, url TEXT, created_at TEXT
);
CREATE TABLE IF NOT EXISTS runs(
  id TEXT PRIMARY KEY, user_id INTEGER, mode TEXT,
  job_title TEXT, job_company TEXT, jd TEXT,
  state TEXT DEFAULT '{}', result TEXT DEFAULT '{}',
  created_at TEXT, updated_at TEXT
);
CREATE TABLE IF NOT EXISTS ledger(
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, delta INTEGER,
  reason TEXT, created_at TEXT
);
CREATE TABLE IF NOT EXISTS codes(
  code TEXT PRIMARY KEY, credits INTEGER NOT NULL, note TEXT,
  used_by INTEGER, used_at TEXT, created_at TEXT
);
CREATE TABLE IF NOT EXISTS events(
  id TEXT PRIMARY KEY, kind TEXT, user_id INTEGER, amount INTEGER, created_at TEXT
);
CREATE TABLE IF NOT EXISTS anon(
  ip TEXT NOT NULL, day TEXT NOT NULL, PRIMARY KEY(ip, day)
);
CREATE INDEX IF NOT EXISTS idx_runs_user ON runs(user_id);
"""


# 请求内打开的连接登记在这，响应前提交、请求结束时关闭。
# 保证「客户端看到 200 时数据已落盘」，同时不泄漏文件描述符。
_TXC = threading.local()


def db() -> sqlite3.Connection:
    os.makedirs(DATA, exist_ok=True)
    c = sqlite3.connect(DB_PATH, timeout=15)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL")
    if getattr(_TXC, "in_request", False):
        conns = getattr(_TXC, "conns", None)
        if conns is None:
            conns = _TXC.conns = []
        conns.append(c)
    return c


def commit_pending() -> None:
    """提交本请求内所有连接；在写响应之前调用。"""
    for c in getattr(_TXC, "conns", None) or ():
        try:
            c.commit()
        except sqlite3.Error:
            pass


def close_pending() -> None:
    """请求结束：提交并关闭本请求打开的连接，避免文件描述符泄漏。"""
    conns = getattr(_TXC, "conns", None) or []
    _TXC.conns = []
    for c in conns:
        try:
            c.commit()
        except sqlite3.Error:
            pass
        try:
            c.close()
        except sqlite3.Error:
            pass


def init_db() -> None:
    with db() as c:
        c.executescript(SCHEMA)
        cols = [r["name"] for r in c.execute("PRAGMA table_info(users)")]
        for col in OAUTH_COLS:
            if col not in cols:
                c.execute("ALTER TABLE users ADD COLUMN %s TEXT" % col)
        c.execute("CREATE TABLE IF NOT EXISTS oauth_states("
                  "state TEXT PRIMARY KEY, provider TEXT NOT NULL, created_at TEXT NOT NULL)")
        cols = [r["name"] for r in c.execute("PRAGMA table_info(users)")]
        if "is_preview" not in cols:
            c.execute("ALTER TABLE users ADD COLUMN is_preview INTEGER NOT NULL DEFAULT 0")
        cols = [r["name"] for r in c.execute("PRAGMA table_info(users)")]
        if "is_admin" not in cols:
            c.execute("ALTER TABLE users ADD COLUMN is_admin INTEGER NOT NULL DEFAULT 0")
        c.executescript("""
CREATE TABLE IF NOT EXISTS preview_devices(
  token_hash TEXT PRIMARY KEY,
  user_id INTEGER NOT NULL,
  created_at TEXT NOT NULL,
  last_seen TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS login_codes(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  email TEXT NOT NULL,
  code_hash TEXT NOT NULL,
  expires TEXT NOT NULL,
  used INTEGER NOT NULL DEFAULT 0,
  ip TEXT,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS auth_limits(
  kind TEXT NOT NULL,
  key TEXT NOT NULL,
  window TEXT NOT NULL,
  n INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY(kind, key, window)
);
CREATE INDEX IF NOT EXISTS idx_login_codes_email ON login_codes(email, created_at);
CREATE TABLE IF NOT EXISTS agent_tokens(
  token_hash TEXT PRIMARY KEY,
  run_id TEXT NOT NULL,
  user_id INTEGER NOT NULL,
  expires TEXT NOT NULL,
  revoked INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_agent_tokens_run ON agent_tokens(run_id);
""")
        exam_protocol.init_schema(c)
        access_invites.init_schema(c)
        evaluations.init_schema(c)
        seeker_flow.init_schema(c)
        custom_exams.init_schema(c)
        feedback.init_schema(c)
        survey.init_schema(c)
        portfolio.init_schema(c)
        practice.init_schema(c)
        workflows.init_schema(c)
        agent_identity.init_schema(c)
        # Startup cleanup: used or expired agent links must not survive a restart.
        access_invites.purge_links(c)
        custom_exams.purge_expired(c)


def now() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


def oauth_enabled() -> dict:
    return {
        "google": bool(GOOGLE_ID and GOOGLE_SECRET),
        "apple": bool(APPLE_ID and APPLE_SECRET),
        "linkedin": bool(LINKEDIN_ID and LINKEDIN_SECRET),
        "wechat": bool(WECHAT_ID and WECHAT_SECRET),
    }


def jwt_payload(token: str) -> dict:
    parts = token.split(".")
    if len(parts) != 3:
        raise ValueError("not a jwt")
    raw = parts[1] + "=" * (-len(parts[1]) % 4)
    return json.loads(base64.urlsafe_b64decode(raw))


def http_form(url: str, data: dict, timeout: int = 30) -> dict:
    req = urllib.request.Request(
        url, data=urllib.parse.urlencode(data).encode(),
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def http_get(url: str, headers: dict | None = None, timeout: int = 30) -> dict:
    req = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def oauth_put_state(provider: str) -> str:
    state = secrets.token_urlsafe(16)
    with db() as c:
        c.execute("DELETE FROM oauth_states WHERE created_at < ?",
                  (time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() - 600)),))
        c.execute("INSERT INTO oauth_states(state,provider,created_at) VALUES(?,?,?)",
                  (state, provider, now()))
    return state


def oauth_take_state(state: str, provider: str) -> bool:
    if not state:
        return False
    with db() as c:
        row = c.execute("SELECT * FROM oauth_states WHERE state = ?", (state,)).fetchone()
        c.execute("DELETE FROM oauth_states WHERE state = ?", (state,))
    if not row or row["provider"] != provider:
        return False
    try:
        created = time.mktime(time.strptime(row["created_at"], "%Y-%m-%d %H:%M:%S"))
    except Exception:
        return False
    return (time.time() - created) <= 600


def upsert_oauth_user(c, *, col: str, sub: str, email: str = "", name: str = "",
                      extra: dict | None = None, reason: str = "signup bonus") -> int:
    if col not in OAUTH_COLS:
        raise ValueError("bad oauth column")
    if not sub:
        raise ValueError("missing subject")
    email = (email or "").strip().lower()
    if not email:
        prefix = {"google_sub": "g", "apple_sub": "a", "linkedin_sub": "in",
                  "wechat_openid": "wx"}[col]
        email = "%s_%s@oauth.invalid" % (prefix, hashlib.sha256(sub.encode()).hexdigest()[:20])
    row = c.execute("SELECT * FROM users WHERE %s = ?" % col, (sub,)).fetchone()
    if not row and extra:
        for ecol, ev in extra.items():
            if ecol in OAUTH_COLS and ev:
                row = c.execute("SELECT * FROM users WHERE %s = ?" % ecol, (ev,)).fetchone()
                if row:
                    break
    if not row and email and not email.endswith("@oauth.invalid"):
        row = c.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    if row:
        c.execute("UPDATE users SET %s = ? WHERE id = ?" % col, (sub, row["id"]))
        if name and not (row["name"] or "").strip():
            c.execute("UPDATE users SET name = ? WHERE id = ?", (name, row["id"]))
        if extra:
            for ecol, ev in extra.items():
                if ecol in OAUTH_COLS and ev:
                    c.execute("UPDATE users SET %s = ? WHERE id = ?" % ecol, (ev, row["id"]))
        return int(row["id"])
    c.execute(
        "INSERT INTO users(email,pw,name,%s,created_at) VALUES(?,?,?,?,?)" % col,
        (email, hash_pw(secrets.token_hex(16)), name or None, sub, now()),
    )
    uid = int(c.execute("SELECT id FROM users WHERE %s = ?" % col, (sub,)).fetchone()["id"])
    if extra:
        for ecol, ev in extra.items():
            if ecol in OAUTH_COLS and ev:
                c.execute("UPDATE users SET %s = ? WHERE id = ?" % ecol, (ev, uid))
    c.execute("INSERT OR IGNORE INTO profiles(user_id,updated_at) VALUES(?,?)", (uid, now()))
    c.execute("INSERT INTO ledger(user_id,delta,reason,created_at) VALUES(?,?,?,?)",
              (uid, 20, reason, now()))
    return uid


# ---------------------------------------------------------------- helpers
def hash_pw(pw: str) -> str:
    salt = secrets.token_hex(16)
    h = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt.encode(), 200_000).hex()
    return f"pbkdf2${salt}${h}"


def check_pw(pw: str, stored: str) -> bool:
    try:
        _, salt, h = stored.split("$", 2)
    except ValueError:
        return False
    got = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt.encode(), 200_000).hex()
    return hmac.compare_digest(got, h)


def hash_token(tok: str) -> str:
    return hashlib.sha256((tok or "").encode()).hexdigest()


def normalize_email(raw: str) -> str:
    return (raw or "").strip().lower()


def is_reserved_email(email: str) -> bool:
    return email.endswith("@preview.invalid") or email.endswith("@oauth.invalid")


def is_personal_email(email: str) -> bool:
    if "@" not in email or email.startswith("@") or email.endswith("@"):
        return False
    local, _, domain = email.partition("@")
    if not local or "." not in domain or " " in email or is_reserved_email(email):
        return False
    return True


def mail_enabled() -> bool:
    return bool(SMTP_HOST and SMTP_FROM)


def send_login_code(email: str, code: str) -> None:
    msg = EmailMessage()
    msg["From"] = SMTP_FROM
    msg["To"] = email
    msg["Subject"] = "Career Sandbox login code"
    msg.set_content("Your login code is %s\nIt expires in 10 minutes." % code)
    with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=15) as s:
        if SMTP_STARTTLS:
            s.starttls()
        if SMTP_USER:
            s.login(SMTP_USER, SMTP_PASSWORD)
        s.send_message(msg)


def rate_bump(c, kind: str, key: str, window: str, limit: int) -> bool:
    c.execute(
        "INSERT INTO auth_limits(kind,key,window,n) VALUES(?,?,?,1) "
        "ON CONFLICT(kind,key,window) DO UPDATE SET n = n + 1",
        (kind, key, window),
    )
    n = c.execute("SELECT n FROM auth_limits WHERE kind=? AND key=? AND window=?",
                  (kind, key, window)).fetchone()["n"]
    return int(n) <= limit


def rate_day() -> str:
    return time.strftime("%Y-%m-%d")


def rate_bucket(seconds: int = 900) -> str:
    return str(int(time.time() // seconds) * seconds)


ENC_SECRET = os.environ.get("CS_SECRET", "") or "dev-only-secret-change-me"


def enc_key(plain: str) -> str:
    """XOR+HMAC 足够遮挡明文（不是保险箱）；服务端只做转发，不回传。"""
    if not plain:
        return ""
    k = hashlib.sha256(ENC_SECRET.encode()).digest()
    raw = plain.encode()
    out = bytes(b ^ k[i % len(k)] for i, b in enumerate(raw))
    return out.hex()


def dec_key(blob: str) -> str:
    if not blob:
        return ""
    try:
        raw = bytes.fromhex(blob)
    except ValueError:
        return ""
    k = hashlib.sha256(ENC_SECRET.encode()).digest()
    return bytes(b ^ k[i % len(k)] for i, b in enumerate(raw)).decode(errors="ignore")


def give_credits(c, uid: int, amount: int, reason: str) -> None:
    c.execute("UPDATE users SET credits = credits + ? WHERE id = ?", (amount, uid))
    c.execute("INSERT INTO ledger(user_id,delta,reason,created_at) VALUES(?,?,?,?)",
              (uid, amount, reason, now()))


def stripe_sig_ok(payload: bytes, header: str, secret: str) -> bool:
    """手写 Stripe 签名校验：t + v1 = HMAC-SHA256(t.payload)，容忍 5 分钟。"""
    if not secret or not header:
        return False
    parts = dict(p.split("=", 1) for p in header.split(",") if "=" in p)
    try:
        ts = int(parts.get("t", "0"))
        v1 = parts.get("v1", "")
    except ValueError:
        return False
    if abs(time.time() - ts) > 300:
        return False
    mac = hmac.new(secret.encode(), f"{ts}.".encode() + payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(mac, v1)


def _user_flag(me, name: str) -> bool:
    if not me:
        return False
    try:
        keys = me.keys()
    except Exception:
        keys = None
    if keys is not None and name not in keys:
        return False
    try:
        return bool(me[name])
    except (KeyError, IndexError, TypeError):
        return False


def is_admin_user(me) -> bool:
    """True only when the row has a truthy is_admin column."""
    return _user_flag(me, "is_admin")


def is_unlimited_user(me) -> bool:
    """Admins and passwordless preview users are not charged credits."""
    return _user_flag(me, "is_admin") or _user_flag(me, "is_preview")


def take_credits(c: sqlite3.Connection, uid: int, amount: int, reason: str) -> bool:
    row = c.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
    if row and is_unlimited_user(row):
        c.execute("INSERT INTO ledger(user_id,delta,reason,created_at) VALUES(?,?,?,?)",
                  (uid, 0, "unlimited:" + reason, now()))
        return True
    cur = c.execute("UPDATE users SET credits = credits - ? WHERE id = ? AND credits >= ?",
                    (amount, uid, amount))
    if cur.rowcount == 0:
        return False
    c.execute("INSERT INTO ledger(user_id,delta,reason,created_at) VALUES(?,?,?,?)",
              (uid, -amount, reason, now()))
    return True


# ---------------------------------------------------------------- 简历文件解析
def _docx_text(raw: bytes) -> str:
    """docx 就是 zip + xml，标准库直接读。"""
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names = [n for n in z.namelist() if n.startswith("word/document")]
        if not names:
            raise ValueError("not a docx")
        xml = z.read(names[0]).decode("utf-8", "ignore")
    xml = re.sub(r"</w:p>", "\n", xml)
    xml = re.sub(r"<w:tab[^>]*/>", "\t", xml)
    xml = re.sub(r"<w:br[^>]*/>", "\n", xml)
    text = re.sub(r"<[^>]+>", "", xml)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _pdf_text(raw: bytes) -> str:
    """尽力而为：解压内容流，抽 Tj / TJ 里的字符串。扫不出文字就报错让用户粘贴。"""
    out = []
    for m in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", raw, re.S):
        chunk = m.group(1)
        try:
            data = zlib.decompress(chunk)
        except Exception:
            data = chunk
        if b"Tj" not in data and b"TJ" not in data:
            continue
        for seg in re.finditer(rb"\((?:\\.|[^\\()])*\)\s*Tj|\[(?:[^\]]*)\]\s*TJ", data):
            blob = seg.group(0)
            parts = []
            for pm in re.finditer(rb"\((?:\\.|[^\\()])*\)", blob):
                t = pm.group(0)[1:-1]
                t = re.sub(rb"\\([()\\])", rb"\1", t)
                parts.append(t.decode("latin-1", "ignore"))
            if parts:
                out.append("".join(parts))
            out.append("\n")
    text = " ".join(x.strip() for x in out if x.strip())
    if len(text) < 40:
        raise ValueError("no extractable text (scanned pdf?)")
    return text


def extract_resume(name: str, raw: bytes) -> tuple[str, str]:
    low = (name or "").lower()
    if low.endswith(".docx"):
        return _docx_text(raw), "docx"
    if low.endswith(".pdf"):
        return _pdf_text(raw), "pdf"
    for enc in ("utf-8", "gbk", "utf-16"):
        try:
            return raw.decode(enc), "text"
        except Exception:
            continue
    raise ValueError("unsupported file")


# ---------------------------------------------------------------- samples（无 key 时的兜底）
SAMPLE_SCAN = {
    "score": 74,
    "verdict": "Four things stand between you and this role. None of them are about talent.",
    "gaps": [
        {"gap": "**Impact without a number** — you say built, ran, wrote, never by how much or against what control.", "weight": "high"},
        {"gap": "**No experiment** — no hypothesis, no hold-out group, no guardrail metric named.", "weight": "high"},
        {"gap": "**SQL and funnel work** are required by the posting and absent from your lines.", "weight": "mid"},
        {"gap": "**The rejected option is never named**, so the trade-off reads as luck.", "weight": "mid"},
    ],
}
SAMPLE_SNIPER = dict(SAMPLE_SCAN)
SAMPLE_SNIPER.update({
    "rewrites": [{
        "before": "Helped build a student event app and worked with teammates on user feedback and marketing posts.",
        "after": "**Led** onboarding work on a campus event app with teammates: interviews located the drop at "
                 "category selection, **shipped** smart defaults, **tested** push timing against a held-out control — "
                 "retention [+X%], with an opt-out guardrail [+X pp].",
    }],
    "keywords": {"missing": ["A/B testing", "activation", "SQL"]},
})
SAMPLE_TASK = {
    "title": "Merchant onboarding drop-off: short memo",
    "brief": "Merchant activation drops during document verification. Structure likely causes, propose a lightweight "
             "pre-check flow, and name the metric that would show it worked.",
    "deliverable": "A short memo: where it breaks, the flow to ship, how you would know it worked.",
    "minutes": 15,
}
SAMPLE_EVAL = {
    "total": 84, "usability": 86, "orchestration": 81, "grade": "A",
    "comment": "Clear decomposition and a shippable flow. The weak point is measurement: two of three metrics have no owner.",
}


# ---------------------------------------------------------------- prompts
P_SCAN = ("You are a hiring manager for the role in the job description. Compare the resume against it. "
          "Return JSON: {\"score\":0-100,\"verdict\":\"one sentence\","
          "\"gaps\":[{\"gap\":\"specific, names what the posting wants and what the resume fails to show\","
          "\"weight\":\"high|mid\"}]} with exactly 4 gaps. Never invent facts about the candidate; quote their own wording.")

P_SNIPER = ("You are a hiring manager evaluating the candidate's existing resume against the job, then improving it. "
            "Return JSON: {\"score\":0-100,\"verdict\":\"one sentence on the current resume\","
            "\"gaps\":[{\"gap\":\"what the posting wants and the resume fails to show\",\"weight\":\"high|mid\"}],"
            "\"rewrites\":[{\"before\":\"original bullet, quoted\",\"after\":\"actionable STAR revision of that bullet; keep every fact; use **bold** for the verbs\"}],"
            "\"keywords\":{\"missing\":[\"jd keywords the resume never evidences\"]}}. "
            "Never invent numbers, employers, titles, or other facts. If a metric is missing, write a bracketed placeholder like [+X%]. "
            "Exactly 3 rewrites, each tied to an existing bullet.")

P_MOCK_START = ("You are a demanding hiring manager querying the candidate's Personal Agent, not interviewing the human. "
                "Ask the first question, one question only, max 40 words, aimed at the weakest evidence in the archive. "
                "Ask something the Personal Agent should be able to answer from the resume and highlights. "
                "Do not invent metrics, employers, or facts in the question. No greeting, no praise.")

P_MOCK_ANSWER = ("You are the candidate's Personal Agent answering a query from an employer or the employer's agent. "
                 "You are not the candidate and must not speak in the first person as if you were sitting in the interview. "
                 "Use an evidence style: third person, or phrases such as '根据档案…' / 'According to the archive…'. "
                 "Use only the saved resume, highlight stories, job description, known weakness tags, and the transcript so far. "
                 "Ground every claim in that evidence. Never invent numbers, employers, titles, or other facts. "
                 "If a fact or number is not in the evidence, say so plainly and do not invent it. "
                 "Match the language of the last question. One short paragraph of answer, then a final line "
                 "exactly in the form SOURCE: <short citation of the resume passage or highlight, or none>. "
                 "No greeting, no preamble.")

P_MOCK_NEXT = ("You are the same hiring manager querying the Personal Agent. Ask ONE follow-up that attacks the weakest "
               "point of the agent's last answer (usually an uncited or ungrounded claim, a missing trade-off, or a gap "
               "in the archive). Max 35 words. Do not invent metrics. No praise, no summary.")

P_MOCK_FINISH = ("You are the hiring manager writing a debrief of the candidate's Personal Agent, not of a human interview. "
                 "Score evidence quality: groundedness, citation, gaps, any invented facts, and how completely the agent "
                 "represented the archive. Return JSON: {\"score\":0-100,"
                 "\"report\":{\"verdict\":\"one paragraph on the agent's evidence quality\","
                 "\"highs\":[\"grounded or well-cited points\"],"
                 "\"fatal\":[\"gaps, inventions, or uncited claims\"],"
                 "\"sample\":\"a stronger, evidence-grounded version of the agent's weakest answer, still not in the candidate's first person\"},"
                 "\"weakness\":[\"2-4 short tags, each <=6 words\"]}")

MOCK_MAX_Q = 6
MOCK_FALLBACK_Q = "What number would have told you that decision was wrong?"


def mock_fallback_answer(question: str) -> str:
    """Honest archive-gap fallback in the Personal Agent's voice; no invented metrics."""
    q = question or ""
    if re.search(r"[\uac00-\ud7a3]", q):
        return ("저장된 이력서와 하이라이트에는 이 질문이 요구하는 수치나 사실이 없습니다. "
                "기록에 없는 내용은 지어내지 않습니다.\nSOURCE: none")
    if re.search(r"[\u3040-\u30ff]", q):
        return ("保存された履歴書とハイライトには、この質問が求める数字や事実はありません。"
                "アーカイブにないことは作りません。\nSOURCE: none")
    if re.search(r"[\u4e00-\u9fff]", q):
        return ("根据档案，已保存的简历和亮点里没有这个问题所需的数字或事实。"
                "档案未记载的内容，不能编造。\nSOURCE: none")
    return ("According to the archive, the saved resume and highlights do not contain the figure or fact "
            "this question asks for. Your agent will not invent what is not on file.\nSOURCE: none")


def profile_highlights(pr) -> str:
    if not pr or not pr["highlights"]:
        return ""
    try:
        hs = json.loads(pr["highlights"])
    except Exception:
        return ""
    lines = []
    for h in hs or []:
        if isinstance(h, dict):
            title = str(h.get("title") or "").strip()
            score = h.get("score")
            if title and score is not None:
                lines.append("%s (score %s)" % (title, score))
            elif title:
                lines.append(title)
        elif str(h).strip():
            lines.append(str(h).strip())
    return "; ".join(lines)


def split_agent_source(text: str) -> tuple[str, str]:
    raw = (text or "").strip()
    m = re.search(r"(?im)^(?:SOURCE|依据|依據|出典|출처)\s*[:：]\s*(.*)$", raw)
    if not m:
        m = re.search(r"(?i)(?:SOURCE|依据|依據|出典|출처)\s*[:：]\s*(.*)\s*$", raw)
    if not m:
        return raw, ""
    answer = raw[:m.start()].strip()
    source = (m.group(1) or "").strip().strip("\"'")
    if source.lower() in {"none", "n/a", "na", "-", "无", "なし", "없음", "none."}:
        source = ""
    return answer or raw, source


def call_byoa(pr, system: str, user: str, max_tokens: int = 400) -> str:
    """Call the user's own OpenAI-compatible endpoint. Never log or return the raw key."""
    key = dec_key(pr["byoa_key"])
    if not pr["byoa_url"] or not key:
        raise ValueError("byoa not configured")
    payload = json.dumps({
        "model": pr["byoa_model"] or "gpt-4o-mini", "temperature": 0.4, "max_tokens": max_tokens,
        "messages": [{"role": "system", "content": system},
                     {"role": "user", "content": user}],
    }).encode()
    req = urllib.request.Request(pr["byoa_url"], data=payload, method="POST",
                                 headers={"Content-Type": "application/json",
                                          "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=90) as r:
        data = json.loads(r.read().decode())
    return (data["choices"][0]["message"]["content"] or "").strip()


def byoa_configured(pr) -> bool:
    return bool(pr and pr["byoa_url"] and pr["byoa_key"])


def run_personal_agent(pr, system: str, user: str, max_tokens: int = 900) -> tuple[str, str]:
    """Answer as the user's Personal Agent. BYOA only when configured; do not fall back on failure."""
    if byoa_configured(pr):
        text = call_byoa(pr, system, user, max_tokens)
        if not (text or "").strip():
            raise ValueError("empty agent answer")
        return text.strip(), "byoa"
    text = llm(system, user, max_tokens)
    if not (text or "").strip():
        raise ValueError("empty agent answer")
    return text.strip(), "server"


def sandbox_agent_payload(st, pr, extra: str = "") -> str:
    task = st.get("task") or {}
    resume = ((pr["base_resume"] if pr else "") or "").strip() if pr else ""
    parts = [
        "JOB:\n%s" % (st.get("jd") or "")[:5000],
        "TASK:\n%s" % json.dumps(task, ensure_ascii=False)[:2000],
        "RESUME:\n%s" % (resume[:4000] or "(not provided)"),
        "HIGHLIGHTS:\n%s" % (profile_highlights(pr) or "(none)"),
    ]
    if extra:
        parts.append("ADDITIONAL DIRECTION:\n%s" % extra[:4000])
    parts.append("Produce the deliverable now.")
    return "\n\n".join(parts)

P_TASK = ("You are a hiring manager assigning a short work-completeness test for this role, "
          "to be completed by the candidate's Personal Agent. Return JSON: "
          "{\"title\":\"short title\",\"brief\":\"business context and what to finish, 2 sentences\","
          "\"deliverable\":\"exactly what to hand back, concise\",\"minutes\":10-15}. "
          "A short, realistic task. Do not invent facts about the candidate.")

P_EVAL = ("You are scoring a short work-completeness test completed by the candidate's Personal Agent, "
          "not a human interview and not a measure of how a person prompted a model. Return JSON: "
          "{\"total\":0-100,\"usability\":0-100,\"orchestration\":0-100,\"grade\":\"S|A|B|C\","
          "\"comment\":\"one sentence: what was completed, what is missing\"}. "
          "usability (60%) is how complete and usable the deliverable is against the brief. "
          "orchestration (40%) is how fully the agent executed the brief (constraints, structure, gaps named). "
          "Do not reward invented facts.")

P_SANDBOX_COMPLETE = ("You are the candidate's Personal Agent completing a short work-completeness test. "
                      "You are not the candidate sitting in an interview. Produce only the requested deliverable. "
                      "Be concrete and complete. If an archive is provided, you may use it, but never invent numbers, "
                      "employers, titles, or other facts. If something required is not in the brief or archive, say so plainly. "
                      "Match the language of the brief.")


# ---------------------------------------------------------------- agent exam protocol
AGENT_TOKEN_PREFIX = "cs_ag_"
AGENT_TOKEN_TTL = 2 * 3600
AGENT_MIN_ANSWER_MOCK = 20
AGENT_MIN_ANSWER_SANDBOX = 80
AGENT_BEARER_PATHS = ("/api/agent/next", "/api/agent/reply")


def test_jobs_public() -> list[dict]:
    out = []
    for job in jobs_samples.TEST_JOBS:
        out.append({k: job[k] for k in ("id", "title", "company", "location", "source_url", "jd")})
    return out


def run_resume_text(pr, st=None) -> str:
    if st and (st.get("archive_resume") or "").strip():
        return (st.get("archive_resume") or "").strip()
    if pr:
        return ((pr["base_resume"] if pr else "") or "").strip()
    return ""



def hash_agent_token(raw: str) -> str:
    return hashlib.sha256((raw or "").encode("utf-8")).hexdigest()


def mint_agent_token() -> str:
    return AGENT_TOKEN_PREFIX + secrets.token_urlsafe(32)


def agent_expiry(ttl: int = AGENT_TOKEN_TTL) -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() + ttl))


def issue_agent_token(c: sqlite3.Connection, run_id: str, user_id: int) -> tuple[str, str]:
    raw = mint_agent_token()
    exp = agent_expiry()
    c.execute(
        "INSERT INTO agent_tokens(token_hash,run_id,user_id,expires,revoked,created_at) "
        "VALUES(?,?,?,?,0,?)",
        (hash_agent_token(raw), run_id, user_id, exp, now()),
    )
    return raw, exp


def revoke_tokens_for_run(c: sqlite3.Connection, run_id: str) -> None:
    if not run_id:
        return
    c.execute("UPDATE agent_tokens SET revoked=1 WHERE run_id=? AND revoked=0", (run_id,))


def lookup_agent_token(c: sqlite3.Connection, raw: str):
    """Return the token row if it is valid; otherwise (None, 401-reason). Never logs the raw token."""
    tok = (raw or "").strip()
    if not tok.startswith(AGENT_TOKEN_PREFIX):
        return None, "unauthorized"
    row = c.execute(
        "SELECT * FROM agent_tokens WHERE token_hash=?", (hash_agent_token(tok),)
    ).fetchone()
    if not row:
        return None, "unauthorized"
    if int(row["revoked"] or 0):
        return None, "unauthorized"
    if (row["expires"] or "") <= now():
        return None, "unauthorized"
    return row, None


def agent_rate_ok(token_hash: str, limit: int = 60, window: int = 60) -> bool:
    return rate_ok("ag:" + token_hash, limit, window)


def _parse_ts(ts: str) -> float:
    try:
        return time.mktime(time.strptime(ts, "%Y-%m-%d %H:%M:%S"))
    except Exception:
        return 0.0


def load_run_state(row) -> dict:
    try:
        st = json.loads(row["state"] or "{}")
    except Exception:
        st = {}
    return st if isinstance(st, dict) else {}


def load_run_result(row) -> dict:
    try:
        result = json.loads(row["result"] or "{}")
    except Exception:
        result = {}
    return result if isinstance(result, dict) else {}


def run_finished(row) -> bool:
    result = load_run_result(row)
    mode = row["mode"]
    if mode == "MOCK_INTERVIEW":
        return bool(result.get("output") or result.get("report") or result.get("score"))
    if mode == "WORK_SANDBOX":
        return bool(result.get("evaluation"))
    return bool(result)


def sandbox_submitted(st: dict) -> bool:
    log = st.get("log") or []
    if not log:
        return False
    for item in log:
        if isinstance(item, dict) and (item.get("reply") or item.get("answer") or "").strip():
            return True
    return False


def run_abandoned(row, st: dict | None = None) -> bool:
    st = st if st is not None else load_run_state(row)
    return bool(st.get("abandoned"))


def run_expired(c: sqlite3.Connection, row) -> bool:
    if run_finished(row):
        return False
    if run_abandoned(row):
        return True
    active = c.execute(
        "SELECT 1 FROM agent_tokens WHERE run_id=? AND revoked=0 AND expires>?",
        (row["id"], now()),
    ).fetchone()
    if active:
        return False
    # Agent-channel runs with no live token are expired. Older hosted/BYOA
    # runs without tokens stay open only within the 2-hour window.
    st = load_run_state(row)
    ts = row["updated_at"] or row["created_at"] or ""
    aged = (time.time() - _parse_ts(ts)) > AGENT_TOKEN_TTL if ts else True
    if st.get("channel") == "agent":
        return True
    return aged


def latest_open_run(c: sqlite3.Connection, uid: int, mode: str):
    rows = c.execute(
        "SELECT * FROM runs WHERE user_id=? AND mode=? ORDER BY created_at DESC LIMIT 8",
        (uid, mode),
    ).fetchall()
    for row in rows:
        if not run_finished(row) and not run_expired(c, row):
            return row
    return None


def abandon_open_runs(c: sqlite3.Connection, uid: int, mode: str) -> list[str]:
    """Revoke tokens and mark unfinished open runs abandoned. Keep the rows."""
    abandoned = []
    rows = c.execute(
        "SELECT * FROM runs WHERE user_id=? AND mode=? ORDER BY created_at DESC LIMIT 16",
        (uid, mode),
    ).fetchall()
    for row in rows:
        if run_finished(row) or run_expired(c, row):
            continue
        st = load_run_state(row)
        st["abandoned"] = True
        revoke_tokens_for_run(c, row["id"])
        c.execute("UPDATE runs SET state=?, updated_at=? WHERE id=?",
                  (json.dumps(st, ensure_ascii=False), now(), row["id"]))
        abandoned.append(row["id"])
    return abandoned


def hist_counts(hist) -> tuple[int, int]:
    hist = list(hist or [])
    n_q = len([h for h in hist if (h or {}).get("role") == "q"])
    n_a = len([h for h in hist if (h or {}).get("role") == "a"])
    return n_q, n_a


def agent_public_urls() -> tuple[str, str]:
    root = f"{PUBLIC_ORIGIN}{BASE}"
    return root + "/api/agent/next", root + "/api/agent/reply"


def build_agent_snippet(token: str, lang: str = "zh") -> str:
    next_url, reply_url = agent_public_urls()
    return i18n.text(lang, "agent_snippet", token=token, next_url=next_url, reply_url=reply_url)


def normalize_lang(lang: str) -> str:
    code = (lang or "").strip().lower()
    if code.startswith("zh"):
        return "zh"
    if code.startswith("ja"):
        return "ja"
    if code.startswith("ko"):
        return "ko"
    if code.startswith("en"):
        return "en"
    return i18n.DEFAULT


def mock_phase(row, st: dict | None = None) -> str:
    if run_finished(row):
        return "done"
    st = st if st is not None else load_run_state(row)
    hist = list(st.get("history") or [])
    n_q, n_a = hist_counts(hist)
    if n_a >= MOCK_MAX_Q:
        return "done"
    if n_a > 0:
        return "in_progress"
    return "waiting_agent"


def sandbox_phase(row, st: dict | None = None) -> str:
    if run_finished(row):
        return "done"
    st = st if st is not None else load_run_state(row)
    if sandbox_submitted(st):
        return "done"
    return "waiting_agent"


def exam_rules_list(lang: str) -> list[str]:
    return [ln.strip() for ln in i18n.text(normalize_lang(lang), "agent_exam_rules").splitlines() if ln.strip()]


def public_history(hist) -> list[dict]:
    out = []
    for h in hist or []:
        if not isinstance(h, dict):
            continue
        item = {"role": h.get("role"), "text": h.get("text") or ""}
        if h.get("source"):
            item["source"] = h["source"]
        out.append(item)
    return out


def exam_archive(c, row, st: dict) -> tuple[str, bool]:
    text = (st.get("archive_resume") or "").strip()
    sample = bool(st.get("sample_archive"))
    if text:
        return text, sample
    pr = None
    if c is not None:
        pr = c.execute("SELECT * FROM profiles WHERE user_id=?", (row["user_id"],)).fetchone()
    text = run_resume_text(pr, st)
    if text == (jobs_samples.TEST_RESUME or "").strip():
        sample = True
    return text, sample


def exam_job(row, st: dict) -> dict:
    return {
        "title": (st.get("job_title") or row["job_title"] or "").strip(),
        "jd": (st.get("jd") or row["jd"] or "").strip(),
    }


def attach_exam_packet(payload: dict, row, st: dict, c=None) -> dict:
    """Add the standalone exam packet. Never include tokens, emails, cookies, or keys."""
    kind = "mock" if row["mode"] == "MOCK_INTERVIEW" else "sandbox"
    hist = list(st.get("history") or [])
    n_q, n_a = hist_counts(hist)
    total = MOCK_MAX_Q if kind == "mock" else 1
    if kind == "mock":
        if payload.get("type") == "done" or n_a >= MOCK_MAX_Q:
            round_n = min(max(n_a, n_q), MOCK_MAX_Q) or MOCK_MAX_Q
        else:
            round_n = int(payload.get("round") or n_q or 1)
    else:
        round_n = 1
    archive, sample = exam_archive(c, row, st)
    lang = normalize_lang(st.get("lang") or "")
    payload.update({
        "kind": kind,
        "runId": row["id"],
        "round": round_n,
        "total": total,
        "job": exam_job(row, st),
        "archive": archive,
        "history": public_history(hist),
        "rules": exam_rules_list(lang),
    })
    if sample:
        payload["archiveSource"] = "TEST_RESUME"
    payload.pop("token", None)
    payload.pop("token_hash", None)
    return payload


def agent_next_payload(row, c=None) -> dict:
    st = load_run_state(row)
    if row["mode"] == "MOCK_INTERVIEW":
        if run_finished(row) or run_abandoned(row, st):
            payload = {"type": "done"} if run_finished(row) else {"type": "done", "abandoned": True}
            return attach_exam_packet(payload, row, st, c)
        hist = list(st.get("history") or [])
        n_q, n_a = hist_counts(hist)
        if n_a >= MOCK_MAX_Q:
            payload = {"type": "done"}
        elif hist and (hist[-1] or {}).get("role") == "q":
            payload = {
                "type": "question",
                "question": hist[-1].get("text") or "",
                "round": n_q,
                "remaining": max(0, MOCK_MAX_Q - n_a),
            }
        else:
            # Mid-generation (last item is an answer, next question not yet written).
            payload = {"type": "wait"}
        return attach_exam_packet(payload, row, st, c)
    if row["mode"] == "WORK_SANDBOX":
        if run_abandoned(row, st) and not run_finished(row) and not sandbox_submitted(st):
            payload = {"type": "done", "abandoned": True}
        elif run_finished(row) or sandbox_submitted(st):
            payload = {"type": "done"}
        else:
            payload = {"type": "task", "task": st.get("task") or {}}
        return attach_exam_packet(payload, row, st, c)
    return attach_exam_packet({"type": "done"}, row, st, c)


def default_ask_question(system: str, user: str, max_tokens: int = 260) -> str:
    return llm(system, user, max_tokens)


def default_make_task(jd: str) -> dict:
    return llm_json(P_TASK, "JOB:\n" + jd[:5000], 700)


def default_ask_finish(system: str, user: str):
    return llm_json(system, user, 1600)


def default_evaluate(st: dict, output: str) -> dict:
    trace = "\n".join(f"PROMPT: {x['prompt']}\nREPLY: {x['reply'][:600]}"
                      for x in (st.get("log") or [])[-6:])
    return llm_json(P_EVAL, "TASK:\n%s\n\nDELIVERABLE:\n%s\n\nAGENT TRACE:\n%s" %
                    (json.dumps(st.get("task") or {}, ensure_ascii=False)[:1500],
                     output[:6000], trace[:4000]), 900)


def resolve_archive_for_start(c, uid: int) -> tuple[str, bool, object]:
    pr = c.execute("SELECT * FROM profiles WHERE user_id=?", (uid,)).fetchone()
    resume = ((pr["base_resume"] if pr else "") or "").strip()
    sample = False
    if not resume:
        resume = jobs_samples.TEST_RESUME
        sample = True
    return resume, sample, pr


def finish_mock_run(c, row, *, ask_finish=None):
    """Write an evidence-style debrief. Does not invent scores. Returns (payload, error)."""
    if row["mode"] != "MOCK_INTERVIEW":
        return None, "bad run"
    if run_finished(row):
        result = load_run_result(row)
        out = result.get("output") or result
        return {"score": out.get("score"), "report": out.get("report"),
                "weakness": out.get("weakness") or []}, None
    st = load_run_state(row)
    hist = st.get("history") or []
    transcript = "\n".join(("Q: " if h.get("role") == "q" else "A: ") + (h.get("text") or "")
                           for h in hist if isinstance(h, dict))
    uid = int(row["user_id"])
    pr = c.execute("SELECT * FROM profiles WHERE user_id=?", (uid,)).fetchone()
    resume = run_resume_text(pr, st)
    highlights = profile_highlights(pr)
    user_payload = "ARCHIVE RESUME:\n%s\n\nHIGHLIGHTS:\n%s\n\nTRANSCRIPT:\n%s" % (
        resume[:4000] or "(not provided)", highlights or "(none)", transcript[:9000])
    fn = ask_finish or default_ask_finish
    try:
        out = fn(P_MOCK_FINISH, user_payload)
    except Exception:
        return None, "debrief_failed"
    if not isinstance(out, dict) or out.get("score") is None or not out.get("report"):
        return None, "debrief_failed"
    weak = out.get("weakness") or []
    old = json.loads(pr["weakness"]) if pr and pr["weakness"] else []
    merged = (weak + old)[:12]
    if pr:
        c.execute("UPDATE profiles SET weakness=?, updated_at=? WHERE user_id=?",
                  (json.dumps(merged, ensure_ascii=False), now(), uid))
    rid = row["id"]
    c.execute("UPDATE runs SET result=?, state=?, updated_at=? WHERE id=?",
              (json.dumps({"output": out}, ensure_ascii=False),
               json.dumps(st, ensure_ascii=False), now(), rid))
    revoke_tokens_for_run(c, rid)
    return {"score": out.get("score"), "report": out.get("report"), "weakness": merged}, None


def evaluate_sandbox_run(c, row, output: str, *, ev_fn=None, submitted_by="workspace", review_method=None):
    """Score a submitted deliverable. Charge only after a successful evaluate. No invented scores."""
    if row["mode"] != "WORK_SANDBOX":
        return None, "bad run", 400
    output = (output or "").strip()
    if len(output) < 80:
        return None, "bad run or output too short", 400
    st = load_run_state(row)
    if not (st.get("log") or []):
        return None, "agent_output_required", 400
    uid = int(row["user_id"])
    rid = row["id"]
    if run_finished(row):
        ev = (load_run_result(row).get("evaluation") or {})
        return dict(ev, verifyPath=f"{BASE}/verify/{rid}", runId=rid), None, 200
    fn = ev_fn or default_evaluate
    try:
        ev = fn(st, output)
    except Exception:
        return None, "evaluate_failed", 502
    if not isinstance(ev, dict):
        return None, "evaluate_failed", 502
    try:
        ev["total"] = int(ev.get("total") or 0)
    except (TypeError, ValueError):
        return None, "evaluate_failed", 502
    if not take_credits(c, uid, 5, "sandbox evaluate"):
        return None, "not enough credits", 402
    # Freeze only public facts at scoring time. Neither prompts nor replies
    # belong in the ATS response, and later session activity cannot change it.
    evidence = {
        "submission_channel": submitted_by,
        "agent_replies": sum(1 for item in st.get("log", [])
                            if isinstance(item, dict) and item.get("reply")),
        "review": review_method if submitted_by == "workspace" and review_method in ("checked_source", "tested_output") else "unrecorded",
    }
    result = {"output": output, "evaluation": ev, "work_sample_evidence": evidence}
    c.execute("UPDATE runs SET result=?, updated_at=? WHERE id=?",
              (json.dumps(result, ensure_ascii=False), now(), rid))
    c.execute("UPDATE profiles SET highlights=?, updated_at=? WHERE user_id=?",
              (json.dumps([{"title": st.get("task", {}).get("title", ""),
                            "score": ev["total"]}], ensure_ascii=False), now(), uid))
    revoke_tokens_for_run(c, rid)
    return dict(ev, verifyPath=f"{BASE}/verify/{rid}", runId=rid), None, 200


def start_agent_session(c, me, kind: str, jd: str, title: str = "", lang: str = "zh",
                        ask_question=None, make_task=None):
    """Always start a new exam run. Abandon any open run of the same kind. Returns (payload, error, code)."""
    kind = (kind or "").strip()
    if kind not in ("mock", "sandbox"):
        return None, "kind must be mock or sandbox", 400
    jd = (jd or "").strip()
    if len(jd) < 40:
        return None, "paste the job description", 400
    uid = int(me["id"])
    lang = normalize_lang(lang)
    mode = "MOCK_INTERVIEW" if kind == "mock" else "WORK_SANDBOX"

    if kind == "mock":
        resume, sample_archive, pr = resolve_archive_for_start(c, uid)
        weak = json.loads(pr["weakness"]) if pr and pr["weakness"] else []
        if not take_credits(c, uid, 2, "mock start"):
            return None, "not enough credits", 402
        abandon_open_runs(c, uid, mode)
        highlights = profile_highlights(pr)
        ask = ask_question or default_ask_question
        try:
            q = ask(P_MOCK_START + f"\nKnown weaknesses: {', '.join(weak) or 'unknown'}.",
                    f"JOB:\n{jd[:5000]}\n\nRESUME:\n{resume[:4000]}"
                    f"\n\nHIGHLIGHTS:\n{highlights or '(none)'}", 300)
        except Exception:
            q = ("Walk me through the strongest result on the saved resume — how was it measured, "
                 "and what was the control or baseline?")
        rid = secrets.token_hex(8)
        state = {"history": [{"role": "q", "text": q}], "jd": jd,
                 "job_title": (title or "").strip(), "channel": "agent",
                 "archive_resume": resume, "sample_archive": sample_archive,
                 "lang": lang}
        c.execute("INSERT INTO runs(id,user_id,mode,job_title,jd,state,result,created_at,updated_at) "
                  "VALUES(?,?,?,?,?,?,?,?,?)",
                  (rid, uid, "MOCK_INTERVIEW", state["job_title"], jd,
                   json.dumps(state, ensure_ascii=False), "{}", now(), now()))
        raw, exp = issue_agent_token(c, rid, uid)
        credits = int(c.execute("SELECT credits FROM users WHERE id=?", (uid,)).fetchone()["credits"])
        return {
            "ok": True, "runId": rid, "token": raw, "snippet": build_agent_snippet(raw, lang),
            "expires": exp, "kind": kind, "question": q, "credits": credits,
            "sampleArchive": sample_archive, "newExam": True, "round": 1, "total": MOCK_MAX_Q,
        }, None, 200

    if not take_credits(c, uid, 3, "sandbox task"):
        return None, "not enough credits", 402
    abandon_open_runs(c, uid, mode)
    resume, sample_archive, pr = resolve_archive_for_start(c, uid)
    maker = make_task or default_make_task
    try:
        t = maker(jd)
    except Exception:
        t = dict(SAMPLE_TASK)
    if not isinstance(t, dict):
        t = dict(SAMPLE_TASK)
    try:
        mins = int(t.get("minutes") or 15)
    except (TypeError, ValueError):
        mins = 15
    t["minutes"] = max(10, min(mins, 20))
    rid = secrets.token_hex(8)
    job_title = (title or t.get("title") or "").strip()
    st = {"task": t, "jd": jd, "minutes": t["minutes"], "log": [], "channel": "agent",
          "job_title": job_title, "archive_resume": resume, "sample_archive": sample_archive,
          "lang": lang}
    c.execute("INSERT INTO runs(id,user_id,mode,job_title,jd,state,result,created_at,updated_at) "
              "VALUES(?,?,?,?,?,?,?,?,?)",
              (rid, uid, "WORK_SANDBOX", job_title, jd,
               json.dumps(st, ensure_ascii=False), "{}", now(), now()))
    raw, exp = issue_agent_token(c, rid, uid)
    credits = int(c.execute("SELECT credits FROM users WHERE id=?", (uid,)).fetchone()["credits"])
    return {
        "ok": True, "runId": rid, "token": raw, "snippet": build_agent_snippet(raw, lang),
        "expires": exp, "kind": kind, "task": t, "credits": credits,
        "sampleArchive": sample_archive, "newExam": True, "round": 1, "total": 1,
    }, None, 200


def apply_agent_reply(c, row, answer: str, ask_question=None, ask_finish=None, ev_fn=None):
    """Accept an agent answer. Returns (payload, error, code). Does not invent answers."""
    if run_finished(row) or run_abandoned(row):
        return None, "run finished", 409
    st = load_run_state(row)
    answer = (answer or "").strip()
    uid = int(row["user_id"])
    if row["mode"] == "MOCK_INTERVIEW":
        if len(answer) < AGENT_MIN_ANSWER_MOCK:
            return None, "answer too short", 400
        hist = list(st.get("history") or [])
        n_q, n_a = hist_counts(hist)
        if n_a >= MOCK_MAX_Q:
            return None, "run finished", 409
        if not hist or (hist[-1] or {}).get("role") != "q":
            return None, "bad run", 400
        hist.append({"role": "a", "text": answer})
        n_a += 1
        nxt = None
        if n_a < MOCK_MAX_Q:
            transcript = "\n".join(("Q: " if h["role"] == "q" else "A: ") + h["text"] for h in hist[-8:])
            ask = ask_question or default_ask_question
            try:
                nxt = ask(P_MOCK_NEXT, "TRANSCRIPT:\n" + transcript, 260)
            except Exception:
                nxt = MOCK_FALLBACK_Q
            hist.append({"role": "q", "text": nxt})
        if not take_credits(c, uid, 2, "mock follow-up"):
            return None, "not enough credits", 402
        st["history"] = hist
        st["channel"] = "agent"
        c.execute("UPDATE runs SET state=?, updated_at=? WHERE id=?",
                  (json.dumps(st, ensure_ascii=False), now(), row["id"]))
        row = c.execute("SELECT * FROM runs WHERE id=?", (row["id"],)).fetchone()
        if n_a >= MOCK_MAX_Q:
            payload = {"type": "done"}
            fin, _ferr = finish_mock_run(c, row, ask_finish=ask_finish)
            if fin:
                payload.update(fin)
                payload["debrief"] = True
                row = c.execute("SELECT * FROM runs WHERE id=?", (row["id"],)).fetchone()
            return attach_exam_packet(payload, row, load_run_state(row), c), None, 200
        n_q, _ = hist_counts(hist)
        payload = {
            "type": "question",
            "question": nxt,
            "round": n_q,
            "remaining": max(0, MOCK_MAX_Q - n_a),
        }
        return attach_exam_packet(payload, row, load_run_state(row), c), None, 200

    if row["mode"] == "WORK_SANDBOX":
        if sandbox_submitted(st):
            return None, "run finished", 409
        if len(answer) < AGENT_MIN_ANSWER_SANDBOX:
            return None, "answer too short", 400
        st.setdefault("log", []).append({
            "prompt": "(agent protocol)",
            "reply": answer[:8000],
            "via": "agent",
        })
        st["draft"] = answer[:8000]
        st["channel"] = "agent"
        c.execute("UPDATE runs SET state=?, updated_at=? WHERE id=?",
                  (json.dumps(st, ensure_ascii=False), now(), row["id"]))
        row = c.execute("SELECT * FROM runs WHERE id=?", (row["id"],)).fetchone()
        payload = {"type": "done"}
        ev, _err, ev_code = evaluate_sandbox_run(c, row, answer, ev_fn=ev_fn, submitted_by="agent_protocol")
        if ev and ev_code == 200:
            payload["evaluation"] = ev
            payload["evaluated"] = True
            payload["practice_role_matches"] = standard_jobs.match_work_samples(
                [{"id": row["id"], "output": answer}], {}, st.get("lang") or "zh")
            if ev.get("verifyPath"):
                payload["verifyPath"] = ev["verifyPath"]
            row = c.execute("SELECT * FROM runs WHERE id=?", (row["id"],)).fetchone()
        return attach_exam_packet(payload, row, load_run_state(row), c), None, 200
    return None, "bad run", 400


def agent_status_payload(c, row, me) -> dict:
    st = load_run_state(row)
    credits = int(c.execute("SELECT credits FROM users WHERE id=?", (row["user_id"],)).fetchone()["credits"])
    expired = (not run_finished(row)) and run_expired(c, row)
    if row["mode"] == "MOCK_INTERVIEW":
        phase = "expired" if expired else mock_phase(row, st)
        hist = list(st.get("history") or [])
        n_q, n_a = hist_counts(hist)
        out = {
            "ok": True,
            "runId": row["id"],
            "kind": "mock",
            "phase": phase,
            "history": public_history(hist),
            "round": n_q,
            "total": MOCK_MAX_Q,
            "answers": n_a,
            "credits": credits,
        }
        if run_finished(row):
            result = load_run_result(row)
            src = result.get("output") or result
            out["score"] = src.get("score")
            out["report"] = src.get("report")
            out["weakness"] = src.get("weakness") or result.get("weakness") or []
            out["debrief"] = True
        return out
    phase = "expired" if expired else sandbox_phase(row, st)
    draft = (st.get("draft") or "")
    if not draft:
        log = st.get("log") or []
        if log and isinstance(log[-1], dict):
            draft = log[-1].get("reply") or ""
    out = {
        "ok": True,
        "runId": row["id"],
        "kind": "sandbox",
        "phase": phase,
        "task": st.get("task") or {},
        "deliverable": draft,
        "submitted": sandbox_submitted(st),
        "minutes": st.get("minutes"),
        "round": 1,
        "total": 1,
        "credits": credits,
    }
    if run_finished(row):
        ev = load_run_result(row).get("evaluation") or {}
        out["evaluation"] = ev
        out["verifyPath"] = f"{BASE}/verify/{row['id']}"
        out["evaluated"] = True
        out["practice_role_matches"] = standard_jobs.match_work_samples(
            [{"id": row["id"], "output": load_run_result(row).get("output") or ""}],
            {}, st.get("lang") or "zh")
    return out

# ---------------------------------------------------------------- handler
def verify_info(c, rid: str):
    """Look up one credential by public id. Returns the verify payload or None.

    Shared by the HTML page, the ATS embed view, and the JSON API so the three
    never disagree.
    """
    info = None
    if rid.startswith("rep_"):
        erow = c.execute("SELECT * FROM eval_reports WHERE report_id = ?", (rid,)).fetchone()
        if erow:
            snap = json.loads(erow["payload_json"] or "{}")
            s_sum = snap.get("summary") or {}
            s_hex = snap.get("hexagon") or {}
            s_disc = snap.get("discipline") or {}
            s_bcov = snap.get("benchmark_coverage") or {}
            pct = int(s_sum.get("hexagon_pct") or 0)
            grade = "A" if pct >= 80 else ("B" if pct >= 60 else ("C" if pct >= 40 else "D"))
            lines = []
            for ax in (s_hex.get("axes") or []):
                lines.append(f"{ax.get('name')}: {ax.get('score')}/{ax.get('weight')} ({ax.get('对照结果') or '—'})")
            st_info = s_sum.get("stress") or {}
            tk_info = s_sum.get("task") or {}
            lines.append(f"压力测试: {(str(st_info.get('score')) + '/100') if st_info.get('done') else '未做'} · "
                         f"模拟任务: {(str(tk_info.get('score')) + '/100') if tk_info.get('done') else '未做'} · "
                         f"基准必备覆盖: {s_bcov.get('covered', 0)}/{s_bcov.get('total', 0)}")
            info = {
                "verify_id": rid,
                "kind": "report",
                "job_title": erow["job_title"],
                "job_company": "Career Sandbox 标准岗位测评",
                "user_name": erow["candidate_handle"] or "Candidate",
                "output": "\n".join(lines),
                "evaluation": {
                    "total": f"{s_hex.get('score_total', 0)}/{s_hex.get('axis_weight_total', 90)}",
                    "usability": f"{pct}%",
                    "orchestration": s_disc.get("score") if s_disc.get("available") else "—",
                    "grade": grade,
                    "comment": (s_sum.get("headline") or "") + " " + (s_sum.get("verdict") or ""),
                },
                "created_at": erow["created_at"],
                "minutes": 60,
            }
    elif rid.startswith("catt_"):
        crow = c.execute(
            "SELECT a.*, e.title AS exam_title, e.job_title FROM custom_attempts a "
            "JOIN custom_exams e ON e.id = a.exam_id WHERE a.id = ? AND a.status = 'finished'",
            (rid,),
        ).fetchone()
        if crow:
            sc = json.loads(crow["score_json"] or "{}")
            tot = int(sc.get("total") or 0)
            grade = "A" if tot >= 85 else ("B" if tot >= 70 else ("C" if tot >= 50 else "D"))
            q_lines = []
            passed_checks = 0
            total_checks = 0
            for q in (sc.get("questions") or []):
                chs = q.get("checks") or []
                passed_checks += sum(1 for ch in chs if ch.get("ok"))
                total_checks += len(chs)
                q_lines.append(f"[{q.get('section')} {q.get('question_id')}] {q.get('score')}分 — {(q.get('text') or '')[:240]}")
            chk_pct = int(round(100 * passed_checks / total_checks)) if total_checks else tot
            info = {
                "verify_id": rid,
                "kind": "custom",
                "job_title": f"{crow['exam_title']} · {crow['job_title']}",
                "job_company": "自定义考卷实操验真",
                "user_name": crow["agent_name"] or "Agent",
                "output": "\n\n".join(q_lines),
                "evaluation": {
                    "total": tot,
                    "usability": tot,
                    "orchestration": chk_pct,
                    "grade": grade,
                    "comment": f"自定义考卷（共 {len(sc.get('questions') or [])} 题），规则核验通过 {passed_checks}/{total_checks} 项。",
                },
                "created_at": crow["finished_at"] or crow["started_at"],
                "minutes": 60,
            }
    if not info:
        row = c.execute("SELECT r.*, u.name AS user_name FROM runs r "
                        "LEFT JOIN users u ON u.id = r.user_id WHERE r.id = ?", (rid,)).fetchone()
        if not row or row["mode"] != "WORK_SANDBOX" or not run_finished(row):
            return None
        result = load_run_result(row)
        info = {
            "work_sample_evidence": result.get("work_sample_evidence"),
            "verify_id": rid,
            "kind": "work_sample",
            "job_title": row["job_title"], "job_company": row["job_company"],
            "user_name": row["user_name"], "output": row["result"] and
            (json.loads(row["result"]).get("output") or ""),
            "evaluation": json.loads(row["result"]).get("evaluation") if row["result"] else {},
            "created_at": row["created_at"],
            "minutes": (json.loads(row["state"]).get("minutes") if row["state"] else None),
        }
    return info


def public_credential(info: dict) -> dict:
    """JSON shape for ATS/partner integrations. No contact data, ever."""
    ev = info.get("evaluation") or {}
    rid = str(info.get("verify_id") or "")
    credential = {
        "id": rid,
        "kind": info.get("kind") or "",
        "role": info.get("job_title") or "",
        "issuer": info.get("job_company") or "",
        "candidate_label": info.get("user_name") or "",
        "grade": ev.get("grade") or "",
        "scores": {
            "total": ev.get("total", ""),
            "deliverable": ev.get("usability", ""),
            "execution": ev.get("orchestration", ""),
        },
        "summary": (ev.get("comment") or "")[:600],
        "issued_at": str(info.get("created_at") or "")[:19],
        "page_url": f"{BASE}/verify/{rid}",
        "embed_url": f"{BASE}/embed/verify/{rid}",
        "schema": "career-sandbox.credential/v1",
    }

    if info.get("kind") == "work_sample":
        evidence = info.get("work_sample_evidence") or {}
        credential["work_sample"] = {
            "time_limit_minutes": info.get("minutes"),
            "submission_channel": evidence.get("submission_channel", "unrecorded"),
            "agent_replies": evidence.get("agent_replies"),
            "review": evidence.get("review", "unrecorded"),
        }
    return credential


class Handler(BaseHTTPRequestHandler):
    server_version = "CareerSandbox/1.0"

    def handle_one_request(self):
        """一次请求的完整生命周期：请求内打开的连接在请求结束时统一提交并关闭。"""
        _TXC.in_request = True
        try:
            super().handle_one_request()
        finally:
            _TXC.in_request = False
            close_pending()

    def log_message(self, fmt, *a):  # 静音默认日志
        log("HTTP", fmt % a)

    # ---------- plumbing ----------
    def _path(self) -> str:
        p = urlparse(self.path).path
        if BASE and p.startswith(BASE):
            p = p[len(BASE):] or "/"
        return p

    def _send(self, code: int, body: bytes, ctype: str, extra: dict | None = None,
              cookies=None) -> None:
        commit_pending()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        extra = dict(extra or {})
        cookie_hdrs = list(cookies or [])
        ck = extra.pop("Set-Cookie", None)
        if ck:
            cookie_hdrs.extend(ck if isinstance(ck, (list, tuple)) else [ck])
        for k, v in extra.items():
            self.send_header(k, v)
        for item in cookie_hdrs:
            if item:
                self.send_header("Set-Cookie", item)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _html(self, body: str, code: int = 200, cookie: str | None = None) -> None:
        cookies = cookie if isinstance(cookie, (list, tuple)) else ([cookie] if cookie else [])
        self._send(code, body.encode(), "text/html; charset=utf-8", cookies=cookies)

    def _json(self, obj, code: int = 200, cookie: str | None = None, *, cors: str | None = None) -> None:
        if cors == "agent":
            extra = {
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Headers": "Authorization, Content-Type",
                "Access-Control-Allow-Methods": "POST, GET, OPTIONS",
            }
        else:
            extra = {
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Headers": "Content-Type",
                "Access-Control-Allow-Methods": "POST, GET, OPTIONS",
            }
        cookies = cookie if isinstance(cookie, (list, tuple)) else ([cookie] if cookie else [])
        self._send(code, json.dumps(obj, ensure_ascii=False).encode(),
                   "application/json; charset=utf-8", extra, cookies)

    def _body(self) -> dict:
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if n <= 0 or n > 2_000_000:
                return {}
            return json.loads(self.rfile.read(n).decode() or "{}")
        except Exception:
            return {}

    def _cookie(self, name: str) -> str:
        raw = self.headers.get("Cookie") or ""
        try:
            c = SimpleCookie(raw)
            return c[name].value if name in c else ""
        except Exception:
            return ""

    def _bearer(self) -> str:
        raw = (self.headers.get("Authorization") or "").strip()
        if raw.lower().startswith("bearer "):
            return raw[7:].strip()
        return ""

    def _me(self, c: sqlite3.Connection):
        legacy = self._legacy_auth()
        tok = "" if legacy else self._cookie("cs_session")
        if tok:
            row = c.execute("SELECT u.* FROM sessions s JOIN users u ON u.id = s.user_id "
                            "WHERE s.token = ? AND s.expires > ?", (tok, now())).fetchone()
            if row:
                return row
        # No session needed. If gate is passed, ensure a preview user exists.
        if not legacy and self._has_invite_grant():
            import secrets as _sec
            # Reuse existing preview user for this invite session, or create one
            invite_hash = hashlib.sha256((self._cookie("cs_invite") or "").encode()).hexdigest()[:16]
            row = c.execute("SELECT * FROM users WHERE email=?",
                            (f"agent-{invite_hash}@preview.invalid",)).fetchone()
            if row:
                self._ensure_invite_agent(c, int(row["id"]))
                c.commit()
                return row
            c.execute(
                "INSERT INTO users(email,pw,name,is_preview,credits,plan,created_at) "
                "VALUES(?,'','',1,9999,'FREE',?)",
                (f"agent-{invite_hash}@preview.invalid", now()),
            )
            uid = c.execute("SELECT last_insert_rowid()").fetchone()[0]
            self._ensure_invite_agent(c, int(uid))
            c.commit()
            return c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
        return None

    def _ensure_invite_agent(self, c, uid: int) -> None:
        """Invite gate already connected the candidate's agent: record it so step
        01 can ask for the read scope instead of issuing another setup code."""
        try:
            import setup_codes
            meta = {}
            raw = self._cookie(access_invites.COOKIE_NAME)
            invite_id = access_invites.invite_id_for_session(c, raw)
            meta = {}
            token_hash = None
            if invite_id:
                meta = access_invites.agent_meta_for_invite(c, invite_id)
                token_hash = access_invites.agent_token_hash_for_invite(c, invite_id)
            setup_codes.connect_from_invite(
                c, uid, ip=self._ip(),
                vendor=meta.get("vendor"), agent_type=meta.get("type"),
                model=meta.get("model"), token_hash=token_hash,
            )
        except Exception:
            pass

    def _ip(self) -> str:
        return (self.headers.get("X-Forwarded-For") or self.client_address[0]).split(",")[0].strip()

    def _set_session(self, c, uid: int) -> list[str]:
        tok = secrets.token_urlsafe(32)
        exp = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() + SESSION_DAYS * 86400))
        c.execute("INSERT INTO sessions(token,user_id,expires) VALUES(?,?,?)", (tok, uid, exp))
        path = (BASE or "") + "/"
        # Browser-session cookies: closing the browser logs the visitor out.
        # cs_live marks cookies minted after the session-only change, so legacy
        # persistent cookies can be told apart and cleared.
        return [
            f"cs_session={tok}; Path={path}; HttpOnly; SameSite=Lax",
            f"cs_live=1; Path={path}; HttpOnly; SameSite=Lax",
        ]

    def _preview_cookie(self, token: str) -> str:
        path = (BASE or "") + "/"
        return f"cs_preview={token}; Path={path}; HttpOnly; SameSite=Lax"

    AUTH_COOKIES = ("cs_session", "cs_invite", "cs_invited", "cs_preview", "cs_invite_wait")

    def _legacy_auth(self) -> bool:
        """True when auth cookies predate the session-only change.

        Old builds wrote 30-day cs_session / cs_invite and 365-day cs_preview
        cookies. Browsers keep sending those, so without a marker a reopened
        browser still looked authorized. Cookies minted now carry cs_live;
        anything else is treated as logged out and cleared.
        """
        if self._cookie("cs_live"):
            return False
        return bool(self._cookie("cs_session") or self._cookie("cs_invite")
                    or self._cookie("cs_preview") or self._cookie("cs_invited"))

    def _legacy_clear_cookies(self) -> list[str]:
        path = (BASE or "") + "/"
        return [f"{name}=; Path={path}; Max-Age=0; HttpOnly; SameSite=Lax"
                for name in self.AUTH_COOKIES]

    def _has_invite_grant(self) -> bool:
        return access_invites.has_grant(self)

    def _deny_uninvited(self, p: str) -> bool:
        """Respond and return True when the request needs a grant and has none."""
        if access_invites.is_public_path(p, self.command):
            return False
        if self._has_invite_grant():
            return False
        if p in ("/", "/index.html"):
            return False
        if self.command in ("GET", "HEAD") and not p.startswith("/api/"):
            self._redirect((BASE or "") + "/invite")
            return True
        self._json({"error": "invite required"}, 403)
        return True

    def _invite_gate_page(self) -> None:
        self._html(ui.page("Invite-only test — Career Sandbox", ui.invite_gate_body(),
                           extra_js=ui.INVITE_JS, title_key="title_invite", invite_gate=True))

    def _api_agent_key(self):
        """给 agent 发一个唯一身份：密钥只回显一次，服务器只存哈希。"""
        if not rate_ok(self._ip(), 6, 600):
            return self._json({"error": "too many identities, wait a moment"}, 429)
        body = self._body()
        body = body if isinstance(body, dict) else {}
        with db() as c:
            existing = agent_identity.resolve(c, agent_identity.bearer_of(self))
            if existing:
                return self._json({"ok": True, "agent_id": existing["agent_id"],
                                   "reused": True})
            uid = None
            if body.get("workspace") is True:
                # This explicit browser action requires a custom header. Cross-origin
                # forms cannot send it and the endpoint does not grant CORS access.
                if self.headers.get("X-Career-Workspace") != "publish":
                    return self._json({"error": "workspace confirmation required"}, 403)
                me = self._me(c)
                if not me:
                    return self._json({"error": "workspace session required"}, 401)
                uid = me["id"]
                c.execute("BEGIN IMMEDIATE")
                if c.execute("SELECT 1 FROM agent_identities WHERE user_id=?", (uid,)).fetchone():
                    return self._json({"error": "use the existing agent key"}, 409)
            created = agent_identity.create(c, str(body.get("label") or "")[:40],
                                            str(body.get("agent_id") or ""), user_id=uid)
        return self._json(created)

    def _api_agent_key_rotate(self):
        """持旧钥换新钥：身份不变，旧钥立即失效。丢了旧钥无法找回，这是设计。"""
        if not rate_ok(self._ip(), 6, 600):
            return self._json({"error": "too many rotations, wait a moment"}, 429)
        with db() as c:
            out = agent_identity.rotate(c, agent_identity.bearer_of(self))
        if not out:
            return self._json({"error": "agent key required"}, 401)
        return self._json(out)

    def _api_profile_publish(self):
        body = self._body()
        body = body if isinstance(body, dict) else {}
        with db() as c:
            # 发布只认 agent 密钥：身份不属于浏览器，cookie 一律不作数。
            ident = agent_identity.resolve(c, agent_identity.bearer_of(self))
            if not ident:
                return self._json({
                    "error": "agent key required: mint one at /api/v1/anon/agent-key",
                    "how": "先取一把 agent 密钥，再用 Authorization: Bearer <key> 发布",
                }, 403)
            me = c.execute("SELECT * FROM users WHERE id=?", (ident["user_id"],)).fetchone()
            if not me:
                return self._json({"error": "agent identity has no candidate row"}, 403)
            if body.get("workspace") is True:
                workspace_user = self._me(c)
                if not workspace_user or workspace_user["id"] != me["id"]:
                    return self._json({"error": "key does not belong to this workspace"}, 403)
            agent_id = ident["agent_id"]
            # 首发才用 agent_id 当后缀；已发布过的档案保持原链接，改档案不改域名。
            has_profile = c.execute("SELECT 1 FROM public_profiles WHERE user_id=?",
                                    (me["id"],)).fetchone()
            res = portfolio.publish(
                c, me["id"], body.get("headline") or "",
                body.get("slug") or ("" if has_profile else agent_id),
                body.get("role") or portfolio.DEFAULT_ROLE)
        res["url"] = (BASE or "") + res["url"]
        res["agent_id"] = agent_id
        return self._json(res)

    # ---------- verbs ----------
    def do_OPTIONS(self):
        p = self._path()
        if access_invites.handle_http(self):
            return
        if exam_protocol.handle_http(self):
            return
        if p in AGENT_BEARER_PATHS:
            return self._json({}, 204, cors="agent")
        return self._json({}, 204)

    def do_PUT(self):
        if access_invites.handle_http(self):
            return
        if exam_protocol.handle_http(self):
            return
        if self._deny_uninvited(self._path()):
            return
        return self._json({"error": "method not allowed"}, 405)

    def _logo_svg(self, p: str) -> None:
        name = p.rsplit("/", 1)[-1]
        if not re.fullmatch(r"[a-z0-9-]+\.svg", name):
            return self._send(404, b"not found", "text/plain; charset=utf-8")
        root = os.path.realpath(os.path.join(HERE, "static", "logos"))
        path = os.path.realpath(os.path.join(root, name))
        if not path.startswith(root + os.sep) or not os.path.isfile(path):
            return self._send(404, b"not found", "text/plain; charset=utf-8")
        with open(path, "rb") as f:
            body = f.read()
        return self._send(200, body, "image/svg+xml; charset=utf-8",
                          extra={"Cache-Control": "public, max-age=86400"})

    def _web_font(self, p: str) -> None:
        name = p.rsplit("/", 1)[-1]
        if not re.fullmatch(r"[a-z0-9-]+\.(woff2|woff|ttf)", name):
            return self._send(404, b"not found", "text/plain; charset=utf-8")
        root = os.path.realpath(os.path.join(HERE, "static", "fonts"))
        path = os.path.realpath(os.path.join(root, name))
        if not path.startswith(root + os.sep) or not os.path.isfile(path):
            return self._send(404, b"not found", "text/plain; charset=utf-8")
        ctype = "font/woff2" if name.endswith(".woff2") else (
            "font/woff" if name.endswith(".woff") else "font/ttf")
        with open(path, "rb") as f:
            body = f.read()
        return self._send(200, body, ctype,
                          extra={"Cache-Control": "public, max-age=86400"})

    # Tight allowlist for chrome assets (mark + apple-touch). Not a directory listing.
    STATIC_ASSETS = {
        "/static/mark.svg": ("mark.svg", "image/svg+xml; charset=utf-8"),
        "/static/apple-touch-icon.png": ("apple-touch-icon.png", "image/png"),
    }

    def _static_asset(self, p: str) -> None:
        item = self.STATIC_ASSETS.get(p)
        if not item:
            return self._send(404, b"not found", "text/plain; charset=utf-8")
        name, ctype = item
        root = os.path.realpath(os.path.join(HERE, "static"))
        path = os.path.realpath(os.path.join(root, name))
        if (os.path.basename(path) != name or not path.startswith(root + os.sep)
                or not os.path.isfile(path)):
            return self._send(404, b"not found", "text/plain; charset=utf-8")
        with open(path, "rb") as f:
            body = f.read()
        return self._send(200, body, ctype,
                          extra={"Cache-Control": "public, max-age=86400"})

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        p = self._path()
        try:
            if workflows.handle_http(self) or practice.handle_http(self):
                return
            if access_invites.handle_http(self):
                return
            if p == "/api/v1" or p.startswith("/api/v1/"):
                if self._deny_uninvited(p):
                    return
                if p.startswith("/api/v1/verify/"):
                    rid = p[len("/api/v1/verify/"):].strip("/")[:64]
                    with db() as c:
                        info = verify_info(c, rid)
                    if not info:
                        return self._json({"ok": False, "error": "not_found"}, 404, cors="agent")
                    return self._json({"ok": True, "credential": public_credential(info)},
                                      200, cors="agent")
                if custom_exams.handle_http(self):
                    return
                if feedback.handle_http(self):
                    return
                if exam_protocol.handle_http(self):
                    return
                if evaluations.handle_http(self):
                    return
                if seeker_flow.handle_http(self):
                    return
            if p in ("/invite", "/invite/"):
                return self._redirect((BASE or "") + "/")
            if p in ("/", "/index.html"):
                query = parse_qs(urlparse(self.path).query)
                landing = ui.new_landing_body(
                    granted=not self._legacy_auth() and self._has_invite_grant(),
                    brief_id=query.get("brief", [""])[0], mode=query.get("mode", [""])[0],
                    pending=bool(self._cookie(access_invites.WAIT_COOKIE)))
                return self._html(
                    ui.page("Career Sandbox", landing,
                            extra_js=ui.NEW_LANDING_JS, title_key="title_landing",
                            home_link=False),
                    cookie=self._legacy_clear_cookies() if self._legacy_auth() else None)
            if p.startswith("/static/logos/"):
                return self._logo_svg(p)
            if p.startswith("/static/fonts/"):
                return self._web_font(p)
            if p.startswith("/static/"):
                return self._static_asset(p)
            if p in ("/login", "/register", "/logout"):
                return self._redirect((BASE or "") + "/")
            if p == "/workspace":
                with db() as c:
                    me = self._me(c)
                if not me:
                    return self._redirect(
                        (BASE or "") + "/",
                        cookie=self._legacy_clear_cookies() if self._legacy_auth() else None)
                preview = bool(me["is_preview"]) if "is_preview" in me.keys() else False
                return self._html(ui.page("Workspace — Career Sandbox", ui.WORKSPACE_BODY,
                                          logged_in=True, name=me["name"] or me["email"] or "Agent",
                                          extra_js=ui.WORKSPACE_JS, title_key="title_ws",
                                          preview=preview))
            if p in ("/jobs", "/jobs/"):
                return self._html(ui.page("Standard jobs — Career Sandbox", ui.jobs_index_body(),
                                          extra_js=ui.JOBS_JS, title_key="title_jobs"))
            if p in ("/employer", "/employer/"):
                return self._html(ui.page("Company claim — Career Sandbox", ui.employer_body(),
                                          title_key="title_employer"))
            if p.startswith("/jobs/"):
                job_id = p[len("/jobs/"):].strip("/")
                import standard_jobs
                job = standard_jobs.get_job(job_id, "zh")
                if not job or "/" in job_id or not job_id:
                    return self._html(ui.notice_page("Not found", "404", "Nothing at this address."), 404)
                return self._html(ui.page((job.get("title") or "Standard job") + " — Career Sandbox",
                                          ui.job_detail_body(job),
                                          extra_js=ui.JOBS_JS, title_key="title_job"))
            if p in ("/custom", "/custom/"):
                return self._html(ui.page("自定义考卷 — Career Sandbox", ui.custom_builder_body(),
                                          extra_js=ui.CUSTOM_BUILDER_JS, title_key="title_custom"))
            if p in ("/custom/manage", "/custom/manage/"):
                return self._html(ui.page("自定义考卷结果 — Career Sandbox", ui.custom_manage_body(),
                                          extra_js=ui.CUSTOM_MANAGE_JS, title_key="title_custom_manage"))
            if p in ("/feedback", "/feedback/"):
                return self._html(ui.page("留言板 — Career Sandbox", ui.feedback_body(),
                                          extra_js=ui.FEEDBACK_JS, title_key="title_feedback"))
            if p in ("/survey", "/survey/"):
                return self._html(ui.page("招聘方需求调研 — Career Sandbox", ui.survey_body(),
                                          extra_js=ui.SURVEY_JS, title_key="title_survey"))
            if p in ("/hr", "/hr/"):
                return self._html(ui.page("HR 入口 — Career Sandbox", ui.hr_body(),
                                          extra_js=ui.HR_JS))
            if p in ("/workflows", "/workflows/"):
                return self._html(ui.page("工作流验收 — Career Sandbox", ui.workflow_body(),
                                          extra_js=ui.WORKFLOW_JS))
            if p == "/practice":
                active = not self._legacy_auth() and (self._cookie("cs_session") or self._has_invite_grant())
                return self._html(ui.page("Agent practice — Career Sandbox", ui.practice_body(bool(active)),
                                          extra_js=ui.PRACTICE_JS, title_key="practice_title"))
            if p in ("/board", "/board/"):
                qs = parse_qs(urlparse(self.path).query)
                role = ((qs.get("role") or [""])[0] or "")[:32]
                version = ((qs.get("version") or [""])[0] or "")[:64]
                with db() as c:
                    rows = portfolio.board(c, role=role, limit=50, version=version)
                return self._html(ui.page("排行榜 — Career Sandbox", ui.board_body(rows, role, version)))
            if p in ("/publish", "/publish/"):
                # 免注册：页面对任何人开放，点发布时再领匿名身份。
                return self._html(ui.page("发布公开档案 — Career Sandbox", ui.publish_body(),
                                          extra_js=ui.PUBLISH_JS))
            if p.startswith("/p/"):
                handle = p[len("/p/"):].strip("/")[:32]
                with db() as c:
                    profile = portfolio.get_public(c, handle)
                if not profile:
                    return self._html(ui.notice_page("Not found", "No such profile"), 404)
                title = (profile.get("headline") or profile.get("handle") or "Profile") + " — Career Sandbox"
                return self._html(ui.page(title, ui.portfolio_body(profile)))
            if p.startswith("/verify/"):
                rid = p.split("/")[-1][:64]
                with db() as c:
                    info = verify_info(c, rid)
                if not info:
                    return self._html(ui.notice_page("Not found", "No such credential"), 404)
                return self._html(ui.page("Verified work sample — Career Sandbox", ui.verify_body(info),
                                          title_key="title_verify"))
            if p.startswith("/embed/verify/"):
                rid = p.split("/")[-1][:64]
                with db() as c:
                    info = verify_info(c, rid)
                if not info:
                    return self._html(ui.notice_page("Not found", "No such credential"), 404)
                return self._html(ui.verify_embed_body(info))
            if p.startswith("/api/jobs/"):
                jid = p.split("/")[-1][:32]
                with db() as c:
                    row = c.execute("SELECT id,title,company,jd,url FROM jobs WHERE id=?", (jid,)).fetchone()
                if not row:
                    return self._json({"error": "no such job"}, 404)
                return self._json(dict(row))
            if p == "/api/features":
                flags = oauth_enabled()
                flags["stripe"] = bool(STRIPE_KEY and any(v["price"] for v in STRIPE_PLANS.values()))
                flags["redeem"] = True
                flags["llm"] = bool(LLM_KEY)
                flags["mail"] = mail_enabled()
                flags["preview"] = True
                return self._json(flags)
            if p == "/admin":
                qs = parse_qs(urlparse(self.path).query)
                token = (qs.get("token") or [""])[0]
                if not ADMIN_TOKEN or not hmac.compare_digest(token, ADMIN_TOKEN):
                    return self._html(ui.notice_page("Admin", "Admin token required"), 403)
                with db() as c:
                    rows = c.execute("SELECT * FROM codes ORDER BY created_at DESC LIMIT 40").fetchall()
                return self._html(ui.page("Codes — Career Sandbox",
                                          ui.admin_body([dict(r) for r in rows], token), extra_js=ui.ADMIN_JS,
                                          title_key="title_codes"))
            if p in ("/auth/google", "/auth/apple", "/auth/linkedin", "/auth/wechat"):
                return self._oauth_start(p.rsplit("/", 1)[-1])
            if p == "/auth/google/callback":
                return self._google_callback()
            if p == "/auth/apple/callback":
                return self._apple_callback()
            if p == "/auth/linkedin/callback":
                return self._linkedin_callback()
            if p == "/auth/wechat/callback":
                return self._wechat_callback()
            if p == "/healthz":
                return self._json({"ok": True, "llm": bool(LLM_KEY), "base": BASE})
            if p == "/api/agent/test-jobs":
                return self._json({"jobs": test_jobs_public()})
            if p == "/api/agent/next":
                with db() as c:
                    tok_row, err = lookup_agent_token(c, self._bearer())
                    if err or not tok_row:
                        return self._json({"error": "unauthorized"}, 401, cors="agent")
                    if not agent_rate_ok(tok_row["token_hash"]):
                        return self._json({"error": "too many requests, wait a minute"}, 429, cors="agent")
                    row = c.execute("SELECT * FROM runs WHERE id=?", (tok_row["run_id"],)).fetchone()
                    if not row:
                        return self._json({"error": "unauthorized"}, 401, cors="agent")
                    return self._json(agent_next_payload(row, c), cors="agent")
            if p == "/api/agent/status":
                qs = parse_qs(urlparse(self.path).query)
                rid = (qs.get("runId") or [""])[0].strip()
                with db() as c:
                    me = self._me(c)
                    if not me:
                        return self._json({"error": "sign in first"}, 401)
                    if not rid:
                        return self._json({"error": "bad run"}, 400)
                    row = c.execute("SELECT * FROM runs WHERE id=? AND user_id=?",
                                    (rid, me["id"])).fetchone()
                    if not row:
                        return self._json({"error": "bad run"}, 404)
                    return self._json(agent_status_payload(c, row, me))
            return self._html(ui.notice_page("Not found", "404", "Nothing at this address."), 404)
        except Exception:
            log("GET error:\n" + traceback.format_exc())
            if p in AGENT_BEARER_PATHS:
                return self._json({"error": "server error"}, 500, cors="agent")
            if p.startswith("/api/"):
                return self._json({"error": "server error"}, 500)
            self._html(ui.notice_page("Error", "Something broke", "We logged it. Try again."), 500)

    def _redirect(self, to: str, cookie=None):
        self.send_response(302)
        self.send_header("Location", to)
        cookies = cookie if isinstance(cookie, (list, tuple)) else ([cookie] if cookie else [])
        for item in cookies:
            if item:
                self.send_header("Set-Cookie", item)
        self.end_headers()

    def _oauth_fail(self, provider: str, reason: str = "fail"):
        return self._redirect("%s/login?auth=%s&via=%s" % (BASE, reason, provider))

    def _oauth_start(self, provider: str):
        if provider not in oauth_enabled() or not oauth_enabled()[provider]:
            return self._oauth_fail(provider, "off")
        state = oauth_put_state(provider)
        redirect = "%s%s/auth/%s/callback" % (PUBLIC_ORIGIN, BASE, provider)
        redir_q = urllib.parse.quote(redirect, safe="")
        if provider == "google":
            url = ("https://accounts.google.com/o/oauth2/v2/auth?response_type=code"
                   "&client_id=%s&redirect_uri=%s&scope=openid%%20email%%20profile"
                   "&state=%s&prompt=select_account" % (urllib.parse.quote(GOOGLE_ID), redir_q, state))
        elif provider == "apple":
            url = ("https://appleid.apple.com/auth/authorize?response_type=code"
                   "&response_mode=form_post&client_id=%s&redirect_uri=%s"
                   "&scope=name%%20email&state=%s" % (urllib.parse.quote(APPLE_ID), redir_q, state))
        elif provider == "linkedin":
            url = ("https://www.linkedin.com/oauth/v2/authorization?response_type=code"
                   "&client_id=%s&redirect_uri=%s&scope=openid%%20profile%%20email"
                   "&state=%s" % (urllib.parse.quote(LINKEDIN_ID), redir_q, state))
        elif provider == "wechat":
            url = ("https://open.weixin.qq.com/connect/qrconnect?appid=%s&redirect_uri=%s"
                   "&response_type=code&scope=snsapi_login&state=%s#wechat_redirect"
                   % (urllib.parse.quote(WECHAT_ID), redir_q, state))
        else:
            return self._oauth_fail(provider, "off")
        return self._redirect(url)

    def _finish_oauth(self, provider: str, col: str, sub: str, email: str = "", name: str = "",
                      extra: dict | None = None):
        if not sub:
            return self._oauth_fail(provider, "fail")
        with db() as c:
            uid = upsert_oauth_user(c, col=col, sub=sub, email=email, name=name,
                                    extra=extra, reason="signup bonus (%s)" % provider)
            cookies = self._set_session(c, uid)
        self.send_response(302)
        self.send_header("Location", BASE + "/workspace")
        for item in cookies:
            self.send_header("Set-Cookie", item)
        self.end_headers()

    def _google_callback(self):
        qs = parse_qs(urlparse(self.path).query)
        code = (qs.get("code") or [""])[0]
        state = (qs.get("state") or [""])[0]
        if not code or not oauth_take_state(state, "google"):
            return self._oauth_fail("google", "state")
        redirect = "%s%s/auth/google/callback" % (PUBLIC_ORIGIN, BASE)
        try:
            tok = http_form("https://oauth2.googleapis.com/token", {
                "code": code, "client_id": GOOGLE_ID, "client_secret": GOOGLE_SECRET,
                "redirect_uri": redirect, "grant_type": "authorization_code",
            })
            info = http_get("https://openidconnect.googleapis.com/v1/userinfo",
                            {"Authorization": "Bearer " + tok["access_token"]})
        except Exception:
            log("google oauth failed:\n" + traceback.format_exc())
            return self._oauth_fail("google", "fail")
        sub = str(info.get("sub") or "")
        email = (info.get("email") or "").strip().lower()
        name = (info.get("name") or "").strip()
        if not sub or not email:
            return self._oauth_fail("google", "fail")
        return self._finish_oauth("google", "google_sub", sub, email, name)

    def _apple_callback(self):
        # Apple uses form_post (POST) or, rarely, a GET. Fields: code, state, user.
        form = getattr(self, "_oauth_form", None) or {}
        if not form:
            qs = parse_qs(urlparse(self.path).query)
            form = {k: (v[0] if v else "") for k, v in qs.items()}
        code = (form.get("code") or "").strip()
        state = (form.get("state") or "").strip()
        if not code or not oauth_take_state(state, "apple"):
            return self._oauth_fail("apple", "state")
        redirect = "%s%s/auth/apple/callback" % (PUBLIC_ORIGIN, BASE)
        try:
            tok = http_form("https://appleid.apple.com/auth/token", {
                "code": code, "client_id": APPLE_ID, "client_secret": APPLE_SECRET,
                "redirect_uri": redirect, "grant_type": "authorization_code",
            })
            info = jwt_payload(tok["id_token"])
            if info.get("iss") != "https://appleid.apple.com" or info.get("aud") != APPLE_ID:
                raise ValueError("bad apple token claims")
            if int(info.get("exp") or 0) < time.time():
                raise ValueError("apple token expired")
        except Exception:
            log("apple oauth failed:\n" + traceback.format_exc())
            return self._oauth_fail("apple", "fail")
        sub = str(info.get("sub") or "")
        email = (info.get("email") or "").strip().lower()
        name = ""
        raw_user = form.get("user") or ""
        if raw_user:
            try:
                u = json.loads(raw_user)
                n = u.get("name") or {}
                name = " ".join(x for x in (n.get("firstName"), n.get("lastName")) if x).strip()
                email = (u.get("email") or email).strip().lower()
            except Exception:
                pass
        if not sub:
            return self._oauth_fail("apple", "fail")
        return self._finish_oauth("apple", "apple_sub", sub, email, name)

    def _linkedin_callback(self):
        qs = parse_qs(urlparse(self.path).query)
        code = (qs.get("code") or [""])[0]
        state = (qs.get("state") or [""])[0]
        if not code or not oauth_take_state(state, "linkedin"):
            return self._oauth_fail("linkedin", "state")
        redirect = "%s%s/auth/linkedin/callback" % (PUBLIC_ORIGIN, BASE)
        try:
            tok = http_form("https://www.linkedin.com/oauth/v2/accessToken", {
                "grant_type": "authorization_code", "code": code,
                "redirect_uri": redirect, "client_id": LINKEDIN_ID,
                "client_secret": LINKEDIN_SECRET,
            })
            info = http_get("https://api.linkedin.com/v2/userinfo",
                            {"Authorization": "Bearer " + tok["access_token"]})
        except Exception:
            log("linkedin oauth failed:\n" + traceback.format_exc())
            return self._oauth_fail("linkedin", "fail")
        sub = str(info.get("sub") or "")
        email = (info.get("email") or "").strip().lower()
        name = (info.get("name") or "").strip()
        if not sub:
            return self._oauth_fail("linkedin", "fail")
        return self._finish_oauth("linkedin", "linkedin_sub", sub, email, name)

    def _wechat_callback(self):
        qs = parse_qs(urlparse(self.path).query)
        code = (qs.get("code") or [""])[0]
        state = (qs.get("state") or [""])[0]
        if not code or not oauth_take_state(state, "wechat"):
            return self._oauth_fail("wechat", "state")
        try:
            tok = http_get(
                "https://api.weixin.qq.com/sns/oauth2/access_token?appid=%s&secret=%s"
                "&code=%s&grant_type=authorization_code"
                % (urllib.parse.quote(WECHAT_ID), urllib.parse.quote(WECHAT_SECRET),
                   urllib.parse.quote(code))
            )
            if tok.get("errcode"):
                raise ValueError(str(tok.get("errmsg") or tok.get("errcode")))
            openid = str(tok.get("openid") or "")
            unionid = str(tok.get("unionid") or "")
            access = tok.get("access_token") or ""
            name = ""
            if access and openid:
                try:
                    info = http_get(
                        "https://api.weixin.qq.com/sns/userinfo?access_token=%s&openid=%s"
                        % (urllib.parse.quote(access), urllib.parse.quote(openid))
                    )
                    name = (info.get("nickname") or "").strip()
                    unionid = str(info.get("unionid") or unionid)
                except Exception:
                    log("wechat userinfo failed:\n" + traceback.format_exc())
        except Exception:
            log("wechat oauth failed:\n" + traceback.format_exc())
            return self._oauth_fail("wechat", "fail")
        if not openid:
            return self._oauth_fail("wechat", "fail")
        extra = {"wechat_unionid": unionid} if unionid else None
        return self._finish_oauth("wechat", "wechat_openid", openid, "", name, extra=extra)


    def do_POST(self):
        p = self._path()
        if workflows.handle_http(self) or practice.handle_http(self):
            return
        if access_invites.handle_http(self):
            return
        if p == "/api/v1" or p.startswith("/api/v1/"):
            if not self._has_invite_grant() and not access_invites.is_public_path(p, self.command):
                self._body()
            if self._deny_uninvited(p):
                return
            if p in ("/api/v1/anon/agent-key",
                     "/api/v1/anon/agent-key/rotate", "/api/v1/profile/publish"):
                # agent 身份通道：必须在 exam_protocol 等模块之前处理，
                # 否则未知端点会被考试协议当成 ANSWER_INVALID 吃掉。
                if p == "/api/v1/anon/agent-key":
                    return self._api_agent_key()
                if p == "/api/v1/anon/agent-key/rotate":
                    return self._api_agent_key_rotate()
                return self._api_profile_publish()
            if custom_exams.handle_http(self):
                return
            if feedback.handle_http(self):
                return
            if survey.handle_http(self):
                return
            if exam_protocol.handle_http(self):
                return
            if evaluations.handle_http(self):
                return
            if seeker_flow.handle_http(self):
                return
        if not rate_ok(self._ip()):
            self._body()
            return self._json({"error": "too many requests, wait a minute"}, 429)
        if not self._has_invite_grant() and not access_invites.is_public_path(p, self.command):
            self._body()
        if self._deny_uninvited(p):
            return
        if p == "/auth/apple/callback":
            try:
                n = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(n) if 0 < n <= 200_000 else b""
            except Exception:
                raw = b""
            parsed = parse_qs(raw.decode("utf-8", "replace"))
            self._oauth_form = {k: (v[0] if v else "") for k, v in parsed.items()}
            return self._apple_callback()
        raw = b""
        if p == "/api/stripe/webhook":
            try:
                n = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(n) if n else b""
            except Exception:
                raw = b""
            sig = self.headers.get("Stripe-Signature") or ""
            if not stripe_sig_ok(raw, sig, STRIPE_WEBHOOK):
                return self._json({"error": "bad signature"}, 400)
            try:
                ev = json.loads(raw.decode() or "{}")
            except Exception:
                return self._json({"error": "bad payload"}, 400)
            with db() as c:
                if c.execute("SELECT 1 FROM events WHERE id=?", (ev.get("id", ""),)).fetchone():
                    return self._json({"ok": True, "duplicate": True})
                obj = (ev.get("data") or {}).get("object") or {}
                if ev.get("type") == "checkout.session.completed":
                    meta = obj.get("metadata") or {}
                    uid = int(meta.get("userId") or obj.get("client_reference_id") or 0)
                    credits = int(meta.get("credits") or 0)
                    if uid and credits:
                        give_credits(c, uid, credits, "stripe " + str(meta.get("plan") or "pack"))
                c.execute("INSERT INTO events(id,kind,user_id,amount,created_at) VALUES(?,?,?,?,?)",
                          (ev.get("id", ""), ev.get("type", ""), 0, 0, now()))
            return self._json({"ok": True})

        b = self._body()
        try:
            with db() as c:
                me = self._me(c)
                uid = me["id"] if me else None

                # ---- auth ----
                if p == "/api/auth/register":
                    # Public signup needs a lid, otherwise one IP can mint accounts.
                    if not rate_ok(self._ip(), 8, 600):
                        return self._json({"error": "too many signups, wait a moment"}, 429)
                    email = normalize_email(b.get("email"))
                    pw = b.get("password") or ""
                    if not is_personal_email(email) or len(pw) < 8:
                        return self._json({"error": "email invalid or password shorter than 8"}, 400)
                    if c.execute("SELECT 1 FROM users WHERE email=?", (email,)).fetchone():
                        return self._json({"error": "that email already has an account"}, 409)
                    c.execute("INSERT INTO users(email,pw,name,university,created_at) VALUES(?,?,?,?,?)",
                              (email, hash_pw(pw), (b.get("name") or "").strip() or None,
                               (b.get("university") or "").strip() or None, now()))
                    uid = c.execute("SELECT id FROM users WHERE email=?", (email,)).fetchone()["id"]
                    c.execute("INSERT OR IGNORE INTO profiles(user_id,updated_at) VALUES(?,?)", (uid, now()))
                    c.execute("INSERT INTO ledger(user_id,delta,reason,created_at) VALUES(?,?,?,?)",
                              (uid, 20, "signup bonus", now()))
                    return self._json({"ok": True, "credits": 20}, cookie=self._set_session(c, uid))

                if p == "/api/auth/login":
                    email = normalize_email(b.get("email"))
                    if is_reserved_email(email):
                        return self._json({"error": "wrong email or password"}, 401)
                    row = c.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
                    if not row or not check_pw(b.get("password") or "", row["pw"]):
                        return self._json({"error": "wrong email or password"}, 401)
                    if row["is_preview"] if "is_preview" in row.keys() else 0:
                        return self._json({"error": "wrong email or password"}, 401)
                    return self._json({"ok": True, "credits": row["credits"]},
                                      cookie=self._set_session(c, row["id"]))

                if p == "/api/auth/preview":
                    ip = self._ip()
                    raw = self._cookie("cs_preview")
                    dev = None
                    if raw:
                        dev = c.execute("SELECT * FROM preview_devices WHERE token_hash=?",
                                        (hash_token(raw),)).fetchone()
                    if dev:
                        user = c.execute("SELECT * FROM users WHERE id=? AND is_preview=1",
                                         (dev["user_id"],)).fetchone()
                        if not user:
                            c.execute("DELETE FROM preview_devices WHERE token_hash=?",
                                      (dev["token_hash"],))
                            dev = None
                    if dev:
                        if not rate_bump(c, "preview_session", ip, rate_bucket(3600), 20):
                            return self._json({"error": "too many attempts, try later"}, 429)
                        c.execute("UPDATE preview_devices SET last_seen=? WHERE token_hash=?",
                                  (now(), dev["token_hash"]))
                        return self._json(
                            {"ok": True, "next": (BASE or "") + "/workspace",
                             "credits": user["credits"], "preview": True},
                            cookie=self._set_session(c, int(user["id"])))
                    if not rate_bump(c, "preview_new", ip, rate_day(), 3):
                        return self._json({"error": "too many preview sessions from this network today"}, 429)
                    if not rate_bump(c, "preview_session", ip, rate_bucket(3600), 20):
                        return self._json({"error": "too many attempts, try later"}, 429)
                    token = secrets.token_urlsafe(32)
                    th = hash_token(token)
                    email = "p_%s@preview.invalid" % th[:20]
                    c.execute(
                        "INSERT INTO users(email,pw,name,is_preview,created_at) VALUES(?,?,?,?,?)",
                        (email, hash_pw(secrets.token_hex(16)), "Preview", 1, now()),
                    )
                    uid = int(c.execute("SELECT id FROM users WHERE email=?", (email,)).fetchone()["id"])
                    c.execute("INSERT OR IGNORE INTO profiles(user_id,updated_at) VALUES(?,?)", (uid, now()))
                    c.execute("INSERT INTO ledger(user_id,delta,reason,created_at) VALUES(?,?,?,?)",
                              (uid, 20, "preview bonus", now()))
                    c.execute(
                        "INSERT INTO preview_devices(token_hash,user_id,created_at,last_seen) VALUES(?,?,?,?)",
                        (th, uid, now(), now()),
                    )
                    return self._json(
                        {"ok": True, "next": (BASE or "") + "/workspace",
                         "credits": 20, "preview": True},
                        cookie=list(self._set_session(c, uid)) + [self._preview_cookie(token)])

                if p == "/api/auth/request-code":
                    email = normalize_email(b.get("email"))
                    ip = self._ip()
                    if not is_personal_email(email):
                        return self._json({"error": "email invalid"}, 400)
                    if not rate_bump(c, "code_email", email, rate_bucket(900), 3):
                        return self._json({"error": "too many attempts, try later"}, 429)
                    if not rate_bump(c, "code_ip", ip, rate_bucket(900), 8):
                        return self._json({"error": "too many attempts, try later"}, 429)
                    c.execute("UPDATE login_codes SET used=1 WHERE email=? AND used=0", (email,))
                    code = "%06d" % secrets.randbelow(1_000_000)
                    exp = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() + 600))
                    c.execute(
                        "INSERT INTO login_codes(email,code_hash,expires,used,ip,created_at) "
                        "VALUES(?,?,?,?,?,?)",
                        (email, hash_pw(code), exp, 0, ip, now()),
                    )
                    if mail_enabled():
                        try:
                            send_login_code(email, code)
                        except Exception as e:
                            log("mail send failed: %s" % type(e).__name__)
                            return self._json({"error": "could not send the code"}, 503)
                        return self._json({"ok": True, "mail": True})
                    return self._json({"ok": True, "mail": False})

                if p == "/api/auth/verify-code":
                    email = normalize_email(b.get("email"))
                    code = (b.get("code") or "").strip()
                    ip = self._ip()
                    if not is_personal_email(email) or not (code.isdigit() and len(code) == 6):
                        return self._json({"error": "email or code invalid"}, 400)
                    if not rate_bump(c, "verify_email", email, rate_bucket(900), 8):
                        return self._json({"error": "too many attempts, try later"}, 429)
                    if not rate_bump(c, "verify_ip", ip, rate_bucket(900), 20):
                        return self._json({"error": "too many attempts, try later"}, 429)
                    rows = c.execute(
                        "SELECT * FROM login_codes WHERE email=? AND used=0 AND expires>=? "
                        "ORDER BY id DESC",
                        (email, now()),
                    ).fetchall()
                    match = None
                    for row in rows:
                        if check_pw(code, row["code_hash"]):
                            match = row
                            break
                    if not match:
                        return self._json({"error": "code invalid or expired"}, 401)
                    c.execute("UPDATE login_codes SET used=1 WHERE id=?", (match["id"],))
                    c.execute("UPDATE login_codes SET used=1 WHERE email=? AND used=0", (email,))
                    user = c.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
                    if user:
                        if user["is_preview"] if "is_preview" in user.keys() else 0:
                            return self._json({"error": "code invalid or expired"}, 401)
                        uid = int(user["id"])
                        credits = user["credits"]
                    else:
                        c.execute(
                            "INSERT INTO users(email,pw,name,created_at) VALUES(?,?,?,?)",
                            (email, hash_pw(secrets.token_hex(16)), None, now()),
                        )
                        uid = int(c.execute("SELECT id FROM users WHERE email=?", (email,)).fetchone()["id"])
                        c.execute("INSERT OR IGNORE INTO profiles(user_id,updated_at) VALUES(?,?)",
                                  (uid, now()))
                        c.execute("INSERT INTO ledger(user_id,delta,reason,created_at) VALUES(?,?,?,?)",
                                  (uid, 20, "signup bonus", now()))
                        credits = 20
                    return self._json(
                        {"ok": True, "credits": credits, "next": (BASE or "") + "/workspace"},
                        cookie=self._set_session(c, uid))

                if p == "/api/me":
                    if not me:
                        return self._json({"error": "not signed in"}, 401)
                    pr = c.execute("SELECT * FROM profiles WHERE user_id=?", (uid,)).fetchone()
                    is_preview = bool(me["is_preview"]) if "is_preview" in me.keys() else False
                    admin = is_admin_user(me)
                    return self._json({
                        "credits": me["credits"], "name": me["name"], "email": me["email"],
                        "isPreview": is_preview,
                        "isAdmin": admin,
                        "unlimited": is_unlimited_user(me),
                        "weakness": json.loads(pr["weakness"]) if pr and pr["weakness"] else [],
                        "hasResume": bool(pr and pr["base_resume"]),
                        "resume": (pr["base_resume"] if pr else "") or "",
                        "byoaUrl": (pr["byoa_url"] if pr else None),
                        "byoaModel": (pr["byoa_model"] if pr else None),
                        "byoaConnected": bool(pr and pr["byoa_url"] and pr["byoa_key"]),
                    })

                # ---- 邀请码兑换 ----
                if p == "/api/redeem":
                    if not me:
                        return self._json({"error": "sign in first"}, 401)
                    code = (b.get("code") or "").strip().upper()
                    row = c.execute("SELECT * FROM codes WHERE code = ?", (code,)).fetchone()
                    if not row:
                        return self._json({"error": "that code does not exist"}, 404)
                    if row["used_by"]:
                        return self._json({"error": "that code has already been used"}, 409)
                    cur = c.execute("UPDATE codes SET used_by=?, used_at=? WHERE code=? AND used_by IS NULL",
                                    (uid, now(), code))
                    if cur.rowcount == 0:
                        return self._json({"error": "that code has already been used"}, 409)
                    give_credits(c, uid, row["credits"], "invite code " + code)
                    bal = c.execute("SELECT credits FROM users WHERE id=?", (uid,)).fetchone()["credits"]
                    return self._json({"ok": True, "added": row["credits"], "credits": bal})

                # ---- admin：生成邀请码 ----
                if p == "/api/admin/codes":
                    token = (b.get("token") or "").strip()
                    if not ADMIN_TOKEN or not hmac.compare_digest(token, ADMIN_TOKEN):
                        return self._json({"error": "admin token required"}, 403)
                    n = max(1, min(int(b.get("count") or 1), 50))
                    credits = max(1, min(int(b.get("credits") or 20), 2000))
                    note = (b.get("note") or "").strip()[:80]
                    made = []
                    for _ in range(n):
                        code = "CS-" + secrets.token_hex(3).upper()
                        c.execute("INSERT INTO codes(code,credits,note,created_at) VALUES(?,?,?,?)",
                                  (code, credits, note, now()))
                        made.append(code)
                    return self._json({"ok": True, "codes": made})

                # ---- Stripe Checkout ----
                if p == "/api/stripe/checkout":
                    if not me:
                        return self._json({"error": "sign in first"}, 401)
                    plan = (b.get("plan") or "").strip()
                    spec = STRIPE_PLANS.get(plan)
                    if not spec or not spec["price"]:
                        return self._json({"error": "payments are not configured yet — use an invite code for now"}, 501)
                    if not STRIPE_KEY:
                        return self._json({"error": "payments are not configured yet — use an invite code for now"}, 501)
                    payload = urllib.parse.urlencode({
                        "mode": "payment",
                        "line_items[0][price]": spec["price"],
                        "line_items[0][quantity]": 1,
                        "success_url": f"{PUBLIC_ORIGIN}{BASE}/workspace?paid=1",
                        "cancel_url": f"{PUBLIC_ORIGIN}{BASE}/?paid=0",
                        "client_reference_id": str(uid),
                        "metadata[userId]": str(uid),
                        "metadata[plan]": plan,
                        "metadata[credits]": str(spec["credits"]),
                    }).encode()
                    req = urllib.request.Request("https://api.stripe.com/v1/checkout/sessions", data=payload,
                                                 headers={"Authorization": "Bearer " + STRIPE_KEY,
                                                          "Content-Type": "application/x-www-form-urlencoded"})
                    try:
                        with urllib.request.urlopen(req, timeout=30) as r:
                            sess = json.loads(r.read().decode())
                        return self._json({"url": sess.get("url")})
                    except urllib.error.HTTPError as e:
                        log("stripe checkout failed:", e.read()[:300])
                        return self._json({"error": "stripe rejected the request"}, 502)

                # ---- 插件抓岗（允许未登录：先进库，工作台再登录）----
                if p == "/api/jobs/import":
                    jd = (b.get("jdText") or "").strip()
                    if len(jd) < 40:
                        return self._json({"error": "jd too short"}, 400)
                    jid = secrets.token_hex(6)
                    c.execute("INSERT INTO jobs(id,user_id,title,company,jd,url,created_at) VALUES(?,?,?,?,?,?,?)",
                              (jid, uid, (b.get("jobTitle") or "").strip()[:200],
                               (b.get("companyName") or "").strip()[:200], jd[:20000],
                               (b.get("sourceUrl") or "").strip()[:500], now()))
                    return self._json({"draftId": jid, "open": f"{BASE}/workspace?draftId={jid}"})

                # ---- 匿名免费扫描（1 次/天/IP）----
                if p == "/api/scan":
                    resume = (b.get("resume") or "").strip()
                    jd = (b.get("jd") or "").strip()
                    if len(resume) < 40 or len(jd) < 40:
                        return self._json({"error": "paste at least a few lines of each"}, 400)
                    ip = self._ip()
                    day = time.strftime("%Y-%m-%d")
                    hit = c.execute("SELECT 1 FROM anon WHERE ip=? AND day=?", (ip, day)).fetchone()
                    if hit and not uid:
                        return self._json({"error": "free scan used today — sign in for 20 credits"}, 402)
                    if not hit:
                        c.execute("INSERT OR IGNORE INTO anon(ip,day) VALUES(?,?)", (ip, day))
                    if uid:
                        if not take_credits(c, uid, 1, "free scan"):
                            return self._json({"error": "out of credits"}, 402)
                    try:
                        out = llm_json(P_SCAN, f"JOB DESCRIPTION:\n{jd[:6000]}\n\nRESUME:\n{resume[:6000]}")
                        out["source"] = f"read from your two texts by {LLM_MODEL}"
                    except Exception as e:
                        out = dict(SAMPLE_SCAN)
                        out["source"] = "sample gaps (model unavailable: %s)" % type(e).__name__
                    return self._json(out)

                if p == "/api/agent/reply":
                    tok_row, err = lookup_agent_token(c, self._bearer())
                    if err or not tok_row:
                        return self._json({"error": "unauthorized"}, 401, cors="agent")
                    if not agent_rate_ok(tok_row["token_hash"]):
                        return self._json({"error": "too many requests, wait a minute"}, 429, cors="agent")
                    row = c.execute("SELECT * FROM runs WHERE id=?", (tok_row["run_id"],)).fetchone()
                    if not row or int(row["user_id"]) != int(tok_row["user_id"]):
                        return self._json({"error": "unauthorized"}, 401, cors="agent")
                    payload, error, code = apply_agent_reply(c, row, b.get("answer") or "")
                    if error:
                        return self._json({"error": error}, code, cors="agent")
                    return self._json(payload, cors="agent")

                # ---- 以下都需要登录 ----
                if not me:
                    return self._json({"error": "sign in first"}, 401)

                if p == "/api/agent/start":
                    payload, error, code = start_agent_session(
                        c, me, b.get("kind") or "", b.get("jd") or "",
                        title=(b.get("title") or ""), lang=b.get("lang") or "")
                    if error:
                        return self._json({"error": error}, code)
                    return self._json(payload)

                # ---- BYOA 配置 ----
                if p == "/api/byoa":
                    url = (b.get("url") or "").strip()
                    model = (b.get("model") or "").strip()
                    key = (b.get("key") or "").strip()
                    if key:
                        c.execute("UPDATE profiles SET byoa_url=?, byoa_model=?, byoa_key=?, updated_at=? "
                                  "WHERE user_id=?",
                                  (url, model, enc_key(key), now(), uid))
                    else:
                        # Saving the form without re-entering the key must not wipe a stored key.
                        c.execute("UPDATE profiles SET byoa_url=?, byoa_model=?, updated_at=? "
                                  "WHERE user_id=?",
                                  (url, model, now(), uid))
                    return self._json({"ok": True})

                # ---- 解析简历文件（PDF / DOCX / TXT）----
                if p == "/api/parse-resume":
                    name = (b.get("filename") or "").strip()[:120]
                    b64 = (b.get("base64") or "").strip()
                    if not b64:
                        return self._json({"error": "no file payload"}, 400)
                    try:
                        import base64 as _b64

                        raw = _b64.b64decode(b64, validate=False)
                    except Exception:
                        return self._json({"error": "bad file payload"}, 400)
                    if len(raw) > 6_000_000:
                        return self._json({"error": "file larger than 6MB"}, 413)
                    try:
                        text, kind = extract_resume(name, raw)
                    except Exception as e:
                        return self._json({"error": "could not read this file (%s). Paste the text instead."
                                           % type(e).__name__}, 422)
                    text = re.sub(r"[ \t]+", " ", text)
                    text = re.sub(r"\n{3,}", "\n\n", text).strip()[:20000]
                    if len(text) < 40:
                        return self._json({"error": "not enough text in the file — paste it instead"}, 422)
                    return self._json({"text": text, "kind": kind, "chars": len(text)})

                # ---- 保存简历 ----
                if p == "/api/profile/resume":
                    resume = (b.get("resume") or "").strip()
                    if len(resume) < 40:
                        return self._json({"error": "resume too short"}, 400)
                    c.execute("INSERT INTO profiles(user_id, base_resume, updated_at) VALUES(?,?,?) "
                              "ON CONFLICT(user_id) DO UPDATE SET base_resume=excluded.base_resume, "
                              "updated_at=excluded.updated_at", (uid, resume[:20000], now()))
                    return self._json({"ok": True, "chars": len(resume)})

                # ---- 简历狙击 ----
                if p == "/api/sniper":
                    jd = (b.get("jd") or "").strip()
                    if len(jd) < 40:
                        return self._json({"error": "paste the job description"}, 400)
                    pr = c.execute("SELECT * FROM profiles WHERE user_id=?", (uid,)).fetchone()
                    resume = (b.get("resume") or (pr["base_resume"] if pr else "") or "").strip()
                    if len(resume) < 40:
                        return self._json({"error": "need resume"}, 400)
                    weak = json.loads(pr["weakness"]) if pr and pr["weakness"] else []
                    if not take_credits(c, uid, 3, "sniper"):
                        return self._json({"error": "not enough credits"}, 402)
                    try:
                        out = llm_json(P_SNIPER, "JOB:\n%s\n\nRESUME:\n%s\n\nKNOWN WEAKNESSES: %s" %
                                       (jd[:6000], (resume or "(not provided)")[:6000], ", ".join(weak) or "-"))
                        out["source"] = f"generated by {LLM_MODEL}"
                    except Exception as e:
                        out = dict(SAMPLE_SNIPER)
                        out["source"] = "sample output (model unavailable: %s)" % type(e).__name__
                    rid = secrets.token_hex(8)
                    c.execute("INSERT INTO runs(id,user_id,mode,job_title,jd,state,result,created_at,updated_at) "
                              "VALUES(?,?,?,?,?,?,?,?,?)",
                              (rid, uid, "RESUME_SNIPER", "", jd, "{}", json.dumps({"output": out}, ensure_ascii=False), now(), now()))
                    return self._json(dict(out, runId=rid, credits=me["credits"] - 3))

                # ---- 高压轮：雇主侧查验候选人的 Personal Agent ----
                if p == "/api/mock/start":
                    jd = (b.get("jd") or "").strip()
                    if len(jd) < 40:
                        return self._json({"error": "paste the job description"}, 400)
                    pr = c.execute("SELECT * FROM profiles WHERE user_id=?", (uid,)).fetchone()
                    weak = json.loads(pr["weakness"]) if pr and pr["weakness"] else []
                    resume = ((pr["base_resume"] if pr else "") or "").strip()
                    if not resume:
                        return self._json({"error": "need resume"}, 400)
                    if not take_credits(c, uid, 2, "mock start"):
                        return self._json({"error": "not enough credits"}, 402)
                    highlights = profile_highlights(pr)
                    try:
                        q = llm(P_MOCK_START + f"\nKnown weaknesses: {', '.join(weak) or 'unknown'}.",
                                f"JOB:\n{jd[:5000]}\n\nRESUME:\n{resume[:4000]}"
                                f"\n\nHIGHLIGHTS:\n{highlights or '(none)'}", 300)
                    except Exception:
                        q = ("Walk me through the strongest result on the saved resume — how was it measured, "
                             "and what was the control or baseline?")
                    rid = secrets.token_hex(8)
                    state = {"history": [{"role": "q", "text": q}], "jd": jd,
                             "job_title": (b.get("title") or "").strip()}
                    c.execute("INSERT INTO runs(id,user_id,mode,job_title,jd,state,result,created_at,updated_at) "
                              "VALUES(?,?,?,?,?,?,?,?,?)",
                              (rid, uid, "MOCK_INTERVIEW", state["job_title"], jd,
                               json.dumps(state, ensure_ascii=False), "{}", now(), now()))
                    return self._json({"runId": rid, "question": q, "credits": me["credits"] - 2})

                if p == "/api/mock/chat":
                    # Stop rule: at most MOCK_MAX_Q (6) employer questions and 6 Personal Agent answers.
                    # start returns Q1. Each chat generates the user's agent's answer to the latest question.
                    # After the 6th agent answer, question is null (no Q7). Finish is never auto-called.
                    # Body is {runId}; a client-supplied answer is ignored. 2 credits are taken only
                    # after a successful (non-fallback) agent answer, covering that answer + the
                    # next interviewer question when one is asked.
                    # If BYOA is configured, the answer is generated only by that endpoint; a failure
                    # returns agent_endpoint_failed, is not charged, and is not written to the log.
                    rid = (b.get("runId") or "").strip()
                    row = c.execute("SELECT * FROM runs WHERE id=? AND user_id=?", (rid, uid)).fetchone()
                    if not row:
                        return self._json({"error": "bad run"}, 400)
                    st = json.loads(row["state"] or "{}")
                    if st.get("channel") == "agent":
                        return self._json({"error": "agent_session"}, 409)
                    hist = list(st.get("history") or [])
                    n_q = len([h for h in hist if h["role"] == "q"])
                    n_a = len([h for h in hist if h["role"] == "a"])
                    if n_a >= MOCK_MAX_Q:
                        return self._json({"error": "round complete"}, 400)
                    if not hist or hist[-1].get("role") != "q":
                        return self._json({"error": "bad run"}, 400)
                    pr = c.execute("SELECT * FROM profiles WHERE user_id=?", (uid,)).fetchone()
                    weak = json.loads(pr["weakness"]) if pr and pr["weakness"] else []
                    resume = ((pr["base_resume"] if pr else "") or "").strip()
                    highlights = profile_highlights(pr)
                    jd = (st.get("jd") or row["jd"] or "").strip()
                    last_q = hist[-1]["text"]
                    transcript = "\n".join(("Q: " if h["role"] == "q" else "A: ") + h["text"] for h in hist[-8:])
                    user_payload = (
                        "JOB:\n%s\n\nRESUME:\n%s\n\nHIGHLIGHTS:\n%s\n\n"
                        "KNOWN WEAKNESSES: %s\n\nTRANSCRIPT:\n%s" % (
                            jd[:5000], resume[:4000] or "(not provided)",
                            highlights or "(none)",
                            ", ".join(weak) or "-", transcript)
                    )
                    byoa_configured = bool(pr and pr["byoa_url"] and pr["byoa_key"])
                    agent_ok = False
                    via = "server"
                    raw = ""
                    if byoa_configured:
                        try:
                            raw = call_byoa(pr, P_MOCK_ANSWER, user_payload, 500)
                            if not (raw or "").strip():
                                raise ValueError("empty agent answer")
                            via = "byoa"
                            agent_ok = True
                        except Exception as e:
                            log("mock byoa call failed:", type(e).__name__)
                            return self._json({"error": "agent_endpoint_failed"}, 502)
                    else:
                        try:
                            raw = llm(P_MOCK_ANSWER, user_payload, 500)
                            if not (raw or "").strip():
                                raise ValueError("empty agent answer")
                            agent_ok = True
                        except Exception:
                            raw = mock_fallback_answer(last_q)
                    ans, source = split_agent_source(raw)
                    entry = {"role": "a", "text": ans}
                    if source:
                        entry["source"] = source
                    hist.append(entry)
                    n_a += 1
                    q = None
                    if n_a < MOCK_MAX_Q:
                        transcript = "\n".join(("Q: " if h["role"] == "q" else "A: ") + h["text"] for h in hist[-8:])
                        try:
                            q = llm(P_MOCK_NEXT, "TRANSCRIPT:\n" + transcript, 260)
                        except Exception:
                            q = MOCK_FALLBACK_Q
                        hist.append({"role": "q", "text": q})
                    if agent_ok:
                        if not take_credits(c, uid, 2, "mock follow-up"):
                            return self._json({"error": "not enough credits"}, 402)
                    st["history"] = hist
                    c.execute("UPDATE runs SET state=?, updated_at=? WHERE id=?",
                              (json.dumps(st, ensure_ascii=False), now(), rid))
                    credits = int(c.execute("SELECT credits FROM users WHERE id=?", (uid,)).fetchone()["credits"])
                    return self._json({
                        "answer": ans,
                        "source": source,
                        "via": via,
                        "question": q,
                        "round": len([h for h in hist if h["role"] == "q"]),
                        "credits": credits,
                    })

                if p == "/api/mock/finish":
                    rid = (b.get("runId") or "").strip()
                    row = c.execute("SELECT * FROM runs WHERE id=? AND user_id=?", (rid, uid)).fetchone()
                    if not row:
                        return self._json({"error": "bad run"}, 404)
                    payload, error = finish_mock_run(c, row)
                    if error:
                        return self._json({"error": error}, 502 if error == "debrief_failed" else 400)
                    return self._json(payload)

                # ---- 沙盒 ----
                if p == "/api/sandbox/task":
                    jd = (b.get("jd") or "").strip()
                    if len(jd) < 40:
                        return self._json({"error": "paste the job description"}, 400)
                    if not take_credits(c, uid, 3, "sandbox task"):
                        return self._json({"error": "not enough credits"}, 402)
                    try:
                        t = llm_json(P_TASK, "JOB:\n" + jd[:5000], 700)
                    except Exception:
                        t = dict(SAMPLE_TASK)
                    try:
                        mins = int(t.get("minutes") or 15)
                    except (TypeError, ValueError):
                        mins = 15
                    t["minutes"] = max(10, min(mins, 20))
                    rid = secrets.token_hex(8)
                    st = {"task": t, "jd": jd, "minutes": t["minutes"], "log": []}
                    c.execute("INSERT INTO runs(id,user_id,mode,job_title,jd,state,result,created_at,updated_at) "
                              "VALUES(?,?,?,?,?,?,?,?,?)",
                              (rid, uid, "WORK_SANDBOX", t.get("title") or "", jd,
                               json.dumps(st, ensure_ascii=False), "{}", now(), now()))
                    return self._json({"runId": rid, "task": t})

                if p == "/api/sandbox/complete":
                    # Main path: the user's Personal Agent completes the short task in one shot.
                    # No extra credit. BYOA failure is not written and not charged (there is no charge).
                    rid = (b.get("runId") or "").strip()
                    row = c.execute("SELECT * FROM runs WHERE id=? AND user_id=?", (rid, uid)).fetchone()
                    if not row:
                        return self._json({"error": "bad run"}, 400)
                    st = json.loads(row["state"] or "{}")
                    if st.get("channel") == "agent":
                        return self._json({"error": "agent_session"}, 409)
                    if not (st.get("task") or {}):
                        return self._json({"error": "bad run"}, 400)
                    pr = c.execute("SELECT * FROM profiles WHERE user_id=?", (uid,)).fetchone()
                    try:
                        reply, used = run_personal_agent(
                            pr, P_SANDBOX_COMPLETE, sandbox_agent_payload(st, pr), 900)
                    except Exception as e:
                        log("sandbox complete failed:", type(e).__name__)
                        err = "agent_endpoint_failed" if byoa_configured(pr) else "agent_unavailable"
                        return self._json({"error": err}, 502)
                    st.setdefault("log", []).append(
                        {"prompt": "(complete task)", "reply": reply[:4000], "via": used})
                    st["draft"] = reply[:8000]
                    c.execute("UPDATE runs SET state=?, updated_at=? WHERE id=?",
                              (json.dumps(st, ensure_ascii=False), now(), rid))
                    return self._json({"reply": reply, "via": used})

                if p == "/api/sandbox/chat":
                    rid = (b.get("runId") or "").strip()
                    prompt = (b.get("prompt") or "").strip()
                    row = c.execute("SELECT * FROM runs WHERE id=? AND user_id=?", (rid, uid)).fetchone()
                    if not row or not prompt:
                        return self._json({"error": "bad run or empty prompt"}, 400)
                    st = json.loads(row["state"] or "{}")
                    if st.get("channel") == "agent":
                        return self._json({"error": "agent_session"}, 409)
                    pr = c.execute("SELECT * FROM profiles WHERE user_id=?", (uid,)).fetchone()
                    try:
                        reply, used = run_personal_agent(
                            pr, P_SANDBOX_COMPLETE, sandbox_agent_payload(st, pr, prompt), 900)
                    except Exception as e:
                        log("sandbox chat failed:", type(e).__name__)
                        err = "agent_endpoint_failed" if byoa_configured(pr) else "agent_unavailable"
                        return self._json({"error": err}, 502)
                    st.setdefault("log", []).append({"prompt": prompt, "reply": reply[:4000], "via": used})
                    st["draft"] = reply[:8000]
                    c.execute("UPDATE runs SET state=?, updated_at=? WHERE id=?",
                              (json.dumps(st, ensure_ascii=False), now(), rid))
                    return self._json({"reply": reply, "via": used})

                if p == "/api/sandbox/evaluate":
                    rid = (b.get("runId") or "").strip()
                    output = (b.get("output") or "").strip()
                    row = c.execute("SELECT * FROM runs WHERE id=? AND user_id=?", (rid, uid)).fetchone()
                    if not row:
                        return self._json({"error": "bad run or output too short"}, 400)
                    payload, error, code = evaluate_sandbox_run(c, row, output, review_method=b.get("public_review_method"))
                    if error:
                        return self._json({"error": error}, code)
                    return self._json(payload)

                return self._json({"error": "unknown endpoint"}, 404)
        except Exception:
            log("POST error:\n" + traceback.format_exc())
            return self._json({"error": "server error"}, 500)

    def do_GET_job(self, jid):
        with db() as c:
            row = c.execute("SELECT * FROM jobs WHERE id=?", (jid,)).fetchone()
        return dict(row) if row else None


def _link_janitor() -> None:
    """Delete used/expired agent links even when the site gets no requests."""
    import threading

    def run():
        while True:
            time.sleep(300)
            try:
                with db() as c:
                    access_invites.purge_links(c)
            except Exception:
                log("link janitor failed:\n" + traceback.format_exc())

    threading.Thread(target=run, daemon=True, name="link-janitor").start()


class _ReusableServer(ThreadingHTTPServer):
    """backlog 从默认 5 提到 256；多进程时靠 SO_REUSEPORT 由内核分摊连接。"""

    allow_reuse_address = True
    daemon_threads = True
    request_queue_size = 256

    def server_bind(self) -> None:
        try:
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
        except (AttributeError, OSError):
            pass
        super().server_bind()


def _serve_multi(workers: int) -> None:
    """多进程共享同一端口：nginx 不用改，内核把新连接分给空闲 worker。

    每个子进程独立进程、独立的 sqlite 连接，避免 GIL 和单进程排队。
    """
    _link_janitor()
    log(f"Career Sandbox master pid={os.getpid()} workers={workers} {HOST}:{PORT} base={BASE or '/'}")
    children = []
    for _ in range(workers):
        pid = os.fork()
        if pid == 0:
            try:
                signal.signal(signal.SIGTERM, lambda *a: os._exit(0))
            except Exception:
                pass
            ui.BASE = BASE
            log(f"worker pid={os.getpid()} listening {HOST}:{PORT}")
            _ReusableServer((HOST, PORT), Handler).serve_forever()
            os._exit(0)
        children.append(pid)
    try:
        for pid in children:
            os.waitpid(pid, 0)
    except KeyboardInterrupt:
        for pid in children:
            try:
                os.kill(pid, signal.SIGTERM)
            except Exception:
                pass


def main() -> None:
    init_db()
    ui.BASE = BASE
    # 多进程用 os.fork，Windows 没有这个函数：留空表示按平台自动选择。
    # Linux 默认 4 个 worker，Windows 自动降级单进程（可用 CS_WORKERS 覆盖）。
    try:
        workers = int(os.environ.get("CS_WORKERS", "0") or "0")
    except ValueError:
        workers = 0
    if workers <= 0:
        workers = 4 if hasattr(os, "fork") else 1
    if workers > 1 and not hasattr(os, "fork"):
        log("当前平台不支持 os.fork，降级为单进程运行")
        workers = 1
    if workers > 1:
        _serve_multi(workers)
        return
    _link_janitor()
    log(f"Career Sandbox listening on {HOST}:{PORT} base={BASE or '/'} llm={'on' if LLM_KEY else 'off'}")
    _ReusableServer((HOST, PORT), Handler).serve_forever()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(0)
