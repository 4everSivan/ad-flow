# v1.10.0 发布前验证

2026-12-15 在 macOS 和 Python 3.9.13 上完成本地验证。经人工确认，本批次归档 11 张已关闭的变更卡和 8 张已完成的任务卡，详见[批次总账](../index.json)。

## 发布检查

| 检查 | 结果 |
|---|---|
| `sh tools/check.sh` | 归档前、归档后各 258 项测试全部通过。版本锚点、安装清单和 Shell 语法检查通过。新版本包含 24 个治理文件和 12 个校验器文件。 |
| `scripts/adflow-verify --release v1.10.0 --json` | 归档前后均命中相同的 19 张卡，退出码均为 0，错误、警告和建议均为 0。 |
| 归档完整性 | 与 `cfcb871` 比对，11 张变更卡只更新了 `sync.tag`，8 张任务卡内容未变。设计文档无改动。更新日志的 21 处卡片链接覆盖 19 张归档卡。 |
| 主题查询 | `AgentWorkflow`、`CommitEvidence`、`VerifierModularization`、`ArchiveCardQuery`、`VersionUpdateCheck` 的默认查询和历史查询均命中本批次对应卡片，路径和状态一致。活跃查询均为空。 |
| 卡号续编 | `--next-id change` 返回 `C012`，`--next-id task` 返回 `T14`。 |
| 隔离升级 | 在临时项目安装 `v1.9.0` 标签中的文件，模拟 GitHub 发布接口并使用本地 `v1.10.0` 候选包升级。初始化和流程复核均通过。自定义规则、设计与归档条目保留，快照中的原件逐字节一致。 |

## 验收记录

下表汇总各卡已有的 49 项验收结果。各卡校验退出码均为 0，所列实现提交均可从发版前的主分支追溯。

| 卡片 | 状态 | 通过项数 | 实测流水 | 实现提交 |
|---|---|---:|---|---|
| [C001](../change/C001.json) | `closed` | 2 | `local-20261215-150107` | `f8e824a` |
| [C002](../change/C002.json) | `closed` | 2 | `local-20261215-150107` | `f8e824a` |
| [C003](../change/C003.json) | `closed` | 2 | `local-20261215-150107` | `f8e824a` |
| [C004](../change/C004.json) | `closed` | 3 | `local-20261215-150107` | `f8e824a` |
| [C005](../change/C005.json) | `closed` | 2 | `local-20261215-150107` | `f8e824a` |
| [C006](../change/C006.json) | `closed` | 2 | `local-20261215-150107` | `f8e824a` |
| [C007](../change/C007.json) | `closed` | 2 | `local-20261215-150107` | `f8e824a` |
| [C008](../change/C008.json) | `closed` | 3 | `local-20261215-150107` | `f8e824a` |
| [C009](../change/C009.json) | `closed` | 3 | `local-20261215-150107` | `f8e824a` |
| [C010](../change/C010.json) | `closed` | 2 | `local-20261215-150107` | `f8e824a` |
| [C011](../change/C011.json) | `closed` | 2 | `local-20261215-150107` | `f8e824a` |
| [T06](../task/T06.json) | `completed` | 2 | `local-20261214-1155` | `148b9ab` |
| [T07](../task/T07.json) | `completed` | 2 | `local-20261214-1155` | `148b9ab` |
| [T08](../task/T08.json) | `completed` | 3 | `local-20261214-1225` | `2623578` |
| [T09](../task/T09.json) | `completed` | 4 | `local-20261214-1511` | `77559ca` |
| [T10](../task/T10.json) | `completed` | 4 | `local-20261214-1511` | `77559ca` |
| [T11](../task/T11.json) | `completed` | 3 | `local-20261215-153209` | `824dde6` |
| [T12](../task/T12.json) | `completed` | 3 | `local-20261215-153209` | `824dde6` |
| [T13](../task/T13.json) | `completed` | 3 | `local-20261215-153209` | `824dde6` |
