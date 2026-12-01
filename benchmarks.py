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
    "mcp": {
        "name": "Model Context Protocol Specification",
        "url": "https://modelcontextprotocol.io/specification",
        "used": "Agent 工具、资源与上下文接入协议边界",
    },
    "owasp-llm": {
        "name": "OWASP Top 10 for Large Language Model Applications",
        "url": "https://owasp.org/www-project-top-10-for-large-language-model-applications/",
        "used": "提示注入、越权工具调用与敏感信息防泄漏基线",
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
    "se-agent": {
        "title": {"zh": "AI / Agent 工程师 · 行业基准技能配置", "en": "AI / Agent engineer · benchmark skill profile"},
        "summary": {
            "zh": "企业招 AI / Agent 工程师看的不是会调 API，而是四条硬线：工具契约与权限边界说得清、检索与上下文幻觉控得住、评测集与回归自动化跑得通、线上超时与成本算得明。",
            "en": "Hiring for AI / Agent engineers checks four hard lines: clear tool contracts and permission boundaries, grounded retrieval, automated evals, and production latency/cost control.",
        },
        "must": [
            {"id": "BM-AG-01", "skill": {"zh": "Agent 编排与工具契约", "en": "Agent orchestration and tool contracts"},
             "level": {"zh": "独立设计 Function Calling / MCP 工具 schema、状态流转与失败回退策略",
                       "en": "Design Function Calling / MCP schemas, state transitions, and fallback paths independently"},
             "se": ["SE-01"], "why": {"zh": "工具边界定义不清，Agent 上线就会死循环或越权", "en": "Unclear tool contracts cause loops or privilege escalation in production"}},
            {"id": "BM-AG-02", "skill": {"zh": "RAG 与上下文工程", "en": "RAG and context engineering"},
             "level": {"zh": "掌握分块、召回重排、证据引用校验与长上下文压缩，对无证据拒答有硬约束",
                       "en": "Chunking, reranking, citation verification, context compaction, and strict abstention without evidence"},
             "se": ["SE-01", "SE-06"], "why": {"zh": "控不住幻觉的系统无法交付给真实业务", "en": "Unbounded hallucination blocks production adoption"}},
            {"id": "BM-AG-03", "skill": {"zh": "评测集与自动化回归", "en": "Evaluation sets and automated regression"},
             "level": {"zh": "建立黄金评测集与确定性判分规则，每次改 Prompt / 换模型必跑回归对比",
                       "en": "Build golden eval sets and deterministic rubrics; run regression on every prompt or model change"},
             "se": ["SE-04"], "why": {"zh": "没有评测集就只能靠体感调参，改一处坏三处", "en": "Without evals, tuning is guesswork and breaks existing cases"}},
            {"id": "BM-AG-04", "skill": {"zh": "延迟、吞吐与 Token 成本", "en": "Latency, throughput, and token cost"},
             "level": {"zh": "算清首字延迟（TTFT）、端到端耗时、大小模型分层路由与单次任务成本",
                       "en": "Quantify TTFT, end-to-end latency, model tier routing, and cost per task"},
             "se": ["SE-02", "SE-06"], "why": {"zh": "跑得通但太慢或太贵的 Agent 活不过试运营", "en": "Agents that are too slow or costly fail after the pilot"}},
            {"id": "BM-AG-05", "skill": {"zh": "线上排障与轨迹复盘", "en": "Production debugging and trace replay"},
             "level": {"zh": "对工具报错、模型超时、越界调用有完整 Trace 记录与熔断降级方案",
                       "en": "Full trace logging, circuit breaking, and fallback for tool failures and model timeouts"},
             "se": ["SE-05"], "why": {"zh": "多步 Agent 出错时，没有 Trace 根本找不到哪一步歪了", "en": "Multi-step failures are impossible to diagnose without traces"}},
            {"id": "BM-AG-06", "skill": {"zh": "安全护栏与人机边界", "en": "Safety guardrails and human-in-the-loop"},
             "level": {"zh": "防提示注入、脱敏凭据、破坏性动作强制人工确认，写清个人负责模块",
                       "en": "Prompt-injection defense, secret scrubbing, mandatory human approval on destructive actions"},
             "se": ["SE-03", "SE-07"], "why": {"zh": "一次越权删库或密钥泄露就能毁掉整个团队信任", "en": "One unauthorized action or secret leak destroys trust"}},
        ],
        "plus": [
            {"zh": "自建 MCP Server 或跨端 Agent 工具链落地经验", "en": "Hands-on custom MCP server or cross-surface agent tooling"},
            {"zh": "多模型网关路由与故障自动切换实战", "en": "Multi-model gateway routing and automatic failover"},
            {"zh": "端到端业务闭环交付并带来可量化的效率提升", "en": "End-to-end workflow delivery with quantified efficiency gains"},
        ],
        "red_lines": [
            {"zh": "只调过聊天接口，没有评测集也没有错误兜底", "en": "Only called chat APIs with no evals or error fallbacks"},
            {"zh": "放任模型直接执行破坏性写操作或把密钥塞进提示词", "en": "Lets models run destructive writes unguarded or puts secrets in prompts"},
            {"zh": "给不出延迟、准确率、成本中任何一个真实数字", "en": "Cannot give a single real metric on latency, accuracy, or cost"},
        ],
        "sources": ["mcp", "owasp-llm", "sre", "ladders", "survey"],
    },
}

