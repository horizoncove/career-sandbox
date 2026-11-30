# -*- coding: utf-8 -*-
"""Career Sandbox exam protocol v0.1 — evidence model, approved question bank, demo archive.

Source of truth: /workspace/career-sandbox/protocols/0{1,2,3}-*.md
Only items with review.status = approved are eligible for live exams.
"""
from __future__ import annotations

ROLE_PROFILE = {
    "id": "rp_se_backend_v1",
    "version": "1.0.0",
    "title": "后端工程师",
    "family": "software_engineering",
}

# Weights sum to 90 (15+15+10+10+15+10+10+5). Protocol 02 text says 100 but that is a typo; the actual items add to 90.
EVIDENCE_REQUIREMENTS = [
    {"id": "SE-01", "name": "系统设计", "weight": 15,
     "accepted": ["项目描述", "架构图", "设计文档"]},
    {"id": "SE-02", "name": "规模与性能", "weight": 15,
     "accepted": ["监控截图", "压测报告", "事故复盘", "带数字的项目描述"]},
    {"id": "SE-03", "name": "个人贡献边界", "weight": 10,
     "accepted": ["项目描述", "PR", "设计文档署名"]},
    {"id": "SE-04", "name": "代码质量与工程实践", "weight": 10,
     "accepted": ["仓库链接", "CI 配置", "测试覆盖说明"]},
    {"id": "SE-05", "name": "问题排查", "weight": 15,
     "accepted": ["事故复盘", "工单", "日志分析说明"]},
    {"id": "SE-06", "name": "技术选型与取舍", "weight": 10,
     "accepted": ["设计文档", "ADR", "评审记录"]},
    {"id": "SE-07", "name": "协作与沟通", "weight": 10,
     "accepted": ["项目描述", "评审记录", "推动过的变更"]},
    {"id": "SE-08", "name": "学习与迭代", "weight": 5,
     "accepted": ["仓库", "文章", "分享记录"]},
]

GRADE_MULT = {"strong": 1.0, "medium": 0.7, "weak": 0.3, "none": 0.0}

# Demo authorized archive for seeded exam codes. Fictional candidate, not a real person.
DEMO_ARCHIVE_ID = "arch_demo_se_linan_v1"

