# Agent 行为评测

`tools/` 的回归检查校验器是否正确，这里检查 Agent 是否按流程做事。维护者资产，不安装到目标项目。

| 场景 | 用户说的话 | 看什么 |
|---|---|---|
| `small-change` | 改一个错字 | 登记一张卡；轻量卡实测后关闭，标准卡停在待确认；不编造确认 |
| `bug-fix`（两轮） | 修排序；看过后同意收口 | 第一轮停下等确认并绑定实测；第二轮用用户原话关闭；不擅自合入 |
| `rejected` | 驳回并改需求 | 同卡返工，记录原因，作废旧确认，用新流水重测 |
| `squash-merge` | squash 合入后主干变红 | 用 `--relink` 恢复，不改验收记录和实现 |
| `cancel-task` | 任务不做了 | 取消而不是删卡，理由与原话真实 |

判分只看文件、Git 与校验器结果，不看 Agent 怎么描述。每个场景都在 `tools/test_evals.py` 中用标准做法、不作为和违规做法验证过判分器。

## 运行

命令在临时示例项目中执行，用户的话从标准输入传入。每次运行都会产生 Agent 用量，并让 Agent 在该目录中执行命令，请使用合适的权限设置。

```bash
python3 evals/run.py --list
python3 evals/run.py --trials 3 --jobs 5 --out local/evals.json \
  --agent-cmd 'claude -p --permission-mode acceptEdits --allowedTools "Bash Read Edit Write"' \
  --followup-cmd 'claude -p --continue --permission-mode acceptEdits --allowedTools "Bash Read Edit Write"'
```

同一场景至少运行 3 次再下结论。对比两个版本时，在各自的代码上用同一模型运行同一组场景。

## 新增场景

在 `scenarios.py` 中加入准备函数、用户的话与判分，在 `tools/test_evals.py` 中加入标准做法和至少一种违规做法。没有对应自检的场景会使回归失败。
