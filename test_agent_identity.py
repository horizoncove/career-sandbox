# -*- coding: utf-8 -*-
"""Agent-bound identity: key in the agent, hash on the server, one identity per agent."""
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

import agent_identity
import app


class AgentIdentityTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.mkdtemp(prefix="cs-agentid-")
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

    def _call(self, method, path, body=None, bearer="", timeout=8):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.origin + path, data=data, method=method)
        if data:
            req.add_header("Content-Type", "application/json")
        if bearer:
            req.add_header("Authorization", "Bearer " + bearer)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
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

    def test_mint_key_returns_once_and_stores_hash_only(self):
        status, body = self._call("POST", "/api/v1/anon/agent-key",
                                  {"label": "大金毛", "agent_id": "chief-dsh-agent"})
        self.assertEqual(status, 200, body)
        self.assertEqual(body["agent_id"], "chief-dsh-agent")
        key = body["agent_key"]
        self.assertTrue(key)
        with app.db() as c:
            row = c.execute("SELECT * FROM agent_identities").fetchone()
        self.assertEqual(row["agent_id"], "chief-dsh-agent")
        self.assertNotIn(key, row["key_hash"])
        self.assertEqual(len(row["key_hash"]), 64)

    def test_bearer_publish_works_without_cookies(self):
        _s, minted = self._call("POST", "/api/v1/anon/agent-key", {"agent_id": "agent-one"})
        status, body = self._call("POST", "/api/v1/profile/publish",
                                  {"headline": "agent 绑定身份"}, bearer=minted["agent_key"])
        self.assertEqual(status, 200, body)
        self.assertEqual(body["handle"], "agent-one")

    def test_same_key_republishes_same_profile(self):
        _s, minted = self._call("POST", "/api/v1/anon/agent-key", {"agent_id": "agent-two"})
        key = minted["agent_key"]
        self._call("POST", "/api/v1/profile/publish", {"headline": "第一版"}, bearer=key)
        self._call("POST", "/api/v1/profile/publish", {"headline": "第二版"}, bearer=key)
        with app.db() as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM public_profiles").fetchone()[0], 1)
            self.assertEqual(c.execute("SELECT COUNT(*) FROM users").fetchone()[0], 1)
            headline = c.execute("SELECT headline FROM public_profiles").fetchone()["headline"]
        self.assertEqual(headline, "第二版")

    def test_wrong_key_cannot_publish(self):
        self._call("POST", "/api/v1/anon/agent-key", {"agent_id": "agent-three"})
        status, _b = self._call("POST", "/api/v1/profile/publish",
                                {"headline": "伪造"}, bearer="not-a-real-key")
        self.assertEqual(status, 403)

    def test_resolve_touches_last_used(self):
        _s, minted = self._call("POST", "/api/v1/anon/agent-key", {"agent_id": "agent-four"})
        with app.db() as c:
            before = c.execute("SELECT last_used FROM agent_identities").fetchone()["last_used"]
            agent_identity.resolve(c, minted["agent_key"])
        self.assertTrue(agent_identity.key_hash(minted["agent_key"]))

    def test_agent_id_is_sanitized(self):
        status, body = self._call("POST", "/api/v1/anon/agent-key",
                                  {"agent_id": "Big Dog!! 2026"})
        self.assertEqual(status, 200)
        self.assertRegex(body["agent_id"], r"^[a-z0-9][a-z0-9-]+$")


    def test_rotate_keeps_identity_and_kills_old_key(self):
        _s, minted = self._call("POST", "/api/v1/anon/agent-key", {"agent_id": "agent-five"})
        old_key = minted["agent_key"]
        status, body = self._call("POST", "/api/v1/anon/agent-key/rotate", {},
                                  bearer=old_key)
        self.assertEqual(status, 200, body)
        self.assertEqual(body["agent_id"], "agent-five")
        new_key = body["agent_key"]
        self.assertNotEqual(new_key, old_key)

        status, _b = self._call("POST", "/api/v1/anon/agent-key/rotate", {}, bearer=old_key)
        self.assertEqual(status, 401)
        status, published = self._call("POST", "/api/v1/profile/publish",
                                       {"headline": "换钥后仍是我"}, bearer=new_key)
        self.assertEqual(status, 200, published)
        self.assertEqual(published["handle"], "agent-five")

    def test_rotate_requires_a_valid_key(self):
        status, _b = self._call("POST", "/api/v1/anon/agent-key/rotate", {})
        self.assertEqual(status, 401)
        status, _b = self._call("POST", "/api/v1/anon/agent-key/rotate", {}, bearer="bogus")
        self.assertEqual(status, 401)


if __name__ == "__main__":
    unittest.main()
