# v1.11.0 发布前验证

2026-12-23 在 macOS、Python 3.9.13 上完成本地验证。本批次归档 19 张已关闭的变更卡，无任务卡，详见[批次总账](../index.json)。归档步骤未改动既有设计文档（01–07）；08、09 为发版前新增的设计文档。

## 发布检查

| 检查 | 结果 |
|---|---|
| `sh tools/check.sh` | 归档前、归档后各 339/339 项测试通过，0 失败、0 跳过。版本锚点、安装清单、Shell 语法与校验器命令均通过；归档后全量运行约 206 秒。 |
| `scripts/adflow-verify --release v1.11.0 --json` | 归档前后均命中本批次 19 张卡，退出码均为 0，错误、警告与建议均为 0。 |
| 归档完整性 | 19 张变更卡只更新了 `sync.tag` 为 `v1.11.0`，卡片其余内容未变；现行变更总账无卡片登记，批次总账完整登记 19 张卡与 5 个主题归属。 |
| 主题查询 | `AgentWorkflow`、`CommitEvidence`、`ArchiveCardQuery`、`VersionUpdateCheck`、`WorkflowReliability`、`EvaluationCriteria`、`WorkflowOptimization`、`VerifierModularization` 的默认、活跃与历史查询均命中正确设计文档；已归档主题的活跃查询为空。 |
| 卡号续编 | `--next-id change` 返回 `C031`，`--next-id task` 返回 `T14`。 |
| 真实下游项目 | `tools/check_downstream.py` 核对 7 个真实项目：复核结论均不变，均为 Exit 0。live-roundtrip、Bruce、oh-my-tab、4everSivan.github.io 升级通过且自有内容丢失 0 行；bill-sharer、knowledge-map 因本地校验器改动拒绝升级，test-anything 因 `docs/README.md` 合并冲突拒绝升级，均给出原因与下一步。 |
| 设计文档基线 | [评估标准](../../../devel/design/08-评估标准.md) 按 3.5 更新 B1、B2、E3、G1、G2、H2 的发版前基线；当前结论与得分不变。 |

## 验收记录

下表汇总各卡已有的 70 项验收结果。各卡校验退出码均为 0，所列实现提交均可从发版前的主分支追溯。

| 卡片 | 状态 | 通过项数 | 实测流水 | 实现提交 |
|---|---|---:|---|---|
| [C012](../change/C012.json) | `closed` | 3 | `local-20261222-225837` | `548b2fc` |
| [C013](../change/C013.json) | `closed` | 3 | `local-20261222-225837` | `548b2fc` |
| [C014](../change/C014.json) | `closed` | 4 | `local-20261222-225837` | `548b2fc` |
| [C015](../change/C015.json) | `closed` | 3 | `local-20261222-225837` | `548b2fc` |
| [C016](../change/C016.json) | `closed` | 3 | `local-20261222-225837` | `548b2fc` |
| [C017](../change/C017.json) | `closed` | 4 | `local-20261223-082641` | `f9ea503` |
| [C018](../change/C018.json) | `closed` | 4 | `local-20261223-082641` | `f9ea503` |
| [C019](../change/C019.json) | `closed` | 4 | `local-20261223-082641` | `f9ea503` |
| [C020](../change/C020.json) | `closed` | 4 | `local-20261223-082641` | `f9ea503` |
| [C021](../change/C021.json) | `closed` | 3 | `local-20261223-082641` | `f9ea503` |
| [C022](../change/C022.json) | `closed` | 4 | `local-20261223-082641` | `f9ea503` |
| [C023](../change/C023.json) | `closed` | 4 | `local-20261223-082641` | `f9ea503` |
| [C024](../change/C024.json) | `closed` | 4 | `local-20261223-082641` | `f9ea503` |
| [C025](../change/C025.json) | `closed` | 3 | `local-20261223-082641` | `f9ea503` |
| [C026](../change/C026.json) | `closed` | 3 | `local-20261223-082641` | `f9ea503` |
| [C027](../change/C027.json) | `closed` | 4 | `local-20261223-082641` | `f9ea503` |
| [C028](../change/C028.json) | `closed` | 4 | `local-20261223-082641` | `f9ea503` |
| [C029](../change/C029.json) | `closed` | 4 | `local-20261223-082641` | `f9ea503` |
| [C030](../change/C030.json) | `closed` | 5 | `local-20261223-111102` | `521a4cc` |
