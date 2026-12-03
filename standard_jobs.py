# -*- coding: utf-8 -*-
"""Platform-defined standard jobs for software engineering.

Evidence IDs and weights come from protocol 02 (and exam_bank.EVIDENCE_REQUIREMENTS).
Companies may only claim these jobs later; they cannot write requirements.
Gap reports cite only this catalog, never company text.
"""
from __future__ import annotations

import re

import exam_bank

FAMILY_ID = "software_engineering"
FAMILY_NAME = {
    "zh": "软件工程",
    "en": "Software engineering",
    "ja": "ソフトウェアエンジニアリング",
    "ko": "소프트웨어 엔지니어링",
}

# Same eight IDs in every language version.
REQUIREMENT_META = {
    "SE-01": {
        "name": {"zh": "系统设计", "en": "System design", "ja": "システム設計", "ko": "시스템 설계"},
        "criterion": {
            "zh": "描述过至少一个非平凡系统的架构，包含组件划分与数据流",
            "en": "Has described the architecture of at least one non-trivial system, including components and data flow",
            "ja": "少なくとも一つの非自明なシステムのアーキテクチャを、コンポーネント分割とデータ流とともに説明している",
            "ko": "적어도 하나의 비일상적 시스템 아키텍처를 구성 요소와 데이터 흐름과 함께 설명한 적이 있다",
        },
        "accepted": {
            "zh": ["项目描述", "架构图", "设计文档"],
            "en": ["Project write-up", "Architecture diagram", "Design document"],
            "ja": ["プロジェクト記述", "アーキテクチャ図", "設計ドキュメント"],
            "ko": ["프로젝트 서술", "아키텍처 다이어그램", "설계 문서"],
        },
        "suggestion": {
            "zh": "补充一份含组件划分与数据流的设计文档或架构图",
            "en": "Add a design document or architecture diagram that shows components and data flow",
            "ja": "コンポーネント分割とデータ流が分かる設計ドキュメントまたはアーキテクチャ図を补う",
            "ko": "구성 요소와 데이터 흐름이 담긴 설계 문서나 아키텍처 다이어그램을 보완하세요",
        },
        "signals": (
            "架构", "组件", "数据流", "分库", "分片", "网关", "写路径", "读路径",
            "architecture", "data flow", "component", "shard", "sharding",
        ),
    },
    "SE-02": {
        "name": {"zh": "规模与性能", "en": "Scale and performance", "ja": "規模と性能", "ko": "규모와 성능"},
        "criterion": {
            "zh": "给出至少一个可验证的规模或性能指标（QPS、延迟、数据量、可用性）",
            "en": "Gives at least one verifiable scale or performance figure (QPS, latency, volume, or availability)",
            "ja": "検証可能な規模または性能指標（QPS、遅延、データ量、可用性）を少なくとも一つ示している",
            "ko": "검증 가능한 규모 또는 성능 지표(QPS, 지연, 데이터량, 가용성)를 적어도 하나 제시한다",
        },
        "accepted": {
            "zh": ["监控截图", "压测报告", "事故复盘", "带数字的项目描述"],
            "en": ["Monitoring screenshot", "Load-test report", "Incident review", "Project write-up with figures"],
            "ja": ["モニタリング画面", "負荷試験レポート", "障害振り返り", "数字付きのプロジェクト記述"],
            "ko": ["모니터링 스크린샷", "부하 테스트 보고서", "사고 회고", "숫자가 있는 프로젝트 서술"],
        },
        "suggestion": {
            "zh": "补充一份压测报告，或带可核验指标的监控截图",
            "en": "Add a load-test report, or a monitoring screenshot with verifiable figures",
            "ja": "負荷試験レポート、または検証可能な指標が写ったモニタリング画面を补う",
            "ko": "부하 테스트 보고서, 또는 검증 가능한 지표가 있는 모니터링 스크린샷을 보완하세요",
        },
        "signals": (
            "QPS", "qps", "P99", "延迟", "日均", "请求", "可用性", "压测", "峰值",
            "latency", "throughput", "availability", "万请求",
        ),
    },
    "SE-03": {
        "name": {"zh": "个人贡献边界", "en": "Personal contribution boundary", "ja": "個人の貢献範囲", "ko": "개인 기여의 경계"},
        "criterion": {
            "zh": "明确说明本人负责的部分与团队其他人的部分",
            "en": "States clearly what the candidate owned versus what others on the team owned",
            "ja": "本人が担当した部分と、チームの他の人が担当した部分を明確にしている",
            "ko": "본인이 맡은 부분과 팀의 다른 사람이 맡은 부분을 분명히 설명한다",
        },
        "accepted": {
            "zh": ["项目描述", "PR", "设计文档署名"],
            "en": ["Project write-up", "Pull request", "Signed design document"],
            "ja": ["プロジェクト記述", "PR", "記名のある設計ドキュメント"],
            "ko": ["프로젝트 서술", "PR", "서명이 있는 설계 문서"],
        },
        "suggestion": {
            "zh": "补充一份能分清你和同事职责的项目描述，或带署名的设计文档",
            "en": "Add a project write-up or a signed design document that separates your work from your colleagues'",
            "ja": "自分と同僚の職責が分かるプロジェクト記述、または記名のある設計ドキュメントを补う",
            "ko": "나와 동료의 역할을 구분한 프로젝트 서술, 또는 서명이 있는 설계 문서를 보완하세요",
        },
        "signals": (
            "主导", "我负责", "本人", "职责", "同事", "不在其职责", "负责的部分",
            "owned", "I led", "colleague", "my responsibility",
        ),
    },
    "SE-04": {
        "name": {"zh": "代码质量与工程实践", "en": "Code quality and engineering practice", "ja": "コード品質とエンジニアリング実践", "ko": "코드 품질과 엔지니어링 실천"},
        "criterion": {
            "zh": "提到测试、代码审查、CI 或重构中的至少两项，且有具体做法",
            "en": "Mentions at least two of testing, code review, CI, or refactoring, with concrete practice",
            "ja": "テスト、コードレビュー、CI、リファクタリングのうち少なくとも二つを、具体的なやり方とともに述べている",
            "ko": "테스트, 코드 리뷰, CI, 리팩터링 중 적어도 두 가지를 구체적인 방법과 함께 언급한다",
        },
        "accepted": {
            "zh": ["仓库链接", "CI 配置", "测试覆盖说明"],
            "en": ["Repository link", "CI configuration", "Test-coverage note"],
            "ja": ["リポジトリのリンク", "CI 設定", "テストカバレッジの説明"],
            "ko": ["저장소 링크", "CI 설정", "테스트 커버리지 설명"],
        },
        "suggestion": {
            "zh": "补充仓库中的测试、代码审查或 CI 配置说明，至少覆盖其中两项",
            "en": "Add notes on tests, code review, or CI in the repository, covering at least two of those",
            "ja": "リポジトリのテスト、コードレビュー、CI 設定の説明を补い、少なくとも二つをカバーする",
            "ko": "저장소의 테스트, 코드 리뷰, CI 설정 설명을 보완하고, 그중 적어도 두 가지를 다루세요",
        },
        "signals": (
            "测试", "代码审查", "评审", "CI", "重构", "覆盖率", "单测",
            "unit test", "code review", "refactor", "pipeline", "coverage",
        ),
    },
    "SE-05": {
        "name": {"zh": "问题排查", "en": "Incident investigation", "ja": "問題の切り分け", "ko": "문제 조사"},
        "criterion": {
            "zh": "描述过一次具体故障的定位与修复过程",
            "en": "Has described locating and fixing one concrete production incident",
            "ja": "具体的な障害の切り分けと修復の過程を一度説明している",
            "ko": "구체적인 장애 하나를 찾고 고친 과정을 설명한 적이 있다",
        },
        "accepted": {
            "zh": ["事故复盘", "工单", "日志分析说明"],
            "en": ["Incident review", "Ticket", "Log analysis"],
            "ja": ["障害振り返り", "チケット", "ログ分析の説明"],
            "ko": ["사고 회고", "티켓", "로그 분석 설명"],
        },
        "suggestion": {
            "zh": "补充一次具体故障的定位与修复记录，例如事故复盘或工单",
            "en": "Add a record of locating and fixing one concrete incident, such as a postmortem or a ticket",
            "ja": "具体的な障害の切り分けと修復の記録を、障害振り返りやチケットなどで补う",
            "ko": "구체적인 장애 하나를 찾고 고친 기록, 예를 들어 사고 회고나 티켓을 보완하세요",
        },
        "signals": (
            "故障", "排查", "根因", "修复", "事故", "工单", "日志", "复盘",
            "incident", "root cause", "postmortem", "ticket", "outage",
        ),
    },
    "SE-06": {
        "name": {"zh": "技术选型与取舍", "en": "Technical trade-offs", "ja": "技術選定と取捨", "ko": "기술 선정과 취사"},
        "criterion": {
            "zh": "说明过至少一次技术选型的备选方案与取舍理由",
            "en": "Has explained at least one technology choice, the alternatives, and why they were rejected",
            "ja": "少なくとも一度、技術選定の代替案と取捨の理由を説明している",
            "ko": "적어도 한 번의 기술 선정에서 대안과 취사 이유를 설명한 적이 있다",
        },
        "accepted": {
            "zh": ["设计文档", "ADR", "评审记录"],
            "en": ["Design document", "ADR", "Review record"],
            "ja": ["設計ドキュメント", "ADR", "レビュー記録"],
            "ko": ["설계 문서", "ADR", "리뷰 기록"],
        },
        "suggestion": {
            "zh": "补充一次技术选型的备选方案与取舍理由，例如一份 ADR",
            "en": "Add one technology choice with alternatives and reasons, for example an ADR",
            "ja": "技術選定の代替案と取捨の理由を、ADR などで补う",
            "ko": "기술 선정의 대안과 취사 이유, 예를 들어 ADR을 보완하세요",
        },
        "signals": (
            "选型", "备选", "取舍", "放弃", "ADR", "权衡",
            "trade-off", "tradeoff", "alternative", "chose", "rejected",
        ),
    },
    "SE-07": {
        "name": {"zh": "协作与沟通", "en": "Collaboration and communication", "ja": "協働とコミュニケーション", "ko": "협업과 소통"},
        "criterion": {
            "zh": "描述过跨团队协作的具体事件与结果",
            "en": "Has described a concrete cross-team collaboration and its outcome",
            "ja": "他チームとの協働の具体的な出来事と結果を説明している",
            "ko": "다른 팀과의 협업에서 일어난 구체적인 일과 결과를 설명한 적이 있다",
        },
        "accepted": {
            "zh": ["项目描述", "评审记录", "推动过的变更"],
            "en": ["Project write-up", "Review record", "A change the candidate drove"],
            "ja": ["プロジェクト記述", "レビュー記録", "推進した変更"],
            "ko": ["프로젝트 서술", "리뷰 기록", "추진한 변경"],
        },
        "suggestion": {
            "zh": "补充一次跨团队协作的具体事件与结果，例如评审记录或你推动过的变更",
            "en": "Add one concrete cross-team collaboration and its outcome, such as a review record or a change you drove",
            "ja": "他チームとの協働の具体的な出来事と結果を、レビュー記録や推進した変更などで补う",
            "ko": "다른 팀과의 협업 사례와 결과, 예를 들어 리뷰 기록이나 추진한 변경을 보완하세요",
        },
        "signals": (
            "跨团队", "协作", "推动", "沟通", "对齐",
            "cross-team", "collaboration", "stakeholders", "aligned",
        ),
    },
    "SE-08": {
        "name": {"zh": "学习与迭代", "en": "Learning and iteration", "ja": "学習と反復", "ko": "학습과 반복"},
        "criterion": {
            "zh": "有可验证的近期技术投入（开源、课程、内部分享）",
            "en": "Has verifiable recent technical investment (open source, a course, or an internal talk)",
            "ja": "検証可能な最近の技術的な取り組み（オープンソース、講座、社内共有）がある",
            "ko": "검증 가능한 최근의 기술 투입(오픈 소스, 강의, 내부 공유)이 있다",
        },
        "accepted": {
            "zh": ["仓库", "文章", "分享记录"],
            "en": ["Repository", "Article", "Talk record"],
            "ja": ["リポジトリ", "記事", "共有の記録"],
            "ko": ["저장소", "글", "공유 기록"],
        },
        "suggestion": {
            "zh": "补充近期可核验的技术投入，例如开源仓库、文章或内部分享记录",
            "en": "Add recent verifiable technical investment, such as an open-source repository, an article, or an internal talk",
            "ja": "最近の検証可能な技術的な取り組みを、オープンソースのリポジトリ、記事、社内共有などで补う",
            "ko": "최근 검증 가능한 기술 투입, 예를 들어 오픈 소스 저장소, 글, 내부 공유 기록을 보완하세요",
        },
        "signals": (
            "开源", "课程", "分享", "文章", "博客", "讲座",
            "open source", "course", "talk", "article", "blog", "workshop",
        ),
    },
}

