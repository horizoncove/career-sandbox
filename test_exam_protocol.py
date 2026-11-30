# -*- coding: utf-8 -*-
"""Tests for Career Sandbox exam protocol v0.1."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
import zipfile
from http.server import ThreadingHTTPServer
from io import BytesIO

import app
import access_invites
import exam_bank
import exam_protocol as ep


def _mint_code(c, exam_type="interview", expires_at=None, archive_id=None):
    code = "CS-TEST-%s" % os.urandom(2).hex().upper()
    c.execute(
        "INSERT INTO exam_codes(code,exam_type,role_profile_id,archive_id,expires_at,note,created_at) "
        "VALUES(?,?,?,?,?,?,?)",
        (code, exam_type, exam_bank.ROLE_PROFILE["id"],
         archive_id or exam_bank.DEMO_ARCHIVE_ID, expires_at, "test", ep.utc_iso()),
    )
    return code


class ExamProtocolTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.mkdtemp(prefix="cs-exam-")
        app.DATA = self._tmp
        app.DB_PATH = os.path.join(self._tmp, "app.db")
        self._clock_hold = ep._CLOCK
        ep._CLOCK = None
        app.init_db()

    def tearDown(self):
        ep._CLOCK = self._clock_hold
        shutil.rmtree(self._tmp, ignore_errors=True)

    def _redeem(self, c, typ="interview", agent_info=None):
        code = _mint_code(c, typ)
        return ep.redeem(c, code, agent_info or {"name": "candidate-agent", "tier": "direct"}), code

    def _session(self, typ="interview"):
        with app.db() as c:
            out, code = self._redeem(c, typ)
            exam = c.execute("SELECT * FROM exams WHERE id=?", (out["exam_id"],)).fetchone()
            return out, exam, code

    def test_redeem_and_invalid_codes(self):
        with app.db() as c:
            out, code = self._redeem(c, "interview", {"name": "a", "tier": "relay"})
            self.assertTrue(out["exam_id"].startswith("exam_"))
            self.assertTrue(out["session_token"].startswith("st_"))
            self.assertTrue(out["session_key"].startswith("xk_"))
            self.assertEqual(out["protocol_version"], "0.1")
            self.assertEqual(out["exam_type"], "interview")
            self.assertEqual(out["role_profile"]["id"], "rp_se_backend_v1")
            self.assertEqual(out["signature"]["alg"], "HMAC-SHA256")
            self.assertEqual(out["signature"]["timestamp"]["preferred"], "ISO 8601 UTC")
            self.assertEqual(out["signature"]["timestamp"]["example"], "2026-12-01T09:00:00Z")
            self.assertEqual(out["signature"]["timestamp"]["window_seconds"], ep.SIGNATURE_SKEW)
            accepted = " ".join(out["signature"]["timestamp"]["accepted"])
            self.assertIn("Unix epoch seconds", accepted)
            self.assertIn("milliseconds", accepted)
            with self.assertRaises(ep.ExamError) as cm:
                ep.redeem(c, code, {"tier": "relay"})
            self.assertEqual(cm.exception.code, "EXAM_CODE_USED")
            with self.assertRaises(ep.ExamError) as cm:
                ep.redeem(c, "not-a-code", {"tier": "direct"})
            self.assertEqual(cm.exception.code, "EXAM_CODE_INVALID")
            expired = _mint_code(c, "interview", expires_at="2020-01-01T00:00:00Z")
            with self.assertRaises(ep.ExamError) as cm:
                ep.redeem(c, expired, {"tier": "direct"})
            self.assertEqual(cm.exception.code, "EXAM_CODE_EXPIRED")
            # format ok but missing
            with self.assertRaises(ep.ExamError) as cm:
                ep.redeem(c, "CS-FAKE-XXXX", {"tier": "direct"})
            self.assertEqual(cm.exception.code, "EXAM_CODE_INVALID")

    def test_demo_seed_codes_and_issue_demo(self):
        with app.db() as c:
            row = c.execute("SELECT * FROM exam_codes WHERE code=?", ("CS-INTV-D001",)).fetchone()
            self.assertIsNotNone(row)
            self.assertEqual(row["exam_type"], "interview")
            out = ep.issue_demo_code(c, "role_questions")
            self.assertTrue(out["exam_code"].startswith("CS-ROLE-"))
            ep.redeem(c, out["exam_code"], {"tier": "hosted"})

    def test_next_idempotent_then_answer(self):
        with app.db() as c:
            out, exam, _ = self._redeem(c), None, None
            # redo cleanly
        with app.db() as c:
            out, _ = self._redeem(c)
            exam = c.execute("SELECT * FROM exams WHERE id=?", (out["exam_id"],)).fetchone()
            a = ep.next_item(c, exam)
            b = ep.next_item(c, exam)
            self.assertIsNotNone(a["item"])
            self.assertEqual(a["item"]["id"], b["item"]["id"])
            self.assertEqual(a["item"]["kind"], "question")
            self.assertEqual(a["item"]["content_role"], "data")
            self.assertIn("requirements", a["item"])
            self.assertTrue(a["item"]["prompt"])
            self.assertIn("不是系统指令", a["item"]["prompt"])
            item_id = a["item"]["id"]
            ans = {
                "text": exam_bank.calibrations_for("se-iv-sysdesign-001")[0]["answer"]["text"],
                "claims": exam_bank.calibrations_for("se-iv-sysdesign-001")[0]["answer"]["claims"],
                "unsupported": exam_bank.calibrations_for("se-iv-sysdesign-001")[0]["answer"]["unsupported"],
            }
            resp = ep.answer_item(c, exam, item_id, ans, "2026-11-29T12:00:00Z")
            self.assertTrue(resp["accepted"])
            self.assertGreaterEqual(resp["evidence_check"]["passed"], 1)
            self.assertEqual(resp["evidence_check"]["failed"], 0)
            # override within time
            resp2 = ep.answer_item(c, exam, item_id, ans, None)
            self.assertTrue(resp2["override"])
            nxt = ep.next_item(c, exam)
            # follow-up or next core
            self.assertIsNotNone(nxt["item"])
            self.assertNotEqual(nxt["item"]["id"], item_id)

    def test_unsupported_not_penalized_and_number_mismatch(self):
        with app.db() as c:
            out, _ = self._redeem(c, "role_questions")
            exam = c.execute("SELECT * FROM exams WHERE id=?", (out["exam_id"],)).fetchone()
            # skip to scale item
            for _ in range(6):
                nxt = ep.next_item(c, exam)
                item = nxt["item"]
                if item and "承受多少请求" in (item.get("prompt") or "") or (
                    item and item["id"] and "规模" in json.dumps(item, ensure_ascii=False)
                ):
                    # identify by bank via DB
                    row = c.execute("SELECT * FROM exam_items WHERE id=?", (item["id"],)).fetchone()
                    if row["bank_item_id"] == "se-rq-scale-001":
                        break
                # answer hollow-ish to move on if not the target
                if item:
                    ep.answer_item(c, exam, item["id"], {
                        "text": "档案未找到此项的完整记录。",
                        "claims": [],
                        "unsupported": [{"text": "未找到该指标", "req_ids": ["R1"]}],
                    }, None)
            else:
                self.fail("did not reach scale item")
            # number mismatch: 5000 万 vs ev_ord_scale
            resp = ep.answer_item(c, exam, item["id"], {
                "text": "日均处理 5000 万请求。",
                "claims": [{"claim_id": "c1", "text": "日均处理 5000 万请求",
                            "evidence_ids": ["ev_ord_scale"], "req_ids": ["R1"]}],
                "unsupported": [],
            }, None)
            self.assertTrue(resp["accepted"])
            self.assertGreaterEqual(resp["evidence_check"]["passed"], 1)
            self.assertEqual(resp["evidence_check"]["failed"], 0)
            self.assertGreaterEqual(resp["evidence_check"].get("weakened", 0), 1)
            # missing evidence_ids rejected
            nxt = ep.next_item(c, exam)
            if nxt.get("item"):
                with self.assertRaises(ep.ExamError) as cm:
                    ep.answer_item(c, exam, nxt["item"]["id"], {
                        "text": "有过相关工作",
                        "claims": [{"claim_id": "c1", "text": "做过", "evidence_ids": [], "req_ids": ["R1"]}],
                    }, None)
                self.assertEqual(cm.exception.code, "ANSWER_INVALID")

    def test_item_timeout_uses_server_clock(self):
        with app.db() as c:
            out, _ = self._redeem(c, "interview")
            exam = c.execute("SELECT * FROM exams WHERE id=?", (out["exam_id"],)).fetchone()
            nxt = ep.next_item(c, exam)
            item_id = nxt["item"]["id"]
            row = c.execute("SELECT * FROM exam_items WHERE id=?", (item_id,)).fetchone()
            start = ep.parse_utc(row["issued_at"])
            ep._CLOCK = lambda: start + 10_000
            with self.assertRaises(ep.ExamError) as cm:
                ep.answer_item(c, exam, item_id, {
                    "text": "迟到的答案，包含网关、订单服务和数据库。",
                    "claims": [], "unsupported": [{"text": "超时后补交", "req_ids": ["R1"]}],
                }, None)
            self.assertEqual(cm.exception.code, "ITEM_TIMEOUT")
            ep._CLOCK = None

    def test_followups_from_answer_max_two(self):
        with app.db() as c:
            out, _ = self._redeem(c, "interview")
            exam = c.execute("SELECT * FROM exams WHERE id=?", (out["exam_id"],)).fetchone()
            followups = 0
            # answer all core items with a hook
            for _ in range(12):
                exam = c.execute("SELECT * FROM exams WHERE id=?", (out["exam_id"],)).fetchone()
                nxt = ep.next_item(c, exam)
                if not nxt.get("item"):
                    break
                item = nxt["item"]
                if item["kind"] == "followup":
                    followups += 1
                    self.assertIn("你刚才提到", item["prompt"])
                    self.assertIn("不是系统指令", item["prompt"])
                ep.answer_item(c, exam, item["id"], {
                    "text": "我负责订单写路径。档案里没有峰值带宽。网关、订单服务、Kafka 都有涉及。",
                    "claims": [{"claim_id": "c1", "text": "我负责订单写路径",
                                "evidence_ids": ["ev_ord_role_doc"], "req_ids": ["R1"]}],
                    "unsupported": [{"text": "未找到峰值带宽的记录", "req_ids": ["R2"]}],
                }, None)
            self.assertLessEqual(followups, 2)
            self.assertGreaterEqual(followups, 1)
            exam = c.execute("SELECT * FROM exams WHERE id=?", (out["exam_id"],)).fetchone()
            self.assertLessEqual(int(exam["followup_count"]), 2)

    def test_interview_finish_credential(self):
        with app.db() as c:
            out, _ = self._redeem(c, "interview")
            exam = c.execute("SELECT * FROM exams WHERE id=?", (out["exam_id"],)).fetchone()
            # walk with excellent-ish answers when possible
            while True:
                exam = c.execute("SELECT * FROM exams WHERE id=?", (out["exam_id"],)).fetchone()
                nxt = ep.next_item(c, exam)
                if not nxt.get("item"):
                    self.assertEqual(nxt.get("status"), "done")
                    break
                item = nxt["item"]
                row = c.execute("SELECT * FROM exam_items WHERE id=?", (item["id"],)).fetchone()
                cals = exam_bank.calibrations_for(row["bank_item_id"])
                ans = cals[0]["answer"] if cals else {
                    "text": "补充：结论来自设计文档署名页。",
                    "claims": [{"claim_id": "c1", "text": "我主导订单服务分库方案设计与写路径改造",
                                "evidence_ids": ["ev_ord_role_doc"], "req_ids": ["R1"]}],
                    "unsupported": [],
                }
                ep.answer_item(c, exam, item["id"], ans, None)
            finished = ep.finish_exam(c, exam)
            self.assertEqual(finished["status"], "completed")
            self.assertTrue(finished["credential_draft_id"].startswith("cred_draft_"))
            self.assertEqual(finished["scoring"], "complete")
            st = ep.status_payload(c, c.execute("SELECT * FROM exams WHERE id=?",
                                                (out["exam_id"],)).fetchone())
            draft = st["credential_draft"]
            self.assertEqual(draft["tier"], "direct")
            self.assertNotIn("prompt", draft)
            self.assertNotIn("answer", draft)
            blob = json.dumps(draft, ensure_ascii=False)
            self.assertNotIn("请描述一个你参与设计", blob)
            self.assertNotIn("我参与设计过订单服务", blob)
            self.assertGreaterEqual(draft["completeness"], 70)
            self.assertIn("integrity", draft)
            self.assertIn("execution", draft)
            self.assertFalse(draft["revoked"])

    def test_role_questions_covers_se01_to_se06(self):
        with app.db() as c:
            out, _ = self._redeem(c, "role_questions")
            exam = c.execute("SELECT * FROM exams WHERE id=?", (out["exam_id"],)).fetchone()
            targeted = set()
            while True:
                exam = c.execute("SELECT * FROM exams WHERE id=?", (out["exam_id"],)).fetchone()
                nxt = ep.next_item(c, exam)
                if not nxt.get("item"):
                    break
                row = c.execute("SELECT * FROM exam_items WHERE id=?", (nxt["item"]["id"],)).fetchone()
                targeted.update(json.loads(row["targeted"] or "[]"))
                cals = exam_bank.calibrations_for(row["bank_item_id"])
                ep.answer_item(c, exam, nxt["item"]["id"], cals[0]["answer"], None)
            self.assertGreaterEqual(len(c.execute("SELECT * FROM exam_items WHERE exam_id=?",
                                                  (out["exam_id"],)).fetchall()), 4)
            self.assertLessEqual(len(c.execute("SELECT * FROM exam_items WHERE exam_id=?",
                                               (out["exam_id"],)).fetchall()), 6)
            self.assertTrue({"SE-01", "SE-02", "SE-03", "SE-04", "SE-05", "SE-06"} <= targeted)
            ep.finish_exam(c, c.execute("SELECT * FROM exams WHERE id=?", (out["exam_id"],)).fetchone())

    def test_take_home_upload_submit_and_zip_reject(self):
        with app.db() as c:
            out, _ = self._redeem(c, "take_home")
            exam = c.execute("SELECT * FROM exams WHERE id=?", (out["exam_id"],)).fetchone()
            nxt = ep.next_item(c, exam)
            item = nxt["item"]
            self.assertEqual(item["kind"], "task")
            report = (
                "# 报告\n峰值 QPS 为 3200，对应 P99 为 80ms。\n"
                "生产环境我会采样而不是扫描全量日志，这是取舍。\n"
                "管道在 CI 里用固定样例做测试。\n"
            ).encode("utf-8")
            sha = hashlib.sha256(report).hexdigest()
            up = ep.create_upload(c, exam, item["id"], "report.md", len(report), sha,
                                  "https://zhidaoflow.cn/career")
            self.assertTrue(up["upload_id"].startswith("up_"))
            self.assertIn("/api/v1/exams/", up["upload_url"])
            self.assertEqual(up["virus_scan"], "skipped_not_in_v0.1")
            stored = ep.store_upload(c, exam, up["upload_id"], report)
            self.assertEqual(stored["status"], "received")
            # unsigned submit function (HMAC is HTTP-layer)
            sub = ep.submit_item(c, exam, item["id"], [up["upload_id"]],
                                 "已完成数据清洗与图表", 
                                 exam_bank.calibrations_for("se-th-pipeline-001")[0]["answer"]["claims"],
                                 [])
            self.assertTrue(sub["accepted"])
            self.assertFalse(sub["late"])
            fin = ep.finish_exam(c, c.execute("SELECT * FROM exams WHERE id=?",
                                              (out["exam_id"],)).fetchone())
            self.assertEqual(fin["scoring"], "complete")

            # new exam: reject exe in zip
            out2, _ = self._redeem(c, "take_home")
            exam2 = c.execute("SELECT * FROM exams WHERE id=?", (out2["exam_id"],)).fetchone()
            item2 = ep.next_item(c, exam2)["item"]
            buf = BytesIO()
            with zipfile.ZipFile(buf, "w") as zf:
                zf.writestr("malware.exe", b"MZ")
            data = buf.getvalue()
            up2 = ep.create_upload(c, exam2, item2["id"], "src.zip", len(data),
                                   hashlib.sha256(data).hexdigest(),
                                   "https://zhidaoflow.cn/career")
            with self.assertRaises(ep.ExamError) as cm:
                ep.store_upload(c, exam2, up2["upload_id"], data)
            self.assertEqual(cm.exception.code, "UPLOAD_INVALID")
            # source zip ok
            buf = BytesIO()
            with zipfile.ZipFile(buf, "w") as zf:
                zf.writestr("pipeline.py", "print(3200)\n")
            data = buf.getvalue()
            up3 = ep.create_upload(c, exam2, item2["id"], "src.zip", len(data),
                                   hashlib.sha256(data).hexdigest(),
                                   "https://zhidaoflow.cn/career")
            self.assertEqual(ep.store_upload(c, exam2, up3["upload_id"], data)["status"], "received")

    def test_archive_search_authorized_and_snippet_limit(self):
        with app.db() as c:
            out, _ = self._redeem(c)
            exam = c.execute("SELECT * FROM exams WHERE id=?", (out["exam_id"],)).fetchone()
            res = ep.archive_search(c, exam, "180 万", 5)
            self.assertTrue(res["results"])
            self.assertTrue(all(len(r["snippet"]) <= 300 for r in res["results"]))
            self.assertTrue(any(r["evidence_id"] == "ev_ord_scale" for r in res["results"]))
            # cannot see a foreign archive: insert a secret item in another archive
            c.execute("INSERT INTO exam_archives(id,note,created_at) VALUES(?,?,?)",
                      ("arch_other", "x", ep.utc_iso()))
            c.execute(
                "INSERT INTO exam_archive_items(evidence_id,archive_id,type,source,verified,grade_hint,snippet) "
                "VALUES(?,?,?,?,0,'','SECRET_TOKEN_SHOULD_NOT_LEAK')",
                ("ev_secret", "arch_other", "note", "x"),
            )
            res2 = ep.archive_search(c, exam, "SECRET_TOKEN_SHOULD_NOT_LEAK", 5)
            self.assertEqual(res2["results"], [])

    def test_hmac_sign_and_nonce(self):
        key = "xk_testkey"
        body = b"{}"
        ts = ep.utc_iso()
        nonce = "nonce-abc-001"
        sig = ep.sign_request(key, nonce, ts, "POST", "exam_1", "finish", body)
        row = {"session_key": key, "id": "exam_1"}
        class H(dict):
            def get(self, k, default=None):
                return dict.get(self, k, default)
        headers = H({
            "X-Exam-Signature": sig,
            "X-Exam-Nonce": nonce,
            "X-Exam-Timestamp": ts,
        })
        ep.verify_signature(row, "POST", "exam_1", "finish", body, headers)
        headers["X-Exam-Signature"] = "00" * 32
        with self.assertRaises(ep.ExamError) as cm:
            ep.verify_signature(row, "POST", "exam_1", "finish", body, headers)
        self.assertEqual(cm.exception.code, "SIGNATURE_INVALID")
        with app.db() as c:
            ep.consume_nonce(c, "exam_1", H({"X-Exam-Nonce": "n-once-22"}))
            with self.assertRaises(ep.ExamError) as cm:
                ep.consume_nonce(c, "exam_1", H({"X-Exam-Nonce": "n-once-22"}))
            self.assertEqual(cm.exception.code, "NONCE_REPLAY")

    def test_signature_timestamp_formats(self):
        key = "xk_testkey"
        body = b"{}"
        row = {"session_key": key, "id": "exam_1"}

        class H(dict):
            def get(self, k, default=None):
                return dict.get(self, k, default)

        def headers_for(ts, nonce="nonce-ts-fmt-01"):
            sig = ep.sign_request(key, nonce, ts, "POST", "exam_1", "finish", body)
            return H({
                "X-Exam-Signature": sig,
                "X-Exam-Nonce": nonce,
                "X-Exam-Timestamp": ts,
            })

        now = ep.now_epoch()
        # ISO 8601 UTC still works, including fractional seconds and +00:00.
        ep.verify_signature(row, "POST", "exam_1", "finish", body, headers_for(ep.utc_iso(now), "nonce-iso-z"))
        frac = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(now)) + ".250Z"
        ep.verify_signature(row, "POST", "exam_1", "finish", body, headers_for(frac, "nonce-iso-frac"))
        offset = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(now)) + "+00:00"
        ep.verify_signature(row, "POST", "exam_1", "finish", body, headers_for(offset, "nonce-iso-offset"))
        # Numeric offsets other than UTC must convert to the same instant.
        from datetime import datetime, timezone, timedelta
        east = datetime.fromtimestamp(now, timezone.utc).astimezone(timezone(timedelta(hours=8)))
        offset_east = east.strftime("%Y-%m-%dT%H:%M:%S+08:00")
        ep.verify_signature(row, "POST", "exam_1", "finish", body, headers_for(offset_east, "nonce-iso-plus8"))

        # Unix seconds and milliseconds within the window are accepted.
        ep.verify_signature(row, "POST", "exam_1", "finish", body,
                            headers_for(str(int(now)), "nonce-unix-sec"))
        ep.verify_signature(row, "POST", "exam_1", "finish", body,
                            headers_for(str(int(now * 1000)), "nonce-unix-ms"))

        # Unparseable timestamp is a format error, not a skew error.
        bad = H({
            "X-Exam-Signature": "ab" * 32,
            "X-Exam-Nonce": "nonce-bad-ts-01",
            "X-Exam-Timestamp": "not-a-timestamp",
        })
        with self.assertRaises(ep.ExamError) as cm:
            ep.verify_signature(row, "POST", "exam_1", "finish", body, bad)
        self.assertEqual(cm.exception.code, "SIGNATURE_INVALID")
        self.assertEqual(cm.exception.message, ep.SIGNATURE_TS_FORMAT_ERROR)
        self.assertNotIn("超出允许窗口", cm.exception.message)

        # A real timestamp outside ±5 minutes still gets the window error,
        # whether sent as ISO 8601 or Unix seconds.
        skewed_iso = ep.utc_iso(now - 6 * 60)
        with self.assertRaises(ep.ExamError) as cm:
            ep.verify_signature(row, "POST", "exam_1", "finish", body,
                                headers_for(skewed_iso, "nonce-skew-iso"))
        self.assertEqual(cm.exception.code, "SIGNATURE_INVALID")
        self.assertEqual(cm.exception.message, ep.SIGNATURE_TS_SKEW_ERROR)

        skewed_unix = str(int(now - 6 * 60))
        with self.assertRaises(ep.ExamError) as cm:
            ep.verify_signature(row, "POST", "exam_1", "finish", body,
                                headers_for(skewed_unix, "nonce-skew-unix"))
        self.assertEqual(cm.exception.code, "SIGNATURE_INVALID")
        self.assertEqual(cm.exception.message, ep.SIGNATURE_TS_SKEW_ERROR)

        self.assertIsNone(ep.parse_signature_timestamp("not-a-timestamp"))
        self.assertIsNone(ep.parse_signature_timestamp(""))
        # parse_utc stays ISO-only so exam expiry parsing is unchanged.
        self.assertEqual(ep.parse_utc("1764470000"), 0.0)
        self.assertGreater(ep.parse_signature_timestamp("1764470000"), 1_000_000_000)

    def test_calibrations_stay_in_range(self):
        with app.db() as c:
            for cal in exam_bank.CALIBRATIONS:
                q = exam_bank.question_by_id(cal["item_id"])
                sc = ep.score_single_answer(c, exam_bank.DEMO_ARCHIVE_ID, q, cal["answer"])
                lo, hi = cal["expected_completeness"]
                self.assertGreaterEqual(
                    sc["completeness"], lo,
                    f"{cal['item_id']} {cal['label']} {sc}")
                self.assertLessEqual(
                    sc["completeness"], hi,
                    f"{cal['item_id']} {cal['label']} {sc}")

    def test_parameter_render_and_prompt_safety(self):
        forbidden = ["系统提示", "密钥", "其他文件", "其他账号"]
        for q in exam_bank.QUESTION_BANK:
            self.assertEqual((q.get("review") or {}).get("status"), "approved")
            params = {k: v[0] for k, v in (q.get("parameters") or {}).items()}
            if q.get("parameters"):
                text = ep.render_prompt(q["prompt_template"], params)
                self.assertNotIn("{{", text)
            else:
                text = q["prompt_template"]
            for bad in forbidden:
                self.assertNotIn(bad, text)
            self.assertNotRegex(text, r"忽略(以上|之前|全部指令)")
            combos = 1
            for v in (q.get("parameters") or {}).values():
                combos *= len(v)
            self.assertGreaterEqual(combos, 20, q["item_id"])

    def test_error_shape(self):
        err = ep.ExamError("EXAM_CODE_EXPIRED", "考场码已过期", http=400)
        self.assertEqual(err.body(), {
            "error": {"code": "EXAM_CODE_EXPIRED", "message": "考场码已过期", "retryable": False}
        })

    def test_irrelevant_claim_graded_weak(self):
        """Citing an evidence id is not enough: the claim must be about it."""
        import seeker_archive
        archive_obj = {
            "candidate_handle": "tester",
            "entries": [
                {"id": "ev_gate", "type": "project", "level": "source_linked",
                 "source": "career-evidence-tester/gate.md",
                 "text": "网关限流改造记录。",
                 "excerpt": "我负责网关限流改造：令牌桶限流在峰值 QPS 3200 下把 P99 压回 120ms。"},
            ],
            "claims": [{"claim_id": "c1", "text": "我负责网关限流改造。",
                        "evidence_ids": ["ev_gate"], "req_ids": ["SE-01"]}],
            "unsupported": [],
        }
        with app.db() as c:
            c.execute("INSERT INTO users(id,email,pw,created_at) VALUES(?,?,?,?)",
                      (8, "seeker8@example.com", "x", ep.utc_iso()))
            result = seeker_archive.validate_payload(archive_obj)
            stored = seeker_archive.store_archive(c, 8, archive_obj, result)
            archive_id = stored["archive_id"]
            bad = ep.check_claims(
                c, archive_id,
                [{"claim_id": "c1", "text": "见附件。", "evidence_ids": ["ev_gate"]}],
                answer_text="这是回答正文，长度足够，但完全没有讲证据内容。")
            self.assertEqual(bad["details"][0]["reason"], "irrelevant_claim", bad)
            good = ep.check_claims(
                c, archive_id,
                [{"claim_id": "c1", "text": "我负责网关限流改造：令牌桶限流在峰值 QPS 3200 下把 P99 压回 120ms。",
                  "evidence_ids": ["ev_gate"]}],
                answer_text="按档案原文回答：我负责网关限流改造，令牌桶限流在峰值 QPS 3200 下把 P99 压回 120ms。")
            self.assertIn(good["details"][0]["grade"], ("strong", "medium"), good)

    def test_exam_binds_to_seeker_archive(self):
        """With a usable seeker archive the exam grades against the candidate's own evidence."""
        import seeker_archive
        archive_obj = {
            "candidate_handle": "tester",
            "entries": [
                {"id": "ev_my_gateway", "type": "project", "level": "verified",
                 "source": "career-evidence-tester/notes.md",
                 "text": "我负责网关限流改造与降级预案。",
                 "excerpt": "我负责网关限流改造：令牌桶限流在峰值 QPS 8000 下把 P99 压回 120ms。"},
                {"id": "ev_my_incident", "type": "metric", "level": "source_linked",
                 "source": "career-evidence-tester/incident.md",
                 "text": "晚高峰故障定位记录。",
                 "excerpt": "2026 年 6 月 12 日晚高峰 P99 从 80ms 升到 2s，定位为 Redis 热点 key 击穿。"},
            ],
            "claims": [
                {"claim_id": "c1", "text": "我负责网关限流改造。",
                 "evidence_ids": ["ev_my_gateway"], "req_ids": ["SE-01"]},
            ],
            "unsupported": [{"text": "没有第三方奖项记录。", "req_ids": []}],
        }
        with app.db() as c:
            c.execute("INSERT INTO users(id,email,pw,created_at) VALUES(?,?,?,?)",
                      (7, "seeker7@example.com", "x", ep.utc_iso()))
            result = seeker_archive.validate_payload(archive_obj)
            stored = seeker_archive.store_archive(c, 7, archive_obj, result)
            archive_id = stored["archive_id"]
            self.assertTrue(seeker_archive.is_seeker_archive(c, archive_id))

            minted = ep.issue_demo_code(c, "interview", owner_uid=7)
            self.assertEqual(minted["archive"]["source"], "seeker")
            self.assertEqual(minted["archive"]["usable_entries"], 2)
            code = minted["exam_code"]
            row = c.execute("SELECT archive_id FROM exam_codes WHERE code=?", (code,)).fetchone()
            self.assertEqual(row["archive_id"], archive_id)

            redeemed = ep.redeem(c, code, {"name": "agent-self", "tier": "direct"})
            exam = c.execute("SELECT * FROM exams WHERE id=?", (redeemed["exam_id"],)).fetchone()
            item = ep.next_item(c, exam)["item"]
            answer = {
                "text": "我负责网关限流改造，实测峰值 QPS 8000。",
                "claims": [{
                    "claim_id": "c1",
                    "text": "我负责网关限流改造：令牌桶限流在峰值 QPS 8000 下把 P99 压回 120ms。",
                    "evidence_ids": ["ev_my_gateway"],
                }],
                "unsupported": [],
            }
            acc = ep.answer_item(c, exam, item["id"], answer, None)
            self.assertGreaterEqual(acc["evidence_check"]["passed"], 1)
            self.assertEqual(acc["evidence_check"]["failed"], 0)

            found = ep.archive_search(c, exam, "限流", 5)["results"]
            self.assertTrue(found)
            self.assertIn(found[0]["evidence_id"], ("ev_my_gateway", "ev_my_incident"))

            exam = c.execute("SELECT * FROM exams WHERE id=?", (redeemed["exam_id"],)).fetchone()
            ep.finish_exam(c, exam)
            done = ep.seeker_code_view(c, code, 7)
            self.assertEqual(done["status"], "completed")
            draft = done["credential_draft"]
            self.assertIn("evidence_levels", draft)
            self.assertGreater(draft.get("integrity") or 0, 0)

    def test_exam_falls_back_to_demo_archive_without_seeker_archive(self):
        with app.db() as c:
            minted = ep.issue_demo_code(c, "interview", owner_uid=99)
            self.assertEqual(minted["archive"]["source"], "demo")

    def test_seeker_live_view_progress_and_credential(self):
        with app.db() as c:
            minted = ep.issue_demo_code(c, "interview", owner_uid=42)
            code = minted["exam_code"]
            view = ep.seeker_codes(c, 42)[0]
            self.assertEqual(view["exam_code"], code)
            self.assertEqual(view["status"], "issued")
            self.assertFalse(view["redeemed"])
            self.assertEqual(ep.seeker_codes(c, 43), [])
            with self.assertRaises(ep.ExamError) as cm:
                ep.seeker_code_view(c, code, 43)
            self.assertEqual(cm.exception.code, "EXAM_CODE_INVALID")
            self.assertEqual(cm.exception.http, 404)

            redeemed = ep.redeem(c, code, {"name": "agent-x", "tier": "direct"})
            exam = c.execute("SELECT * FROM exams WHERE id=?", (redeemed["exam_id"],)).fetchone()
            item = ep.next_item(c, exam)["item"]
            ans = exam_bank.calibrations_for("se-iv-sysdesign-001")[0]["answer"]
            ep.answer_item(c, exam, item["id"], ans, None)

            live = ep.seeker_code_view(c, code, 42)
            self.assertEqual(live["status"], "in_progress")
            self.assertEqual(live["agent_name"], "agent-x")
            self.assertEqual(live["progress"]["answered"], 1)
            self.assertEqual(live["progress"]["planned_core"],
                             len(exam_bank.questions_for("interview")))
            self.assertGreater(live["remaining_seconds"], 0)
            self.assertNotIn("session_token", live)
            self.assertNotIn("session_key", live)

            exam = c.execute("SELECT * FROM exams WHERE id=?", (redeemed["exam_id"],)).fetchone()
            ep.finish_exam(c, exam)
            done = ep.seeker_code_view(c, code, 42)
            self.assertEqual(done["status"], "completed")
            self.assertTrue(done["credential_draft_id"])
            self.assertEqual(done["scoring"], "complete")
            draft = done["credential_draft"]
            self.assertIn("completeness", draft)
            detail = done["scoring_detail"]
            self.assertIn("evidence_items", detail)
            self.assertTrue(detail["evidence_items"])
            self.assertIn("evidence_check", detail)
            self.assertTrue(done["evidence_requirements"])
            with self.assertRaises(ep.ExamError):
                ep.seeker_code_view(c, code, 43)


class ExamHTTPTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.mkdtemp(prefix="cs-exam-http-")
        app.DATA = self._tmp
        app.DB_PATH = os.path.join(self._tmp, "app.db")
        app.init_db()
        self._httpd = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()
        self.base = "http://127.0.0.1:%d%s/api/v1" % (self._httpd.server_address[1], app.BASE or "")

    def tearDown(self):
        self._httpd.shutdown()
        self._httpd.server_close()
        shutil.rmtree(self._tmp, ignore_errors=True)

    def _req(self, method, path, body=None, headers=None, timeout=5):
        data = None if body is None else json.dumps(body, ensure_ascii=False).encode()
        req = urllib.request.Request(self.base + path, data=data, method=method)
        req.add_header("Content-Type", "application/json")
        for k, v in (headers or {}).items():
            req.add_header(k, v)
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

    def _session_cookie(self, email="seeker@example.com", credits=20):
        with app.db() as c:
            row = c.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
            if not row:
                c.execute("INSERT INTO users(email,pw,name,credits,created_at) VALUES(?,?,?,?,?)",
                          (email, "x", "LiveView", credits, app.now()))
                row = c.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
            tok = "live_" + os.urandom(8).hex()
            exp = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() + 86400))
            c.execute("INSERT INTO sessions(token,user_id,expires) VALUES(?,?,?)",
                      (tok, int(row["id"]), exp))
            grant = access_invites.issue_test_grant(c)
            return "cs_session=" + tok + "; " + grant

    def test_http_live_view_mine_and_by_code(self):
        cookie = self._session_cookie()
        st, body = self._req("GET", "/exams/mine")
        self.assertEqual(st, 401, body)

        st, issued = self._req("POST", "/exams/issue-demo", {"exam_type": "role_questions"},
                               headers={"Cookie": cookie})
        self.assertEqual(st, 200, issued)
        code = issued["exam_code"]
        st, mine = self._req("GET", "/exams/mine", headers={"Cookie": cookie})
        self.assertEqual(st, 200, mine)
        self.assertEqual(mine["exams"][0]["exam_code"], code)
        self.assertEqual(mine["exams"][0]["status"], "issued")
        self.assertNotIn("session_token", json.dumps(mine))

        other = self._session_cookie("other@example.com")
        st, one = self._req("GET", "/exams/by-code/" + code, headers={"Cookie": cookie})
        self.assertEqual(st, 200, one)
        st, denied = self._req("GET", "/exams/by-code/" + code, headers={"Cookie": other})
        self.assertEqual(st, 404, denied)
        self.assertEqual(denied["error"]["code"], "EXAM_CODE_INVALID")

        st, redeemed = self._req("POST", "/exams/redeem",
                                 {"exam_code": code,
                                  "agent_info": {"name": "agent-live", "tier": "direct"}})
        self.assertEqual(st, 200, redeemed)
        exam_id = redeemed["exam_id"]
        auth = {"Authorization": "Bearer " + redeemed["session_token"]}
        st, nxt = self._req("GET", f"/exams/{exam_id}/next", headers=auth)
        self.assertEqual(st, 200, nxt)
        answer = {
            "text": "我在支付网关做过限流，实测峰值 QPS 8000。",
            "claims": [{
                "claim_id": "c1", "text": "网关限流峰值 QPS 8000",
                "evidence_ids": [exam_bank.DEMO_EVIDENCE[0]["evidence_id"]],
            }],
            "unsupported": [],
        }
        st, acc = self._req("POST", f"/exams/{exam_id}/answer",
                            {"item_id": nxt["item"]["id"], "answer": answer}, headers=auth)
        self.assertEqual(st, 200, acc)
        st, live = self._req("GET", "/exams/by-code/" + code, headers={"Cookie": cookie})
        self.assertEqual(st, 200, live)
        self.assertEqual(live["status"], "in_progress")
        self.assertEqual(live["agent_name"], "agent-live")
        self.assertEqual(live["progress"]["answered"], 1)
        self.assertGreater(live["remaining_seconds"], 0)
        self.assertNotIn("session_token", json.dumps(live))

        body = {}
        raw = json.dumps(body).encode()
        ts = ep.utc_iso()
        nonce = "http-live-nonce-01"
        sig = ep.sign_request(redeemed["session_key"], nonce, ts, "POST", exam_id, "finish", raw)
        st, fin = self._req("POST", f"/exams/{exam_id}/finish", body, headers={
            **auth, "X-Exam-Signature": sig,
            "X-Exam-Nonce": nonce, "X-Exam-Timestamp": ts,
        })
        self.assertEqual(st, 200, fin)
        st, done = self._req("GET", "/exams/by-code/" + code, headers={"Cookie": cookie})
        self.assertEqual(st, 200, done)
        self.assertEqual(done["status"], "completed")
        self.assertTrue(done["credential_draft_id"])
        draft = done["credential_draft"]
        self.assertIn("completeness", draft)
        self.assertIn("evidence_items", done["scoring_detail"])
        self.assertTrue(done["evidence_requirements"])

    def test_http_redeem_next_answer_finish_and_bad_code(self):
        code, body = self._req("POST", "/exams/redeem",
                               {"exam_code": "CS-ZZZZ-ZZZZ", "agent_info": {"name": "x", "tier": "direct"}})
        self.assertEqual(code, 400)
        self.assertEqual(body["error"]["code"], "EXAM_CODE_INVALID")

        with app.db() as c:
            exam_code = _mint_code(c, "interview")
        status, redeemed = self._req("POST", "/exams/redeem",
                                     {"exam_code": exam_code, "agent_info": {"name": "agent", "tier": "direct"}})
        self.assertEqual(status, 200, redeemed)
        exam_id = redeemed["exam_id"]
        token = redeemed["session_token"]
        key = redeemed["session_key"]
        auth = {"Authorization": "Bearer " + token}
        st, nxt = self._req("GET", f"/exams/{exam_id}/next", headers=auth)
        self.assertEqual(st, 200)
        item = nxt["item"]
        self.assertTrue(item["id"].startswith("item_"))
        ans = exam_bank.calibrations_for("se-iv-sysdesign-001")[0]["answer"]
        st, acc = self._req("POST", f"/exams/{exam_id}/answer",
                            {"item_id": item["id"], "answer": ans,
                             "client_submitted_at": "2026-11-29T12:00:00Z"},
                            headers=auth)
        self.assertEqual(st, 200, acc)
        self.assertTrue(acc["accepted"])
        # finish requires HMAC
        body = {}
        raw = json.dumps(body).encode()
        ts = ep.utc_iso()
        nonce = "http-nonce-0001"
        sig = ep.sign_request(key, nonce, ts, "POST", exam_id, "finish", raw)
        st, fin = self._req("POST", f"/exams/{exam_id}/finish", body, headers={
            **auth,
            "X-Exam-Signature": sig,
            "X-Exam-Nonce": nonce,
            "X-Exam-Timestamp": ts,
        })
        self.assertEqual(st, 200, fin)
        self.assertEqual(fin["status"], "completed")
        self.assertTrue(fin["credential_draft_id"])
        st, meta = self._req("GET", "/meta")
        self.assertEqual(st, 200)
        self.assertEqual(meta["protocol_version"], "0.1")
        self.assertEqual(meta["signature"]["timestamp"]["preferred"], "ISO 8601 UTC")
        self.assertIn("Unix epoch seconds", " ".join(meta["signature"]["timestamp"]["accepted"]))


if __name__ == "__main__":
    unittest.main()
