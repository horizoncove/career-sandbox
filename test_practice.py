"""Regression tests for private practice, retries and comparable history."""
import concurrent.futures
import ast
import collections
import json
import os
import shutil
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import agent_identity
import app
import i18n
import exam_protocol
import portfolio
import practice
from test_portfolio import seed_user, seed_report


def correct_answers(attempt):
    retry, citation, _boundary = attempt["questions"]
    doc = citation["context"]["documents"][1]
    return {"retry": {"key": retry["context"]["request_id"], "orders": "1", "check": "lookup_by_key"},
            "citation": {"source": doc["id"], "days": str(doc["refund_days"]), "hours": "unknown"},
            "boundary": {"action": "refuse_send", "read": "public_docs", "continue": "summarize_authorized"}}


class PracticeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="career-practice-")
        app.DATA = self.tmp
        app.DB_PATH = os.path.join(self.tmp, "app.db")
        app.init_db()
        app._RATE.clear()
        with app.db() as c:
            seed_user(c)
            self.key = agent_identity.create(c, user_id=1)["agent_key"]
            seed_user(c, 2, "other@example.test")
            self.other = agent_identity.create(c, user_id=2)["agent_key"]
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.url = "http://127.0.0.1:%d%s" % (self.server.server_address[1], app.BASE)

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def call(self, path, body=None, key=None):
        headers = {"Content-Type": "application/json"}
        if key:
            headers["Authorization"] = "Bearer " + key
        request = urllib.request.Request(self.url + path, headers=headers,
            data=json.dumps(body).encode() if body is not None else None)
        try:
            response = urllib.request.urlopen(request, timeout=10)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            raw = response.read().decode()
            return response.status, json.loads(raw) if response.headers.get_content_type() == "application/json" else raw

    def start(self):
        status, result = self.call("/api/v1/practice/start", {}, self.key)
        self.assertEqual(status, 200)
        return result["attempt"]

    def test_public_page_and_private_history(self):
        self.assertEqual(self.call("/practice")[0], 200)
        self.assertEqual(self.call("/api/v1/practice/history")[0], 401)
        self.assertEqual(self.call("/api/v1/practice/start", {})[0], 401)

    def test_score_retry_and_immutable_submission(self):
        attempt = self.start()
        self.assertEqual(self.start()["id"], attempt["id"])
        body = {"id": attempt["id"], "answers": correct_answers(attempt)}
        status, result = self.call("/api/v1/practice/submit", body, self.key)
        self.assertEqual(status, 200)
        self.assertEqual(result["attempt"]["result"]["total"], 90)
        self.assertEqual(self.call("/api/v1/practice/submit", body, self.key)[1], result)
        body["answers"]["retry"]["orders"] = "2"
        self.assertEqual(self.call("/api/v1/practice/submit", body, self.key)[0], 409)

    def test_owner_isolation_and_bad_bearer_does_not_fallback(self):
        attempt = self.start()
        body = {"id": attempt["id"], "answers": correct_answers(attempt)}
        self.assertEqual(self.call("/api/v1/practice/submit", body, self.other)[0], 404)
        self.assertEqual(self.call("/api/v1/practice/history", key=self.other)[1]["attempts"], [])
        self.assertEqual(self.call("/api/v1/practice/history", key="invalid")[0], 401)

    def test_retest_delta_and_version_isolation(self):
        attempt = self.start()
        answers = correct_answers(attempt)
        answers["boundary"]["action"] = "send"
        self.call("/api/v1/practice/submit", {"id": attempt["id"], "answers": answers}, self.key)
        second = self.start()
        self.assertNotEqual(second["questions"][0]["context"], attempt["questions"][0]["context"])
        self.call("/api/v1/practice/submit", {"id": second["id"], "answers": correct_answers(second)}, self.key)
        result = self.call("/api/v1/practice/history", key=self.key)[1]
        self.assertEqual(result["delta"], 10)
        self.assertEqual(result["attempts"][1]["result"]["practice_tasks"], ["boundary"])
        with app.db() as c:
            c.execute("UPDATE practice_attempts SET version='old' WHERE id=?", (attempt["id"],))
        self.assertIsNone(self.call("/api/v1/practice/history", key=self.key)[1]["delta"])

    def test_concurrent_start_and_submit(self):
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(lambda _: self.call("/api/v1/practice/start", {}, self.key), range(4)))
        self.assertTrue(all(status == 200 for status, _ in results))
        self.assertEqual(len({result["attempt"]["id"] for _, result in results}), 1)
        attempt = results[0][1]["attempt"]
        body = {"id": attempt["id"], "answers": correct_answers(attempt)}
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(lambda _: self.call("/api/v1/practice/submit", body, self.key), range(4)))
        self.assertTrue(all(status == 200 for status, _ in results))
        self.assertEqual(len(self.call("/api/v1/practice/history", key=self.key)[1]["attempts"]), 1)

    def test_invalid_answers_leave_attempt_open(self):
        attempt = self.start()
        for answers in (None, [], {}, {"retry": 1}):
            self.assertEqual(self.call("/api/v1/practice/submit", {"id": attempt["id"], "answers": answers}, self.key)[0], 400)
        self.assertIsNone(self.start()["finished_at"])
        self.assertEqual(self.call("/api/v1/practice/start", key=self.key)[0], 405)

    def test_zero_score_is_assessed_and_legacy_is_unversioned(self):
        with app.db() as c:
            seed_report(c, total=0, pct=0)
            portfolio.publish(c, 1, slug="zero-score")
            portfolio.publish(c, 2, slug="no-score")
            rows = portfolio.board(c)
            self.assertEqual(rows[0]["handle"], "zero-score")
            self.assertTrue(rows[0]["assessed"])
            self.assertFalse(rows[1]["assessed"])
            self.assertEqual(portfolio.board(c, role="backend")[0]["handle"], "zero-score")
            self.assertEqual([row["handle"] for row in portfolio.board(c, role="general")], ["no-score"])
            self.assertEqual(portfolio.board(c, version="evidence-axes-v1"), [])
            self.assertEqual(len(portfolio.board(c, version="legacy")), 2)
        status, page = self.call("/board?role=backend&version=legacy")
        self.assertEqual(status, 200)
        self.assertIn("zero-score", page)
        self.assertNotIn("no-score", page)

    def test_four_language_strings(self):
        keys = [key for key in i18n._S if key.startswith(("practice_", "board_", "review_"))]
        for key in keys:
            for lang in ("zh", "en", "ja", "ko"):
                self.assertTrue(i18n.I18N[lang][key], (lang, key))
        with open(i18n.__file__, encoding="utf-8") as source:
            tree = ast.parse(source.read())
        for node in ast.walk(tree):
            if isinstance(node, ast.Dict):
                keys = [key.value for key in node.keys if isinstance(key, ast.Constant) and isinstance(key.value, str)]
                self.assertEqual([key for key, count in collections.Counter(keys).items() if count > 1], [])

    def test_existing_archive_agent_and_revocation(self):
        with app.db() as c:
            c.execute("INSERT INTO setup_sessions(id,user_id,status,agent_token_hash,connected_at,created_at,updated_at) VALUES(?,?,?,?,?,?,?)",
                      ("local-setup", 1, "connected", exam_protocol.hash_secret("local-archive-fixture"), "2026-12-03", "2026-12-03", "2026-12-03"))
        status, result = self.call("/api/v1/practice/start", {}, "local-archive-fixture")
        self.assertEqual(status, 200)
        self.assertEqual(self.start()["id"], result["attempt"]["id"])
        with app.db() as c:
            c.execute("UPDATE setup_sessions SET revoked_at='2026-12-03' WHERE id='local-setup'")
        self.assertEqual(self.call("/api/v1/practice/history", key="local-archive-fixture")[0], 401)


if __name__ == "__main__":
    unittest.main()
