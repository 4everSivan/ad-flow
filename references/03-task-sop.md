# 03 - 任务研发流操作规程 (Task SOP)

适用于新阶段立项（Phase）、里程碑（Milestone）拆解、依赖管理及能力交付。本文给出顺序和每一步的判断依据；字段含义与状态定义见[任务卡池](../templates/docs/task/README.md.tpl)，建卡、绑定实测、同步、取消与重新关联提交的写入规则见[写入与交接](../templates/docs/README.md.tpl#5-写入与交接)。

---

## 阶段一：立项与基线对齐

1. **Grill-me 对抗性讨论**：收到新能力需求后，按[任务卡提示词](../templates/docs/task/README.md.tpl#grill-me)与用户至少讨论一轮，再定稿设计并运行建卡计划。目标项目从任务目录 README 读取同一段提示词。
2. **设计先行**：在 `docs/devel/design/` 撰写或修订设计，确立已批准的业务规则，核心小节标注 `<!-- @topic: TopicName -->`。尚未实现的能力由 T 卡记录，交付情况以代码和验收证据为准。
3. **待办**：方向曾登记在 `todo/future.md` 或 `now.md` 时，建卡登记成功后再移出唯一匹配的原行。

---

## 阶段二：拆解与建卡

1. **划分里程碑**：如 `M1-工程骨架`、`M2-领域内核`、`M3-业务接入`。
2. **只读计划**：运行 `scripts/adflow-verify --scaffold new-card --plan --track task --design-topic <主题> --title <标题> --card-version <批次> --branch <分支> --milestone <里程碑> [--todo <待办文本>] --json`。
3. **落盘**：`executable` 为 true 时核对后将 `--plan` 换成 `--apply PLAN_ID`，以 `applied` 核实；为 false 时处理 `missing` 与 `blocked_by` 后重新计划。不手抄模板、不手写登记。
4. **补全内容**：`tasks[]` 描述可独立验收的 `capability`（纯函数、数据契约、API 路由等），不写死源码路径；`depends_on` 只列必须等待上游交付的任务；`implements` 写规则编号，不抄规则正文，设计没有编号时写小节标题；`not_doing` 写不做什么；共用接口、原型与用户决定写入 `shared`、`prototype`、`decisions`，没有则删去；补齐 `acceptance.checks` 的 `true_if` 和可选的 `false_if`，每个规则编号至少一项。

---

## 阶段三：推导可开工任务

用 `scripts/adflow-verify --ready` 列出候选，或按同一规则核对：旧 `depends_on` 须全 completed，新增 requires 按[调度规则](../templates/docs/devel-README.md.tpl)逐步判断，已满足条件的步骤可以先做。归档的前置卡由批次总账 `docs/archive/<version>/index.json`（旧布局为现行总账）只读定位，核对文件、卡号与状态，不重新验收或回写。前置卡已取消时先调整依赖。

---

## 阶段四：执行与验收

1. **领取与核对**：以 `--card Txx --claim NAME` 领取，并行开发每卡使用独立 git worktree；先核对能力是否已存在，已存在时记录证据并跳过编码，仍须验收。
2. **实现**：优先实现数据结构与业务规则内核，避免过早耦合数据库与网络框架。旧卡仍有 `precheck` 或 `callback` 时，按卡上内容在授权范围内执行。
3. **逐项验收**：运行测试，对照 `true_if` / `false_if` 填写 `evidence` 与 `result`，如实更新 `tasks[].done`。记录流水号 `run_id`，随即以 `--checkpoint FILE` 的同值 `evidence_run_id` 绑定当前实现并直接取得回执。之后有变化须重测并使用新流水号。
4. **人工确认**：转交回执（多卡批次可用 `--card T01,T02 --receipt`）并请求确认。用户明确同意后，把原话写入 `acceptance.user_quote`，填写 `signoff` 与 `signoff_run_id`。测试输出不能代替确认，也不得编造。
5. **完成**：按[批次验收](../templates/docs/devel-README.md.tpl)先本地提交并取证，核对 `sync.commit`（提交树须与实测快照一致），再运行 `--to completed --sync`（内置目标预检并直接返回回执；也可先单独 `--record` 预检），提交卡片与总账。
6. **合入**：完成后仅将验收通过的范围合入本地主干，检查方式与 squash、rebase 的处理同[变更 SOP 阶段四](02-change-sop.md#阶段四在本卡分支收口再合入)。

浅克隆下提交历史可能不可见，会报 `COMMIT_SHALLOW_UNVERIFIED`（Exit 6）。先 `git fetch --unshallow` 或取回该提交后重跑，不得改填更近的提交。修复只针对具体发现，最多 3 轮；同一阻断连续两次或需要新的授权、事实时停止并汇报。

---

## 阶段五：阶段归档

本阶段任务全部 `completed`（不再推进的已由用户取消）后，跑通集成测试与构建，运行 `scripts/adflow-verify --release <版本号>` 取得 Exit 0，再按[归档 SOP](07-release-archive-sop.md)封箱、定稿 CHANGELOG 并在复核通过的提交上打 Tag。
