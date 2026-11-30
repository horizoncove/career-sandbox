# -*- coding: utf-8 -*-
"""Industry benchmark skill profiles for the four standard jobs.

This is a *compiled* baseline, not an official standard: each profile is
aligned to public, citable sources (roadmaps, leveling guides, SRE/OWASP docs,
developer surveys) and to the platform's own eight evidence requirements.
Sources are listed per job and shown in the report, so a reader can check
every claim. Nothing here is generated per candidate.

Seniority uses the same profile at every level; what changes is the scale and
impact of the evidence, matching the platform's rule for SE-01..SE-08.
"""
from __future__ import annotations

BENCHMARK_VERSION = "2026.11"

# Public references. `used` says what part of the profile each one backs.
SOURCES = {
    "roadmap-backend": {
        "name": "roadmap.sh · Backend Developer Roadmap",
        "url": "https://roadmap.sh/backend",
        "used": "后端技能盘与先后顺序",
    },
    "roadmap-frontend": {
        "name": "roadmap.sh · Frontend Developer Roadmap",
        "url": "https://roadmap.sh/frontend",
        "used": "前端技能盘与先后顺序",
    },
    "roadmap-data": {
        "name": "roadmap.sh · Data Analyst Roadmap",
        "url": "https://roadmap.sh/data-analyst",
        "used": "数据基础与工具面",
    },
    "ladders": {
        "name": "Progressive Engineering Ladders · public leveling framework",
        "url": "https://www.engineeringladders.com/",
        "used": "各级别对责任、影响力、判断力的要求",
    },
    "sre": {
        "name": "Google SRE Book",
        "url": "https://sre.google/sre-book/table-of-contents/",
        "used": "可靠性、监控告警、事故复盘",
    },
    "owasp": {
        "name": "OWASP Top 10",
        "url": "https://owasp.org/www-project-top-ten/",
        "used": "应用安全基线",
    },
    "twelve-factor": {
        "name": "The Twelve-Factor App",
        "url": "https://12factor.net/",
        "used": "服务化、配置与部署基线",
    },
    "survey": {
        "name": "Stack Overflow Developer Survey 2024",
        "url": "https://survey.stackoverflow.co/2024/",
        "used": "常见技术栈与工具使用面",
    },
    "vitals": {
        "name": "web.dev · Core Web Vitals",
        "url": "https://web.dev/articles/vitals",
        "used": "前端性能指标口径（LCP/INP/CLS）",
    },
    "dbt": {
        "name": "dbt Docs",
        "url": "https://docs.getdbt.com/",
        "used": "数据建模、测试与文档化",
    },
    "airflow": {
        "name": "Apache Airflow Docs",
        "url": "https://airflow.apache.org/docs/",
        "used": "管道编排、调度与重跑",
    },
}

NOTE = {
    "zh": "没有唯一的官方标准。这里把 HR 与用人团队普遍使用的筛选项，对齐到公开路线图、职级指南和工程手册，"
          "做成可逐条核对的基准；平台只做汇编，不发明标准。候选人的状态按档案证据对照，不代表录用结论。",
    "en": "There is no single official standard. This profile aligns what HR and hiring teams commonly screen for "
          "with public roadmaps, leveling guides, and engineering handbooks, so every line can be checked. "
          "The platform compiles, it does not invent. Candidate states come from archive evidence and are not a hiring verdict.",
}