# ---- working setup: what a strong person in this job actually runs
# Model advice is by capability tier, not by vendor, because the market moves.

def _L(zh: str, en: str) -> dict:
    return {"zh": zh, "en": en}


MODEL_GUIDE = [
    _L("主力干活：选代码能力强、能多文件改动、改完能跑测试的旗舰模型；用它写实现和修 bug。",
       "Main work: a flagship model with strong coding, multi-file edits, and tests it can run after changing code."),
    _L("长文与评审：优先上下文 200k 以上或能接 RAG 的模型，一次读完设计文档、日志和 PR 再下结论。",
       "Long context and review: prefer 200k+ context or RAG-backed models that read the design, logs, and PR at once."),
    _L("快活与批处理：分类、摘要、告警聚类用便宜快模型；不要拿旗舰模型跑批量任务。",
       "Fast and batch work: cheap fast models for classification, summaries, and alert clustering; do not burn flagship tokens."),
    _L("交叉验证：重要结论至少用两个模型各跑一次，结论不一致就回原文和测试，不取平均。",
       "Cross-check: run important conclusions through two models; when they disagree, go back to the source and tests, never average."),
    _L("红线：密钥、客户数据、未脱敏日志不进公共对话；能本地跑的就本地。",
       "Red line: keys, customer data, and unmasked logs stay out of public chats; run locally where possible."),
]

HUMAN_COMMON = [
    _L("先判断影响面再动手：影响谁、最坏结果是什么，再决定快慢。",
       "Judge the blast radius first: who is affected and what is the worst case, then decide how fast to move."),
    _L("诚实边界：不知道就说不知道，缺证据标缺口，不编。",
       "Honest edges: say you do not know, mark evidence gaps, never fabricate."),
    _L("破坏性动作先问：删数据、发版、改生产配置，拿到当下的指令再动。",
       "Ask before destructive work: deleting data, releasing, or changing production config waits for an explicit go-ahead."),
    _L("结论先行：写给别人的东西先结论再证据，写清谁该做下一步。",
       "Lead with the conclusion: conclusion first, then evidence, then who does what next."),
    _L("保留反例：给判断时附上它不成立的条件，避免过度自信。",
       "Keep the counterexample: state when your judgment stops being true, so confidence stays earned."),
]

SETUP_LABELS = {
    "model": _L("大模型选择", "Model choice"),
    "workflow": _L("工作流", "Workflow"),
    "human": _L("人类思维", "Human judgment"),
    "toolkit": _L("工具链", "Toolkit"),
    "metrics": _L("衡量指标", "Metrics"),
}