LEVELS_COPY = {
    "zh": "初级、中级、资深均可对照。级别差异看证据的规模与深度，不另设一套要求。",
    "en": "Junior, mid, and senior levels all use this same rubric. Seniority shows up in the scale and depth of the evidence, not in a separate set of requirements.",
    "ja": "初級・中級・シニアいずれも同じ尺度で对照する。レベルの違いは証拠の規模と深さに現れ、別の要件は設けない。",
    "ko": "초급, 중급, 시니어 모두 같은 기준으로 대조합니다. 수준의 차이는 증거의 규모와 깊이에 나타나며, 별도의 요구는 두지 않습니다.",
}

ASSESSMENT_METHODS = {
    "zh": ["对话面试", "岗位题目", "限时样题"],
    "en": ["Conversational interview", "Role questions", "Timed sample"],
    "ja": ["対話面接", "職務問題", "制限時間付き課題"],
    "ko": ["대화 면접", "직무 문제", "시간 제한 과제"],
}

ASSESSMENT_SCOPE = {
    "interview": ["SE-01", "SE-03", "SE-05", "SE-07"],
    "role_questions": ["SE-01", "SE-02", "SE-03", "SE-04", "SE-05", "SE-06"],
    "take_home": ["SE-02", "SE-04", "SE-06"],
}

