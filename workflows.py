"""Private pair work samples. Only the sandbox's synthetic ticket data is in scope."""
from __future__ import annotations

import json
import secrets

import exam_protocol
import seeker_archive
import setup_codes
import standard_jobs


VERSION = "shop-bookings-v2"
DEFAULT = {"points": {"inbox": 20, "ledger": 35, "callbacks": 25, "summary": 20}, "minutes": 15}
BRIEF = (
    "小店同时接收网页和电话预约，经常漏单。请根据当天按先后排列的事件，交一份可供店员接班的记录。"
    "同一单号首次预约有效，重发忽略；每个时段只能接一单，冲突单进回访队列，不自动补位。"
    "改期到空闲时段后，原时段立即释放；取消也释放时段。回访时限从冲突发生算起。"
    "所有数据均为模拟，不联系真实客户。"
)
# A work sample can exercise part of a standard requirement, not certify the whole job.
STAGES = {
    "inbox": ("归集订单", "按首次预约顺序列出全部单号，含冲突和后来取消的单，去重。", "se-data", "SE-01"),
    "ledger": ("核对排期", "提交时段 → 占用单号表。改期后新预约生效、旧时段可再订，不超订、不留取消单。", "se-backend", "SE-01"),
    "callbacks": ("异常回访", "仅给冲突单安排回访：单号 → 计划等待分钟数，不超过约定时限。", "se-agent", "SE-05"),
    "summary": ("交接对账", "列出最终有效、待回访、已取消的单数，能和事件流水核对。", "se-fullstack", "SE-07"),
}
RESUME_FIELDS = {
    "agent": {
        "capabilities": {"extract": "整理结构化数据", "plan": "编排工作流", "test": "生成测试用例"},
        "limits": {"offline": "仅离线处理", "no_send": "不发外部消息", "no_write": "不写业务系统"},
    },
    "human": {
        "ai_uses": {"scope": "用 AI 澄清需求", "prototype": "用 AI 做原型", "analyse": "用 AI 分析数据"},
        "review": {"sample": "抽样复核 AI 输出", "replay": "回放边界案例", "compare": "对照原始记录"},
    },
}
EXAMPLE_RESUMES = {
    "agent": {"capabilities": ["extract", "plan"], "limits": ["offline"]},
    "human": {"ai_uses": ["analyse"], "review": ["compare"]},
}
EXAMPLE_DELIVERY = {
    "inbox": ["A", "B", "C"], "ledger": {"10:00": "A", "11:00": "C"},
    "callbacks": {"B": 10}, "summary": {"booked": 2, "waiting": 1, "cancelled": 0},
}
EXAMPLE_REVISION = {
    "inbox": ["A", "B", "C", "D", "E"], "ledger": {"10:00": "E", "11:00": "D", "12:00": "C"},
    "callbacks": {"B": 10}, "summary": {"booked": 3, "waiting": 1, "cancelled": 1},
}


def init_schema(c):
    c.executescript("""
CREATE TABLE IF NOT EXISTS workflow_briefs(
 id TEXT PRIMARY KEY, version TEXT NOT NULL, rubric_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS workflow_runs(
 id TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
 session_id TEXT NOT NULL REFERENCES setup_sessions(id),
 packet_json TEXT NOT NULL, delivery_json TEXT, report_json TEXT, created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS workflow_owner ON workflow_runs(user_id, created_at);
""")
    if "change_json" not in {row[1] for row in c.execute("PRAGMA table_info(workflow_runs)")}:
        c.execute("ALTER TABLE workflow_runs ADD COLUMN change_json TEXT")


def stage_catalog():
    stages = {}
    for key, (name, rule, role, requirement) in STAGES.items():
        job = standard_jobs.get_job(role, "zh")
        need = next(r for r in job["evidence_requirements"] if r["id"] == requirement)
        stages[key] = {"name": name, "rule": rule, "role": role, "title": job["title"],
                       "requirement": requirement, "need": need["name"]}
    return stages


def events(example=False):
    rng = secrets.SystemRandom()
    a, b, c = "ABC" if example else map(str, rng.sample(range(100, 700), 3))
    first, old = ("10:00", "11:00") if example else rng.sample(
        [f"{hour:02}:00" for hour in range(9, 18)], 2)
    rows = [("网页", a, first), ("电话", b, first), ("电话", a, first), ("网页", c, old)]
    return [{"channel": channel, "ticket": ticket, "slot": slot} for channel, ticket, slot in rows]


