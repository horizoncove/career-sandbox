# -*- coding: utf-8 -*-
"""Signup is public: no invite needed to register, log in, or return.

The invite gate now only guards the candidate workspace's existing semantics;
account creation itself must stay open, otherwise nobody can join the board.
"""
from __future__ import annotations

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


class OpenSignupTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.mkdtemp(prefix="cs-auth-")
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

    def _post(self, path, body, timeout=8):
        req = urllib.request.Request(
            self.origin + path, json.dumps(body).encode(), method="POST")
        req.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            raw = e.read().decode()
            try:
                return e.code, json.loads(raw)
            except ValueError:
                return e.code, {"raw": raw[:120]}

    def test_register_without_invite(self):
        status, body = self._post("/api/auth/register",
                                  {"email": "newbie@example.com", "password": "12345678",
                                   "name": "新来的"})
        self.assertEqual(status, 200, body)
        self.assertTrue(body.get("ok"))
        self.assertEqual(body.get("credits"), 20)

    def test_login_without_invite(self):
        self._post("/api/auth/register",
                   {"email": "login@example.com", "password": "12345678"})
        status, body = self._post("/api/auth/login",
                                  {"email": "login@example.com", "password": "12345678"})
        self.assertEqual(status, 200, body)
        self.assertTrue(body.get("ok"))

    def test_register_still_validates_email_and_password(self):
        status, _b = self._post("/api/auth/register",
                                {"email": "not-an-email", "password": "12345678"})
        self.assertEqual(status, 400)
        status, _b = self._post("/api/auth/register",
                                {"email": "short@example.com", "password": "123"})
        self.assertEqual(status, 400)

    def test_register_is_rate_limited(self):
        codes = []
        for i in range(12):
            status, _b = self._post("/api/auth/register",
                                    {"email": "spam%d@example.com" % i,
                                     "password": "12345678"})
            codes.append(status)
        self.assertEqual(codes[0], 200)
        self.assertIn(429, codes)


if __name__ == "__main__":
    unittest.main()
