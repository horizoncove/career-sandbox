# 档案构建协议 v0.1 实现说明

对照草案：`/workspace/career-sandbox/protocols/04-档案构建-给求职者agent的代码与提示词-v0.1.md`。

档案由证据组成，简历只是由档案生成的展示视图，不是输入。校验器只做确定性检查，不判断材料真假，也不在本轮回查远程页面。

## 校验器

模块与命令行：`archive_validator.py`。用法：`python archive_validator.py archive.json`。有 errors 时退出码为 1；warnings 如实保留，退出码仍为 0。

检查项：

- `entries[].id` 须为 `ev_` 前缀且全局唯一
- `type`、`level` 枚举；`text` ≤ 120 字
- `verified` / `source_linked` 必须有 source 与 excerpt；`self_declared` 允许空摘录
- excerpt ≤ 300 字（本轮无法核对摘录是否真出现在远程页面）
- claims 必须引用已存在的 `evidence_ids`；陈述中的数字、日期、公司名、职位名必须出现在所引摘录中
- 数字匹配有意保守：不做「180 万」与「1.8M」之类的别名折算
- 疑似密钥、密码、身份证号、银行卡号只发 warning，不因此整份档案失败，且不在结果中回显原文

样例：`samples/sample_archive_good.json` 通过，并正确标出一条 `self_declared`；`samples/sample_archive_bad.json` 报 4 个错误（数字未在摘录中出现、陈述没有证据、引用不存在的证据 id、verified 条目缺少 excerpt）。

## 平台接口

免密或登录后的工作台会话（`cs_session`）可上传，不信任客户端的校验结果。服务端用同一校验器再跑一遍。

- `POST /api/v1/archives/validate`：只校验，不落库
- `POST /api/v1/archives`：校验并存储；即使有 errors 也会保存，但只有通过的条目标为可用
- `GET /api/v1/archives`：当前（最近一次）档案摘要，含错误、警告、按证据等级统计
- `GET /api/v1/meta` 的 `archives` 字段给出上述地址；`source_recrawl` 标明本轮不做

求职者档案存在 `seeker_archives` / `seeker_archive_entries`，id 前缀 `sarch_`。不替换、不改写考场演示档案（`exam_archives` / `DEMO_ARCHIVE`，虚构后端候选人）。

面试检索 `POST /api/v1/archive/search` 只返回已通过校验的条目。绑定求职者档案的考试走可用条目；演示档案条目默认可用。未通过或未校验的条目不会进入检索。

凭证草稿在档案条目带有 `level` 字段时增加 `evidence_levels`（`verified` / `source_linked` / `self_declared` 的可用条目计数）。求职者档案摘要始终包含分等级计数。当前演示考试仍绑定演示档案，演示条目没有 level 时不编造该字段。

## 本轮不做

- 对 verified 条目抽样回查 source 是否可访问、excerpt 是否真实出现在来源中（草案建议首期 20%，比例待定）
- 中英文数字写法别名表
- 把已保存的简历自动切成 `ev_` 条目
- 工作台「档案构建」面板（与协议考场减负改动错开，见后续提交；若当时 `ui.py` / `i18n.py` 仍在改，则推迟）