def customer_change(initial, points, example=False):
    """Issue the next batch only after the first delivery has been evaluated."""
    a, c = initial[0]["ticket"], initial[-1]["ticket"]
    first, old = initial[0]["slot"], initial[-1]["slot"]
    d, e = "DE" if example else map(str, secrets.SystemRandom().sample(range(700, 999), 2))
    new = "12:00" if example else secrets.choice(
        [f"{hour:02}:00" for hour in range(9, 18) if f"{hour:02}:00" not in (first, old)])
    rows = [("改期", c, new), ("网页", d, old)]
    # The next booking probes whether cancellation released its slot in time.
    last = [("取消", a, first), ("电话", e, first)]
    rows.extend(last if example or secrets.randbelow(2) else reversed(last))
    return {"request": f"店主追加：{c} 要从 {old} 改到 {new}，{d} 想接手原时段。"
                       f"另有 {a} 取消和 {e} 预约，请按以下顺序更新整份交接记录。冲突单仍不自动补位。",
            "events": [{"channel": channel, "ticket": ticket, "slot": slot} for channel, ticket, slot in rows],
            "delivery_format": {k: v for k, v in EXAMPLE_REVISION.items() if points[k]},
            "report": None}


def replay(rows):
    inbox, ledger, waiting, changes = [], {}, [], []
    cancelled = 0
    for index, row in enumerate(rows, 1):
        ticket, slot = row["ticket"], row["slot"]
        if row["channel"] == "取消":
            changes.append((index, ticket, ledger.pop(ticket), None))
            cancelled += 1
        elif row["channel"] == "改期":
            changes.append((index, ticket, ledger[ticket], slot))
            ledger[ticket] = slot
        elif ticket not in inbox:
            inbox.append(ticket)
            if slot in ledger.values():
                waiting.append(ticket)
            else:
                ledger[ticket] = slot
    expected = {"inbox": inbox, "ledger": {slot: ticket for ticket, slot in ledger.items()}, "callbacks": waiting,
                "summary": {"booked": len(ledger), "waiting": len(waiting), "cancelled": cancelled}}
    return expected, changes


def evidence(key, expected, changes, actual, minutes):
    if key == "inbox":
        return f"按首次出现去重，共 {len(expected[key])} 单，后续改期、取消不增加单号。"
    if key == "callbacks":
        return f"冲突单 {'、'.join(expected[key])} 不自动补位，每单的回访计划均须在 {minutes} 分钟内。"
    if key == "summary":
        counts = expected[key]
        return f"重放后有效 {counts['booked']} 单、待回访 {counts['waiting']} 单、已取消 {counts['cancelled']} 单。"
    if not changes:
        return f"首次排期应占用 {len(expected[key])} 个时段，冲突单不能覆盖已有预约。"
    details = []
    for index, ticket, old, new in changes:
        next_ticket = expected["ledger"].get(old)
        if new is None:
            details.append(f"事件 {index}：{ticket} 取消（{'仍占位' if ticket in actual.values() else '已移除'}）；")
        else:
            applied = actual.get(new) == ticket
            details.append(f"事件 {index}：{ticket} 改至 {new}（{'已生效' if applied else '未生效'}）；")
        if actual.get(old) == ticket:
            details.append(f"旧时段 {old} 未释放，仍由 {ticket} 占用。")
        elif next_ticket is None:
            details.append(f"旧时段 {old} 应空闲（{'仍占用' if old in actual else '已释放'}）。")
        else:
            reused = actual.get(old) == next_ticket
            details.append(f"旧时段 {old} 应由 {next_ticket} 接替（{'已释放并复用' if reused else '未正确复用'}）。")
    return "".join(details)


def require(condition, message="invalid_input"):
    if not condition:
        raise ValueError(message)


def exact(obj, fields):
    require(isinstance(obj, dict) and set(obj) == set(fields))


def integer(value, lo, hi):
    return type(value) is int and lo <= value <= hi


def validate_rubric(rubric):
    exact(rubric, ("points", "minutes"))
    points = rubric["points"]
    exact(points, STAGES)
    require(all(integer(p, 0, 100) for p in points.values()) and sum(points.values()) > 0)
    require(integer(rubric["minutes"], 1, 120))


