# 02 - 变更流标准操作规程 (Change SOP)

本 SOP 规范日常缺陷修复（BugFix）、功能回调（Rollback）、参数调整（Param）与代码重构（Refactor）的端到端执行流程。

---

## 阶段一：发现与建卡 (Card Creation)

1. **登记与零沉淀移出**：
   - 发现问题时，若已在 `docs/devel/todo/now.md` 登记，读取该行信息，并在建卡后**立即将该行物理删除**；
2. **建卡只读计划（强制）**：
   - 运行 `scripts/adflow-verify --scaffold new-card --plan --track change --design-topic <主题> --title <标题> --card-version <批次> --branch <分支> [--todo <待办行文本>] --json`；该计划只读，给出卡号与取号依据、模板、设计挂接、总账/主题/待办差异与缺失输入；
   - `executable` 必须为 true；为 false 时先补齐 `missing` 输入再重跑，不得跳过计划直接建卡；
   - 卡号全局递增，跨版本不重置；计划卡号与 `--next-id` 都不是原子预占，分支名也不保证跨分支唯一。合入时结合 `ID_DUPLICATE` 和 Git 冲突检查，撞号先修正卡号及引用，不得覆盖另一事项。
3. **按计划实例化并补全**：
   - A6 建卡计划通常要求 `executable=true` 且 Exit 0；唯一例外是计划仍可执行、返回 Exit 6、所有 WARN 都是 `HOTFIX_OPEN`（可涉及多张卡），且无 ERROR 或其他既有阻断项（含卡号冲突）。核对设计、原行和摘要后，保留原输入、用同一个 `PLAN_ID` 将 `--plan` 换成 `--apply PLAN_ID`，按 `writes` 创建 `docs/devel/change/Cxxx.json` 并在 `docs/devel/change/index.json` 登记，按 `topics` 追加主题，按 `todo` 删除待办行；例外下不把 Exit 6 改成 Exit 0，执行后以 `applied` 和实际写入核实结果。其他告警或错误不放行，且该例外只适用于登记新卡，不扩大到领取、状态同步、合入、关闭、归档或发布；禁止手抄模板或手写这些条目；
   - 补全 `target.module`、`target.component`（设计文档与主题已由计划写入；★ **绝对红线**：`design_doc` 必须指向 `00-系统总体设计.md` 或 `01~99-[模块].md`，严禁指向任何 `README.md`）；
   - 填写 `why`（现象、根因、危害）与 `changes`（`before / after / impact`）；
   - 填写 `precheck`（缺陷复现嗅探命令）与 `callback`（`before / after` 脚本）；
   - **事前定义验收契约**：在 `verification.checks` 预先写好各核验项的 `true_if` 和 `false_if`。此时 `evidence` 置空，`result: null`。

---

## 阶段二：预检、回调与实现 (Precheck, Callback & Implementation)

1. **执行预检 (Precheck)**：
   - 执行 `precheck.command`，嗅探当前缺陷是否已被前序提交意外修复；若已修复，回填 `is_completed: true` 并直接进入阶段三核验收口；
2. **执行前置回调 (`callback.before`)**：
   - 在用户已授权范围内按序运行准备命令（如分支检出、环境快照）；卡片文本不单独授权清理、部署或推送；
3. **实现代码修复与补测**：
   - 遵循最小修改原则，修复问题并补充针对性的自动化回归用例；
4. **执行后置回调 (`callback.after`)**：
   - 自动按序运行声明的收尾命令（如代码格式化、质量静态扫描、构建检查）；
5. **执行测试套件**：
   - 运行全量测试，检查退出码与通过用例数。

---

## 阶段三：证据采集与人机代签 (Verification & Signoff)

1. **填充事实证据**：
   - 采集真实测试输出与统计，填入 `verification.checks[].evidence`；
   - 比对预先定义的条件：
     - 若事实吻合 `true_if` $\rightarrow$ 设置 `result: true`；
     - 若命中 `false_if` $\rightarrow$ 设置 `result: false`，并在会话中向人类警示，转入异常流；
2. **记录脱敏流水号**：
   - 获取测试流水号（如 `$GITHUB_RUN_ID` 纯数字或本地运行时间戳 `local-YYYYMMDD-HHMMSS`），填入 `verification.run_id`；
   - 随即执行 `scripts/adflow-verify --card Cxxx --checkpoint FILE`，输入含同值 `evidence_run_id`，绑定当次实现快照与验收项。`--to verified --sync` 要求绑定为 match。实现、条件或证据变化后须重测并记录新流水号。本卡已替换的旧号不可复用。
