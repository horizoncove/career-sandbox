# -*- coding: utf-8 -*-
"""Employer survey: public form, storage in data/app.db, CSV export via CLI.

Question wording lives here and must match docs/employer-survey.md verbatim.
No third-party dependencies. No IP in plain text, no contact in public output.
"""
from __future__ import annotations

import hashlib
import json
import re
import secrets
import sqlite3
import time

# ---------------------------------------------------------------- schema bits
EARLY_VALUES = ("6m+", "never")          # A3 选这两项可提前结束
STATUS_COMPLETE = "complete"
STATUS_EARLY = "early"
MAX_TEXT = 64
CONTACT_MAX = 64
RATE_LIMIT = 5                            # 每 IP 10 分钟最多 5 次
RATE_WINDOW = 600
HONEYPOT_FIELD = "website"


def _o(v, zh, en):
    return {"v": v, "zh": zh, "en": en}


def _single(qid, zh, en, opts, required=True):
    return {"id": qid, "type": "single", "zh": zh, "en": en,
            "required": required, "options": opts}


def _multi(qid, zh, en, opts, required=False):
    return {"id": qid, "type": "multi", "zh": zh, "en": en,
            "required": required, "options": opts}


def _scale(qid, zh, en, required=True):
    return {"id": qid, "type": "scale", "zh": zh, "en": en,
            "required": required, "min": 1, "max": 5}


def _text(qid, zh, en, required=False, maxlen=MAX_TEXT):
    return {"id": qid, "type": "text", "zh": zh, "en": en,
            "required": required, "maxlen": maxlen}


def _table(qid, zh, en, required=True):
    return {"id": qid, "type": "table", "zh": zh, "en": en, "required": required,
            "use_options": [_o("yes", "在用", "In use"), _o("no", "不用", "Not used"),
                            _o("sometimes", "偶尔用", "Occasionally")],
            "cost_options": [_o("low", "低", "Low"), _o("mid", "中", "Medium"),
                             _o("high", "高", "High"), _o("unknown", "说不清", "Not sure")],
            "score_min": 1, "score_max": 5}


