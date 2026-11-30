# -*- coding: utf-8 -*-
"""Deterministic archive.json validator for Career Sandbox protocol 04 v0.1.

Checks structure and internal consistency only. It does not judge whether a
source is authentic or whether an excerpt really appears on a remote page.
"""
from __future__ import annotations

import json
import re
import sys
from typing import Any

ENTRY_TYPES = (
    "project", "role", "education", "publication", "award", "metric", "other",
)
LEVELS = ("verified", "source_linked", "self_declared")
ID_RE = re.compile(r"^ev_[A-Za-z0-9_]{1,80}$")
TEXT_MAX = 120
EXCERPT_MAX = 300

# Full date / period tokens. Conservative: no 2024-09-01 ↔ 2024年9月1日 aliasing.
DATE_RE = re.compile(
    r"("
    r"\d{4}-\d{2}-\d{2}"
    r"|\d{4}/\d{2}/\d{2}"
    r"|\d{4}\.\d{2}\.\d{2}"
    r"|\d{4}年\d{1,2}月\d{1,2}日"
    r"|\d{4}年\d{1,2}月"
    r"|第[一二三四1-4]季度"
    r")"
)
NUM_RE = re.compile(r"\d+(?:,\d{3})*(?:\.\d+)?")

ORG_SUFFIX = (
    r"(?:有限责任公司|股份有限公司|有限公司|集团公司|集团|公司|"
    r"大学|学院|银行|医院|研究院|研究所|工作室|基金会|控股)"
)
ORG_RE = re.compile(r"(?:[\u4e00-\u9fff]){2,20}" + ORG_SUFFIX)
# Multi-word Latin proper names, or a name plus a corporate suffix.
LATIN_ORG_RE = re.compile(
    r"\b([A-Z][A-Za-z0-9&'./-]*(?:\s+[A-Z][A-Za-z0-9&'./-]*)+"
    r"(?:\s+(?:Inc|Ltd|LLC|Corp|Co|GmbH|SAS|PLC|University|Labs?|Studio)\.?)?)"
    r"|\b([A-Z][A-Za-z0-9&'./-]+\s+(?:Inc|Ltd|LLC|Corp|Co|GmbH|SAS|PLC)\.?)"
)

TITLE_TERMS = (
    "高级工程师", "资深工程师", "软件工程师", "后端工程师", "前端工程师",
    "算法工程师", "测试工程师", "运维工程师", "安全工程师", "数据工程师",
    "架构师", "技术总监", "工程总监", "产品总监", "设计总监", "运营总监",
    "产品经理", "项目经理", "工程经理", "研发经理", "运营经理",
    "主编", "编剧", "导演", "制片", "设计师", "研究员", "分析师",
    "顾问", "专员", "助理", "实习生", "创始人", "合伙人", "负责人",
    "店长", "主播", "中控", "编导",
    "staff engineer", "principal engineer", "software engineer",
    "engineering manager", "product manager", "project manager",
    "tech lead", "team lead", "director", "intern", "researcher",
    "analyst", "designer", "architect", "founder", "partner",
)
# Longer phrases first so "高级工程师" wins over "工程师".
TITLE_TERMS = tuple(sorted(set(TITLE_TERMS), key=len, reverse=True))

SECRET_PATTERNS = (
    ("pem_key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----")),
    ("assignment", re.compile(
        r"(?i)(?:api[_-]?key|secret[_-]?key|access[_-]?token|password|passwd)\s*[:=]\s*\S+"
    )),
    ("aws_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("cn_id", re.compile(r"\b\d{17}[\dXx]\b")),
    ("bank_card", re.compile(r"\b[1-9]\d{15,18}\b")),
)

SOURCE_OK_RE = re.compile(
    r"^(https?://\S+|file:[^#]+#sha256=[0-9a-fA-F]{12,})",
    re.I,
)

