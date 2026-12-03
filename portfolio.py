# -*- coding: utf-8 -*-
"""Public candidate profiles and a role-scoped board.

Design rules, deliberately narrow:
- Nothing is public until the candidate publishes it (opt-in, one click).
- The snapshot is frozen at publish time; later edits do not silently change
  what an employer already saw.
- Only checkable evidence scores. self_declared entries earn zero points, so
  inflating a bio cannot climb the board.
- No contact details, no email, no real names beyond the candidate's own handle.
"""
from __future__ import annotations

import json
import re
import secrets
import sqlite3
import time

HANDLE_RE = re.compile(r"[^a-z0-9-]")
VERIFIED_POINTS = 3
SOURCE_LINKED_POINTS = 1
DEFAULT_ROLE = "general"


def _ts() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())


def init_schema(c: sqlite3.Connection) -> None:
    c.executescript("""
CREATE TABLE IF NOT EXISTS public_profiles(
  handle TEXT PRIMARY KEY,
  user_id INTEGER NOT NULL UNIQUE,
  role TEXT NOT NULL DEFAULT 'general',
  headline TEXT NOT NULL DEFAULT '',
  snapshot TEXT NOT NULL,
  score_total REAL NOT NULL DEFAULT 0,
  evidence_score REAL NOT NULL DEFAULT 0,
  verified INTEGER NOT NULL DEFAULT 0,
  published_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_profiles_board ON public_profiles(role, score_total DESC);
""")


def _count(lst) -> int:
    try:
        return len(json.loads(lst or "[]"))
    except (TypeError, ValueError):
        return 0


def _evidence_score(verified: int, source_linked: int) -> float:
    """明码标价：verified 3 分、source_linked 1 分、self_declared 0 分。"""
    return float(verified * VERIFIED_POINTS + source_linked * SOURCE_LINKED_POINTS)


def build_snapshot(c: sqlite3.Connection, user_id: int) -> dict:
    """从现有数据里取一份可公开的快照。缺什么就写 0，不脑补。"""
    ev = {"total": 0, "verified": 0, "source_linked": 0, "self_declared": 0, "usable": 0}
    samples: list[dict] = []
    handle = ""
    arch = c.execute(
        "SELECT * FROM seeker_archives WHERE user_id=? AND error_count=0 ORDER BY updated_at DESC, created_at DESC, rowid DESC LIMIT 1",
        (user_id,)).fetchone()
    if arch:
        handle = arch["candidate_handle"] or ""
        rows = c.execute(
            "SELECT evidence_id,type,text,level,excerpt,usable FROM seeker_archive_entries "
            "WHERE archive_id=? AND usable=1 AND hidden=0 AND counts_for_public=1 ORDER BY id ASC", (arch["id"],)).fetchall()
        ev["total"] = len(rows)
        for r in rows:
            lvl = (r["level"] or "").strip()
            if lvl in ev:
                ev[lvl] += 1
            if r["usable"]:
                ev["usable"] += 1
        for r in rows:
            if r["usable"] and len(samples) < 3:
                samples.append({"id": r["evidence_id"], "type": r["type"] or "",
                                "text": r["text"] or "",
                                "level": r["level"] or "",
                                "excerpt": (r["excerpt"] or "")[:280]})

    inventory = {"skills": 0, "knowledge_bases": 0, "mcps": 0}
    inv = c.execute("SELECT * FROM eval_inventory WHERE user_id=? ORDER BY id DESC LIMIT 1",
                    (user_id,)).fetchone()
    if inv:
        inventory = {"skills": _count(inv["skills_json"]),
                     "knowledge_bases": _count(inv["kbs_json"]),
                     "mcps": _count(inv["mcps_json"])}

    report = {"role": "", "axis_total": 0, "axis_weight": 90, "grade": "", "headline": "",
              "job_id": "", "rubric_version": "", "assessed": False}
    rep = c.execute("SELECT * FROM eval_reports WHERE user_id=? ORDER BY created_at DESC LIMIT 1",
                    (user_id,)).fetchone()
    if rep:
        payload = json.loads(rep["payload_json"] or "{}")
        hexa = payload.get("hexagon") or {}
        summary = payload.get("summary") or {}
        total = hexa.get("score_total") or 0
        weight = hexa.get("axis_weight_total") or 90
        pct = int(summary.get("hexagon_pct") or 0)
        report = {
            "assessed": True,
            "job_id": rep["job_id"] or "",
            "rubric_version": payload.get("rubric_version") or "",
            "role": rep["job_title"] or "",
            "axis_total": total,
            "axis_weight": weight,
            "grade": "A" if pct >= 80 else ("B" if pct >= 60 else ("C" if pct >= 40 else "D")),
            "headline": (summary.get("headline") or "")[:200],
        }

    work = {"score": None, "grade": ""}
    run = c.execute(
        "SELECT result FROM runs WHERE user_id=? AND mode='WORK_SANDBOX' "
        "ORDER BY created_at DESC LIMIT 1", (user_id,)).fetchone()
    if run and run["result"]:
        evaluation = (json.loads(run["result"]) or {}).get("evaluation") or {}
        work = {"score": evaluation.get("total"), "grade": evaluation.get("grade") or ""}

    return {
        "handle": handle,
        "evidence": ev,
        "evidence_score": _evidence_score(ev["verified"], ev["source_linked"]),
        "inventory": inventory,
        "report": report,
        "work_sample": work,
        "samples": samples,
    }