SECTIONS = [
    {"id": "A", "zh": "A 基本信息", "en": "A. About you", "questions": [
        _single("A1", "公司规模", "Company size", [
            _o("1-10", "1–10 人", "1–10"),
            _o("11-50", "11–50 人", "11–50"),
            _o("51-200", "51–200 人", "51–200"),
            _o("201-1000", "201–1000 人", "201–1000"),
            _o("1000+", "1000 人以上", "1000+"),
        ]),
        _single("A2", "所属行业", "Industry", [
            _o("it", "软件与互联网", "Software / internet"),
            _o("mfg", "制造业", "Manufacturing"),
            _o("retail", "商贸与零售", "Trade / retail"),
            _o("property", "物业与园区运营", "Property / park operations"),
            _o("service", "专业服务（法律·财税·咨询）", "Professional services"),
            _o("other", "其他", "Other"),
        ]),
        _single("A3", "最近一次为技术岗招人是什么时候", "When did you last hire for a tech role?", [
            _o("3m", "3 个月内", "Within 3 months"),
            _o("3-6m", "3–6 个月", "3–6 months ago"),
            _o("6m+", "半年以上", "More than 6 months ago"),
            _o("never", "没招过", "Never"),
        ]),
        _multi("A4", "常招的岗位（可多选）", "Roles you usually hire (multi-select)", [
            _o("backend", "后端", "Backend"),
            _o("frontend", "前端", "Frontend"),
            _o("fullstack", "全栈", "Full stack"),
            _o("data", "数据", "Data"),
            _o("ai", "AI · Agent 工程", "AI / Agent engineering"),
            _o("other", "其他", "Other"),
        ]),
    ]},
    {"id": "B", "zh": "B 招聘现状", "en": "B. How hiring goes today", "questions": [
        _single("B1", "从发布岗位到人入职，平均要多久", "Average time from posting to start date", [
            _o("2w", "两周内", "Within 2 weeks"),
            _o("1m", "一个月内", "Within a month"),
            _o("1-3m", "一到三个月", "1–3 months"),
            _o("3m+", "三个月以上", "More than 3 months"),
            _o("unknown", "说不清", "Not sure"),
        ]),
        _single("B2", "哪一步最耗精力", "Which step takes the most effort", [
            _o("jd", "写 JD", "Writing the JD"),
            _o("screen", "筛简历", "Screening resumes"),
            _o("first", "初面沟通", "First-round calls"),
            _o("tech", "出题与技术面", "Tests and technical interviews"),
            _o("offer", "谈薪发 offer", "Offer negotiation"),
        ]),
        _single("B3", "收到的简历里，「写得比实际好」的大概占多少",
                "Share of resumes that read better than the candidate really is", [
                    _o("none", "几乎没有", "Almost none"),
                    _o("30", "三成左右", "About 30%"),
                    _o("50", "一半左右", "About half"),
                    _o("70", "七成以上", "Over 70%"),
                    _o("unknown", "说不清", "Not sure"),
                ]),
        _multi("B4", "简历注水，一般是怎么发现的（可多选）",
               "How do you usually notice an inflated resume? (multi-select)", [
                   _o("probe", "面试追问细节", "Probing details in interviews"),
                   _o("task", "现场出题", "On-the-spot tasks"),
                   _o("bg", "背调", "Reference checks"),
                   _o("probation", "试用期才发现", "Only during probation"),
                   _o("never", "基本发现不了", "Rarely notice"),
               ]),
    ]},
    {"id": "C", "zh": "C 现有的验证手段", "en": "C. How you verify today", "questions": [
        _table("C1", "简历初筛", "Resume screening"),
        _table("C2", "在线笔试题", "Online written test"),
        _table("C3", "现场白板", "On-site whiteboard"),
        _table("C4", "带回家的项目", "Take-home project"),
        _table("C5", "背调", "Reference check"),
        _table("C6", "试用期观察", "Probation observation"),
    ]},
    {"id": "D", "zh": "D 对证据型凭证的看法（1–5 分）", "en": "D. Views on evidence-based credentials (1–5)", "questions": [
        _scale("D1", "我愿意让候选人在限时实操里带自己的 AI 进场",
               "I would let candidates bring their own AI into a timed task"),
        _scale("D2", "一份能逐句回到原文的证据档案，比一份漂亮简历更可信",
               "An archive that traces every line to its source beats a polished resume"),
        _scale("D3", "只要过程可查，我能接受候选人用自己的 agent 整理材料",
               "I accept a candidate using their own agent, as long as the process is auditable"),
        _scale("D4", "我愿意把「公开验真卡」作为初筛依据之一",
               "I would use a public verification card as one screening input"),
        _scale("D5", "相比笔试分数，我更看重候选人留下的原始材料",
               "Original materials matter more to me than written test scores"),
        _scale("D6", "我担心这类流程会加重面试官的工作量",
               "I worry this kind of process adds load on interviewers"),
        _scale("D7", "我担心候选人用 AI 代做，反而更难判断",
               "I worry candidates use AI to fake the work, making judgement harder"),
    ]},
    {"id": "E", "zh": "E 采购与决策", "en": "E. Buying and decisions", "questions": [
        _single("E1", "这类工具谁拍板", "Who signs off on tools like this", [
            _o("me", "我自己", "Me"),
            _o("tech", "技术负责人", "Tech lead"),
            _o("hr", "HR 负责人", "HR lead"),
            _o("boss", "老板", "The boss"),
            _o("unknown", "说不清", "Not sure"),
        ]),
        _single("E2", "现在每年花在招聘上的外部费用", "Annual external spend on recruiting", [
            _o("none", "几乎没有", "Almost none"),
            _o("lt1w", "一万以内", "Under 10k CNY"),
            _o("1-5w", "一到五万", "10k–50k CNY"),
            _o("5w+", "五万以上", "Over 50k CNY"),
            _o("unknown", "说不清", "Not sure"),
        ]),
        _multi("E3", "愿意为什么付费（可多选）", "What would you pay for? (multi-select)", [
            _o("exam", "出题与评分", "Test authoring and scoring"),
            _o("verify", "简历真实性核验", "Resume authenticity checks"),
            _o("training", "面试官培训", "Interviewer training"),
            _o("outsource", "招聘流程外包", "Recruiting process outsourcing"),
            _o("none", "都不愿意", "None of these"),
        ]),
        _single("E4", "单个岗位可接受的验证类支出", "Acceptable verification spend per role", [
            _o("lt100", "100 元以内", "Under 100 CNY"),
            _o("100-500", "100–500 元", "100–500 CNY"),
            _o("500-2000", "500–2000 元", "500–2000 CNY"),
            _o("free", "只接受免费", "Free only"),
            _o("unknown", "说不清", "Not sure"),
        ]),
    ]},
    {"id": "F", "zh": "F 联系方式", "en": "F. Contact", "questions": [
        _text("F1", "怎么称呼你", "What should we call you", maxlen=24),
        _text("F2", "公司或团队名称", "Company or team name", maxlen=40),
        _text("F3", "联系方式（微信号／邮箱／手机，任填其一）",
              "Contact (WeChat / email / phone, any one)", maxlen=CONTACT_MAX),
        _single("F4", "是否愿意接受 20 分钟深访", "Open to a 20-minute follow-up interview", [
            _o("yes", "愿意", "Yes"),
            _o("maybe", "看时间", "Depends on timing"),
            _o("no", "不愿意", "No"),
        ]),
    ]},
]

