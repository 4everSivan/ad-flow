# 变更与核验卡池 (change/)

> **created**: YYYY-MM-DD ｜ **last-change**: YYYY-MM-DD ｜ **status**: active

## 1. 简介

C 卡承载缺陷修复、功能回调、参数或契约调整及重构，记录原因、前后差异、影响范围和验证证据。阶段能力建设按 [T 任务轨](../task/README.md) 执行。

日常直接使用本项目的模板和工具。共同路径、授权、校验结果与修复边界见 [文档中心](../../README.md)。

## 2. 索引

| 入口 | 用途 | 维护时机 |
|---|---|---|
| [变更卡模板](../../standards/change-template.json) | 由 A6 生成真实 C 卡 | 建卡时替换示例字段 |
| [index.json](index.json) | `cards` 保存活跃卡路由，`topics` 关联设计主题 | 建卡、转状态、闭环时；归档时移出本批次登记 |
| [设计中心](../design/README.md) | 定位具体设计正文与主题 | 建卡前及规则回写时 |
| [待办池](../todo/README.md) | 接收尚未入轨事项 | 建卡登记后移出对应行 |
| [归档库](../../archive/README.md) | 本批次发布封箱；历史卡经批次总账或 `--topic` 查询 | 卡片 `closed` 或 `cancelled` 且满足发布条件后 |

## 3. 建卡与状态规则

