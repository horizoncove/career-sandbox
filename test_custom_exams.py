# -*- coding: utf-8 -*-
"""Tests for human-authored custom exams (form only, no file upload)."""
from __future__ import annotations

import json
import os
import shutil
import tempfile
import unittest

import app
import custom_exams


def _body(**over):
    body = {
        "title": "后端可靠性专项",
        "job_title": "后端工程师",
        "job_desc": "负责服务端系统与线上稳定性。",
        "instructions": "按题目要求作答。",
        "questions": [
            {"section": "01", "prompt": "说明你理解的授权边界。",
             "rules": {"min_chars": 10}},
            {"section": "05", "prompt": "讲一次你定位故障的过程。",
             "rules": {"min_chars": 20, "require_number": True}},
        ],
    }
    body.update(over)
    return body


class CustomExamTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.mkdtemp(prefix="cs-custom-")
        self._orig_data = app.DATA
        self._orig_db = app.DB_PATH
        app.DATA = self._tmp
        app.DB_PATH = os.path.join(self._tmp, "app.db")
        app.init_db()

    def tearDown(self):
        app.DATA = self._orig_data
        app.DB_PATH = self._orig_db
        shutil.rmtree(self._tmp, ignore_errors=True)

    def _create(self, body=None):
        with app.db() as c:
            return custom_exams.create_exam(c, body or _body(), author_uid=1)

    def test_create_connect_submit_flow(self):
        created = self._create()
        self.assertTrue(created["exam_code"].startswith("CS-CUSTOM-"))
        self.assertEqual(created["question_count"], 2)
        with app.db() as c:
            conn = custom_exams.connect(c, {"code": created["exam_code"],
                                            "agent_info": {"name": "unit-agent"}})
        self.assertEqual(len(conn["questions"]), 2)
        self.assertEqual(conn["job"]["title"], "后端工程师")
        self.assertEqual([q["section"] for q in conn["questions"]], ["01", "05"])
        with app.db() as c:
            out = custom_exams.submit(c, {
                "code": created["exam_code"],
                "attempt_id": conn["attempt_id"],
                "answers": {
                    "q1": {"text": "只处理本岗位授权范围内的材料，不替候选人做决定。"},
                    "q2": {"text": "P99 从 800ms 升到 2s，定位到 Redis 热点 key，修复后回到 90ms。"},
                },
            })
        self.assertEqual(out["score"], 100, out)

    def test_scoring_rules_are_deterministic(self):
        created = self._create(_body(questions=[
            {"section": "03", "prompt": "引用证据说明规模。",
             "rules": {"require_evidence": True, "min_chars": 10}},
        ]))
        with app.db() as c:
            conn = custom_exams.connect(c, {"code": created["exam_code"]})
        # No evidence id: passes the length rule but fails the citation rule -> 50
        with app.db() as c:
            low = custom_exams.submit(c, {
                "code": created["exam_code"], "attempt_id": conn["attempt_id"],
                "answers": {"q1": {"text": "规模不小，处理很多请求。"}},
            })
        self.assertEqual(low["score"], 50, low)
        with app.db() as c:
            conn2 = custom_exams.connect(c, {"code": created["exam_code"]})
        with app.db() as c:
            high = custom_exams.submit(c, {
                "code": created["exam_code"], "attempt_id": conn2["attempt_id"],
                "answers": {"q1": {"text": "ev_ord_scale 显示订单服务峰值 3200 QPS，P99 为 80ms。"}},
            })
        self.assertEqual(high["score"], 100, high)

    def test_manage_lists_attempts_and_revoke_kills_code(self):
        created = self._create()
        with app.db() as c:
            conn = custom_exams.connect(c, {"code": created["exam_code"],
                                            "agent_info": {"name": "a2"}})
            custom_exams.submit(c, {"code": created["exam_code"],
                                    "attempt_id": conn["attempt_id"],
                                    "answers": {"q1": {"text": "按授权范围处理材料，不越界，也不替候选人做决定。"},
                                                "q2": {"text": "P99 从 2s 恢复到 90ms，定位到 Redis 热点 key 并修复。"}}})
            view = custom_exams.manage(c, created["manage_token"])
        self.assertEqual(view["title"], created["title"])
        self.assertEqual(len(view["attempts"]), 1)
        self.assertEqual(view["attempts"][0]["agent_name"], "a2")
        self.assertEqual(view["attempts"][0]["score"], 100)
        with app.db() as c:
            self.assertTrue(custom_exams.revoke(c, created["manage_token"]))
            with self.assertRaises(LookupError):
                custom_exams.connect(c, {"code": created["exam_code"]})

    def test_expired_code_is_rejected_and_purged(self):
        created = self._create()
        with app.db() as c:
            c.execute("UPDATE custom_exams SET expires_at='2000-01-01 00:00:00' WHERE id=?",
                      (created["exam_id"],))
            custom_exams.purge_expired(c)
            row = c.execute("SELECT 1 FROM custom_exams WHERE id=?",
                            (created["exam_id"],)).fetchone()
        self.assertIsNone(row)

    def test_validation_rejects_bad_form(self):
        _data, errors = custom_exams.validate_create({"title": "x", "job_title": "y", "questions": []})
        self.assertTrue(errors)
        with self.assertRaises(ValueError):
            with app.db() as c:
                custom_exams.create_exam(c, {"title": "x", "job_title": "y", "questions": []}, 1)
        _data, errors = custom_exams.validate_create(_body(questions=[
            {"section": "09", "prompt": "题", "rules": {}}]))
        self.assertTrue(errors)
        # File/JSON upload paths do not exist: unknown top-level fields are ignored.
        data, errors = custom_exams.validate_create(_body(upload="/tmp/evil.json"))
        self.assertFalse(errors)
        self.assertNotIn("upload", data)

    def test_exam_code_is_stored_hashed(self):
        created = self._create()
        with app.db() as c:
            row = c.execute("SELECT * FROM custom_exams WHERE id=?",
                            (created["exam_id"],)).fetchone()
            raw = json.dumps(dict(row), ensure_ascii=False, default=str)
        self.assertNotIn(created["exam_code"], raw)
        self.assertNotIn(created["manage_token"], raw)

    def test_agent_packet_contains_code_and_no_secrets(self):
        text = custom_exams.agent_packet("https://zhidaoflow.cn/career", "考试", "CS-CUSTOM-ABCD1234", 3)
        self.assertIn("CS-CUSTOM-ABCD1234", text)
        self.assertIn("/api/v1/custom/connect", text)
        self.assertIn("/api/v1/custom/submit", text)
        self.assertNotIn("manage", text.lower())

    def test_templates_and_verify_url(self):
        self.assertGreaterEqual(len(custom_exams.TEMPLATES), 3)
        tpl = custom_exams.TEMPLATES[0]
        created = self._create(tpl)
        with app.db() as c:
            conn = custom_exams.connect(c, {"code": created["exam_code"],
                                            "agent_info": {"name": "tpl-agent"}})
            sub = custom_exams.submit(c, {
                "code": created["exam_code"],
                "attempt_id": conn["attempt_id"],
                "answers": {
                    q["id"]: {"text": "ev_ord_arch 显示峰值 3200 QPS、P99 80ms，通过只读工具隔离写操作并保留人工确认机制，超长文本满足最少字数要求。" * 2}
                    for q in conn["questions"]
                },
            })
            self.assertEqual(sub["verify_url"], "/verify/" + conn["attempt_id"])
            view = custom_exams.manage(c, created["manage_token"])
            self.assertEqual(view["attempts"][0]["verify_path"], "/verify/" + conn["attempt_id"])


if __name__ == "__main__":
    unittest.main()