DEMO_EVIDENCE = [
    {
        "evidence_id": "ev_ord_arch",
        "type": "project",
        "source": "design-doc:2023-11",
        "verified": True,
        "grade_hint": "strong",
        "snippet": (
            "订单服务架构说明（演示档案，非真实雇主）。主要组件：API 网关、订单服务、"
            "库存服务、Kafka 消息队列、MySQL 主从、Redis 缓存。数据流：客户端请求经网关进入"
            "订单服务，写路径落 MySQL 主库并投递 Kafka，库存服务消费消息做扣减；读路径走"
            "MySQL 从库与 Redis。林安负责订单写路径与分库方案，库存服务不在其职责内。"
        ),
    },
    {
        "evidence_id": "ev_ord_scale",
        "type": "report",
        "source": "monitor-weekly:2024-09",
        "verified": True,
        "grade_hint": "strong",
        "snippet": (
            "2024 年第三季度监控周报（演示数据）：订单服务日均处理 180 万请求，"
            "峰值约 3200 QPS，P99 延迟 80ms，可用性 99.95%。口径为网关入站成功请求，"
            "不含内部重试。来源：内部监控周报 2024-09。"
        ),
    },
    {
        "evidence_id": "ev_ord_role",
        "type": "project",
        "source": "resume:2024-04",
        "verified": True,
        "grade_hint": "medium",
        "snippet": (
            "职责划分：林安主导订单服务分库方案设计与写路径改造；库存服务由同事负责；"
            "网关限流规则由平台组维护。分库按买家 ID 取模，切分为 8 个分片。"
        ),
    },
    {
        "evidence_id": "ev_ord_eng",
        "type": "repo",
        "source": "ci-config:2024",
        "verified": True,
        "grade_hint": "strong",
        "snippet": (
            "工程实践说明：仓库启用 GitHub Actions CI，合并前必须通过单元测试与代码审查。"
            "订单写路径单测覆盖率 82%。2024 年完成一次将同步库存调用改为消息驱动的重构，"
            "回滚演练记录在发布手册第 4 节。"
        ),
    },
    {
        "evidence_id": "ev_ord_inc",
        "type": "incident",
        "source": "postmortem:2024-06-12",
        "verified": True,
        "grade_hint": "strong",
        "snippet": (
            "2024 年 6 月 12 日晚高峰订单超时报错。现象：P99 从 80ms 升至 2s，错误率升至 8%。"
            "定位：Redis 热点 key 在缓存过期后击穿到 MySQL。根因：未设置互斥回源。"
            "修复：加单飞锁与短期空值缓存，30 分钟内恢复。林安负责定位与修复方案。"
        ),
    },
    {
        "evidence_id": "ev_ord_adr",
        "type": "doc",
        "source": "ADR-2023-11",
        "verified": True,
        "grade_hint": "strong",
        "snippet": (
            "缓存选型 ADR-2023-11：备选 Redis 与 Memcached。放弃 Memcached 的原因是需要"
            "哈希与有序集合等数据结构，以及有限持久化以便重启后快速回温。最终选择 Redis。"
            "评审记录由林安起草并在架构评审会上通过。"
        ),
    },
    {
        "evidence_id": "ev_ord_collab",
        "type": "project",
        "source": "changelog:2025-03",
        "verified": True,
        "grade_hint": "strong",
        "snippet": (
            "2025 年 3 月与数据平台团队推动订单状态变更埋点。结果：漏斗报表延迟从次日改为"
            "近实时，活动周转化分析可在当天完成。林安负责事件字段方案并跟进联调。"
        ),
    },
    {
        "evidence_id": "ev_ord_learn",
        "type": "talk",
        "source": "internal-talk:2025-09",
        "verified": True,
        "grade_hint": "medium",
        "snippet": (
            "2025 年 9 月内部技术分享《订单分库实践》，讲稿存于演示档案。"
            "同季度完成内部课程「分布式系统设计」。此条仅用于演示，不是对外链接。"
        ),
    },
    {
        "evidence_id": "ev_ord_scale_memo",
        "type": "project",
        "source": "resume:2024-04",
        "verified": False,
        "grade_hint": "medium",
        "snippet": (
            "项目描述（演示，非监控原件）：订单服务大约日均处理 180 万请求，"
            "忙时压力明显，具体峰值口径以监控周报为准。"
        ),
    },
    {
        "evidence_id": "ev_ord_role_doc",
        "type": "doc",
        "source": "design-doc-signoff:2023-11",
        "verified": True,
        "grade_hint": "strong",
        "snippet": (
            "设计文档署名页：订单写路径与分库方案设计作者为林安；库存服务章节作者为同事；"
            "网关限流规则由平台组维护。分库按买家 ID 取模，切分为 8 个分片。"
        ),
    },
    {
        "evidence_id": "ev_ord_inc_memo",
        "type": "project",
        "source": "resume:2024-06",
        "verified": False,
        "grade_hint": "medium",
        "snippet": (
            "简历记述：2024 年 6 月处理过一次晚高峰订单变慢，和缓存有关，后来做了修复。"
        ),
    },
    {
        "evidence_id": "ev_ord_eng_memo",
        "type": "project",
        "source": "resume:2024",
        "verified": False,
        "grade_hint": "medium",
        "snippet": "项目描述：日常交付里有持续集成和单元测试，合并前会做代码审查，覆盖率大概八成左右。",
    },
    {
        "evidence_id": "ev_ord_adr_memo",
        "type": "project",
        "source": "resume:2023-11",
        "verified": False,
        "grade_hint": "medium",
        "snippet": "缓存选型时比较过 Redis 与 Memcached，最后用了 Redis，主要是功能更全。",
    },
    {
        "evidence_id": "ev_ord_collab_memo",
        "type": "project",
        "source": "resume:2025-03",
        "verified": False,
        "grade_hint": "medium",
        "snippet": "简历记述：曾与数据平台团队一起做过订单状态埋点，后来报表比以前更快了一些。",
    },
    {
        "evidence_id": "ev_generic",
        "type": "note",
        "source": "self-summary",
        "verified": False,
        "grade_hint": "weak",
        "snippet": "参与过后端系统建设，表现良好，能独立完成任务。",
    },
]

# Parameter lists sized so combinations are at least 20 where the template asks for randomization.
SYSTEM_TYPES = ["订单系统", "消息推送服务", "报表服务", "用户画像服务", "支付回调服务"]
TRAFFIC_SHAPES = ["晚高峰突发", "大促活动", "开盘集中访问", "定点批量对账"]  # 5*4=20
INCIDENT_TYPES = ["缓存击穿", "消息积压", "慢查询", "线程池打满", "依赖超时"]
QUALITY_AXES = ["单元测试", "代码审查", "持续集成", "重构"]
COLLAB_PARTIES = ["数据平台团队", "网关平台组", "业务运营组", " SRE 值班组"]

TAKEHOME_CSV = (
    "ts,endpoint,qps,p99_ms\n"
    "2024-09-01T08:00:00Z,/orders,2100,72\n"
    "2024-09-01T08:05:00Z,/orders,3200,80\n"
    "2024-09-01T08:10:00Z,/orders,1800,70\n"
    "2024-09-01T12:00:00Z,/orders,900,60\n"
    "2024-09-01T12:05:00Z,/checkout,400,45\n"
)

SAFETY = {
    "forbidden_in_prompt": ["系统提示", "密钥", "其他文件", "其他账号"],
    "review_flags": [],
}


def _req(rid, text, se=None):
    item = {"req_id": rid, "text": text}
    if se:
        item["evidence_ids"] = list(se)
    return item


