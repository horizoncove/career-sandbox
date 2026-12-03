# -*- coding: utf-8 -*-
"""Tests for Career Sandbox archive protocol 04 / official validator v0.2."""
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

import access_invites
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
        obj = load_sample()
        raw = av.check(obj)
        self.assertTrue(raw["ok"], raw["errors"])
        self.assertEqual(raw["errors"], [])
        self.assertTrue(any("ev_pref_stack" in w and "自我声明" in w for w in raw["warnings"]))
        result = seeker_archive.enrich_result(obj, raw)
        counts = result["entry_counts"]
        self.assertEqual(counts["total"], 3)
        self.assertEqual(counts["usable"], 3)
        self.assertEqual(counts["by_level"]["verified"], 1)
        self.assertEqual(counts["by_level"]["source_linked"], 1)
        self.assertEqual(counts["by_level"]["self_declared"], 1)
        self.assertEqual(counts["usable_by_level"]["self_declared"], 1)
        self.assertIn("ev_pref_stack", result["usable_entry_ids"])
        # Official CLI prints JSON and exits 0 on pass (warnings allowed).
        import subprocess, sys
        proc = subprocess.run(
            [sys.executable, str(Path(__file__).resolve().parent / "archive_validator.py"), str(GOOD_PATH)],
            capture_output=True, text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("ev_pref_stack", proc.stdout)

    def test_bad_sample_reports_four_specified_errors(self):
        obj = load_sample(BAD_PATH)
        raw = av.check(obj)
        self.assertFalse(raw["ok"])
        self.assertEqual(len(raw["errors"]), 4, raw["errors"])
        blob = "\n".join(raw["errors"])
        self.assertIn("有来源的条目必须附 excerpt", blob)
        self.assertIn("数字「180 万」", blob)
        self.assertIn("必须引用至少一个 evidence_id", blob)
        self.assertIn("不存在的证据 ev_does_not_exist", blob)
        result = seeker_archive.enrich_result(obj, raw)
        self.assertIn("ev_no_excerpt", result["failed_entry_ids"])
        self.assertIn("ev_ok_scale", result["usable_entry_ids"])
        import subprocess, sys
        proc = subprocess.run(
            [sys.executable, str(Path(__file__).resolve().parent / "archive_validator.py"), str(BAD_PATH)],
            capture_output=True, text=True,
        )
        self.assertEqual(proc.returncode, 1, proc.stderr)

    def test_normalized_number_aliases_and_units(self):
        obj = load_sample()
        self.assertTrue(av.check(obj)["ok"], av.check(obj)["errors"])
        # 180万 / 1.8M / 1,800,000 / 1800000 are the same value.
        for text in (
            "订单服务日均处理 1.8M 请求。",
            "订单服务日均处理 1,800,000 请求。",
            "订单服务日均处理 1800000 请求。",
            "订单服务日均处理 180万 请求。",
        ):
            obj["claims"][1]["text"] = text
            raw = av.check(obj)
            self.assertTrue(raw["ok"], (text, raw["errors"]))
        # 5万QPS matches 50000 QPS; a unit on only one side is compatible.
        obj = load_sample()
        obj["entries"][1]["excerpt"] = "峰值约 5万QPS。"
        obj["claims"][1]["text"] = "峰值约 50000 QPS。"
        self.assertTrue(av.check(obj)["ok"], av.check(obj)["errors"])
        obj["claims"][1]["text"] = "峰值约 50000。"
        self.assertTrue(av.check(obj)["ok"], av.check(obj)["errors"])
        # 40% and 40 are not equal.
        obj = load_sample()
        obj["entries"][1]["excerpt"] = "覆盖率达到 40%。"
        obj["claims"][1]["text"] = "覆盖率达到 40。"
        raw = av.check(obj)
        self.assertFalse(raw["ok"])
        self.assertTrue(any("数字「40」" in e for e in raw["errors"]), raw["errors"])
        # Mismatched units are not compatible.
        obj["entries"][1]["excerpt"] = "延迟 80ms。"
        obj["claims"][1]["text"] = "延迟 80qps。"
        raw = av.check(obj)
        self.assertFalse(raw["ok"])
        self.assertTrue(any("80qps" in e or "80 qps" in e.lower() for e in raw["errors"]), raw["errors"])
        # Official v0.2 does not enforce text <= 120.
        obj = load_sample()
        obj["entries"][0]["text"] = "公开仓库记录了订单服务分库改造。" + ("详" * 120)
        self.assertGreater(len(obj["entries"][0]["text"]), 120)
        self.assertTrue(av.check(obj)["ok"], av.check(obj)["errors"])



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
            out = seeker_archive.store_archive(c, self.uid, good, seeker_archive.validate_payload(good))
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
            out_bad = seeker_archive.store_archive(c, self.uid, bad, seeker_archive.validate_payload(bad))
            self.assertFalse(out_bad["ok"])
            self.assertEqual(len(out_bad["errors"]), 4)
            rows = {r["evidence_id"]: r for r in c.execute(
                "SELECT evidence_id,usable FROM seeker_archive_entries WHERE archive_id=?",
                (out_bad["archive_id"],),
            )}
            self.assertEqual(rows["ev_ok_scale"]["usable"], 1)
            self.assertEqual(rows["ev_no_excerpt"]["usable"], 0)
            cur = seeker_archive.current_archive(c, self.uid)
            self.assertEqual(cur["archive_id"], out["archive_id"])

    def test_exam_search_returns_only_validated_seeker_entries(self):
        with app.db() as c:
            bad = load_sample(BAD_PATH)
            stored = seeker_archive.store_archive(c, self.uid, bad, seeker_archive.validate_payload(bad))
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
            stored = seeker_archive.store_archive(c, self.uid, good, seeker_archive.validate_payload(good))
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
            grant = access_invites.issue_test_grant(c)
        self.grant = grant
        self.cookie = "cs_session=" + self.tok + "; " + grant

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
        # Login was removed on 2026-11-30 (fc12371): passing the invite gate is
        # the only access control, and the gate itself mints a preview user.
        # A grant-only jar is therefore a full caller, not an anonymous one.
        status, body = self._req("POST", "/api/v1/archives", good, cookie=self.grant)
        self.assertEqual(status, 200, body)
        self.assertTrue(body["ok"])

        # No gate, no access.
        status, body = self._req("POST", "/api/v1/archives", good)
        self.assertEqual(status, 403, body)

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
        self.assertFalse(body["stored"])
        status, after = self._req("GET", "/api/v1/archives", cookie=self.cookie)
        self.assertEqual(status, 200)
        self.assertEqual(after["archive_id"], cur["archive_id"])
        self.assertEqual(len(body["errors"]), 4)
        self.assertEqual(body["entry_counts"]["usable"], 1)

        # meta advertises the endpoints and stays on protocol 0.1
        status, meta = self._req("GET", "/api/v1/meta")
        self.assertEqual(status, 200)
        self.assertEqual(meta["protocol_version"], "0.1")
        self.assertIn("/api/v1/archives", meta["archives"]["upload"])


if __name__ == "__main__":
    unittest.main()