QUESTIONS = [q for s in SECTIONS for q in s["questions"]]
BY_ID = {q["id"]: q for q in QUESTIONS}
CONTACT_ID = "F3"
CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


# ---------------------------------------------------------------- i18n bridge
def _label(q):
    """题目在 i18n 里用的键名。"""
    return "sv_" + q["id"].lower()


def i18n_strings() -> dict:
    """供 i18n._S 合并：(zh, en, ja, ko) 四元组，英译同时用于日韩兜底。"""
    out = {
        "title_survey": ("招聘方需求调研 — Career Sandbox",
                         "Employer survey — Career Sandbox",
                         "採用担当者アンケート — Career Sandbox",
                         "채용 담당자 설문 — Career Sandbox"),
        "title_survey_h": ("招聘方需求调研", "Employer survey",
                           "採用担当者アンケート", "채용 담당자 설문"),
        "sv_kicker": ("招聘方调研 · SURVEY", "EMPLOYER SURVEY · 3 MIN",
                      "採用担当者アンケート · 3 分", "채용 담당자 설문 · 3분"),
        "sv_intro": ("在招技术岗的话，这 3 分钟的回答会直接变成我们下一步做的东西。填完即提交，不需要注册。",
                     "If you hire for tech roles, three minutes here shapes what we build next. Submit straight away, no account needed.",
                     "技術職を採用しているなら、この 3 分の回答が次に作るものに直結します。登録は不要です。",
                     "기술 직무를 채용한다면 이 3분의 답변이 다음 제품에 반영됩니다. 가입은 필요 없습니다."),
        "sv_section_A": ("A 基本信息", "A. About you", "A. 基本情報", "A. 기본 정보"),
        "sv_section_B": ("B 招聘现状", "B. How hiring goes today", "B. 採用の現状", "B. 채용 현황"),
        "sv_section_C": ("C 现有的验证手段", "C. How you verify today", "C. 現在の見極め方法", "C. 현재 검증 방식"),
        "sv_section_D": ("D 对证据型凭证的看法（1–5 分）", "D. Views on evidence-based credentials (1–5)",
                         "D. 証拠ベースの資格に対する考え（1–5）", "D. 증거 기반 검증에 대한 생각 (1–5)"),
        "sv_section_E": ("E 采购与决策", "E. Buying and decisions", "E. 購買と意思決定", "E. 구매와 의사결정"),
        "sv_section_F": ("F 联系方式", "F. Contact", "F. 連絡先", "F. 연락처"),
        "sv_submit": ("提交", "Submit", "送信", "제출"),
        "sv_required": ("必填", "Required", "必須", "필수"),
        "sv_optional": ("选填", "Optional", "任意", "선택"),
        "sv_early": ("选「半年以上」或「没招过」的话，可以直接提交结束，不用往下填。",
                     "If you picked “more than 6 months” or “never”, you can submit right here — no need to continue.",
                     "「半年以上」または「採用経験なし」を選んだ場合、ここで送信して終了できます。",
                     "‘6개월 이상’ 또는 ‘채용 경험 없음’을 고르셨다면 여기서 제출하고 끝내셔도 됩니다."),
        "sv_scale_hint": ("1 完全不同意 — 5 完全同意", "1 strongly disagree — 5 strongly agree",
                          "1 まったく同意しない — 5 強く同意する", "1 전혀 동의하지 않음 — 5 매우 동의함"),
        "sv_table_use": ("用不用", "In use", "使うか", "사용 여부"),
        "sv_table_cost": ("单次成本", "Cost per run", "1 回のコスト", "1회 비용"),
        "sv_table_score": ("能看出真实水平吗（1–5）", "Does it reveal real skill? (1–5)",
                           "実力を見抜けるか（1–5）", "실력을 볼 수 있는가 (1–5)"),
        "sv_contact_note": ("联系方式只用于回访，不会出现在任何公开页面或报告里。",
                            "Contact details are only used to follow up. They never appear on public pages or reports.",
                            "連絡先はフォローアップのみに使い、公開ページやレポートには出しません。",
                            "연락처는 후속 연락에만 사용하며 공개 페이지나 보고서에 표시되지 않습니다."),
        "sv_err_required": ("有必填题没填", "Some required questions are unanswered",
                            "必須項目が未入力です", "필수 문항이 비어 있습니다"),
        "sv_err_submit": ("提交失败，你填的内容都还在，可以再试一次。",
                          "Submit failed. Your answers are still here — please try again.",
                          "送信に失敗しました。入力内容は残っているので、もう一度お試しください。",
                          "제출에 실패했습니다. 작성한 내용은 그대로 있으니 다시 시도해 주세요."),
        "sv_thanks_h": ("收到了，谢谢", "Got it — thank you",
                        "受け取りました。ありがとうございます", "잘 받았습니다. 감사합니다"),
        "sv_thanks_p": ("我们会按行业和规模归类这批回答，用来改下一步的产品。需要回访的话会通过你留的联系方式联系。",
                        "We group answers by industry and size to decide what to build next. If we need a follow-up, we use the contact you left.",
                        "業種と規模で分類し、次の開発に使います。必要なら記入いただいた連絡先にご連絡します。",
                        "업종과 규모로 분류해 다음 개발에 사용합니다. 필요하면 남겨주신 연락처로 연락드립니다."),
        "sv_back_home": ("回首页", "Back to home", "ホームへ", "홈으로"),
        "sv_early_badge": ("提前结束", "Ended early", "早期終了", "조기 종료"),
        "sv_honeypot": ("提交无效", "Invalid submission", "無効な送信", "잘못된 제출"),
    }
    for q in QUESTIONS:
        out[_label(q)] = (q["zh"], q["en"], q["en"], q["en"])
        if q["type"] in ("single", "multi", "table"):
            opts = q.get("options") or q.get("use_options") or []
            for o in opts:
                out[f"{_label(q)}_{o['v']}"] = (o["zh"], o["en"], o["en"], o["en"])
    out["sv_c1_use"] = ("用不用", "In use", "使うか", "사용 여부")
    return out


