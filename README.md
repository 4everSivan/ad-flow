# ad-flow

面向 AI Agent 与开发者的文档驱动开发治理技能包：在目标项目中落地现行设计基线、双轨卡片（变更卡 / 任务卡）、JSON 路由总账与纯标准库校验器 `scripts/adflow-verify`。

当前治理规范版本：[**1.12.0**](https://github.com/4everSivan/ad-flow/releases/tag/v1.12.0) · [更新日志](CHANGELOG.md)

**使用方式**：首次在目标项目调用一次完成初始化；日常直接用自然语言提需求；需要同步新版规范时再调用升级。安装进项目的规则、模板和校验器都是独立文件，不会随本仓库后台变动。

导航：[核心原则](#核心原则) · [快速开始](#快速开始) · [双轨流转](#双轨流转与架构) · [安装产物](#安装产物) · [校验器命令参考](#校验器命令参考) · [维护与发版](#技能仓库与维护发版)

---

## 核心原则

用结构化文档 + 确定性校验器约束“先查基线、再建卡施工、用证据收口”：

1. **一份现行设计基线**：`docs/devel/design/` 只保留已批准的现行规则，通过 `<!-- @topic: TopicName -->` 与卡片互认。
2. **双轨卡片与分层总账**：缺陷与微调走变更卡（`Cxxx`），阶段特性与改造走任务卡（`Txx`）。现行 `index.json` 只记活跃卡；发版时整批移入 `docs/archive/<version>/` 并冻结批次总账，设计文档零改动、不断链。
3. **待办用完即删**：零散事项暂存于 `docs/devel/todo/now.md` 和 `future.md`，建卡即删，避免过期堆积。
4. **产物与运行态隔离**：编译产物（`local/dist/`、`local/build/`）和运行数据（`local/data/`、`local/logs/`、`local/deploy_report.md`）统一留在 `local/`，Agent 不得擅自删除 `local/`。
5. **确定性门禁与边界**：校验器负责结构、路由、依赖、提交祖先和归档终态检查（浅克隆历史不可比对时降为存疑提示，取回完整历史后重验），并支持按卡恢复、差异审查与同工作树协同写入；业务正确性、人工验收、合并与推送仍由人类把关。

---

## 快速开始

### 1. 首次初始化

校验器依赖 **Python 3.7+**（纯标准库，零外部依赖）。在目标项目对话中发送：

```text
$ad-flow
```

可附带项目路径和代码规范（支持 `python`、`go`、`javascript`、`typescript`、`java`、`shell`、`cpp`、`rust` 等语言及前端领域 `frontend`，默认按项目现状建议并写入 `docs/standards/coding.json`），例如：

```text
$ad-flow，代码规范选择 Python 和 Go，沿用项目已有格式化配置。
```

* 存量项目会先列出要新增、合并的文件并请求授权（附带 `--yes` 或已有授权则直接复用）；授权仅覆盖初始化，不授权部署、合入、推送或代签验收。
* 原有文档留在原处，只复制一份快照到 `/_adflow_backup/`（自动确保 `.gitignore` 忽略），绝不覆盖已有快照。同名文件合并并保留原内容；检测到从 `docs/` 发布的文档站点时会先提醒。
* 使用 GitHub Actions 的项目可选装 [CI 检查](templates/ci/adflow.yml)：有违规即失败，待研判提醒只给警告。不装时，校验只在 Agent 主动运行时发生。

![ad-flow 第一次初始化的八格漫画，鲸鱼娘盘点资产、备份旧文档、安装治理规范并运行校验](docs/assets/ad-flow-initialization-comic.png)

初始化按 [workflow.yaml](workflow.yaml) 的 8 步完成：资产勘察与版本路由 → 确认存量授权 → 复制快照 → 安装 `AGENTS.md`（保留项目自定义规则）→ 安装 10 个目录 README → 安装索引、模板、`coding.json` 与校验器（24 个治理文件 + 12 个校验器文件）→ 重构现行设计基线 → 运行 `--mode init` 与普通复核并汇报。

### 2. 日常使用

初始化完成后**无需再调用 `$ad-flow`**，直接用自然语言提需求即可，例如：

- 「修复登录失败时缺少错误提示的问题」
- 「增加消息推送模块」（Agent 会先按任务 README 中的 `grill-me` 提示词至少讨论一轮，再生成建卡计划）
- 「把登录页的错字改掉」（不改设计规则的小改动走轻量卡，实测后直接关闭；超过 100 行，或你说了要先看，才等你确认）
- 「继续 T05」「审查本分支相对 main 的变更」「哪些工作可以并行」「T03 不做了」

Agent 先查现状，说明 L0–L3 讨论级别。新能力和规则变化至少讨论一轮。同目的且可一起验收、回退的小改可合并建卡。低风险串行工作可复用当前分支，高风险或并行写入使用独立分支。执行授权允许按卡本地提交，验收通过允许将该范围合入本地主干。用户明确限制优先，推送和发布仍需另行授权。

[讨论与七种子类型](templates/docs/design/README.md.tpl#讨论与建卡输入) · [调度与交接](templates/docs/devel-README.md.tpl#调度与交接) · [批次验收](templates/docs/devel-README.md.tpl#批次验收)

具体流程见 [变更 SOP](references/02-change-sop.md)、[任务 SOP](references/03-task-sop.md) 与 [写入与交接协议](templates/docs/README.md.tpl#5-写入与交接)。

### 3. 按需升级

在已有项目中执行 `$ad-flow --upgrade` 同步新版规范（只刷新受管模板与校验器，保留设计正文、卡片、待办、索引登记、`coding.json` 与自定义规则）：

| 目标项目当前状态 | 执行行为 |
|---|---|
| 无 ad-flow 标签且无版本记录 | 勘察资产后进入首次初始化 |
| 低于 1.12.0，或已有无版本号的旧标签 | 备份快照后升级受管规范与校验器（U1–U6） |
| 等于 1.12.0 | 先只读核对完整性；带 `--upgrade` 或 `--force` 时才刷新受管规范 |
| 高于 1.12.0 | 拒绝降级（即使带 `--force`） |
| 版本来源冲突或格式无效 | 报错停止，不做写入 |

安装新版校验器后，普通复核每 24 小时查询一次 GitHub 稳定版，同一用户的项目共用缓存。超时或限流也冷却 24 小时，检查结果不改变门禁退出码。离线环境可设 `ADFLOW_NO_UPDATE_CHECK=1`。Agent 可用 `--check-update --json` 查询，必要时加 `--force` 重试。返回 `error` 表示本次未能确认最新版本。

看到 `UPDATE_AVAILABLE` 后，Agent 先说明版本与发布链接。用户确认后，Agent 用 `--upgrade VERSION --confirm-quote "原话" --json` 拉取官方新旧版本，在临时目录核对并合并受管文件。遇到本地校验器补丁、文档冲突或旧布局时保留原件并报告。写入操作沿用 POSIX 工作树锁，文档合并需要 Git。只更新当前项目，保留回滚快照。复核看 `applied` 与各检查的退出码，已有卡片问题单独处理。v1.4.0 起没有内置升级命令的旧项目，由技能包自带的同一命令升级；更早的版本或旧布局由技能执行保留式升级。

需要清理时，`--clean` 仅处理可确认归属的闲置缓存。只有用户点名备份或运行目录后才可运行 `--clean --target backup --plan --json` 或对应的 `local` 预览。展示清单、文件数、字节数和摘要后，取得本轮明确确认，再以相同目标执行 `--apply PLAN_ID --confirm-quote "原话"`。清单变化须重新确认，删除无法撤回。

> 归档区若存在历史非终态卡，升级只报告 `ARCHIVE_NON_TERMINAL`（Exit 4）不自动改写，需按 [异常流与账实修复](references/06-exception-and-hotfix.md#四归档批次账实不符修复-archive-ledger-remediation) 由人工定口径处置。

---

## 双轨流转与架构

![ad-flow 从需求到归档的八格漫画，鲸鱼娘协助开发者建卡、修复、测试并归档](docs/assets/ad-flow-workflow-comic.png)

```mermaid
flowchart TD
    subgraph BaselineLayer["现行基线层"]
        D["docs/devel/design/*.md\n（@topic 锚点）"]
    end
    subgraph HubLayer["路由总账层"]
        THub["task/index.json\nMilestone 与 DAG 依赖"]
        CHub["change/index.json\nTopic 与卡片路由"]
        TopHub["docs/index.json & devel/index.json"]
    end
    subgraph ItemLayer["卡片执行层"]
        TCards["T01.json ...（任务卡）"]
        CCards["C001.json ...（变更卡）"]
    end
    D <-->|"@topic 挂接"| HubLayer
    HubLayer <-->|"状态路由与归档"| ItemLayer
    ItemLayer -->|"target.design_doc / design_topic"| D
```

```text
[待办暂存]  缺陷/微调 -> todo/now.md   |   远期特性/技术债 -> todo/future.md（建卡即删）

[C 卡 · 变更修复流]
  明确需求/待办 -> --scaffold new-card --plan -> --apply PLAN_ID 写卡并删待办
    -> 补全 复现 / 根因 / 不做什么 / 验收条件 -> 复核校验
    -> 施工 + 测试 -> --checkpoint 绑定实测（直接返回回执） -> 收集证据与人工确认原话 -> --to verified --sync（内置预检并返回回执）
    -> 在本卡分支回写基线与 CHANGELOG -> 核对 closure_matches -> --to closed --sync（内置预检并返回回执）
    -> 验收即授权本地合入；squash / rebase 合入后用 --relink 关联主干上的提交

[C 卡 · 轻量流]  不改设计规则、非故障抢修、一项实测即可验收
  --scaffold new-card --light --plan -> --apply -> --claim -> 改动 + --checkpoint 实测绑定 -> --to closed --sync（直接返回回执）

[T 卡 · 阶段任务流]
  按需求分级讨论 -> 用户批准并提交设计基线 (@topic 与 @grill)
    -> --scaffold new-card --plan -> --apply PLAN_ID 写卡并删待办
    -> 按契约、实现、完成、集成条件选择可执行步骤（--ready / --board）
    -> 逐卡本地提交并绑定实测 -> 按实际组合联调与全量测试 -> 批次回执与逐卡确认
    -> --to completed --sync（内置预检并返回回执）
    -> 发版时 --release <ver> 预检 -> 移入 docs/archive/<ver>/ 并冻结批次总账

[不再推进]  用户决定后 --card ID --cancel 理由 --confirm-quote "原话"，保留卡号，不阻断发布
```

---

## 安装产物

目标项目会获得 **24 个治理文件 + 12 个校验器文件**（`local/` 与 `_adflow_backup/` 按需生成）：

```text
<目标项目根目录>/
├── AGENTS.md                         # [1/24] 项目规则，含 <!-- @ad-flow: initialized v1.12.0 -->
├── CHANGELOG.md                      # [2/24] 版本日志
├── .gitignore                        # 自动确保忽略 /_adflow_backup/
├── local/                            # 本地打包与运行隔离区（dist/build/data/logs/deploy_report.md）
├── docs/
│   ├── README.md & index.json        # [3-4/24] 文档中心总览与顶层路由（含 adflow_version）
│   ├── assets/README.md              # [5/24] 静态资源规范
│   ├── guide/                        # [6-8/24] README、index.json、01-本地部署指南.md
│   ├── standards/                    # [11-13/24] coding.json、change-template.json、task-template.json
│   ├── devel/
│   │   ├── README.md & index.json    # [9-10/24] 研发内场总览与路由
│   │   ├── design/README.md          # [14/24] 设计基线规范
│   │   ├── change/                   # [15-16/24] README、index.json
│   │   ├── task/                     # [17-18/24] README（含 grill-me）、index.json
│   │   ├── todo/                     # [19-21/24] README、now.md、future.md
│   │   └── env/                      # [22-23/24] README、01-环境缓存与依赖清理指南.md
│   └── archive/README.md             # [24/24] 历史归档规范与批次修复流程
└── scripts/                          # 校验器（不计入 24 个治理文件）
    ├── adflow_verify.py              # CLI 入口（薄分发层）
    ├── adflow-verify                 # Shell wrapper
    └── adflow/                       # 内部模块包（纯标准库）
        ├── __init__.py
        ├── core.py
        ├── catalog.py
        ├── audit.py
        ├── query.py
        ├── views.py
        ├── ops.py
        ├── scaffold.py
        ├── maintenance.py
        └── upgrade.py
```

---

## 校验器命令参考

日常由 Agent 自动执行，人类无需记忆参数。所有命令均在目标项目根目录运行（也可传入目标路径或使用 `python3 scripts/adflow_verify.py`）。

### 常用命令

```bash
# 1. 初始化骨架与常规复核
scripts/adflow-verify --mode init --json
scripts/adflow-verify --json
scripts/adflow-verify --json --compact                              # 分组精简输出，保留完整计数与退出码

# 2. 诊断码目录与按码查询（不依赖目标项目）
scripts/adflow-verify --list-checks
scripts/adflow-verify --list-checks --check-code ARCHIVE_NON_TERMINAL

# 3. 建卡前置计划与按计划写入（单卡或 --batch FILE）
scripts/adflow-verify --scaffold new-card --plan --track change --design-topic MarketService \
  --title "修复夜盘数据污染" --card-version v0.1.0 --branch fix/C027-night --json
scripts/adflow-verify --scaffold new-card --apply <PLAN_ID> --track change --design-topic MarketService \
  --title "修复夜盘数据污染" --card-version v0.1.0 --branch fix/C027-night --json

# 4. 定位、接手、差异审查与并行调度
scripts/adflow-verify --context T05 --json                          # 设计行号、目标与剩余工作
scripts/adflow-verify --resume T05 --json                           # Git 现场、下一步与证据状态
scripts/adflow-verify --review T05 --base main --json               # 对照变更路径与验收判据（无 --base 只看工作区）
scripts/adflow-verify --board --json                                # 全局活跃卡进度看板
scripts/adflow-verify --ready --json                                # 当前可并行开工的就绪候选

# 5. 路由查询（下一卡号 / 按主题追溯）
scripts/adflow-verify --next-id change
scripts/adflow-verify --topic MarketService                         # 现行 + 历史全量
scripts/adflow-verify --topic MarketService --scope active          # 仅现行活跃卡，不触碰 archive/
scripts/adflow-verify --topic MarketService --scope history         # 仅批次总账，不读归档正文

# 6. 单卡协作、状态同步与节点回执
scripts/adflow-verify --card T05 --claim alice --json               # 领取 / --unclaim 交还 / --checkpoint FILE 绑定实测并返回回执
scripts/adflow-verify --card C001 --to verified --sync --json       # 内置预检、原子回写 gate/状态/封记并返回回执（已领取卡加 --actor NAME）
scripts/adflow-verify --card C001 --to verified --record --json     # 可选：仅执行目标预检并回写该卡 gate
scripts/adflow-verify --card C001 --receipt                         # 可选：只读输出固定格式 Markdown 节点回执（支持逗号多卡）
scripts/adflow-verify --card C001 --relink 3f2a91c --json           # squash/rebase 合入后关联主干上的提交
scripts/adflow-verify --card T03 --cancel "需求撤回" --confirm-quote "这个不做了" --json

# 7. 中断恢复与发版批次预检
scripts/adflow-verify --recover <DIGEST> --json                     # 按原命令重验前提后补齐剩余写入
scripts/adflow-verify --recover <DIGEST> --rollback --json          # 前提已变时撤回该操作已写入的文件
scripts/adflow-verify --release v0.1.0 --json                       # 归档与打 Tag 前核对本批次全部终态
```

### 选项与退出码速查

| 类别 | 核心选项 | 说明 |
|---|---|---|
| 校验与诊断 | `--mode init`、`--json`、`--compact`、`--warn-only`、`--list-checks [--check-code CODE]` | 只读；`findings[].hint` 提供修复提示，`summary.codes` 按码汇总 |
| 定位与审查 | `--context ID`、`--resume ID`、`--review ID [--base REF]`、`--board`、`--ready` | 只读；不修改任何业务状态 |
| 路由查询 | `--next-id change\|task`、`--topic NAME [--scope active\|history]` | 只读独占查询；`--next-id` 覆盖现行、归档与本机其他分支/工作树 |
| 建卡与写入 | `--scaffold new-card --plan \| --apply PLAN_ID [--light] [--batch FILE]`、`--recover DIGEST [--rollback]` | 显式写入走 POSIX 协作锁，仅协调同工作树写入者，不替代合入前复核；恢复先重验原操作前提 |
| 单卡流转 | `--card ID` + `--claim/--unclaim/--checkpoint/--actor`、`--to STATE [--sync\|--record]`、`--cancel REASON`、`--relink COMMIT`、`--receipt` | `--sync` 内置目标预检并原子回写 `gate`、状态与封记后直接返回回执（`--record` 可单独仅写 `gate`）；`--checkpoint` 绑定实测后也直接返回回执。验收同步要求实测与当前快照、验收项一致且 `signoff_run_id` 对应当前流水，改动后用新流水重测并重新确认。完成与关闭的 `sync.commit` 须为包含实测实现的提交号。C 卡关闭前核对验收基准。终态只由 `--sync` 与 `--cancel` 写入，手改会报 `SEAL_BROKEN`。`--sync` 不代签、合入或发布 |
| 发版预检 | `--release VERSION` | 核对本批次活跃卡均达终态，并在存在上一版本 Tag 时以只读非阻断方式列出未建卡提交（`uncarded_commits`）；多分支合入前建议先 `git merge --no-commit --no-ff` 再跑校验 |

| 退出码 / 级别 | 含义 |
|---|---|
| `0` | 通过已覆盖的结构门禁（仍需人工核对业务证据与授权） |
| `2` | 参数组合或取值非法 |
| `4` | 确定性违规（如路由断裂、归档区非终态 `ARCHIVE_NON_TERMINAL`、批次未收口），阻断收口 |
| `6` | 软告警或 `--warn-only` 观察发现；正式收口须取得 Exit 0 |
| `ADVISORY` | 旁路提示（如依赖环、里程碑/路由漂移、总账重名/撞号等），不影响退出码；`--list-checks` 中 `blocks_sync` 为 true 的会拒绝本卡 `--sync` |

---

## 技能仓库与维护发版

### 目录结构

```text
skills/ad-flow/
├── SKILL.md                          # Agent 技能入口：边界、版本路由与阅读指引
├── workflow.yaml                     # 初始化与升级数据：检测清单、24 个治理文件 + 12 个校验器文件的映射
├── README.md & AGENTS.md             # 仓库说明与本仓维护约定（不安装到目标项目）
├── .github/workflows/ci.yml          # Linux/macOS (Python 3.9/3.12) & Ubuntu 22.04 (3.7) CI
├── scripts/                          # 安装到目标项目的校验器（adflow_verify.py / adflow-verify / adflow/ 包）
├── templates/                        # 目标项目脚手架模板（含 8 种语言与前端领域 coding-standards 与可选 CI 模板）
├── references/                       # 01–07 流程规约，08 命令、09 初始化、10 升级与清理
├── examples/                         # 卡片、总账与设计文档样例
├── evals/                            # Agent 行为评测场景与判分器（见 evals/README.md）
└── tools/                            # 维护者测试与发版工具（不安装到目标项目）
    ├── check.sh                      # 统一检查入口：单测 + 版本校验 + 包映射 + shell 语法
    ├── run_tests.py                  # 并行运行全部用例，可按名称筛选
    ├── check_downstream.py           # 发版前用真实项目的临时副本核对复核结论与升级
    ├── check_package.py              # 校验 workflow.yaml 机器块与 24 + 12 映射
    ├── bump_version.py               # 同步全部版本锚点并切分 CHANGELOG
    └── test_*.py                     # 校验器、完整流程、初始化步骤、文档链接、协作、判分器与 3.7 兼容测试
```

### 回归检查与发版步骤

```bash
./tools/check.sh                      # 本地与 CI 统一入口（单测 + 版本一致性 + 包校验 + 语法检查）
python3 tools/run_tests.py lifecycle  # 只运行名称包含 lifecycle 的用例
python3 tools/check_downstream.py ../my-app  # 在临时副本上核对已安装 ad-flow 的项目，不写入原项目
```

改动规则、模板或 SOP 后，建议再用真实 Agent 跑一遍 [行为评测](evals/README.md)。

发版流程（治理版本号统一由 `tools/bump_version.py` 同步，勿手工逐处修改）：

1. 收口并归档本批次卡片（见 [发版归档 SOP](references/07-release-archive-sop.md)），确保改动已写入 `CHANGELOG.md` 的 `[Unreleased]`，`./tools/check.sh` 通过，且 `tools/check_downstream.py` 对至少一个真实下游项目通过。
2. 运行 `python3 tools/bump_version.py <X.Y.Z>` 同步所有版本锚点并切分 `CHANGELOG.md`。
3. 检查 `git diff` 后重跑 `./tools/check.sh`，提交 `chore(release): publish vX.Y.Z`。
4. 在该提交上打 annotated tag `vX.Y.Z`，确认后推送。