AGENT_PROMPT = """你要为候选人构建一份“求职档案”（archive.json）。档案是证据集合，不是简历。

输入：候选人授权你读取的材料（本地文件、仓库、文档、链接）。只读取这些材料，不读取其它文件、账号或密钥。

规则：
1. 只从材料中提取信息。材料里没有的内容，不得补全、推测或改写成更好的说法。
2. 每个条目（entry）必须包含：id（ev_ 开头的随机短码）、type、text（一句话概括）、level、source、excerpt。
   - level = verified：有可独立核验的来源（链接、文件路径加哈希）且摘录来自该来源。
   - level = source_linked：有来源，但来源不可公开核验（例如内部文档）。
   - level = self_declared：只有候选人口头或文字声明，没有材料支撑。必须如实标注。
3. excerpt 必须是原文逐字摘录，不超过 300 字符。不得改写、合并或翻译后冒充原文。
4. claims 中每条陈述必须引用 evidence_ids。陈述中出现的任何数字、日期、公司名、职位名，必须能在所引条目的 excerpt 中找到。找不到就删掉该数字，或把整条放入 unsupported。
5. 无法找到证据的内容，放入 unsupported，并写明“未找到什么”。诚实的缺口比编造的完整更有价值。
6. 不得把“我们”的成果写成“我”的成果。只有材料明确显示个人贡献时，才能写“我负责……”。
7. 不得包含密钥、密码、身份证号、银行卡号、住址等敏感信息。遇到时删除并在 unsupported 中注明“已删除敏感信息”，不要复述它。
8. 输出 JSON，结构见下方 schema。不要输出 JSON 以外的内容。

完成后，运行校验：python archive_validator.py archive.json。若有 errors，逐条修正后再提交；warnings 如实保留。

输出结构：
{
  "candidate_handle": "...",
  "built_at": "ISO8601 UTC",
  "entries": [ { "id", "type", "text", "level", "source", "excerpt" } ],
  "claims": [ { "claim_id", "text", "evidence_ids": [], "req_ids": [] } ],
  "unsupported": [ { "text", "req_ids": [] } ]
}
"""


def empty_counts() -> dict:
    return {
        "total": 0,
        "usable": 0,
        "by_level": {k: 0 for k in LEVELS},
        "usable_by_level": {k: 0 for k in LEVELS},
    }


def _issue(code: str, path: str, message: str, **extra) -> dict:
    item = {"code": code, "path": path, "message": message}
    item.update(extra)
    return item


def extract_numbers(text: str) -> list[str]:
    """Numeric literals with thousand separators stripped. No unit aliasing."""
    out = []
    for n in NUM_RE.findall(text or ""):
        compact = n.replace(",", "")
        if compact not in out:
            out.append(compact)
    return out


def extract_dates(text: str) -> list[str]:
    found = []
    for m in DATE_RE.findall(text or ""):
        if m and m not in found:
            found.append(m)
    return found


def extract_companies(text: str) -> list[str]:
    found = []
    for m in ORG_RE.findall(text or ""):
        if m not in found:
            found.append(m)
    for m in LATIN_ORG_RE.findall(text or ""):
        name = m[0] or m[1]
        name = (name or "").strip()
        if name and name not in found:
            found.append(name)
    # Quoted proper names (treat as company/title phrases).
    for m in re.findall(r"[「『《\"“]([^」』》\"”]{2,40})[」』》\"”]", text or ""):
        if m not in found:
            found.append(m)
    return found


def extract_titles(text: str) -> list[str]:
    t = text or ""
    found = []
    occupied = [False] * len(t)
    # Chinese / mixed phrases against the original string.
    for term in TITLE_TERMS:
        if re.search(r"[\u4e00-\u9fff]", term):
            start = 0
            while True:
                i = t.find(term, start)
                if i < 0:
                    break
                if not any(occupied[i:i + len(term)]):
                    found.append(term)
                    for j in range(i, i + len(term)):
                        occupied[j] = True
                    break
                start = i + 1
        else:
            if re.search(r"(?i)(?<![A-Za-z])" + re.escape(term) + r"(?![A-Za-z])", t):
                if term not in found and term.lower() not in [x.lower() for x in found]:
                    found.append(term)
    return found