# ---------------------------------------------------------------- schema
def init_schema(c: sqlite3.Connection) -> None:
    c.executescript("""
CREATE TABLE IF NOT EXISTS survey_responses(
  id TEXT PRIMARY KEY,
  created_at TEXT NOT NULL,
  lang TEXT NOT NULL DEFAULT 'zh',
  status TEXT NOT NULL DEFAULT 'complete',
  answers TEXT NOT NULL DEFAULT '{}',
  contact TEXT NOT NULL DEFAULT '',
  ip_hash TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_survey_created ON survey_responses(created_at);
""")


def _ts() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())


def _clean_text(value, maxlen: int) -> str:
    s = CONTROL_RE.sub("", str(value or ""))
    s = re.sub(r"\s+", " ", s).strip()
    return s[:maxlen]


def _opts(q) -> dict:
    return {o["v"]: o for o in (q.get("options") or q.get("use_options") or [])}


def _check_single(q, raw, errors, early):
    v = str(raw or "").strip()
    if not v:
        if q["required"] and not early:
            errors.append(q["id"])
        return ""
    if v not in _opts(q):
        errors.append(q["id"])
        return ""
    return v


def _check_multi(q, raw, errors, early):
    vals = raw if isinstance(raw, list) else []
    valid = [str(v) for v in vals if str(v) in _opts(q)]
    if q["required"] and not valid and not early:
        errors.append(q["id"])
    return valid


