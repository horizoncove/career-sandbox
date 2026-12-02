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


if __name__ == "__main__":
    unittest.main()
