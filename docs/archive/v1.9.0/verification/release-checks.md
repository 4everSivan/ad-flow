# v1.9.0 发布前验证

本机使用 macOS 和 Python 3.9.13，验证日期为 2026-12-12。

| 检查 | 结果 |
|---|---|
| `tools/check.sh` | 172 项通过，版本锚点、24+2 安装包和 Shell 语法检查通过。 |
| `scripts/adflow-verify --card T05 --to completed --record --json` | Exit 0，卡片取得 `completed` 前置回执。 |
| `scripts/adflow-verify --card T05 --to completed --sync --json` | Exit 0，同步卡片与总账状态为 `completed`。 |
| `scripts/adflow-verify --release v1.9.0 --json` | 归档前和归档后均为 Exit 0，错误、警告和建议均为 0。 |
| `scripts/adflow-verify --topic AgentWorkflow --scope history --json` | 命中本批次归档的 T05，状态为 `completed`。 |

[归档 T05](../task/T05.json)
