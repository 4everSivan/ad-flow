# 02 - 变更流标准操作规程 (Change SOP)

适用于缺陷修复（BugFix）、功能回调（Rollback）、参数调整（Param）与代码重构（Refactor）。在 `--batch` 中用 `fields.type` 指明变更原因，非 `BugFix` 省略缺陷专用字段。增强须说明规则前后差异，未改规则时写明原因，涉及改规则时同时设 `fields.rule_change`。本文给出顺序和每一步的判断依据；字段含义与状态定义见[变更卡池](../templates/docs/change/README.md.tpl)，建卡、绑定实测、同步、取消与重新关联提交的写入规则见[写入与交接](../templates/docs/README.md.tpl#5-写入与交接)。

---

## 阶段一：选择流程并建卡

1. **选择流程**：先核实问题。改变规则、重构有取舍时按[讨论入口](../templates/docs/task/README.md.tpl#grill-me)完成讨论，按设计中心说明用批量输入标记。共同目的、可同验同退且风险一致的小改动可合并，仍逐项说明。

   | 情形 | 流程 |
   |---|---|
   | 不改设计规则、非故障抢修、一项实测即可验收 | [轻量卡](../templates/docs/change/README.md.tpl#轻量卡)：加 `--light`，不填设计主题，实测后直接 `closed`；用户要求先看或超过 100 行时，确认后再关闭 |
   | 其他修复、调整与重构 | 标准 C 卡，以下各阶段 |
   | S1/P0 故障抢修 | 先修后补的标准 C 卡，见 [Hotfix](06-exception-and-hotfix.md#二hotfix-紧急通道规则-emergency-fast-track) |

2. **只读计划**：运行 `scripts/adflow-verify --scaffold new-card --plan --track change --design-topic <主题> --title <标题> --card-version <批次> --branch <分支> [--todo <待办行文本>] --json`。
3. **落盘**：`executable` 为 true 时核对卡号、设计、目标文件与待办原文，保留原输入，将 `--plan` 换成 `--apply PLAN_ID`，以 `applied` 核实；为 false 时处理 `missing` 与 `blocked_by` 后重新计划。不手抄模板、不手写登记，待办行由工具在登记成功后移出。
4. **补全内容**：
   - `target.module`；设计文档、主题与设计版本已由计划写入，先提交涉及的设计再建卡；设计只能指向 `00-系统总体设计.md` 或 `01~99-[模块].md`，不能指向 README；
   - `why`（为什么改）、`changes`（前后差异与影响）与 `not_doing`（不做什么）；
   - 缺陷另填 `symptom`（现象与来源）、`reproduce`（复现步骤、实际与期望结果）、`root_cause`（根因与确认方式）和 `regression_test`；其他类型删去这四项；
   - `implements`（规则编号）与 `related`（相关卡），没有则删去；
   - `verification.checks` 各项的 `true_if` 与可选 `false_if`。先定义通过与失败的条件，再动手实现；此时 `evidence` 为空，`result` 为 `null`。

---

## 阶段二：重现与实现

1. **重现**：按 `reproduce` 确认问题仍存在。已被前序提交修复时记录证据，跳过编码，直接核验。卡片文本不单独授权清理、部署或推送。
2. **修复与补测**：遵循最小修改原则，补充针对性的自动化回归用例。
3. **测试**：运行全量测试，记录退出码与通过用例数。

旧卡仍有 `precheck` 或 `callback` 时，按卡上内容在授权范围内执行。

---

## 阶段三：取证与人工确认

1. **逐项取证**：把真实输出填入 `checks[].evidence`，对照事先写好的条件给出 `result`。命中 `false_if` 时如实记为 `false`：能修的先修；现在无法满足、需用户决定是否接受的项（如缺少目标设备）写明 `gap`，规则见[实测与确认](../templates/docs/README.md.tpl#实测与确认)；用户不接受则转入异常流。
2. **绑定实测**：记录脱敏流水号 `run_id`（CI 纯数字编号或 `local-YYYYMMDD-HHMMSS`），随即以 `--checkpoint FILE` 的同值 `evidence_run_id` 绑定当前实现并直接取得回执。之后实现、条件或证据有变化，须重测并使用新流水号。
3. **呈报**：将 `--checkpoint` 返回的回执（或单独运行 `scripts/adflow-verify --card Cxxx --receipt`）原样转交事实行，只填「未覆盖」「需要你」，并请求确认。
4. **记录确认**：用户明确同意后，把原话写入 `user_quote`，不要求字数或措辞；填写 `signoff`（`用户名 (AI代签)`）与本轮对应的 `signoff_run_id`。没有确认就保持当前状态，不得编造。一次确认可覆盖多张卡：请求时列明卡号与各卡的已知缺口，再把同一原话记入所列各卡。
5. **同步 `verified`**：运行 `--to verified --sync`（内置目标预检，Exit 0 且无缺口时原子写入 `gate`、状态并返回回执；也可先单独 `--record` 预检）。工具只核对结构与绑定关系，不证明业务正确。

---

## 阶段四：在本卡分支收口，再合入

主干随时可能前进，合入后再关闭会使收口基准失配。因此先关闭、后合入，与 T 卡一致。

1. **回写与提交**：`design.modified` 为 true 时把 `rule_diff.after` 写入设计正文对应小节；在 `CHANGELOG.md` 的 `[Unreleased]` 追加与本卡互链的条目；如实更新 `sync.design_pinned`。提交后将提交号写入 `sync.commit`。
2. **同步 `closed`**：先用 `--resume` 核对 `closure_matches=true`，再运行 `--to closed --sync`（内置关闭预检并直接返回回执），提交卡片与总账。提交树与收口基准不一致时提示 `COMMIT_EVIDENCE_GAP`，同步拒绝。
3. **合入前检查**：合入前重取回执，「收口后改动」列出的文件不在本卡验收范围，须另行验收。人工验收即授权本地合入，在主干上执行 `git merge --no-commit --no-ff <分支>`，运行 `scripts/adflow-verify`。Exit 0 时提交合并，否则 `git merge --abort` 并修复。浅克隆会报 `COMMIT_SHALLOW_UNVERIFIED`，先取回完整历史再判断。
4. **合入后**：

   | 合入方式 | 处理 |
   |---|---|
   | 普通合并、快进 | 复核 Exit 0 即可 |
   | squash、rebase（含平台按钮） | 复核会报 `COMMIT_NOT_ANCESTOR` 并给出候选提交，用 `--card Cxxx --relink COMMIT` 逐卡重新关联后再复核；关联完成前保留原分支，供工具核对 |

修复只针对具体发现，最多 3 轮；同一阻断连续两次则停止相关操作并汇报。不手工把 `gate.exit_code` 改为 0，不手改状态。

---

## 不再推进

用户决定放弃时，运行 `--card Cxxx --cancel 理由 --confirm-quote "原话"`。卡号、理由与原话保留，不影响发布与归档。