def validate_resumes(resumes):
    exact(resumes, RESUME_FIELDS)
    for side, fields in RESUME_FIELDS.items():
        exact(resumes[side], fields)
        for name, choices in fields.items():
            values = resumes[side][name]
            require(isinstance(values, list) and len(values) <= len(choices)
                    and all(isinstance(v, str) and v in choices for v in values)
                    and len(set(values)) == len(values), "invalid_resumes")
    require(resumes["agent"]["capabilities"] and resumes["human"]["ai_uses"], "invalid_resumes")


def validate_delivery(delivery, rows, points):
    """Reject extra fields and non-scenario identifiers before persistence."""
    require(isinstance(delivery, dict) and delivery.keys() <= {k for k in points if points[k]})
    tickets = {r["ticket"] for r in rows}
    slots = {r["slot"] for r in rows}
    for key, value in delivery.items():
        if key == "inbox":
            require(isinstance(value, list) and len(value) <= len(rows)
                    and all(isinstance(v, str) and v in tickets for v in value))
        elif key == "summary":
            exact(value, ("booked", "waiting", "cancelled"))
            require(all(integer(n, 0, len(rows)) for n in value.values()))
        elif key == "callbacks":
            require(isinstance(value, dict) and value.keys() <= tickets)
            require(all(integer(n, 0, 1440) for n in value.values()))
        else:
            require(isinstance(value, dict) and value.keys() <= slots)
            require(all(isinstance(v, str) and v in tickets for v in value.values()))


def directions(passed):
    # Require combinations of demonstrated outcomes, never a score cut-off.
    tasks = [STAGES[k][0] for k in passed]
    roles = list(dict.fromkeys(STAGES[k][2] for k in passed))
    return {
        "任务": "、".join(tasks) or "尚无通过项，先练习归集订单",
        "项目": "预约台账整理与排期核对" if {"inbox", "ledger"} <= set(passed) else "待验证归集与排期衔接",
        "OPC": ("可探索单人门店预约运营服务，仍需验证真实获客、运行与售后"
                if len(passed) == len(STAGES) else "尚未验证完整交付链，暂不推断独立经营能力"),
        "岗位": ("可探索以下岗位中的对应环节：" + "、".join(
            standard_jobs.get_job(role, "zh")["title"] for role in roles)) if roles else "证据不足，暂不推荐方向",
    }


def evaluate(rows, rubric, delivery, previous=None):
    points = rubric["points"]
    validate_delivery(delivery, rows, points)
    expected, changes = replay(rows)
    checks, passed, failed, unverified = [], [], [], []
    for key in STAGES:
        actual = delivery.get(key)
        target = expected[key]
        if key == "callbacks":
            target = {ticket: f"≤ {rubric['minutes']} 分钟" for ticket in target}
            ok = actual is not None and actual.keys() == target.keys() and all(
                minutes <= rubric["minutes"] for minutes in actual.values())
        else:
            ok = actual == target
        if not points[key] or actual is None:
            state = "未验证"
            reason = "需求方未纳入本次验收。" if not points[key] else "未提交该项交付物，缺少验证依据。"
            unverified.append(key)
        else:
            state = "已验证" if ok else "未通过"
            reason = evidence(key, expected, changes, actual, rubric["minutes"])
            (passed if ok else failed).append(key)
        checks.append({"stage": key, "state": state, "evidence": reason, "actual": actual,
                       "event_ids": list(range(1, len(rows) + 1)) if actual is not None else [],
                       "expected": target if points[key] else None,
                       "earned": points[key] if ok else 0, "possible": points[key]})
    supported = [key for key in passed if previous and key in previous["demonstrated"]]
    if previous:
        for check, before in zip(checks, previous["checks"]):
            check["before"] = {"state": before["state"], "actual": before["actual"]}
    return {"version": VERSION, "checks": checks, "total": sum(r["earned"] for r in checks),
            "maximum": sum(points.values()), "demonstrated": passed, "failed": failed, "unverified": unverified,
            "supported": supported, "directions": directions(supported) if previous else {},
            "scope": "仅验证本批模拟单据的交付结果；未验证真实部署、消息送达或岗位整体胜任力。"}


