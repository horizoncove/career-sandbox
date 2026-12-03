# -*- coding: utf-8 -*-
"""Stdlib tests for the Career Sandbox agent exam protocol.

The v0.1 redeem/next/answer/finish API is covered in test_exam_protocol.py.
"""
from __future__ import annotations

import json
import os
import shutil
import sqlite3
import tempfile
import time
import unittest

import app


JD = (
    "Associate Product Manager (Growth). Partner with engineering to reduce "
    "onboarding friction and run A/B tests on activation."
)
RESUME = (
    "Jane Chen, PM. Led onboarding experiments at a payments company. "
    "Wrote SQL funnels and shipped a pre-check for merchant documents."
)
ANSWER_MOCK = (
    "According to the saved resume, Jane Chen led onboarding experiments "
    "and wrote SQL funnels. The archive does not state a numeric lift."
)
ANSWER_SANDBOX = (
    "The drop-off sits in document verification. A lightweight pre-check "
    "should collect the required files before review begins. The metric "
    "that would show it worked is the share of merchants who complete "
    "verification on the first pass, owned by the onboarding PM."
)


class AgentProtocolTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.mkdtemp(prefix="cs-agent-")
        app.DATA = self._tmp
        app.DB_PATH = os.path.join(self._tmp, "app.db")
        self._llm_key = app.LLM_KEY
        app.LLM_KEY = ""
        self.ask_calls = 0
        self.task_calls = 0
        self.finish_calls = 0
        self.eval_calls = 0
        app.init_db()
        with app.db() as c:
            c.execute(
                "INSERT INTO users(email,pw,name,credits,created_at) VALUES(?,?,?,?,?)",
                ("agent-test@example.com", "x", "Tester", 40, app.now()),
            )
            self.uid = int(c.execute("SELECT id FROM users WHERE email=?",
                                     ("agent-test@example.com",)).fetchone()["id"])
            c.execute(
                "INSERT INTO profiles(user_id,base_resume,weakness,highlights,updated_at) "
                "VALUES(?,?,?,?,?)",
                (self.uid, RESUME, "[]", "[]", app.now()),
            )

    def tearDown(self):
        app.LLM_KEY = self._llm_key
        shutil.rmtree(self._tmp, ignore_errors=True)

    def _me(self, c):
        return c.execute("SELECT * FROM users WHERE id=?", (self.uid,)).fetchone()

    def _ask(self, *_a, **_k):
        self.ask_calls += 1
        return "What baseline did the archive use for that result?"

    def _task(self, _jd):
        self.task_calls += 1
        return {
            "title": "Verification memo",
            "brief": "Structure the drop-off and name a metric.",
            "deliverable": "A short memo.",
            "minutes": 15,
        }

    def _finish(self, *_a, **_k):
        self.finish_calls += 1
        return {
            "score": 81,
            "report": {
                "verdict": "The agent stayed in the archive and named gaps.",
                "highs": ["Grounded claims"],
                "fatal": ["One uncited figure was declined"],
                "sample": "According to the archive, Jane Chen led onboarding experiments.",
            },
            "weakness": ["uncited claims"],
        }

    def _eval(self, _st, _output):
        self.eval_calls += 1
        return {"total": 84, "usability": 86, "orchestration": 81, "grade": "A",
                "comment": "Complete memo against the brief. No invented employers."}

    def _assert_packet(self, nxt, run, raw=None):
        blob = json.dumps(nxt, ensure_ascii=False)
        self.assertEqual(nxt["runId"], run["id"])
        self.assertIn(nxt["kind"], ("mock", "sandbox"))
        self.assertIn("job", nxt)
        self.assertGreaterEqual(len(nxt["job"].get("jd") or ""), 40)
        self.assertTrue(nxt.get("archive"))
        self.assertIsInstance(nxt.get("rules"), list)
        self.assertGreaterEqual(len(nxt["rules"]), 4)
        rules = " ".join(nxt["rules"])
        self.assertTrue("Personal Agent" in rules or "personal agent" in rules)
        self.assertIn("history", nxt)
        self.assertTrue(nxt.get("total"))
        self.assertTrue(nxt.get("round"))
        self.assertNotIn("token", nxt)
        self.assertNotIn("token_hash", nxt)
        if raw:
            self.assertNotIn(raw, blob)
        self.assertNotIn("cs_ag_", blob)

    def test_hash_lookup(self):
        raw = app.mint_agent_token()
        self.assertTrue(raw.startswith("cs_ag_"))
        digest = app.hash_agent_token(raw)
        self.assertEqual(len(digest), 64)
        self.assertEqual(digest, app.hash_agent_token(raw))
        self.assertNotEqual(digest, app.hash_agent_token(raw + "x"))
        with app.db() as c:
            c.execute(
                "INSERT INTO runs(id,user_id,mode,job_title,jd,state,result,created_at,updated_at) "
                "VALUES(?,?,?,?,?,?,?,?,?)",
                ("runhash", self.uid, "MOCK_INTERVIEW", "", JD, "{}", "{}", app.now(), app.now()),
            )
            stored, exp = app.issue_agent_token(c, "runhash", self.uid)
            self.assertTrue(stored.startswith("cs_ag_"))
            row, err = app.lookup_agent_token(c, stored)
            self.assertIsNone(err)
            self.assertEqual(row["run_id"], "runhash")
            self.assertEqual(row["token_hash"], app.hash_agent_token(stored))
            # Raw token is not persisted on the row or in state.
            dumped = json.dumps(dict(row), ensure_ascii=False)
            self.assertNotIn(stored, dumped)
            run = c.execute("SELECT * FROM runs WHERE id=?", ("runhash",)).fetchone()
            self.assertNotIn(stored, run["state"] or "")

    def test_expired_and_revoked_unauthorized(self):
        with app.db() as c:
            c.execute(
                "INSERT INTO runs(id,user_id,mode,job_title,jd,state,result,created_at,updated_at) "
                "VALUES(?,?,?,?,?,?,?,?,?)",
                ("runexp", self.uid, "MOCK_INTERVIEW", "", JD, "{}", "{}", app.now(), app.now()),
            )
            raw, _exp = app.issue_agent_token(c, "runexp", self.uid)
            c.execute(
                "UPDATE agent_tokens SET expires=? WHERE token_hash=?",
                ("2000-01-01 00:00:00", app.hash_agent_token(raw)),
            )
            row, err = app.lookup_agent_token(c, raw)
            self.assertIsNone(row)
            self.assertEqual(err, "unauthorized")

            raw2, _ = app.issue_agent_token(c, "runexp", self.uid)
            app.revoke_tokens_for_run(c, "runexp")
            row, err = app.lookup_agent_token(c, raw2)
            self.assertIsNone(row)
            self.assertEqual(err, "unauthorized")

            row, err = app.lookup_agent_token(c, "nope")
            self.assertIsNone(row)
            self.assertEqual(err, "unauthorized")
            row, err = app.lookup_agent_token(c, "cs_ag_not-a-real-token")
            self.assertIsNone(row)
            self.assertEqual(err, "unauthorized")

    def test_mock_next_reply_until_done_without_llm(self):
        self.ask_calls = 0
        with app.db() as c:
            payload, err, code = app.start_agent_session(
                c, self._me(c), "mock", JD, lang="en", ask_question=self._ask)
            self.assertIsNone(err, err)
            self.assertEqual(code, 200)
            self.assertEqual(self.ask_calls, 1)
            rid = payload["runId"]
            raw = payload["token"]
            self.assertTrue(payload["snippet"])
            self.assertIn(raw, payload["snippet"])
            self.assertIn("/api/agent/next", payload["snippet"])
            self.assertIn("/api/agent/reply", payload["snippet"])
            self.assertNotIn("choices[0]", payload["snippet"])
            self.assertTrue(payload.get("newExam"))
            self.assertEqual(int(self._me(c)["credits"]), 38)

            run = c.execute("SELECT * FROM runs WHERE id=?", (rid,)).fetchone()
            nxt = app.agent_next_payload(run)
            self.assertEqual(nxt["type"], "question")
            self.assertEqual(nxt["round"], 1)
            self.assertEqual(nxt["remaining"], 6)

            for i in range(6):
                run = c.execute("SELECT * FROM runs WHERE id=?", (rid,)).fetchone()
                out, err, code = app.apply_agent_reply(c, run, ANSWER_MOCK, ask_question=self._ask)
                self.assertIsNone(err, err)
                self.assertEqual(code, 200)
                if i < 5:
                    self.assertEqual(out["type"], "question")
                    self.assertTrue(out.get("question"))
                else:
                    self.assertEqual(out["type"], "done")

            self.assertEqual(self.ask_calls, 1 + 5)  # Q1 on start, Q2–Q6 on replies
            run = c.execute("SELECT * FROM runs WHERE id=?", (rid,)).fetchone()
            self.assertEqual(app.agent_next_payload(run)["type"], "done")
            out, err, code = app.apply_agent_reply(c, run, ANSWER_MOCK, ask_question=self._ask)
            self.assertEqual(code, 409)
            self.assertEqual(err, "run finished")
            self.assertEqual(int(self._me(c)["credits"]), 38 - 12)
            self.assertFalse(app.run_finished(run))

            # GET-style next never asks the model.
            calls = self.ask_calls
            app.agent_next_payload(run)
            self.assertEqual(self.ask_calls, calls)

            # Short answer rejected before any write when still open: start a fresh user run later.

    def test_short_mock_answer_rejected(self):
        self.ask_calls = 0
        with app.db() as c:
            payload, err, _ = app.start_agent_session(
                c, self._me(c), "mock", JD, ask_question=self._ask)
            self.assertIsNone(err)
            run = c.execute("SELECT * FROM runs WHERE id=?", (payload["runId"],)).fetchone()
            out, err, code = app.apply_agent_reply(c, run, "too short", ask_question=self._ask)
            self.assertEqual(code, 400)
            self.assertEqual(err, "answer too short")
            run = c.execute("SELECT * FROM runs WHERE id=?", (payload["runId"],)).fetchone()
            _n_q, n_a = app.hist_counts(app.load_run_state(run).get("history"))
            self.assertEqual(n_a, 0)
            self.assertEqual(self.ask_calls, 1)

    def test_sandbox_task_reply_done(self):
        self.task_calls = 0
        self.ask_calls = 0
        with app.db() as c:
            payload, err, code = app.start_agent_session(
                c, self._me(c), "sandbox", JD, make_task=self._task, ask_question=self._ask)
            self.assertIsNone(err, err)
            self.assertEqual(code, 200)
            self.assertEqual(self.task_calls, 1)
            self.assertEqual(self.ask_calls, 0)
            self.assertEqual(int(self._me(c)["credits"]), 37)
            rid = payload["runId"]
            self.assertEqual(payload["task"]["title"], "Verification memo")
            run = c.execute("SELECT * FROM runs WHERE id=?", (rid,)).fetchone()
            nxt = app.agent_next_payload(run)
            self.assertEqual(nxt["type"], "task")
            self.assertEqual(nxt["task"]["title"], "Verification memo")

            out, err, code = app.apply_agent_reply(c, run, ANSWER_SANDBOX)
            self.assertIsNone(err, err)
            self.assertEqual(out["type"], "done")
            self.assertEqual(int(self._me(c)["credits"]), 37)  # no extra charge
            run = c.execute("SELECT * FROM runs WHERE id=?", (rid,)).fetchone()
            self.assertEqual(app.agent_next_payload(run)["type"], "done")
            st = app.load_run_state(run)
            self.assertTrue(app.sandbox_submitted(st))
            self.assertIn("first pass", st.get("draft") or "")
            # evaluate not auto-called: no result yet
            self.assertFalse(app.run_finished(run))
            out, err, code = app.apply_agent_reply(c, run, ANSWER_SANDBOX)
            self.assertEqual(code, 409)

    def test_status_does_not_leak_raw_token(self):
        self.ask_calls = 0
        with app.db() as c:
            payload, err, _ = app.start_agent_session(
                c, self._me(c), "mock", JD, lang="zh", ask_question=self._ask)
            self.assertIsNone(err)
            raw = payload["token"]
            run = c.execute("SELECT * FROM runs WHERE id=?", (payload["runId"],)).fetchone()
            status = app.agent_status_payload(c, run, self._me(c))
            blob = json.dumps(status, ensure_ascii=False)
            self.assertNotIn(raw, blob)
            self.assertNotIn("token_hash", blob)
            self.assertNotIn("cs_ag_", blob)
            self.assertNotIn("token", status)
            self.assertEqual(status["phase"], "waiting_agent")
            self.assertEqual(status["kind"], "mock")
            self.assertEqual(status["runId"], payload["runId"])
            self.assertTrue(status["history"])
            run = c.execute("SELECT * FROM runs WHERE id=?", (payload["runId"],)).fetchone()
            out, err, _ = app.apply_agent_reply(c, run, ANSWER_MOCK, ask_question=self._ask)
            self.assertIsNone(err)
            run = c.execute("SELECT * FROM runs WHERE id=?", (payload["runId"],)).fetchone()
            status = app.agent_status_payload(c, run, self._me(c))
            self.assertEqual(status["phase"], "in_progress")
            self.assertNotIn(raw, json.dumps(status))
            self.assertNotIn(payload["snippet"], json.dumps(status))
            # Revoking the token does not put it into the status payload.
            app.revoke_tokens_for_run(c, payload["runId"])
            row, err = app.lookup_agent_token(c, raw)
            self.assertEqual(err, "unauthorized")
            status = app.agent_status_payload(c, run, self._me(c))
            self.assertEqual(status["phase"], "expired")
            self.assertNotIn(raw, json.dumps(status))
            self.assertNotIn("token", status)

    def test_builtin_test_jobs(self):
        jobs = app.test_jobs_public()
        self.assertEqual(len(jobs), 8)
        ids = {j["id"] for j in jobs}
        self.assertEqual(ids, {
            "tx-hhs-ai-engineer",
            "gap-ai-llm-engineer",
            "amazon-alexa-mle",
            "luma-pm-applied-research",
            "xiwen-short-drama-writer",
            "shudian-ai-drama-producer",
            "gimc-ad-optimizer",
            "zihao-douyin-zhongkong",
        })
        for j in jobs:
            self.assertGreaterEqual(len(j["jd"]), 200)
            self.assertTrue(j["title"] and j["company"] and j["source_url"])
            blob = j["title"] + j["company"] + j["location"] + j["jd"]
            self.assertTrue(any("一" <= ch <= "鿿" for ch in blob))

    def test_mock_start_without_resume_uses_sample_archive(self):
        self.ask_calls = 0
        with app.db() as c:
            c.execute("DELETE FROM profiles WHERE user_id=?", (self.uid,))
            payload, err, code = app.start_agent_session(
                c, self._me(c), "mock", JD, lang="zh", ask_question=self._ask)
            self.assertIsNone(err, err)
            self.assertEqual(code, 200)
            self.assertTrue(payload["sampleArchive"])
            self.assertTrue(payload["question"])
            run = c.execute("SELECT * FROM runs WHERE id=?", (payload["runId"],)).fetchone()
            st = app.load_run_state(run)
            self.assertTrue(st.get("sample_archive"))
            self.assertIn("not a real person", (st.get("archive_resume") or "").lower())
            pr = c.execute("SELECT * FROM profiles WHERE user_id=?", (self.uid,)).fetchone()
            self.assertIsNone(pr)
            self.assertEqual(app.run_resume_text(pr, st)[:20], st["archive_resume"][:20])
            nxt = app.agent_next_payload(run, c)
            self.assertEqual(nxt.get("archiveSource"), "TEST_RESUME")
            self.assertIn("not a real person", (nxt.get("archive") or "").lower())
            self._assert_packet(nxt, run, payload["token"])




    def test_fresh_generate_does_not_continue_history(self):
        with app.db() as c:
            first, err, _ = app.start_agent_session(
                c, self._me(c), "mock", JD, lang="en", ask_question=self._ask)
            self.assertIsNone(err, err)
            rid1, tok1 = first["runId"], first["token"]
            run = c.execute("SELECT * FROM runs WHERE id=?", (rid1,)).fetchone()
            out, err, _ = app.apply_agent_reply(c, run, ANSWER_MOCK, ask_question=self._ask)
            self.assertIsNone(err)
            self.assertEqual(out["type"], "question")

            second, err, _ = app.start_agent_session(
                c, self._me(c), "mock", JD, lang="en", ask_question=self._ask)
            self.assertIsNone(err)
            self.assertTrue(second.get("newExam"))
            self.assertNotEqual(second["runId"], rid1)
            self.assertEqual(self.ask_calls, 3)
            # start + reply + new start
            self.assertEqual(int(self._me(c)["credits"]), 40 - 2 - 2 - 2)
            row, err = app.lookup_agent_token(c, tok1)
            self.assertEqual(err, "unauthorized")

            old = c.execute("SELECT * FROM runs WHERE id=?", (rid1,)).fetchone()
            self.assertTrue(app.run_abandoned(old))
            self.assertTrue(app.run_expired(c, old))
            old_hist = app.load_run_state(old).get("history") or []
            self.assertTrue(any((h or {}).get("role") == "a" for h in old_hist))

            run2 = c.execute("SELECT * FROM runs WHERE id=?", (second["runId"],)).fetchone()
            nxt = app.agent_next_payload(run2, c)
            self.assertEqual(nxt["type"], "question")
            self.assertEqual(nxt["round"], 1)
            self.assertEqual(nxt["total"], 6)
            hist = nxt["history"]
            self.assertEqual(len([h for h in hist if h["role"] == "a"]), 0)
            self.assertEqual(len(hist), 1)
            self.assertNotIn(ANSWER_MOCK, json.dumps(nxt, ensure_ascii=False))
            self._assert_packet(nxt, run2, second["token"])

    def test_next_packet_has_job_archive_rules_history(self):
        with app.db() as c:
            payload, err, _ = app.start_agent_session(
                c, self._me(c), "mock", JD, title="Growth PM", lang="en",
                ask_question=self._ask)
            self.assertIsNone(err)
            run = c.execute("SELECT * FROM runs WHERE id=?", (payload["runId"],)).fetchone()
            nxt = app.agent_next_payload(run, c)
            self.assertEqual(nxt["type"], "question")
            self.assertEqual(nxt["job"]["title"], "Growth PM")
            self.assertEqual(nxt["job"]["jd"], JD)
            self.assertIn("Jane Chen", nxt["archive"])
            self.assertNotEqual(nxt.get("archiveSource"), "TEST_RESUME")
            self.assertEqual(nxt["round"], 1)
            self.assertEqual(nxt["total"], 6)
            self.assertEqual(nxt["history"][0]["role"], "q")
            rules = " ".join(nxt["rules"]).lower()
            self.assertIn("first person", rules)
            self.assertTrue("invent" in rules or "facts" in rules)
            self.assertTrue("source code" in rules or "audit" in rules)
            self._assert_packet(nxt, run, payload["token"])

            app.apply_agent_reply(c, run, ANSWER_MOCK, ask_question=self._ask)
            run = c.execute("SELECT * FROM runs WHERE id=?", (payload["runId"],)).fetchone()
            nxt = app.agent_next_payload(run, c)
            self.assertEqual(nxt["type"], "question")
            self.assertEqual(nxt["round"], 2)
            roles = [h["role"] for h in nxt["history"]]
            self.assertEqual(roles, ["q", "a", "q"])
            self.assertIn(ANSWER_MOCK, nxt["history"][1]["text"])
            self._assert_packet(nxt, run, payload["token"])

    def test_auto_finish_with_stub(self):
        with app.db() as c:
            payload, err, _ = app.start_agent_session(
                c, self._me(c), "mock", JD, ask_question=self._ask)
            self.assertIsNone(err)
            rid, raw = payload["runId"], payload["token"]
            for i in range(6):
                run = c.execute("SELECT * FROM runs WHERE id=?", (rid,)).fetchone()
                out, err, code = app.apply_agent_reply(
                    c, run, ANSWER_MOCK, ask_question=self._ask, ask_finish=self._finish)
                self.assertIsNone(err, err)
                self.assertEqual(code, 200)
            self.assertEqual(self.finish_calls, 1)
            self.assertEqual(out["type"], "done")
            self.assertEqual(out["score"], 81)
            self.assertTrue(out.get("debrief"))
            self.assertTrue(out.get("report"))
            self._assert_packet(out, run, raw)
            run = c.execute("SELECT * FROM runs WHERE id=?", (rid,)).fetchone()
            self.assertTrue(app.run_finished(run))
            self.assertEqual(int(self._me(c)["credits"]), 40 - 2 - 12)
            row, err = app.lookup_agent_token(c, raw)
            self.assertEqual(err, "unauthorized")
            status = app.agent_status_payload(c, run, self._me(c))
            self.assertEqual(status["phase"], "done")
            self.assertEqual(status["score"], 81)
            self.assertNotIn(raw, json.dumps(status))
            nxt = app.agent_next_payload(run, c)
            self.assertEqual(nxt["type"], "done")
            self._assert_packet(nxt, run, raw)

    def test_auto_finish_failure_does_not_invent_score(self):
        def boom(*_a, **_k):
            raise RuntimeError("llm down")
        with app.db() as c:
            payload, err, _ = app.start_agent_session(
                c, self._me(c), "mock", JD, ask_question=self._ask)
            rid = payload["runId"]
            for i in range(6):
                run = c.execute("SELECT * FROM runs WHERE id=?", (rid,)).fetchone()
                out, err, code = app.apply_agent_reply(
                    c, run, ANSWER_MOCK, ask_question=self._ask, ask_finish=boom)
                self.assertIsNone(err)
            self.assertEqual(out["type"], "done")
            self.assertFalse(out.get("debrief"))
            self.assertIsNone(out.get("score"))
            run = c.execute("SELECT * FROM runs WHERE id=?", (rid,)).fetchone()
            self.assertFalse(app.run_finished(run))
            result = app.load_run_result(run)
            self.assertFalse(result.get("output") or result.get("score") == 72)
            status = dict(app.agent_status_payload(c, run, self._me(c)))
            status.pop("runId", None)
            self.assertNotIn("72", json.dumps(status))
            self.assertFalse(status.get("debrief"))

    def test_auto_evaluate_with_stub(self):
        with app.db() as c:
            payload, err, _ = app.start_agent_session(
                c, self._me(c), "sandbox", JD, make_task=self._task)
            self.assertIsNone(err)
            rid, raw = payload["runId"], payload["token"]
            run = c.execute("SELECT * FROM runs WHERE id=?", (rid,)).fetchone()
            nxt = app.agent_next_payload(run, c)
            self.assertEqual(nxt["type"], "task")
            self.assertEqual(nxt["total"], 1)
            self._assert_packet(nxt, run, raw)
            out, err, code = app.apply_agent_reply(c, run, ANSWER_SANDBOX, ev_fn=self._eval)
            self.assertIsNone(err)
            self.assertEqual(out["type"], "done")
            self.assertTrue(out.get("evaluated"))
            self.assertIn("practice_role_matches", out)
            evidence = app.public_credential(app.verify_info(c, rid))["work_sample"]
            self.assertEqual(evidence["submission_channel"], "agent_protocol")
            self.assertEqual(evidence["review"], "unrecorded")
            self.assertEqual(evidence["agent_replies"], 1)
            self.assertEqual(out["total"], 1)
            self.assertEqual(out["evaluation"]["total"], 84)
            self.assertEqual(self.eval_calls, 1)
            self.assertEqual(int(self._me(c)["credits"]), 40 - 3 - 5)
            run = c.execute("SELECT * FROM runs WHERE id=?", (rid,)).fetchone()
            self.assertTrue(app.run_finished(run))
            status = app.agent_status_payload(c, run, self._me(c))
            self.assertTrue(status.get("evaluated"))
            self.assertEqual(out["practice_role_matches"], status["practice_role_matches"])
            self.assertEqual(status["total"], 1)
            self.assertEqual(status["evaluation"]["total"], 84)
            self.assertNotIn(raw, json.dumps(status))

    def test_workspace_review_frozen_at_scoring(self):
        with app.db() as c:
            payload, _, _ = app.start_agent_session(c, self._me(c), "sandbox", JD, make_task=self._task)
            rid = payload["runId"]
            run = c.execute("SELECT * FROM runs WHERE id=?", (rid,)).fetchone()
            state = app.load_run_state(run)
            state["log"] = [{"prompt": "private fixture", "reply": ANSWER_SANDBOX}]
            c.execute("UPDATE runs SET state=? WHERE id=?", (json.dumps(state), rid))
            run = c.execute("SELECT * FROM runs WHERE id=?", (rid,)).fetchone()
            self.assertIsNone(app.verify_info(c, rid))
            _, error, _ = app.evaluate_sandbox_run(c, run, ANSWER_SANDBOX, ev_fn=self._eval,
                                                   review_method="tested_output")
            self.assertIsNone(error)
            frozen = c.execute("SELECT * FROM runs WHERE id=?", (rid,)).fetchone()
            app.evaluate_sandbox_run(c, frozen, ANSWER_SANDBOX, ev_fn=self._eval, review_method="checked_source")
            info = app.verify_info(c, rid)
            evidence = app.public_credential(info)["work_sample"]
            self.assertEqual(evidence["review"], "tested_output")
            self.assertEqual(evidence["submission_channel"], "workspace")
            self.assertNotIn("private fixture", json.dumps(evidence))
            self.assertIn('data-i18n="follow_test"', app.ui.verify_body(info))

    def test_auto_evaluate_failure_does_not_charge(self):
        def boom(*_a, **_k):
            raise RuntimeError("llm down")
        with app.db() as c:
            payload, err, _ = app.start_agent_session(
                c, self._me(c), "sandbox", JD, make_task=self._task)
            rid = payload["runId"]
            run = c.execute("SELECT * FROM runs WHERE id=?", (rid,)).fetchone()
            out, err, code = app.apply_agent_reply(c, run, ANSWER_SANDBOX, ev_fn=boom)
            self.assertIsNone(err)
            self.assertEqual(out["type"], "done")
            self.assertFalse(out.get("evaluated"))
            self.assertEqual(int(self._me(c)["credits"]), 37)
            run = c.execute("SELECT * FROM runs WHERE id=?", (rid,)).fetchone()
            self.assertFalse(app.run_finished(run))
            self.assertIn("first pass", app.load_run_state(run).get("draft") or "")
            out, err, code = app.apply_agent_reply(c, run, ANSWER_SANDBOX, ev_fn=self._eval)
            self.assertEqual(code, 409)
            self.assertEqual(self.eval_calls, 0)
            self.assertEqual(int(self._me(c)["credits"]), 37)


if __name__ == "__main__":
    unittest.main()
