# 03 - 任务研发流操作规程 (Task SOP)

本 SOP 规范新阶段立项（Phase）、里程碑（Milestone）拆解、DAG 依赖拓扑管理及能力交付的生命周期。

---

## 阶段一：阶段立项与基线对齐 (Phase Planning)

1. **Grill-me 对抗性讨论**。用户提出按 T 卡推进后，按[任务卡提示词](../templates/docs/task/README.md.tpl#grill-me)与用户至少讨论一轮，再定稿设计并运行 A6 建卡计划。目标项目从任务目录 README 读取同一段提示词。
2. **需求与设计先行**：
   - 在 `docs/devel/design/` 撰写或修订现行设计方案，确立当前已批准的业务领域规则；未实现能力由下一阶段的 T 卡明确记录，实际交付以代码和验收证据为准；
   - 确保每个核心业务小节标注了概念主题 `<!-- @topic: TopicName -->`；
3. **待办清空**：
   - 若功能方向曾登记在 `todo/future.md` 或 `now.md`，建卡并完成总账登记后再移出唯一匹配的原行。

---

## 阶段二：任务卡拆解与 DAG 依赖 (Task Decomposition & DAG)

1. **里程碑划分**：
   - 确立阶段目标，划分有序里程碑（如 `M1-工程骨架`、`M2-领域内核`、`M3-业务接入`）；
2. **建卡只读计划（强制）**：
   - 将讨论结论用于任务拆解、前置依赖与验收契约，再生成建卡计划；
   - 运行 `scripts/adflow-verify --scaffold new-card --plan --track task --design-topic <主题> --title <标题> --card-version <批次> --branch <分支> --milestone <里程碑> [--todo <待办文本>] --json`；计划只读，给出卡号与取号依据、模板、设计挂接、总账/主题/待办差异与缺失输入；
   - `executable` 必须为 true；为 false 时先补齐 `missing` 输入再重跑，不得跳过计划直接建卡。
3. **按计划实例化并补全**：
   - A6 建卡计划通常要求 `executable=true` 且 Exit 0；唯一例外是计划仍可执行、返回 Exit 6、所有 WARN 都是 `HOTFIX_OPEN`（可涉及多张卡），且无 ERROR 或其他既有阻断项（含卡号冲突）。核对设计、原行和摘要后，保留原输入、用同一个 `PLAN_ID` 将 `--plan` 换成 `--apply PLAN_ID`，按 `writes` 创建 `docs/devel/task/Txx.json` 并在 `docs/devel/task/index.json` 注册（含 `branch`、`milestones` 与 `topics`），按 `todo` 删除待办行；例外下不把 Exit 6 改成 Exit 0，执行后以 `applied` 和实际写入核实结果。其他告警或错误不放行，且该例外只适用于登记新卡，不扩大到领取、状态同步、合入、关闭、归档或发布；禁止手抄模板或手写登记；
   - 补全 `precheck`（能力完成预检命令）与 `callback`（`before / after` 脚本钩子）；
   - **聚焦能力交付**：在 `tasks[]` 中拆解具体的 `capability`（如纯函数、数据结构契约、API 路由），严禁在任务卡中写死具体的代码物理文件路径；
   - **声明拓扑依赖**：显式填写 `depends_on: ["T01", ...]`。

---

## 阶段三：拓扑驱动自动化开工推导 (DAG Scheduling)

AI Agent 或开发者无需人工猜测下一步该干什么，通过 `task/index.json` 执行标准开工算法：

1. **查找待开发任务**：筛选 `tasks` 中 `status == 'pending'` 的卡片；
2. **检查前置依赖**：检查该任务 `depends_on` 列表中的所有前置卡是否均已是 `'completed'`；归档前置卡由归档批次总账 `docs/archive/<version>/index.json`（旧布局为现行总账）的 `file` 只读定位，核对文件存在、卡号及状态一致，不按当前业务规则重验或回写归档卡；
3. **推导可开工清单**：所有依赖已满足的任务即为**当前就绪可开工任务**，推荐开工。

---

## 阶段四：预检、回调执行与完成定义验收 (Execution & DoD)

1. **开工与预检 (Precheck)**：
   - 将卡片及 `task/index.json` 状态改为 `"in_progress"`；
   - 执行 `precheck.command`，检测该任务是否已在代码库中实现（若已完成则置 `is_completed: true`，跳过重复编码直接进入 DoD 验收）；
2. **前置回调 (`callback.before`)**：
   - 按序执行声明的准备命令（如切换分支、拉取最新基线、环境预加载）；
3. **纯函数与分层交付**：
   - 优先实现纯数据结构与业务规则内核，避免过早引入数据库与网络框架耦合；
4. **后置回调 (`callback.after`)**：
   - 按序执行声明的收尾命令（如代码格式化、质量静态检查、构建扫描）；
5. **验收完成定义 (DoD)**：
   - 执行自动化测试套件与纯度检测；
   - 比对 `acceptance.checks` 中的 `true_if / false_if`，收集 `evidence` 并置 `result: true`；
   - 记录无害流水号 `run_id`，随即以 `--card Txx --checkpoint FILE` 的同值 `evidence_run_id` 绑定当次实现快照与验收项。`--to completed --sync` 要求绑定为 match。实现、条件或证据变化后须重测并记录新流水号。本卡已替换的旧号不可复用。
   - 所有检查项全绿后保持当前状态，准备目标状态预检；不得以结构检查替代实测或人工验收。
6. **人机对齐与代签**：
   - 运行 `scripts/adflow-verify --card Txx --receipt`，以节点回执呈报验收事实，在「需要你」中请求人工确认；
   - 人类在会话中明确确认后，AI 摘录原话填入 `acceptance.user_quote`，`signoff` 填 `用户名 (AI代签)`，并把本轮确认对应的流水号写入 `acceptance.signoff_run_id`；换绑新流水后须重新确认并更新，原话可相同；不得以测试输出代替确认，也不能为通过校验伪造原话；
   - 缺少确认时 `completed` 预检报 `TASK_SIGNOFF_MISSING`，仍有 `tasks[].done` 未完成时报 `TASKS_NOT_ALL_DONE`（均为 ADVISORY，旧卡不追溯阻断）。
7. **运行收口硬门禁（置 `completed` 前，硬阻断）**：
   - 先提交已实测的实现，将该提交号写入 `sync.commit`（不用 HEAD、分支或标签；提交树须与实测快照一致，否则提示 `COMMIT_EVIDENCE_GAP` 且同步拒绝），执行 `scripts/adflow-verify --card Txx --to completed --record`，在内存检查 `completed` 的前提（流水号、结果字段、提交祖先、前置卡闭环等），仅回写本卡真实 `gate`；
   - 浅克隆下提交历史可能不可见：祖先检查报 `COMMIT_SHALLOW_UNVERIFIED`（`WARN`，Exit 6）。先 `git fetch --unshallow` 或取回该提交后重跑，不得改为填写更近的提交或伪造证据；完整历史下对象缺失或非祖先仍是 Exit 4；
   - `--record` 仅忽略本次实际回写卡的旧 `gate.exit_code` 回执，按当前真实结构及全局问题重评；未选卡的旧回执仍参与检查，普通只读校验仍核对旧回执；
   - **Exit 4 严禁置 `completed`**。既有 Exit 6 按事实补证，正式收口仍须 Exit 0；新增 `ADVISORY` 只汇报、不增加硬门槛；
   - Exit 0 后同步卡片与 `task/index.json` 状态为 `completed`，再运行 `scripts/adflow-verify --card Txx --receipt` 复核，并以固定格式的节点回执（见目标项目 `AGENTS.md` 二.3）向人类汇报；
   - 根据具体发现局部修复并重验，最多 3 轮；相同阻断连续两次或需要新授权/事实时停止相关操作并汇报。

---

## 阶段五：阶段封箱归档 (Phase Archiving)

当当前 Phase 所有里程碑任务均已 `"completed"`：
1. 跑通全量集成测试与构建，运行 `scripts/adflow-verify --release <版本号>` 取得 Exit 0；
2. 执行 [references/07-release-archive-sop.md](07-release-archive-sop.md)，将当前阶段任务卡全量封箱移入 `docs/archive/<版本号>/task/` 并定稿 CHANGELOG，复核校验 Exit 0 后提交，在该提交上打出阶段版本 Git Tag（顺序见发版与归档门禁）。