def load_rubric(c, brief_id):
    require(isinstance(brief_id, str) and brief_id.isascii() and len(brief_id) <= 48)
    if brief_id == "sample":
        return DEFAULT
    row = c.execute("SELECT rubric_json FROM workflow_briefs WHERE id=? AND version=?",
                    (brief_id, VERSION)).fetchone()
    require(row, "brief_not_found")
    return json.loads(row["rubric_json"])


def example_report():
    """Use the actual evaluator for the public, deliberately incomplete example."""
    initial = events(example=True)
    rows = initial + customer_change(initial, DEFAULT["points"], example=True)["events"]
    before = evaluate(initial, DEFAULT, EXAMPLE_DELIVERY)
    revision = {k: v for k, v in EXAMPLE_REVISION.items() if k != "summary"}
    revision["ledger"] = {**revision["ledger"], "11:00": "C"}
    return evaluate(rows, DEFAULT, revision, before)


def public_request(c, action, body):
    if action == "brief":
        exact(body, ("brief_id",))
        return {"brief": BRIEF, "version": VERSION, "rubric": load_rubric(c, body["brief_id"]),
                "stages": stage_catalog(), "fields": RESUME_FIELDS, "events": events(example=True),
                "example_resumes": EXAMPLE_RESUMES, "example_delivery": EXAMPLE_DELIVERY}
    if action == "publish":
        exact(body, ("rubric",))
        validate_rubric(body["rubric"])
        brief_id = "brief_" + secrets.token_hex(12)
        c.execute("INSERT INTO workflow_briefs VALUES(?,?,?)", (brief_id, VERSION, json.dumps(body["rubric"])))
        return {"brief_id": brief_id}
    exact(body, ("rubric", "delivery", "revision") if isinstance(body, dict) and "revision" in body
          else ("rubric", "delivery"))
    validate_rubric(body["rubric"])
    initial = events(example=True)
    report = evaluate(initial, body["rubric"], body["delivery"])
    change = customer_change(initial, body["rubric"]["points"], example=True)
    if "revision" in body:
        change["report"] = evaluate(initial + change["events"], body["rubric"], body["revision"], report)
    return {"demo": True, "report": report, "change": change}


def run_view(row):
    return {"id": row["id"], "packet": json.loads(row["packet_json"]), "created_at": row["created_at"],
            "change": json.loads(row["change_json"]) if row["change_json"] else None,
            "report": json.loads(row["report_json"]) if row["report_json"] else None}


def connected_session(c, uid):
    session = setup_codes._latest_session(c, uid)
    if session and session["connected_at"] and session["agent_token_hash"] and not session["revoked_at"]:
        return session
    return None


def workspace_request(c, uid, action, body):
    if action == "history":
        exact(body, ("version", "before") if isinstance(body, dict) and "before" in body else ("version",))
        require(body["version"] == VERSION)
        sql = "SELECT * FROM workflow_runs WHERE user_id=?"
        params = [uid]
        if "before" in body:
            require(isinstance(body["before"], str))
            sql += " AND rowid < (SELECT rowid FROM workflow_runs WHERE user_id=? AND id=?)"
            params.extend((uid, body["before"]))
        rows = c.execute(sql + " ORDER BY rowid DESC LIMIT 51", params).fetchall()
        session = connected_session(c, uid)
        connection = session["id"] if session else None
        return {"runs": [run_view(row) for row in rows[:50]],
                "next_before": rows[49]["id"] if len(rows) > 50 else None,
                "connection_id": connection,
                "detached": [row["id"] for row in rows[:50] if row["session_id"] != connection]}
    if action == "revoke":
        exact(body, ("id",))
        require(isinstance(body["id"], str) and body["id"].isascii())
        removed = c.execute("DELETE FROM workflow_runs WHERE user_id=? AND id=?", (uid, body["id"]))
        require(removed.rowcount, "not_found")
        return {"deleted": True}
    fields = {"brief_id", "resumes", "consent"}
    if isinstance(body, dict) and "connection_id" in body:
        fields.add("connection_id")
    exact(body, fields)
    require(body["consent"] is True, "consent_required")
    validate_resumes(body["resumes"])
    rubric = load_rubric(c, body["brief_id"])
    session = connected_session(c, uid)
    require(session, "connect_agent")
    require(body.get("connection_id", session["id"]) == session["id"], "connection_changed")
    run_id = "wf_" + secrets.token_hex(12)
    packet = {"brief_id": body["brief_id"], "version": VERSION, "brief": BRIEF, "rubric": rubric,
              "stages": stage_catalog(), "events": events(), "resumes": body["resumes"],
              "instructions": "仅提交批准的双简历原值和本批模拟交付物；不得读取其他资料。"
                              "初交后按 change.events 追加的事件重新交付整份记录，验收标准保持不变。"
                              "按 rubric.points 只交分值大于零的字段。回访上限为 rubric.minutes 分钟。"
                              "每轮至少交一项，未交项不计分；提交后不能改写。格式示例不是答案。",
              "delivery_format": {k: v for k, v in EXAMPLE_DELIVERY.items() if rubric["points"][k]}}
    c.execute("INSERT INTO workflow_runs(id,user_id,session_id,packet_json,created_at) VALUES(?,?,?,?,?)",
              (run_id, uid, session["id"], json.dumps(packet), exam_protocol.utc_iso()))
    return {"id": run_id}