# Specialty signals used only to recommend which of the four standard jobs
# is closest; they do not change the eight evidence requirements.
SPECIALTY_SIGNALS = {
    "se-backend": (
        "后端", "订单", "分库", "网关", "Kafka", "MySQL", "Redis", "API",
        "backend", "service", "RPC", "Postgres", "PostgreSQL",
    ),
    "se-frontend": (
        "前端", "页面", "组件", "React", "Vue", "CSS", "DOM", "webpack",
        "frontend", "TypeScript", "UI",
    ),
    "se-fullstack": (
        "全栈", "fullstack", "full-stack", "前后端", "端到端",
    ),
    "se-data": (
        "数据工程", "数仓", "ETL", "Spark", "Hive", "流水线", "pipeline",
        "warehouse", "Airflow", "Flink", "批处理",
    ),
    "se-agent": (
        "Agent", "智能体", "大模型", "LLM", "RAG", "MCP", "Prompt",
        "Function Calling", "工具调用", "工作流编排", "LangGraph", "评测集",
    ),
}

JOBS = [
    {
        "id": "se-backend",
        "title": {"zh": "后端工程师", "en": "Backend engineer", "ja": "バックエンドエンジニア", "ko": "백엔드 엔지니어"},
        "blurb": {
            "zh": "服务端系统、数据与可靠性。侧重系统设计、规模性能和故障处理。",
            "en": "Server-side systems, data, and reliability. Emphasis on system design, scale, and incident response.",
            "ja": "サーバー側のシステム、データ、信頼性。システム設計、スケーラビリティ、障害対応を重視。",
            "ko": "서버 시스템, 데이터, 신뢰성. 시스템 설계, 규모 성능, 장애 처리를 중시.",
        },
        "weights": {
            "SE-01": 20, "SE-02": 15, "SE-03": 10, "SE-04": 10,
            "SE-05": 15, "SE-06": 5, "SE-07": 10, "SE-08": 5,
        },
    },
    {
        "id": "se-frontend",
        "title": {"zh": "前端工程师", "en": "Frontend engineer", "ja": "フロントエンドエンジニア", "ko": "프론트엔드 엔지니어"},
        "blurb": {
            "zh": "界面、交互与前端工程。侧重代码质量、工程实践和协作沟通。",
            "en": "Interfaces, interaction, and frontend engineering. Emphasis on code quality, engineering practice, and collaboration.",
            "ja": "界面、インタラクション、フロントエンド工学。コード品質、エンジニアリング実践、協働を重視。",
            "ko": "인터페이스, 상호작용, 프론트엔드 엔지니어링. 코드 품질, 엔지니어링 실천, 협업을 중시.",
        },
        "weights": {
            "SE-01": 10, "SE-02": 5, "SE-03": 10, "SE-04": 20,
            "SE-05": 10, "SE-06": 10, "SE-07": 15, "SE-08": 10,
        },
    },
    {
        "id": "se-fullstack",
        "title": {"zh": "全栈工程师", "en": "Full-stack engineer", "ja": "フルスタックエンジニア", "ko": "풀스택 엔지니어"},
        "blurb": {
            "zh": "前后端贯通交付。能力要求均衡，略偏系统设计和端到端工程实践。",
            "en": "End-to-end delivery across frontend and backend. Balanced requirements with a slight lean toward system design and engineering practice.",
            "ja": "フロントとバックを通した提供。バランスの取れた要件、システム設計とエンドツーエンドの実践をやや重視。",
            "ko": "프론트와 백엔드를 잇는 제공. 균형 잡힌 요구, 시스템 설계와 엔드투엔드 실천을 약간 중시.",
        },
        "weights": {
            "SE-01": 15, "SE-02": 10, "SE-03": 10, "SE-04": 15,
            "SE-05": 10, "SE-06": 10, "SE-07": 10, "SE-08": 10,
        },
    },
    {
        "id": "se-data",
        "title": {"zh": "数据工程师", "en": "Data engineer", "ja": "データエンジニア", "ko": "데이터 엔지니어"},
        "blurb": {
            "zh": "数据管道、仓与可靠性。侧重规模性能和技术选型。",
            "en": "Data pipelines, warehouses, and reliability. Emphasis on scale, performance, and technical trade-offs.",
            "ja": "データパイプライン、ウェアハウス、信頼性。スケーラビリティと技術選定を重視。",
            "ko": "데이터 파이프라인, 웨어하우스, 신뢰성. 규모 성능과 기술 선정을 중시.",
        },
        "weights": {
            "SE-01": 15, "SE-02": 20, "SE-03": 10, "SE-04": 10,
            "SE-05": 15, "SE-06": 10, "SE-07": 5, "SE-08": 5,
        },
    },
    {
        "id": "se-agent",
        "title": {"zh": "AI / Agent 工程师", "en": "AI / Agent engineer", "ja": "AI / Agent エンジニア", "ko": "AI / Agent 엔지니어"},
        "blurb": {
            "zh": "智能体编排、工具调用、RAG 与评测护栏。侧重人机协同边界、系统设计、排障与技术选型。",
            "en": "Agent orchestration, tool calling, RAG, and evaluation guardrails. Emphasis on human-agent boundaries, system design, debugging, and trade-offs.",
            "ja": "エージェント編成、ツール呼び出し、RAG、評価ガードレール。人間とAIの境界、システム設計、障害対応、技術選定を重視。",
            "ko": "에이전트 오케스트레이션, 도구 호출, RAG, 평가 가드레일. 인간-에이전트 경계, 시스템 설계, 장애 처리, 기술 선정을 중시.",
        },
        "weights": {
            "SE-01": 15, "SE-02": 10, "SE-03": 10, "SE-04": 15,
            "SE-05": 15, "SE-06": 15, "SE-07": 5, "SE-08": 5,
        },
    },
]

