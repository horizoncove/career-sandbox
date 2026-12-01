# Career Sandbox

[English](README.en.md) | 中文

**证据档案驱动的求职实战沙盘。** 简历在 AI 时代已经不能证明什么，这个项目用「可逐字核验的证据档案 + 标准岗位基准 + 限时工作样本」来回答一个问题：这个人真的干过这活吗？

![首页](docs/screenshots/home.png)

| 标准岗位 | 企业出卷 |
|---|---|
| ![岗位](docs/screenshots/jobs.png) | ![出卷](docs/screenshots/custom.png) |

> 截图来自本地 `python app.py` 的干净实例，无演示数据。

## 它解决什么问题

- 求职者用 AI 批量改简历、批量海投，岗位收到的都是看起来 90 分的假简历。
- 招聘方用 AI 筛简历，两边的 AI 互相糊弄，**「简历」作为信任凭证失效了**。
- 这个项目把凭证换成可核验的东西：原始材料逐字摘录、证据等级、可公开验真的实操成绩单。

## 核心概念

| 概念 | 说明 |
|---|---|
| **证据档案（archive.json）** | 由 `ev_` 开头的证据条目组成，每条有类型、等级（`verified` / `source_linked` / `self_declared`）、来源与原文摘录。简历只是档案的展示视图，不是输入。 |
| **标准岗位与基准** | 五个标准岗（后端、前端、全栈、数据、AI/Agent）各有一套必备技能与证据权重，权重合计严格为 90。 |
| **工作样本考试** | 面试题、角色题、take-home 三类，按岗位基准出题并打分，题目与样例数据由平台提供。 |
| **公开验真证书卡** | 综合测评报告、自定义考卷、模拟任务都可生成可在浏览器打开的验真页，带防伪编号。 |
| **Agent 门禁** | 候选人自己的 agent 通过邀请门禁完成建档与考试；平台不代候选人申请，雇主 agent 不替候选人决定。 |

## 快速开始

需要 Python 3.11+，无第三方依赖（仅标准库 + 内置 HTTP server）。

```bash
git clone https://github.com/horizoncove/career-sandbox.git
cd career-sandbox
cp .env.example .env     # Windows: copy .env.example .env
python app.py            # 默认 127.0.0.1:3219，首次运行自动建 data/app.db
```

打开 `http://127.0.0.1:3219/` 即可看到首页。

### 首次运行：生成邀请码

门禁是邀请制的，没有码进不了工作台（`/workspace` 会 302 回首页，这是设计不是故障）。生成一个：

```bash
python access_invites.py mint --db data/app.db --count 1 --out codes.txt
```

`codes.txt` 里 `#` 开头的行是注释，下面那行就是邀请码，在页面邀请入口粘贴使用。这个文件不要提交。

### 可选：接入模型

`.env` 里的 `CS_LLM_*` 是 OpenAI 兼容接口。不填也能跑：页面、档案校验、岗位基准、考试协议都在本地完成，只是依赖模型的问答与出题能力关闭（`/healthz` 会显示 `"llm": false`）。

### Windows 说明

不需要额外处理。多进程只在支持 `os.fork` 的平台上启用（Linux 默认 4 个 worker），Windows 会自动降级为单进程。想强制单进程可设 `CS_WORKERS=1`。

## 招聘方需求调研（`/survey`）

给正在招技术岗的企业方填的一份问卷，用来摸清「招人卡在哪、凭什么判断一个人真会干、愿意为此付出什么」。**公开页面，不需要邀请码**——`/workspace` 才是门禁区。

- 29 题，A–F 六部分：基本信息、招聘现状、现有验证手段、对证据型凭证的看法（1–5 分）、采购与决策、联系方式。
- A3 若选「半年以上」或「没招过」，页面会提示可以直接提交结束，提交后状态记为 `early`。
- C 部分是六个「手段 × 三列」的表格式题，手机上纵向展开，不会横向溢出。
- 答案存进 `data/app.db` 的 `survey_responses`，一份回答一行；联系方式单独一列，只用于回访，不进任何公开页面、报告或日志；IP 只存截断哈希，不存明文。

题目定义在 `survey.py`，配套说明在 [`docs/employer-survey.md`](docs/employer-survey.md)。改题只动这两处（改一处会漂）。

导出（本机命令行，没有网页后台，导出的 CSV 不要提交）：

```bash
python access_invites.py survey-export --db data/app.db --out responses.csv
```

列顺序与题号一致：`id,created_at,lang,status` 后接 A1…F4；表格式题拆成 `C1_use / C1_cost / C1_score`，多选按选项文本用 `;` 连接。

## 给招聘系统接入

验真凭证同时提供机器可读接口与嵌入视图，供企业微信工作台、飞书招聘、Moka、北森、Greenhouse、Lever 这类系统读取：

- `GET /career/api/v1/verify/<id>` — 结构化 JSON（`schema: career-sandbox.credential/v1`），公开只读，不返回联系方式
- `GET /career/embed/verify/<id>` — 可 `iframe` 嵌入的极简卡片

字段、隐私边界、各平台接入做法见 [`docs/ats-integration.md`](docs/ats-integration.md)。

## 测试

```bash
python -m unittest -v
```

测试覆盖门禁、档案校验、标准岗基准、考试协议、压力测试与模拟任务评分，以及调研页的公开访问、校验、蜜罐、频率限制和 CSV 列序。

## 项目结构

```
app.py               入口：HTTP 路由、会话、静态页
ui.py                页面渲染
access_invites.py    邀请门禁与 agent 令牌
seeker_archive.py    证据档案存储与校验
exam_protocol.py     考试协议、签名、评分
evaluations.py       测评（压力测试 / 模拟任务 / 盘点）
standard_jobs.py     标准岗位与证据要求
benchmarks.py        岗位基准
custom_exams.py      自定义考卷
survey.py            招聘方需求调研：题目、校验、存储、CSV 导出
kb.py                知识库检索
archive_validator.py 档案骨架校验器
```

## 设计原则

1. **只从材料提取**：材料里没有的不能补全、推测或改写得更好。
2. **诚实标注等级**：没有可公开核验来源的，标 `source_linked`，不冒充 `verified`。
3. **不代候选人行动**：不代投递、不代面试、不编造经历。
4. **凭据不落地**：令牌、密钥、邀请码不进仓库、不写进报告。

## 许可

本仓库暂未附加开源许可证，版权归作者所有。如需商用或二次分发，请先联系作者。
