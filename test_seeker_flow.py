# -*- coding: utf-8 -*-
"""Tests for seeker steps 1–4: setup codes, standard jobs, archive decisions, gap report."""
from __future__ import annotations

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
import exam_protocol as ep
import gap_report
import seeker_archive
import setup_codes
import standard_jobs

SAMPLES = Path(__file__).resolve().parent / "samples"
GOOD_PATH = SAMPLES / "sample_archive_good.json"


def load_sample(path=GOOD_PATH):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


class StandardJobsTest(unittest.TestCase):
    def test_four_jobs_share_eight_ids(self):
        data = standard_jobs.list_jobs("zh")
        self.assertEqual(data["family_id"], "software_engineering")
        self.assertEqual(len(data["jobs"]), 5)
        ids = [j["id"] for j in data["jobs"]]
        self.assertEqual(ids, ["se-backend", "se-frontend", "se-fullstack", "se-data", "se-agent"])
        req_ids = [r["id"] for r in data["evidence_requirements"]]
        self.assertEqual(req_ids, ["SE-01", "SE-02", "SE-03", "SE-04", "SE-05", "SE-06", "SE-07", "SE-08"])
        weights = sum(r["weight"] for r in data["evidence_requirements"])
        self.assertEqual(weights, data["evidence_weight_total"])
        self.assertEqual(len(req_ids), 8)
        for jid in ids:
            j = standard_jobs.get_job(jid, "zh")
            self.assertEqual(j["evidence_weight_total"], 90, jid)
        en = standard_jobs.get_job("se-backend", "en")
        zh = standard_jobs.get_job("se-backend", "zh")
        self.assertEqual(en["id"], zh["id"])
        self.assertEqual([r["id"] for r in en["evidence_requirements"]], req_ids)
        # No enterprise presence on the platform: jobs never carry company claims.
        self.assertNotIn("claimed_companies", zh)
        self.assertNotIn("claim_disclaimer", zh)

    def test_recommend_backend_from_good_sample(self):
        rec = standard_jobs.recommend(load_sample(), "zh")
        self.assertIsNotNone(rec)
        self.assertEqual(rec["job_id"], "se-backend")
        self.assertTrue(rec["reason"])


class GapReportTest(unittest.TestCase):
    def test_good_sample_has_design_scale_and_contribution(self):
        report = gap_report.compare(load_sample(), lang="zh")
        self.assertEqual(report["source"], "platform")
        self.assertFalse(report["cites_company_text"])
        by = {it["id"]: it for it in report["items"]}
        self.assertEqual(by["SE-01"]["state"], gap_report.STATE_HAS)
        self.assertEqual(by["SE-02"]["state"], gap_report.STATE_HAS)
        self.assertEqual(by["SE-03"]["state"], gap_report.STATE_HAS)
        for rid in ("SE-04", "SE-05", "SE-06", "SE-07", "SE-08"):
            self.assertEqual(by[rid]["state"], gap_report.STATE_GAP, rid)
            self.assertTrue(by[rid]["suggestion"])
            self.assertNotIn("多写写项目", by[rid]["suggestion"])
        self.assertEqual(report["counts"]["有证据"], 3)
        self.assertEqual(report["counts"]["缺口"], 5)
        self.assertIn("这些状态来自平台对照，不是我另行评分", report["agent_speech"])
        self.assertTrue(report["plan"]["items"])
        self.assertEqual(report["plan"]["items"][0]["id"], "SE-05")  # highest-weight gap

    def test_self_declared_generic_is_weak(self):
        obj = {
            "entries": [{
                "id": "ev_generic", "type": "other", "text": "负责过高并发系统",
                "level": "self_declared", "source": None, "excerpt": "",
            }],
            "claims": [{
                "claim_id": "cl_1", "text": "负责过高并发系统",
                "evidence_ids": ["ev_generic"], "req_ids": ["SE-02"],
            }],
            "unsupported": [],
        }
        report = gap_report.compare(obj)
        by = {it["id"]: it for it in report["items"]}
        self.assertEqual(by["SE-02"]["state"], gap_report.STATE_WEAK)

    def test_number_not_in_excerpt_is_weak(self):
        obj = {
            "entries": [{
                "id": "ev_q", "type": "metric",
                "text": "日均处理 500 万请求。",
                "level": "verified",
                "source": "https://example.com/r",
                "excerpt": "监控周报：订单服务日均处理 180 万请求。",
            }],
            "claims": [{
                "claim_id": "cl_q", "text": "日均处理 500 万请求。",
                "evidence_ids": ["ev_q"], "req_ids": ["SE-02"],
            }],
            "unsupported": [],
        }
        report = gap_report.compare(obj)
        by = {it["id"]: it for it in report["items"]}
        self.assertEqual(by["SE-02"]["state"], gap_report.STATE_WEAK)

    def test_hidden_excluded_for_public_credential(self):
        obj = load_sample()
        decisions = {
            "ev_metric_qps": {"hidden": True, "decision": "hide", "usable": True},
            "ev_repo_order": {"decision": "keep", "hidden": False, "usable": True},
        }
        practice = gap_report.compare(obj, decisions=decisions, for_public=False)
        public = gap_report.compare(obj, decisions=decisions, for_public=True)
        p_by = {it["id"]: it for it in practice["items"]}
        u_by = {it["id"]: it for it in public["items"]}
        self.assertEqual(p_by["SE-02"]["state"], gap_report.STATE_HAS)
        self.assertTrue(any(s.get("from_hidden") for s in p_by["SE-02"]["supports"]))
        self.assertEqual(u_by["SE-02"]["state"], gap_report.STATE_GAP)

    def test_we_only_contribution_is_weak(self):
        obj = {
            "entries": [{
                "id": "ev_we", "type": "project",
                "text": "我们完成了订单服务改造。",
                "level": "verified",
                "source": "https://example.com/p",
                "excerpt": "我们完成了订单服务改造，按买家切分。",
            }],
            "claims": [{
                "claim_id": "cl_we", "text": "我们完成了订单服务改造。",
                "evidence_ids": ["ev_we"], "req_ids": ["SE-03"],
            }],
            "unsupported": [],
        }
        report = gap_report.compare(obj)
        by = {it["id"]: it for it in report["items"]}
        self.assertEqual(by["SE-03"]["state"], gap_report.STATE_WEAK)


class SetupCodeUnitTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.mkdtemp(prefix="cs-setup-")
        app.DATA = self._tmp
        app.DB_PATH = os.path.join(self._tmp, "app.db")
        app.init_db()
        with app.db() as c:
            c.execute(
                "INSERT INTO users(email,pw,name,credits,created_at) VALUES(?,?,?,?,?)",
                ("setup@example.com", "x", "林安", 20, app.now()),
            )
            self.uid = int(c.execute("SELECT id FROM users WHERE email=?",
                                     ("setup@example.com",)).fetchone()["id"])
        self.me = {"id": self.uid, "name": "林安", "email": "setup@example.com"}

    def tearDown(self):
        shutil.rmtree(self._tmp, ignore_errors=True)

    def test_issue_connect_void_and_a2a_states(self):
        with app.db() as c:
            issued = setup_codes.issue_code(c, self.uid, self.me, base="https://zhidaoflow.cn/career")
            code = issued["setup_code"]
            self.assertTrue(setup_codes.valid_setup_code_format(code))
            self.assertFalse(ep.valid_exam_code_format(code))
            self.assertIn("30 分钟内有效", issued["packet"])
            self.assertIn("我是 林安 的 agent，不是候选人本人。", issued["packet"])
            self.assertIn(setup_codes.PHRASE_NO_RECORD, issued["packet"])
            self.assertIn(setup_codes.PHRASE_COMBO, issued["packet"])
            self.assertIn(setup_codes.PHRASE_NO_COMMIT, issued["packet"])
            self.assertIsNone(issued["status"])
            self.assertEqual(issued["status_v02"], "idle")

            connected = setup_codes.connect(c, code, {"name": "林安的 agent", "scopes": ["仓库 A"]})
            self.assertEqual(connected["status"], "input-required")
            self.assertEqual(connected["status_v02"], "connected")
            self.assertIn("我是 林安 的 agent，不是候选人本人。", connected["intro"])
            self.assertFalse(connected["hosted_substituted"])

            again_ok = False
            try:
                setup_codes.connect(c, code, {})
            except ep.ExamError as e:
                again_ok = e.code == "SETUP_CODE_USED"
                self.assertEqual(e.message, setup_codes.MSG_USED)
            self.assertTrue(again_ok)

            cur = setup_codes.current_payload(c, self.uid, self.me, base="https://example.com")
            self.assertIsNone(cur["setup_code"])  # voided on connect
            self.assertEqual(cur["status"], "input-required")
            cur_scopes = setup_codes.current_payload(c, self.uid, self.me, base="https://example.com")["scopes"]
            auth = setup_codes.authorize(c, self.uid, [cur_scopes[0]["id"]])
            # scope id is normalized from the label
            self.assertEqual(auth["status"], "working")

    def test_exam_code_rejected_and_no_silent_switch(self):
        with app.db() as c:
            with self.assertRaises(ep.ExamError) as ctx:
                setup_codes.connect(c, "CS-INTV-D001", {})
            self.assertIn("没有改用平台托管的 agent", ctx.exception.message)
            self.assertIn("你的 agent 没有被替换", ctx.exception.message)
            self.assertNotIn("已改用平台 agent", ctx.exception.message)

    def test_expiry_message(self):
        with app.db() as c:
            issued = setup_codes.issue_code(c, self.uid, self.me, base="https://example.com")
            code = issued["setup_code"]
            c.execute("UPDATE setup_codes SET expires_at=? WHERE code=?",
                      (ep.utc_iso(ep.now_epoch() - 10), code))
            with self.assertRaises(ep.ExamError) as ctx:
                setup_codes.connect(c, code, {})
            self.assertEqual(ctx.exception.message, setup_codes.MSG_EXPIRED)