明确的直接需求无需先写待办再删除。建卡前先运行 `scripts/adflow-verify --scaffold new-card --plan --track change --design-topic <主题> --title <标题> --card-version <批次> --branch <分支> [--todo <待办行文本>] --json`；`executable` 为 true 后按[写入与交接](../../README.md#5-写入与交接)核对计划，用 `--apply` 落盘，禁止手抄模板或手写登记；为 false 时先补齐 `missing` 输入再重跑。这些命令由 Agent 执行，人类只需用自然语言提出需求。

卡号由计划给出（口径同 `scripts/adflow-verify --next-id change`），如 `C001`：它覆盖现行总账、各归档批次总账与归档目录，以及本机其他工作树和本地/远端跟踪分支中的最大编号，跨版本不重置。该结果不是原子预占，合入主干前须在合并结果上校验（见 [AGENTS.md](../../../AGENTS.md) 五.1），结合 `ID_DUPLICATE` 和 Git 冲突检查；撞号先修正卡号及引用，不得覆盖另一事项。

| 字段组 | 建卡时写什么 | 收口时补什么 |
|---|---|---|
| 身份与上下文 | `id`、`title`、真实发布批次 `version`、执行分支 `branch` | 与总账保持一致 |
| `target` / `design` | 模块、组件、具体设计正文及匹配主题，是否改变设计规则 | 必要时回写正文及 `rule_diff` |
| `why` / `changes` | 现象、原因、前后差异和影响 | 以实际修复校正描述 |
| `precheck` / `callback` | 实际适用的预检与前后回调命令 | 保存预检结果，按授权执行回调 |
| `verification` | 预定义各项 `true_if` / `false_if`，结果先留 `null` | 真实 `evidence`、`run_id`、结果、人工原话、`signoff` 及本轮确认对应的 `signoff_run_id` |
| `sync` / `gate` | 保留模板默认值 | 真实提交、回写情况及工具记录的门禁结果 |

`target.design_doc` 和 `design.doc` 使用项目根目录相对路径，指向具体设计正文，不能指向 README；主题与正文的 `<!-- @topic: TopicName -->` 一致。命令使用必要路径不违反源码影响范围脱钩规则。

| 状态 | 含义 |
|---|---|
| `draft` / `pending` | 正在定义或等待执行 |
| `in_progress` | 正在修复与取证 |
| `rejected` | 人工明确驳回，保留审计并同卡返工 |
| `verified` | 业务核验与人工确认完成，目标状态预检通过 |
| `closed` | 实现已提交，必要设计回写及 CHANGELOG 记账完成，关闭预检通过；合入另需授权 |
| `cancelled` | 用户决定不再推进，保留卡号、理由与原话 |

### 轻量卡

同时满足以下条件的小改动可用 `--light` 建卡，省去设计挂接、回调与单独签收：不改变任何设计规则；不是故障抢修；一项实测即可说明结果，例如文案、注释或依赖的补丁版本。拿不准时用标准 C 卡，做到一半发现超出条件就取消本卡另建。

轻量卡只有一条记录：`why`、`changes`（改动前后）、一项 `verification.checks`、`run_id` 与 `sync.commit`。流程为建卡、领取、实现并提交、实测后用 `--checkpoint` 绑定、`--to closed --record`、`--to closed --sync`、回执，不经过 `verified`。合入仍须授权，超出范围会报 `LIGHT_SCOPE`。

## 4. 执行与收口

1. **建卡登记**：按计划生成卡片，填写目标和验收契约，在 `index.json.cards` 登记路径及同一状态；来自 todo 的事项同时删除原行。
2. **预检与修复**：在授权范围内运行 `precheck.command`。若已修复，保存证据并跳过重复编码，仍执行后续核验；否则运行适用回调、修复并补针对性回归。
3. **实测与确认**：逐项比对验收条件，记录命令、实际输出及 `local-YYYYMMDD-HHMMSS` 或纯数字 `run_id`，随即用 `--checkpoint` 的同值 `evidence_run_id` 绑定当前实现和验收项（见[写入与交接](../../README.md#5-写入与交接)）；`verified` 同步要求绑定为 match。实现、条件或证据变化后须使用新流水重测。所有业务验收项满足后运行 `scripts/adflow-verify --card <卡号> --receipt`，以节点回执汇报并请求确认；人工明确确认后摘录真实 `user_quote` 与 `signoff`，并把本轮确认对应的流水号写入 `signoff_run_id`（换绑新流水后须重新确认，原话可相同），不得用测试输出代替确认。
4. **预检 `verified`**：保持当前卡片及索引状态，执行下列命令；Exit 0 后再同步两处状态为 `verified`，以节点回执复核。

以下以 `C001` 为例，执行时使用当前真实卡号；命令均在项目根目录运行：

```bash
scripts/adflow-verify --card C001 --to verified --record
```

5. **回写与提交**：仍在本卡分支上，设计规则变化时回写正文，更新根目录 CHANGELOG 的 `[Unreleased]` 条目及总账主题关联，如实更新 `sync.design_pinned`、`sync.changelog`。提交后把包含实测实现的提交号填入 `sync.commit`（不用 HEAD、分支或标签），其提交树须与 verified 固定的收口基准一致，仅根 CHANGELOG 与本卡设计正文可不同（否则提示 `COMMIT_EVIDENCE_GAP`）。
6. **预检 `closed`**：先用 `--resume` 核对 `closure_matches=true`。只允许回写根 `CHANGELOG.md` 和 `design.modified=true` 时本卡挂接的设计正文。基准缺失或不符时先核对实测并重新验收，重做 `verified` 预检和同步。满足前提后执行下列命令。Exit 0 后同步卡片及索引为 `closed`，再以节点回执复核。`sync.tag` 收口时留空，发版归档时随归档提交填写（见 [归档库](../../archive/README.md)）。

```bash
scripts/adflow-verify --card C001 --to closed --record
```

7. **合入**：提交已关闭的卡片与总账，取得合入授权后，在合并结果上运行完整校验再合入（见 [AGENTS.md](../../../AGENTS.md) 五.1）。squash 或 rebase 合入会改变提交号，按[写入与交接](../../README.md#5-写入与交接)用 `--relink` 重新关联。

每次预检 Exit 0 且核对验收后，用相同卡号和目标将 `--record` 换成 `--sync` 同步状态再运行下列命令复核，并把输出的节点回执按 [AGENTS.md](../../../AGENTS.md) 二.3 的格式转交人类（只填「未覆盖」「需要你」两行）。`--record` 只回写本卡真实 `gate`，不会变更卡片或索引状态；结构通过仍需人工核对业务证据。失败处理沿用 [共同校验规则](../../README.md#4-校验与收口)，不手改 gate 消除失败。

```bash
scripts/adflow-verify --card C001 --receipt
```

**驳回**：人工明确驳回后，同步卡片与索引为 `rejected`，在 `rejections` 追加日期、`reason` 和返工动作，清空驳回前的 `user_quote` 与 `signoff`（驳回即作废旧确认；残留旧原话，或返工后沿用 `--record` 记录过的驳回前原话，均报 `SIGNOFF_STALE`），并以节点回执确认驳回已登记；继续同卡修复、用新流水重新取证并重新取得人工确认（同步更新 `signoff_run_id`），然后直接预检并同步 `verified`，不占新号或退回 todo。

**取消**：用户决定不再推进时，按[写入与交接](../../README.md#5-写入与交接)取消，不删卡、不改写为 `closed`。

**Hotfix**：S1/P0 故障可在明确授权范围内先修后补，保留 `is_hotfix: true`。本卡的 `HOTFIX_OPEN` 允许领取、交接与交还，Exit 6 时检查 `updated`。故障恢复后 24 小时内补齐卡片、核验、必要设计回写与 CHANGELOG；工具按建卡日期判断，次日之后仍未闭环会阻断其他卡的领取与同步。紧急性不扩大部署、推送或代签权限。