BENCHMARKS = {
    "se-backend": {
        "title": {"zh": "后端工程师 · 行业基准技能配置", "en": "Backend engineer · benchmark skill profile"},
        "summary": {
            "zh": "企业招后端看的是一条链：接口与数据能设计、规模能算、线上能兜、故障能定位。"
                  "技能盘可以换栈，这四件事换不掉。",
            "en": "Backend hiring checks one chain: design the API and data, estimate scale, keep production up, "
                  "and locate incidents. The stack changes; these four do not.",
        },
        "must": [
            {"id": "BM-BE-01", "skill": {"zh": "接口与契约设计", "en": "API and contract design"},
             "level": {"zh": "独立定义 HTTP/REST 端口、错误码与幂等策略，写清调用方怎么用",
                       "en": "Define endpoints, error codes, and idempotency independently, with a usable contract"},
             "se": ["SE-01"], "why": {"zh": "面试第一个问题通常是「你设计过什么接口，怎么保证不重复扣款」",
                                       "en": "The first interview question is usually what API you designed and how you prevented double charges"}},
            {"id": "BM-BE-02", "skill": {"zh": "数据建模与存储选型", "en": "Data modeling and storage choice"},
             "level": {"zh": "说清表结构与索引、事务边界、缓存与库的取舍", "en": "Explain schema, indexes, transaction boundaries, and cache-vs-database trade-offs"},
             "se": ["SE-01", "SE-06"], "why": {"zh": "HR 与用人经理都怕「只会 CRUD、不懂数据会怎么坏」",
                                                "en": "Hiring teams fear CRUD-only engineers who do not know how data breaks"}},
            {"id": "BM-BE-03", "skill": {"zh": "规模与性能", "en": "Scale and performance"},
             "level": {"zh": "给出 QPS、P99、容量估算，做过压测或线上定位", "en": "Give QPS, P99, capacity estimates; has run load tests or production diagnosis"},
             "se": ["SE-02"], "why": {"zh": "不带数字的「性能优化」在筛选里基本不算证据", "en": "Performance claims without numbers rarely count as evidence"}},
            {"id": "BM-BE-04", "skill": {"zh": "可靠性与故障处理", "en": "Reliability and incident handling"},
             "level": {"zh": "有监控告警、超时重试、降级预案；讲得清一次故障的定位与复盘",
                       "en": "Monitoring, timeouts/retries, degradation plans; can walk through locating and reviewing one incident"},
             "se": ["SE-05"], "why": {"zh": "后端岗位的成本大头在线上，能不能兜住是硬门槛", "en": "Most backend cost sits in production; the ability to keep it up is a hard bar"}},
            {"id": "BM-BE-05", "skill": {"zh": "工程实践", "en": "Engineering practice"},
             "level": {"zh": "测试、代码评审、CI 至少落地两项，能说出具体做法", "en": "Tests, code review, and CI in practice, with specifics"},
             "se": ["SE-04"], "why": {"zh": "团队协作能力最便宜的证明就是别人能接你的代码", "en": "The cheapest proof of teamwork is that others can pick up your code"}},
            {"id": "BM-BE-06", "skill": {"zh": "安全基线", "en": "Security baseline"},
             "level": {"zh": "鉴权、输入校验、敏感数据边界清楚，知道 OWASP 常见项",
                       "en": "Clear on authn/authz, input validation, and sensitive-data boundaries; knows common OWASP items"},
             "se": ["SE-04", "SE-06"], "why": {"zh": "出过一次事故，履历再漂亮也会被追问", "en": "One security incident draws questions no matter how strong the CV"}},
            {"id": "BM-BE-07", "skill": {"zh": "发布与变更", "en": "Release and change"},
             "level": {"zh": "灰度、回滚、配置与密钥管理有固定做法", "en": "Established practice for canaries, rollback, config, and secrets"},
             "se": ["SE-05", "SE-07"], "why": {"zh": "能安全改线上，比能写新功能更值钱", "en": "Changing production safely is worth more than adding features"}},
        ],
        "plus": [
            {"zh": "消息队列与异步链路（削峰、幂等消费、重试队列）", "en": "Queues and async paths (buffering, idempotent consumers, retry queues)"},
            {"zh": "分库分表或多租户隔离的实操经验", "en": "Hands-on sharding or multi-tenant isolation"},
            {"zh": "成本与容量意识：能说清这套系统每月花在哪", "en": "Cost and capacity awareness: where the monthly bill goes"},
            {"zh": "跨团队推动的接口改造或迁移项目", "en": "Cross-team API changes or migrations you drove"},
        ],
        "red_lines": [
            {"zh": "只会 CRUD，说不清一次线上故障怎么定位", "en": "CRUD only; cannot explain how one incident was located"},
            {"zh": "所有数字都是「提升了很多」，没有基线或口径", "en": "All figures are \"much better\", with no baseline or definition"},
            {"zh": "把团队成果说成个人成果", "en": "Team outcomes presented as personal outcomes"},
            {"zh": "出过安全事故却讲不清边界在哪", "en": "Had a security incident but cannot explain the boundary"},
        ],
        "sources": ["roadmap-backend", "ladders", "sre", "owasp", "twelve-factor", "survey"],
    },
    "se-frontend": {
        "title": {"zh": "前端工程师 · 行业基准技能配置", "en": "Frontend engineer · benchmark skill profile"},
        "summary": {
            "zh": "前端招聘越来越看两件事：性能有没有指标、交付能不能少返工。会框架不等于会前端。",
            "en": "Frontend hiring increasingly checks two things: measured performance and low-rework delivery. "
                  "Knowing a framework is not the same as knowing the frontend.",
        },
        "must": [
            {"id": "BM-FE-01", "skill": {"zh": "HTML/CSS/JS 基础与语义", "en": "HTML/CSS/JS fundamentals and semantics"},
             "level": {"zh": "布局、层叠、事件循环、可访问性语义能讲清并用于代码",
                       "en": "Layout, cascade, event loop, and accessibility semantics explained and applied"},
             "se": ["SE-04"], "why": {"zh": "框架换代后，剩下的就是基础和调试能力", "en": "When frameworks change, fundamentals and debugging remain"}},
            {"id": "BM-FE-02", "skill": {"zh": "组件化与状态管理", "en": "Componentization and state management"},
             "level": {"zh": "能说清组件边界、状态流向与框架的更新机制，不只背 API",
                       "en": "Explain component boundaries, state flow, and the framework's update model, not just APIs"},
             "se": ["SE-01"], "why": {"zh": "复杂页面返工，多半是组件边界没设计好", "en": "Most complex-page rework comes from bad component boundaries"}},
            {"id": "BM-FE-03", "skill": {"zh": "性能指标", "en": "Performance metrics"},
             "level": {"zh": "用 LCP/INP/CLS 说话，知道构建体积、缓存、图片与字体怎么影响指标",
                       "en": "Speaks in LCP/INP/CLS and knows how bundles, caching, images, and fonts move them"},
             "se": ["SE-02"], "why": {"zh": "「感觉快了」在面试里不算数，指标才算", "en": "Feeling faster does not count in interviews; metrics do"}},
            {"id": "BM-FE-04", "skill": {"zh": "工程化与兼容", "en": "Build tooling and compatibility"},
             "level": {"zh": "构建、包体拆分、缓存策略、浏览器兼容与降级方案有实操",
                       "en": "Hands-on with builds, code splitting, caching, browser compatibility, and fallbacks"},
             "se": ["SE-04"], "why": {"zh": "交付慢、报错多，多半是工程化欠账", "en": "Slow delivery and noisy errors usually mean tooling debt"}},
            {"id": "BM-FE-05", "skill": {"zh": "接口联调与边界处理", "en": "API integration and edge states"},
             "level": {"zh": "空态、错误态、加载态、弱网与超时都有处理方案",
                       "en": "Empty, error, loading, slow-network, and timeout states all handled"},
             "se": ["SE-07"], "why": {"zh": "线上体验事故多出在异常分支", "en": "Most UX incidents come from exception branches"}},
            {"id": "BM-FE-06", "skill": {"zh": "测试", "en": "Testing"},
             "level": {"zh": "单测、组件测试、端到端至少覆盖两层，知道哪里不值得测",
                       "en": "At least two of unit, component, and end-to-end tests; knows what is not worth testing"},
             "se": ["SE-04"], "why": {"zh": "没有测试的前端交付，返工成本最高", "en": "Untested frontend delivery has the highest rework cost"}},
            {"id": "BM-FE-07", "skill": {"zh": "可观测性", "en": "Observability"},
             "level": {"zh": "错误上报、性能监控、用户行为埋点能定位到具体版本",
                       "en": "Error reporting, performance monitoring, and event tracking that pinpoint a release"},
             "se": ["SE-05"], "why": {"zh": "用户报障时，能不能 10 分钟内定位决定口碑", "en": "Locating a user report within ten minutes decides the reputation"}},
        ],
        "plus": [
            {"zh": "设计系统或组件库的搭建与维护", "en": "Building and maintaining a design system or component library"},
            {"zh": "SSR/SSG 或流式渲染的落地经验", "en": "Hands-on SSR/SSG or streaming rendering"},
            {"zh": "跨端（小程序/桌面/移动）一致性方案", "en": "Consistent cross-platform (mini-program/desktop/mobile) delivery"},
            {"zh": "无障碍（a11y）与国际化实践", "en": "Accessibility (a11y) and internationalization practice"},
        ],
        "red_lines": [
            {"zh": "只会拼页面，讲不清状态从哪来到哪去", "en": "Assembles pages but cannot trace state from source to use"},
            {"zh": "性能只说「优化了」，给不出任何指标", "en": "Performance is only \"optimized\", with no metric"},
            {"zh": "交付作品没有测试也没有错误处理", "en": "Deliverables with no tests and no error handling"},
            {"zh": "把设计稿当需求，从不追问边界情况", "en": "Treats the design file as the spec and never asks about edge cases"},
        ],
        "sources": ["roadmap-frontend", "ladders", "vitals", "owasp", "survey"],
    },
    "se-fullstack": {
        "title": {"zh": "全栈工程师 · 行业基准技能配置", "en": "Full-stack engineer · benchmark skill profile"},
        "summary": {
            "zh": "全栈不是「前端会一点后端会一点」，而是能独立把一条业务链路从界面做到数据库再交付上线。",
            "en": "Full-stack does not mean \"a bit of frontend and a bit of backend\"; it means owning one business "
                  "flow from UI to database and getting it live.",
        },
        "must": [
            {"id": "BM-FS-01", "skill": {"zh": "端到端链路设计", "en": "End-to-end flow design"},
             "level": {"zh": "从页面到接口到数据存储，能画清一条链路的调用与数据流",
                       "en": "From page to API to storage, can map calls and data flow for one flow"},
             "se": ["SE-01"], "why": {"zh": "全栈的核心价值就是不丢环节", "en": "The core value of full-stack is not dropping links"}},
            {"id": "BM-FS-02", "skill": {"zh": "前端工程", "en": "Frontend engineering"},
             "level": {"zh": "组件化、性能指标、构建与兼容能独立处理", "en": "Componentization, metrics, build, and compatibility handled independently"},
             "se": ["SE-04", "SE-02"], "why": {"zh": "全栈也要能对用户体验负责", "en": "Full-stack still owns the user's experience"}},
            {"id": "BM-FS-03", "skill": {"zh": "后端基础", "en": "Backend fundamentals"},
             "level": {"zh": "数据建模、鉴权、并发与事务边界说得清", "en": "Clear on modeling, auth, concurrency, and transaction boundaries"},
             "se": ["SE-01"], "why": {"zh": "后端基础不牢，链路到数据层就断", "en": "Weak backend fundamentals break the chain at the data layer"}},
            {"id": "BM-FS-04", "skill": {"zh": "部署与运维", "en": "Deployment and operations"},
             "level": {"zh": "CI/CD、环境配置、日志监控能自己搭", "en": "Can set up CI/CD, environments, logging, and monitoring"},
             "se": ["SE-04", "SE-05"], "why": {"zh": "「能上线」是全栈和前端的分水岭", "en": "Shipping it is what separates full-stack from frontend"}},
            {"id": "BM-FS-05", "skill": {"zh": "跨层排障", "en": "Cross-layer debugging"},
             "level": {"zh": "从前端报错一路查到接口、日志与数据", "en": "Trace from a frontend error through API, logs, and data"},
             "se": ["SE-05"], "why": {"zh": "全栈最值钱的能力是缩短定位时间", "en": "The most valuable full-stack skill is shorter time-to-cause"}},
            {"id": "BM-FS-06", "skill": {"zh": "技术选型与取舍", "en": "Technology trade-offs"},
             "level": {"zh": "框架、云服务、自建的取舍能算成本和维护量", "en": "Weigh frameworks, cloud services, and self-hosting by cost and maintenance"},
             "se": ["SE-06"], "why": {"zh": "全栈最容易被问「为什么这么选」", "en": "Full-stack candidates are asked \"why this choice\" most often"}},
            {"id": "BM-FS-07", "skill": {"zh": "交付节奏与协作", "en": "Delivery rhythm and collaboration"},
             "level": {"zh": "能独立拆任务、给出里程碑并和产品对齐", "en": "Break down work, set milestones, and align with product"},
             "se": ["SE-07"], "why": {"zh": "单人链路的岗位，交付节奏就是可信度", "en": "In a single-owner flow, delivery rhythm is credibility"}},
        ],
        "plus": [
            {"zh": "云原生（容器、Serverless）的落地经验", "en": "Hands-on cloud-native (containers, serverless)"},
            {"zh": "低代码/内部工具的边界判断", "en": "Judgment on low-code and internal tooling boundaries"},
            {"zh": "小型团队的从 0 到 1 产品经历", "en": "0-to-1 product experience in a small team"},
            {"zh": "基础的安全与合规意识", "en": "Baseline security and compliance awareness"},
        ],
        "red_lines": [
            {"zh": "前后端都只到「能跑」，讲不清一条完整链路", "en": "Both ends only \"run\", with no coherent full flow"},
            {"zh": "没有自己交付上线的项目", "en": "No project they shipped themselves"},
            {"zh": "遇到问题第一反应是重启或换框架", "en": "First reaction to a problem is restarting or swapping frameworks"},
            {"zh": "所有工作都等别人安排", "en": "Waits for others to assign every task"},
        ],
        "sources": ["roadmap-backend", "roadmap-frontend", "ladders", "twelve-factor", "survey"],
    },
    "se-data": {
        "title": {"zh": "数据工程师 · 行业基准技能配置", "en": "Data engineer · benchmark skill profile"},
        "summary": {
            "zh": "数据岗的信任来自两件事：口径讲得清、管道重跑得住。工具会换，这两条是底线。",
            "en": "Trust in data roles comes from two things: a definition you can defend and a pipeline that reruns safely. "
                  "Tools change; these two are the floor.",
        },
        "must": [
            {"id": "BM-DE-01", "skill": {"zh": "SQL 与数据建模", "en": "SQL and data modeling"},
             "level": {"zh": "维度建模、分区、索引、窗口函数能独立设计", "en": "Dimensional modeling, partitioning, indexes, and window functions independently"},
             "se": ["SE-01"], "why": {"zh": "数据岗的第一道筛子就是 SQL 深度", "en": "SQL depth is the first filter for data roles"}},
            {"id": "BM-DE-02", "skill": {"zh": "管道与调度", "en": "Pipelines and scheduling"},
             "level": {"zh": "DAG 设计、依赖、重跑与幂等说得清", "en": "DAG design, dependencies, reruns, and idempotency explained"},
             "se": ["SE-04"], "why": {"zh": "不能重跑的管道等于没有管道", "en": "A pipeline that cannot rerun is no pipeline"}},
            {"id": "BM-DE-03", "skill": {"zh": "数据质量与对账", "en": "Data quality and reconciliation"},
             "level": {"zh": "空值、重复、口径漂移有检查与告警；能对账", "en": "Checks and alerts for nulls, duplicates, and definition drift; can reconcile"},
             "se": ["SE-04", "SE-05"], "why": {"zh": "数据错了没人发现，是数据岗最贵的事故", "en": "Undetected bad data is the most expensive data incident"}},
            {"id": "BM-DE-04", "skill": {"zh": "规模与性能", "en": "Scale and performance"},
             "level": {"zh": "数据量、倾斜、批流窗口与资源成本有量化判断", "en": "Quantified judgment on volume, skew, batch/stream windows, and cost"},
             "se": ["SE-02"], "why": {"zh": "同样的逻辑，跑 3 小时还是 30 分钟差别很大", "en": "Same logic, three hours vs thirty minutes is a different job"}},
            {"id": "BM-DE-05", "skill": {"zh": "指标口径与业务解释", "en": "Metric definitions and business framing"},
             "level": {"zh": "能写清一个指标的定义、口径与使用边界", "en": "Write down a metric's definition, scope, and limits"},
             "se": ["SE-06"], "why": {"zh": "口径讲不清，报表就没人敢用", "en": "If the definition is unclear, nobody trusts the report"}},
            {"id": "BM-DE-06", "skill": {"zh": "数据安全与权限", "en": "Data security and access"},
             "level": {"zh": "分级、脱敏、最小权限与审计有意识也有做法", "en": "Classification, masking, least privilege, and audit, in practice"},
             "se": ["SE-04"], "why": {"zh": "数据泄露对数据岗是一票否决", "en": "A data leak is disqualifying for data roles"}},
            {"id": "BM-DE-07", "skill": {"zh": "故障排查", "en": "Incident diagnosis"},
             "level": {"zh": "延迟、重复、丢失三类问题有定位路径", "en": "Known paths for latency, duplication, and data loss"},
             "se": ["SE-05"], "why": {"zh": "凌晨告警时，排查路径比工具重要", "en": "At 3 a.m., the diagnostic path matters more than the tool"}},
        ],
        "plus": [
            {"zh": "实时链路（Flink/Kafka）的落地经验", "en": "Hands-on real-time (Flink/Kafka) pipelines"},
            {"zh": "湖仓一体与元数据治理", "en": "Lakehouse and metadata governance"},
            {"zh": "数据成本治理（存储与计算）", "en": "Data cost governance (storage and compute)"},
            {"zh": "BI 与业务方的需求转译", "en": "Translating BI and business requests"},
        ],
        "red_lines": [
            {"zh": "只会写 SQL，说不清指标口径", "en": "SQL only; cannot explain a metric definition"},
            {"zh": "管道没有重跑和对账设计", "en": "Pipelines without rerun or reconciliation design"},
            {"zh": "说不清数据权限边界", "en": "Cannot explain data access boundaries"},
            {"zh": "报表出过错但讲不清怎么发现的", "en": "Had a report error but cannot explain how it was found"},
        ],
        "sources": ["roadmap-data", "ladders", "dbt", "airflow", "survey"],
    },
}

