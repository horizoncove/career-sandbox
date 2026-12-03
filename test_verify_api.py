# -*- coding: utf-8 -*-
"""Credential API + embed view: the contract ATS/HR tools integrate against."""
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


def seed_run(c, run_id="run_ats_001"):
    """Insert a finished work-sample run so a credential exists."""
    result = {
        "output": "订单服务拆分的落地记录，含压测数据与回滚方案。",
        "evaluation": {"total": "84/90", "usability": 84, "orchestration": 78,
                       "grade": "B", "comment": "样本完整，压测口径有出处。"},
    }
    c.execute(
        "INSERT INTO runs(id,user_id,mode,job_title,job_company,jd,state,result,created_at,updated_at) "
        "VALUES(?,?,?,?,?,?,?,?,?,?)",
        (run_id, None, "WORK_SANDBOX", "后端工程师", "测试科技有限公司", "",
         json.dumps({"minutes": 60}), json.dumps(result, ensure_ascii=False),
         "2026-12-01 10:00:00", "2026-12-01 10:00:00"),
    )


class CredentialAPITest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.mkdtemp(prefix="cs-verify-")
        app.DATA = self._tmp
        app.DB_PATH = os.path.join(self._tmp, "app.db")
        app.init_db()
        app._RATE.clear()
        with app.db() as c:
            seed_run(c)
        self._httpd = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()
        self.origin = "http://127.0.0.1:%d%s" % (self._httpd.server_address[1], app.BASE or "")

    def tearDown(self):
        self._httpd.shutdown()
        self._httpd.server_close()
        shutil.rmtree(self._tmp, ignore_errors=True)

    def _get(self, path, timeout=8):
        req = urllib.request.Request(self.origin + path, method="GET")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, r.read().decode(), dict(r.headers)
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode(), dict(e.headers)

    def test_api_is_public_and_returns_expected_shape(self):
        status, body, _h = self._get("/api/v1/verify/run_ats_001")
        self.assertEqual(status, 200, body)
        data = json.loads(body)
        self.assertTrue(data["ok"])
        cred = data["credential"]
        self.assertEqual(cred["schema"], "career-sandbox.credential/v1")
        self.assertEqual(cred["id"], "run_ats_001")
        self.assertEqual(cred["work_sample"], {
            "time_limit_minutes": 60, "submission_channel": "unrecorded",
            "agent_replies": None, "review": "unrecorded",
        })
        self.assertEqual(cred["role"], "后端工程师")
        self.assertEqual(cred["grade"], "B")
        self.assertEqual(cred["scores"]["total"], "84/90")
        self.assertTrue(cred["page_url"].endswith("/verify/run_ats_001"))
        self.assertTrue(cred["embed_url"].endswith("/embed/verify/run_ats_001"))

    def test_api_has_no_contact_or_private_fields(self):
        status, body, _h = self._get("/api/v1/verify/run_ats_001")
        self.assertEqual(status, 200)
        cred = json.loads(body)["credential"]
        for key in ("email", "phone", "contact", "ip", "ip_hash", "user_id"):
            self.assertNotIn(key, cred)
        # full deliverable text stays on the public page, not in the API payload
        self.assertNotIn("output", cred)

    def test_api_cors_allows_embedding(self):
        _s, _b, headers = self._get("/api/v1/verify/run_ats_001")
        allow = headers.get("Access-Control-Allow-Origin", "")
        self.assertIn(allow, ("*", self.origin))

    def test_unknown_id_is_404(self):
        status, body, _h = self._get("/api/v1/verify/run_does_not_exist")
        self.assertEqual(status, 404)
        self.assertFalse(json.loads(body)["ok"])

    def test_embed_view_renders_without_site_chrome(self):
        status, body, _h = self._get("/embed/verify/run_ats_001")
        self.assertEqual(status, 200)
        self.assertIn("CREDENTIAL", body)
        self.assertIn("后端工程师", body)
        self.assertIn("84/90", body)
        # standalone doc: no global nav, no heavy i18n bundle
        self.assertNotIn('id="lang-btn"', body)
        self.assertNotIn("const I18N=", body)
        self.assertLess(len(body), 8000)

    def test_public_page_still_works(self):
        status, body, _h = self._get("/verify/run_ats_001")
        self.assertEqual(status, 200)
        self.assertIn("run_ats_001", body)

    def test_embed_unknown_id_is_404(self):
        status, _body, _h = self._get("/embed/verify/nope")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