def _norm_ws(s: str) -> str:
    return re.sub(r"\s+", "", s or "")


def atom_in_excerpts(atom: str, excerpts: str) -> bool:
    if not atom:
        return True
    if atom in excerpts:
        return True
    # Allow whitespace differences inside CJK phrases, but not 180万 ↔ 1.8M.
    if _norm_ws(atom) and _norm_ws(atom) in _norm_ws(excerpts):
        return True
    return False


def _looks_secret(text: str) -> str | None:
    raw = text or ""
    for name, pat in SECRET_PATTERNS:
        if pat.search(raw):
            return name
    return None


def _str(val) -> str:
    if val is None:
        return ""
    if isinstance(val, str):
        return val
    return str(val)


def validate_archive(obj: Any) -> dict:
    errors: list[dict] = []
    warnings: list[dict] = []
    counts = empty_counts()
    usable_ids: list[str] = []
    failed_ids: list[str] = []
    entries_by_id: dict[str, dict] = {}
    entry_ok: dict[str, bool] = {}

    if not isinstance(obj, dict):
        errors.append(_issue("not_object", "$", "档案必须是 JSON 对象"))
        return _result(False, errors, warnings, counts, usable_ids, failed_ids)

    if not _str(obj.get("candidate_handle")).strip():
        warnings.append(_issue("missing_candidate_handle", "candidate_handle", "未填写 candidate_handle"))
    if not _str(obj.get("built_at")).strip():
        warnings.append(_issue("missing_built_at", "built_at", "未填写 built_at"))

    entries = obj.get("entries")
    if entries is None:
        errors.append(_issue("missing_entries", "entries", "缺少 entries"))
        entries = []
    elif not isinstance(entries, list):
        errors.append(_issue("entries_not_array", "entries", "entries 必须是数组"))
        entries = []

    claims = obj.get("claims")
    if claims is None:
        claims = []
    elif not isinstance(claims, list):
        errors.append(_issue("claims_not_array", "claims", "claims 必须是数组"))
        claims = []

    unsupported = obj.get("unsupported")
    if unsupported is None:
        unsupported = []
    elif not isinstance(unsupported, list):
        errors.append(_issue("unsupported_not_array", "unsupported", "unsupported 必须是数组"))
        unsupported = []

    seen_ids: dict[str, list[str]] = {}
    for i, entry in enumerate(entries):
        path = "entries[%d]" % i
        if not isinstance(entry, dict):
            errors.append(_issue("entry_not_object", path, "条目必须是对象"))
            continue
        eid = _str(entry.get("id")).strip()
        etype = _str(entry.get("type")).strip()
        text = _str(entry.get("text"))
        level = _str(entry.get("level")).strip()
        source = entry.get("source")
        source_s = "" if source is None else _str(source).strip()
        excerpt = _str(entry.get("excerpt"))

        ok = True
        if not ID_RE.match(eid):
            errors.append(_issue("bad_id", path + ".id", "id 须为 ev_ 前缀的唯一短码，且仅含字母数字或下划线", value=eid or None))
            ok = False
        else:
            seen_ids.setdefault(eid, []).append(path)

        if etype not in ENTRY_TYPES:
            errors.append(_issue("bad_type", path + ".type", "type 不在允许的枚举中", value=etype or None))
            ok = False
        if not text.strip():
            errors.append(_issue("text_empty", path + ".text", "text 不能为空"))
            ok = False
        elif len(text) > TEXT_MAX:
            errors.append(_issue("text_too_long", path + ".text", "text 不能超过 %d 字符（当前 %d）" % (TEXT_MAX, len(text))))
            ok = False
        if level not in LEVELS:
            errors.append(_issue("bad_level", path + ".level", "level 须为 verified、source_linked 或 self_declared", value=level or None))
            ok = False
        else:
            if level in ("verified", "source_linked"):
                if not source_s:
                    errors.append(_issue("missing_source", path + ".source", "%s 条目必须提供 source" % level))
                    ok = False
                elif not SOURCE_OK_RE.match(source_s):
                    warnings.append(_issue(
                        "unusual_source_format", path + ".source",
                        "source 建议为 http(s) 链接或 file:<相对路径>#sha256=<至少12位>",
                    ))
                if not excerpt.strip():
                    errors.append(_issue("missing_excerpt", path + ".excerpt", "%s 条目必须提供 excerpt" % level))
                    ok = False
            if len(excerpt) > EXCERPT_MAX:
                errors.append(_issue("excerpt_too_long", path + ".excerpt", "excerpt 不能超过 %d 字符（当前 %d）" % (EXCERPT_MAX, len(excerpt))))
                ok = False

        secret_kind = _looks_secret(text) or _looks_secret(excerpt) or _looks_secret(source_s)
        if secret_kind:
            warnings.append(_issue(
                "secret_pattern", path,
                "可能包含敏感信息，已省略原文；请删除并在 unsupported 中注明“已删除敏感信息”",
                kind=secret_kind,
            ))

        if eid and ID_RE.match(eid):
            entries_by_id.setdefault(eid, entry if isinstance(entry, dict) else {})
            entry_ok[eid] = entry_ok.get(eid, True) and ok
        if ok and eid:
            # uniqueness decided after the loop
            pass
        counts["total"] += 1
        if level in LEVELS:
            counts["by_level"][level] += 1

    for eid, paths in seen_ids.items():
        if len(paths) > 1:
            for p in paths:
                errors.append(_issue("duplicate_id", p + ".id", "id 必须全局唯一", value=eid))
            entry_ok[eid] = False

    for i, entry in enumerate(entries):
        if not isinstance(entry, dict):
            continue
        eid = _str(entry.get("id")).strip()
        level = _str(entry.get("level")).strip()
        if eid and entry_ok.get(eid):
            usable_ids.append(eid)
            counts["usable"] += 1
            if level in LEVELS:
                counts["usable_by_level"][level] += 1
        elif eid:
            if eid not in failed_ids:
                failed_ids.append(eid)

    for i, claim in enumerate(claims):
        path = "claims[%d]" % i
        if not isinstance(claim, dict):
            errors.append(_issue("claim_not_object", path, "陈述必须是对象"))
            continue
        cid = _str(claim.get("claim_id")).strip()
        text = _str(claim.get("text"))
        label = path + ((" (%s)" % cid) if cid else "")
        eids = claim.get("evidence_ids")
        if not text.strip():
            errors.append(_issue("claim_text_empty", label + ".text", "陈述文本不能为空"))
        if not isinstance(eids, list) or not eids:
            errors.append(_issue("claim_no_evidence", label + ".evidence_ids", "陈述未引用任何证据，应删除或放入 unsupported"))
            continue
        excerpts = []
        missing = []
        for eid in eids:
            eid_s = _str(eid).strip()
            if eid_s not in entries_by_id:
                missing.append(eid_s)
                errors.append(_issue(
                    "claim_missing_id", label + ".evidence_ids",
                    "引用了不存在的证据 id",
                    value=eid_s or None,
                ))
        for eid in eids:
            eid_s = _str(eid).strip()
            ev = entries_by_id.get(eid_s)
            if ev is not None:
                excerpts.append(_str(ev.get("excerpt")))
        blob = "\n".join(excerpts)
        if missing and not excerpts:
            # nothing to check against
            continue
        for n in extract_numbers(text):
            if n not in extract_numbers(blob):
                errors.append(_issue(
                    "claim_number_missing", label,
                    "数字「%s」未在所引摘录中出现" % n,
                    value=n,
                ))
        for d in extract_dates(text):
            if not atom_in_excerpts(d, blob):
                errors.append(_issue(
                    "claim_date_missing", label,
                    "日期「%s」未在所引摘录中出现" % d,
                    value=d,
                ))
        for co in extract_companies(text):
            if not atom_in_excerpts(co, blob):
                errors.append(_issue(
                    "claim_company_missing", label,
                    "公司名「%s」未在所引摘录中出现" % co,
                    value=co,
                ))
        for title in extract_titles(text):
            if not atom_in_excerpts(title, blob):
                errors.append(_issue(
                    "claim_title_missing", label,
                    "职位名「%s」未在所引摘录中出现" % title,
                    value=title,
                ))
        secret_kind = _looks_secret(text)
        if secret_kind:
            warnings.append(_issue(
                "secret_pattern", label,
                "可能包含敏感信息，已省略原文；请删除并在 unsupported 中注明“已删除敏感信息”",
                kind=secret_kind,
            ))

    for i, gap in enumerate(unsupported):
        path = "unsupported[%d]" % i
        if not isinstance(gap, dict):
            errors.append(_issue("unsupported_not_object", path, "unsupported 项必须是对象"))
            continue
        if not _str(gap.get("text")).strip():
            errors.append(_issue("unsupported_empty_text", path + ".text", "须说明缺失的内容"))
        secret_kind = _looks_secret(_str(gap.get("text")))
        if secret_kind:
            warnings.append(_issue(
                "secret_pattern", path,
                "可能包含敏感信息，已省略原文；请删除并在 unsupported 中注明“已删除敏感信息”",
                kind=secret_kind,
            ))

    ok = not errors
    return _result(ok, errors, warnings, counts, usable_ids, failed_ids)


