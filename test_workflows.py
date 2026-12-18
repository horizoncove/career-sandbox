"""End-to-end tests for consent, role boundaries and deterministic shop replay."""
import concurrent.futures
import copy
import json
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import access_invites
import app
import exam_protocol
import setup_codes
import workflows as wf
from test_portfolio import seed_user


class ReplayTest(unittest.TestCase):
    def setUp(self):
        rows = wf.events(True)
        self.first = wf.evaluate(rows, wf.DEFAULT, wf.EXAMPLE_DELIVERY)
        self.rows = rows + wf.customer_change(rows, wf.DEFAULT["points"], example=True)["events"]

    def test_replay_deduplicates_reserves_and_releases(self):
        report = wf.evaluate(self.rows, wf.DEFAULT, wf.EXAMPLE_REVISION, self.first)
        self.assertEqual(report["total"], 100)
        self.assertEqual(report["unverified"], [])
        self.assertEqual(set(report["directions"]), {"任务", "项目", "OPC", "岗位"})
        delivery = {"inbox": ["A", "B", "A", "C", "D"], "ledger": {"10:00": "A", "11:00": "C"},
                    "callbacks": {"B": 16}, "summary": {"booked": 1, "waiting": 1, "cancelled": 1}}
        report = wf.evaluate(self.rows, wf.DEFAULT, delivery, self.first)
        self.assertEqual(report["total"], 0)
        self.assertEqual(report["checks"][1]["expected"], {"12:00": "C", "11:00": "D", "10:00": "E"})
        self.assertEqual(report["checks"][2]["actual"], {"B": 16})
        self.assertIn("证据不足", report["directions"]["岗位"])

    def test_public_report_reproduces_incomplete_revision_without_changing_demo(self):
        revision = copy.deepcopy(wf.EXAMPLE_REVISION)
        revision["ledger"]["11:00"] = "C"
        del revision["summary"]
        report = wf.example_report()
        self.assertEqual(report, wf.evaluate(self.rows, wf.DEFAULT, revision, self.first))
        self.assertEqual(report["supported"], ["inbox", "callbacks"])
        self.assertEqual(report["failed"], ["ledger"])
        self.assertEqual(report["unverified"], ["summary"])
        self.assertEqual(report["total"], 45)
        self.assertEqual(wf.evaluate(self.rows, wf.DEFAULT, wf.EXAMPLE_REVISION, self.first)["total"], 100)

    def test_reschedule_requires_new_booking_and_old_slot_reuse(self):
        for ledger, new, old in (({"12:00": "C", "10:00": "E"}, True, False),
                                 ({"11:00": "C", "10:00": "E"}, False, False),
                                 ({"11:00": "D", "10:00": "E"}, False, True),
                                 (wf.EXAMPLE_REVISION["ledger"], True, True)):
            with self.subTest(ledger=ledger):
                report = wf.evaluate(self.rows, wf.DEFAULT, {"ledger": ledger}, self.first)
                self.assertEqual(report["total"], 35 if new and old else 0)
                self.assertEqual(report["failed"], [] if new and old else ["ledger"])
                self.assertEqual(report["unverified"], ["inbox", "callbacks", "summary"])
                reason = report["checks"][1]["evidence"]
                self.assertEqual("已生效" in reason, new)
                self.assertEqual("D 接替（已释放并复用" in reason, old)
                self.assertIn("E 接替（已释放并复用", reason)

    def test_same_tickets_different_event_order_changes_outcome(self):
        events = self.rows
        events[-2:] = reversed(events[-2:])
        report = wf.evaluate(events, wf.DEFAULT, wf.EXAMPLE_REVISION, self.first)
        self.assertEqual(report["demonstrated"], ["inbox"])
        self.assertEqual(report["failed"], ["ledger", "callbacks", "summary"])
        self.assertIn("10:00 应空闲（仍占用", report["checks"][1]["evidence"])
        self.assertEqual(report["checks"][2]["expected"], {"B": "≤ 15 分钟", "E": "≤ 15 分钟"})
        self.assertEqual(report["checks"][3]["expected"], {"booked": 2, "waiting": 2, "cancelled": 1})

    def test_maximum_points_do_not_mean_whole_chain(self):
        rubric = {"points": {"inbox": 0, "ledger": 0, "callbacks": 70, "summary": 0}, "minutes": 5}
        first = wf.evaluate(wf.events(True), rubric, {"callbacks": {"B": 5}})
        report = wf.evaluate(self.rows, rubric, {"callbacks": {"B": 5}}, first)
        self.assertEqual(report["total"], report["maximum"])
        self.assertEqual(report["demonstrated"], ["callbacks"])
        self.assertEqual(report["unverified"], ["inbox", "ledger", "summary"])
        self.assertIn("尚未验证", report["directions"]["OPC"])
        self.assertNotIn("数据工程师", report["directions"]["岗位"])
        for callbacks in ({"A": 5}, {"B": 6}, {"B": 2, "D": 1}, {}):
            self.assertEqual(wf.evaluate(self.rows, rubric, {"callbacks": callbacks}, first)["total"], 0)

    def test_task_range_needs_both_rounds(self):
        initial = wf.evaluate(wf.events(True), wf.DEFAULT, {"ledger": {"10:00": "B"}, "callbacks": {"B": 3}})
        report = wf.evaluate(self.rows, wf.DEFAULT, wf.EXAMPLE_REVISION, initial)
        self.assertEqual(report["total"], 100)
        self.assertEqual(report["supported"], ["callbacks"])
        self.assertEqual(report["checks"][1]["before"], {"state": "未通过", "actual": {"10:00": "B"}})
        self.assertNotIn("后端工程师", report["directions"]["岗位"])

    def test_no_extraneous_claims_or_non_scenario_values(self):
        for delivery in ({"done": True}, {"cost": 1}, {"inbox": ["stranger"]}, {"callbacks": {"B": True}},
                         {"ledger": {"A": "13:00"}}, {"summary": {"booked": -2}}, {"inbox": [{}]}):
            with self.subTest(delivery=delivery), self.assertRaises(ValueError):
                wf.evaluate(wf.events(True), wf.DEFAULT, delivery)
        self.assertEqual(wf.evaluate(wf.events(True), wf.DEFAULT, {})["total"], 0)

    def test_rubric_rejects_invalid_and_process_dimensions(self):
        for points in ({"hours": 3}, {"split": 10}, {"summary": True}, {"ledger": -1}, {"inbox": 101},
                       {"ledger": 2.5}, dict.fromkeys(wf.STAGES, 0)):
            with self.subTest(points=points), self.assertRaises(ValueError):
                wf.validate_rubric({"minutes": 3, "points": {**wf.DEFAULT["points"], **points}})


class WorkflowHTTPTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.addCleanup(setattr, app, "DATA", app.DATA)
        self.addCleanup(setattr, app, "DB_PATH", app.DB_PATH)
        app.DATA = temp.name
        app.DB_PATH = os.path.join(temp.name, "app.db")
        app.init_db()
        app._RATE.clear()
        with app.db() as c:
            for uid in (1, 2):
                seed_user(c, uid, f"{uid}@example.test")
                c.execute("INSERT INTO sessions VALUES (?,?,?)", (f"browser-{uid}", uid, "2099-01-01"))
                setup_codes.connect_from_invite(c, uid, token_hash=exam_protocol.hash_secret(f"fixture-{uid}"))
        server = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.origin = "http://127.0.0.1:%s%s" % (server.server_port, app.BASE)
        self.consent = {"brief_id": "sample", "resumes": copy.deepcopy(wf.EXAMPLE_RESUMES), "consent": True}

    def post(self, action, payload, *, browser=None, agent=None, confirm=True, status=200):
        headers = {"Content-Type": "application/json"}
        if confirm:
            headers["X-Career-Workspace"] = "workflow"
        if browser:
            headers["Cookie"] = f"cs_live=1; cs_session=browser-{browser}"
        if agent:
            headers["Authorization"] = f"Bearer fixture-{agent}"
        request = urllib.request.Request(self.origin + "/api/v1/workflows/" + action,
                                         data=json.dumps(payload).encode(), headers=headers)
        try:
            response = urllib.request.urlopen(request, timeout=5)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            result = json.load(response)
            self.assertEqual(response.status, status, result)
            return result

    def test_example_has_no_private_records(self):
        with urllib.request.urlopen(self.origin + "/workflows", timeout=5) as response:
            page = response.read().decode()
            self.assertIn("重放并验收", page)
            report = page.split('<section id="wf-report">', 1)[1].split('<section id="wf-choice"', 1)[0]
            for phrase in ("不是你的成绩", "已验证", "未通过", "未验证", "初交记录 3 项", "11:00 未释放", "45/100"):
                self.assertIn(phrase, report)
            for name in ("scenario", "demo", "request", "pair", "consent"):
                self.assertIn(f'id="wf-{name}" hidden', page)
            self.assertIsNone(response.headers.get("Set-Cookie"))
        brief = self.post("brief", {"brief_id": "sample"})
        self.assertEqual(len({s["role"] for s in brief["stages"].values()}), 4)
        result = self.post("simulate", {"rubric": brief["rubric"], "delivery": brief["example_delivery"]})
        self.assertTrue(result["demo"])
        self.assertEqual(result["report"]["total"], 100)
        revised = copy.deepcopy(wf.EXAMPLE_REVISION)
        revised["ledger"]["11:00"] = "C"
        failed = self.post("simulate", {"rubric": brief["rubric"], "delivery": brief["example_delivery"],
                                        "revision": revised})
        self.assertEqual(failed["report"], result["report"])
        self.assertEqual(failed["change"]["report"]["total"], 65)
        check = failed["change"]["report"]["checks"][1]
        self.assertEqual(check["state"], "未通过")
        self.assertIn("已生效", check["evidence"])
        self.assertIn("11:00 未释放", check["evidence"])
        self.assertEqual(check["before"]["actual"], {"10:00": "A", "11:00": "C"})
        self.assertEqual(check["event_ids"], list(range(1, 9)))
        self.assertEqual(self.post("history", {"version": wf.VERSION}, browser=1)["runs"], [])
        self.post("brief", {"brief_id": "missing"}, status=404)

    def test_real_gate_to_published_brief_without_workspace_or_auto_consent(self):
        def request(path, data, cookie=None):
            headers = {"Content-Type": "application/json", "X-Career-Workspace": "workflow"}
            if cookie:
                headers["Cookie"] = cookie
            req = urllib.request.Request(self.origin + "/api/v1/" + path, json.dumps(data).encode(), headers)
            with urllib.request.urlopen(req, timeout=5) as response:
                cookies = response.headers.get_all("Set-Cookie") or []
                return json.load(response), "; ".join(c.split(";", 1)[0] for c in cookies)

        rubric = {**wf.DEFAULT, "minutes": 9}
        brief = self.post("publish", {"rubric": rubric})["brief_id"]
        wait, pending = request("invite/wait", {"fresh": True})
        bind = {"wait_id": wait["wait_id"]}
        quiz, _ = request("invite/quiz/start", bind)
        with app.db() as c:
            answers = access_invites.quiz_expected(c, quiz["quiz_id"])
        agent, _ = request("invite/quiz/submit", {**bind, "quiz_id": quiz["quiz_id"], "answers": answers})
        poll, grant = request("invite/wait/poll", {}, pending)
        self.assertTrue(poll["granted"])
        landing = urllib.request.Request(self.origin + "/?brief=" + brief, headers={"Cookie": grant})
        with urllib.request.urlopen(landing, timeout=5) as response:
            self.assertIn(f'id="hero-next" href="{app.BASE}/workflows?brief={brief}#pair"', response.read().decode())
        history, _ = request("workflows/history", {"version": wf.VERSION}, grant)
        self.assertEqual(history["runs"], [])
        ref, _ = request("workflows/authorize", {**self.consent, "brief_id": brief}, grant)
        req = urllib.request.Request(self.origin + "/api/v1/workflows/packet", json.dumps(ref).encode(),
                                     {"Authorization": "Bearer " + agent["agent_token"], "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=5) as response:
            packet = json.load(response)["packet"]
        self.assertEqual(packet["brief_id"], brief)
        self.assertEqual(packet["rubric"], rubric)
        self.assertEqual(packet["resumes"], self.consent["resumes"])

    def test_private_consent_and_agent_are_both_required(self):
        self.post("authorize", self.consent, status=401)
        self.post("authorize", self.consent, agent=1, status=401)
        self.post("authorize", self.consent, browser=1, confirm=False, status=401)
        self.post("authorize", self.consent, browser=1, agent=1, status=401)
        self.post("authorize", {**self.consent, "consent": 1}, browser=1, status=403)
        self.post("authorize", {**self.consent, "files": []}, browser=1, status=400)
        for bad in ([], ["private"], ["plan", "plan"], [True], [["plan"]]):
            malformed = copy.deepcopy(self.consent)
            malformed["resumes"]["agent"]["capabilities"] = bad
            self.post("authorize", malformed, browser=1, status=400)
        self.consent["resumes"]["human"] = {"ai_uses": [], "review": []}
        self.post("authorize", self.consent, browser=1, status=400)
        self.post("history", {"version": wf.VERSION}, agent=1, status=401)
        self.assertEqual(self.post("history", {"version": wf.VERSION}, browser=1)["runs"], [])

    def test_owner_session_isolation_and_revocation(self):
        ref = self.post("authorize", self.consent, browser=1)
        self.post("packet", ref, browser=1, status=401)
        self.post("packet", ref, agent=2, status=404)
        self.post("revoke", ref, browser=2, status=404)
        self.assertEqual(self.post("history", {"version": wf.VERSION}, browser=2)["runs"], [])
        self.post("revoke", ref, browser=1)
        self.post("packet", ref, agent=1, status=404)
        ref = self.post("authorize", self.consent, browser=1)
        with app.db() as c:
            setup_codes.revoke(c, 1)
        self.post("packet", ref, agent=1, status=401)
        self.post("authorize", self.consent, browser=1, status=409)

    def test_history_remains_reachable_after_fifty_and_never_crosses_owners(self):
        with app.db() as c:
            refs = [wf.workspace_request(c, 1, "authorize", self.consent) for _ in range(51)]
        page = self.post("history", {"version": wf.VERSION}, browser=1)
        self.assertEqual(len(page["runs"]), 50)
        self.assertEqual(page["next_before"], refs[1]["id"])
        older = {"version": wf.VERSION, "before": page["next_before"]}
        self.assertEqual(self.post("history", older, browser=2)["runs"], [])
        last = self.post("history", older, browser=1)
        self.assertEqual([run["id"] for run in last["runs"]], [refs[0]["id"]])
        self.assertIsNone(last["next_before"])
        self.post("revoke", refs[0], browser=1)
        self.assertEqual(self.post("history", older, browser=1)["runs"], [])

    def test_consent_cannot_silently_switch_agent_between_display_and_submit(self):
        def history():
            return self.post("history", {"version": wf.VERSION}, browser=1)

        consent = {**self.consent, "connection_id": history()["connection_id"]}
        ref = self.post("authorize", consent, browser=1)
        with app.db() as c:
            setup_codes.revoke(c, 1)
        self.assertIsNone(history()["connection_id"])
        with app.db() as c:
            code = setup_codes.issue_code(c, 1, None, base=self.origin)["setup_code"]
            session = setup_codes.connect(c, code, {})
        current = history()
        self.assertEqual(current["connection_id"], session["session_id"])
        self.assertEqual(current["detached"], [ref["id"]])
        self.post("authorize", consent, browser=1, status=409)
        self.post("authorize", {**consent, "connection_id": current["connection_id"]}, browser=1)
        self.assertEqual(len(history()["runs"]), 2)

    def test_formal_delivery_uses_private_events_not_example_values(self):
        ref = self.post("authorize", self.consent, browser=1)
        run = self.post("packet", ref, agent=1)
        self.assertIsNone(run["change"])
        packet = run["packet"]
        self.post("revise", {**ref, "delivery": {}}, agent=1, status=409)
        body = {**ref, "resumes": packet["resumes"], "delivery": packet["delivery_format"]}
        self.post("submit", body, agent=1, status=400)
        self.assertIsNone(self.post("packet", ref, agent=1)["change"])
        first, conflict, _, original = packet["events"]
        body["delivery"] = {"inbox": [r["ticket"] for r in (first, conflict, original)],
                            "ledger": {r["slot"]: r["ticket"] for r in (first, original)},
                            "callbacks": {conflict["ticket"]: 10},
                            "summary": {"booked": 2, "waiting": 1, "cancelled": 0}}
        initial = self.post("submit", body, agent=1)
        self.assertEqual(initial["report"]["total"], 100)
        self.assertEqual(initial, self.post("submit", body, agent=1))
        move, replacement, *last = initial["change"]["events"]
        final = next(row for row in last if row["channel"] == "电话")
        inbox = [row["ticket"] for row in (first, conflict, original, replacement, final)]
        ledger = {move["slot"]: move["ticket"], original["slot"]: replacement["ticket"]}
        callbacks = {conflict["ticket"]: 15}
        if last[0]["channel"] == "取消":
            ledger[final["slot"]] = final["ticket"]
        else:
            callbacks[final["ticket"]] = 5
        revision = {**ref, "delivery": {"inbox": inbox, "ledger": ledger, "callbacks": callbacks,
                                       "summary": {"booked": len(ledger), "waiting": len(callbacks), "cancelled": 1}}}
        self.post("revise", revision, browser=1, status=401)
        self.post("revise", revision, agent=2, status=404)
        self.post("revise", {**revision, "minutes": 99}, agent=1, status=400)
        self.post("revise", {**ref, "delivery": {}}, agent=1, status=400)
        self.assertEqual(self.post("packet", ref, agent=1), initial)
        result = self.post("revise", revision, agent=1)
        self.assertEqual(self.post("revise", revision, agent=1), result)
        self.assertEqual(result["packet"], packet)
        self.assertEqual(result["report"], initial["report"])
        self.assertEqual(self.post("history", {"version": wf.VERSION}, browser=1)["runs"], [result])
        self.post("revise", {**ref, "delivery": {}}, agent=1, status=409)
        report = result["change"]["report"]
        self.assertEqual(report["total"], 100)
        self.assertEqual(report["supported"], list(wf.STAGES))
        self.assertIn("已释放并复用", report["checks"][1]["evidence"])
        self.assertEqual(report["failed"], [])
        self.assertEqual(report["unverified"], [])
        self.post("revoke", ref, browser=1)
        self.post("revise", revision, agent=1, status=404)

    def test_published_brief_pair_submission_and_retries(self):
        rubric = {"points": {"inbox": 12, "ledger": 0, "callbacks": 33, "summary": 3}, "minutes": 7}
        brief = self.post("publish", {"rubric": rubric})
        self.assertEqual(self.post("brief", brief)["rubric"], rubric)
        ref = self.post("authorize", {**self.consent, **brief}, browser=1)
        packet = self.post("packet", ref, agent=1)["packet"]
        self.assertEqual(packet["rubric"], rubric)
        self.assertNotIn("ledger", packet["delivery_format"])
        inbox = list(dict.fromkeys(row["ticket"] for row in packet["events"]))
        self.assertNotEqual(inbox, wf.EXAMPLE_DELIVERY["inbox"])
        submission = {**ref, "resumes": packet["resumes"], "delivery": {"inbox": inbox}}
        self.post("submit", submission, browser=1, status=401)
        self.post("submit", submission, agent=2, status=404)
        self.post("submit", {**submission, "rubric": wf.DEFAULT}, agent=1, status=400)
        self.post("submit", {**submission, "delivery": {"ledger": {}}}, agent=1, status=400)
        changed = copy.deepcopy(submission)
        changed["resumes"]["human"]["ai_uses"].append("prototype")
        self.post("submit", changed, agent=1, status=403)
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            results = list(pool.map(lambda _: self.post("submit", submission, agent=1), range(3)))
        self.assertEqual(results, [results[0]] * 3)
        report = results[0]["report"]
        self.assertEqual((report["total"], report["maximum"]), (12, 48))
        self.assertEqual([r["state"] for r in report["checks"]], ["已验证", "未验证", "未验证", "未验证"])
        self.assertIn("未纳入", report["checks"][1]["evidence"])
        self.assertIn("未提交", report["checks"][2]["evidence"])
        self.post("submit", {**submission, "delivery": {}}, agent=1, status=409)
        self.assertEqual(self.post("history", {"version": wf.VERSION}, browser=1)["runs"], results[:1])
        self.post("revoke", ref, browser=1)
        self.post("submit", submission, agent=1, status=404)


if __name__ == "__main__":
    unittest.main()
