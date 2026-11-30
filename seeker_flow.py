# -*- coding: utf-8 -*-
"""HTTP dispatch for seeker steps 1–4: setup codes, standard jobs, gap report.

Exam-hall /api/v1 routes stay in exam_protocol. This module only consumes
paths it recognizes and returns False otherwise.
New seeker session `status` values use A2A task names (submitted, working,
input-required, completed, failed, canceled). Candidate-facing labels stay
on 对照表 v0.2. Live exam protocol v0.1 states are not changed.
"""
from __future__ import annotations

import exam_protocol as ep
import gap_report
import setup_codes
import standard_jobs
import seeker_archive

PREFIXES = (
    "/api/v1/setup",
    "/api/v1/standard-jobs",
    "/api/v1/gap-report",
    "/api/v1/seeker",
)


def init_schema(c) -> None:
    setup_codes.init_schema(c)


def handles(p: str) -> bool:
    if p in PREFIXES or p.rstrip("/") in PREFIXES:
        return True
    return any(p.startswith(pre + "/") for pre in PREFIXES)


def meta_block(base: str) -> dict:
    root = (base or "").rstrip("/")
    return {
        "setup": root + "/setup",
        "setup_connect": root + "/setup/connect",
        "standard_jobs": root + "/standard-jobs",
        "gap_report": root + "/gap-report",
        "setup_code_ttl_seconds": setup_codes.TTL_SECONDS,
        "setup_code_prefix": setup_codes.SETUP_PREFIX,
        "task_states": [
            setup_codes.A2A_SUBMITTED, setup_codes.A2A_WORKING,
            setup_codes.A2A_INPUT_REQUIRED, setup_codes.A2A_COMPLETED,
            setup_codes.A2A_FAILED, setup_codes.A2A_CANCELED,
        ],
        "status_mapping": {
            "waiting_confirm": setup_codes.A2A_INPUT_REQUIRED,
            "connected": setup_codes.A2A_INPUT_REQUIRED,
            "reading": setup_codes.A2A_WORKING,
            "working": setup_codes.A2A_WORKING,
            "done": setup_codes.A2A_COMPLETED,
            "error": setup_codes.A2A_FAILED,
            "revoked": setup_codes.A2A_CANCELED,
            "timed_out": "server flag on input-required; A2A does not cover timing",
        },
        "hosted_agent": "opt-in only, no silent switch, runtime not shipped this round",
    }


def handle_dispatch(handler, method: str, p: str) -> bool:
    if not handles(p):
        return False
    import app
    raw = b""
    body = {}
    if method in ("POST", "PUT"):
        raw = ep.read_raw(handler, 256 * 1024)
        body = ep.parse_json_body(raw) if raw else {}
    lang = _lang_of(handler)
    with app.db() as c:
        me = handler._me(c)
        ip = handler._ip()
        out, code = _route(c, handler, method, p, body, me, ip, lang)
    ep._send_exam_json(handler, out, code)
    return True


def _lang_of(handler) -> str:
    qs = ""
    try:
        from urllib.parse import parse_qs, urlparse
        qs = (parse_qs(urlparse(handler.path).query).get("lang") or [""])[0]
    except Exception:
        qs = ""
    if qs in ("zh", "en", "ja", "ko"):
        return qs
    return "zh"


def _need_me(me):
    if not me:
        raise ep.ExamError("SESSION_INVALID", "请先免密进入工作台或登录后再继续", http=401)
    return int(me["id"])


def _base(handler) -> str:
    return ep.public_base(handler)