LIST_LEAD = {
    "zh": "选择一个标准岗位。岗位由平台统一定义，按同一套证据要求对照，不挂企业名。",
    "en": "Choose a standard job. Jobs are defined by the platform and compared against the same evidence rubric, with no company names attached.",
    "ja": "標準職種を一つ選ぶ。標準職種はプラットフォームが統一して定義し、同じ証拠要件で対照する。企業名は表示しない。",
    "ko": "표준 직무를 하나 고르세요. 표준 직무는 플랫폼이 통일해 정의하며, 같은 증거 요건으로 대조합니다. 기업명은 표시하지 않습니다.",
}


def _lang(lang: str) -> str:
    return lang if lang in ("zh", "en", "ja", "ko") else "zh"


def _pick(block, lang: str):
    lang = _lang(lang)
    if isinstance(block, dict):
        return block.get(lang) or block.get("zh") or block.get("en")
    return block


def requirement_list(lang: str = "zh", job_id: str | None = None) -> list[dict]:
    lang = _lang(lang)
    # Look up per-job weights if available
    job_weights = None
    if job_id:
        for j in JOBS:
            if j["id"] == job_id:
                job_weights = j.get("weights")
                break
    out = []
    for item in exam_bank.EVIDENCE_REQUIREMENTS:
        rid = item["id"]
        meta = REQUIREMENT_META[rid]
        weight = job_weights[rid] if job_weights and rid in job_weights else item["weight"]
        out.append({
            "id": rid,
            "weight": weight,
            "name": _pick(meta["name"], lang),
            "criterion": _pick(meta["criterion"], lang),
            "accepted": list(_pick(meta["accepted"], lang)),
            "suggestion": _pick(meta["suggestion"], lang),
        })
    return out


