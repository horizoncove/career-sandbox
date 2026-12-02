# -*- coding: utf-8 -*-
"""HR console: public read-only credential lookup page."""
from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import app


def seed_run(c, run_id="run_hr_001"):
    result = {"output": "压测记录与回滚方案。",
              "evaluation": {"total": "80/90", "usability": 80, "orchestration": 74,
                             "grade": "B", "comment": "样本完整。"}}
    c.execute(
        "INSERT INTO runs(id,user_id,mode,job_title,job_company,jd,state,result,created_at,updated_at) "
        "VALUES(?,?,?,?,?,?,?,?,?,?)",
        (run_id, None, "WORK_SANDBOX", "后端工程师", "测试科技有限公司", "",
         json.dumps({"minutes": 60}), json.dumps(result, ensure_ascii=False),
         "2026-12-01 10:00:00", "2026-12-01 10:00:00"),
    )


class HRConsoleTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.mkdtemp(prefix="cs-hr-")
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

    def _get(self, path, follow=True, timeout=8):
        opener = urllib.request.build_opener()
        req = urllib.request.Request(self.origin + path, method="GET")
        try:
            with opener.open(req, timeout=timeout) as r:
                return r.status, r.read().decode()
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode()

    def test_hr_console_is_public(self):
        status, body = self._get("/hr")
        self.assertEqual(status, 200)
        self.assertIn('id="hr-id"', body)
        self.assertIn("查一张验真凭证", body)

    def test_hr_console_has_no_invite_wall(self):
        # 公开页：不跳登录、直接出表单。页面 chrome 里可能带营销类字样，所以只验行为。
        status, body = self._get("/hr")
        self.assertEqual(status, 200)
        self.assertIn('id="hr-id"', body)
        self.assertIn('id="hr-go"', body)

    def test_hr_console_explains_embedding(self):
        _s, body = self._get("/hr")
        self.assertIn("嵌入代码", body)
        self.assertIn("/api/v1/verify/", body)

    def test_hr_console_script_is_loaded(self):
        _s, body = self._get("/hr")
        self.assertIn("hr-copy", body)
        self.assertIn("/embed/verify/", body)

    def test_lookup_api_still_serves_the_page_data(self):
        status, body = self._get("/api/v1/verify/run_hr_001")
        self.assertEqual(status, 200)
        cred = json.loads(body)["credential"]
        self.assertEqual(cred["id"], "run_hr_001")

    def test_home_links_to_hr(self):
        status, body = self._get("/")
        self.assertEqual(status, 200)
        self.assertTrue(re.search(r'href="[^"]*/hr"', body))


if __name__ == "__main__":
    unittest.main()
