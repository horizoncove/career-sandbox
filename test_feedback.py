# -*- coding: utf-8 -*-
"""Tests for the public message board."""
from __future__ import annotations

import os
import shutil
import tempfile
import unittest

import app
import feedback


class FeedbackTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.mkdtemp(prefix="cs-fb-")
        self._orig_data = app.DATA
        self._orig_db = app.DB_PATH
        app.DATA = self._tmp
        app.DB_PATH = os.path.join(self._tmp, "app.db")
        app.init_db()

    def tearDown(self):
        app.DATA = self._orig_data
        app.DB_PATH = self._orig_db
        shutil.rmtree(self._tmp, ignore_errors=True)

    def test_add_and_list_newest_first(self):
        with app.db() as c:
            feedback.add(c, {"name": "A", "kind": "问题", "body": "第一步授权页打不开。"})
            feedback.add(c, {"name": "", "kind": "建议", "body": "希望首页能直接看到岗位。"})
            msgs = feedback.recent(c)
        self.assertEqual(len(msgs), 2)
        self.assertEqual(msgs[0]["kind"], "建议")  # newest first
        self.assertEqual(msgs[0]["name"], "")
        self.assertIn("授权页", msgs[1]["body"])

    def test_validation_limits(self):
        _data, errors = feedback.validate({"kind": "乱写", "body": "短"})
        self.assertTrue(errors)
        _data, errors = feedback.validate({"kind": "问题", "body": "x" * (feedback.MAX_BODY + 10)})
        self.assertTrue(errors)
        data, errors = feedback.validate({"kind": "建议", "body": "这个页面太慢了，能加个缓存吗"})
        self.assertFalse(errors)
        self.assertEqual(data["kind"], "建议")
        self.assertEqual(data["name"], "")

    def test_control_chars_rejected(self):
        _data, errors = feedback.validate({"kind": "问题", "body": "abc\x01def"})
        self.assertTrue(errors)

    def test_purge_old_messages(self):
        with app.db() as c:
            feedback.add(c, {"kind": "问题", "body": "很久以前的留言内容。"})
            c.execute("UPDATE feedback_messages SET created_at='2000-01-01 00:00:00'")
            feedback.purge_old(c)
            self.assertEqual(feedback.recent(c), [])

    def test_name_is_bounded_and_trimmed(self):
        data, _errors = feedback.validate({"name": "  极长的名字" * 10, "kind": "其他",
                                           "body": "内容至少四个字"})
        self.assertLessEqual(len(data["name"]), feedback.MAX_NAME)

    def test_body_is_stored_as_text_not_html(self):
        with app.db() as c:
            feedback.add(c, {"kind": "问题", "body": "<script>alert(1)</script> 页面报错"})
            msgs = feedback.recent(c)
        self.assertIn("<script>", msgs[0]["body"])  # stored raw, escaped on render


if __name__ == "__main__":
    unittest.main()