def assessment_methods(lang: str = "zh") -> list[dict]:
    lang = _lang(lang)
    labels = ASSESSMENT_METHODS[lang]
    keys = ("interview", "role_questions", "take_home")
    return [
        {"id": keys[i], "name": labels[i], "covers": list(ASSESSMENT_SCOPE[keys[i]])}
        for i in range(3)
    ]


def _job_public(job: dict, lang: str, *, include_requirements: bool = True) -> dict:
    lang = _lang(lang)
    out = {
        "id": job["id"],
        "family_id": FAMILY_ID,
        "family": _pick(FAMILY_NAME, lang),
        "title": _pick(job["title"], lang),
        "blurb": _pick(job["blurb"], lang),
        "levels": _pick(LEVELS_COPY, lang),
        "assessment_methods": assessment_methods(lang),
    }
    if include_requirements:
        out["evidence_requirements"] = requirement_list(lang, job_id=job["id"])
        out["evidence_weight_total"] = sum(r["weight"] for r in out["evidence_requirements"])
    return out


def list_jobs(lang: str = "zh") -> dict:
    lang = _lang(lang)
    return {
        "family_id": FAMILY_ID,
        "family": _pick(FAMILY_NAME, lang),
        "lead": _pick(LIST_LEAD, lang),
        "jobs": [_job_public(j, lang, include_requirements=False) for j in JOBS],
        "evidence_requirements": requirement_list(lang),
        "evidence_weight_total": sum(r["weight"] for r in requirement_list(lang)),
    }


