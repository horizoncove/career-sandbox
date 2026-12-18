"""Optional Chromium regression against an isolated local server (see docs/internal-test.md)."""
import json
import os
import re
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from unittest.mock import patch

import access_invites
import app


@unittest.skipUnless(os.environ.get("CS_TEST_CHROME"), "set CS_TEST_CHROME and install Playwright")
class WorkflowBrowserTest(unittest.TestCase):
    def setUp(self):
        from playwright.sync_api import sync_playwright

        temp = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.multiple(app, DATA=temp, DB_PATH=os.path.join(temp, "app.db")))
        app.init_db()
        app._RATE.clear()
        server = self.enterContext(ThreadingHTTPServer(("127.0.0.1", 0), app.Handler))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        self.root = f"http://127.0.0.1:{server.server_port}{app.BASE}"
        pw = self.enterContext(sync_playwright())
        browser = pw.chromium.launch(executable_path=os.environ["CS_TEST_CHROME"])
        self.addCleanup(browser.close)
        self.page = browser.new_page(viewport={"width": 320, "height": 720}, locale="zh-CN")
        self.page.set_default_timeout(5000)
        self.errors = []
        self.page.on("pageerror", lambda error: self.errors.append(str(error)))

    def check_width(self):
        self.assertEqual(self.errors, [])
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= innerWidth"))

    def agent(self, path, body, token=None):
        # Independent HTTP requests: no cookies, browser headers, or server-side answer key.
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = "Bearer " + token
        req = urllib.request.Request(self.root + "/api/v1/" + path, json.dumps(body).encode(), headers)
        with urllib.request.urlopen(req, timeout=5) as response:
            return json.load(response)

    def test_shared_brief_mobile_recovery_and_two_snapshots(self):
        p = self.page
        p.goto(self.root + "/")
        p.locator('.home-links a[href$="#request"]').click()
        p.fill("#wf-points-inbox", "12")
        p.fill("#wf-points-ledger", "0")
        p.fill("#wf-minutes", "6")
        self.assertIn("57 分", p.inner_text("#wf-total"))
        p.click("#wf-build button")
        share = p.get_attribute("#wf-link a", "href")
        self.check_width()
        p.reload()
        self.assertEqual(share, p.get_attribute("#wf-link a", "href"))
        p.goto(share.split("#")[0])
        p.wait_for_selector("#wf-connect-link")
        self.assertEqual(p.url, share)
        self.assertIn("6 分钟", p.inner_text("#wf-terms"))
        self.assertFalse(p.is_visible("#wf-consent"))
        p.click("#wf-connect-link")
        p.click("#hero-copy-code")
        p.wait_for_selector("#hero-snippet")
        snippet = p.inner_text("#hero-snippet")
        self.assertIn(self.root + "/api/v1/invite/quiz/start", snippet)
        self.check_width()
        p.reload()
        p.click("#hero-copy-code")
        p.wait_for_selector("#hero-snippet")
        self.assertTrue(snippet == p.inner_text("#hero-snippet"))

        # A human invite opens the gate but has no Agent token. Connect via
        # the public setup protocol before authorizing either résumé.
        with app.db() as c:
            invite = access_invites.mint_one(c)
        response = p.request.post(self.root + "/api/v1/invite/redeem", data={"code": invite})
        self.assertTrue(response.ok)
        p.goto(share)
        p.wait_for_selector("#wf-setup")
        self.assertFalse(p.is_visible("#wf-consent"))
        p.click("#wf-setup")
        p.wait_for_function("document.querySelector('#wf-setup-text').textContent.length > 0")
        code = re.search(r"CS-SETUP-[A-Z0-9]+", p.inner_text("#wf-setup-text"))[0]
        token = self.agent("setup/connect", {"setup_code": code})["agent_token"]
        p.click("#wf-refresh")
        p.wait_for_selector("#wf-consent")
        p.check("#wf-ok")
        p.check('#wf-resumes [value="extract"]')
        self.assertFalse(p.is_checked("#wf-ok"))
        p.check('#wf-resumes [value="analyse"]')
        p.check("#wf-ok")
        p.click("#wf-consent button")
        p.wait_for_selector("#wf-history .big")
        self.check_width()
        instruction = p.text_content("#wf-history pre")
        ref = {"id": re.search(r"wf_[a-f0-9]{24}", instruction)[0]}
        run = self.agent("workflows/packet", ref, token)
        packet = run["packet"]
        self.assertIsNone(run["change"])
        self.assertIn(packet["brief_id"], share)
        self.assertEqual(packet["rubric"]["minutes"], 6)
        self.assertNotIn("ledger", packet["delivery_format"])
        tickets = list(dict.fromkeys(row["ticket"] for row in packet["events"]))
        first = self.agent("workflows/submit", {
            **ref, "resumes": packet["resumes"], "delivery": {"inbox": tickets}}, token)
        self.assertEqual(first["report"]["total"], 12)
        p.reload()
        p.wait_for_selector("#wf-history .wf-check")
        self.assertIn("等待变更交付", p.inner_text("#wf-history"))
        # Intentionally submit incomplete work, including one late callback.
        revision = {"inbox": tickets, "callbacks": {tickets[1]: 7}}
        result = self.agent("workflows/revise", {**ref, "delivery": revision}, token)
        self.assertEqual(result["change"]["report"]["total"], 0)
        p.click("#wf-history .wf-check")
        p.wait_for_selector(".cx-attempt > .wf-report")
        self.assertEqual(p.inner_text("#toast"), "已刷新私人记录")
        text = p.inner_text("#wf-history")
        for phrase in ("初交 12/57 → 变更后 0/57", "未通过 · 归集订单、异常回访",
                       "未验证（缺交） · 交接对账", "不验收 · 核对排期"):
            self.assertIn(phrase, text)
        with p.expect_download() as info:
            p.click(".wf-save")
        content = info.value.path().read_text(encoding="utf-8")
        self.assertFalse(token in content or ref["id"] in content)
        snapshot = json.loads(content)
        self.assertNotIn("resumes", snapshot)
        self.assertEqual(snapshot["report"], first["report"])
        self.assertEqual(snapshot["change"]["report"], result["change"]["report"])
        self.check_width()
        p.goto(self.root + "/workflows#pair")
        p.wait_for_selector("#wf-history .wf-remove")
        p.once("dialog", lambda dialog: dialog.accept())
        p.click(".wf-remove")
        p.wait_for_selector("#wf-history:empty", state="attached")
        p.get_by_text("已撤销并删除本次记录。", exact=True).wait_for()
        with self.assertRaises(urllib.error.HTTPError) as caught:
            self.agent("workflows/packet", ref, token)
        self.assertEqual(caught.exception.code, 404)
        self.check_width()

    def test_demo_is_not_a_private_score(self):
        p = self.page
        p.goto(self.root + "/workflows#demo")
        p.click("#wf-try button")
        p.click("#wf-revise .big")
        p.wait_for_selector("#wf-result .wf-score")
        self.assertIn("65 / 100", p.inner_text("#wf-result"))
        self.assertIn("不是正式成绩", p.inner_text("#wf-result"))
        p.uncheck('#wf-revised-items [name="summary"]')
        p.click("#wf-revise .big")
        p.wait_for_selector("#wf-result .wf-score")
        self.assertIn("45 / 100", p.inner_text("#wf-result"))
        p.check('#wf-revised-items [name="summary"]')
        p.select_option("#wf-revised-items select", index=1)
        p.click("#wf-revise .big")
        p.wait_for_selector("#wf-result .wf-score")
        self.assertIn("100 / 100", p.inner_text("#wf-result"))
        self.check_width()
