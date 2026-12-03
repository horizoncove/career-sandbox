"""
Career Sandbox 档案校验器 v0.2
对候选人 agent 生成的档案（archive.json）做确定性检查。
只检查结构与数字一致性，不判断内容真假。

v0.2 变化：数字比较改为「规范化数值」比较，支持中英文与多种写法：
  180万 / 1.8M / 1,800,000 / 1800000 视为同一个数
  5万QPS 与 50000 QPS 视为同一个数
  40% 与 40 不视为相等（百分比必须与百分比匹配）
  原文有单位而结论无单位（或反之）时视为兼容；两边单位都有且不同则不兼容

用法：python archive_validator.py archive.json
"""
import json, re, sys
from decimal import Decimal, InvalidOperation

LEVELS = {"verified", "source_linked", "self_declared"}
ENTRY_TYPES = {"project", "role", "education", "publication", "award", "metric", "other"}
MAX_EXCERPT = 300

# 量级词：乘以倍数
SCALE = {
    "万": Decimal("1e4"), "亿": Decimal("1e8"), "千": Decimal("1e3"), "百": Decimal("1e2"),
    "k": Decimal("1e3"), "m": Decimal("1e6"), "mm": Decimal("1e6"), "b": Decimal("1e9"), "bn": Decimal("1e9"),
}
# 计量单位词：不改变数值，只参与维度比较
UNITS = ["%", "ms", "qps", "tps", "gb", "tb", "mb", "x", "秒", "小时", "人", "个", "次", "倍"]
SCALE_TOKENS = sorted(SCALE.keys(), key=len, reverse=True)
UNIT_TOKENS = sorted(UNITS, key=len, reverse=True)
NUM_RE = re.compile(
    r"(?<![A-Za-z0-9.])"
    r"(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
    r"\s*"
    r"(" + "|".join(re.escape(s) for s in SCALE_TOKENS) + r")?"
    r"\s*"
    r"(" + "|".join(re.escape(u) for u in UNIT_TOKENS) + r")?"
    r"(?![A-Za-z0-9])",
    re.IGNORECASE,
)

def canonical(num_str, scale, unit):
    """返回 (规范化数值, 维度)。维度为 None 表示原文没有单位，可与任何维度兼容。"""
    try:
        value = Decimal(num_str.replace(",", ""))
    except InvalidOperation:
        return None
    if scale:
        value *= SCALE[scale.lower()]
    dim = unit.lower() if unit else None
    return (value.normalize(), dim)

def compatible(a, b):
    """两个维度是否可以比较。百分比必须与百分比匹配；两边都有单位时单位必须相同。"""
    ad, bd = a, b
    if "%" in (ad, bd):
        return ad == bd
    if ad is None or bd is None:
        return True
    return ad == bd

def extract_quantities(text):
    out = []
    for m in NUM_RE.finditer(text or ""):
        q = canonical(m.group(1), m.group(2), m.group(3))
        if q:
            out.append((m.group(0).strip(), q))
    return out

def quantity_in(claim_q, excerpts):
    cv, cd = claim_q
    for ex in excerpts:
        for _, (ev, ed) in extract_quantities(ex):
            if ev == cv and compatible(cd, ed):
                return True
    return False

def check(archive):
    errors, warnings = [], []
    entries = archive.get("entries", [])
    ids, by_id = set(), {}
    for i, e in enumerate(entries):
        p = f"entries[{i}]"
        eid = e.get("id")
        if not eid or not eid.startswith("ev_"):
            errors.append(f"{p}: id 必须以 ev_ 开头")
        elif eid in ids:
            errors.append(f"{p}: id 重复 {eid}")
        ids.add(eid); by_id[eid] = e
        if e.get("type") not in ENTRY_TYPES:
            errors.append(f"{p}: type 非法 ({', '.join(sorted(ENTRY_TYPES))})")
        lvl = e.get("level")
        if lvl not in LEVELS:
            errors.append(f"{p}: level 必须是 {sorted(LEVELS)}")
        src, excerpt = e.get("source"), e.get("excerpt", "")
        if lvl in ("source_linked", "verified") and not src:
            errors.append(f"{p}: {lvl} 必须提供 source")
        if lvl in ("verified", "source_linked") and not excerpt:
            errors.append(f"{p}: 有来源的条目必须附 excerpt 原文摘录")
        if lvl == "self_declared":
            warnings.append(f"{eid}: 仅自我声明，凭证中将标注为未经佐证")
        if len(excerpt) > MAX_EXCERPT:
            errors.append(f"{p}: excerpt 超过 {MAX_EXCERPT} 字符")
        if not e.get("text"):
            errors.append(f"{p}: text 不能为空")

    for j, c in enumerate(archive.get("claims", [])):
        p = f"claims[{j}]"
        refs = c.get("evidence_ids", [])
        if not refs:
            errors.append(f"{p}: 每条 claim 必须引用至少一个 evidence_id，否则放入 unsupported")
        missing = [r for r in refs if r not in by_id]
        for r in missing:
            errors.append(f"{p}: 引用了不存在的证据 {r}")
        excerpts = [by_id[r].get("excerpt", "") for r in refs if r in by_id]
        for raw, q in extract_quantities(c.get("text", "")):
            if not quantity_in(q, excerpts):
                errors.append(f"{p}: 数字「{raw}」在所引证据的原文摘录中找不到（已按规范化数值比较）")

    for k, u in enumerate(archive.get("unsupported", [])):
        if not u.get("text"):
            errors.append(f"unsupported[{k}]: text 不能为空")

    return {"ok": not errors, "entries": len(entries),
            "claims": len(archive.get("claims", [])), "errors": errors, "warnings": warnings}

if __name__ == "__main__":
    data = json.load(open(sys.argv[1], encoding="utf-8"))
    result = check(data)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    sys.exit(0 if result["ok"] else 1)