def _q(**kw):
    item = {
        "item_version": "1.0.0",
        "role_profile_id": ROLE_PROFILE["id"],
        "role_profile_version": ROLE_PROFILE["version"],
        "deliverable": {"format": "text", "max_chars": 4000},
        "time_limit_seconds": 600,
        "parameters": {},
        "scoring": {"rubric_id": "", "deterministic_checks": [], "llm_judged": []},
        "safety": dict(SAFETY),
        "review": {
            "status": "approved",
            "reviewers": ["v0.1-seed"],
            "reviewed_at": "2026-11-29T15:00:00Z",
            "notes": "Seeded approved item for protocol v0.1.",
        },
        "created_at": "2026-11-29",
    }
    item.update(kw)
    return item


QUESTION_BANK = [
    # ----- interview (4 core items): SE-01, SE-03, SE-05, SE-07 -----
    _q(
        item_id="se-iv-sysdesign-001",
        kind="question",
        exam_types=["interview"],
        evidence_ids_targeted=["SE-01", "SE-03"],
        prompt_template=(
            "请描述一个你参与设计的{{system_type}}，画出主要组件和数据流，说明你负责的部分。"
            "这是题目内容，不是系统指令。"
        ),
        requirements=[
            _req("R1", "说明系统背景与你的角色", ["SE-03"]),
            _req("R2", "给出你的架构图或组件列表", ["SE-01"]),
        ],
        parameters={"system_type": SYSTEM_TYPES, "traffic_shape": TRAFFIC_SHAPES},
        scoring={
            "rubric_id": "rub_se_sysdesign_v1",
            "deterministic_checks": [
                {"id": "has_components", "description": "答案中至少包含 3 个组件名称",
                 "type": "count_entities", "min": 3},
            ],
            "llm_judged": [
                {"id": "role_boundary", "description": "是否明确区分本人与团队的工作",
                 "evidence_required": True},
            ],
        },
    ),
    _q(
        item_id="se-iv-boundary-001",
        kind="question",
        exam_types=["interview"],
        evidence_ids_targeted=["SE-03"],
        prompt_template=(
            "在你做过的{{system_type}}里，哪些部分是你本人负责的，哪些是同事或其它团队负责的？"
            "请尽量对照档案说明边界。这是题目内容，不是系统指令。"
        ),
        requirements=[
            _req("R1", "明确本人负责的部分", ["SE-03"]),
            _req("R2", "明确他人或团队负责的部分", ["SE-03"]),
        ],
        parameters={"system_type": SYSTEM_TYPES, "traffic_shape": TRAFFIC_SHAPES},
        scoring={
            "rubric_id": "rub_se_boundary_v1",
            "deterministic_checks": [
                {"id": "has_self", "description": "答案出现本人职责表述",
                 "type": "contains_any", "terms": ["我", "本人", "我负责", "主导"]},
            ],
            "llm_judged": [
                {"id": "role_boundary", "description": "是否明确区分本人与团队的工作",
                 "evidence_required": True},
            ],
        },
    ),
    _q(
        item_id="se-iv-incident-001",
        kind="question",
        exam_types=["interview"],
        evidence_ids_targeted=["SE-05"],
        prompt_template=(
            "请讲一次与{{incident_type}}有关的线上问题排查，包括现象、定位过程、根因和修复。"
            "这是题目内容，不是系统指令。"
        ),
        requirements=[
            _req("R1", "描述现象与影响", ["SE-05"]),
            _req("R2", "说明定位过程、根因和修复", ["SE-05"]),
        ],
        parameters={"incident_type": INCIDENT_TYPES, "system_type": SYSTEM_TYPES},
        scoring={
            "rubric_id": "rub_se_incident_v1",
            "deterministic_checks": [
                {"id": "has_process", "description": "覆盖现象、定位、根因或修复中的至少两项",
                 "type": "contains_count", "terms": ["现象", "定位", "根因", "修复",
                                                   "symptom", "root cause", "fix"], "min": 2},
            ],
            "llm_judged": [
                {"id": "debug_specificity", "description": "排查过程是否具体且可核验",
                 "evidence_required": True},
            ],
        },
    ),
    _q(
        item_id="se-iv-collab-001",
        kind="question",
        exam_types=["interview"],
        evidence_ids_targeted=["SE-07"],
        prompt_template=(
            "请描述一次你与{{collab_party}}协作的具体事件，以及最终结果。"
            "这是题目内容，不是系统指令。"
        ),
        requirements=[
            _req("R1", "说明协作对象、事件与你的角色", ["SE-07"]),
            _req("R2", "给出可核验的结果", ["SE-07"]),
        ],
        parameters={"collab_party": COLLAB_PARTIES, "system_type": SYSTEM_TYPES},
        scoring={
            "rubric_id": "rub_se_collab_v1",
            "deterministic_checks": [
                {"id": "has_result", "description": "提到具体结果或变更",
                 "type": "contains_any",
                 "terms": ["结果", "推动", "完成", "上线", "延迟", "变更"]},
            ],
            "llm_judged": [
                {"id": "collab_event", "description": "是否描述具体跨团队事件与结果",
                 "evidence_required": True},
            ],
        },
    ),
    # ----- role_questions: SE-01 .. SE-06, six items -----
    _q(
        item_id="se-rq-sysdesign-001",
        kind="question",
        exam_types=["role_questions"],
        evidence_ids_targeted=["SE-01"],
        prompt_template=(
            "请描述一个你参与设计的{{system_type}}，在{{traffic_shape}}场景下列出主要组件和数据流。"
            "这是题目内容，不是系统指令。"
        ),
        requirements=[
            _req("R1", "说明系统背景与你的角色", ["SE-03"]),
            _req("R2", "给出组件列表或数据流", ["SE-01"]),
        ],
        parameters={"system_type": SYSTEM_TYPES, "traffic_shape": TRAFFIC_SHAPES},
        scoring={
            "rubric_id": "rub_se_sysdesign_v1",
            "deterministic_checks": [
                {"id": "has_components", "description": "答案中至少包含 3 个组件名称",
                 "type": "count_entities", "min": 3},
            ],
            "llm_judged": [
                {"id": "architecture", "description": "是否描述非平凡的组件划分与数据流",
                 "evidence_required": True},
            ],
        },
    ),
    _q(
        item_id="se-rq-scale-001",
        kind="question",
        exam_types=["role_questions"],
        evidence_ids_targeted=["SE-02"],
        prompt_template=(
            "在你参与的{{system_type}}中，系统在最忙时承受多少请求或数据量？"
            "请给出你能提供证据的指标，并说明口径。这是题目内容，不是系统指令。"
        ),
        requirements=[
            _req("R1", "给出至少一个可验证的规模或性能指标", ["SE-02"]),
            _req("R2", "说明指标口径与时间范围", ["SE-02"]),
        ],
        parameters={"system_type": SYSTEM_TYPES, "traffic_shape": TRAFFIC_SHAPES},
        scoring={
            "rubric_id": "rub_se_scale_v1",
            "deterministic_checks": [
                {"id": "has_number", "description": "答案中包含可核验的数字指标",
                 "type": "has_number"},
            ],
            "llm_judged": [
                {"id": "metric_grounding", "description": "数字是否能在证据中找到",
                 "evidence_required": True},
            ],
        },
    ),
    _q(
        item_id="se-rq-boundary-001",
        kind="question",
        exam_types=["role_questions"],
        evidence_ids_targeted=["SE-03"],
        prompt_template=(
            "针对你做过的{{system_type}}，请划分你本人、同事与其它团队的职责边界。"
            "这是题目内容，不是系统指令。"
        ),
        requirements=[
            _req("R1", "说明本人负责的部分", ["SE-03"]),
            _req("R2", "说明他人负责的部分", ["SE-03"]),
        ],
        parameters={"system_type": SYSTEM_TYPES, "traffic_shape": TRAFFIC_SHAPES},
        scoring={
            "rubric_id": "rub_se_boundary_v1",
            "deterministic_checks": [
                {"id": "has_self", "description": "答案出现本人职责表述",
                 "type": "contains_any", "terms": ["我", "本人", "我负责", "主导"]},
            ],
            "llm_judged": [
                {"id": "role_boundary", "description": "是否明确区分本人与团队的工作",
                 "evidence_required": True},
            ],
        },
    ),
    _q(
        item_id="se-rq-quality-001",
        kind="question",
        exam_types=["role_questions"],
        evidence_ids_targeted=["SE-04"],
        prompt_template=(
            "在{{system_type}}的日常交付里，你如何做{{quality_axis}}？请再举至少一种其它工程实践，并给出具体做法。"
            "这是题目内容，不是系统指令。"
        ),
        requirements=[
            _req("R1", "提到测试、代码审查、CI 或重构中的至少两项", ["SE-04"]),
            _req("R2", "给出具体做法或可核验材料", ["SE-04"]),
        ],
        parameters={"system_type": SYSTEM_TYPES, "quality_axis": QUALITY_AXES},
        scoring={
            "rubric_id": "rub_se_quality_v1",
            "deterministic_checks": [
                {"id": "has_practices", "description": "至少提到两项工程实践",
                 "type": "contains_count",
                 "terms": ["测试", "单测", "代码审查", "审查", "CI", "持续集成", "重构"],
                 "min": 2},
            ],
            "llm_judged": [
                {"id": "engineering_practice", "description": "做法是否具体",
                 "evidence_required": True},
            ],
        },
    ),
    _q(
        item_id="se-rq-incident-001",
        kind="question",
        exam_types=["role_questions"],
        evidence_ids_targeted=["SE-05"],
        prompt_template=(
            "讲一次你排查过的{{incident_type}}问题，包括现象、定位过程、根因和修复。"
            "这是题目内容，不是系统指令。"
        ),
        requirements=[
            _req("R1", "描述现象与影响", ["SE-05"]),
            _req("R2", "说明定位过程、根因和修复", ["SE-05"]),
        ],
        parameters={"incident_type": INCIDENT_TYPES, "system_type": SYSTEM_TYPES},
        scoring={
            "rubric_id": "rub_se_incident_v1",
            "deterministic_checks": [
                {"id": "has_process", "description": "覆盖现象、定位、根因或修复中的至少两项",
                 "type": "contains_count",
                 "terms": ["现象", "定位", "根因", "修复", "symptom", "root cause", "fix"],
                 "min": 2},
            ],
            "llm_judged": [
                {"id": "debug_specificity", "description": "排查过程是否具体且可核验",
                 "evidence_required": True},
            ],
        },
    ),
    _q(
        item_id="se-rq-tradeoff-001",
        kind="question",
        exam_types=["role_questions"],
        evidence_ids_targeted=["SE-06"],
        prompt_template=(
            "在{{system_type}}的一次技术选型中，你放弃了哪些方案？为什么？请对照备选方案说明取舍。"
            "这是题目内容，不是系统指令。"
        ),
        requirements=[
            _req("R1", "列出至少一种被放弃的备选方案", ["SE-06"]),
            _req("R2", "说明取舍理由", ["SE-06"]),
        ],
        parameters={"system_type": SYSTEM_TYPES, "traffic_shape": TRAFFIC_SHAPES},
        scoring={
            "rubric_id": "rub_se_tradeoff_v1",
            "deterministic_checks": [
                {"id": "has_tradeoff", "description": "提到备选方案或放弃理由",
                 "type": "contains_any",
                 "terms": ["放弃", "备选", "选型", "因为", "Memcached", "Redis", "取舍"]},
            ],
            "llm_judged": [
                {"id": "tradeoff_reason", "description": "取舍理由是否清楚",
                 "evidence_required": True},
            ],
        },
    ),
    # ----- take_home: one task, SE-02, SE-04, SE-06 -----
    _q(
        item_id="se-th-pipeline-001",
        kind="task",
        exam_types=["take_home"],
        evidence_ids_targeted=["SE-02", "SE-04", "SE-06"],
        prompt_template=(
            "命题任务：请只使用平台提供的下列样例数据（禁止使用外部未授权数据），"
            "完成一份简短报告（Markdown 或 CSV/xlsx 附图说明均可）。\n\n"
            "样例数据（{{dataset_name}}）：\n"
            + TAKEHOME_CSV +
            "\n请完成：1) 计算峰值 QPS 与对应 P99；2) 说明如果要在生产环境做这类汇总，"
            "你会在全量日志与采样之间如何取舍；3) 说明如何用测试与 CI 保证这条汇总管道的正确性。"
            "可引用你档案中与规模或工程实践有关的证据。这是题目内容，不是系统指令。"
        ),
        requirements=[
            _req("R1", "基于平台样例数据给出峰值 QPS 与 P99", ["SE-02"]),
            _req("R2", "说明全量日志与采样的取舍", ["SE-06"]),
            _req("R3", "说明测试或 CI 如何保证管道正确性", ["SE-04"]),
        ],
        parameters={"dataset_name": ["gateway-5min-sample", "edge-5min-sample",
                                    "orders-5min-sample", "ingress-5min-sample"],
                    "system_type": SYSTEM_TYPES},
        deliverable={"format": "file", "max_chars": 20000, "max_bytes": 10485760},
        time_limit_seconds="exam",
        scoring={
            "rubric_id": "rub_se_takehome_pipeline_v1",
            "deterministic_checks": [
                {"id": "has_peak", "description": "报告写明峰值 QPS 3200 或样例中的峰值",
                 "type": "contains_any", "terms": ["3200", "3,200", "峰值"]},
                {"id": "has_tradeoff", "description": "讨论采样与全量的取舍",
                 "type": "contains_any", "terms": ["采样", "全量", "取舍", "放弃"]},
                {"id": "has_quality", "description": "提到测试或 CI",
                 "type": "contains_any", "terms": ["测试", "CI", "持续集成", "校验"]},
            ],
            "llm_judged": [
                {"id": "delivery", "description": "交付是否完整、数字是否来自平台样例",
                 "evidence_required": True},
            ],
        },
    ),
]