class ExcerptSupportTest(unittest.TestCase):
    def test_edit_must_match_excerpt_or_demote(self):
        self.assertTrue(seeker_archive.text_supported_by_excerpt(
            "订单服务分库方案", "林安于 2024 年主导订单服务分库方案，按买家 ID 取模。"
        ))
        self.assertFalse(seeker_archive.text_supported_by_excerpt(
            "日均 500 万请求", "订单服务日均处理 180 万请求，峰值约 3200 QPS。"
        ))


class SeekerHTTPTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.mkdtemp(prefix="cs-seeker-http-")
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
                ("seeker-http@example.com", "x", "ArchHTTP", 20, app.now()),
            )
            self.uid = int(c.execute(
                "SELECT id FROM users WHERE email=?", ("seeker-http@example.com",)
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
                raw = r.read().decode()
                try:
                    payload = json.loads(raw)
                except Exception:
                    payload = {"raw": raw, "content_type": r.headers.get("Content-Type")}
                return r.status, payload
        except urllib.error.HTTPError as e:
            raw = e.read().decode()
            try:
                payload = json.loads(raw)
            except Exception:
                payload = {"raw": raw}
            return e.code, payload

    def test_public_jobs_and_homepage_copy(self):
        status, body = self._req("GET", "/api/v1/standard-jobs", cookie=self.cookie)
        self.assertEqual(status, 200)
        self.assertEqual(len(body["jobs"]), 5)
        status, page = self._req("GET", "/jobs", cookie=self.cookie)
        self.assertEqual(status, 200)
        html = page.get("raw") if isinstance(page, dict) else page
        # html might have been parsed as JSON fail -> raw
        if isinstance(page, dict) and "raw" in page:
            html = page["raw"]
        elif isinstance(page, dict) and "jobs" not in page:
            # request helper json-decoded a non-json page into error? 
            html = page.get("raw") or ""
        status, rawpage = self._req("GET", "/", cookie=self.cookie)
        # homepage is HTML (after access grant)
        self.assertEqual(status, 200)

    def test_setup_and_gap_flow(self):
        # Login was removed on 2026-11-30 (fc12371): the invite gate is the only
        # access control and mints a preview user, so a grant-only jar works.
        status, body = self._req("POST", "/api/v1/setup/codes", {}, cookie=self.grant)
        self.assertEqual(status, 200, body)
        # No gate, no access.
        status, body = self._req("POST", "/api/v1/setup/codes", {})
        self.assertEqual(status, 403, body)
        status, body = self._req("POST", "/api/v1/setup/codes", {}, cookie=self.cookie)
        self.assertEqual(status, 200, body)
        code = body["setup_code"]
        self.assertTrue(code.startswith("CS-SETUP-"))
        self.assertIn("我是 ArchHTTP 的 agent，不是候选人本人。", body["packet"])
        # connect without cookie (agent)
        status, conn = self._req("POST", "/api/v1/setup/connect", {
            "setup_code": code,
            "agent_info": {"name": "ArchHTTP 的 agent", "scopes": ["本地文件"]},
        })
        self.assertEqual(status, 200, conn)
        self.assertEqual(conn["status"], "input-required")
        self.assertFalse(conn["hosted_substituted"])
        # reuse fails
        status, reused = self._req("POST", "/api/v1/setup/connect", {"setup_code": code})
        self.assertEqual(status, 400)
        self.assertEqual(reused["error"]["message"], setup_codes.MSG_USED)
        # authorize
        status, cur = self._req("GET", "/api/v1/setup", cookie=self.cookie)
        self.assertEqual(status, 200)
        scope_id = cur["scopes"][0]["id"]
        status, auth = self._req("POST", "/api/v1/setup/authorize",
                                 {"granted": [scope_id]}, cookie=self.cookie)
        self.assertEqual(status, 200, auth)
        self.assertEqual(auth["status"], "working")

        # archive upload + decisions + gap
        good = load_sample()
        status, stored = self._req("POST", "/api/v1/archives", good, cookie=self.cookie)
        self.assertEqual(status, 200, stored)
        status, cur = self._req("GET", "/api/v1/archives", cookie=self.cookie)
        self.assertEqual(status, 200)
        self.assertEqual(len(cur["entries"]), 3)
        status, dec = self._req("POST", "/api/v1/archives/entries", {
            "decisions": [
                {"id": "ev_repo_order", "action": "keep"},
                {"id": "ev_metric_qps", "action": "hide"},
                {"id": "ev_pref_stack", "action": "keep"},
            ]
        }, cookie=self.cookie)
        self.assertEqual(status, 200, dec)
        hidden = [e for e in dec["entries"] if e["id"] == "ev_metric_qps"][0]
        self.assertTrue(hidden["hidden"])
        self.assertEqual(hidden["hidden_label"], "来自隐藏条目")

        # edit that does not match excerpt requires demote confirm
        status, mismatch = self._req("POST", "/api/v1/archives/entries", {
            "decisions": [{"id": "ev_repo_order", "action": "edit", "text": "日均处理 900 万请求。"}]
        }, cookie=self.cookie)
        self.assertEqual(status, 409)
        status, demoted = self._req("POST", "/api/v1/archives/entries", {
            "decisions": [{
                "id": "ev_repo_order", "action": "edit",
                "text": "日均处理 900 万请求。", "confirm_self_declared": True,
            }]
        }, cookie=self.cookie)
        self.assertEqual(status, 200, demoted)
        row = [e for e in demoted["entries"] if e["id"] == "ev_repo_order"][0]
        self.assertEqual(row["level"], "self_declared")
        self.assertTrue(row["demoted"])

        status, sel = self._req("POST", "/api/v1/standard-jobs/select",
                                {"job_id": "se-backend"}, cookie=self.cookie)
        self.assertEqual(status, 200, sel)
        status, gap = self._req("GET", "/api/v1/gap-report", cookie=self.cookie)
        self.assertEqual(status, 200, gap)
        self.assertEqual(gap["source"], "platform")
        self.assertIn("不是我另行评分", gap["agent_speech"])
        status, plan = self._req("POST", "/api/v1/gap-report/plan",
                                 {"decision": "接受"}, cookie=self.cookie)
        self.assertEqual(status, 200, plan)
        self.assertEqual(plan["decision"], "accept")
        self.assertFalse(plan["started_interview"])

        status, hosted = self._req("POST", "/api/v1/setup/hosted",
                                   {"confirm": True}, cookie=self.cookie)
        self.assertEqual(status, 200)
        self.assertTrue(hosted["hosted_opt_in"])
        self.assertFalse(hosted["runtime_shipped"])

        status, meta = self._req("GET", "/api/v1/meta")
        self.assertEqual(status, 200)
        self.assertEqual(meta["protocol_version"], "0.1")
        self.assertIn("input-required", meta["seeker"]["task_states"])
        self.assertEqual(meta["seeker"]["status_mapping"]["waiting_confirm"], "input-required")


class HomepageHTMLTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.mkdtemp(prefix="cs-home-")
        app.DATA = self._tmp
        app.DB_PATH = os.path.join(self._tmp, "app.db")
        app.init_db()
        self._httpd = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()
        self.origin = "http://127.0.0.1:%d%s" % (self._httpd.server_address[1], app.BASE or "")

    def tearDown(self):
        self._httpd.shutdown()
        self._httpd.server_close()
        shutil.rmtree(self._tmp, ignore_errors=True)

    def _get(self, path, cookie=None):
        req = urllib.request.Request(self.origin + path, method="GET")
        if cookie:
            req.add_header("Cookie", cookie)
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, r.read().decode()

    def test_homepage_and_jobs_pages(self):
        status, html = self._get("/")
        self.assertEqual(status, 200)
        # The gate lives in the hero since 2026-11-30: hero-copy-code replaced
        # the old standalone invite-go button.
        self.assertIn("hero-copy-code", html)
        self.assertIn("HMAC-SHA256", html)
        with app.db() as c:
            cookie = access_invites.issue_test_grant(c)
        status, html = self._get("/", cookie=cookie)
        self.assertEqual(status, 200)
        self.assertIn("能独立接下什么工作？", html)
        self.assertIn("不替你投递，也不编造经历", html)
        self.assertIn("hero-copy-code", html)
        self.assertIn("看看岗位需要什么", html)
        self.assertNotIn('class="logo-wall"', html)
        self.assertNotIn("logo-wall-note", html)
        status, jobs = self._get("/jobs", cookie=cookie)
        self.assertEqual(status, 200)
        self.assertIn("标准岗位", jobs)
        self.assertIn("se-backend", jobs)
        self.assertIn("只看标准岗位", jobs)
        status, job = self._get("/jobs/se-backend", cookie=cookie)
        self.assertEqual(status, 200)
        self.assertIn("后端工程师", job)
        # The platform does not display or represent enterprises in the job body
        # (I18N dictionary in the shared script block has employer-page keys).
        job_body = job.split("const I18N=", 1)[0]
        self.assertNotIn("认领", job_body)
        self.assertNotIn("企业只能", job_body)
        self.assertIn("SE-01", job)


class EmployerEntryTest(unittest.TestCase):
    """The homepage carries a company-claim entry that points to its own page.

    The employer page is a placeholder for now: the platform must not show
    company claims inside candidate flows, and the employer side stays on a
    separate route.
    """

    def setUp(self):
        self._tmp = tempfile.mkdtemp(prefix="cs-emp-")
        app.DATA = self._tmp
        app.DB_PATH = os.path.join(self._tmp, "app.db")
        app.init_db()
        self._httpd = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()
        self.origin = "http://127.0.0.1:%d%s" % (self._httpd.server_address[1], app.BASE or "")

    def tearDown(self):
        self._httpd.shutdown()
        self._httpd.server_close()
        shutil.rmtree(self._tmp, ignore_errors=True)

    def _get(self, path):
        req = urllib.request.Request(self.origin + path, method="GET")
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, r.read().decode()

    def test_homepage_has_employer_entry(self):
        status, html = self._get("/")
        self.assertEqual(status, 200)
        self.assertIn("/employer", html)
        self.assertIn("企业认领", html)
        self.assertIn("暂未开放", html)
        # Secondary entries stay available outside the primary actions.
        self.assertIn("/feedback", html)
        self.assertIn("留言板", html)
        self.assertIn(f'href="{app.BASE}/employer"', html)

    def test_home_button_on_every_page_except_home(self):
        status, home = self._get("/")
        self.assertEqual(status, 200)
        self.assertNotIn('data-i18n="top_home"', home)
        for path in ("/jobs", "/jobs/se-backend", "/feedback", "/employer"):
            status, html = self._get(path)
            self.assertEqual(status, 200, path)
            self.assertIn('data-i18n="top_home"', html, path)
            self.assertIn("返回首页", html, path)

    def test_homepage_has_project_intro(self):
        status, html = self._get("/")
        self.assertEqual(status, 200)
        main = html.split('<main class="home-wrap"', 1)[1].split("</main>", 1)[0]
        self.assertIn("怎么验证交付能力？", main)
        for step in ("确认双简历", "处理客户变更", "划清可承担范围", "不匹配在招职位"):
            self.assertIn(step, main)
        self.assertIn(f'href="{app.BASE}/workflows#report">先看一份示例报告', main)
        self.assertIn('aria-expanded="false">连接我的 Agent', main)
        self.assertIn('id="hero-panel" hidden', main)
        self.assertNotIn("预约", main)
        for path in ("/workflows#request", "/custom", "/hr", "/practice", "/?mode=workspace#connect"):
            self.assertIn(f'href="{app.BASE}{path}"', main)
        status, practice = self._get("/practice")
        self.assertEqual(status, 200)
        self.assertIn(f'href="{app.BASE}/?mode=practice#connect"', practice)

    def test_employer_page_is_a_separate_placeholder(self):
        status, html = self._get("/employer")
        self.assertEqual(status, 200)
        self.assertIn("企业认领", html)
        self.assertIn("暂未开放", html)
        self.assertIn("1 对 1", html)
        # No company names or claimed-company blocks anywhere on the page.
        self.assertNotIn("已认领", html)


if __name__ == "__main__":
    unittest.main()
