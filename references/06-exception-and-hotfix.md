# 06 - 异常流与紧急通道 (Exception & Hotfix)

本规约补齐 QTVictory 实战中暴露的系统性漏洞：**核验驳回回流机制**、**Hotfix 紧急通道**以及**多 Agent 并行编号冲突处理**。必要规则已内嵌目标项目的 `AGENTS.md` 与变更目录 README，日常无需访问技能源目录。

---

## 一、核验驳回回流机制 (Rejection Recovery SOP)

当实测未达预期、测试用例红、或人类在会话中明确判定“驳回/不予合入”时，严格执行以下回流流程，杜绝“驳回后流程失控”：

```
人类判定驳回 ──► 卡片 status 改为 "rejected"
                     └─► rejections[] 追加驳回事实与原因，清空旧 user_quote / signoff / sync.commit
                          └─► 同卡返工修复 (不占新号，保留历史教训)
                               └─► 重新跑测试并进入第二轮 verification
```

1. **同卡返工原则**：
   - 核验驳回**不新建卡号**，继续在原卡上返工，保证变更历史的连贯性；
   - 绝不重新把事项丢回 `todo/now.md`（避免打破零沉淀纪律）。
2. **记录驳回审计事实**：
   在 `Cxxx.json` 的 `rejections` 数组中追加一条审计记录：
   ```json
   "rejections": [
     {
       "date": "YYYY-MM-DD",
       "reason": "8788 测试实例仍返回空数组，日K未正常加载",
       "action": "检查适配器返回字段并修复 sqlite 绑定，重新测试"
     }
   ]
   ```
   同时清空 `verification.user_quote`、`signoff` 与 `sync.commit`：驳回即作废此前的确认与交付提交，旧值只留在 Git 历史中，返工提交后重新填写。驳回卡仍保留确认原话时，校验器报 `SIGNOFF_STALE`（ADVISORY）；`--record` 会在 `gate.signed_quote` / `gate.signed_rejection_count` 记下所依据的原话与当时的驳回次数，返工后仍沿用该原话时同样报 `SIGNOFF_STALE`，并保留旧记录直至写入新的确认原话。
3. **修复后重验**：
   - 修复完成后，重新收集 `evidence`，更新 `checks[].result`；卡片与索引保持一致；
   - 用新流水重测并以 `--checkpoint` 绑定；以节点回执再次呈报，取得新的确认原话写入 `user_quote` / `signoff`，并把本轮流水号写入 `signoff_run_id`；
   - 直接以 `--to verified --record` 与 `--to verified --sync` 由 `rejected` 转为 `verified`，无需先改回进行中。手改状态会漏掉返工后的核验，报 `SEAL_BROKEN`。

---

## 二、Hotfix 紧急通道规则 (Emergency Fast-Track)

针对 S1/P0 级线上严重故障（如交易滑点击穿、资金数据错乱、生产阻塞）：

1. **先修后补原则**：
   - 在明确授权的抢修范围内，可先修改代码解除生产险情；推送、部署等外部动作需有对应授权。尽量减少故障持续损失，同时保护数据、真实证据和人工验收；不因紧急性自行扩权；
2. **显式标记 Hotfix**：
   - 事后补卡时设置 `"is_hotfix": true` 并保留该标志。
   - 本卡自己的 `HOTFIX_OPEN` 不阻断 `--claim`、`--checkpoint` 或 `--unclaim`。告警仍返回 Exit 6，用 `updated` 核实本卡写入。照常绑定实测并取得人工确认。
   - 多张 Hotfix 同时未闭环时逐张补票：命令针对某张 Hotfix 卡时，其他未闭环 Hotfix 在本次运行报 `HOTFIX_PARALLEL`（ADVISORY），不阻断本卡的领取、预检、同步与关闭；执行者、实测、人工确认、其他错误与发布门禁照常。普通复核始终报 `HOTFIX_OPEN`，建卡不受影响。
   - 对其他卡的影响按期限判断：建卡当日与次日视为补票期，其他卡照常领取和收口；逾期后，或 `created` 缺失、无法解析时，其他卡不能领取或同步，直到补票完成。
3. **合规豁免与补票期限**：
   - `is_hotfix: true` 表示先修后补，允许 Commit 产生时间早于卡片创建时间，不免除核验与人工确认；
   - **底线要求**：在故障恢复后 24 小时内，必须全量补齐 C 卡、双向回写设计基线并登记 CHANGELOG，完成闭环。

---

## 三、多 Agent / 多分支并行编号冲突处理 (Parallel Collision Handling)

当多个 Agent 或开发者同时在不同分支处理不同卡片时：

