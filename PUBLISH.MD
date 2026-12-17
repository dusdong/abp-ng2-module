# 生产包交接

[`@du-abp/abp-ng2-module@13.1.0`](https://registry.npmjs.org/@du-abp/abp-ng2-module/13.1.0) 已手动首发，禁止再次提交。生产目标为 npmjs、public、latest，开发根始终私有。仅[手动工作流](.github/workflows/npm-release.yml)处理高于首发的 13 系稳定版。日常 [CI](.github/workflows/npm-ci.yml) 和本地[制包检查](README.MD#从干净副本制包与回归)不能授权发行。当前版本的 CI 仍可运行。

## 启用条件

维护者确认以下条件后，才可单独将组件仓 Actions 变量 `NPM_STAGE_ENABLED` 设置为 `true`。未配置时拒绝暂存。保护和 npm 端授权须另行核实，仓库文件及离线测试无法证明已启用。

- 组件仓 `dusdong/abp-ng2-module` master、[发行仓](https://github.com/dusdong/du.aspnetboilerplate) main 均为公开仓的受保护主线。环境 `npm-stage` 仅开放 master，要求指定人员审批，关闭管理员绕过。每次放行后工作流还要读取该运行的批准记录。
- npm 包的 [Trusted Publisher](https://docs.npmjs.com/trusted-publishers/) 精确绑定 GitHub 的 `dusdong`、`abp-ng2-module`、`npm-release.yml` 和 `npm-stage`。仅允许 [stage](https://docs.npmjs.com/cli/v11/commands/npm-stage/)，禁用直接发布与标签管理。只有暂存 job 申请 OIDC，无长期令牌或手动登录回退。

## 逐批操作

1. 在生产清单和包内说明中选定获准版本，交付组件 master 提交 A。确认 CI 通过、发行仓 main 提交 R 的 `abp-ng2-module` gitlink 指向 A，且两端登记源可取。以下 SHA 均为 40 位小写十六进制提交。
2. 从组件 master 调度 `prepare`，`release_sha=R`，留空运行 ID。使用固定工具和原锁制包一次，由 R 的 `eng/npm_batch.py` 核验六组隔离消费。保存运行 ID、尝试编号、产物 ID 和摘要。按 ID 取得 `npm-candidate-<运行 ID>-<尝试>`，独立复算 `candidate.tgz` 的 SHA-256、SRI 及 `index.json`、`checks.json` 的原字节摘要。两代代表性应用须用同件试装、恢复，按[公开验收字段](scripts/npm_contract.py)仅交接脱敏结论。
3. 调度 `stage`，`release_sha=R`、`prepare_run_id` 填上述成功运行 ID。预检核对来源、产物与公开包。受保护作业等待时，维护者核查已有待审件、历史未决尝试、授权与当前公开状态。仅当明确无待审或未知结果时，按[发行约定](https://github.com/dusdong/du.aspnetboilerplate/tree/main/docs/maintenance)审查合入唯一许可。发行仓 `docs/maintenance/npm/current.json` 指向同目录版本子目录的 `permit.json`，绑定本次 stage 运行 ID、准备运行、尝试、产物及全部摘要，登记 `pendingReview=clear`。同目录保存原始清单、检查和 `acceptance.json`。复核无并行人工操作后批准环境。仅首尝试可按当时发行仓 main 的 P 提交原件一次。保存 P、运行链接和待审 UUID。
4. 暂存成功仅表示待审。维护者用本人会话按 UUID 查询并下载待审件，复核发布者、registry、版本、标签、SHA-256、SRI、归档清单与最新版本。取得具体公开授权后本人使用 2FA 批准，单独记录结果。
5. 调度只读 `verify`，`release_sha=P`，留空运行 ID。从 P 的原始许可定位 R 与 A，匿名回读下载内容并重新执行六组公开消费。保留每组退出码、失败、未执行项与限制。CI 产物过期后仍可凭 P 复验。

## 中断和恢复

取消、超时、缺回执或状态不明时禁止重跑写入。人工查公开状态和待审列表，同件待审只续审，已公开同件只重验，冲突即停。只有确证未写入且无待审才可为新运行重新授权。原件过期需重新制备并验收。停用时关闭变量，按授权撤销 npm 信任。消费者恢复已验锁、来源和资源，Angular 22 禁用仅声明 21 的上游版。已公开内容有误须以新版本修正。
