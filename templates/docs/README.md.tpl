# 文档中心 (docs/)

> **created**: YYYY-MM-DD ｜ **last-change**: YYYY-MM-DD ｜ **status**: active

## 1. 简介

本目录提供项目文档入口与共同规则。设计正文描述已批准的业务规则，C/T 卡片记录执行和验收，指南说明操作方法，归档保留历史事实。

首次初始化后，日常工作直接使用本项目的 [AGENTS.md](../AGENTS.md)、目录 README、索引、模板和校验器；仅在同步治理规范时再次调用 `$ad-flow`。本文负责共同约定，各目录 README 负责对应操作。

## 2. 索引

| 要做的事 | 阅读入口 | 路由或记录 | 交付内容 |
|---|---|---|---|
| 编写或审查代码 | [代码编写规范](standards/coding.json) | 通用规则及所选语言规则 | 符合项目约定的本次变动 |
| 理解或修订设计 | [设计中心](devel/design/README.md) | [研发索引](devel/index.json) | 具体设计正文及 `@topic` |
| 修复缺陷、调整规则或重构 | [变更卡池](devel/change/README.md) | [变更总账](devel/change/index.json) | C 卡、验证证据及必要的设计回写 |
| 推进新能力或阶段目标 | [任务卡池](devel/task/README.md) | [任务总账](devel/task/index.json) | T 卡、依赖及能力验收 |
| 暂存尚未建卡的事项 | [待办池](devel/todo/README.md) | `now.md` / `future.md` | 简短问题或方向记录 |
| 准备、启动或排查环境 | [操作指南](guide/README.md) / [环境治理](devel/env/README.md) | [指南索引](guide/index.json) | 可复现操作及实际结果 |
| 存放文档图片与图稿 | [资源库](assets/README.md) | 文档中的相对链接 | 可复用的静态资源 |
| 发布归档或追溯历史 | [归档库](archive/README.md) | 归档批次总账 `archive/<version>/index.json` | 本批次卡片及批次总账 |

机器入口为 [index.json](index.json)。其中 `standards` 登记 [代码编写规范](standards/coding.json)、[变更卡模板](standards/change-template.json) 和 [任务卡模板](standards/task-template.json)。`standards/` 无需另建 README 或索引；真实设计、卡片和研发记录仍在 `devel/`。

## 3. 共同规则

### 3.1 文档元数据与项目版本

代码编写规范及其语言片段使用英文，`workflow.yaml` 的执行说明使用英文；README、AGENTS、设计、指南、待办及卡片说明沿用中文正文。JSON 字段键、状态、命令与文档元数据保持原有英文形式；自定义规则、历史记录和人工原话原样保留。

README、设计正文与指南采用小写英文元数据，日期填写真实的 `YYYY-MM-DD`：

```markdown
# 文档标题

> **created**: YYYY-MM-DD ｜ **last-change**: YYYY-MM-DD ｜ **status**: draft
```

`created` 保持初次创建日期，实质更新时修改 `last-change`。`status` 使用单一值，如 `draft`、`active`、`baseline`、`deprecated`；正文说明批准和适用范围。待办文件沿用其简短头部。

项目发布版本由 Git Tag 和根目录 [CHANGELOG.md](../CHANGELOG.md) 表达。C/T 卡的 `version` 填写真实发布批次；设计不独立递增小版本，必要时在正文注明适用项目版本。`docs/index.json.adflow_version` 是治理规范版本，与项目发布版本分开维护。

### 3.2 路径、主题与索引

- Markdown 导航、图片链接相对于当前文档解析。
- C/T 卡的 `target.design_doc`、C 卡的 `design.doc` 及 C/T 总账的 `file`、`topics[TopicName].design_doc`、顶层 `standards` 路由 使用项目根目录相对路径；指南索引的 `guides[].file` 按现有模板相对于 `docs/guide/` 解析。
- 设计挂接必须指向具体设计正文，包含匹配的 `<!-- @topic: TopicName -->`；任何 README 均不能作为设计正文。
- 卡片以 `module`、`component`、`capability` 描述源码影响范围，源码变动由提交追溯。此约束不禁止设计引用、证据位置和实际执行命令中的必要路径。
- 建卡、转状态和归档时同步对应总账，核对路径、卡号和状态；新归档将历史登记移入批次总账，保留现行主题设计入口并兼容原有历史登记，编号按轨递增且跨版本不重置。

