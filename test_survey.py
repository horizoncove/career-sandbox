# -*- coding: utf-8 -*-
"""Employer survey: public page, validation, honeypot, rate limit, CSV export."""
from __future__ import annotations

import csv
import json
import os
import shutil
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from unittest.mock import Mock

import access_invites
import app
import survey


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class SurveyHTTPTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.mkdtemp(prefix="cs-survey-")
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

    # ---------------------------------------------------------------- helpers
    def _req(self, method, path, body=None, follow=True, timeout=8):
        data = None if body is None else json.dumps(body, ensure_ascii=False).encode()
        req = urllib.request.Request(self.origin + path, data=data, method=method)
        if body is not None:
            req.add_header("Content-Type", "application/json")
        opener = (urllib.request.build_opener() if follow
                  else urllib.request.build_opener(NoRedirect))
        try:
            with opener.open(req, timeout=timeout) as r:
                raw = r.read().decode()
                try:
                    payload = json.loads(raw)
                except ValueError:
                    payload = raw
                return r.status, payload
        except urllib.error.HTTPError as e:
            raw = e.read().decode()
            try:
                payload = json.loads(raw)
            except ValueError:
                payload = raw
            return e.code, payload

    def _rows(self):
        with app.db() as c:
            return c.execute("SELECT * FROM survey_responses").fetchall()

    def _minimal(self, a3="never"):
        """A3 命中提前结束值，其余必填为空也能提交。"""
        return {"A3": a3}

    def _full(self):
        return {
            "A1": "11-50", "A2": "it", "A3": "3m", "A4": ["backend", "ai"],
            "B1": "1m", "B2": "screen", "B3": "50", "B4": ["probe"],
            "C1": {"use": "yes", "cost": "low", "score": 4},
            "C2": {"use": "sometimes", "cost": "mid", "score": 3},
            "C3": {"use": "no", "cost": "", "score": ""},
            "C4": {"use": "yes", "cost": "mid", "score": 4},
            "C5": {"use": "no", "cost": "unknown", "score": ""},
            "C6": {"use": "yes", "cost": "low", "score": 2},
            "D1": 4, "D2": 5, "D3": 3, "D4": 4, "D5": 5, "D6": 2, "D7": 2,
            "E1": "me", "E2": "lt1w", "E3": ["exam", "verify"], "E4": "100-500",
            "F1": "老王", "F2": "某某科技", "F3": "wx_owner_only_123", "F4": "yes",
        }

    # ---------------------------------------------------------------- routes
    def test_post_always_stops_dispatch_after_response(self):
        for body, status in ((self._minimal(), 200), ({"A3": "3m"}, 400)):
            handler = Mock(command="POST")
            handler._path.return_value = "/api/v1/survey"
            handler._ip.return_value = "127.0.0.1"
            handler._body.return_value = body
            handler._json.return_value = None
            self.assertIs(survey.handle_http(handler), True)
            handler._json.assert_called_once()
            args = handler._json.call_args.args
            self.assertEqual(args[1] if len(args) > 1 else 200, status)

    def test_survey_page_is_public_without_invite(self):
        status, body = self._req("GET", "/survey")
        self.assertEqual(status, 200)
        self.assertIn('id="sv-form"', body)
        self.assertIn('name="A1"', body)
        self.assertIn("招聘方", body)

    def test_workspace_still_gated(self):
        status, _body = self._req("GET", "/workspace", follow=False)
        self.assertIn(status, (302, 303))

    def test_home_links_to_survey(self):
        status, body = self._req("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn("/survey", body)

    # ---------------------------------------------------------------- storing
    def test_early_exit_submit_is_stored(self):
        status, body = self._req("POST", "/api/v1/survey", self._minimal("6m+"))
        self.assertEqual(status, 200, body)
        self.assertTrue(body.get("ok"))
        self.assertEqual(body.get("status"), "early")
        rows = self._rows()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["status"], "early")
        self.assertEqual(rows[0]["lang"], "zh")
        self.assertTrue(rows[0]["created_at"])

    def test_full_submit_stores_one_row_and_contact_column(self):
        status, body = self._req("POST", "/api/v1/survey", self._full())
        self.assertEqual(status, 200, body)
        rows = self._rows()
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["contact"], "wx_owner_only_123")
        self.assertEqual(row["status"], "complete")
        answers = json.loads(row["answers"])
        self.assertNotIn("F3", answers)          # 联系方式不重复进 JSON
        self.assertEqual(answers["A1"], "11-50")
        self.assertEqual(answers["A4"], ["backend", "ai"])
        self.assertEqual(answers["D2"], 5)

    def test_lang_is_sanitized(self):
        payload = self._minimal()
        payload["lang"] = "xx"
        status, _body = self._req("POST", "/api/v1/survey", payload)
        self.assertEqual(status, 200)
        self.assertEqual(self._rows()[0]["lang"], "zh")

    # ---------------------------------------------------------------- checks
    def test_required_fields_rejected(self):
        status, body = self._req("POST", "/api/v1/survey", {"A3": "3m"})
        self.assertEqual(status, 400)
        self.assertIn("A1", body.get("fields", []))
        self.assertIn("D1", body.get("fields", []))
        self.assertEqual(self._rows(), [])

    def test_scale_out_of_range_rejected(self):
        payload = self._full()
        payload["D1"] = 6
        status, body = self._req("POST", "/api/v1/survey", payload)
        self.assertEqual(status, 400)
        self.assertIn("D1", body.get("fields", []))

        payload = self._full()
        payload["D1"] = 0
        status, _body = self._req("POST", "/api/v1/survey", payload)
        self.assertEqual(status, 400)

        payload = self._full()
        payload["D1"] = "abc"
        status, _body = self._req("POST", "/api/v1/survey", payload)
        self.assertEqual(status, 400)

    def test_bad_option_value_rejected(self):
        payload = self._full()
        payload["A2"] = "not-an-industry"
        status, body = self._req("POST", "/api/v1/survey", payload)
        self.assertEqual(status, 400)
        self.assertIn("A2", body.get("fields", []))

    def test_contact_is_optional_and_loose(self):
        payload = self._full()
        payload["F3"] = ""
        status, _body = self._req("POST", "/api/v1/survey", payload)
        self.assertEqual(status, 200)
        self.assertEqual(self._rows()[0]["contact"], "")

        payload = self._full()
        payload["F3"] = "微信：hello-world_2026"
        status, _body = self._req("POST", "/api/v1/survey", payload)
        self.assertEqual(status, 200)
        self.assertEqual(self._rows()[1]["contact"], "微信：hello-world_2026")

    # ---------------------------------------------------------------- abuse
    def test_honeypot_blocks_bot(self):
        payload = self._minimal()
        payload["website"] = "http://spam.example"
        status, _body = self._req("POST", "/api/v1/survey", payload)
        self.assertEqual(status, 400)
        self.assertEqual(self._rows(), [])

    def test_rate_limit(self):
        codes = []
        for _ in range(6):
            status, _body = self._req("POST", "/api/v1/survey", self._minimal())
            codes.append(status)
        self.assertEqual(codes[:5], [200] * 5)
        self.assertEqual(codes[5], 429)
        self.assertEqual(len(self._rows()), 5)

    # ---------------------------------------------------------------- privacy
    def test_contact_never_on_public_page_or_logs(self):
        secret = "wx_contact_canary_9f3a"
        payload = self._full()
        payload["F3"] = secret
        status, _body = self._req("POST", "/api/v1/survey", payload)
        self.assertEqual(status, 200)

        _s, page = self._req("GET", "/survey")
        self.assertNotIn(secret, page)
        _s, home = self._req("GET", "/")
        self.assertNotIn(secret, home)

        for root, _dirs, files in os.walk(self._tmp):
            for name in files:
                if not name.endswith((".log", ".txt", ".json")):
                    continue
                with open(os.path.join(root, name), encoding="utf-8", errors="ignore") as f:
                    self.assertNotIn(secret, f.read(), "contact leaked into %s" % name)

    def test_ip_is_hashed_not_plain(self):
        self._req("POST", "/api/v1/survey", self._minimal())
        row = self._rows()[0]
        self.assertTrue(row["ip_hash"])
        self.assertNotIn("127.0.0.1", row["ip_hash"])
        self.assertEqual(len(row["ip_hash"]), 16)

    # ---------------------------------------------------------------- export
    def test_csv_export_column_order(self):
        self._req("POST", "/api/v1/survey", self._full())
        out = os.path.join(self._tmp, "responses.csv")
        code = access_invites._cli([
            "survey-export", "--db", app.DB_PATH, "--out", out])
        self.assertEqual(code, 0)
        with open(out, encoding="utf-8-sig", newline="") as f:
            rows = list(csv.reader(f))
        self.assertEqual(rows[0], survey.csv_columns())
        # 题号列顺序必须严格递增
        ids = [q["id"] for q in survey.QUESTIONS]
        header = rows[0]
        positions = [header.index("C1_use"), header.index("C1_cost"), header.index("C1_score")]
        self.assertEqual(positions, sorted(positions))
        self.assertLess(header.index("A1"), header.index("D1"))
        self.assertLess(header.index("D7"), header.index("E1"))
        self.assertLess(header.index("E4"), header.index("F1"))
        self.assertEqual(len(rows), 2)
        # 联系方式只落在 F3 那一列
        f3 = header.index("F3")
        self.assertEqual(rows[1][f3], "wx_owner_only_123")
        self.assertNotIn("wx_owner_only_123", [c for i, c in enumerate(rows[1]) if i != f3])
        self.assertEqual(len(header), len(survey.csv_columns()))
        expected = []
        for q in survey.QUESTIONS:
            if q["type"] == "table":
                expected += [q["id"] + "_use", q["id"] + "_cost", q["id"] + "_score"]
            else:
                expected.append(q["id"])
        self.assertEqual(header[4:], expected)

    def test_csv_export_refuses_overwrite(self):
        out = os.path.join(self._tmp, "exists.csv")
        with open(out, "w", encoding="utf-8") as f:
            f.write("x")
        code = access_invites._cli([
            "survey-export", "--db", app.DB_PATH, "--out", out])
        self.assertEqual(code, 2)


class SurveyUnitTest(unittest.TestCase):
    def test_questions_are_stable_and_complete(self):
        ids = [q["id"] for q in survey.QUESTIONS]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(ids[0], "A1")
        self.assertEqual(ids[-1], "F4")
        for sec in ("A", "B", "C", "D", "E", "F"):
            self.assertTrue(any(q["id"].startswith(sec) for q in survey.QUESTIONS))

    def test_english_strings_exist_for_every_question(self):
        strings = survey.i18n_strings()
        for q in survey.QUESTIONS:
            key = "sv_" + q["id"].lower()
            self.assertIn(key, strings)
            zh, en = strings[key][0], strings[key][1]
            self.assertTrue(zh)
            self.assertTrue(en)
            self.assertNotEqual(zh, en)

    def test_early_values_match_docs(self):
        self.assertEqual(survey.EARLY_VALUES, ("6m+", "never"))

    def test_validate_reports_sorted_unique_fields(self):
        _data, errors = survey.validate({"A3": "3m", "D1": 9, "D2": 9})
        self.assertEqual(errors, sorted(set(errors)))
        self.assertIn("D1", errors)


if __name__ == "__main__":
    unittest.main()
