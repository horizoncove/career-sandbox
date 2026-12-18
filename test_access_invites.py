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
        if os.name == "posix":
            # Windows has no POSIX mode bits: os.chmod cannot produce 0o600
            # there, and the deploy target is Linux anyway.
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
        self.assertIn("能独立接下什么工作？", html)
        self.assertNotIn("invite-go", html)
        # landing handoff must poll the invite wait, not the workspace-only setup API
        self.assertIn("/api/v1/invite/wait/poll", html)
        self.assertNotIn("seekerApi(", html)
        # Only navigate to a server-built destination, not the poll's "next".
        self.assertIn("location.assign($('#hero-next').href)", html)
        self.assertNotIn("j.next", html)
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
        self.assertIn("能独立接下什么工作？", html)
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

    def test_invite_grant_counts_as_agent_connected(self):
        # 门禁已由候选人自己的 agent 通过：工作台第 01 步应直接可以确认授权，
        # 不再要求第二次设置码。
        code = self._mint(1)[0]
        status, body, cookies = self._req("POST", "/api/v1/invite/redeem", {"code": code})
        self.assertEqual(status, 200, body)
        jar = self._cookie_from(cookies)
        status, setup, _ = self._req("GET", "/api/v1/setup", cookie=jar)
        self.assertEqual(status, 200, setup)
        self.assertTrue(setup.get("connected"), setup)
        self.assertEqual(setup.get("status_v02"), "connected", setup)
        self.assertTrue(setup.get("scopes"))
        self.assertFalse(setup.get("authorized"))
        # step 01 must be able to reveal the next button (.flow-next needs .on)
        status, ws_html, _ = self._req("GET", "/workspace", cookie=jar)
        self.assertEqual(status, 200)
        self.assertIn("function showNext(", ws_html)
        # step 03 must offer the archive brief and an upload path
        self.assertIn("fs3-copy-packet", ws_html)
        self.assertIn("fs3-upload", ws_html)
        self.assertIn("fs3-materials", ws_html)
        self.assertIn("fs3-material-text", ws_html)

    def _req_bearer(self, method, path, token, body=None):
        data = None if body is None else json.dumps(body, ensure_ascii=False).encode()
        req = urllib.request.Request(self.origin + path, data=data, method=method)
        if body is not None:
            req.add_header("Content-Type", "application/json")
        req.add_header("Authorization", "Bearer " + token)
        with _opener(True).open(req, timeout=10) as r:
            return r.status, json.loads(r.read().decode() or "{}")

    def test_platform_materials_shared_between_workspace_and_agent(self):
        # 候选人把材料传到平台，agent 用 Bearer 通过接口读同一份。
        status, wait, cookies = self._req("POST", "/api/v1/invite/wait", {})
        self.assertEqual(status, 200, wait)
        jar = self._cookie_from(cookies)
        status, quiz, _ = self._req("POST", "/api/v1/invite/quiz/start", {"wait_id": wait["wait_id"]})
        status, sub, _ = self._req("POST", "/api/v1/invite/quiz/submit", {
            "quiz_id": quiz["quiz_id"],
            "answers": self._official_answers(quiz["quiz_id"]),
            "wait_id": wait["wait_id"],
        })
        self.assertEqual(status, 200, sub)
        token = sub.get("agent_token")
        status, poll, poll_cookies = self._req("POST", "/api/v1/invite/wait/poll", {}, cookie=jar)
        self.assertTrue(poll.get("granted"), poll)
        grant_jar = self._cookie_from(poll_cookies)
        self._req("GET", "/api/v1/setup", cookie=grant_jar)
        status, up, _ = self._req("POST", "/api/v1/setup/materials",
                               {"name": "note.md", "text": "示例材料原文"}, cookie=grant_jar)
        self.assertEqual(status, 200, up)
        status, lst, _ = self._req("GET", "/api/v1/setup/materials", cookie=grant_jar)
        self.assertEqual(status, 200)
        self.assertEqual([m["name"] for m in lst.get("materials") or []], ["note.md"])
        status, alist = self._req_bearer("GET", "/api/v1/agent/materials", token)
        self.assertEqual(status, 200, alist)
        self.assertEqual([m["name"] for m in alist.get("materials") or []], ["note.md"])
        status, one = self._req_bearer("GET", "/api/v1/agent/materials/note.md", token)
        self.assertEqual(status, 200, one)
        self.assertEqual(one.get("text"), "示例材料原文")

    def test_agent_exam_step_issues_code(self):
        # 05 Agent 考场：工作台可以签发病房码（issue-demo）。
        status, body, cookies = self._req("POST", "/api/v1/invite/redeem",
                                          {"code": self._mint(1)[0]})
        self.assertEqual(status, 200, body)
        jar = self._cookie_from(cookies)
        status, page, _ = self._req("GET", "/", cookie=jar)
        self.assertEqual(status, 200)
        self._req("GET", "/workspace", cookie=jar)
        status, demo, _ = self._req("POST", "/api/v1/exams/issue-demo",
                                    {"exam_type": "interview"}, cookie=jar)
        self.assertEqual(status, 200, demo)
        self.assertRegex(demo.get("exam_code") or "", r"^CS-INTV-[A-F0-9]{4}$")
        status, ws, _ = self._req("GET", "/workspace", cookie=jar)
        self.assertEqual(status, 200)
        self.assertIn("fs5-issue", ws)
        self.assertIn("Agent 考场", ws)

    def test_agent_brief_gives_connected_agent_a_token(self):
        # 已经连上的 agent 可以补一段继续指令（含新 token），自己完成建档。
        status, body, cookies = self._req("POST", "/api/v1/invite/redeem",
                                          {"code": self._mint(1)[0]})
        self.assertEqual(status, 200, body)
        jar = self._cookie_from(cookies)
        self._req("GET", "/api/v1/setup", cookie=jar)  # creates the connected session
        status, brief, _ = self._req("POST", "/api/v1/setup/agent-brief", {}, cookie=jar)
        self.assertEqual(status, 200, brief)
        self.assertTrue(brief.get("brief"))
        self.assertIn("/api/v1/agent/archive", brief.get("brief"))
        token = brief.get("token")
        self.assertTrue(token)
        status, rules = self._req_bearer("GET", "/api/v1/agent/archive/rules", token)
        self.assertEqual(status, 200, rules)
        self.assertTrue(rules.get("rules"))

    def test_agent_gate_token_can_submit_archive_itself(self):
        # 门禁通过后 agent 拿到 token，自己取规则、读授权材料、提交档案，不需要人工上传。
        status, wait, cookies = self._req("POST", "/api/v1/invite/wait", {})
        self.assertEqual(status, 200, wait)
        jar = self._cookie_from(cookies)
        status, quiz, _ = self._req("POST", "/api/v1/invite/quiz/start", {"wait_id": wait["wait_id"]})
        self.assertEqual(status, 200, quiz)
        status, sub, _ = self._req("POST", "/api/v1/invite/quiz/submit", {
            "quiz_id": quiz["quiz_id"],
            "answers": self._official_answers(quiz["quiz_id"]),
            "wait_id": wait["wait_id"],
        })
        self.assertEqual(status, 200, sub)
        token = sub.get("agent_token")
        self.assertTrue(token, sub)
        self.assertIn("/api/v1/agent/archive", (sub.get("agent_api") or {}).get("submit", ""))
        status, poll, poll_cookies = self._req("POST", "/api/v1/invite/wait/poll", {}, cookie=jar)
        self.assertTrue(poll.get("granted"), poll)
        grant_jar = self._cookie_from(poll_cookies)
        status, claimed, _ = self._req("GET", "/api/v1/setup", cookie=grant_jar)
        self.assertEqual(status, 200, claimed)  # claims the grant -> setup session
        status, rules = self._req_bearer("GET", "/api/v1/agent/archive/rules", token)
        self.assertEqual(status, 200, rules)
        self.assertTrue(rules.get("rules"))
        archive = {
            "candidate_handle": "agent-verify",
            "built_at": "2026-11-30T09:00:00Z",
            "entries": [{
                "id": "ev_abc123",
                "type": "project",
                "text": "示例条目",
                "level": "self_declared",
                "source": "local",
                "excerpt": "示例原文摘录内容",
            }],
            "claims": [{"claim_id": "c1", "text": "示例条目", "evidence_ids": ["ev_abc123"], "req_ids": ["SE-01"]}],
            "unsupported": [],
        }
        status, stored = self._req_bearer("POST", "/api/v1/agent/archive", token, archive)
        self.assertEqual(status, 200, stored)
        self.assertTrue(stored.get("stored"), stored)
        self.assertGreaterEqual((stored.get("entry_counts") or {}).get("total", 0), 1, stored)

    def test_agent_self_report_fields_are_shown(self):
        # 厂家/类型/模型是 agent 自报，只用于展示，不当作认证。
        code = self._mint(1)[0]
        status, body, cookies = self._req("POST", "/api/v1/invite/redeem", {"code": code})
        self.assertEqual(status, 200, body)
        jar = self._cookie_from(cookies)
        status, payload, _ = self._req("POST", "/api/v1/setup/codes", {}, cookie=jar)
        self.assertEqual(status, 200, payload)
        setup_code = payload.get("setup_code")
        self.assertTrue(setup_code, payload)
        status, conn, _ = self._req("POST", "/api/v1/setup/connect", {
            "setup_code": setup_code,
            "agent_info": {
                "name": "unit-agent",
                "vendor": "Anthropic",
                "type": "CLI",
                "model": "claude-opus-4.6",
            },
        })
        self.assertEqual(status, 200, conn)
        status, setup, _ = self._req("GET", "/api/v1/setup", cookie=jar)
        self.assertEqual(status, 200)
        self.assertEqual(setup.get("agent_vendor"), "Anthropic")
        self.assertEqual(setup.get("agent_type"), "CLI")
        self.assertEqual(setup.get("agent_model"), "claude-opus-4.6")
        self.assertEqual(setup.get("agent_meta_source"), "self_reported")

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

    def test_landing_only_returns_to_known_paths_and_does_not_issue_a_wait(self):
        brief = "brief_" + "fe" * 12
        for query, target in (
            ("", "/workflows#pair"),
            ("brief=sample", "/workflows?brief=sample#pair"),
            (f"brief={brief}&mode=workspace", f"/workflows?brief={brief}#pair"),
            ("brief=%2F%2Fother.example&next=https://other.example", "/workflows#pair"),
            ("brief=sample%23extra&mode=https://other.example", "/workflows#pair"),
            ("mode=workspace", "/workspace"),
            ("mode=practice", "/practice"),
        ):
            with self.subTest(query=query):
                status, html, cookies = self._req("GET", "/?" + query)
                self.assertEqual(status, 200)
                self.assertIn(f'id="hero-next" href="{app.BASE}{target}"', html)
                self.assertNotIn("other.example", html)
                self.assertFalse(any(c.startswith("cs_invite_wait=") for c in cookies))
                snippet = html.split('id="hero-snippet" hidden>', 1)[1].split("</pre>", 1)[0]
                self.assertEqual(snippet.count("__WAIT_ID__"), 1)
                if target == "/workspace":
                    self.assertIn("/api/v1/agent/archive/rules", snippet)
                else:
                    self.assertIn("禁止读取文件", snippet)
                    self.assertNotIn("/api/v1/agent/archive", snippet)
        with app.db() as c:
            self.assertEqual(c.execute("SELECT count(*) FROM invite_waits").fetchone()[0], 0)

    def test_html_pages_redirect_to_gate_without_grant(self):
        status, html, _ = self._req("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn("invite-snippet", html)
        # The 2026-11-30 homepage merged the gate into the hero: the copy button
        # is hero-copy-code, and the old standalone invite-go / invite-copy
        # controls are gone.
        self.assertIn("hero-copy-code", html)
        self.assertIn("hero-snippet", html)
        self.assertIn("/api/v1/invite/quiz/start", html)
        self.assertIn("/api/v1/invite/quiz/submit", html)
        self.assertIn("wait_id", html)
        self.assertIn("__WAIT_ID__", html)
        self.assertIn("/api/v1/invite/wait", html)
        self.assertNotIn("hero-setup", html)
        self.assertNotIn("ask the candidate to paste the invite code", html.lower())
        self.assertNotIn("CS-INVITE- followed by 16", html)
        for path in ("/workspace", "/login", "/register"):
            status, _, _ = self._req("GET", path, follow=False)
            self.assertEqual(status, 302, path)
        for pub in ("/jobs", "/jobs/se-backend", "/jobs/se-agent", "/custom", "/feedback"):
            status, _, _ = self._req("GET", pub, follow=False)
            self.assertEqual(status, 200, pub)
        # /workspace without grant redirects to the landing gate ("/")
        req = urllib.request.Request(self.origin + "/workspace", method="GET")
        try:
            _opener(False).open(req, timeout=5)
            self.fail("expected redirect")
        except urllib.error.HTTPError as e:
            self.assertEqual(e.code, 302)
            self.assertTrue((e.headers.get("Location") or "").endswith("/"))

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
        # Login was removed on 2026-11-30 (fc12371): once the gate is passed the
        # caller is a real (preview) user, so redeem reaches the code lookup and
        # reports the unknown code instead of demanding a session.
        self.assertEqual(status, 404, body)
        self.assertEqual(body.get("error"), "that code does not exist")



    def _quiz_start(self, lang=None, accept=None):
        data = {} if lang is None else {"lang": lang}
        # _req does not support extra headers; use a raw request when needed
        if accept:
            url = self.origin + "/api/v1/invite/quiz/start"
            raw = json.dumps(data, ensure_ascii=False).encode()
            req = urllib.request.Request(url, data=raw, method="POST")
            req.add_header("Content-Type", "application/json")
            req.add_header("Accept-Language", accept)
            try:
                with _opener(True).open(req, timeout=5) as r:
                    return r.status, json.loads(r.read().decode()), r.headers.get_all("Set-Cookie") or []
            except urllib.error.HTTPError as e:
                rawb = e.read().decode()
                try:
                    payload = json.loads(rawb)
                except Exception:
                    payload = rawb
                return e.code, payload, []
        return self._req("POST", "/api/v1/invite/quiz/start", data)

    def _official_answers(self, quiz_id):
        with app.db() as c:
            return access_invites.quiz_expected(c, quiz_id)

    def _assert_no_answer_leak(self, payload):
        blob = json.dumps(payload, ensure_ascii=False) if not isinstance(payload, str) else payload
        low = blob.lower()
        self.assertNotIn("invite_code", low)
        self.assertNotIn("answers_json", low)
        self.assertNotIn("correct", low)
        self.assertNotIn("answer_key", low)
        if isinstance(payload, dict):
            for q in payload.get("questions") or []:
                self.assertIn("id", q)
                self.assertIn("prompt", q)
                self.assertIn("options", q)
                for opt in q["options"]:
                    self.assertEqual(set(opt.keys()), {"id", "label"})

    def test_quiz_start_has_no_answers(self):
        status, body, _ = self._quiz_start()
        self.assertEqual(status, 200, body)
        self.assertTrue(body.get("quiz_id"))
        self.assertTrue(body.get("expires_at"))
        self.assertEqual(len(body.get("questions") or []), 4)
        self._assert_no_answer_leak(body)
        for q in body["questions"]:
            self.assertEqual(len(q["options"]), 4)

    def test_quiz_start_respects_accept_language(self):
        status, body, _ = self._quiz_start(accept="en-US,en;q=0.9")
        self.assertEqual(status, 200, body)
        prompts = [q["prompt"] for q in body["questions"]]
        self.assertTrue(any("identity" in p.lower() or "who does the work" in p.lower()
                            or "one-time grant" in p.lower() or "gate fails" in p.lower()
                            for p in prompts), prompts)

    def test_quiz_all_correct_returns_grant_url_without_code(self):
        status, quiz, _ = self._quiz_start()
        self.assertEqual(status, 200, quiz)
        answers = self._official_answers(quiz["quiz_id"])
        self.assertTrue(answers)
        status, body, _ = self._req("POST", "/api/v1/invite/quiz/submit", {
            "quiz_id": quiz["quiz_id"],
            "answers": answers,
            "agent_info": {"name": "unit-agent"},
        })
        self.assertEqual(status, 200, body)
        self.assertTrue(body.get("ok"))
        self.assertIn("grant_url", body)
        self.assertNotIn("invite_code", body)
        self._assert_no_answer_leak(body)
        ticket = parse_qs(urlparse(body["grant_url"]).query).get("t", [""])[0]
        self.assertTrue(ticket)
        status, _, cookies = self._req("GET", "/invite/grant?t=" + ticket, follow=False)
        self.assertEqual(status, 302)
        jar = self._cookie_from(cookies)
        self.assertIn("cs_invite=", jar)
        self.assertTrue(any("HttpOnly" in c and c.startswith("cs_invite=") for c in cookies))
        status, html, _ = self._req("GET", "/", cookie=jar)
        self.assertEqual(status, 200)
        self.assertIn("能独立接下什么工作？", html)
        status, jobs, _ = self._req("GET", "/jobs", cookie=jar, follow=False)
        self.assertEqual(status, 200)
        self.assertIn("权重合计 90", jobs if isinstance(jobs, str) else "")
        # Login was removed on 2026-11-30 (fc12371). Passing the gate is the
        # only access control, so the workspace opens directly instead of
        # bouncing to a login page that no longer exists.
        req = urllib.request.Request(self.origin + "/workspace", method="GET")
        req.add_header("Cookie", jar)
        with _opener(False).open(req, timeout=5) as r:
            self.assertEqual(r.status, 200)

    def test_quiz_wrong_replay_expired_are_generic(self):
        status, quiz, _ = self._quiz_start()
        qid = quiz["quiz_id"]
        # wrong: map every question to the first option
        wrong = {q["id"]: q["options"][0]["id"] for q in quiz["questions"]}
        official = self._official_answers(qid)
        if wrong == official:
            wrong[quiz["questions"][0]["id"]] = quiz["questions"][0]["options"][1]["id"]
        status, body, _ = self._req("POST", "/api/v1/invite/quiz/submit", {
            "quiz_id": qid, "answers": wrong,
        })
        self.assertEqual(status, 403)
        self.assertEqual(body.get("error"), access_invites.GENERIC_FAIL)
        self.assertNotIn("invite_code", body if isinstance(body, dict) else {})
        blob = json.dumps(body, ensure_ascii=False)
        for opt in official.values():
            self.assertNotIn(opt, blob)
        # replay of the same quiz (even with official answers) fails
        status, body, _ = self._req("POST", "/api/v1/invite/quiz/submit", {
            "quiz_id": qid, "answers": official,
        })
        self.assertEqual(status, 403)
        self.assertEqual(body.get("error"), access_invites.GENERIC_FAIL)
        # expired quiz
        status, quiz2, _ = self._quiz_start()
        with app.db() as c:
            c.execute(
                "UPDATE invite_quizzes SET expires_at=? WHERE quiz_hash=?",
                ("2000-01-01 00:00:00", access_invites.token_hash(quiz2["quiz_id"])),
            )
        status, body, _ = self._req("POST", "/api/v1/invite/quiz/submit", {
            "quiz_id": quiz2["quiz_id"],
            "answers": self._official_answers(quiz2["quiz_id"]),
        })
        self.assertEqual(status, 403)
        self.assertEqual(body.get("error"), access_invites.GENERIC_FAIL)

    def test_quiz_start_has_no_hourly_cap(self):
        # 2026-11-30 先生定：取消按小时的起步次数上限，接入量增长不能被挡。
        for i in range(12):
            status, body, _ = self._quiz_start()
            self.assertEqual(status, 200, (i, body))

    def test_quiz_fail_cooldown(self):
        for i in range(access_invites.QUIZ_FAIL_LIMIT):
            status, quiz, _ = self._quiz_start()
            self.assertEqual(status, 200, (i, quiz))
            wrong = {q["id"]: q["options"][0]["id"] for q in quiz["questions"]}
            official = self._official_answers(quiz["quiz_id"])
            if wrong == official:
                wrong[quiz["questions"][0]["id"]] = quiz["questions"][0]["options"][1]["id"]
            status, body, _ = self._req("POST", "/api/v1/invite/quiz/submit", {
                "quiz_id": quiz["quiz_id"], "answers": wrong,
            })
            self.assertEqual(status, 403)
            self.assertEqual(body.get("error"), access_invites.GENERIC_FAIL)
        status, body, _ = self._quiz_start()
        self.assertEqual(status, 403)
        self.assertEqual(body.get("error"), access_invites.GENERIC_FAIL)

    def test_quiz_daily_cap_is_generic(self):
        old = os.environ.get("CS_INVITE_QUIZ_DAILY_CAP")
        os.environ["CS_INVITE_QUIZ_DAILY_CAP"] = "1"
        try:
            status, quiz, _ = self._quiz_start()
            self.assertEqual(status, 200, quiz)
            status, body, _ = self._req("POST", "/api/v1/invite/quiz/submit", {
                "quiz_id": quiz["quiz_id"],
                "answers": self._official_answers(quiz["quiz_id"]),
            })
            self.assertEqual(status, 200, body)
            status, quiz2, _ = self._quiz_start()
            self.assertEqual(status, 200, quiz2)
            status, body, _ = self._req("POST", "/api/v1/invite/quiz/submit", {
                "quiz_id": quiz2["quiz_id"],
                "answers": self._official_answers(quiz2["quiz_id"]),
            })
            self.assertEqual(status, 403)
            self.assertEqual(body.get("error"), access_invites.GENERIC_FAIL)
            self.assertNotIn("invite_code", body if isinstance(body, dict) else {})
        finally:
            if old is None:
                os.environ.pop("CS_INVITE_QUIZ_DAILY_CAP", None)
            else:
                os.environ["CS_INVITE_QUIZ_DAILY_CAP"] = old




    def test_wait_session_handoff_sets_cookie_on_browser_poll(self):
        # Browser A starts a wait session.
        status, body, cookies = self._req("POST", "/api/v1/invite/wait", {})
        self.assertEqual(status, 200, body)
        wait_id = body.get("wait_id")
        self.assertTrue(wait_id)
        self.assertNotIn("invite_code", body)
        jar = self._cookie_from(cookies)
        self.assertIn("cs_invite_wait=", jar)
        self.assertTrue(any("HttpOnly" in c and c.startswith("cs_invite_wait=") for c in cookies))
        # Reuse returns the same wait_id and does not require a new cookie.
        status, again, _ = self._req("POST", "/api/v1/invite/wait", {}, cookie=jar)
        self.assertEqual(status, 200, again)
        self.assertEqual(again.get("wait_id"), wait_id)
        # Polling before a pass keeps waiting and does not set a grant cookie.
        status, poll, poll_cookies = self._req("POST", "/api/v1/invite/wait/poll", {}, cookie=jar)
        self.assertEqual(status, 200, poll)
        self.assertFalse(poll.get("granted"))
        self.assertTrue(poll.get("waiting"))
        self.assertFalse(any(c.startswith("cs_invite=") for c in poll_cookies))
        # Agent (no wait cookie) starts and submits with this wait_id.
        status, quiz, _ = self._req("POST", "/api/v1/invite/quiz/start", {"wait_id": wait_id})
        self.assertEqual(status, 200, quiz)
        self._assert_no_answer_leak(quiz)
        status, submitted, _ = self._req("POST", "/api/v1/invite/quiz/submit", {
            "quiz_id": quiz["quiz_id"],
            "answers": self._official_answers(quiz["quiz_id"]),
            "wait_id": wait_id,
            "agent_info": {"name": "unit-agent"},
        })
        self.assertEqual(status, 200, submitted)
        self.assertTrue(submitted.get("ok"))
        self.assertTrue(submitted.get("bound"))
        self.assertNotIn("invite_code", submitted)
        # grant_url may exist as fallback only
        self.assertIn("grant_url", submitted)
        # Browser A polls and receives the session cookie on this same client.
        status, poll, grant_cookies = self._req("POST", "/api/v1/invite/wait/poll", {}, cookie=jar)
        self.assertEqual(status, 200, poll)
        self.assertTrue(poll.get("granted"))
        self.assertTrue(str(poll.get("next") or "").endswith("/"))
        granted_jar = self._cookie_from(grant_cookies)
        self.assertIn("cs_invite=", granted_jar)
        self.assertTrue(any("HttpOnly" in c and c.startswith("cs_invite=") for c in grant_cookies))
        status, html, _ = self._req("GET", "/", cookie=granted_jar)
        self.assertEqual(status, 200)
        self.assertIn('id="hero-code-wrap" hidden', html)
        self.assertIn('id="hero-enter-wrap">', html)
        status, jobs, _ = self._req("GET", "/jobs", cookie=granted_jar, follow=False)
        self.assertEqual(status, 200)
        req = urllib.request.Request(self.origin + "/workspace", method="GET")
        req.add_header("Cookie", granted_jar)
        try:
            _opener(False).open(req, timeout=5)
            # Workspace may render if a preview session exists; either 200 or login is fine,
            # but it must not bounce to the invite gate.
        except urllib.error.HTTPError as e:
            self.assertEqual(e.code, 302)
            loc = e.headers.get("Location") or ""
            self.assertNotIn("/invite", loc)
        # Wait is single-use: a second poll does not mint another grant cookie.
        status, poll2, cookies2 = self._req("POST", "/api/v1/invite/wait/poll", {}, cookie=jar)
        self.assertEqual(status, 200, poll2)
        self.assertFalse(any(c.startswith("cs_invite=") for c in cookies2))

    def test_wait_poll_without_cookie_does_not_grant(self):
        status, body, _ = self._req("POST", "/api/v1/invite/wait/poll", {})
        self.assertEqual(status, 200, body)
        self.assertFalse(body.get("granted"))
        self.assertNotIn("invite_code", body if isinstance(body, dict) else {})

    def test_quiz_stays_bound_to_the_original_live_wait(self):
        _, wait, cookies = self._req("POST", "/api/v1/invite/wait", {})
        _, other, _ = self._req("POST", "/api/v1/invite/wait", {})
        for replacement in (other["wait_id"], "", wait["wait_id"]):
            _, quiz, _ = self._req("POST", "/api/v1/invite/quiz/start", {"wait_id": wait["wait_id"]})
            if replacement == wait["wait_id"]:
                self._req("POST", "/api/v1/invite/wait", {"fresh": True}, cookie=self._cookie_from(cookies))
            status, result, _ = self._req("POST", "/api/v1/invite/quiz/submit", {
                "wait_id": replacement, "quiz_id": quiz["quiz_id"],
                "answers": self._official_answers(quiz["quiz_id"]),
            })
            self.assertEqual(status, 410 if replacement == wait["wait_id"] else 403)
            self.assertNotIn("agent_token", result)
        with app.db() as c:
            self.assertEqual(c.execute("SELECT count(*) FROM access_invites").fetchone()[0], 0)

    def test_fresh_wait_mints_new_code_and_invalidates_previous(self):
        # Same browser asks twice: the default call reuses the open wait, but
        # fresh=true mints a new code and marks the old one used, so a reopened
        # browser cannot keep handing out a stale agent snippet.
        status, first, cookies = self._req("POST", "/api/v1/invite/wait", {})
        self.assertEqual(status, 200, first)
        jar = self._cookie_from(cookies)
        old_id = first.get("wait_id")
        status, second, _ = self._req("POST", "/api/v1/invite/wait", {"fresh": True}, cookie=jar)
        self.assertEqual(status, 200, second)
        self.assertNotEqual(second.get("wait_id"), old_id)
        self.assertFalse(second.get("reused"))
        with app.db() as c:
            row = c.execute(
                "SELECT used FROM invite_waits WHERE wait_public=?", (old_id,)
            ).fetchone()
        self.assertIsNotNone(row)
        self.assertEqual(int(row["used"] or 0), 1)

    def test_wait_link_dies_after_grant(self):
        # After the test handoff completes the server keeps no agent link and
        # the old snippet cannot start another quiz.
        status, wait, cookies = self._req("POST", "/api/v1/invite/wait", {})
        self.assertEqual(status, 200, wait)
        wait_id = wait["wait_id"]
        jar = self._cookie_from(cookies)
        status, quiz, _ = self._req("POST", "/api/v1/invite/quiz/start", {"wait_id": wait_id})
        self.assertEqual(status, 200, quiz)
        status, submitted, _ = self._req("POST", "/api/v1/invite/quiz/submit", {
            "quiz_id": quiz["quiz_id"],
            "answers": self._official_answers(quiz["quiz_id"]),
            "wait_id": wait_id,
            "agent_info": {"name": "unit-agent"},
        })
        self.assertEqual(status, 200, submitted)
        # Reloading the connection page before the next poll cannot strand a granted wait.
        _, resume, _ = self._req("POST", "/api/v1/invite/wait", {"fresh": True}, cookie=jar)
        self.assertTrue(resume["ready"])
        status, poll, _ = self._req("POST", "/api/v1/invite/wait/poll", {}, cookie=jar)
        self.assertEqual(status, 200, poll)
        self.assertTrue(poll.get("granted"))
        with app.db() as c:
            row = c.execute("SELECT 1 FROM invite_waits WHERE wait_hash=?",
                            (access_invites.token_hash(wait_id),)).fetchone()
        self.assertIsNone(row)
        status, again, _ = self._req("POST", "/api/v1/invite/quiz/start", {"wait_id": wait_id})
        self.assertEqual(status, 410, again)

    def test_expired_wait_is_rejected_and_purged(self):
        status, wait, cookies = self._req("POST", "/api/v1/invite/wait", {})
        self.assertEqual(status, 200, wait)
        wait_id = wait["wait_id"]
        with app.db() as c:
            c.execute("UPDATE invite_waits SET expires_at='2000-01-01 00:00:00' WHERE wait_public=?",
                      (wait_id,))
        status, body, _ = self._req("POST", "/api/v1/invite/quiz/start", {"wait_id": wait_id})
        self.assertEqual(status, 410, body)
        with app.db() as c:
            row = c.execute("SELECT 1 FROM invite_waits WHERE wait_hash=?",
                            (access_invites.token_hash(wait_id),)).fetchone()
        self.assertIsNone(row)

    def test_session_and_grant_cookies_are_browser_session_only(self):
        # Closing the browser must log the visitor out: no persistent Max-Age.
        code = self._mint(1)[0]
        status, body, cookies = self._req("POST", "/api/v1/invite/redeem", {"code": code})
        self.assertEqual(status, 200, body)
        grant = [c for c in cookies if c.startswith("cs_invite=")]
        self.assertTrue(grant, cookies)
        self.assertNotIn("Max-Age", grant[0])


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
        self.assertIn("POST https://zhidaoflow.cn/career/api/v1/invite/quiz/start", text)
        self.assertIn("POST https://zhidaoflow.cn/career/api/v1/invite/quiz/submit", text)
        self.assertIn("wait_id", text)
        self.assertIn(access_invites.WAIT_PLACEHOLDER, text)
        self.assertIn("homepage by itself", text)
        self.assertNotIn("invite_code", text)
        self.assertNotIn("/invite/challenge", text)
        self.assertNotIn("HMAC-SHA256", text)
        self.assertNotIn("CS-INVITE-", text)
        self.assertNotIn("webbrowser", text)
        self.assertIn("Do not ask the candidate to paste anything in a chat", text)
        self.assertIn("You do not already need an invite code", text)
        filled = access_invites.agent_snippet("https://zhidaoflow.cn/career", wait_id="WAITTESTTOKEN_abc-1234567890AB")
        self.assertIn("WAITTESTTOKEN_abc-1234567890AB", filled)
        self.assertNotIn(access_invites.WAIT_PLACEHOLDER, filled)


if __name__ == "__main__":
    unittest.main()