def get_job(job_id: str, lang: str = "zh") -> dict | None:
    for job in JOBS:
        if job["id"] == job_id:
            return _job_public(job, lang, include_requirements=True)
    return None


def job_ids() -> list[str]:
    return [j["id"] for j in JOBS]


def requirement_ids() -> list[str]:
    return [item["id"] for item in exam_bank.EVIDENCE_REQUIREMENTS]


def suggestion_for(req_id: str, lang: str = "zh") -> str:
    meta = REQUIREMENT_META.get(req_id) or {}
    return _pick(meta.get("suggestion") or "", lang) or ""


def _haystack(obj: dict) -> str:
    parts = []
    for entry in obj.get("entries") or []:
        if not isinstance(entry, dict):
            continue
        parts.extend([
            str(entry.get("text") or ""),
            str(entry.get("excerpt") or ""),
            str(entry.get("type") or ""),
            str(entry.get("source") or ""),
        ])
    for claim in obj.get("claims") or []:
        if isinstance(claim, dict):
            parts.append(str(claim.get("text") or ""))
    return "\n".join(parts)


def _signal_score(text: str, signals: tuple) -> int:
    blob = text or ""
    low = blob.lower()
    score = 0
    for sig in signals:
        if not sig:
            continue
        if sig.lower() in low or sig in blob:
            score += 1
    return score


