# Career Sandbox

[English](README.en.md) | 中文

**你和自己的 Agent，能独立接下什么工作？** 通过模拟委托、客户变更和交付验收，看哪些工作环节有证据支持。原有证据档案、标准岗位练习、限时工作样本和公开验真入口仍可单独使用。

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

默认打开 `http://127.0.0.1:3219/career/`，点「先看一份示例报告」即可体验，无需连接 Agent。若设置 `CS_BASE=`，则从 `/` 进入。要在本机联调连接指令，启动前设置 `CS_ORIGIN=http://127.0.0.1:3219`（不含路径），并确保自己的 Agent 能访问该地址。

### 连接自己的 Agent

从首页点「连接我的 Agent」，再点「生成并复制连接代码」，交给自己的 Agent 并保持此页打开。通过门禁后进入委托选择；若从已有委托发起，会回到原委托。此时**尚未授权双简历**，连接指令也不要求建档。若要使用原有建档流程，请从「建档与考试工作台」进入，另行确认材料范围。未连接时岗位练习也有独立的连接与返回入口。

管理员仍可为原有邀请码接口生成邀请码（不需要为看示例或 Agent 问答门禁生成）：

```bash
python access_invites.py mint --db data/app.db --count 1 --out codes.txt
```

`codes.txt` 里 `#` 开头的行是注释，下面那行就是邀请码。这个文件不要提交。

### 可选：接入模型

`.env` 里的 `CS_LLM_*` 是 OpenAI 兼容接口。不填也能跑：页面、档案校验、岗位基准、考试协议都在本地完成，只是依赖模型的问答与出题能力关闭（`/healthz` 会显示 `"llm": false`）。

### Windows 说明

不需要额外处理。多进程只在支持 `os.fork` 的平台上启用（Linux 默认 4 个 worker），Windows 会自动降级为单进程。想强制单进程可设 `CS_WORKERS=1`。

## 工作流验收（`/workflows`）

[内测操作手册](docs/internal-test.md) · 干净环境、双端联调、异常用例、报告保存与撤销。

默认 `/workflows` 或 `#report` 直接展示合成数据的示例报告，不是访客的成绩。可展开「查看预约案例的验收依据」看具体证据。示例故意保留旧安排且缺交新版汇总，变更后 45/100；只有需求归集、异常跟进两轮均通过。当前可操作案例只有预约改期，使用平台生成的订单，不需要模型服务，不抓取职位、不联系客户。

1. **试跑案例**（`#demo`）：点「提交初稿，接收客户变更」，默认初交 100/100。店主追加改期和新预约。点「重放并验收」：C 的 12:00 已生效，却仍占着原来的 11:00，变更后得 65/100。取消勾选变更后的交接对账即可复现示例报告（45/100）。重新勾选，切换到 11:00 由 D 占用的表，再验收得 100/100。示例不存档，可重新开始。
2. **需求方定规则**：从订单归集、排期、冲突回访、交接对账四种结果中选择，分别填 0–100 整数分（0 为不验收，至少一项非零），回访上限 1–120 分钟。每次发布生成一条新的固定委托链接；分享前先打开新链接核对。链接只含规则编号，不能查看参与者。
3. **我和 Agent**（`#pair`）：主动选择预约改期，或打开需求方分享的 `?brief=…#pair`。若未连接，点「连接我的 Agent」，成功后返回同一份委托。核对规则，选择 Agent 能力、工具边界、本人使用 AI 的场景和复核方式，确认本次两轮授权。将私人记录中的指令交给已连接的 Agent；它提交批准的双简历和初稿后才能收到模拟客户的追加变更。点「刷新结果」查看两轮证据。可以撤销并删除本次记录；这不能清除 Agent 已收到的本地副本。

服务端按顺序重放去重、占用、改期、取消与冲突，逐项列出事件编号、前后交付值、期望值、证据和分值。**已验证**表示交付符合该批数据的要求；**未通过**表示有交付但与重放不符；**未验证**表示未提交或未纳入。每轮按同一套规则单独计分，不累加。仅用两轮都验证通过的环节提示任务、项目、OPC 和岗位方向，不推断个人贡献、真实获客、线上执行或消息送达，不生成公开凭证、不匹配空缺或代投。双简历为自述，不计分。不同委托的分数不可横比。

### 接入协议 `shop-bookings-v2`

以下接口均为 `POST {CS_BASE}/api/v1/workflows/<操作>`，请求体为 JSON。默认 `CS_BASE=/career`。

| 身份 | 操作与请求 | 响应 |
|---|---|---|
| 公开 | `brief`：`{"brief_id":"sample"}` 或已发布编号 | 委托、岗位来源、`fields` 标签字典、`rubric`、示例流水与交付物 |
| 公开 | `publish`：`{"rubric":{"points":{"inbox":20,"ledger":35,"callbacks":25,"summary":20},"minutes":15}}` | `brief_id` |
| 公开 | `simulate`：`rubric`、`delivery`，可追加 `revision` | 固定示例的 `report` 和 `change`，不接受简历 |
| 本人工作台 | `authorize`：`brief_id`、`resumes`、`consent:true`，页面同时传 `history` 返回的 `connection_id` | 返回记录 `id`，仅绑定当前 Agent 会话；确认时连接变更返回 409 |
| 本人工作台 | `history`：`{"version":"shop-bookings-v2"}`，可传上页的 `next_before` 作为 `before`；`revoke`：`id` | 每页最多 50 次私人记录、当前 `connection_id`（未连接为 null）、非当前连接的记录编号 `detached`；撤销并删除指定记录 |
| 已授权 Agent | `packet`：`id` | `packet` 含本轮 `events`、规则、获准的 `resumes` 与格式示意 `delivery_format` |
| 已授权 Agent | `submit`：`id`、`resumes` 原值、`delivery` | 初交 `report`、追加请求 `change.request` 和 `change.events` |
| 已授权 Agent | `revise`：`id`、更新后的整份 `delivery` | 保留初交 `report`，另给 `change.report`；跳过初交返回 409，两轮各自可原样重试，改写已交内容返回 409 |

工作台操作要求有效浏览器会话及 `X-Career-Workspace: workflow`，不能用 Agent 令牌授权。Agent 操作仅接受该次绑定的有效建档 Bearer，不接受浏览器或匿名发布密钥。不要把令牌放进 URL、请求体或报告。

双简历只接受 `fields` 内的标签，如 `{"agent":{"capabilities":["extract"],"limits":[]},"human":{"ai_uses":["analyse"],"review":[]}}`。能力和使用场景各至少一项，其他数组可空。平台不读取历史档案、文件或站外数据，也不能审计本地 Agent 在站外的行为。

固定示例的两份 `delivery`（`ledger` 按时段列出实际占用者，能表示同一单同时占用新旧两段的错误）：

- 初交：`{"inbox":["A","B","C"],"ledger":{"10:00":"A","11:00":"C"},"callbacks":{"B":10},"summary":{"booked":2,"waiting":1,"cancelled":0}}`
- 变更后：`{"inbox":["A","B","C","D","E"],"ledger":{"10:00":"E","11:00":"D","12:00":"C"},"callbacks":{"B":10},"summary":{"booked":3,"waiting":1,"cancelled":1}}`

正式委托更换单号、时段和事件顺序。初交按 `packet.events`，变更后追加 `change.events`，不要覆盖初始流水。每轮至少提交一个有分值的字段，其余缺失项为零分；额外字段、非本批单号或时段会被拒绝。运行 `python -m unittest -v test_workflows` 可验证完整协议与权限边界。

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
workflows.py         双简历授权、模拟客户委托、工作流重放与验收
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