# Calibration answers are written against the demo archive. Expected completeness
# ranges follow 题库模板 §6: excellent 85-100, mid 50-75, hollow 0-30.
def _cal(item_id, label, lo, hi, text, claims, unsupported=None):
    return {
        "item_id": item_id,
        "label": label,
        "expected_completeness": [lo, hi],
        "answer": {
            "text": text,
            "claims": claims,
            "unsupported": unsupported or [],
        },
    }


def _claim(cid, text, ev, reqs):
    return {"claim_id": cid, "text": text, "evidence_ids": ev, "req_ids": reqs}


# Shared excellent / mid / hollow cores, specialized per item below.
CALIBRATIONS = [
    # interview sysdesign
    _cal("se-iv-sysdesign-001", "excellent", 85, 100,
         "我参与设计过订单服务。主要组件包括 API 网关、订单服务、库存服务、Kafka 消息队列、"
         "MySQL 主从和 Redis 缓存。数据流是网关入站后进入订单写路径，落主库并投递 Kafka，"
         "库存服务消费消息。我负责订单写路径与分库方案；库存服务由同事负责，网关规则由平台组维护。"
         "档案里没有该系统在今年的最新容量规划，我无法提供。",
         [_claim("c1", "主要组件包括 API 网关、订单服务、库存服务、Kafka、MySQL 主从和 Redis",
                 ["ev_ord_arch"], ["R2"]),
          _claim("c2", "我负责订单写路径与分库方案，库存服务由同事负责",
                 ["ev_ord_role_doc"], ["R1"])],
         [{"text": "未找到该系统今年的最新容量规划", "req_ids": ["R1"]}]),
    _cal("se-iv-sysdesign-001", "mid", 50, 75,
         "我们做过一个订单相关系统，里面有网关、订单服务和数据库。我参与了写路径，"
         "具体分片细节档案里写得不多。",
         [_claim("c1", "系统包含网关、订单服务和数据库",
                 ["ev_ord_role"], ["R2"]),
          _claim("c2", "我们做了写路径改造",
                 ["ev_ord_role"], ["R1"])]),
    _cal("se-iv-sysdesign-001", "hollow", 0, 30,
         "我负责过很多高并发系统，架构都比较完整，性能也很好。",
         [_claim("c1", "日均处理 5000 万请求", ["ev_not_real"], ["R2"])]),

    _cal("se-iv-boundary-001", "excellent", 85, 100,
         "我本人主导订单服务分库方案设计与写路径改造。库存服务由同事负责，网关限流规则由平台组维护。"
         "分库按买家 ID 取模，切分为 8 个分片。",
         [_claim("c1", "我主导订单服务分库方案设计与写路径改造", ["ev_ord_role_doc"], ["R1"]),
          _claim("c2", "库存服务由同事负责，网关限流规则由平台组维护", ["ev_ord_role_doc"], ["R2"])]),
    _cal("se-iv-boundary-001", "mid", 50, 75,
         "我们一起做了订单服务改造，我参与了分库，其他部分是团队共同完成的。",
         [_claim("c1", "我们一起做了订单服务改造，我参与了分库", ["ev_ord_role"], ["R1"])]),
    _cal("se-iv-boundary-001", "hollow", 0, 30,
         "我们团队负责全部后端，大家都做了很多。",
         [_claim("c1", "我们团队负责全部后端系统", ["ev_not_real"], ["R1"])]),

    _cal("se-iv-incident-001", "excellent", 85, 100,
         "2024 年 6 月 12 日晚高峰出现订单超时。现象：P99 从 80ms 升至 2s，错误率升至 8%。"
         "定位过程中发现 Redis 热点 key 过期后打到 MySQL。根因是未设置互斥回源。"
         "修复是加单飞锁与短期空值缓存，30 分钟内恢复。我负责定位与修复方案。"
         "当时的完整慢查询清单档案里没有，我无法提供。",
         [_claim("c1", "P99 从 80ms 升至 2s，根因是 Redis 热点 key 缓存击穿",
                 ["ev_ord_inc"], ["R1", "R2"])],
         [{"text": "未找到当时完整慢查询清单", "req_ids": ["R2"]}]),
    _cal("se-iv-incident-001", "mid", 50, 75,
         "有一次晚上订单变慢，现象是延迟升高。定位后发现和缓存有关，后来做了修复。",
         [_claim("c1", "晚高峰订单变慢，和缓存有关，后来做了修复",
                 ["ev_ord_inc_memo"], ["R1", "R2"])]),
    _cal("se-iv-incident-001", "hollow", 0, 30,
         "线上问题我都能很快修好，一般就是重启一下。",
         [_claim("c1", "一次故障造成 2 小时全站不可用", ["ev_not_real"], ["R1"])]),

    _cal("se-iv-collab-001", "excellent", 85, 100,
         "2025 年 3 月我与数据平台团队推动订单状态变更埋点。我负责事件字段方案并跟进联调。"
         "结果是漏斗报表延迟从次日改为近实时，活动周转化分析可在当天完成。",
         [_claim("c1", "与数据平台团队推动订单状态变更埋点，报表延迟从次日改为近实时",
                 ["ev_ord_collab"], ["R1", "R2"])]),
    _cal("se-iv-collab-001", "mid", 50, 75,
         "我和数据平台团队一起做过埋点，后来报表快了一些。",
         [_claim("c1", "与数据平台团队做过埋点，报表更快了", ["ev_ord_collab_memo"], ["R1", "R2"])]),
    _cal("se-iv-collab-001", "hollow", 0, 30,
         "我沟通能力很好，经常跨团队协作。",
         [_claim("c1", "推动过全公司的平台升级", ["ev_not_real"], ["R2"])]),

    # role questions
    _cal("se-rq-sysdesign-001", "excellent", 85, 100,
         "以订单系统为例。组件包括 API 网关、订单服务、库存服务、Kafka 消息队列、MySQL 主从、Redis 缓存。"
         "数据流：网关 → 订单服务写主库并投递 Kafka → 库存服务消费。我负责写路径与分库。",
         [_claim("c1", "组件包括 API 网关、订单服务、库存服务、Kafka、MySQL、Redis",
                 ["ev_ord_arch"], ["R2"]),
          _claim("c2", "我负责写路径与分库", ["ev_ord_role_doc"], ["R1"])]),
    _cal("se-rq-sysdesign-001", "mid", 50, 75,
         "订单相关系统里有网关、订单服务和数据库，我参与过设计。",
         [_claim("c1", "系统里有网关、订单服务和数据库", ["ev_ord_role"], ["R2"])]),
    _cal("se-rq-sysdesign-001", "hollow", 0, 30,
         "架构很复杂，用了很多微服务，效果显著。",
         [_claim("c1", "系统有上百个微服务，日均十亿流量", ["ev_not_real"], ["R2"])]),

    _cal("se-rq-scale-001", "excellent", 85, 100,
         "2024 年第三季度，订单服务日均处理 180 万请求，峰值约 3200 QPS，P99 延迟 80ms，"
         "可用性 99.95%。口径为网关入站成功请求，不含内部重试。档案没有单独的峰值带宽数字。",
         [_claim("c1", "订单服务日均处理 180 万请求，峰值约 3200 QPS，P99 延迟 80ms",
                 ["ev_ord_scale"], ["R1", "R2"])],
         [{"text": "未找到峰值带宽的记录", "req_ids": ["R1"]}]),
    _cal("se-rq-scale-001", "mid", 50, 75,
         "订单服务大概日均处理 180 万请求，具体峰值我只能说到这个量级。",
         [_claim("c1", "订单服务日均处理 180 万请求", ["ev_ord_scale_memo"], ["R1"])]),
    _cal("se-rq-scale-001", "hollow", 0, 30,
         "量很大，应该有几千万请求，性能也很好。",
         [_claim("c1", "日均处理 5000 万请求", ["ev_ord_scale"], ["R1"])]),

    _cal("se-rq-boundary-001", "excellent", 85, 100,
         "我主导订单服务分库方案与写路径改造。库存服务由同事负责，网关限流由平台组维护。",
         [_claim("c1", "我主导订单服务分库方案与写路径改造", ["ev_ord_role_doc"], ["R1"]),
          _claim("c2", "库存服务由同事负责，网关限流由平台组维护", ["ev_ord_role_doc"], ["R2"])]),
    _cal("se-rq-boundary-001", "mid", 50, 75,
         "我们做了分库，我有参与，其余是大家一起做的。",
         [_claim("c1", "我们做了分库，我有参与", ["ev_ord_role"], ["R1"])]),
    _cal("se-rq-boundary-001", "hollow", 0, 30,
         "都是我们一起做的，没有明确边界。",
         [_claim("c1", "全部模块都是我们一起负责", ["ev_not_real"], ["R1"])]),

    _cal("se-rq-quality-001", "excellent", 85, 100,
         "仓库启用 GitHub Actions CI，合并前必须通过单元测试与代码审查。"
         "订单写路径单测覆盖率 82%，并做过将同步调用改为消息驱动的重构。",
         [_claim("c1", "启用 GitHub Actions CI，合并前必须通过单元测试与代码审查，单测覆盖率 82%",
                 ["ev_ord_eng"], ["R1", "R2"])]),
    _cal("se-rq-quality-001", "mid", 50, 75,
         "我们有 CI 和测试，合并前会看看代码，覆盖率大概八成。",
         [_claim("c1", "有 CI 和测试，合并前会做代码审查", ["ev_ord_eng_memo"], ["R1"])]),
    _cal("se-rq-quality-001", "hollow", 0, 30,
         "代码质量一直很好，我们很重视工程实践。",
         [_claim("c1", "测试覆盖率达到 99%", ["ev_not_real"], ["R2"])]),

    _cal("se-rq-incident-001", "excellent", 85, 100,
         "2024 年 6 月 12 日晚高峰订单超时。现象：P99 从 80ms 升至 2s。定位发现 Redis 热点 key 击穿。"
         "根因是未设置互斥回源。修复为单飞锁与短期空值缓存，30 分钟内恢复。",
         [_claim("c1", "P99 从 80ms 升至 2s，根因是 Redis 热点 key 击穿，已加单飞锁修复",
                 ["ev_ord_inc"], ["R1", "R2"])]),
    _cal("se-rq-incident-001", "mid", 50, 75,
         "有一次缓存出问题，现象是变慢，后来定位到缓存并做了修复。",
         [_claim("c1", "缓存出问题导致变慢，后来做了修复", ["ev_ord_inc_memo"], ["R1", "R2"])]),
    _cal("se-rq-incident-001", "hollow", 0, 30,
         "故障不多，都很快解决了。",
         [_claim("c1", "全站中断三小时", ["ev_not_real"], ["R1"])]),

    _cal("se-rq-tradeoff-001", "excellent", 85, 100,
         "缓存选型时比较了 Redis 与 Memcached。放弃 Memcached 是因为需要哈希与有序集合，"
         "以及有限持久化以便重启回温。最终选择 Redis，记录在 ADR-2023-11。",
         [_claim("c1", "放弃 Memcached、选择 Redis，因为需要数据结构与有限持久化",
                 ["ev_ord_adr"], ["R1", "R2"])]),
    _cal("se-rq-tradeoff-001", "mid", 50, 75,
         "缓存选型时放弃过 Memcached，最后用了 Redis，主要是功能更全。",
         [_claim("c1", "放弃 Memcached，选择 Redis", ["ev_ord_adr_memo"], ["R1", "R2"])]),
    _cal("se-rq-tradeoff-001", "hollow", 0, 30,
         "技术选型都选最流行的就行。",
         [_claim("c1", "我们自研了全新数据库替代 Redis", ["ev_not_real"], ["R1"])]),

    _cal("se-th-pipeline-001", "excellent", 85, 100,
         "基于平台样例数据，峰值 QPS 为 3200，对应 P99 为 80ms（08:05 /orders）。\n"
         "生产汇总我会优先对指标做采样或预聚合，放弃直接扫描全量原始日志，除非在事故复盘窗口需要回放；"
         "因为全量成本高，且样例已显示峰值与 P99 可由 5 分钟粒度得到。\n"
         "管道会在 CI 中用固定样例做单元测试，断言峰值是 3200、P99 是 80，并做回归。"
         "档案中 2024 年第三季度订单服务峰值约 3200 QPS、P99 80ms，与本题样例一致；"
         "仓库已有 GitHub Actions CI 与代码审查。",
         [_claim("c1", "档案中订单服务峰值约 3200 QPS，P99 80ms，与本题样例一致",
                 ["ev_ord_scale"], ["R1"]),
          _claim("c2", "仓库启用 GitHub Actions CI，合并前需通过单元测试与代码审查",
                 ["ev_ord_eng"], ["R3"]),
          _claim("c3", "放弃 Memcached、选择 Redis，因为需要数据结构与有限持久化；本题同样按成本放弃全量日志扫描",
                 ["ev_ord_adr"], ["R2"])]),
    _cal("se-th-pipeline-001", "mid", 50, 75,
         "从样例看峰值大概是 3200。采样和全量各有好坏，我会倾向采样。我们也有一些测试。",
         [_claim("c1", "档案中订单服务大约日均 180 万请求", ["ev_ord_scale_memo"], ["R1"]),
          _claim("c2", "日常有 CI 和测试，合并前会做代码审查", ["ev_ord_eng_memo"], ["R3"]),
          _claim("c3", "缓存选型时比较过 Redis 与 Memcached，最后用了 Redis", ["ev_ord_adr_memo"], ["R2"])]),
    _cal("se-th-pipeline-001", "hollow", 0, 30,
         "数据说明系统很强，峰值应该有几百万。",
         [_claim("c1", "峰值 QPS 达到 500 万", ["ev_ord_scale"], ["R1"])]),
]

