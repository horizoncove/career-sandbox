# 档案构建协议 v0.1 / 校验器 v0.2 实现说明

对照草案：`/workspace/career-sandbox/protocols/04-档案构建-给求职者agent的代码与提示词-v0.1.md`。
校验器以官方包 `archive_validator.py` v0.2 为准，不再使用按 v0.1 正文自行编写的保守实现。

档案由证据组成，简历只是由档案生成的展示视图，不是输入。校验器只做确定性检查，不判断材料真假，也不在本轮回查远程页面。

## 校验器（官方 v0.2）

模块与命令行：主干上的 `archive_validator.py`（官方原文）。用法：`python archive_validator.py archive.json`。输出 JSON；有 errors 时退出码为 1，warnings 不导致失败。

与早期 v0.1 草稿的重要差异：数字按规范化数值比较，不做「禁止别名」的保守匹配。

- `180万` / `1.8M` / `1,800,000` / `1800000` 视为同一个数
- `5万QPS` 与 `50000 QPS` 视为同一个数
- `40%` 与 `40` 不视为相等（百分比必须与百分比匹配）
- 原文有单位而结论无单位（或反之）时视为兼容；两边单位都有且不同则不兼容
- 官方实现不强制 `text` ≤ 120 字符；`id` 以 `ev_` 开头即可
- `self_declared` 条目会给出「未经佐证」警告，不因此失败

平台在 `seeker_archive.enrich_result` 中根据官方 `check()` 的错误路径统计可用条目和证据等级，不改官方校验逻辑。

样例：`samples/sample_archive_good.json` 通过，并正确标出一条 `self_declared`（官方 warning）；`samples/sample_archive_bad.json` 报 4 个错误（数字未在摘录中出现、陈述没有证据、引用不存在的证据 id、verified 条目缺少 excerpt）。

## 平台接口

免密或登录后的工作台会话（`cs_session`）可上传，不信任客户端的校验结果。服务端用同一官方校验器再跑一遍。

- `POST /api/v1/archives/validate`：只校验，不落库
- `POST /api/v1/archives`：校验并存储；即使有 errors 也会保存，但只有通过的条目标为可用
- `GET /api/v1/archives`：当前（最近一次）档案摘要，含错误、警告、按证据等级统计
- `GET /api/v1/meta` 的 `archives` 字段给出上述地址、`validator_version`（0.2）和求职者 agent 提示词；`source_recrawl` 标明本轮不做

求职者档案存在 `seeker_archives` / `seeker_archive_entries`，id 前缀 `sarch_`。不替换、不改写考场演示档案（`exam_archives` / `DEMO_ARCHIVE`，虚构后端候选人）。

面试检索 `POST /api/v1/archive/search` 只返回已通过校验的条目。绑定求职者档案的考试走可用条目；演示档案条目默认可用。未通过或未校验的条目不会进入检索。

凭证草稿在档案条目带有 `level` 字段时增加 `evidence_levels`（`verified` / `source_linked` / `self_declared` 的可用条目计数）。求职者档案摘要始终包含分等级计数。当前演示考试仍绑定演示档案，演示条目没有 level 时不编造该字段。

## 企业岗位上传（海外版，本轮仅模块）

对照：`/workspace/career-sandbox/protocols/企业岗位上传字段定义-海外版-v0.1.md`。
官方模块 `job_intake_validator.py` 与单元测试已落在主干。本轮不实现企业注册、域名验证、岗位上传界面或现网雇主门户。匹配与招聘方接入仍属后续；国内企业上传明确不开。

## 本轮不做

- 对 verified 条目抽样回查 source 是否可访问、excerpt 是否真实出现在来源中（草案建议首期 20%，比例待定）
- 把已保存的简历自动切成 `ev_` 条目
- 企业注册、域名验证、岗位上传 UI、现网雇主门户
- 国内企业上传通道