def _check_scale(q, raw, errors, early):
    if raw in (None, "", []):
        if q["required"] and not early:
            errors.append(q["id"])
        return ""
    try:
        n = int(raw)
    except (TypeError, ValueError):
        errors.append(q["id"])
        return ""
    if n < q["min"] or n > q["max"]:
        errors.append(q["id"])
        return ""
    return n


def _check_table(q, raw, errors, early):
    raw = raw if isinstance(raw, dict) else {}
    use = str(raw.get("use") or "").strip()
    cost = str(raw.get("cost") or "").strip()
    score = raw.get("score")
    if use not in {o["v"] for o in q["use_options"]}:
        if q["required"] and not early:
            errors.append(q["id"])
        use = ""
    if cost and cost not in {o["v"] for o in q["cost_options"]}:
        errors.append(q["id"])
        cost = ""
    if score in (None, "", []):
        score = ""
    else:
        try:
            n = int(score)
            if n < q["score_min"] or n > q["score_max"]:
                raise ValueError
            score = n
        except (TypeError, ValueError):
            errors.append(q["id"])
            score = ""
    return {"use": use, "cost": cost, "score": score}


def _check_text(q, raw, errors, early):
    s = _clean_text(raw, q.get("maxlen") or MAX_TEXT)
    if q["required"] and not s and not early:
        errors.append(q["id"])
    return s


def validate(payload) -> tuple[dict, list]:
    """返回 (data, errors)；data 里 contact 已从 answers 拆出。"""
    payload = payload if isinstance(payload, dict) else {}
    errors: list[str] = []
    a3_raw = str(payload.get("A3") or "").strip()
    early = a3_raw in EARLY_VALUES
    answers: dict = {}
    for q in QUESTIONS:
        raw = payload.get(q["id"])
        kind = q["type"]
        if kind == "single":
            answers[q["id"]] = _check_single(q, raw, errors, early)
        elif kind == "multi":
            answers[q["id"]] = _check_multi(q, raw, errors, early)
        elif kind == "scale":
            answers[q["id"]] = _check_scale(q, raw, errors, early)
        elif kind == "table":
            answers[q["id"]] = _check_table(q, raw, errors, early)
        else:
            answers[q["id"]] = _check_text(q, raw, errors, early)
    contact = answers.pop(CONTACT_ID, "")
    seen, ordered = set(), []
    for e in errors:
        if e not in seen:
            seen.add(e)
            ordered.append(e)
    return {"answers": answers, "contact": contact,
            "status": STATUS_EARLY if early else STATUS_COMPLETE}, ordered


