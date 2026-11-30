# -*- coding: utf-8 -*-
"""Deterministic gap report against the eight software-engineering requirements.

The platform assigns 有证据 / 弱证据 / 缺口. The agent may only present these
states and propose a practice plan; it must not invent a second score.
"""
from __future__ import annotations

import re

import archive_validator as av
import exam_bank
import standard_jobs

STATE_HAS = "有证据"
STATE_WEAK = "弱证据"
STATE_GAP = "缺口"
STRENGTH_STRONG = "strong"
STRENGTH_MEDIUM = "medium"
STRENGTH_WEAK = "weak"

WE_RE = re.compile(r"(我们|咱们|\bwe\b|\bour\b)", re.I)
ME_RE = re.compile(r"(我负责|我主导|本人|我的职责|我来负责|\bI\s+led\b|\bI\s+owned\b|\bmy\s+responsibility\b)", re.I)
GENERIC_RE = re.compile(
    r"^(负责过|参与过|做过|熟悉|了解)?(高并发|高性能|大型)?(系统|项目|业务)?[。.]?$"
)


def _blob(entry: dict, claim: dict | None = None) -> str:
    parts = [
        str((entry or {}).get("text") or ""),
        str((entry or {}).get("excerpt") or ""),
    ]
    if claim:
        parts.append(str(claim.get("text") or ""))
    return "\n".join(parts)


def _has_signal(text: str, req_id: str) -> bool:
    meta = standard_jobs.REQUIREMENT_META.get(req_id) or {}
    blob = text or ""
    low = blob.lower()
    for sig in meta.get("signals") or ():
        if sig.lower() in low or sig in blob:
            return True
    return False


def _is_generic(text: str) -> bool:
    compact = re.sub(r"\s+", "", text or "")
    if len(compact) < 8:
        return True
    return bool(GENERIC_RE.match(compact))


def _numbers_supported(text: str, excerpt: str) -> bool:
    for _raw, q in av.extract_quantities(text or ""):
        if not av.quantity_in(q, [excerpt or ""]):
            return False
    return True


def _we_only(text: str) -> bool:
    if not WE_RE.search(text or ""):
        return False
    return not ME_RE.search(text or "")


def strength_of(entry: dict, claim: dict | None, req_id: str) -> str | None:
    if not entry:
        return None
    text = _blob(entry, claim)
    excerpt = str(entry.get("excerpt") or "")
    level = str(entry.get("level") or "")
    claim_text = str((claim or {}).get("text") or entry.get("text") or "")
    numbers_ok = _numbers_supported(claim_text, excerpt) and _numbers_supported(
        str(entry.get("text") or ""), excerpt
    )
    we_problem = req_id == "SE-03" and _we_only(text)
    generic = _is_generic(str(entry.get("text") or ""))
    if level == "self_declared" or not excerpt or not numbers_ok or we_problem or generic:
        return STRENGTH_WEAK
    if level == "verified":
        return STRENGTH_STRONG
    if level == "source_linked":
        return STRENGTH_MEDIUM
    return STRENGTH_WEAK


def _entry_map(obj: dict, decisions: dict | None) -> dict:
    out = {}
    for entry in obj.get("entries") or []:
        if not isinstance(entry, dict):
            continue
        eid = str(entry.get("id") or "").strip()
        if eid:
            item = dict(entry)
            if decisions and eid in decisions:
                item.update(decisions[eid])
            out[eid] = item
    return out


def _usable_for_report(entry: dict, *, for_public: bool) -> bool:
    if not entry:
        return False
    if entry.get("usable") is False:
        return False
    hidden = bool(entry.get("hidden")) or str(entry.get("decision") or "") == "hide"
    if hidden and for_public:
        return False
    decision = str(entry.get("decision") or "pending")
    if decision not in ("pending", "keep", "edit", "hide", ""):
        return False
    if for_public and decision == "hide":
        return False
    return True


def _explicit_req_ids(claim: dict) -> set[str]:
    ids = claim.get("req_ids") if isinstance(claim, dict) else None
    out = set()
    if isinstance(ids, list):
        for item in ids:
            rid = str(item or "").strip()
            if rid:
                out.add(rid)
    return out