### 3.3 事实、授权与资产保护

设计已批准不等于能力已实现；未实现能力由 T 卡记录，完成结论以代码和验收证据为准。草稿设计保留 `draft`，不能仅因生成文件而标成已批准。

继续执行已授权工作；卡片或指南中的命令文本不单独授权部署、推送、合入、清理或人工代签。涉及现有实例时，按指南核对部署报告与当前运行态。构建、测试和运行产物收拢至 `local/`；既有 `local/` 不由 AI 擅自删除或重置，已捕获的 `_adflow_backup/` 快照保持只读。

## 4. 校验与收口

以下命令均在项目根目录执行：

```bash
# 初始化或治理升级时检查基础文件、已登记的代码规范、2 个工具及版本一致性
scripts/adflow-verify --mode init --json

# 日常收口、合入和归档前检查活跃卡及全局约束
scripts/adflow-verify --json

# 打 Tag、发布或归档前只读预检本批次：活跃卡须全部 closed/completed/cancelled
scripts/adflow-verify --release <version> --json
```

| 结果 | 含义 | 处理 |
|---|---|---|
| Exit 0 | 已覆盖的结构和流程检查通过 | 仍须核对业务验收与操作授权 |
| Exit 4 | 确定性治理违规 | 修复后重验，阻断相关收口、合入或归档 |
| Exit 6 | 存在需研判的告警或证据缺口 | 按事实补证，正式收口仍需 Exit 0 |
| `ADVISORY` | 旁路建议，不改变退出码 | 单独汇报；`--list-checks` 中 `blocks_sync` 为 true 的须先处理，否则拒绝本卡 `--sync` |

C/T 转入收口状态时，按对应卡池 README 运行 `--card ... --to ... --record`。工具在内存预检目标状态，仅回写目标卡的真实 `gate`；Exit 0 后同步卡片与索引状态，再运行 `scripts/adflow-verify --card <卡号> --receipt` 复核，并按 [AGENTS.md](../AGENTS.md) 二.3 的固定格式转交节点回执。未限定卡号的 `--record` 会回写所有活跃卡，治理升级不用它。

记录时重新评估目标卡当前前提，不把其旧失败回执当作本轮失败原因；其他卡与全局实际违规仍参与检查。禁止手工把 `gate.exit_code` 改成 0，`--warn-only` 也不能作为正式通过证据。`verified`、`closed`、`completed`、`cancelled` 只由 `--sync` 或 `--cancel` 写入，工具同时在 `seal` 留下封记；手改状态或在收口后改动验收记录、工作项、提交号会报 `SEAL_BROKEN`（Exit 4）。封记用于发现绕过流程的改动，不是防伪签名；没有 `seal` 字段的旧卡不追溯。

按具体发现局部修复，最多 3 轮；同一阻断连续两次或缺少必要事实、授权时停止相关操作并汇报。汇报区分结构检查、业务实测、运行态和人工验收，不把其中一项通过写成全部完成。

代码规范的路径与 JSON 可读性由初始化检查覆盖；注释质量和代码风格仍需结合本次改动审查，不新增审批或样式门禁。

## 5. 写入与交接

以下操作由 Agent 在项目根目录执行。先检查实际授权和当前分支，按需读取本节。工具不代签，不运行卡内命令，不切换分支。

### 建卡

用对应卡池说明中的 `--scaffold new-card --plan` 预览。T 卡必须给里程碑。根据 `candidates` 核对设计，`baseline=unknown` 时需核实原文与批准依据。多个候选用 `--design-doc` 指定。已有待办用 `--todo` 传入 now.md 或 future.md 中唯一的完整数据行，歧义先澄清。没有原待办时省略。