def match_work_samples(samples, decisions, lang="zh") -> list[dict]:
    """Suggest practice roles using terms in scored deliverables and corroborating excerpts."""
    samples = list(samples)
    if not samples:
        return []
    matches = []
    for job in JOBS:
        patterns = {}
        for term in SPECIALTY_SIGNALS.get(job["id"], ()):
            pattern = re.escape(term)
            if term.isascii():
                pattern = r"(?<![a-z0-9])" + pattern + r"(?![a-z0-9])"
            patterns[term] = re.compile(pattern, re.IGNORECASE)
        terms = set()
        work = []
        for sample in samples:
            hits = [term for term, pattern in patterns.items() if pattern.search(sample["output"])]
            if hits:
                work.append({"run_id": sample["id"], "terms": hits})
                terms.update(hits)
        if not work:
            continue
        evidence_ids = [
            eid for eid, entry in decisions.items()
            if entry.get("usable") and not entry.get("hidden")
            and entry.get("level") in ("verified", "source_linked")
            and any(patterns[term].search(entry.get("excerpt") or "") for term in terms)
        ]
        matches.append({"job_id": job["id"], "title": _pick(job["title"], lang),
                        "terms": sorted(terms), "samples": work, "evidence_ids": sorted(evidence_ids)})
    return sorted(matches, key=lambda m: (-len(m["samples"]), -len(m["evidence_ids"]),
                                         -len(m["terms"]), m["job_id"]))


def recommend(obj: dict | None, lang: str = "zh") -> dict | None:
    """Recommend the closest standard job from already-authorized material.

    Reasons and missing-evidence IDs are returned; the candidate still chooses.
    """
    if not isinstance(obj, dict):
        return None
    text = _haystack(obj)
    if not text.strip():
        return None
    scored = []
    for job in JOBS:
        scored.append((_signal_score(text, SPECIALTY_SIGNALS[job["id"]]), job))
    scored.sort(key=lambda x: (-x[0], x[1]["id"]))
    best_n, best = scored[0]
    if best_n <= 0:
        return None
    # Missing evidence is filled in by gap_report; here we only explain the specialty match.
    lang = _lang(lang)
    hits = [s for s in SPECIALTY_SIGNALS[best["id"]] if s.lower() in text.lower() or s in text]
    reason = {
        "zh": "材料里出现了与「{title}」更相关的内容：{hits}。",
        "en": "The materials mention things closer to {title}: {hits}.",
        "ja": "材料には「{title}」により近い内容が含まれている：{hits}。",
        "ko": "자료에 {title}에 더 가까운 내용이 있습니다: {hits}.",
    }[lang].format(title=_pick(best["title"], lang), hits="、".join(hits[:6]) if lang == "zh" else ", ".join(hits[:6]))
    return {
        "job_id": best["id"],
        "title": _pick(best["title"], lang),
        "reason": reason,
        "hits": hits[:8],
        "score": best_n,
    }