STATE_LABEL = {
    "有证据": {"zh": "有证据", "en": "Evidence"},
    "弱证据": {"zh": "弱证据", "en": "Weak"},
    "缺口": {"zh": "缺口", "en": "Gap"},
}


def _pick(block, lang: str):
    if isinstance(block, str):
        return block
    if not isinstance(block, dict):
        return block
    return block.get(lang) or block.get("en") or block.get("zh")


def get_benchmark(job_id: str, lang: str = "zh") -> dict | None:
    raw = BENCHMARKS.get(job_id)
    if not raw:
        return None
    src = []
    for key in raw["sources"]:
        s = SOURCES.get(key)
        if s:
            src.append({"key": key, "name": s["name"], "url": s["url"], "used": s["used"]})
    return {
        "version": BENCHMARK_VERSION,
        "job_id": job_id,
        "title": _pick(raw["title"], lang),
        "summary": _pick(raw["summary"], lang),
        "must": [
            {
                "id": it["id"],
                "skill": _pick(it["skill"], lang),
                "level": _pick(it["level"], lang),
                "why": _pick(it["why"], lang),
                "se": list(it["se"]),
            }
            for it in raw["must"]
        ],
        "plus": [_pick(p, lang) for p in raw["plus"]],
        "red_lines": [_pick(r, lang) for r in raw["red_lines"]],
        "sources": src,
        "note": _pick(NOTE, lang),
        "seniority_note": {
            "zh": "同一套配置，初级/中级/高级的差别体现在证据的规模与影响范围，和平台八项要求的定级口径一致。",
            "en": "One profile for all levels; what changes is the scale and impact of the evidence, matching the platform's rule for the eight requirements.",
        }.get(lang) or _pick({"zh": "同一套配置，级别差异体现在证据规模与影响范围。",
                              "en": "One profile; levels differ by the scale and impact of the evidence."}, lang),
    }


def with_coverage(bench: dict, states: dict | None, lang: str = "zh") -> dict:
    """Attach the candidate's state to each must-have row and summarize.

    `states` maps requirement id -> 有证据 / 弱证据 / 缺口. A must-have row takes
    the best state among its mapped requirements.
    """
    states = states or {}
    rank = {"有证据": 0, "弱证据": 1, "缺口": 2}
    must = []
    covered = 0
    for it in bench.get("must") or []:
        found = [states.get(se) for se in it.get("se") or [] if states.get(se)]
        if not found:
            state = "有证据"  # requirement not in the gap list -> evidence exists
        else:
            state = sorted(found, key=lambda s: rank.get(s, 3))[0]
        row = dict(it)
        row["state"] = state
        row["state_label"] = _pick(STATE_LABEL.get(state, state), lang)
        row["covered"] = state == "有证据"
        if row["covered"]:
            covered += 1
        must.append(row)
    total = len(must)
    out = dict(bench)
    out["must"] = must
    out["coverage"] = {
        "covered": covered,
        "total": total,
        "pct": int(round(100.0 * covered / total)) if total else 0,
    }
    return out
