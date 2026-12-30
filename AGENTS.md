# AGENTS.md

<!-- @ad-flow: initialized v1.13.0 -->

> ad-flow 技能包自身的执行约定，用于维护本仓库与 `docs/devel/` 卡片。安装到目标项目时使用 [templates/AGENTS.md.tpl](templates/AGENTS.md.tpl)，技能入口见 [SKILL.md](SKILL.md)。

## 项目自定义规则 (Project Custom Rules)

- 安装资产（`scripts/`、`templates/`、`workflow.yaml` 的 24 个治理文件 + 12 个校验器文件契约）与维护者工具（`tools/`）的修改必须同步 `tools/check.sh` 与回归测试；安装资产不进入 `tests/`。
- 技能包源码修改使用 Conventional Commits；提交不带 AI 署名尾注。
- 技能自身的能力演进记录在 `docs/devel/task/` 与设计基线，发版时按批次归档至 `docs/archive/<version>/`。
- 校验器输出、`hint`、`--list-checks`、`--scaffold` 与 `--scope` 的 Agent 使用约定见 [Agent Command Surface](references/08-agent-commands.md)。人类只用自然语言提出需求。

## 本仓库建卡与归档流程

1. 按[变更 SOP](references/02-change-sop.md)或[任务 SOP](references/03-task-sop.md)确定 C/T 轨道。有对应待办时，先定位原文行。
2. **先分级讨论再选轨道。** 核实问题，L0 说明理由。新增能力或改变规则时，按[任务卡提示词](templates/docs/task/README.md.tpl#grill-me)与用户至少讨论一轮。
3. **建卡前生成只读计划（A6）。** 确定现行设计主题、标题、卡片版本与分支，T 卡同时确定里程碑。Agent 在当前工作树运行 `scripts/adflow-verify --scaffold new-card --plan --json`，按 Agent Command Surface 传参。本仓 `docs/standards/` 的 C/T 模板分别链接到技能包的模板源。能否落盘只看 `scaffold.executable`：为 false 时补齐 `scaffold.missing`、处理 `scaffold.blocked_by` 后重跑；为 true 时核对现行设计、建议卡号、目标文件、总账和待办原文，输入变化时重新计划。
4. 核对只读计划后保留原输入，用同一个 `PLAN_ID` 将 `--plan` 换成 `--apply PLAN_ID`，按计划的 `writes`、`topics` 与 `todo` 创建卡片、登记总账与主题，并移出计划中唯一匹配的待办行，以 `applied` 和实际写入核实结果。按所选 SOP 补齐正文、里程碑和验收条件。落盘后逐项核对差异，再运行 `scripts/adflow-verify --json`。中断后先核对已写入的卡与登记再继续，避免重复建卡。

接手先用 `--resume ID`，审查用 `--review ID --base REF`，协作写入与恢复遵循[写入与交接](templates/docs/README.md.tpl#5-写入与交接)。

发版时按[归档 SOP](references/07-release-archive-sop.md)确认批次范围并执行预检，另用 `tools/check_downstream.py PROJECT` 在真实下游项目的临时副本上核对复核结论与升级。