def _result(ok, errors, warnings, counts, usable_ids, failed_ids) -> dict:
    return {
        "ok": ok,
        "errors": errors,
        "warnings": warnings,
        "entry_counts": counts,
        "usable_entry_ids": usable_ids,
        "failed_entry_ids": failed_ids,
    }


def validate_file(path: str) -> dict:
    try:
        with open(path, "r", encoding="utf-8") as f:
            raw = f.read()
    except OSError as e:
        return _result(False, [_issue("file_unreadable", path, "无法读取文件：%s" % e)], [], empty_counts(), [], [])
    try:
        obj = json.loads(raw)
    except json.JSONDecodeError as e:
        return _result(False, [_issue("invalid_json", path, "不是合法 JSON：%s" % e)], [], empty_counts(), [], [])
    return validate_archive(obj)


def format_report(result: dict, source: str = "archive.json") -> str:
    errors = result.get("errors") or []
    warnings = result.get("warnings") or []
    counts = result.get("entry_counts") or empty_counts()
    lines = [
        "%s: %d error%s, %d warning%s"
        % (source, len(errors), "" if len(errors) == 1 else "s",
           len(warnings), "" if len(warnings) == 1 else "s"),
        "",
    ]
    if errors:
        lines.append("errors:")
        for e in errors:
            lines.append("  [%s] %s: %s" % (e.get("code"), e.get("path"), e.get("message")))
        lines.append("")
    if warnings:
        lines.append("warnings:")
        for w in warnings:
            lines.append("  [%s] %s: %s" % (w.get("code"), w.get("path"), w.get("message")))
        lines.append("")
    by = counts.get("by_level") or {}
    usable_by = counts.get("usable_by_level") or {}
    lines.append(
        "entry_counts: total=%s usable=%s  by_level verified=%s source_linked=%s self_declared=%s  "
        "usable_by_level verified=%s source_linked=%s self_declared=%s"
        % (
            counts.get("total", 0), counts.get("usable", 0),
            by.get("verified", 0), by.get("source_linked", 0), by.get("self_declared", 0),
            usable_by.get("verified", 0), usable_by.get("source_linked", 0), usable_by.get("self_declared", 0),
        )
    )
    if result.get("ok"):
        lines.append("status: pass")
    else:
        lines.append("status: fail")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in ("-h", "--help"):
        sys.stdout.write(
            "Usage: python archive_validator.py archive.json\n"
            "Deterministic checks only; warnings are kept, errors must be fixed.\n"
        )
        return 0 if args and args[0] in ("-h", "--help") else 2
    path = args[0]
    result = validate_file(path)
    sys.stdout.write(format_report(result, path))
    if any(e.get("code") == "file_unreadable" for e in result.get("errors") or []):
        return 2
    if any(e.get("code") == "invalid_json" for e in result.get("errors") or []):
        return 2
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