def compare(obj: dict | None, *, decisions: dict | None = None,
            for_public: bool = False, lang: str = "zh",
            confirmed_only: bool = False, job_id: str | None = None) -> dict:
    """Return a platform gap report. Never calls a model."""
    lang = standard_jobs._lang(lang)
    reqs = standard_jobs.requirement_list(lang, job_id=job_id)
    empty_items = []
    if not isinstance(obj, dict):
        obj = {"entries": [], "claims": [], "unsupported": []}
    entries = _entry_map(obj, decisions)
    claims = [c for c in (obj.get("claims") or []) if isinstance(c, dict)]
    unsupported = [u for u in (obj.get("unsupported") or []) if isinstance(u, dict)]

    confirmed = any(
        str(e.get("decision") or "") in ("keep", "edit", "hide")
        for e in entries.values()
    )
    preview = (not confirmed) and not confirmed_only

    items = []
    counts = {STATE_HAS: 0, STATE_WEAK: 0, STATE_GAP: 0}
    for req in reqs:
        rid = req["id"]
        supports = []
        for claim in claims:
            eids = claim.get("evidence_ids") or []
            tagged = rid in _explicit_req_ids(claim)
            for eid in eids:
                entry = entries.get(str(eid))
                if not entry:
                    continue
                hidden = bool(entry.get("hidden")) or str(entry.get("decision") or "") == "hide"
                if not _usable_for_report(entry, for_public=for_public):
                    continue
                if confirmed_only and str(entry.get("decision") or "pending") == "pending":
                    continue
                matched = tagged or _has_signal(_blob(entry, claim), rid)
                if not matched:
                    continue
                st = strength_of(entry, claim, rid)
                if not st:
                    continue
                supports.append({
                    "evidence_id": str(eid),
                    "claim_id": claim.get("claim_id"),
                    "claim_text": claim.get("text") or "",
                    "excerpt": entry.get("excerpt") or "",
                    "text": entry.get("text") or "",
                    "level": entry.get("level") or "",
                    "strength": st,
                    "from_hidden": hidden,
                    "hidden_label": "来自隐藏条目" if hidden else None,
                })
        # Entries with no claim can still support via signals (honest archive rows).
        claimed_ids = {s["evidence_id"] for s in supports}
        for eid, entry in entries.items():
            if eid in claimed_ids:
                continue
            hidden = bool(entry.get("hidden")) or str(entry.get("decision") or "") == "hide"
            if not _usable_for_report(entry, for_public=for_public):
                continue
            if confirmed_only and str(entry.get("decision") or "pending") == "pending":
                continue
            if not _has_signal(_blob(entry, None), rid):
                continue
            st = strength_of(entry, None, rid)
            if not st:
                continue
            supports.append({
                "evidence_id": eid,
                "claim_id": None,
                "claim_text": "",
                "excerpt": entry.get("excerpt") or "",
                "text": entry.get("text") or "",
                "level": entry.get("level") or "",
                "strength": st,
                "from_hidden": hidden,
                "hidden_label": "来自隐藏条目" if hidden else None,
            })

        honest_gaps = []
        for item in unsupported:
            tagged = rid in _explicit_req_ids(item)
            text = str(item.get("text") or "")
            if tagged or _has_signal(text, rid):
                honest_gaps.append(text)

        strengths = [s["strength"] for s in supports]
        if any(s in (STRENGTH_STRONG, STRENGTH_MEDIUM) for s in strengths):
            state = STATE_HAS
        elif strengths:
            state = STATE_WEAK
        else:
            state = STATE_GAP
        counts[state] += 1
        suggestion = req["suggestion"] if state != STATE_HAS else ""
        location_hint = ""
        if supports:
            sources = []
            for s in supports:
                if s.get("evidence_id"):
                    sources.append(s["evidence_id"])
            location_hint = "、".join(sources[:4])
        items.append({
            "id": rid,
            "name": req["name"],
            "weight": req["weight"],
            "criterion": req["criterion"],
            "accepted": req["accepted"],
            "state": state,
            "suggestion": suggestion,
            "supports": supports,
            "unsupported": honest_gaps,
            "location_hint": location_hint,
            "from_hidden_only": bool(supports) and all(s.get("from_hidden") for s in supports),
        })

    plan = propose_plan(items, lang=lang)
    top_gap = next((it for it in plan["items"] if it["state"] == STATE_GAP), None)
    if not top_gap:
        top_gap = next((it for it in plan["items"] if it["state"] == STATE_WEAK), None)
    speech = (
        "有证据 {a} 项，弱证据 {b} 项，缺口 {c} 项。"
        "这些状态来自平台对照，不是我另行评分。"
    ).format(a=counts[STATE_HAS], b=counts[STATE_WEAK], c=counts[STATE_GAP])
    if top_gap:
        speech += "我最建议先补的是 {name}（{id}），原因是权重 {weight}，{why}。".format(
            name=top_gap["name"],
            id=top_gap["id"],
            weight=top_gap["weight"],
            why=top_gap["suggestion"] or top_gap["criterion"],
        )
    return {
        "ok": True,
        "source": "platform",
        "source_note": "按标准岗位的 8 项证据要求，平台对照结果如下（有证据 / 弱证据 / 缺口）。",
        "for_public_credential": bool(for_public),
        "preview": bool(preview),
        "counts": {
            "有证据": counts[STATE_HAS],
            "弱证据": counts[STATE_WEAK],
            "缺口": counts[STATE_GAP],
            "has_evidence": counts[STATE_HAS],
            "weak_evidence": counts[STATE_WEAK],
            "gap": counts[STATE_GAP],
        },
        "items": items,
        "plan": plan,
        "agent_speech": speech,
        "cites_company_text": False,
    }


