# -*- coding: utf-8 -*-
"""Access-invite gate: mint, human redeem, agent HMAC match, HTML gate."""
from __future__ import annotations

import hashlib
import hmac
import io
import json
import os
import shutil
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import access_invites
import app
import ui


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _opener(follow=True):
    if follow:
        return urllib.request.build_opener()
    return urllib.request.build_opener(NoRedirect)


class AccessInviteHTTPTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.mkdtemp(prefix="cs-invite-")
        app.DATA = self._tmp
        app.DB_PATH = os.path.join(self._tmp, "app.db")
        app.init_db()
        self._httpd = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()
        self.origin = "http://127.0.0.1:%d%s" % (self._httpd.server_address[1], app.BASE or "")

    def tearDown(self):
        self._httpd.shutdown()
        self._httpd.server_close()
        shutil.rmtree(self._tmp, ignore_errors=True)

    def _req(self, method, path, body=None, cookie=None, follow=True, timeout=5):
        data = None if body is None else json.dumps(body, ensure_ascii=False).encode()
        req = urllib.request.Request(self.origin + path, data=data, method=method)
        if body is not None:
            req.add_header("Content-Type", "application/json")
        if cookie:
            req.add_header("Cookie", cookie)
        opener = _opener(follow)
        try:
            with opener.open(req, timeout=timeout) as r:
                raw = r.read().decode()
                cookies = r.headers.get_all("Set-Cookie") or []
                try:
                    payload = json.loads(raw)
                except Exception:
                    payload = raw
                return r.status, payload, cookies
        except urllib.error.HTTPError as e:
            raw = e.read().decode()
            cookies = e.headers.get_all("Set-Cookie") if e.headers else []
            try:
                payload = json.loads(raw)
            except Exception:
                payload = raw
            return e.code, payload, cookies or []

    def _mint(self, n=1, note="wave"):
        with app.db() as c:
            return access_invites.mint_many(c, n, note=note)

    def _cookie_from(self, headers):
        parts = []
        for item in headers:
            parts.append(item.split(";", 1)[0])
        return "; ".join(parts)

    def test_mint_writes_file_not_stdout(self):
        db = os.path.join(self._tmp, "app.db")
        out = os.path.join(self._tmp, "invites.txt")
        buf = io.StringIO()
        import contextlib
        with contextlib.redirect_stdout(buf):
            rc = access_invites._cli([
                "mint", "--db", db, "--count", "3", "--out", out, "--note", "local-test",
            ])
        self.assertEqual(rc, 0)
        printed = buf.getvalue()
        self.assertIn("wrote 3 access invites", printed)
        self.assertNotIn("CS-INVITE-", printed)
        st = os.stat(out)
        self.assertEqual(st.st_mode & 0o777, 0o600)
        with open(out, encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn("Desktop\\服务器密码", text)
        codes = [ln.strip() for ln in text.splitlines() if ln.startswith("CS-INVITE-")]
        self.assertEqual(len(codes), 3)
        for code in codes:
            self.assertTrue(access_invites.CODE_RE.fullmatch(code))
        # raw codes are not in the database
        with app.db() as c:
            stored = [r["code_hash"] for r in c.execute("SELECT code_hash FROM access_invites")]
        for code in codes:
            self.assertIn(access_invites.code_hash(code), stored)
            self.assertNotIn(code, stored)

    def test_human_redeem_sets_cookie_and_opens_landing(self):
        code = self._mint(1)[0]
        status, body, cookies = self._req("POST", "/api/v1/invite/redeem", {"code": code})
        self.assertEqual(status, 200, body)
        self.assertTrue(body.get("ok"))
        self.assertTrue(str(body.get("next") or "").endswith("/"))
        jar = self._cookie_from(cookies)
        self.assertIn("cs_invite=", jar)
        self.assertIn("cs_invited=1", jar)
        self.assertTrue(any("HttpOnly" in c and c.startswith("cs_invite=") for c in cookies))
        status, html, _ = self._req("GET", "/", cookie=jar)
        self.assertEqual(status, 200)
        self.assertIn("整理证据，对着标准岗位练习", html)
        self.assertNotIn("invite-go", html)
        # reuse rejected
        status, body, _ = self._req("POST", "/api/v1/invite/redeem", {"code": code})
        self.assertEqual(status, 403)
        self.assertEqual(body.get("error"), access_invites.GENERIC_FAIL)

    def test_agent_challenge_hmac_match_and_grant_url(self):
        code = self._mint(1)[0]
        status, ch, _ = self._req("POST", "/api/v1/invite/challenge", {})
        self.assertEqual(status, 200, ch)
        nonce = ch["nonce"]
        self.assertTrue(nonce)
        token = hmac.new(code.encode("utf-8"), nonce.encode("utf-8"), hashlib.sha256).hexdigest()
        status, matched, _ = self._req("POST", "/api/v1/invite/match", {
            "invite_code": code, "nonce": nonce, "token": token,
            "agent_info": {"name": "unit-agent"},
        })
        self.assertEqual(status, 200, matched)
        self.assertTrue(matched.get("ok"))
        url = matched["grant_url"]
        self.assertIn("/invite/grant?t=", url)
        ticket = parse_qs(urlparse(url).query).get("t", [""])[0]
        self.assertTrue(ticket)
        # open grant URL on the local server
        status, _, cookies = self._req("GET", "/invite/grant?t=" + ticket, follow=False)
        self.assertEqual(status, 302)
        jar = self._cookie_from(cookies)
        self.assertIn("cs_invite=", jar)
        status, html, _ = self._req("GET", "/", cookie=jar)
        self.assertEqual(status, 200)
        self.assertIn("整理证据，对着标准岗位练习", html)
        # ticket is single-use
        status, _, cookies2 = self._req("GET", "/invite/grant?t=" + ticket, follow=False)
        self.assertEqual(status, 302)
        fresh = [c for c in cookies2 if c.startswith("cs_invite=")]
        self.assertEqual(fresh, [])
        # invite cannot be matched again
        status, ch2, _ = self._req("POST", "/api/v1/invite/challenge", {})
        token2 = hmac.new(code.encode("utf-8"), ch2["nonce"].encode("utf-8"), hashlib.sha256).hexdigest()
        status, body, _ = self._req("POST", "/api/v1/invite/match", {
            "invite_code": code, "nonce": ch2["nonce"], "token": token2,
        })
        self.assertEqual(status, 403)
        self.assertEqual(body.get("error"), access_invites.GENERIC_FAIL)

    def test_bad_token_and_unknown_code_are_generic(self):
        code = self._mint(1)[0]
        status, ch, _ = self._req("POST", "/api/v1/invite/challenge", {})
        bad = "0" * 64
        status, body, _ = self._req("POST", "/api/v1/invite/match", {
            "invite_code": code, "nonce": ch["nonce"], "token": bad,
        })
        self.assertEqual(status, 403)
        self.assertEqual(body.get("error"), access_invites.GENERIC_FAIL)
        # nonce already consumed: even the correct token now fails
        status, ch2, _ = self._req("POST", "/api/v1/invite/challenge", {})
        token = hmac.new(code.encode("utf-8"), ch2["nonce"].encode("utf-8"), hashlib.sha256).hexdigest()
        # first, unknown code with a valid challenge
        status, ch3, _ = self._req("POST", "/api/v1/invite/challenge", {})
        fake = "CS-INVITE-ABCDEFGHJKLMNPQR"
        tok = hmac.new(fake.encode("utf-8"), ch3["nonce"].encode("utf-8"), hashlib.sha256).hexdigest()
        status, body, _ = self._req("POST", "/api/v1/invite/match", {
            "invite_code": fake, "nonce": ch3["nonce"], "token": tok,
        })
        self.assertEqual(status, 403)
        self.assertEqual(body.get("error"), access_invites.GENERIC_FAIL)
        # real code still unused, can redeem
        status, body, _ = self._req("POST", "/api/v1/invite/redeem", {"code": code})
        self.assertEqual(status, 200, body)

    def test_preview_without_grant_is_forbidden(self):
        status, body, _ = self._req("POST", "/api/auth/preview", {})
        self.assertEqual(status, 403)
        self.assertEqual(body.get("error"), "invite required")
        # with grant, preview works
        with app.db() as c:
            jar = access_invites.issue_test_grant(c)
        status, body, cookies = self._req("POST", "/api/auth/preview", {}, cookie=jar)
        self.assertEqual(status, 200, body)
        self.assertTrue(body.get("preview") or body.get("ok"))

    def test_html_pages_redirect_to_gate_without_grant(self):
        status, html, _ = self._req("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn("invite-go", html)
        self.assertIn("invite-snippet", html)
        self.assertIn("HMAC-SHA256", html)
        self.assertIn("/api/v1/invite/challenge", html)
        self.assertNotIn("hero-setup", html)
        for path in ("/workspace", "/jobs", "/jobs/se-backend", "/login", "/register"):
            status, _, _ = self._req("GET", path, follow=False)
            self.assertEqual(status, 302, path)
        status, locbody, headers = self._req("GET", "/workspace", follow=False)
        # Location points at the invite page
        # HTTPError for 302 with NoRedirect: check via a raw request
        req = urllib.request.Request(self.origin + "/jobs", method="GET")
        try:
            _opener(False).open(req, timeout=5)
            self.fail("expected redirect")
        except urllib.error.HTTPError as e:
            self.assertEqual(e.code, 302)
            self.assertTrue((e.headers.get("Location") or "").endswith("/invite"))

    def test_healthz_static_and_admin_stay_public(self):
        status, body, _ = self._req("GET", "/healthz")
        self.assertEqual(status, 200)
        self.assertTrue(body.get("ok"))
        status, _, _ = self._req("GET", "/static/mark.svg")
        self.assertEqual(status, 200)
        # admin still requires token; without one it is 403 admin, not a redirect to the gate
        status, html, _ = self._req("GET", "/admin", follow=False)
        self.assertEqual(status, 403)
        self.assertIn("Admin token required", html if isinstance(html, str) else "")

    def test_existing_session_does_not_bypass_gate(self):
        with app.db() as c:
            c.execute(
                "INSERT INTO users(email,pw,name,credits,is_preview,created_at) VALUES(?,?,?,?,1,?)",
                ("p_old@preview.invalid", "x", "OldPreview", 20, app.now()),
            )
            uid = int(c.execute("SELECT id FROM users WHERE email=?",
                                ("p_old@preview.invalid",)).fetchone()["id"])
            tok = "oldsess_" + os.urandom(6).hex()
            exp = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() + 86400))
            c.execute("INSERT INTO sessions(token,user_id,expires) VALUES(?,?,?)", (tok, uid, exp))
        status, _, _ = self._req("GET", "/workspace", cookie="cs_session=" + tok, follow=False)
        self.assertEqual(status, 302)
        status, body, _ = self._req("POST", "/api/auth/preview", {}, cookie="cs_session=" + tok)
        self.assertEqual(status, 403)

    def test_credit_redeem_route_untouched_and_still_needs_session(self):
        # /api/redeem is the credit-pack path, not the access gate
        status, body, _ = self._req("POST", "/api/redeem", {"code": "CS-ABC123"})
        self.assertEqual(status, 403)
        self.assertEqual(body.get("error"), "invite required")
        with app.db() as c:
            jar = access_invites.issue_test_grant(c)
        status, body, _ = self._req("POST", "/api/redeem", {"code": "CS-ABC123"}, cookie=jar)
        # granted but not signed in
        self.assertEqual(status, 401)


