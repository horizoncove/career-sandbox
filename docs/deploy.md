# 部署到生产（服务器）的手续

本文件写给两类人：维护者（执行部署）和外部开发 agent（只改代码，不执行部署）。

生产地址：https://zhidaoflow.cn/career

- 服务器目录：`/opt/career-sandbox`
- 服务：systemd `career-sandbox.service`（Linux 4 worker，监听 `127.0.0.1:3219`）
- 反向代理：nginx 把 `/career` 转到 `127.0.0.1:3219`
- 数据库：`/opt/career-sandbox/data/app.db`（不进仓库，不随代码更新）

服务器是**独立部署克隆**，不从 GitHub 拉取更新。代码改动一律：本机改 → 推 GitHub → 按本文件同步到服务器。

## 一、谁执行

- 代码与测试：任何人（含外部 agent）。
- **部署：仅维护者**。SSH 凭据（别名与私钥）、服务器登录信息由维护者保管，不写进仓库、不写进文档、不发到聊天。

## 二、部署前必须满足

1. `python -m unittest -v` 全绿（当前基线 213 项）。
2. 已推送到 GitHub `main`，并在提交信息里写清改了什么、怎么验。
3. 本次改动的运行时文件清单已确认（对照仓库根目录 `deploy-files.txt`；新增模块必须加进这个清单）。
4. 数据库结构变更已在本地空库上验证过首次建表（`init_db()`），并确认对现有库是增量、不丢数据。

## 三、部署步骤

```bash
# 1) 记下时间戳（备份目录用）
ts=$(date +%Y%m%d-%H%M)

# 2) 备份将要覆盖的运行时文件（只备份会被覆盖的，别整目录拷）
ssh <SSH别名> "cd /opt/career-sandbox && mkdir -p backups/pre-<改动名>-$ts && \
  cp <本次改动的文件列表> backups/pre-<改动名>-$ts/"

# 3) 上传改动文件（只传改动的，不要整包覆盖）
scp <改动文件列表> <SSH别名>:/opt/career-sandbox/

# 4) 语法检查 + 重启
ssh <SSH别名> "cd /opt/career-sandbox && python3 -m py_compile <改动文件列表> && \
  systemctl restart career-sandbox && sleep 3 && systemctl is-active career-sandbox"
```

注意：`static/` 下资源要带上相对路径，例如 `scp static/fonts/x.woff <SSH别名>:/opt/career-sandbox/static/fonts/`。

## 三之二、受限部署通道（推荐；给外部 agent 用）

服务器 root 的 `authorized_keys` 里有一条 `command=` 绑定的部署钥，只能触发 `/usr/local/bin/career-deploy`，不接受任何其它命令。用它部署只要一条命令：

```bash
cd <career-sandbox 仓库>
tar czf - -T deploy-files.txt test_*.py samples/*.json | ssh career-deploy
```

脚本按顺序做：路径与清单校验 → `py_compile` → 在临时目录跑全量单元测试 → 备份到 `backups/deploy-<时间>` → 覆盖运行时文件 → 重启服务 → 探活 `/healthz`（最长 90 秒）→ 失败自动回滚。

- 只认 `deploy-files.txt` 里的文件；`test_*.py` 与 `samples/*.json` 只用于门禁测试，不写进生产目录。
- 不能做的事：执行任意命令、读文件、改 `.env`、改 `data/`、改 `backups/`、装包、动 nginx。
- 私钥只留在部署机（`~/.ssh/career_deploy_ed25519`），**不要把私钥内容贴进聊天、仓库或工单**。
- 新增模块要先把它加进 `deploy-files.txt`（并提交），否则会被拒绝。

## 四、部署后验收

```bash
curl -s -o /dev/null -w '%{http_code}\n' https://zhidaoflow.cn/career/            # 200
curl -s -o /dev/null -w '%{http_code}\n' https://zhidaoflow.cn/career/healthz     # 200
systemctl is-active career-sandbox                                               # active
journalctl -u career-sandbox --since '5 minutes ago' | grep -ci 'traceback'       # 0
```

再按本次改动点做一次真实冒烟（页面 200 + 关键接口一次成功调用），并清理冒烟造出来的测试数据（档案、身份、回答）。

## 五、回滚

```bash
cp /opt/career-sandbox/backups/pre-<改动名>-<ts>/* /opt/career-sandbox/
systemctl restart career-sandbox
```

数据库结构变更的回滚：优先改代码向后兼容，不删表、不改列类型；必须回退时先停服务再动库，并保留 `data/app.db` 备份。

## 六、红线（违反即视为部署事故）

1. 不动 `.env`（含模型与密钥配置）。
2. 不动 `data/`（生产库只通过代码迁移，不手工改数据）。
3. 不动 `backups/` 里的历史备份。
4. 不动 PM2 的 `:3218` 服务、不动 nginx 配置。
5. 密钥、令牌、邀请码不进仓库、不进聊天、不进日志；日志与错误信息里不得回显密钥。
6. 发布类接口只返回白名单字段（无联系方式、无邮箱、无 IP、无 user_id）。

## 七、记录

部署完在团队任务板追加一行：时间（取自系统时间）、提交号（本机与服务器各一个）、改动的文件、验收结果、备份目录。追加写，不改历史行。