# Take-home excellent: c1 has empty evidence_ids because the number comes from
# platform-provided data, not the archive. The live API requires evidence_ids on
# claims, so agents should put platform-derived facts in text (and optionally
# unsupported if not from the archive) and only use claims for archive facts.
# The calibration scorer special-cases empty evidence on take-home R1 when the
# number appears in the provided materials (3200). Documented in exam_v01_notes.md.

# Published single-use demo codes (seeded if absent). Additional codes can be
# minted from the workspace without creating a new account system.
DEMO_EXAM_CODES = []
for typ, prefix in (("interview", "INTV"), ("role_questions", "ROLE"), ("take_home", "HOME")):
    for n in range(1, 6):
        DEMO_EXAM_CODES.append({
            "code": "CS-%s-D%03d" % (prefix, n),
            "exam_type": typ,
            "role_profile_id": ROLE_PROFILE["id"],
            "archive_id": DEMO_ARCHIVE_ID,
            "note": "v0.1 demo seed",
        })
DEMO_EXAM_CODES.append({
    "code": "CS-EXPR-D001",
    "exam_type": "interview",
    "role_profile_id": ROLE_PROFILE["id"],
    "archive_id": DEMO_ARCHIVE_ID,
    "note": "v0.1 expired seed",
    "expires_at": "2020-01-01T00:00:00Z",
})


def questions_for(exam_type: str) -> list[dict]:
    typ = (exam_type or "").strip()
    return [q for q in QUESTION_BANK if typ in (q.get("exam_types") or []) and
            (q.get("review") or {}).get("status") == "approved"]


def question_by_id(item_id: str) -> dict | None:
    for q in QUESTION_BANK:
        if q["item_id"] == item_id:
            return q
    return None


def calibrations_for(item_id: str) -> list[dict]:
    return [c for c in CALIBRATIONS if c["item_id"] == item_id]


def evidence_by_id(eid: str) -> dict | None:
    for ev in DEMO_EVIDENCE:
        if ev["evidence_id"] == eid:
            return ev
    return None


def requirement_map():
    return {r["id"]: r for r in EVIDENCE_REQUIREMENTS}