def agent_request(c, token, action, body):
    session = seeker_archive._agent_session_by_token(c, token)
    require(session and session["connected_at"] and not session["revoked_at"], "unauthorized")
    exact(body, {"packet": ("id",), "submit": ("id", "resumes", "delivery"),
                 "revise": ("id", "delivery")}[action])
    require(isinstance(body["id"], str) and body["id"].isascii())
    row = c.execute("SELECT * FROM workflow_runs WHERE id=? AND user_id=? AND session_id=?",
                    (body["id"], session["user_id"], session["id"])).fetchone()
    require(row, "not_found")
    view = run_view(row)
    if action == "packet":
        return view
    packet = view["packet"]
    encoded = json.dumps(body["delivery"], sort_keys=True)
    if action == "revise":
        change = view["change"]
        require(change and view["report"], "initial_required")
        if change["report"]:
            require(json.dumps(change["delivery"], sort_keys=True) == encoded, "already_submitted")
            return view
        require(packet["version"] == VERSION, "version_changed")
        require(body["delivery"])
        change["report"] = evaluate(packet["events"] + change["events"], packet["rubric"],
                                    body["delivery"], view["report"])
        change["delivery"] = body["delivery"]
        c.execute("UPDATE workflow_runs SET change_json=? WHERE id=?", (json.dumps(change), row["id"]))
        return view
    require(packet["resumes"] == body["resumes"], "outside_consent")
    if view["report"]:
        require(row["delivery_json"] == encoded, "already_submitted")
        return view
    require(packet["version"] == VERSION, "version_changed")
    require(body["delivery"])
    view["report"] = evaluate(packet["events"], packet["rubric"], body["delivery"])
    view["change"] = customer_change(packet["events"], packet["rubric"]["points"])
    c.execute("UPDATE workflow_runs SET delivery_json=?,report_json=?,change_json=? WHERE id=?",
              (encoded, json.dumps(view["report"]), json.dumps(view["change"]), row["id"]))
    return view


def handle_http(handler):
    import app
    path = handler._path()
    prefix = "/api/v1/workflows/"
    if not path.startswith(prefix):
        return False
    action = path[len(prefix):]
    if handler.command != "POST":
        handler._json({"error": "method_not_allowed"}, 405)
        return True
    body = handler._body()
    if not app.rate_ok("workflow:" + handler._ip(), 60, 60):
        handler._json({"error": "rate_limited"}, 429)
        return True
    try:
        with app.db() as c:
            if action in ("brief", "publish", "simulate"):
                result = public_request(c, action, body)
            elif action in ("authorize", "history", "revoke"):
                require("Authorization" not in handler.headers and
                        handler.headers.get("X-Career-Workspace") == "workflow", "unauthorized")
                me = handler._me(c)
                require(me, "unauthorized")
                c.execute("BEGIN IMMEDIATE")
                result = workspace_request(c, me["id"], action, body)
            elif action in ("packet", "submit", "revise"):
                c.execute("BEGIN IMMEDIATE")
                result = agent_request(c, handler._bearer(), action, body)
            else:
                raise ValueError("not_found")
    except ValueError as error:
        code = str(error)
        status = {"unauthorized": 401, "consent_required": 403, "outside_consent": 403,
                  "not_found": 404, "brief_not_found": 404, "already_submitted": 409,
                  "connect_agent": 409, "connection_changed": 409,
                  "version_changed": 409, "initial_required": 409}.get(code, 400)
        handler._json({"error": code}, status)
    else:
        handler._json(result)
    return True