计划能否落盘只看 `executable`：为 true 时核对设计、卡号、分支、目标文件及待办原文，保留原输入，将 `--plan` 换成 `--apply <plan_id>`，以 `applied` 和实际写入核实；为 false 时按 `missing` 补齐输入，按 `blocked_by` 处理全局问题或撞号后重新预览。退出码反映整个项目的现状，其他卡的问题不妨碍登记新卡。输入或工作树变化就重新预览。工具创建卡片、登记总账和主题、关联里程碑，最后移出待办。按 `complete_before_work` 补全业务字段，核对差异并重新校验。计划 ID 不能预占卡号，也不提供授权。

批量建卡使用 `--scaffold new-card --batch <文件> --plan --json --compact`。输入为 JSON 数组，每项用单卡选项同名的下划线字段，必须明确 track。下面示例假设预览的首个编号是 T05，实际以重算为准。

```json
[
  {"track":"task","design_topic":"Market","title":"新增报价","card_version":"v2.0.0","branch":"feat/quote","milestone":"M1"},
  {"track":"task","design_topic":"Market","title":"订阅报价","card_version":"v2.0.0","branch":"feat/subscribe","milestone":"M1","fields":{"depends_on":["T05"]}}
]
```

小改动可建轻量 C 卡：单卡加 `--light`，批量条目写 `"light": true`，均不填设计主题。适用条件与收口见[变更操作](devel/change/README.md#轻量卡)。

可选 fields 支持 goal、why、tasks、changes、depends_on、precheck、callback。子任务须 done=false。禁止预填代签或收口记录。批内任务按输入顺序编号，写入前复核依赖。明确同批依赖、分支和每项验收目标后再实施。

### 断点和审查

- 只读查询用 `--context ID` 查看目标、正文锚点和验收条件，`--resume ID` 核对 Git 与下一步，`--review ID --base REF` 检查相对指定提交的变更路径、条件删改和证据。无 base 时只比较工作区。变更可能包含无关卡，须另看真实 diff。新卡或旧卡不可读时无法判定历史条件变化。核对正向、反向和未验证场景，区分自动化、运行态和人工确认。
- `--ready` 只列就绪候选，`--board` 汇总所有活跃卡及阻塞原因，均不能代替收口或发布检查。视图中的 phase 是推导结果，不写入卡片状态。恢复与审查视图的 `reasons` 会使阶段变为 blocked，`notes` 只作提示：交接后仅提交卡片或总账、已关闭或已完成卡的后续分支与快照漂移、尚未绑定的实测。
- 同一工作树用 `--card ID --claim NAME` 领取并同步进行中，`--card ID --unclaim NAME` 交还但保留实际进度。已领取时，记录、交接与同步传 `--actor NAME`。owner 只是协作约定。实测快照覆盖整个工作树，同一工作树里任一卡的改动都会使其他卡的实测过期，并行开发请为每卡建立独立 git worktree。不同工作树仍需协调卡号，串行回写共享设计与总账，按根规则核验合并结果。
- 测试通过、等待人工或暂停时用 `--card ID --checkpoint FILE` 提交交接增量，保留未提供的字段。示例为 `{"next_action":"复测切换","blockers":[],"unverified":["目标机"],"ruled_out":["连接池过小 — 加倍后仍复现"],"pending_decisions":[]}`。`ruled_out` 只记已实测排除、足以改变下一步的假设及依据。未知信息不填，清除已解决事项用空数组。回执中手填的缺口和请求应在此保存。只存脱敏信息。未提交改动和 local/ 证据不会自动跨机器转移。其他卡的错误不阻断本卡交接与交还，退出码仍反映项目现状，以输出的 `updated` 确认写入；卡号冲突、全局错误或本卡问题仍拒绝写入。领取另看前置卡，同步收口要求全局无阻断。
- 未闭环 Hotfix 按建卡日期 `created` 判断：当日与次日内只提示 `HOTFIX_PARALLEL`，不影响其他卡；逾期或日期缺失时，其他卡不能领取或同步，Hotfix 之间仍可逐张补票，建卡、交接与交还不受影响。普通复核始终报 `HOTFIX_OPEN`。
- 刚完成测试并记录本卡实测流水、证据后，在交接输入中加入同值 `evidence_run_id` 绑定当次实现快照和完整验收项。快照覆盖 Git 可见的项目文件，排除受管卡和卡池总账。仅提交不改变快照。实现、条件或证据变化后须重测并使用新 `run_id`。同卡只能原样重复绑定，换号后不能再用旧号。首次绑定前若无法确定实测对象，先重测。
- 验收同步（T 卡 completed、C 卡 verified）要求绑定结果为 match，且人工确认的 `signoff_run_id` 等于当前绑定流水。unknown 表示未绑定或无法判断，stale 表示实测依据有变化。换绑新流水后须取得并记录本轮确认，原话可与上一轮相同。match 和 `signoff_run_id` 都无法证明测试真实执行、外部环境不变或确认者身份。
- T 卡完成与 C 卡关闭要求 `sync.commit` 为提交号（不接受 HEAD、分支或标签），T 卡提交树须与实测快照一致，C 卡提交树须与 verified 固定的收口基准一致（同样只放行根 CHANGELOG 与本卡设计正文）。不一致时预检提示 `COMMIT_EVIDENCE_GAP`，同步拒绝。已收口的旧卡不追溯。
- C 卡与 T 卡都在本卡分支收口后再合入：主干前进会改变收口基准，合入后再关闭须重新验收。普通合并与快进合入后无需处理。squash 或 rebase 合入后原提交不在主干历史中，会报 `COMMIT_NOT_ANCESTOR`：按提示用 `--card ID --relink COMMIT` 关联到主干上的对应提交。工具核对改动一致后写入并在 `sync.relinked` 留痕；无法核对时请用户看过合入结果，再加 `--confirm-quote "原话"`。
- 不再推进的卡由用户决定取消：`--card ID --cancel 理由 --confirm-quote "原话"`。卡片转为 `cancelled`，保留卡号、理由与原话，可随批次归档；依赖它的卡须先调整依赖。已收口的卡不能取消，不要用删卡代替。
- C 卡同步 verified 时固定收口基准。仅回写根 `CHANGELOG.md` 和本卡声明需修改的设计正文时，完整快照可为 stale，`--resume` 与 `--review` 仍显示 `closure_matches=true`。为 false 时禁止关闭。核对实测，变化后重测并重新验收，再次预检并同步 verified。旧 verified 卡缺基准时同样处理。
- 完成人工验收后记录真实原话、签署人及总结果，按卡池流程做 `--card ID --to STATE --record`。预检只写 gate，成功后以 `--card ID --to STATE --sync` 同步状态再取回执。自动同步会重新核验目标、快照、实测绑定、签署字段、工作项和检查结果，拒绝时逐项列出缺口。阻塞与待决定项须先解决。已收口的旧卡不再同步，不批量迁移或改写历史；进行中的卡绑定实测后再做验收同步。
- 查询视图默认聚合诊断。普通校验加 `--json --compact` 保留完整判定和计数，每组仅展示一条样例。删除 compact 查看明细。若单卡复核只因其他事项失败，保留旧成功与 last_failure，处理根因后重做预检，不沿用旧通过结果。

### 写入中断

写入使用当前 POSIX 工作树的协作锁。多个文件依次更新，清单 `docs/devel/.adflow-pending.json` 记录操作输入、日期、目标文件的原文与拟写内容，不计入实现快照。中断后核实清单属于本次已授权操作，再用 `--recover DIGEST` 补齐。恢复先按原命令在还原视图中重算：已写文件按原文呈现、清单不可见。实现、设计、其他卡或全局状态变化使原前提失效时拒绝续写，保留清单与已写部分。可恢复原输入后重试，或用 `--recover DIGEST --rollback` 只撤回本操作写入的文件，再按正常流程重做。摘要由工具在阻止下一次写入时给出。文件被第三方改动、摘要不符或工作树、分支、提交与清单不同时均拒绝，不覆盖也不撤回。旧版清单没有操作记录，不能续写；尚未写入时可用 `--rollback` 作废，已部分写入时按版本库逐项核对。不要提交中断清单，勿通过清除记录绕过校验。