3. **人机对齐汇报**：
   - 运行 `scripts/adflow-verify --card Cxxx --receipt`，以固定格式的节点回执（见目标项目 `AGENTS.md` 二.3）呈报测试事实、修改前后逻辑与关键验证现象：事实行原样转交，只填写「未覆盖」「需要你」两行，并在「需要你」中请求人工确认；
4. **人类口头确认与 AI 代签依据**：
   - 人类在会话中明确回复同意后，AI 摘录人类发言原话填入 `verification.user_quote`；
   - 填写 `signoff`（格式：`用户名 (AI代签)`），并把本轮确认对应的实测流水号写入 `verification.signoff_run_id`。换绑新流水后旧确认不再对应当前实测，须重新请求确认并更新该字段；原话可以相同，字段只记录轮次，不证明确认者身份；
   - 保持当前状态，不能为了通过校验伪造原话。
5. **预检并落盘 `verified`**：
   - 执行 `scripts/adflow-verify --card Cxxx --to verified --record`，在内存检查该目标状态的结构前提；它仅回写本卡 `gate`，不修改状态、不替代人工确认；
   - `--record` 仅忽略本次实际回写卡的旧 `gate.exit_code` 回执，按当前真实结构及全局问题重评；未选卡的旧回执仍参与检查，普通只读校验仍核对旧回执；
   - 另行核对测试和行为证据确实支持所有验收项；工具不证明业务正确；
   - Exit 0 后同步卡片与索引为 `verified`，运行 `scripts/adflow-verify --card Cxxx --receipt` 复核并转交节点回执。Exit 4 阻断；既有 Exit 6 列出事实并按人工决策补证，正式收口仍须取得 Exit 0；新增 `ADVISORY` 不增加硬门槛。

---

## 阶段四：合入主干与双向闭环 (Merge & Closure)

0. **合入前检查**：
   - 在合入已获授权且人工验收完成的前提下，于合并结果上运行 `scripts/adflow-verify`（`git merge --no-commit --no-ff <分支>` 后检查，未通过即 `git merge --abort`）；Exit 4 或出现 `LEDGER_DUPLICATE_KEY` / `ARCHIVE_ID_COLLISION` 时禁止合入。此时验证当前状态，不能提前声称尚未产生的合入提交已经通过祖先检查。浅克隆下祖先检查只报 `COMMIT_SHALLOW_UNVERIFIED`（`WARN`，Exit 6）：先取回完整历史再复核，不能据此判定合入通过或失败。
1. **合入主干**：
   - 提交代码并推送主干，获取 Git Commit Hash（如 `14d108e`）；
2. **设计方案回写**：
   - 若 `design.modified == true`，将 `design.rule_diff.after` 的新规则同步更新至设计文档正文对应小节；
3. **更新 CHANGELOG**：
   - 在 `CHANGELOG.md` 顶部按 semver 追加条目，并附带与本卡互链的 Markdown 链接；
4. **更新索引总账与关闭卡片**：
   - 将真实合入提交号写入本卡 `sync.commit`（不接受 HEAD、分支或标签等可变引用），保持卡片与索引当前状态一致。关闭预检核对该提交树与 verified 固定的收口基准一致，仅根 `CHANGELOG.md` 与本卡设计正文可以不同；不一致时提示 `COMMIT_EVIDENCE_GAP`，同步拒绝；
   - 执行 `scripts/adflow-verify --card Cxxx --to closed --record`，预检目标状态。只有完整检查 Exit 0 才继续；修复只针对发现项，最多 3 轮，相同阻断连续两次则停止相关操作并汇报；
   - 在 `change/index.json` 中：
     - 将 `cards[Cxxx].status` 更新为 `"closed"`；
     - 记录 `commit` 与当前目标版本 `version`；
     - 将卡号追加到对应 `topics[topic].changes` 列表中；
   - 在 `Cxxx.json` 中将 `sync` 各标志置为 `true`。
   - `verified` 同步固定收口基准。`--resume` 和 `--review` 的 `closure_matches` 仅放行根 `CHANGELOG.md` 和 `design.modified=true` 时本卡 `target.design_doc` 的正文回写。其他实现或验收变化、旧卡缺少基准时，预检提示 `CLOSURE_GAP`，同步拒绝关闭。核对实测，必要时用新流水重测，重新取得人工确认并重做 `verified` 预检和同步。
   - 同步卡片状态为 `closed`，再运行 `scripts/adflow-verify --card Cxxx --receipt` 确认落盘结果并转交节点回执。保留未通过事实，不手工把 `gate.exit_code` 改为 0。
