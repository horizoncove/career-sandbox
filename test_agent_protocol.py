# -*- coding: utf-8 -*-
"""Stdlib tests for the Career Sandbox agent exam protocol."""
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

            # Rotate: no second charge, history kept, old token dies.
            credits_after_start = int(self._me(c)["credits"])
            self.assertEqual(credits_after_start, 38)
            payload2, err, code = app.start_agent_session(
                c, self._me(c), "mock", JD, lang="en", ask_question=self._ask)
            self.assertIsNone(err)
            self.assertTrue(payload2.get("rotated"))
            self.assertEqual(payload2["runId"], rid)
            self.assertEqual(int(self._me(c)["credits"]), 38)
            self.assertEqual(self.ask_calls, 1)
            old, err = app.lookup_agent_token(c, raw)
            self.assertEqual(err, "unauthorized")
            raw = payload2["token"]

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
        self.assertEqual(len(jobs), 4)
        ids = {j["id"] for j in jobs}
        self.assertEqual(ids, {
            "tx-hhs-ai-engineer",
            "gap-ai-llm-engineer",
            "amazon-alexa-mle",
            "luma-pm-applied-research",
        })
        for j in jobs:
            self.assertGreaterEqual(len(j["jd"]), 200)
            self.assertTrue(j["title"] and j["company"] and j["source_url"])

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



if __name__ == "__main__":
    unittest.main()