def add(c: sqlite3.Connection, payload, lang: str = "zh", ip_hash: str = "") -> dict:
    data, errors = validate(payload)
    if errors:
        raise ValueError({"fields": errors})
    rid = "sv_" + secrets.token_hex(8)
    c.execute(
        "INSERT INTO survey_responses(id,created_at,lang,status,answers,contact,ip_hash) "
        "VALUES(?,?,?,?,?,?,?)",
        (rid, _ts(), lang if lang in ("zh", "en", "ja", "ko") else "zh",
         data["status"], json.dumps(data["answers"], ensure_ascii=False, sort_keys=True),
         data["contact"], ip_hash),
    )
    return {"ok": True, "id": rid, "status": data["status"]}


# ---------------------------------------------------------------- CSV export
def csv_columns() -> list[str]:
    cols = ["id", "created_at", "lang", "status"]
    for q in QUESTIONS:
        if q["type"] == "table":
            cols += [q["id"] + "_use", q["id"] + "_cost", q["id"] + "_score"]
        else:
            cols.append(q["id"])
    return cols


def _label_of(q, value) -> str:
    if value in ("", None, []):
        return ""
    options = {o["v"]: o["zh"] for o in (q.get("options") or [])}
    if q["type"] == "multi":
        return ";".join(options.get(v, v) for v in value)
    if q["type"] == "table":
        use = {o["v"]: o["zh"] for o in q["use_options"]}.get(value.get("use"), "")
        cost = {o["v"]: o["zh"] for o in q["cost_options"]}.get(value.get("cost"), "")
        score = value.get("score")
        return use, cost, score
    return options.get(value, value)


def csv_row(row: dict) -> list:
    try:
        answers = json.loads(row.get("answers") or "{}")
    except (TypeError, ValueError):
        answers = {}
    out = [row.get("id", ""), row.get("created_at", ""),
           row.get("lang", ""), row.get("status", "")]
    for q in QUESTIONS:
        val = answers.get(q["id"])
        if q["type"] == "table":
            use, cost, score = _label_of(q, val or {})
            out += [use, cost, score]
        elif q["id"] == CONTACT_ID:
            out.append(row.get("contact", ""))
        else:
            out.append(_label_of(q, val))
    return out


def export_rows(c: sqlite3.Connection) -> list[list]:
    rows = c.execute(
        "SELECT id,created_at,lang,status,answers,contact FROM survey_responses "
        "ORDER BY created_at ASC, rowid ASC").fetchall()
    return [csv_row(dict(r)) for r in rows]


# ---------------------------------------------------------------- http
def handle_http(handler) -> bool:
    """挂到 app.Handler 上：POST /api/v1/survey。"""
    if handler._path() != "/api/v1/survey" or handler.command != "POST":
        return False
    _submit(handler)
    # _json writes the response but returns None. Stop dispatch here rather
    # than sending a second, unrelated 404 from the exam router.
    return True


def _submit(handler) -> None:
    import app

    if not app.rate_ok(handler._ip(), RATE_LIMIT, RATE_WINDOW):
        return handler._json({"error": "提交太频繁，稍后再试"}, 429)
    body = handler._body()
    if isinstance(body, dict) and str(body.get(HONEYPOT_FIELD) or "").strip():
        return handler._json({"error": "提交无效"}, 400)
    lang = str((body or {}).get("lang") or "zh").strip().lower()[:2] if isinstance(body, dict) else "zh"
    ip_hash = hashlib.sha256(handler._ip().encode("utf-8", "ignore")).hexdigest()[:16]
    with app.db() as c:
        try:
            out = add(c, body, lang=lang, ip_hash=ip_hash)
        except ValueError as e:
            info = e.args[0] if e.args else {}
            fields = info.get("fields", []) if isinstance(info, dict) else []
            return handler._json({"error": "有必填题没填或取值不合法", "fields": fields}, 400)
        # 先落盘再回响应：否则客户端拿到 200 后立刻查询可能读不到这一行。
        c.commit()
    return handler._json(out)