class AccessInviteUnitTest(unittest.TestCase):
    def test_code_shape_and_hmac(self):
        code = access_invites.mint_code()
        self.assertTrue(access_invites.CODE_RE.fullmatch(code))
        self.assertFalse(code.startswith("CS-SETUP-"))
        self.assertNotEqual(code[:3], "CS-") if False else self.assertTrue(code.startswith("CS-INVITE-"))
        nonce = "test-nonce"
        a = access_invites.hmac_token(code, nonce)
        b = hmac.new(code.encode("utf-8"), nonce.encode("utf-8"), hashlib.sha256).hexdigest()
        self.assertEqual(a, b)
        self.assertFalse(hmac.compare_digest(a, access_invites.hmac_token(code, "other")))

    def test_snippet_documents_the_algorithm(self):
        text = access_invites.agent_snippet("https://zhidaoflow.cn/career")
        self.assertIn("POST https://zhidaoflow.cn/career/api/v1/invite/challenge", text)
        self.assertIn("hex(HMAC-SHA256(key=UTF-8(invite_code), msg=UTF-8(nonce)))", text)
        self.assertIn("POST https://zhidaoflow.cn/career/api/v1/invite/match", text)
        self.assertIn("grant_url", text)


if __name__ == "__main__":
    unittest.main()
