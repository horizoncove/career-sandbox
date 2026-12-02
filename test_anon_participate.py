# -*- coding: utf-8 -*-
"""免注册参加：匿名身份 + 发布 + 上榜，全程没有账号表单。"""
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


class AnonParticipateTest(unittest.TestCase):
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

    def _call(self, op, method, path, body=None, timeout=8):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.origin + path, data=data, method=method)
        if data:
            req.add_header("Content-Type", "application/json")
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

    def test_publish_page_is_open(self):
        op, _jar = self._client()
        status, body = self._call(op, "GET", "/publish")
        self.assertEqual(status, 200)
        self.assertIn('id="pub-go"', body)

    def test_anon_start_needs_no_form_and_sets_identity(self):
        op, jar = self._client()
        status, body = self._call(op, "POST", "/api/v1/anon/start", {})
        self.assertEqual(status, 200, body)
        self.assertTrue(body.get("ok"))
        self.assertFalse(body.get("reused"))
        self.assertTrue(any(c.name.startswith("cs_") for c in jar))
        with app.db() as c:
            users = c.execute("SELECT email FROM users").fetchall()
        self.assertEqual(len(users), 1)
        self.assertIn("@anon.invalid", users[0]["email"])

    def test_anon_start_is_idempotent_for_same_browser(self):
        op, _jar = self._client()
        self._call(op, "POST", "/api/v1/anon/start", {})
        status, body = self._call(op, "POST", "/api/v1/anon/start", {})
        self.assertEqual(status, 200)
        self.assertTrue(body.get("reused"))
        with app.db() as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM users").fetchone()[0], 1)

    def test_anon_can_publish_and_appear_on_board(self):
        op, _jar = self._client()
        self._call(op, "POST", "/api/v1/anon/start", {})
        status, body = self._call(op, "POST", "/api/v1/profile/publish",
                                  {"headline": "匿名也能发布", "slug": "anon-demo"})
        self.assertEqual(status, 200, body)
        handle = body["handle"]
        status, page = self._call(op, "GET", "/p/" + handle)
        self.assertEqual(status, 200)
        self.assertIn("匿名也能发布", page)
        status, board = self._call(op, "GET", "/board")
        self.assertEqual(status, 200)
        self.assertIn(handle, board)

    def test_publish_without_identity_still_rejected(self):
        op, _jar = self._client()
        status, _b = self._call(op, "POST", "/api/v1/profile/publish", {"headline": "x"})
        self.assertEqual(status, 403)

    def test_anonymous_profile_has_no_email(self):
        op, _jar = self._client()
        self._call(op, "POST", "/api/v1/anon/start", {})
        status, body = self._call(op, "POST", "/api/v1/profile/publish", {"headline": "无邮箱"})
        self.assertEqual(status, 200)
        _s, page = self._call(op, "GET", "/p/" + body["handle"])
        self.assertNotIn("@anon.invalid", page)

    def test_web_publish_echoes_agent_key_once(self):
        op, _jar = self._client()
        self._call(op, "POST", "/api/v1/anon/start", {})
        status, body = self._call(op, "POST", "/api/v1/profile/publish",
                                   {"headline": "网页发布换成 agent 身份"})
        self.assertEqual(status, 200, body)
        self.assertEqual(body.get("identity"), "agent-minted")
        agent_id = body["agent_id"]
        key = body["agent_key"]
        self.assertTrue(agent_id and key)
        with app.db() as c:
            rows = c.execute("SELECT * FROM agent_identities").fetchall()
            n_users = c.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["agent_id"], agent_id)
        self.assertNotIn(key, rows[0]["key_hash"])  # 只存哈希
        self.assertEqual(len(rows[0]["key_hash"]), 64)
        self.assertEqual(n_users, 1)  # 复用同一个候选人行，不新开用户

    def test_second_web_publish_does_not_echo_key_again(self):
        op, _jar = self._client()
        self._call(op, "POST", "/api/v1/anon/start", {})
        _s, first = self._call(op, "POST", "/api/v1/profile/publish", {"headline": "第一版"})
        status, second = self._call(op, "POST", "/api/v1/profile/publish",
                                    {"headline": "第二版", "slug": first["handle"]})
        self.assertEqual(status, 200, second)
        self.assertEqual(second["agent_id"], first["agent_id"])
        self.assertNotIn("agent_key", second)
        with app.db() as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM agent_identities").fetchone()[0], 1)

    def test_echoed_key_publishes_from_another_machine(self):
        op, _jar = self._client()
        self._call(op, "POST", "/api/v1/anon/start", {})
        _s, first = self._call(op, "POST", "/api/v1/profile/publish",
                               {"headline": "换设备也能改", "slug": "web-then-agent"})
        key = first["agent_key"]
        other, _jar2 = self._client()  # 新 cookie jar，等于另一台机器
        data = json.dumps({"headline": "另一台机器上改的"}).encode()
        req = urllib.request.Request(self.origin + "/api/v1/profile/publish",
                                     data=data, method="POST")
        req.add_header("Content-Type", "application/json")
        req.add_header("Authorization", "Bearer " + key)
        with other.open(req, timeout=8) as r:
            body = json.loads(r.read().decode())
        self.assertEqual(body["handle"], "web-then-agent")
        with app.db() as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM agent_identities").fetchone()[0], 1)
            self.assertEqual(c.execute("SELECT COUNT(*) FROM public_profiles").fetchone()[0], 1)

    def test_publish_page_has_identity_panel(self):
        op, _jar = self._client()
        status, body = self._call(op, "GET", "/publish")
        self.assertEqual(status, 200)
        self.assertIn('id="pub-identity"', body)
        self.assertIn('id="pub-copy-key"', body)
        self.assertIn('id="pub-agent-key"', body)


if __name__ == "__main__":
    unittest.main()