SETUP = {
    "se-backend": {
        "model": [
            _L("压测报告与线上日志用长上下文模型一次读完；写接口和 SQL 用代码模型。",
               "Long-context models for load-test reports and production logs; coding models for APIs and SQL."),
        ],
        "workflow": [
            _L("需求与边界：确认要解决什么问题、明确不做什么。", "Requirement and boundary: fix the problem and what is out of scope."),
            _L("契约先行：先定端口、错误码、幂等与数据模型。", "Contract first: endpoints, error codes, idempotency, data model."),
            _L("实现与单测：边写边测，先跑通关键路径。", "Implement with tests: keep the critical path green."),
            _L("压测与容量：按预估流量压一轮，记下 P99 与瓶颈。", "Load test and capacity: run at expected traffic, record P99 and the bottleneck."),
            _L("灰度发布：小流量、可回滚、留 feature flag。", "Canary release: small traffic, rollback ready, feature flag on."),
            _L("观察与复盘：盯监控告警，出问题先止损再定位。", "Watch and review: monitoring first; stop the bleeding before root-causing."),
            _L("归档：设计文档与复盘落盘，下次同类问题直接复用。", "Archive: design docs and reviews saved for the next similar incident."),
        ],
        "human": [
            _L("可靠性优先于炫技；数字必须带口径，否则等于没说过。",
               "Reliability over cleverness; numbers need a definition or they do not count."),
            _L("出事先止损再找原因，不把复盘写成甩锅。", "Stop the bleeding before root cause; reviews are not blame reports."),
        ],
        "toolkit": [
            _L("Git + CI：每次改动自动跑测试。", "Git + CI: tests run on every change."),
            _L("监控告警：指标、日志、追踪三件套（Prometheus/Grafana 一类）。", "Monitoring: metrics, logs, traces (Prometheus/Grafana class)."),
            _L("压测工具（k6/wrk 一类）与容量记录。", "Load-test tooling (k6/wrk class) with recorded capacity numbers."),
            _L("Feature flag 与回滚脚本。", "Feature flags and a rollback script."),
        ],
        "metrics": [
            _L("P99 延迟与可用性。", "P99 latency and availability."),
            _L("变更失败率与平均恢复时间（MTTR）。", "Change failure rate and MTTR."),
            _L("容量余量与峰值承载。", "Capacity headroom and peak load."),
        ],
    },
    "se-frontend": {
        "model": [
            _L("截图、视觉走多模态模型；构建报错与 CSS 问题用代码模型现场改。",
               "Multimodal models for screenshots and visual review; coding models for build errors and CSS."),
        ],
        "workflow": [
            _L("设计对齐：先确认交互、空态、错误态。", "Align with design: interaction, empty, and error states first."),
            _L("组件拆分：定边界与状态流向。", "Split components: boundaries and state flow."),
            _L("实现：先骨架后细节，加载与错误态同步做。", "Implement: skeleton first, loading and error states alongside."),
            _L("性能预算：首屏与包体设预算，超了先查原因。", "Performance budget: set one for first screen and bundle; investigate overruns."),
            _L("自测：多端、弱网、键盘与无障碍走一遍。", "Self-test: devices, slow network, keyboard, accessibility."),
            _L("灰度与埋点：小流量发布，埋点验关键路径。", "Canary and tracking: small release, verify key paths with events."),
            _L("复盘：把返工点写进下一版规范。", "Review: write rework causes into the next version's rules."),
        ],
        "human": [
            _L("对「看起来没问题」保持怀疑，主动测空态、错误态、弱网。",
               "Stay suspicious of \"looks fine\"; test empty, error, and slow-network states."),
            _L("交付前自己完整走一遍用户路径，不把验收推给别人。",
               "Walk the user path yourself before delivery; do not outsource acceptance."),
        ],
        "toolkit": [
            _L("构建工具与包体分析。", "Build tooling and bundle analysis."),
            _L("Lighthouse / WebPageTest 做性能基线。", "Lighthouse / WebPageTest for performance baselines."),
            _L("错误监控（Sentry 一类）与用户行为埋点。", "Error monitoring (Sentry class) and event tracking."),
            _L("组件库或设计系统。", "A component library or design system."),
        ],
        "metrics": [
            _L("Core Web Vitals：LCP / INP / CLS。", "Core Web Vitals: LCP / INP / CLS."),
            _L("JS 错误率与白屏率。", "JS error rate and blank-screen rate."),
            _L("发布回滚率。", "Release rollback rate."),
        ],
    },
    "se-fullstack": {
        "model": [
            _L("方案设计用长上下文，前端实现用代码模型，部署脚本让能执行命令的 agent 直接跑。",
               "Long context for design, coding models for frontend, an executing agent for deploy scripts."),
        ],
        "workflow": [
            _L("拆任务：按可交付的最小闭环拆。", "Break work into the smallest shippable loops."),
            _L("端到端方案：页面→接口→数据一次画清。", "End-to-end plan: page, API, and data drawn once."),
            _L("并行实现：前后端按契约同时推进。", "Parallel build: frontend and backend against one contract."),
            _L("联调自测：空态、错误态、并发场景走一遍。", "Joint testing: empty, error, and concurrent cases."),
            _L("部署：CI/CD 一键发布，环境可回滚。", "Deploy: one-command CI/CD with rollback."),
            _L("监控：日志、错误上报、核心指标上线即看。", "Monitor: logs, errors, and core metrics from day one."),
            _L("迭代：按反馈小步发版。", "Iterate: small releases from feedback."),
        ],
        "human": [
            _L("不把「能跑」当「能用」；交付结果自己先走一遍。", "Running is not usable; walk the delivered result yourself first."),
            _L("对交付时间诚实，宁可早说延期也不到点上交半成品。", "Be honest about dates; an early delay beats a half-finished launch."),
        ],
        "toolkit": [
            _L("Git + CI/CD 与容器化部署。", "Git + CI/CD with containerized deploys."),
            _L("云服务基础：对象存储、函数计算、简单网关。", "Cloud basics: object storage, functions, a gateway."),
            _L("日志、错误上报与基础监控。", "Logs, error reporting, and basic monitoring."),
            _L("浏览器与接口调试工具。", "Browser and API debugging tools."),
        ],
        "metrics": [
            _L("需求交付周期与返工率。", "Delivery cycle time and rework rate."),
            _L("上线成功率与回滚次数。", "Release success rate and rollback count."),
            _L("核心路径可用性。", "Availability of the critical path."),
        ],
    },
    "se-data": {
        "model": [
            _L("SQL 与建模用代码模型；大表 schema 和口径讨论用长上下文；不要让模型猜数据。",
               "Coding models for SQL and modeling; long context for schemas and definitions; never let a model guess data."),
        ],
        "workflow": [
            _L("口径确认：先写清指标定义、范围、时间窗口。", "Define the metric: meaning, scope, time window."),
            _L("建模：维度与事实表，分区与索引先定。", "Model: dimensions and facts, partitions and indexes first."),
            _L("管道开发：DAG 分步、可重跑、幂等。", "Pipeline: stepwise DAG, rerunnable, idempotent."),
            _L("质量校验：空值、重复、总量对账。", "Quality checks: nulls, duplicates, totals reconciliation."),
            _L("发布：先影子跑或小范围，再全量。", "Release: shadow or small scope first, then full."),
            _L("监控告警：延迟、失败率、数据量突变。", "Monitoring: latency, failure rate, volume spikes."),
            _L("复盘：口径变更留版本记录。", "Review: version every definition change."),
        ],
        "human": [
            _L("不为让数字好看改口径；发现数据错误先报，不藏。", "Never bend a definition to make numbers look good; report bad data early."),
            _L("结论要说清样本与边界，不拿局部数据下全局判断。", "State sample and scope; no global claims from partial data."),
        ],
        "toolkit": [
            _L("调度与转换（Airflow / dbt 一类）。", "Scheduling and transformation (Airflow / dbt class)."),
            _L("数仓或湖仓（SQL 为主）。", "Warehouse or lakehouse (SQL-first)."),
            _L("质量校验脚本与对账报表。", "Quality-check scripts and reconciliation reports."),
            _L("元数据与血缘记录。", "Metadata and lineage records."),
        ],
        "metrics": [
            _L("数据延迟与任务失败率。", "Data latency and task failure rate."),
            _L("对账差异率。", "Reconciliation difference rate."),
            _L("口径变更次数与影响范围。", "Definition-change count and blast radius."),
        ],
    },
    "se-agent": {
        "model": [
            _L("复杂规划与多工具编排用支持原生 Function Calling 的旗舰模型；高频分类、路由与提取走低延迟小模型。",
               "Flagship models with native tool calling for planning; low-latency small models for routing and extraction."),
        ],
        "workflow": [
            _L("定契约：先写清工具入参 schema、只读/写权限与失败返回格式。", "Define contracts: tool input schemas, read/write permissions, and error shapes."),
            _L("建评测：上线前先准备 30–100 条真实样本与红线陷阱题。", "Build evals: 30–100 real cases plus trap items before launch."),
            _L("控上下文：只喂授权且相关的证据片段，强制引用编号。", "Control context: feed only authorized slices and require evidence IDs."),
            _L("加护栏：破坏性动作必须停下等人确认，严禁自动外发或删改。", "Add guardrails: pause for human confirmation before destructive actions."),
            _L("记轨迹：每步调用、耗时、token 与命中情况落结构化 Trace。", "Log traces: record every tool call, latency, token count, and hit rate."),
            _L("跑回归：换模型或改提示词后先跑全量评测集对比得分。", "Run regressions: compare eval scores on every model or prompt change."),
        ],
        "human": [
            _L("分清什么该让 Agent 自动跑、什么必须人拍板，绝不把最终责任甩给模型。", "Know what to automate and what needs a human sign-off; never blame the model."),
            _L("看见漂亮生成结果先查引用证据真假，不被流畅废话唬住。", "Verify cited evidence behind fluent output instead of trusting tone."),
        ],
        "toolkit": [
            _L("MCP / Function Calling 工具网关与沙箱执行环境。", "MCP / Function Calling gateway and sandboxed execution."),
            _L("自动化评测与 Trace 回放脚本。", "Automated evaluation and trace replay scripts."),
            _L("密钥脱敏与预提交扫描钩子。", "Secret scrubbing and pre-commit scan hooks."),
            _L("多模型路由、限流与熔断降级组件。", "Multi-model routing, rate limiting, and circuit breakers."),
        ],
        "metrics": [
            _L("端到端任务完成率与证据引用准确率。", "End-to-end task completion rate and citation accuracy."),
            _L("红线拦截率（越权、幻觉、泄露零容忍）。", "Guardrail interception rate (zero tolerance for leaks or unauthorized writes)."),
            _L("单次任务耗时（P95）与 Token 成本。", "P95 task duration and token cost per run."),
        ],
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


def _setup_groups(job_id: str, lang: str) -> list:
    """Working setup for the job: model choice, workflow, human judgment, tools, metrics."""
    raw = SETUP.get(job_id) or {}
    out = []
    for key in ("model", "workflow", "human", "toolkit", "metrics"):
        items = []
        if key == "model":
            items = list(MODEL_GUIDE)
        elif key == "human":
            items = list(HUMAN_COMMON)
        items = items + list(raw.get(key) or [])
        if not items:
            continue
        out.append({
            "id": key,
            "label": _pick(SETUP_LABELS[key], lang),
            "items": [_pick(it, lang) for it in items],
        })
    return out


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
        "setup": _setup_groups(job_id, lang),
        "setup_note": _pick(_L(
            "大模型选择按能力档位给建议，不绑定厂商；市场变化快，以能跑通任务、留下评测记录为准。"
            "工作流与工具链是通用推荐，具体团队可以裁剪。",
            "Model advice is by capability tier, not vendor, because the market moves; judge by tasks passed and "
            "evaluations kept. Workflow and tooling are general recommendations a team can trim."), lang),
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