def _rate(app, key: str, n: int, window: int):
    if not app.rate_ok(key, n, window):
        raise ep.ExamError("RATE_LIMITED", "请求过于频繁", retryable=True, http=429, retry_after=max(1, window // 4))


def _route(c, handler, method, p, body, me, ip, lang):
    import app
    # Public: standard job catalog
    if method == "GET" and p in ("/api/v1/standard-jobs", "/api/v1/standard-jobs/"):
        return standard_jobs.list_jobs(lang), 200
    if method == "GET" and p.startswith("/api/v1/standard-jobs/"):
        job_id = p[len("/api/v1/standard-jobs/"):].strip("/")
        job = standard_jobs.get_job(job_id, lang)
        if not job:
            raise ep.ExamError("NOT_FOUND", "没有这个标准岗位", http=404)
        return job, 200

    # Agent connect is unauthenticated (setup code is the secret).
    if method == "POST" and p == "/api/v1/setup/connect":
        _rate(app, "setup-connect:" + ip, 20, 60)
        code = (body.get("setup_code") or body.get("code") or "") if isinstance(body, dict) else ""
        info = (body.get("agent_info") or {}) if isinstance(body, dict) else {}
        return setup_codes.connect(c, code, info, ip=ip), 200

    uid = _need_me(me)
    archive_obj, _dec = seeker_archive.load_confirmed_archive(c, uid)

    if method == "GET" and p in ("/api/v1/setup", "/api/v1/setup/"):
        return setup_codes.current_payload(
            c, uid, me, base=_base(handler), archive=archive_obj
        ), 200

    if method == "POST" and p in ("/api/v1/setup/codes", "/api/v1/setup/code"):
        _rate(app, "setup-issue:" + ip, 20, 3600)
        return setup_codes.issue_code(
            c, uid, me, base=_base(handler), archive=archive_obj
        ), 200

    if method == "POST" and p == "/api/v1/setup/authorize":
        granted = body.get("granted") or body.get("scopes") or []
        return setup_codes.authorize(c, uid, granted), 200

    if method == "POST" and p == "/api/v1/setup/agent-brief":
        return setup_codes.issue_agent_brief(
            c, uid, me, base=_base(handler), archive=archive_obj
        ), 200

    if method == "GET" and p == "/api/v1/setup/materials":
        return {"ok": True, "materials": seeker_archive.list_materials(uid)}, 200

    if method == "POST" and p == "/api/v1/setup/materials":
        data = body if isinstance(body, dict) else {}
        return seeker_archive.save_material(uid, str(data.get("name") or ""), data.get("text")), 200

    if method == "POST" and p == "/api/v1/setup/revoke":
        return setup_codes.revoke(c, uid), 200

    if method == "POST" and p == "/api/v1/setup/hosted":
        confirm = bool(body.get("confirm") or body.get("use_hosted"))
        if not confirm:
            return setup_codes.confirm_hosted(c, uid, False), 200
        return setup_codes.confirm_hosted(c, uid, True), 200

    if method == "POST" and p == "/api/v1/setup/read-denied":
        return setup_codes.mark_read_denied(c, uid, str(body.get("path") or "")), 200

    if method == "GET" and p in ("/api/v1/setup/events", "/api/v1/seeker/events"):
        return {"events": setup_codes.list_events(c, uid)}, 200

    if method == "POST" and p == "/api/v1/standard-jobs/select":
        job_id = str(body.get("job_id") or "").strip()
        job = standard_jobs.get_job(job_id, lang)
        if not job:
            raise ep.ExamError("NOT_FOUND", "没有这个标准岗位", http=404)
        setup_codes.set_selected_job(c, uid, job_id)
        rec = standard_jobs.recommend(archive_obj, lang)
        return {"ok": True, "job": job, "selected_job_id": job_id, "recommendation": rec}, 200

    if method == "GET" and p in ("/api/v1/gap-report", "/api/v1/gap-report/"):
        return _gap(c, uid, me, lang, handler, for_public=_truthy(_qs(handler, "for_public"))), 200

    if method == "POST" and p == "/api/v1/gap-report/plan":
        decision = str(body.get("decision") or "").strip()
        # 接受 / 调整 / 拒绝, also accept english verbs
        alias = {
            "接受": "accept", "调整": "adjust", "拒绝": "reject",
            "accept": "accept", "adjust": "adjust", "reject": "reject",
        }
        if decision not in alias:
            raise ep.ExamError("UPLOAD_INVALID", "请选择：接受、调整或拒绝")
        decision = alias[decision]
        report = _gap(c, uid, me, lang, handler, for_public=False)
        plan = report.get("plan") or {}
        if decision == "adjust":
            plan = gap_report.apply_plan_adjustment(
                plan, body.get("include_ids"), body.get("order")
            )
        setup_codes.set_plan_decision(c, uid, decision, plan)
        return {
            "ok": True,
            "decision": decision,
            "plan": plan,
            "started_interview": False,
        }, 200

    if method == "GET" and p in ("/api/v1/seeker/state", "/api/v1/seeker"):
        setup = setup_codes.current_payload(c, uid, me, base=_base(handler), archive=archive_obj)
        rec = standard_jobs.recommend(archive_obj, lang) if archive_obj else None
        selected = setup.get("selected_job_id")
        job = standard_jobs.get_job(selected, lang) if selected else None
        arch = seeker_archive.current_archive(c, uid)
        report = None
        if arch.get("archive_id"):
            report = _gap(c, uid, me, lang, handler, for_public=False)
        return {
            "setup": setup,
            "selected_job": job,
            "recommendation": rec,
            "archive": {k: arch[k] for k in arch if k != "payload"},
            "gap_report": report,
        }, 200

    raise ep.ExamError("ANSWER_INVALID", "未知端点", http=404)


def _qs(handler, name: str) -> str:
    from urllib.parse import parse_qs, urlparse
    return (parse_qs(urlparse(handler.path).query).get(name) or [""])[0]


def _truthy(raw: str) -> bool:
    return (raw or "").strip().lower() in ("1", "true", "yes")


def _gap(c, uid, me, lang, handler, *, for_public: bool) -> dict:
    obj, decisions = seeker_archive.load_confirmed_archive(c, uid)
    state = setup_codes.get_state(c, uid)
    job_id = (state["selected_job_id"] if state else None) or "se-backend"
    job = standard_jobs.get_job(job_id, lang) or standard_jobs.get_job("se-backend", lang)
    report = gap_report.compare(
        obj, decisions=decisions, for_public=for_public, lang=lang, confirmed_only=False,
        job_id=job_id,
    )
    rec = standard_jobs.recommend(obj, lang) if obj else None
    report["job"] = {"id": job["id"], "title": job["title"], "family": job["family"]}
    report["recommendation"] = rec
    report["plan_decision"] = state["plan_decision"] if state else None
    # Agent presentation copy from the platform counts, not a second score.
    if rec and not state or (state and not state["selected_job_id"] and rec):
        report["recommendation_speech"] = (
            "根据你的材料，我推荐 {title}，因为 {reason}我还没找到证据的部分是 {gaps}。"
        ).format(
            title=rec["title"],
            reason=rec["reason"],
            gaps="、".join(
                it["id"] + " " + it["name"]
                for it in report["items"] if it["state"] == gap_report.STATE_GAP
            ) or "无",
        )
    return report


def handle_http(handler) -> bool:
    """Entry point compatible with app.py's handle_http(self) pattern."""
    p = handler._path()
    if not handles(p):
        return False
    method = handler.command
    try:
        return handle_dispatch(handler, method, p)
    except ep.ExamError:
        # exam_protocol formats these (401 SESSION_INVALID, 404 NOT_FOUND, ...).
        raise
    except Exception:
        import traceback
        import app as appmod
        appmod.log("seeker_flow error:\n" + traceback.format_exc())
        ep._send_exam_json(handler, {"error": "INTERNAL", "message": "服务端错误"}, 500)
        return True