def _slug(raw: str) -> str:
    s = HANDLE_RE.sub("-", str(raw or "").strip().lower())
    s = re.sub(r"-{2,}", "-", s).strip("-")
    return s[:32]


def publish(c: sqlite3.Connection, user_id: int, headline: str = "", slug: str = "",
            role: str = DEFAULT_ROLE) -> dict:
    snap = build_snapshot(c, user_id)
    # 已发布过的档案，重新发布时保持原链接不变：链接是给别人看的，不能悄悄换掉。
    mine = c.execute("SELECT handle FROM public_profiles WHERE user_id=?",
                     (user_id,)).fetchone()
    base = (_slug(slug) or (mine["handle"] if mine else "")
            or _slug(snap.get("handle") or "") or ("u%d" % user_id))
    if len(base) < 3:
        base = (base + "-" + secrets.token_hex(2))[:32]
    taken = c.execute("SELECT user_id FROM public_profiles WHERE handle=?", (base,)).fetchone()
    if taken and taken["user_id"] != user_id:
        base = (base[:26] + "-" + secrets.token_hex(2))
    head = re.sub(r"\s+", " ", str(headline or ""))[:120]
    role_val = _slug(role) or DEFAULT_ROLE
    now = _ts()
    c.execute(
        "INSERT INTO public_profiles(handle,user_id,role,headline,snapshot,score_total,"
        "evidence_score,verified,published_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?) "
        "ON CONFLICT(user_id) DO UPDATE SET handle=excluded.handle, role=excluded.role, "
        "headline=excluded.headline, snapshot=excluded.snapshot, "
        "score_total=excluded.score_total, evidence_score=excluded.evidence_score, "
        "verified=excluded.verified, updated_at=excluded.updated_at",
        (base, user_id, role_val, head, json.dumps(snap, ensure_ascii=False, sort_keys=True),
         float(snap["report"]["axis_total"] or 0), float(snap["evidence_score"]),
         int(snap["evidence"]["verified"]), now, now))
    return {"ok": True, "handle": base, "url": "/p/" + base}


def get_public(c: sqlite3.Connection, handle: str) -> dict | None:
    row = c.execute("SELECT * FROM public_profiles WHERE handle=?", (_slug(handle),)).fetchone()
    if not row:
        return None
    try:
        snap = json.loads(row["snapshot"])
    except (TypeError, ValueError):
        snap = {}
    return {"handle": row["handle"], "role": row["role"], "headline": row["headline"],
            "published_at": row["published_at"], "updated_at": row["updated_at"],
            "score_total": row["score_total"], "evidence_score": row["evidence_score"],
            "verified": row["verified"], "snapshot": snap}


def board(c: sqlite3.Connection, role: str = "", limit: int = 50,
          version: str = "") -> list[dict]:
    limit = max(1, min(100, int(limit or 50)))
    sql = ("SELECT handle,role,headline,score_total,evidence_score,verified,published_at,snapshot "
           "FROM public_profiles ")
    args: tuple = ()
    if role:
        sql += "WHERE COALESCE(NULLIF(json_extract(snapshot,'$.report.job_id'),''),role)=? "
        args = (_slug(role),)
    if version:
        sql += ("AND " if role else "WHERE ")
        sql += "COALESCE(json_extract(snapshot,'$.report.rubric_version'),'')=? "
        args += ("" if version == "legacy" else version,)
    sql += ("ORDER BY CASE WHEN json_extract(snapshot,'$.report.grade') > '' THEN 1 ELSE 0 END DESC, "
            "score_total DESC, evidence_score DESC, verified DESC, published_at ASC, handle ASC LIMIT ?")
    args = args + (limit,)
    rows = []
    for row in c.execute(sql, args).fetchall():
        item = dict(row)
        report = json.loads(item.pop("snapshot")).get("report") or {}
        item["assessed"] = bool(report.get("assessed") or report.get("grade"))
        item["job_id"] = report.get("job_id") or ""
        item["rubric_version"] = report.get("rubric_version") or ""
        rows.append(item)
    return rows


def role_of(snapshot: dict) -> str:
    return _slug((snapshot.get("report") or {}).get("role") or "") or DEFAULT_ROLE