def propose_plan(items: list[dict], lang: str = "zh") -> dict:
    gaps = [it for it in items if it["state"] == STATE_GAP]
    weaks = [it for it in items if it["state"] == STATE_WEAK]
    gaps.sort(key=lambda x: -int(x["weight"]))
    weaks.sort(key=lambda x: -int(x["weight"]))
    ordered = gaps + weaks
    steps = []
    for i, it in enumerate(ordered):
        steps.append({
            "order": i + 1,
            "id": it["id"],
            "name": it["name"],
            "state": it["state"],
            "weight": it["weight"],
            "suggestion": it["suggestion"] or standard_jobs.suggestion_for(it["id"], lang),
        })
    if steps:
        lines = []
        for s in steps:
            lines.append(
                "先补 {id}（{name}，权重 {w}）：{sug}".format(
                    id=s["id"], name=s["name"], w=s["weight"], sug=s["suggestion"]
                ) if s["order"] == 1 else
                "然后补 {id}（{name}，权重 {w}）：{sug}".format(
                    id=s["id"], name=s["name"], w=s["weight"], sug=s["suggestion"]
                )
            )
        speech = "我建议这样练：" + "".join(lines) + "你可以调整。"
    else:
        speech = "八项证据要求目前都有证据。你可以调整练习计划，或先保存这份对照。"
    return {
        "title": "建议的练习顺序",
        "items": steps,
        "speech": speech,
        "actions": ["接受", "调整", "拒绝"],
    }


def apply_plan_adjustment(plan: dict, include_ids: list | None, order: list | None) -> dict:
    items = list(plan.get("items") or [])
    by_id = {it["id"]: it for it in items}
    if include_ids is not None:
        wanted = [str(x) for x in include_ids]
        items = [by_id[i] for i in wanted if i in by_id]
    if order:
        seen = set()
        new = []
        for rid in order:
            if rid in by_id and rid not in seen:
                new.append(by_id[rid])
                seen.add(rid)
        for it in items:
            if it["id"] not in seen:
                new.append(it)
        items = new
    for i, it in enumerate(items):
        it = dict(it)
        it["order"] = i + 1
        items[i] = it
    out = dict(plan)
    out["items"] = items
    speech_bits = []
    for i, s in enumerate(items):
        lead = "先补" if i == 0 else "然后补"
        speech_bits.append(
            "{lead} {id}（{name}，权重 {w}）：{sug}".format(
                lead=lead, id=s["id"], name=s["name"], w=s["weight"], sug=s["suggestion"]
            )
        )
    out["speech"] = ("我建议这样练：" + "".join(speech_bits) + "你可以调整。") if speech_bits else plan.get("speech")
    out["adjusted"] = True
    return out
