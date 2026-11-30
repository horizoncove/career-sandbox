# -*- coding: utf-8 -*-
"""Tests for Career Sandbox archive protocol 04 v0.1."""
from __future__ import annotations

import contextlib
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
from pathlib import Path

import app
import archive_validator as av
import exam_bank
import exam_protocol as ep
import seeker_archive

SAMPLES = Path(__file__).resolve().parent / "samples"
GOOD_PATH = SAMPLES / "sample_archive_good.json"
BAD_PATH = SAMPLES / "sample_archive_bad.json"


def load_sample(path=GOOD_PATH):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


class ArchiveValidatorTest(unittest.TestCase):
    def test_good_sample_passes_and_marks_self_declared(self):
        result = av.validate_file(str(GOOD_PATH))
        self.assertTrue(result["ok"], result["errors"])
        self.assertEqual(result["errors"], [])
        counts = result["entry_counts"]
        self.assertEqual(counts["total"], 3)
        self.assertEqual(counts["usable"], 3)
        self.assertEqual(counts["by_level"]["verified"], 1)
        self.assertEqual(counts["by_level"]["source_linked"], 1)
        self.assertEqual(counts["by_level"]["self_declared"], 1)
        self.assertEqual(counts["usable_by_level"]["self_declared"], 1)
        self.assertIn("ev_pref_stack", result["usable_entry_ids"])
        # CLI should exit 0
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(av.main([str(GOOD_PATH)]), 0)

    def test_bad_sample_reports_four_specified_errors(self):
        result = av.validate_file(str(BAD_PATH))
        self.assertFalse(result["ok"])
        codes = [e["code"] for e in result["errors"]]
        self.assertEqual(len(result["errors"]), 4, result["errors"])
        self.assertIn("claim_number_missing", codes)
        self.assertIn("claim_no_evidence", codes)
        self.assertIn("claim_missing_id", codes)
        self.assertIn("missing_excerpt", codes)
        num = [e for e in result["errors"] if e["code"] == "claim_number_missing"][0]
        self.assertEqual(num.get("value"), "180")
        self.assertIn("ev_no_excerpt", result["failed_entry_ids"])
        self.assertIn("ev_ok_scale", result["usable_entry_ids"])
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(av.main([str(BAD_PATH)]), 1)

    def test_number_must_appear_in_cited_excerpt_no_aliasing(self):
        obj = load_sample()
        # Same digits pass.
        result = av.validate_archive(obj)
        self.assertTrue(result["ok"], result["errors"])
        # 1.8M is not treated as 180万.
        obj["claims"][1]["text"] = "订单服务日均处理 1.8M 请求。"
        result = av.validate_archive(obj)
        self.assertFalse(result["ok"])
        codes = [e["code"] for e in result["errors"]]
        self.assertIn("claim_number_missing", codes)
        self.assertTrue(any(e.get("value") == "1.8" for e in result["errors"]))
        # A number that is only a substring of a longer numeral does not count.
        obj = load_sample(BAD_PATH)
        # excerpt has 80, claim has 180 — already failing; confirm 80 would pass
        obj["claims"] = [{
            "claim_id": "cl_ok_80",
            "text": "订单服务日均处理 80 万请求。",
            "evidence_ids": ["ev_ok_scale"],
            "req_ids": [],
        }]
        # still has verified entry with empty excerpt
        result = av.validate_archive(obj)
        codes = [e["code"] for e in result["errors"]]
        self.assertNotIn("claim_number_missing", codes)

    def test_secret_is_warning_only(self):
        obj = load_sample()
        obj["entries"][2]["excerpt"] = "password=supersecret"
        result = av.validate_archive(obj)
        self.assertTrue(result["ok"], result["errors"])
        self.assertTrue(any(w["code"] == "secret_pattern" for w in result["warnings"]))
        blob = json.dumps(result, ensure_ascii=False)
        self.assertNotIn("supersecret", blob)


class ArchiveStoreSearchTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.mkdtemp(prefix="cs-arch-")
        app.DATA = self._tmp
        app.DB_PATH = os.path.join(self._tmp, "app.db")
        app.init_db()
        with app.db() as c:
            c.execute(
                "INSERT INTO users(email,pw,name,credits,created_at) VALUES(?,?,?,?,?)",
                ("arch@example.com", "x", "Arch", 20, app.now()),
            )
            self.uid = int(c.execute(
                "SELECT id FROM users WHERE email=?", ("arch@example.com",)
            ).fetchone()["id"])

    def tearDown(self):
        shutil.rmtree(self._tmp, ignore_errors=True)

    def test_store_good_and_bad_archives_marks_usable(self):
        with app.db() as c:
            good = load_sample()
            out = seeker_archive.store_archive(c, self.uid, good, av.validate_archive(good))
            self.assertTrue(out["ok"])
            self.assertTrue(out["archive_id"].startswith("sarch_"))
            self.assertEqual(out["entry_counts"]["self_declared"], 1)
            self.assertEqual(out["entry_counts"]["usable"], 3)
            rows = c.execute(
                "SELECT evidence_id,usable,level FROM seeker_archive_entries WHERE archive_id=?",
                (out["archive_id"],),
            ).fetchall()
            self.assertEqual(len(rows), 3)
            self.assertTrue(all(r["usable"] == 1 for r in rows))
            self.assertTrue(any(r["level"] == "self_declared" for r in rows))

            bad = load_sample(BAD_PATH)
            out_bad = seeker_archive.store_archive(c, self.uid, bad, av.validate_archive(bad))
            self.assertFalse(out_bad["ok"])
            self.assertEqual(len(out_bad["errors"]), 4)
            rows = {r["evidence_id"]: r for r in c.execute(
                "SELECT evidence_id,usable FROM seeker_archive_entries WHERE archive_id=?",
                (out_bad["archive_id"],),
            )}
            self.assertEqual(rows["ev_ok_scale"]["usable"], 1)
            self.assertEqual(rows["ev_no_excerpt"]["usable"], 0)
            cur = seeker_archive.current_archive(c, self.uid)
            self.assertEqual(cur["archive_id"], out_bad["archive_id"])

    def test_exam_search_returns_only_validated_seeker_entries(self):
        with app.db() as c:
            bad = load_sample(BAD_PATH)
            stored = seeker_archive.store_archive(c, self.uid, bad, av.validate_archive(bad))
            code = "CS-TEST-%s" % os.urandom(2).hex().upper()
            c.execute(
                "INSERT INTO exam_codes(code,exam_type,role_profile_id,archive_id,expires_at,note,created_at) "
                "VALUES(?,?,?,?,?,?,?)",
                (code, "interview", exam_bank.ROLE_PROFILE["id"],
                 stored["archive_id"], None, "seeker-arch-test", ep.utc_iso()),
            )
            redeemed = ep.redeem(c, code, {"name": "a", "tier": "direct"})
            exam = c.execute("SELECT * FROM exams WHERE id=?", (redeemed["exam_id"],)).fetchone()
            # Usable entry is searchable.
            hit = ep.archive_search(c, exam, "80 万", 5)
            self.assertTrue(any(r["evidence_id"] == "ev_ok_scale" for r in hit["results"]))
            # Failed entry must not appear, even if the query matches its text.
            miss = ep.archive_search(c, exam, "没有摘录", 5)
            self.assertEqual(miss["results"], [])
            # Demo exam archive is unchanged and still searchable.
            code2 = "CS-TEST-%s" % os.urandom(2).hex().upper()
            c.execute(
                "INSERT INTO exam_codes(code,exam_type,role_profile_id,archive_id,expires_at,note,created_at) "
                "VALUES(?,?,?,?,?,?,?)",
                (code2, "interview", exam_bank.ROLE_PROFILE["id"],
                 exam_bank.DEMO_ARCHIVE_ID, None, "demo-arch-test", ep.utc_iso()),
            )
            redeemed2 = ep.redeem(c, code2, {"tier": "direct"})
            exam2 = c.execute("SELECT * FROM exams WHERE id=?", (redeemed2["exam_id"],)).fetchone()
            demo = ep.archive_search(c, exam2, "180 万", 5)
            self.assertTrue(any(r["evidence_id"] == "ev_ord_scale" for r in demo["results"]))

    def test_unusable_exam_item_excluded_from_search(self):
        with app.db() as c:
            c.execute(
                "INSERT INTO exam_archive_items(evidence_id,archive_id,type,source,verified,grade_hint,snippet,usable) "
                "VALUES(?,?,?,?,0,'','unvalidated secret phrase',0)",
                ("ev_unvalidated", exam_bank.DEMO_ARCHIVE_ID, "note", "x"),
            )
            code = "CS-TEST-%s" % os.urandom(2).hex().upper()
            c.execute(
                "INSERT INTO exam_codes(code,exam_type,role_profile_id,archive_id,expires_at,note,created_at) "
                "VALUES(?,?,?,?,?,?,?)",
                (code, "interview", exam_bank.ROLE_PROFILE["id"],
                 exam_bank.DEMO_ARCHIVE_ID, None, "filter-test", ep.utc_iso()),
            )
            redeemed = ep.redeem(c, code, {"tier": "direct"})
            exam = c.execute("SELECT * FROM exams WHERE id=?", (redeemed["exam_id"],)).fetchone()
            res = ep.archive_search(c, exam, "unvalidated secret phrase", 5)
            self.assertEqual(res["results"], [])
            # Existing validated demo item still returns.
            res2 = ep.archive_search(c, exam, "180 万", 5)
            self.assertTrue(any(r["evidence_id"] == "ev_ord_scale" for r in res2["results"]))

    def test_credential_includes_levels_when_present(self):
        with app.db() as c:
            good = load_sample()
            stored = seeker_archive.store_archive(c, self.uid, good, av.validate_archive(good))
            code = "CS-TEST-%s" % os.urandom(2).hex().upper()
            c.execute(
                "INSERT INTO exam_codes(code,exam_type,role_profile_id,archive_id,expires_at,note,created_at) "
                "VALUES(?,?,?,?,?,?,?)",
                (code, "interview", exam_bank.ROLE_PROFILE["id"],
                 stored["archive_id"], None, "cred-level-test", ep.utc_iso()),
            )
            redeemed = ep.redeem(c, code, {"tier": "direct"})
            exam = c.execute("SELECT * FROM exams WHERE id=?", (redeemed["exam_id"],)).fetchone()
            # Finish immediately (no answers) still produces a draft with level counts.
            fin = ep.finish_exam(c, exam)
            st = ep.status_payload(c, c.execute("SELECT * FROM exams WHERE id=?",
                                                (redeemed["exam_id"],)).fetchone())
            levels = st["credential_draft"]["evidence_levels"]
            self.assertEqual(levels["verified"], 1)
            self.assertEqual(levels["source_linked"], 1)
            self.assertEqual(levels["self_declared"], 1)
            self.assertTrue(fin["credential_draft_id"])


class ArchiveHTTPTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.mkdtemp(prefix="cs-arch-http-")
        app.DATA = self._tmp
        app.DB_PATH = os.path.join(self._tmp, "app.db")
        app.init_db()
        self._httpd = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()
        self.origin = "http://127.0.0.1:%d%s" % (self._httpd.server_address[1], app.BASE or "")
        with app.db() as c:
            c.execute(
                "INSERT INTO users(email,pw,name,credits,created_at) VALUES(?,?,?,?,?)",
                ("arch-http@example.com", "x", "ArchHTTP", 20, app.now()),
            )
            self.uid = int(c.execute(
                "SELECT id FROM users WHERE email=?", ("arch-http@example.com",)
            ).fetchone()["id"])
            self.tok = "testtok_" + os.urandom(8).hex()
            exp = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() + 86400))
            c.execute("INSERT INTO sessions(token,user_id,expires) VALUES(?,?,?)",
                      (self.tok, self.uid, exp))
        self.cookie = "cs_session=" + self.tok

    def tearDown(self):
        self._httpd.shutdown()
        self._httpd.server_close()
        shutil.rmtree(self._tmp, ignore_errors=True)

    def _req(self, method, path, body=None, cookie=None, timeout=5):
        data = None if body is None else json.dumps(body, ensure_ascii=False).encode()
        req = urllib.request.Request(self.origin + path, data=data, method=method)
        req.add_header("Content-Type", "application/json")
        if cookie:
            req.add_header("Cookie", cookie)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            raw = e.read().decode()
            try:
                payload = json.loads(raw)
            except Exception:
                payload = {"raw": raw}
            return e.code, payload

    def test_upload_requires_session_and_revalidates(self):
        good = load_sample()
        status, body = self._req("POST", "/api/v1/archives", good)
        self.assertEqual(status, 401)
        self.assertEqual(body["error"]["code"], "SESSION_INVALID")

        status, body = self._req("POST", "/api/v1/archives/validate", good, cookie=self.cookie)
        self.assertEqual(status, 200)
        self.assertTrue(body["ok"])
        self.assertFalse(body["stored"])
        self.assertEqual(body["entry_counts"]["self_declared"], 1)

        status, body = self._req("POST", "/api/v1/archives", good, cookie=self.cookie)
        self.assertEqual(status, 200)
        self.assertTrue(body["ok"])
        self.assertTrue(body["stored"])
        self.assertTrue(body["archive_id"].startswith("sarch_"))
        self.assertEqual(body["entry_counts"]["usable"], 3)

        status, cur = self._req("GET", "/api/v1/archives", cookie=self.cookie)
        self.assertEqual(status, 200)
        self.assertEqual(cur["archive_id"], body["archive_id"])
        self.assertEqual(cur["entry_counts"]["verified"], 1)

        bad = load_sample(BAD_PATH)
        status, body = self._req("POST", "/api/v1/archives", bad, cookie=self.cookie)
        self.assertEqual(status, 200)
        self.assertFalse(body["ok"])
        self.assertTrue(body["stored"])
        self.assertEqual(len(body["errors"]), 4)
        self.assertEqual(body["entry_counts"]["usable"], 1)

        # meta advertises the endpoints and stays on protocol 0.1
        status, meta = self._req("GET", "/api/v1/meta")
        self.assertEqual(status, 200)
        self.assertEqual(meta["protocol_version"], "0.1")
        self.assertIn("/api/v1/archives", meta["archives"]["upload"])


if __name__ == "__main__":
    unittest.main()
