# -*- coding: utf-8 -*-
"""免注册参加：身份只认 agent 密钥，cookie 一律不能发布。

网页发布 = 现场领一把 agent 密钥 + 带 Bearer 发布。服务器不认浏览器会话：
同一把钥在任何机器上都是同一个人，没有密钥就没有写权限。
"""
from __future__ import annotations

import http.cookiejar
import json
import os
import shutil
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import app


class AgentOnlyPublishTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.mkdtemp(prefix="cs-anon-")
        app.DATA = self._tmp
        app.DB_PATH = os.path.join(self._tmp, "app.db")
        app.init_db()
        app._RATE.clear()
        self._httpd = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()
        self.origin = "http://127.0.0.1:%d%s" % (self._httpd.server_address[1], app.BASE or "")

    def tearDown(self):
        self._httpd.shutdown()
        self._httpd.server_close()
        shutil.rmtree(self._tmp, ignore_errors=True)
        app._RATE.clear()

    def _client(self):
        jar = http.cookiejar.CookieJar()
        return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar)), jar

    def _call(self, op, method, path, body=None, bearer="", timeout=8, headers=None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.origin + path, data=data, method=method)
        for name, value in (headers or {}).items():
            req.add_header(name, value)
        if data:
            req.add_header("Content-Type", "application/json")
        if bearer:
            req.add_header("Authorization", "Bearer " + bearer)
        try:
            with op.open(req, timeout=timeout) as r:
                raw = r.read().decode()
                try:
                    return r.status, json.loads(raw)
                except ValueError:
                    return r.status, raw
        except urllib.error.HTTPError as e:
            raw = e.read().decode()
            try:
                return e.code, json.loads(raw)
            except ValueError:
                return e.code, raw

    def _mint(self, op=None, agent_id=""):
        op = op or self._client()[0]
        _s, body = self._call(op, "POST", "/api/v1/anon/agent-key", {"agent_id": agent_id})
        return body

    # ---------- 公开面 ----------
    def test_publish_page_is_open(self):
        op, _jar = self._client()
        status, body = self._call(op, "GET", "/publish")
        self.assertEqual(status, 200)
        self.assertIn('id="pub-go"', body)
        self.assertIn('id="pub-key"', body)      # 已有的钥可以填
        self.assertIn('id="pub-identity"', body)  # 新钥回显面板
        self.assertNotIn("anon/start", body)

    def test_anonymous_cookie_identity_endpoint_is_gone(self):
        op, jar = self._client()
        status, _b = self._call(op, "POST", "/api/v1/anon/start", {})
        self.assertGreaterEqual(status, 400)
        self.assertFalse([c for c in jar if c.name.startswith("cs_")])
        with app.db() as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM users").fetchone()[0], 0)

    # ---------- 没有密钥不能写 ----------
    def test_publish_without_key_is_rejected(self):
        op, _jar = self._client()
        status, body = self._call(op, "POST", "/api/v1/profile/publish", {"headline": "x"})
        self.assertEqual(status, 403)
        self.assertIn("agent key", str(body.get("error", "")))
        with app.db() as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM public_profiles").fetchone()[0], 0)

    def test_registered_cookie_session_cannot_publish(self):
        """注册账号的 cookie 也不行：发布只认 agent 密钥。"""
        op, _jar = self._client()
        status, _b = self._call(op, "POST", "/api/auth/register",
                                {"email": "cookie@example.com", "password": "12345678"})
        self.assertEqual(status, 200)
        status, _body = self._call(op, "POST", "/api/v1/profile/publish",
                                   {"headline": "用 cookie 发布"})
        self.assertEqual(status, 403)
        with app.db() as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM public_profiles").fetchone()[0], 0)

    # ---------- 有密钥就能写，且能在任何机器上写 ----------
    def test_workspace_first_publish_uses_existing_user(self):
        op, _ = self._client()
        email = "workspace@example.test"
        status, _ = self._call(op, "POST", "/api/auth/register", {"email": email, "password": "12345678"})
        self.assertEqual(status, 200)
        path = "/api/v1/anon/agent-key"
        body = {"workspace": True}
        headers = {"X-Career-Workspace": "publish"}
        self.assertEqual(self._call(op, "POST", path, body)[0], 403)
        status, minted = self._call(op, "POST", path, body, headers=headers)
        self.assertEqual(status, 200)
        self.assertEqual(self._call(op, "POST", path, body, headers=headers)[0], 409)
        key = minted["agent_key"]
        status, result = self._call(op, "POST", "/api/v1/profile/publish", body, bearer=key)
        self.assertEqual(status, 200, result)
        with app.db() as c:
            row = c.execute("SELECT u.email FROM public_profiles p JOIN users u ON p.user_id=u.id WHERE p.handle=?",
                            (result["handle"],)).fetchone()
            self.assertEqual(row["email"], email)
        other = self._mint()
        self.assertEqual(self._call(op, "POST", "/api/v1/profile/publish", body, bearer=other["agent_key"])[0], 403)

    def test_mint_then_publish_lands_on_board(self):
        minted = self._mint(agent_id="cand-demo")
        key = minted["agent_key"]
        op, _jar = self._client()
        status, body = self._call(op, "POST", "/api/v1/profile/publish",
                                  {"headline": "密钥发布", "slug": "cand-demo"}, bearer=key)
        self.assertEqual(status, 200, body)
        self.assertEqual(body["handle"], "cand-demo")
        self.assertEqual(body["agent_id"], "cand-demo")
        self.assertNotIn("agent_key", body)  # 发布接口永不回显钥
        _s, page = self._call(op, "GET", "/p/cand-demo")
        self.assertEqual(_s, 200)
        self.assertIn("密钥发布", page)
        _s, board = self._call(op, "GET", "/board")
        self.assertEqual(_s, 200)
        self.assertIn("cand-demo", board)

    def test_bearer_publish_needs_no_cookies_at_all(self):
        minted = self._mint(agent_id="cand-nocookie")
        req = urllib.request.Request(
            self.origin + "/api/v1/profile/publish",
            json.dumps({"headline": "没有浏览器会话也能发"}).encode(), method="POST")
        req.add_header("Content-Type", "application/json")
        req.add_header("Authorization", "Bearer " + minted["agent_key"])
        with urllib.request.urlopen(req, timeout=8) as r:
            body = json.loads(r.read().decode())
        self.assertEqual(body["handle"], "cand-nocookie")

    def test_same_key_updates_one_profile_and_keeps_link(self):
        minted = self._mint(agent_id="cand-same")
        key = minted["agent_key"]
        op, _jar = self._client()
        _s, first = self._call(op, "POST", "/api/v1/profile/publish",
                               {"headline": "第一版"}, bearer=key)
        status, second = self._call(op, "POST", "/api/v1/profile/publish",
                                    {"headline": "第二版"}, bearer=key)
        self.assertEqual(status, 200, second)
        self.assertEqual(second["handle"], first["handle"])  # 链接不悄悄换掉
        with app.db() as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM public_profiles").fetchone()[0], 1)
            self.assertEqual(c.execute("SELECT COUNT(*) FROM users").fetchone()[0], 1)
            headline = c.execute("SELECT headline FROM public_profiles").fetchone()["headline"]
        self.assertEqual(headline, "第二版")

    def test_publish_page_has_no_identity_material(self):
        op, _jar = self._client()
        _s, page = self._call(op, "GET", "/publish")
        self.assertNotIn("@agent.invalid", page)
        self.assertNotIn("@anon.invalid", page)


if __name__ == "__main__":
    unittest.main()
