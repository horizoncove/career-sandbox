# ATS / 企业工具接入契约（v1）

面向企业微信工作台、飞书招聘、Moka、北森、Greenhouse、Lever 这类招聘系统。
目标只有一个：**让 HR 在自己已经在用的系统里，看到一个候选人的验真凭证，而不用切到我们的站。**

现在给的是**只读接入**：查询一个凭证、把它嵌进页面。写回（webhook 推送评测结果）在下一阶段，本文件末尾标了未实现。

---

## 1. 两个端点

| 端点 | 返回 | 用途 |
|---|---|---|
| `GET /career/api/v1/verify/<credential_id>` | JSON（`schema: career-sandbox.credential/v1`） | ATS 后端拉数据、写进候选人卡片 |
| `GET /career/embed/verify/<credential_id>` | 极简 HTML 卡片 | 直接 `iframe` 嵌入，无导航无脚本依赖 |

两个都**公开只读**，不需要 token、不需要登录。凭证本身就是公开的，和 `/verify/<id>` 页面一致。

未知 ID 一律 `404`；JSON 端返回 `{"ok": false, "error": "not_found"}`。

## 2. JSON 字段

| 字段 | 说明 |
|---|---|
| `id` | 凭证编号，平台生成，不含任何个人信息 |
| `kind` | `report` / `custom` / `work_sample` |
| `role` | 考的是哪个岗位 |
| `issuer` | 签发方描述 |
| `candidate_label` | 候选人在平台上自报的代号，**不是真实姓名**，我们不做实名 |
| `grade` + `scores.total/deliverable/execution` | 等级与分数 |
| `summary` | 一句话结论，≤ 600 字 |
| `issued_at` | 签发时间（本地时间，`YYYY-MM-DD HH:MM:SS`） |
| `page_url` / `embed_url` | 完整公开页 / 嵌入页 |

**永不返回**：联系方式、邮箱、手机、IP、内部 user_id、IP 哈希、交付物全文。交付物全文只在 `page_url` 里，由人力点开查看。

## 3. 嵌入示例

```html
<iframe src="https://zhidaoflow.cn/career/embed/verify/REPLACE_ID"
        width="100%" height="330" style="border:0;max-width:600px"
        title="验真凭证"></iframe>
```

卡片自带样式，宽度自适应到 560px 上限；高度建议 320–360，不要给 `height:100%`，否则 iframe 内会留白。

## 4. 接入路径（按落地难度排序）

| 平台 | 做法 | 需要什么 |
|---|---|---|
| 企业微信工作台 | 自建应用 H5 页，HR 点开即查；OAuth 拿 userid 做访问日志 | 企微应用 AgentId + Secret（已有） |
| 飞书招聘 / 自建应用 | 网页应用挂同一个 H5，或机器人卡片里放凭证按钮 | 飞书 App ID + Secret（已有） |
| Moka / 北森 | 走它们的开放平台，在候选人详情页加「查看证据」标签页 | 对方商务开通 + 回调地址备案 |
| Greenhouse / Lever | 申请 partner 集成，审核后进他们的 marketplace | 公司主体、隐私政策、数据删除流程文档 |

工作样本凭证附带 `work_sample` 对象。

| 字段 | 含义 |
|---|---|
| `time_limit_minutes` | 任务配置的限时，缺失为 null |
| `submission_channel` | 评分时收到交付物的渠道，取值 workspace、agent_protocol 或 unrecorded |
| `agent_replies` | 定稿时记录的 Agent 回复数，历史样本无记录为 null |
| `review` | 可选的候选人公开声明：checked_source（对照原材料）、tested_output（测试结果）、unrecorded（无声明） |

复核方式由候选人在工作台交付时选择，独立于评分。报告和自定义考卷沿用原有凭证字段。

## 5. 边界（写死，不因客户要求改）

1. **只读**：ATS 只能查，不能改我们的凭证。
2. **不存对方数据**：我们不接收、不缓存简历、JD、候选人手机号。
3. **不代操作**：不替企业发 offer、不替候选人投递、不自动发消息。
4. **不实名**：接口只给候选人自报代号；身份匹配由企业自己完成。

## 6. 未实现（下一阶段）

- **Webhook 推送**：企业登记回调地址，评测定稿后 `POST` 结果，HMAC-SHA256 签名、失败重试、事件去重。表结构、签名规范、重试策略都没写，先不承诺。
- **批量查询**：`POST /api/v1/verify/batch`（当前需要逐个 GET）。
- **企业绑定与配额**：目前没有企业账号概念，公开只读即全部能力。
