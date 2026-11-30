# -*- coding: utf-8 -*-
"""Unit tests for the official overseas job-intake validator v0.1.

No employer portal, registration, or domain-verification flow is covered
here; this file only checks the official module.
"""
from __future__ import annotations

import copy
import json
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

import job_intake_validator as jv

TODAY = date(2026, 11, 30)

GOOD_JOB = {
    "company_domain": "example.com",
    "company_name": "Example Labs",
    "title": "Backend Engineer",
    "role_family": "software_engineering",
    "role_subfamily": "backend",
    "location": {"country": "US", "city": "Austin", "remote": "hybrid"},
    "employment_type": "full_time",
    "seniority": "mid",
    "description": "Build and operate backend services for the public API.",
    "responsibilities": ["Design and review service APIs."],
    "requirements": ["Experience with distributed systems."],
    "source_url": "https://careers.example.com/jobs/backend",
    "posted_at": "2026-11-01",
    "attestation": {
        "is_authorized": True,
        "accurate_to_best_knowledge": True,
        "no_discriminatory_criteria": True,
        "consent_to_assessment_use": True,
        "understands_no_automated_hiring_decision": True,
        "signed_by": "hiring@example.com",
        "signed_at": "2026-11-15T10:00:00Z",
    },
}


class JobIntakeValidatorTest(unittest.TestCase):
    def test_good_job_submitted_ok(self):
        result = jv.check(copy.deepcopy(GOOD_JOB), today=TODAY)
        self.assertEqual(result["status"], "submitted_ok")
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["flags"], [])

    def test_missing_required_and_bad_enums_rejected(self):
        job = copy.deepcopy(GOOD_JOB)
        job["title"] = ""
        job["role_family"] = "marketing"
        job["role_subfamily"] = "sales"
        job["employment_type"] = "gig"
        job["seniority"] = "principal"
        job["location"] = {"city": "Austin", "remote": "anywhere"}
        job["company_domain"] = "gmail.com"
        job["attestation"]["is_authorized"] = False
        job["posted_at"] = "15/11/2026"
        result = jv.check(job, today=TODAY)
        self.assertEqual(result["status"], "rejected_by_validation")
        blob = " ".join(result["errors"])
        self.assertIn("缺少必填字段 title", blob)
        self.assertIn("role_family 首期仅支持 software_engineering", blob)
        self.assertIn("role_subfamily 不在允许范围", blob)
        self.assertIn("employment_type 非法", blob)
        self.assertIn("seniority 非法", blob)
        self.assertIn("location.remote 非法", blob)
        self.assertIn("location.country 必填", blob)
        self.assertIn("company_domain 不能是免费邮箱域名", blob)
        self.assertIn("attestation.is_authorized 必须为 true", blob)
        self.assertIn("posted_at 格式应为 YYYY-MM-DD", blob)

    def test_risk_keywords_need_review_not_auto_reject(self):
        job = copy.deepcopy(GOOD_JOB)
        job["requirements"] = ["Candidates under 35 preferred."]
        result = jv.check(job, today=TODAY)
        self.assertEqual(result["status"], "needs_review")
        self.assertEqual(result["errors"], [])
        self.assertTrue(any("风险关键词" in f for f in result["flags"]), result["flags"])
        self.assertTrue(any("under 35" in f.lower() or "under  35" in f.lower() or "under 35" in f for f in result["flags"]))

    def test_source_domain_mismatch_and_stale_posted_at_are_flags(self):
        job = copy.deepcopy(GOOD_JOB)
        job["source_url"] = "https://other-corp.example/jobs/backend"
        job["posted_at"] = "2026-01-01"
        result = jv.check(job, today=TODAY)
        self.assertEqual(result["status"], "needs_review")
        self.assertEqual(result["errors"], [])
        flags = " ".join(result["flags"])
        self.assertIn("source_url 域名与 company_domain 不一致", flags)
        self.assertIn("posted_at 超过 90 天", flags)

    def test_cli_exit_codes(self):
        root = Path(__file__).resolve().parent
        script = root / "job_intake_validator.py"
        with tempfile.TemporaryDirectory() as tmp:
            good = Path(tmp) / "good.json"
            bad = Path(tmp) / "bad.json"
            good.write_text(json.dumps(GOOD_JOB, ensure_ascii=False), encoding="utf-8")
            bad.write_text(json.dumps({"title": "x"}, ensure_ascii=False), encoding="utf-8")
            ok = subprocess.run([sys.executable, str(script), str(good)], capture_output=True, text=True)
            self.assertEqual(ok.returncode, 0, ok.stderr)
            self.assertIn("submitted_ok", ok.stdout)
            ng = subprocess.run([sys.executable, str(script), str(bad)], capture_output=True, text=True)
            self.assertEqual(ng.returncode, 1, ng.stderr)
            self.assertIn("rejected_by_validation", ng.stdout)


if __name__ == "__main__":
    unittest.main()
