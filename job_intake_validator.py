"""
企业岗位上传校验器 v0.1（海外版）
只做结构、枚举和风险关键词的确定性检查；风险命中一律转人工审核，不自动拒绝。
用法：python job_intake_validator.py job.json
"""
import json, re, sys
from datetime import date, datetime, timezone

ROLE_FAMILIES = {"software_engineering"}
SUBFAMILIES = {"backend", "frontend", "fullstack", "data_engineering"}
EMPLOYMENT = {"full_time", "part_time", "contract", "internship"}
SENIORITY = {"junior", "mid", "senior", "staff_plus", "unspecified"}
REMOTE = {"onsite", "hybrid", "remote"}
ATTEST_KEYS = ["is_authorized", "accurate_to_best_knowledge", "no_discriminatory_criteria",
               "consent_to_assessment_use", "understands_no_automated_hiring_decision"]

# 辅助检测：命中只转人工审核，列表需法律顾问确认后维护
RISK_PATTERNS = [
    r"under\s+\d{2}", r"\bmax(imum)?\s+age\b", r"\byoung\b", r"\bdigital native\b",
    r"\bmale\b", r"\bfemale\b", r"\bgender\b", r"\bmarried\b", r"\bpregnan", r"\bchildren\b",
    r"\bnationality\b", r"\bcitizens? only\b", r"\bchristian\b", r"\bmuslim\b",
    r"\d{2}\s*岁以下", r"男性", r"女性", r"已婚", r"婚育",
]
RISK_RE = re.compile("|".join(RISK_PATTERNS), re.IGNORECASE)

def check(job, today=None):
    today = today or date.today()
    errors, flags = [], []

    def req(key):
        v = job.get(key)
        if v in (None, "", [], {}):
            errors.append(f"缺少必填字段 {key}")
        return v

    for k in ["company_domain", "company_name", "title", "role_family", "role_subfamily",
              "location", "employment_type", "seniority", "description", "responsibilities",
              "requirements", "posted_at", "attestation"]:
        req(k)

    if job.get("role_family") and job["role_family"] not in ROLE_FAMILIES:
        errors.append("role_family 首期仅支持 software_engineering")
    if job.get("role_subfamily") and job["role_subfamily"] not in SUBFAMILIES:
        errors.append("role_subfamily 不在允许范围")
    if job.get("employment_type") and job["employment_type"] not in EMPLOYMENT:
        errors.append("employment_type 非法")
    if job.get("seniority") and job["seniority"] not in SENIORITY:
        errors.append("seniority 非法")
    loc = job.get("location") or {}
    if loc and loc.get("remote") not in REMOTE:
        errors.append("location.remote 非法")
    if loc and not loc.get("country"):
        errors.append("location.country 必填")

    if len(job.get("title", "")) > 120:
        errors.append("title 超过 120 字符")
    if len(job.get("description", "")) > 10000:
        errors.append("description 超过 10000 字符")
    for field in ["responsibilities", "requirements"]:
        items = job.get(field) or []
        if isinstance(items, list):
            for i, t in enumerate(items):
                if len(t) > 300:
                    errors.append(f"{field}[{i}] 超过 300 字符")

    att = job.get("attestation") or {}
    for k in ATTEST_KEYS:
        if att.get(k) is not True:
            errors.append(f"attestation.{k} 必须为 true")
    if not att.get("signed_by") or not att.get("signed_at"):
        errors.append("attestation 缺少 signed_by 或 signed_at")

    domain = (job.get("company_domain") or "").lower()
    free = {"gmail.com", "outlook.com", "hotmail.com", "yahoo.com", "qq.com", "163.com", "126.com"}
    if domain in free:
        errors.append("company_domain 不能是免费邮箱域名")
    src = job.get("source_url")
    if src and domain:
        host = re.sub(r"^https?://", "", src).split("/")[0].lower()
        if not (host == domain or host.endswith("." + domain)):
            flags.append("source_url 域名与 company_domain 不一致，需人工核对")

    text = " ".join([job.get("description", "")] + (job.get("requirements") or []) +
                    (job.get("responsibilities") or []))
    hits = sorted(set(m.group(0) for m in RISK_RE.finditer(text)))
    if hits:
        flags.append(f"命中风险关键词 {hits}，进入人工审核优先队列")

    try:
        posted = date.fromisoformat(str(job.get("posted_at")))
        if (today - posted).days > 90:
            flags.append("posted_at 超过 90 天，状态应为 stale，需企业重新确认")
    except (TypeError, ValueError):
        errors.append("posted_at 格式应为 YYYY-MM-DD")

    status = "rejected_by_validation" if errors else ("needs_review" if flags else "submitted_ok")
    return {"status": status, "errors": errors, "flags": flags}

if __name__ == "__main__":
    job = json.load(open(sys.argv[1], encoding="utf-8"))
    result = check(job)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    sys.exit(1 if result["errors"] else 0)
