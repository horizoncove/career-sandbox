# -*- coding: utf-8 -*-
"""Public profiles and board: opt-in, frozen snapshots, evidence-only scoring."""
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
import portfolio


def seed_user(c, uid=1, email="candidate@example.test"):
    c.execute("INSERT INTO users(id,email,pw,name,created_at) VALUES(?,?,?,?,?)",
              (uid, email, "x", "候选甲", "2026-12-01 09:00:00"))


def seed_archive(c, uid=1, handle="cand-alpha", tag="1"):
    c.execute(
        "INSERT INTO seeker_archives(id,user_id,candidate_handle,built_at,payload,"
        "validation_json,error_count,warning_count,created_at,updated_at) "
        "VALUES(?,?,?,?,?,?,?,?,?,?)",
        ("arch_"+tag, uid, handle, "2026-12-01T09:00:00Z", "{}", "{}", 0, 0,
         "2026-12-01 09:00:00", "2026-12-01 09:00:00"))
    rows = [
        ("ev_1", "verified", "公开仓库的提交记录", "我负责订单服务拆分", "提交 3f2a1c 记录：拆分订单服务", 1),
        ("ev_2", "source_linked", "内部复盘文档", "压测记录", "QPS 3200，P99 87ms", 1),
        ("ev_3", "self_declared", "口头声明", "熟悉高并发", "熟悉高并发", 1),
    ]
    for eid, level, src, text, excerpt, usable in rows:
        c.execute(
            "INSERT INTO seeker_archive_entries(archive_id,evidence_id,type,text,level,source,"
            "excerpt,usable,error_json,created_at) VALUES(?,?,?,?,?,?,?,?,?,?)",
            ("arch_"+tag, eid, "project", text, level, src, excerpt, usable, "[]",
             "2026-12-01 09:00:00"))


def seed_inventory(c, uid=1):
    c.execute(
        "INSERT INTO eval_inventory(user_id,scopes_used_json,skills_json,kbs_json,mcps_json,"
        "stripped_count,inspected_json,score_json,created_at) VALUES(?,?,?,?,?,?,?,?,?)",
        (uid, "[]", json.dumps([{"name": "a"}, {"name": "b"}, {"name": "c"}]),
         json.dumps([{"name": "kb"}]), json.dumps([{"name": "m1"}, {"name": "m2"}]),
         0, "{}", "{}", "2026-12-01 09:05:00"))


def seed_report(c, uid=1, total=72, pct=80, rid="rep_1"):
    payload = {"summary": {"hexagon_pct": pct, "headline": "证据扎实"},
               "hexagon": {"score_total": total, "axis_weight_total": 90}}
    c.execute(
        "INSERT INTO eval_reports(report_id,user_id,job_id,job_title,candidate_handle,"
        "payload_json,created_at) VALUES(?,?,?,?,?,?,?)",
        (rid, uid, "backend", "后端工程师", "cand-alpha",
         json.dumps(payload, ensure_ascii=False), "2026-12-01 09:10:00"))


class PortfolioHTTPTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.mkdtemp(prefix="cs-pf-")
        app.DATA = self._tmp
        app.DB_PATH = os.path.join(self._tmp, "app.db")
        app.init_db()
        app._RATE.clear()
        with app.db() as c:
            seed_user(c)
            seed_archive(c)
            seed_inventory(c)
            seed_report(c)
            portfolio.publish(c, 1, "把订单服务拆了，也压测过")
        self._httpd = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()
        self.origin = "http://127.0.0.1:%d%s" % (self._httpd.server_address[1], app.BASE or "")

    def tearDown(self):
        self._httpd.shutdown()
        self._httpd.server_close()
        shutil.rmtree(self._tmp, ignore_errors=True)
        app._RATE.clear()

    def _get(self, path, timeout=8):
        req = urllib.request.Request(self.origin + path, method="GET")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, r.read().decode()
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode()

    def test_hidden_and_unusable_entries_are_excluded_on_republish(self):
        with app.db() as c:
            c.execute("UPDATE seeker_archive_entries SET hidden=1, counts_for_public=0 WHERE evidence_id='ev_1'")
            c.execute("UPDATE seeker_archive_entries SET usable=0 WHERE evidence_id='ev_2'")
            portfolio.publish(c, 1, "public smoke test")
            row = c.execute("SELECT evidence_score, snapshot FROM public_profiles WHERE user_id=1").fetchone()
            self.assertEqual(row["evidence_score"], 0)
            self.assertNotIn("ev_1", row["snapshot"])
            self.assertNotIn("ev_2", row["snapshot"])

    def test_profile_is_public(self):
        status, body = self._get("/p/cand-alpha")
        self.assertEqual(status, 200)
        self.assertIn("cand-alpha", body)
        self.assertIn("证据分", body)

    def test_profile_shows_inventory_and_scores(self):
        _s, body = self._get("/p/cand-alpha")
        self.assertIn("Skills", body)
        self.assertIn("72/90", body)
        self.assertIn("可公开的证据", body)

    def test_profile_has_no_contact_details(self):
        _s, body = self._get("/p/cand-alpha")
        self.assertNotIn("candidate@example.test", body)
        with app.db() as c:
            snap = json.loads(c.execute(
                "SELECT snapshot FROM public_profiles WHERE handle='cand-alpha'").fetchone()[0])
        self.assertNotIn("email", json.dumps(snap).lower())
        self.assertNotIn("@", json.dumps(snap))

    def test_unknown_profile_is_404(self):
        status, _b = self._get("/p/nobody-here")
        self.assertEqual(status, 404)

    def test_board_lists_published_profiles(self):
        status, body = self._get("/board")
        self.assertEqual(status, 200)
        self.assertIn("cand-alpha", body)
        self.assertIn("谁拿出了可核验的东西", body)

    def test_board_order_by_score(self):
        with app.db() as c:
            c.execute("INSERT INTO users(id,email,pw,name,created_at) VALUES(?,?,?,?,?)",
                      (2, "b@example.test", "x", "候选乙", "2026-12-01 09:00:00"))
            seed_archive(c, 2, "cand-beta", tag="2")
            c.execute("UPDATE seeker_archive_entries SET level='verified' WHERE archive_id='arch_1'")
            seed_report(c, 2, total=88, pct=90, rid="rep_2")
            portfolio.publish(c, 2, "另一个候选人")
        _s, body = self._get("/board")
        self.assertLess(body.index("另一个候选人"), body.index("把订单服务拆了"))

    def test_snapshot_is_frozen_after_publish(self):
        before = self._get("/p/cand-alpha")[1]
        with app.db() as c:
            c.execute("UPDATE seeker_archives SET candidate_handle='renamed' WHERE id='arch_1'")
            c.execute("UPDATE eval_reports SET job_title='数据分析' WHERE report_id='rep_1'")
        after = self._get("/p/cand-alpha")[1]
        self.assertEqual(before, after)

    def test_publish_requires_login(self):
        req = urllib.request.Request(self.origin + "/api/v1/profile/publish",
                                     data=b'{"headline":"x"}', method="POST")
        req.add_header("Content-Type", "application/json")
        try:
            urllib.request.urlopen(req, timeout=8)
            self.fail("publish should not succeed without a grant")
        except urllib.error.HTTPError as e:
            self.assertIn(e.code, (401, 403))


class PortfolioUnitTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.mkdtemp(prefix="cs-pf2-")
        app.DATA = self._tmp
        app.DB_PATH = os.path.join(self._tmp, "app.db")
        app.init_db()

    def tearDown(self):
        shutil.rmtree(self._tmp, ignore_errors=True)

    def test_self_declared_earns_no_points(self):
        with app.db() as c:
            seed_user(c)
            seed_archive(c)
            snap = portfolio.build_snapshot(c, 1)
        # 1 verified * 3 + 1 source_linked * 1 = 4；self_declared 0 分
        self.assertEqual(snap["evidence"]["self_declared"], 1)
        self.assertEqual(snap["evidence_score"], 4)

    def test_slug_is_sanitized(self):
        with app.db() as c:
            seed_user(c)
            out = portfolio.publish(c, 1, "x", slug="张 三/Test!!")
        self.assertRegex(out["handle"], r"^[a-z0-9-]+$")

    def test_republishing_keeps_one_row(self):
        with app.db() as c:
            seed_user(c)
            seed_archive(c)
            a = portfolio.publish(c, 1, "第一版")
            b = portfolio.publish(c, 1, "第二版")
            n = c.execute("SELECT COUNT(*) FROM public_profiles").fetchone()[0]
        self.assertEqual(a["handle"], b["handle"])
        self.assertEqual(n, 1)


if __name__ == "__main__":
    unittest.main()