1. **编号与分支标识 (Card & Branch Identity)**：
   - 创建分支时显式以卡号命名（如 `fix/C027-market-cache`）；分支名只标识上下文，不提供全局唯一性；
   - 创建卡片时以 `scripts/adflow-verify --next-id change|task` 取号；它覆盖现行总账、全部归档批次，以及本机其他工作树与本地/远端跟踪分支，但看不到他人尚未推送的分支，仍不是原子预占；
   - 合入主干前先校验合并结果，做法见[变更 SOP 阶段四](02-change-sop.md#阶段四在本卡分支收口再合入)；rebase 流程在 rebase 并重新关联提交后的分支上做同一检查。撞号先修正卡号及所有引用，不得覆盖另一事项的卡片；
   - 撞号不一定产生 Git 冲突：主干已把某张卡归档进批次总账、另一分支又新建同号活跃卡时，两份文件路径不同、合并可能完全干净，只有校验器报 `ID_DUPLICATE`。反之，冲突处理若保留了同一卡号的两份登记，JSON 只认最后一条，校验器报 `LEDGER_DUPLICATE_KEY`（Exit 4）；
2. **基线落地队列 (Land Queue)**：
   - 实现可以完全并行，每卡使用独立 git worktree：按[研发目录](../templates/docs/devel-README.md.tpl)逐卡固定实测提交，汇合后验证实际组合；
   - 设计方案回写与合入主干串行进行；
   - 后合入的分支若遇到对应设计小节被修改，先 Rebase 主干，解决设计文本冲突后再更新 `change/index.json`。

---

## 四、归档批次账实不符修复 (Archive Ledger Remediation)

**触发场景**：项目升级治理规范后，`scripts/adflow-verify` 将历史归档区中的非终态卡（`draft/pending/in_progress/verified/rejected`）暴露为 `ARCHIVE_NON_TERMINAL`（Exit 4）。典型成因是早期发布时未执行归档前置检查，卡片以未收口状态被冻结进归档区（卡片与总账一致，但与"该版本已发版"的事实矛盾）。这些发现是预期暴露，不是升级引入的新故障。

**处置原则**：升级与校验器只负责暴露问题，**改写任何归档卡状态都必须由人工治理口径驱动，AI 不得代办**。归档卡不被校验器重验 `gate` 与证据字段，补收的合法性完全来自人工口径记录——豁免标注与勘误登记是仅有的审计线索，缺一不可。

**六步流程**：

1. **升级并盘点**：在目标项目调用 `$ad-flow --upgrade` 同步新版校验器与红线；运行 `scripts/adflow-verify --json` 列出全部 `ARCHIVE_NON_TERMINAL` 发现，逐卡对照 Git Tag、CHANGELOG、git 历史与运行事实，核实该卡工作是否已随版本实际交付；
2. **人工定口径**（每张卡三选一，由人类决策）：

   | 口径 | 适用 | 操作 |
   |---|---|---|
   | A · 补收 | 已随版本实际交付且事实可佐证 | 状态改 `closed`（C 卡）/ `completed`（T 卡）；卡内追加豁免标注，如 `"closure": {"date": "YYYY-MM-DD", "basis": "人工治理决策：<版本> 历史补收，佐证为 tag/CHANGELOG/运行事实", "ref": "<勘误记录或治理卡号>"}`；**严禁伪造** `user_quote`/`signoff`/`gate`/`sync.commit`，缺失即留空、由豁免标注说明 |
   | B · 回迁 | 未完成且事项仍有效 | 卡片移回 `docs/devel/{change,task}/`，总账 `file` 指回活跃路径，按正常双轨流程推进至终态（自然过门禁、留真实 `gate`）；旧格式 `run_id` 等字段到达终态前按现行契约补齐 |
   | C · 废弃 | 未完成且事项已无意义 | 人工判定后置 `closed`，`closure.basis` 注明"人工废弃"及理由 |

3. **修正派生矛盾**：总账状态字段与卡片同步（避免 `INDEX_STATUS_DRIFT`）；里程碑状态与成员卡对齐（如 M1 标记 completed 而成员 T 卡未完成的矛盾）；topics 登记核对；
4. **勘误登记**：在 `docs/archive/<version>/` 建勘误记录（如 `ERRATUM.md`）并登记归档 README 批次清单：事故描述、涉及卡号清单、处置口径与日期、审计声明（该版本验收以 tag、CHANGELOG 与运行事实为准，卡片状态系人工口径修复，非当时真实收口）；
5. **（推荐）治理修复建卡跟踪**：本次修复本身按正常变更流建一张 C 卡走完 `verified`→`closed`，人工定口径的会话原话即合规 `user_quote`；无合适设计挂接时遵循"文档先行"先补治理小节；
6. **复核收口**：`scripts/adflow-verify` 恢复 Exit 0、`--mode init` 通过；CHANGELOG 记录本次治理修复。
