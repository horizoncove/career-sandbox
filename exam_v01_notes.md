# 考场协议 v0.1 实现说明

对照草案：`/workspace/career-sandbox/protocols/01-考场协议-v0.1.md`、`02-岗位证据模板-软件工程-v0.1.md`、`03-题库模板-v0.1.md`。

现网基址：`https://zhidaoflow.cn/career/api/v1`。本轮是在既有 Python 主干上补齐协议，不另起一套应用。原有 `/api/agent/*` 高压轮 / 限时样本、首页门槛标志、免密预览均保留。工作台测试岗位为 8 个中文岗位：原 4 个岗位改为中文表述，并增补短剧编剧、AI 短剧全案制作、广告优化和直播中控；均改写自公开启事，不是原文照录。考场码是额外鉴权路径，不是免密的替代。

## 三个待定点（已拍板，不重开）

1. 追问由服务端根据候选人上一题答案生成，经 `GET /exams/{id}/next` 下发，`kind=followup`。每场最多 2 次。追问正文引用原回答片段，不引入无关新话题。v0.1 用确定性模板，不用 LLM，便于离线测试。
2. 所有档位（direct / relay / hosted）考场码均为一次性兑换（`EXAM_CODE_USED`）。本轮不做设备指纹。
3. 证据校验先核 `evidence_id` 是否在本次授权档案中。若 claim 含数字，被引用片段中必须出现同一数字，否则降为弱证据（模板 §4.2）。`failed > 0` 不自动判该题错误，但计入一致性分。

## 签名约定

`submit` 与 `finish` 必须带：

- `X-Exam-Signature`：HMAC-SHA256（hex），密钥为兑换响应中的 `session_key`
- `X-Exam-Nonce`：8–128 字符，同一考试内不可重用
- `X-Exam-Timestamp`：ISO 8601 UTC，允许 ±5 分钟

规范串：

```
nonce
timestamp
METHOD
exam_id
action
sha256(body)
```

`action` 为 `submit` 或 `finish`。`METHOD` 大写。`body` 为原始请求字节的 SHA-256 hex。时间以服务端为准。

## 演示考场码

种子码（一次性，未兑换前可用；用过即废）：

- 面试：`CS-INTV-D001` … `CS-INTV-D005`
- 岗位题目：`CS-ROLE-D001` … `CS-ROLE-D005`
- 命题任务：`CS-HOME-D001` … `CS-HOME-D005`
- 已过期（用于测 `EXAM_CODE_EXPIRED`）：`CS-EXPR-D001`

工作台「协议考场」可在免密登录后签发新的一次性演示码（`POST /api/v1/exams/issue-demo`）。演示档案是虚构的后端候选人，不是真实个人。

## 评分

完整性分按证据等级加权：强 100% / 中 70% / 弱 30% / 无 0，再乘以一致性（100 减去失败证据与矛盾罚分）。执行分（确定性规则检查）单独给出，写入凭证草稿，不混进完整性校准区间。诚实的 `unsupported` 不扣分，对应能力项不计为已有证据。

## 本轮缺口（未假装完成）

- 病毒扫描与隔离代码执行：上传流程可用，扫描与沙箱标记为 `skipped_not_in_v0.1`
- 公开凭证页的完整隐私审查：只提供状态接口上的脱敏草稿，无公开页
- 每月 10% 人工抽检流程自动化
- 设备指纹
- 新的支付、Google、SMTP 或正式账号体系
- 首页 / 标识墙改版
- 把登录用户自己的简历自动切成 `ev_` 档案；本轮演示考试一律绑定演示档案
- 追问尚未使用 LLM（仅模板）
- 中英文岗位证据表述差异（模板已列的局限）

## 附加错误码（0.x 新增，不删除草案已有码）

`SIGNATURE_INVALID`、`NONCE_REPLAY`、`ANSWER_INVALID`、`UPLOAD_INVALID`。
