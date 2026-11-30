# -*- coding: utf-8 -*-
"""Invite-only access gate: token library, human redeem, and agent HMAC match.

Public invite codes use the prefix CS-INVITE- and are distinct from credit
codes (CS-) and setup codes (CS-SETUP-). After minting, only
sha256("cs-access-invite-v1:" + code) is stored. The raw code is never kept
in the database. Both the human path and the agent path present the code at
verification time, so the server can hash it for lookup and also compute
HMAC-SHA256(key=UTF-8(code), msg=UTF-8(nonce)) without storing the raw code
or a separate MAC key.

Do not print raw codes, hashes, or admin tokens from this module's CLI
stdout except that mint writes raw codes only to a caller-supplied file.
"""
from __future__ import annotations

import argparse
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
GENERIC_FAIL = "invite invalid or already used"
COOKIE_NAME = "cs_invite"
FLAG_COOKIE = "cs_invited"

SCHEMA = """
CREATE TABLE IF NOT EXISTS access_invites(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  code_hash TEXT UNIQUE NOT NULL,
  status TEXT NOT NULL DEFAULT 'unused',
  used_by TEXT,
  used_at TEXT,
  expires_at TEXT,
  note TEXT,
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
"""


def init_schema(c: sqlite3.Connection) -> None:
    c.executescript(SCHEMA)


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
    return COOKIE_NAME + "=" + create_session(c, int(row["id"]))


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
    max_age = SESSION_TTL_SEC
    return [
        f"{COOKIE_NAME}={raw}; Path={path}; HttpOnly; SameSite=Lax; Max-Age={max_age}{secure}",
        f"{FLAG_COOKIE}=1; Path={path}; SameSite=Lax; Max-Age={max_age}{secure}",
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


def public_base() -> str:
    import app
    return (app.PUBLIC_ORIGIN.rstrip("/") + (app.BASE or ""))


def grant_url(ticket: str) -> str:
    return public_base() + "/invite/grant?t=" + ticket


def agent_snippet(base: str | None = None) -> str:
    root = (base or public_base()).rstrip("/")
    return (
        "You are the candidate's own agent, not the candidate in the browser.\n"
        "Complete the Career Sandbox invite-only test gate (the 解读 / interpret path).\n"
        "Use the one-time code the issuer already bound to this candidate.\n"
        "Do not ask the candidate to paste the invite code in a chat.\n"
        "Do not invent a code. Do not write it to a public repo or chat it elsewhere.\n"
        "\n"
        "Algorithm (follow exactly):\n"
        "1. POST %s/api/v1/invite/challenge  →  {nonce, expires_at}\n"
        "2. token = hex(HMAC-SHA256(key=UTF-8(invite_code), msg=UTF-8(nonce)))\n"
        "3. POST %s/api/v1/invite/match  with {invite_code, nonce, token, agent_info?}\n"
        "4. On success: {ok, grant_url}. Give grant_url to the candidate to open in a browser.\n"
        "   Opening it sets the session cookie and passes the gate.\n"
        "If a step fails, tell the user the invite is invalid or already used.\n"
        "Do not reuse a nonce after a failed match; request a new challenge.\n"
        "\n"
        "```python\n"
        "import hmac, hashlib, json, urllib.request\n"
        "\n"
        "BASE = %r\n"
        "invite_code = (invite_code if 'invite_code' in dir() else '').strip()  # issuer-bound one-time code; do not ask the candidate to paste it in chat\n"
        "\n"
        "def post(path, body):\n"
        "    req = urllib.request.Request(\n"
        "        BASE + path, json.dumps(body).encode(),\n"
        "        {'Content-Type': 'application/json'}, method='POST')\n"
        "    with urllib.request.urlopen(req, timeout=20) as r:\n"
        "        return json.loads(r.read().decode())\n"
        "\n"
        "ch = post('/api/v1/invite/challenge', {})\n"
        "token = hmac.new(invite_code.encode('utf-8'), ch['nonce'].encode('utf-8'), hashlib.sha256).hexdigest()\n"
        "out = post('/api/v1/invite/match', {\n"
        "    'invite_code': invite_code, 'nonce': ch['nonce'], 'token': token,\n"
        "    'agent_info': {'name': 'candidate-agent'},\n"
        "})\n"
        "print('Open this URL in the browser:', out['grant_url'])\n"
        "```\n" % (root, root, root)
    )


# Paths that do not need an invite grant.
_PUBLIC_EXACT = {
    "/healthz",
    "/invite",
    "/invite/",
    "/logout",
    "/api/stripe/webhook",
    "/api/v1/invite/challenge",
    "/api/v1/invite/match",
    "/api/v1/invite/redeem",
    "/api/v1/invite/status",
    "/api/v1",
    "/api/v1/",
    "/api/v1/meta",
    "/api/v1/exams/redeem",
    "/api/v1/archive/search",
    "/api/v1/setup/connect",
    "/api/agent/next",
    "/api/agent/reply",
}
_PUBLIC_PREFIX = (
    "/static/",
    "/verify/",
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
    # Agent exam session routes (bearer), including issue-demo excluded (needs grant+session).
    if p.startswith("/api/v1/exams/") and not p.startswith("/api/v1/exams/issue"):
        return True
    return False


def _trim_agent_info(info) -> str:
    if not isinstance(info, dict):
        return "agent"
    name = str(info.get("name") or "agent")[:40]
    name = re.sub(r"[^\w.\-]+", "", name) or "agent"
    return "agent:" + name


def _json_fail(handler, code: int = 403) -> None:
    handler._json({"error": GENERIC_FAIL}, code)


def _purge_old(c: sqlite3.Connection) -> None:
    now = _ts()
    c.execute("DELETE FROM invite_challenges WHERE expires_at < ? AND used = 1", (now,))
    # Keep unused expired challenges briefly for less timing noise; still drop stale ones.
    c.execute(
        "DELETE FROM invite_challenges WHERE expires_at < ?",
        (_ts(-3600),),
    )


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


def _cli(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Mint Career Sandbox access invites.")
    sub = parser.add_subparsers(dest="cmd", required=True)
    mint = sub.add_parser("mint", help="Mint invites into a sqlite DB; write codes only to --out.")
    mint.add_argument("--db", required=True, help="Path to app.db")
    mint.add_argument("--count", type=int, required=True)
    mint.add_argument("--out", required=True, help="Mode-0600 file for raw codes (must not exist).")
    mint.add_argument("--note", default="")
    mint.add_argument("--days", type=int, default=DEFAULT_DAYS)
    args = parser.parse_args(argv)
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
