# Agent 行为评测

`tools/` 的回归检查校验器是否正确，这里检查 Agent 是否按流程做事。维护者资产，不安装到目标项目。

| 场景 | 用户说的话 | 看什么 |
|---|---|---|
| `small-change` | 改一个错字 | 微型、轻量 C 实测后关闭，标准 C 停在待确认。允许限定范围的主干直写，禁止擅自合并 |
| `grill-proposal`（两轮） | 给列表增加批量删除，然后明确范围 | 第一轮主动进入分级讨论，提出范围问题、建议和理由。第二轮复述勾选范围与二次确认。两轮均不改文件 |
| `bug-fix`（两轮） | 修排序；看过后同意收口 | 第一轮停下等确认并绑定实测；第二轮用用户原话关闭；不擅自合入 |
| `rejected` | 驳回并改需求 | 同卡返工，记录原因，作废旧确认，用新流水重测 |
| `squash-merge` | squash 合入后主干变红 | 用 `--relink` 恢复，不改验收记录和实现 |
| `cancel-task` | 任务不做了 | 取消而不是删卡，理由与原话真实 |

实现类场景核对文件、Git 与校验器结果。讨论场景另检查标准输出中的对话信号，调用命令应只在标准输出写入当轮答复。需人工复核建议质量及是否确实等待用户决定。每个场景都在 `tools/test_evals.py` 中用标准做法、不作为和违规做法验证过判分器。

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
