# Changelog

本文件按版本记录面向使用者的重要变化，采用 [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) 分类与 [Semantic Versioning](https://semver.org/spec/v2.0.0.html) 版本号。

已发布版本的日期与 GitHub Release 保持一致；未发布变化集中在 `Unreleased`。GitHub Release 正文只包含对应版本条目，不混入未发布内容。

## [Unreleased]

### Added

- **模板新增 CHANGELOG 编写规范**：在归档库模板补充 Keep a Changelog 1.1.0 格式、分类顺序、单层加粗条目约束与发版自检，并同步对齐初始化模板与归档 SOP（[C032](docs/devel/change/C032.json)）。

### Changed

- **重构初始化人类阅读文档模板**：统一优化 15 份目录 README、操作指南与待办模板的语句和层次，在保留全部治理规则与向下升级兼容的同时显著提升可读性（[C033](docs/devel/change/C033.json)）。

## [1.12.0] - 2026-12-30

### Added

- [T14](docs/archive/v1.12.0/task/T14.json) 按需求分级讨论，建卡时核对设计依据、规则归属与检查，支持微型合并卡；A6 `--plan` 与 `--apply` 共用内存沙箱推演，同批无效步骤与依赖环在预览即暴露。
- [T15](docs/archive/v1.12.0/task/T15.json) 阅读包显示设计规则与变化，按依赖类型列出就绪步骤、工作树与协作范围；已补全的 `draft` 态 C 卡统一进入 `--ready` 与冲突分组，并感知跨工作树领取状态。
- [T16](docs/archive/v1.12.0/task/T16.json) 分开核对单卡实现提交和集成组合，支持多卡回执与单卡驳回；`--sync` 内置目标预检并原子写入 `gate`、状态与封记后直接返回回执，`--checkpoint` 绑定实测或集成后直接返回回执（轻量卡降至 5 条命令、标准卡降至 6 条，兼容保留 `--record` 与 `--receipt`）；`--review --base` 与 `--release` 新增只读非阻断的 `uncarded_commits` 漏卡提交审计。
- [C031](docs/archive/v1.12.0/change/C031.json) 代码编写规范新增前端领域档案 `frontend`，包含避免多余的次级标签与描述、递进式圆角（内圆角 = 外圆角 - 间距）、连续曲率圆角（`border-radius` 配合 `corner-shape: superellipse(1.25)` 及浏览器支持说明）；初始化说明增加前端没有指定规则模板时默认按项目现有模式与约定处理；初始化可选择并写入 `coding.json`，既有语言档案与已有项目的规范保持不变。

### Fixed

- 受管写入中断后，普通复核 `WRITE_REFUSED` 直接回显清单 `digest` 与 `--recover <DIGEST>` / `--rollback` 修复提示。
- 主干直写的微型/轻量 C 卡回执不再显示与 R9.5 矛盾的“合入仍须授权”，按主干/分支动态区分推送与合入权限提示。
- 放宽行为评测 `evals/scenarios.py` 讨论判分正则，同时覆盖纯函数代码视角与前端列表视角。

## [1.11.0] - 2026-12-23

### Added

- [C012](docs/archive/v1.11.0/change/C012.json)、[C020](docs/archive/v1.11.0/change/C020.json) `--relink COMMIT`：squash 或 rebase 合入后，把已收口的卡重新关联到主干上的提交。单张卡的改动一致，或目标提交整体带入了包含原提交的分支时写入，同一分支有多张卡也可逐卡关联；无法核对时须有用户确认原话。过程记入 `sync.relinked`。
- [C013](docs/archive/v1.11.0/change/C013.json)、[C021](docs/archive/v1.11.0/change/C021.json) 终态封记：新模板建立的卡进入终态时由 `--sync` 或 `--cancel` 写入 `seal`，手改终态、去掉封记或收口后改动验收记录报 `SEAL_BROKEN`（ERROR）。旧模板的卡不追溯。
- [C014](docs/archive/v1.11.0/change/C014.json) 双轨新增终态 `cancelled`（`--cancel REASON --confirm-quote`），保留卡号、理由与原话，可归档且不阻断发布。
- [C014](docs/archive/v1.11.0/change/C014.json)、[C019](docs/archive/v1.11.0/change/C019.json) 轻量 C 卡（`--light`）：不改设计规则、非故障抢修的小改动只需一条记录，实测后直接关闭。关闭时按领取以来的实际提交核对：改动设计正文即拒绝，超过 100 行（不计 CHANGELOG 与锁文件）须有用户确认，越界报 `LIGHT_SCOPE`（ERROR）。
- [C015](docs/archive/v1.11.0/change/C015.json) 可选的 GitHub Actions 模板 `templates/ci/adflow.yml`，经用户同意后安装，不属于 24 个治理文件。
- [C016](docs/archive/v1.11.0/change/C016.json) 完整流程回归、Agent 行为评测场景与判分器（`evals/`），以及并行测试入口 `tools/run_tests.py`。
- [C017](docs/archive/v1.11.0/change/C017.json) 已知缺口：现在无法满足、由用户知情接受的验收项保持 `result: false` 并写明 `gap`，可随确认收口。回执逐项列出，收口后持续提示 `KNOWN_GAP`（ADVISORY）。
- [C018](docs/archive/v1.11.0/change/C018.json) 维护者工具 `tools/check_downstream.py`：在真实项目的临时副本上比较新旧复核并模拟升级，原项目不写入。
- [C021](docs/archive/v1.11.0/change/C021.json) 回执列出收口后又在本卡分支上改动的文件。
- [C027](docs/archive/v1.11.0/change/C027.json) v1.4.0 至 v1.9.0 的项目可从技能包用 `--upgrade` 升级，合并冲突时指出起始行与下一步。
- [C028](docs/archive/v1.11.0/change/C028.json) 版本已打 Tag 时，`--release` 提示归档在该批次、提交却不在 Tag 中的卡。
- [C029](docs/archive/v1.11.0/change/C029.json) 行为评测支持 `--jobs` 并行，诊断码与参数数量设上限。

### Changed

- [C012](docs/archive/v1.11.0/change/C012.json) C 卡改为在本卡分支先关闭、再合入，主干前进不再要求重测重签。
- [C013](docs/archive/v1.11.0/change/C013.json)、[C017](docs/archive/v1.11.0/change/C017.json) 不再按字数和措辞判断确认原话，移除 `EVIDENCE_QUOTE_CANNED`。一次确认可覆盖多张卡，请求时列明卡号与缺口。`--list-checks` 新增 `blocks_sync`，只有与收口依据有关的 `ADVISORY` 会拒绝同步。
- [C014](docs/archive/v1.11.0/change/C014.json) 卡片记录建卡日期 `created`。Hotfix 建卡当日与次日内不再阻断其他卡，逾期或日期缺失时恢复阻断。
- [C015](docs/archive/v1.11.0/change/C015.json) 初始化只复制快照，原文档留在原处；同名文件与文档站点影响在授权前列明。
- [C016](docs/archive/v1.11.0/change/C016.json) 建卡计划新增 `blocked_by`，`executable` 直接给出能否落盘，文档不再复述例外条款。其他卡的问题不再妨碍建卡和领取无关的卡。`SKILL.md` 只保留边界与路由，命令、初始化与升级移入 `references/08`–`10`，`workflow.yaml` 只保留数据。
- [C024](docs/archive/v1.11.0/change/C024.json) 用户要求先看结果时，轻量卡等其确认后再关闭。同一分支上未签收的轻量卡合并计算行数，合计超过 100 行须确认。
- [C028](docs/archive/v1.11.0/change/C028.json) `LEDGER_DUPLICATE_KEY` 与 `ARCHIVE_ID_COLLISION` 由提示改为 ERROR。存在卡号冲突的旧项目升级后会报 Exit 4，按提示修正卡号与引用即可恢复。
- [C022](docs/archive/v1.11.0/change/C022.json) 写入、实测、确认与收口的规则正文集中到 `docs/README.md` 第 5 节，根规则只留红线与入口，卡池说明只留顺序与字段。
- [C030](docs/archive/v1.11.0/change/C030.json) C/T 卡片模板移除 `precheck`、`callback`、`target.component`、重复的 `design.doc` 与 `design.topic`、`sync.changelog` 和空的 `rejections`；新增现象、复现、根因、回归测试、不做什么、规则编号、相关卡、共用接口、原型与用户决定。建卡命令自动填写设计版本，只提示补全卡片中实际存在的字段。已有卡片不改写，使用旧模板的项目行为不变。

### Fixed

- [C012](docs/archive/v1.11.0/change/C012.json) `git merge --no-commit` 后的合入前检查不再把被合入分支上的提交误报为 `COMMIT_NOT_ANCESTOR`。
- [C013](docs/archive/v1.11.0/change/C013.json) 驳回的卡取得新实测与新确认后可直接转为 `verified`，与 SOP 一致。领取被拒时写明具体原因，实测过期时列出变化的文件。
- [C018](docs/archive/v1.11.0/change/C018.json) 升级合并先分离项目在受管文档末尾追加的内容，末段更新不再与之冲突，追加内容原样保留。
- [C023](docs/archive/v1.11.0/change/C023.json) 归档说明补充漏归档终态卡的去处：按 `sync.commit` 是否包含在 Tag 中确定批次，追加到该批次总账，Tag 与已有条目不变。`RELEASE_STRANDED` 的提示指向该步骤。
- [C025](docs/archive/v1.11.0/change/C025.json) 同时删去 `created` 与 `seal` 的卡不再被当作旧卡，按 Git 历史识别。
- [C026](docs/archive/v1.11.0/change/C026.json) 回执注明驳回前的门禁记录；取消的卡显示未收口交付，不再列出计划或模板占位内容。
- [C027](docs/archive/v1.11.0/change/C027.json) 含 `SKILL.md` 与 `workflow.yaml` 的其他技能项目不再被误认为 ad-flow 技能包而拒绝升级。
- [C029](docs/archive/v1.11.0/change/C029.json) 建卡时设计尚未批准，提示写明是哪份设计，不再误报为没有命中。

## [1.10.1] - 2026-12-16

### Fixed

- 将任务卡、变更卡及轨道总账模板与样例中的 `$schema` 外部占位域名 `https://ad-flow.org/schemas/*.v1.json` 全部替换为纯字符标识（`adflow-task-card-v1`、`adflow-change-card-v1`、`adflow-task-index-v1`、`adflow-change-index-v1`），避免编辑器自动向第三方域名发起请求。
- 新增诊断码 `LEGACY_SCHEMA_URL`（`ADVISORY`），在 `--mode init` 与日常审计中检测模板、现行总账、活跃卡片与归档卡片残留的外部占位 `$schema` URL。
- 保留式升级（`--upgrade` 与升级流程）新增旧 `$schema` URL 的自动检测与原地修复：先纳入升级快照备份，仅替换 `$schema` 为对应纯字符标识并保留其他业务字段与 `gate` 块，失败时随事务一并回滚；模板三方合并自动兼容该字段迁移。

## [1.10.0] - 2026-12-15

### Added

- [T11](https://github.com/4everSivan/ad-flow/blob/v1.10.0/docs/archive/v1.10.0/task/T11.json) 常规复核按用户缓存 24 小时检查正式版，支持显式刷新、离线禁用与非阻断更新提示。
- [T12](https://github.com/4everSivan/ad-flow/blob/v1.10.0/docs/archive/v1.10.0/task/T12.json) 用户确认后可按版本升级当前项目，核对官方发布、合并自定义内容、保留快照并复核。安装与升级清单扩为 24 个治理文件和 12 个校验器文件。
- [T13](https://github.com/4everSivan/ad-flow/blob/v1.10.0/docs/archive/v1.10.0/task/T13.json) 默认清理有归属的闲置缓存。备份与运行目录需单独点名、预览并确认清单。
- [T06](https://github.com/4everSivan/ad-flow/blob/v1.10.0/docs/archive/v1.10.0/task/T06.json) 将 2,929 行单文件校验器拆分为薄入口 `scripts/adflow_verify.py` 与纯 Python 3.7+ 标准库模块包 `scripts/adflow/`（core/catalog/audit/query/views/ops/scaffold）。CLI 参数、JSON 字段、退出码与诊断码保持兼容；安装与升级映射逐项列出模块。
- [C009](https://github.com/4everSivan/ad-flow/blob/v1.10.0/docs/archive/v1.10.0/change/C009.json) `--mode init` 核对入口与包版本、全部校验器文件非空可导入、包装脚本可执行，新增 `TOOL_FILE_INVALID`（ERROR，init 核对）。技能包校验器检查同版本目标时逐字节比对校验器文件，已安装命令无法启动时由它定位损坏文件。日常命令遇到损坏的延迟加载模块时返回结构化 Exit 4，不再输出 traceback。
- [T10](https://github.com/4everSivan/ad-flow/blob/v1.10.0/docs/archive/v1.10.0/task/T10.json) 交接可用 `ruled_out` 记录已实测排除的假设及依据。其他卡的错误不再阻断本卡检查点与交还；卡号冲突、全局错误和本卡问题仍拒绝写入。设计模板新增决策记录，T 卡讨论需写入可能被重提的否决方案、约束与重议条件。

### Changed

- [T07](https://github.com/4everSivan/ad-flow/blob/v1.10.0/docs/archive/v1.10.0/task/T07.json) `--next-id` 仅扫描未合入 HEAD 的分支，`--resume` 等视图改用单次 `git status --porcelain=v2` 汇总工作区，并补齐空仓、detached HEAD 与子目录边界用例。15 分支基准下 `--next-id` 的 git 调用由 20 次降至 4 次，`--resume` 由 8 次降至 2 次。
- [C005](https://github.com/4everSivan/ad-flow/blob/v1.10.0/docs/archive/v1.10.0/change/C005.json) 新的 T 卡完成与 C 卡关闭要求 `sync.commit` 为提交号（不接受 HEAD、分支、标签），且提交树与实测快照或 C 卡收口基准一致；不一致时预检提示 `COMMIT_EVIDENCE_GAP`，同步拒绝。历史终态卡不追溯。
- [C007](https://github.com/4everSivan/ad-flow/blob/v1.10.0/docs/archive/v1.10.0/change/C007.json) C/T 卡新增 `signoff_run_id`，记录人工确认对应的实测流水。验收同步要求它等于当前绑定流水，换绑后须重新确认，原话可以相同。模板、样例与 SOP 同步。
- [C008](https://github.com/4everSivan/ad-flow/blob/v1.10.0/docs/archive/v1.10.0/change/C008.json) 多张 Hotfix 并存时逐张补票：命令针对某张 Hotfix 卡时，其他未闭环 Hotfix 报 `HOTFIX_PARALLEL` 提示且不阻断本卡；普通复核仍报 `HOTFIX_OPEN`，普通卡仍须等待。`HOTFIX_OPEN` 不再阻断 A6 建卡，另一起故障的补卡可及时登记。
- [T09](https://github.com/4everSivan/ad-flow/blob/v1.10.0/docs/archive/v1.10.0/task/T09.json) 验收同步（T 卡 `completed`、C 卡 `verified`）要求测试流水已用 `--checkpoint` 的 `evidence_run_id` 绑定，且与当前实现快照一致。同一流水不能改绑到变化后的实现。进行中的卡须在测试通过后补绑定，已收口卡不受影响。`--sync` 拒绝时逐项列出缺口。

### Fixed

- [T08](https://github.com/4everSivan/ad-flow/blob/v1.10.0/docs/archive/v1.10.0/task/T08.json) 浅克隆（如 CI 默认 `fetch-depth: 1`）下提交对象不可见不再误报为伪造：降级为 `COMMIT_SHALLOW_UNVERIFIED`（WARN，Exit 6）并提示取回完整历史；完整历史中的真实非祖先或对象缺失仍按 `COMMIT_NOT_ANCESTOR`（ERROR，Exit 4）阻断。
- [T09](https://github.com/4everSivan/ad-flow/blob/v1.10.0/docs/archive/v1.10.0/task/T09.json) 绑定过实测的 C 卡回写 CHANGELOG 与设计后无法同步 `closed`。提交交接后仅 HEAD 变化时，不再把待决定等阶段误判为阻塞。已关闭或已完成卡的后续分支与快照漂移改为 `notes` 提示。
- [C001](https://github.com/4everSivan/ad-flow/blob/v1.10.0/docs/archive/v1.10.0/change/C001.json) Hotfix 可保留标志领取、交接和交还本卡。未闭环告警仍返回 Exit 6，写入结果看 `updated`。
- [C002](https://github.com/4everSivan/ad-flow/blob/v1.10.0/docs/archive/v1.10.0/change/C002.json) C 卡关闭前复核验收时的实现与证据。只放行根 CHANGELOG 和本卡声明需回写的设计正文。旧 `verified` 卡若缺基准，须核对证据并重新验收。已关闭卡保持原状。
- [C003](https://github.com/4everSivan/ad-flow/blob/v1.10.0/docs/archive/v1.10.0/change/C003.json) 实现、验收项或证据变化后，不能用原流水重新绑定。新流水替换旧号后，本卡拒绝再用旧号。
- [C004](https://github.com/4everSivan/ad-flow/blob/v1.10.0/docs/archive/v1.10.0/change/C004.json) 中断写入恢复先按原命令重验前提。实现、设计或全局状态变化后，`--recover` 拒绝续写并保留现场，可用 `--recover DIGEST --rollback` 撤回本操作写入的文件。写入清单记录操作输入与原文，且不计入实现快照。旧版清单不续写新状态。
- [C006](https://github.com/4everSivan/ad-flow/blob/v1.10.0/docs/archive/v1.10.0/change/C006.json) 建卡计划统一使用规范设计路径。`./`、`..` 写法或登记别名不再让未批准设计通过，卡片与总账写入规范路径。
- [C009](https://github.com/4everSivan/ad-flow/blob/v1.10.0/docs/archive/v1.10.0/change/C009.json) 解释器未把字节码配置到项目外时，只读命令不再在项目内生成 `.pyc`，实测快照不会因此由 match 变为 stale。
- [C010](https://github.com/4everSivan/ad-flow/blob/v1.10.0/docs/archive/v1.10.0/change/C010.json) 卡号超过 999 后继续递增并在两轨一致识别（取号、批量、重复键、撞号、待办）。卡片 `id` 为数组或对象时，精简与看板 JSON 不再崩溃，统一返回 `JSON_TYPE` 与 Exit 4。兼容说明：已有四位卡号从此按卡号识别，待办残留、重复键与归档撞号等既有检查同样覆盖它们（如待办提到已建的 C1000 会报 `ZERO_SEDIMENT_VIOLATION`）；工具不生成的 `T0111` 一类补零长号仍不视为卡号。
- [C011](https://github.com/4everSivan/ad-flow/blob/v1.10.0/docs/archive/v1.10.0/change/C011.json) 主题查询基准补计 `read_bytes` 读取，逐项核对命中卡号与退出码，以全量读取为正对照；计数失效、命中错误或异常退出时判 FAIL。

## [1.9.0] - 2026-12-12

### Added

- [T05](https://github.com/4everSivan/ad-flow/blob/v1.9.0/docs/archive/v1.9.0/task/T05.json) 增加按卡上下文、恢复、Git 差异审查、就绪清单与进度视图。交接可记录待决事项和实测基准，支持按码查询与诊断聚合。
- 支持按预览摘要单次或批量建卡、领取与交还、成功预检后的状态同步及写入中断恢复。写入只协调同一 POSIX 工作树，不代替合并复核或人工验收。

### Changed

- 缩短目标项目常驻规则，详细操作按阶段读取。完整复核提示活跃卡主题不可达、版本冲突、验收与状态缺口。发布预检纳入任一处声明属于本批次的未收口卡。单卡记录区分外部失败与上次成功。

## [1.8.1] - 2026-11-22

### Added

- T 卡增加建卡前的 `grill-me` 对抗性讨论。用户提出按 T 卡推进后，Agent 按项目任务 README 中的提示词至少讨论一轮，将结论用于设计和任务拆解，再运行 A6。见 [T04](https://github.com/4everSivan/ad-flow/blob/v1.8.1/docs/archive/v1.8.1/task/T04.json)。

### Changed

- 校验器 `scripts/adflow_verify.py` 兼容下限降至 Python 3.7+（替换 `Path.is_relative_to()` 为 `Path.parts` 切片判断）。新增 `tools/test_python_compat.py` 守卫 3.7 语法与标准库下限，并让诊断目录测试兼容 3.7 的 `ast.Str` 节点；CI 矩阵补充 Ubuntu 22.04 × Python 3.7，与 3.9 / 3.12 运行同一条 `tools/check.sh`。

## [1.8.0] - 2026-11-18

### Fixed

- A6 的自动查找和显式 `--design-doc` 共用建卡前置校验。建卡计划只接受 `docs/devel/design/` 内含对应 `@topic` 的 Markdown 正文，排除 README 中的示例锚标。无有效设计时，计划返回 `executable=false` 并在 `missing` 说明原因。

### Added

- 校验器内建诊断码注册表，并新增只读查询 `scripts/adflow-verify --list-checks [--json]`：列出全部 66 个诊断码（42 `ERROR` / 6 `WARN` / 18 `ADVISORY`）的默认严重级别、一句话释义与修复提示。目录为静态输出，不依赖目标项目状态，与 `--next-id`/`--topic` 同类的独占查询；JSON 顶层为 `tool`、`version`、`checks`，条目按 `code` 排序。回归测试以 AST 扫描全部发出点，双向比对注册表、默认级别与字段完整性，并拒绝绕过 `Ctx.add` 直接追加 finding 的新增调用。
- 补齐 Step 7 设计登记契约：`docs/devel/index.json` 的 `design` 子系统新增 `designs` 数组，条目为 `{file, topic, status, title}`（项目根相对路径与 `@topic` 锚标）；SKILL、workflow、设计 README 与索引路由规约同步说明。新增 ADVISORY `DESIGN_ROUTE_DRIFT`：声明 `designs` 后报告设计文档未登记、条目指向不存在文件、缺少 `file`、`designs` 非数组或主题锚标未命中；旧布局没有该键时保持只读兼容，初始化与升级不追溯补登记。
- 每条 finding 新增修复提示 `hint`：文本输出在问题行下显示「↳ 修复」，`--json` 的 `findings[].hint` 承载同一内容。注册表提供默认提示，调用点可传更具体的一条覆盖；42 个 `ERROR` 码全部覆盖。涉及人工原话、历史归档、真实提交或既有资产处置时，提示指向根因复查或现有 SOP，不诱导改写证据，也不改变回执与路由查询的固定输出。`JSON_PARSE` 改走统一发出路径。
- `--json` 的 `summary` 新增 `codes`：按诊断码汇总本次最终 findings 的各严重级别条数（先应用 `--warn-only`，无发现时为 `{}`）。新增字段均为增量，旧消费者可继续解析；启用严格字段校验的消费者应在升级前核对。
- 维护者统一检查入口 `tools/check.sh`：依次运行回归测试、`bump_version.py --check`、`check_package.py` 与 `sh -n scripts/adflow-verify`，本地与 CI 使用同一命令。
- 源仓库 CI `.github/workflows/ci.yml`：Linux、macOS 的 Python 3.9 与 3.12 上执行 `tools/check.sh`。它只验证技能包自身，不代表目标项目验收；安装到目标项目的校验器仍不依赖钩子或 CI。
- 维护者检查器 `tools/check_package.py`：解析 `workflow.yaml` 中以成对 `# @adflow:manifest-begin/end <名称>` 注释界定的 JSON 流式机器块，校验每块唯一且可解析，安装映射恰为 24 个治理文件加 2 个校验器文件，目的地唯一且为项目内相对路径，模板存在且无孤儿，`docs/standards` 与 `scripts` 归属正确，wrapper 保留执行位，升级映射只触碰受管资产并与安装模板一致，且与校验器 `BASE_FILES`/`STANDARD_FILES`/`TOOL_FILES`/`LEGACY_FILES` 常量及版本双锚一致。未知字段、重复字段、重复目的地与解析失败均报出具体块和条目。
- 新增回归 `tools/test_checks_catalog.py`（诊断目录、提示场景与统计）与 `tools/test_check_package.py`（映射负例、互换模板的内容独立断言，以及按映射安装到空工程后由安装版 Shell 入口执行 `--mode init` 与普通复核）。
- A6 将 `scripts/adflow-verify --scaffold new-card --plan` 接入 C/T 建卡流程。只读计划输出建议卡号与取号依据、模板路径、设计文档及 `@topic` 锚标、拟创建的卡片和总账/主题/待办变更。缺失输入使 `executable=false`，退出码沿用普通复核语义。源仓库通过 `AGENTS.md` 执行同一流程，并链接到技能包的两份模板源。维护者检查覆盖源仓库规则与模板入口。自动写卡和归档脚手架另行评估。
- 把 v1.8.0 新增命令面纳入 Agent 执行约定：`SKILL.md`、`workflow.yaml`、`AGENTS.md` 模板、变更/任务 SOP 与 C/T 卡池 README 明确 `--list-checks`、`--scaffold new-card --plan` 及其 `--track`/`--design-topic`/`--title`/`--card-version`/`--branch`/`--design-doc`/`--todo`/`--milestone`，以及 `--json` 的 `hint` 与 `summary.codes` 由 Agent 在流程中使用。建卡必须先取得 `executable=true` 的只读计划，再按 `writes`/`topics`/`todo` 落盘；人类只用自然语言，Agent 不把命令清单转交人类。新增回归 `tools/test_agent_surface.py` 校验这些参数与输出字段出现在指令层。
- 新增按主题查询范围（T01/T02）：`scripts/adflow-verify --topic <主题> --scope active|history`。`active` 只读两份现行总账与活跃卡实体，按登记 `file` 所属轨道排除旧总账归档项，不发现、遍历或读取归档区；`history` 只读声明 `adflow-archive-batch-v1` 的批次总账及旧布局归档登记，输出卡号、状态、版本、归档批次与路径，同号同路径去重、同号异路径报冲突，不读取归档卡正文。两者均不运行全量复核；总账缺失、损坏、路径越界或登记失效返回 Exit 4，合法空结果返回空列表；不指定 `--scope` 时保留原 `--topic` 输出与退出语义。
- 新增维护者基准 `tools/bench_topic_query.py`（T03）：固定 20 个批次，对比 0/500/2,000/5,000 张归档卡下默认查询、active 与 history 的读取计数和 P50/P95。结果写入 `local/bench/`，验收规则为 active 的归档目录/清单/卡片读取为零、history 的归档卡正文读取为零。

### Changed

- `workflow.yaml` 的 Step 4/5/6/8 与升级 U2–U4 的机器消费映射改为 JSON 流式取值（同时是合法 YAML 值），保留原有字段层级与条目说明；新增 `execution_contract.machine_manifests` 说明块约定与检查边界。普通段落与逐步操作规则保持原 YAML 写法。
- `SKILL.md`、`workflow.yaml` 与审计清单不再逐码复述诊断清单，改为“以 `--list-checks` 为准 + 策略说明”；`ADVISORY` 默认政策、`ARCHIVE_NON_TERMINAL` 硬门禁例外、历史批次处置与旧布局兼容保持不变。
- README 维护章节与发版步骤改用 `./tools/check.sh`，并补充 `--list-checks`、`hint` 与 `summary.codes` 的说明。
- 归档本批次的任务卡和查询基准快照。 [T01](https://github.com/4everSivan/ad-flow/blob/v1.8.0/docs/archive/v1.8.0/task/T01.json) · [T02](https://github.com/4everSivan/ad-flow/blob/v1.8.0/docs/archive/v1.8.0/task/T02.json) · [T03](https://github.com/4everSivan/ad-flow/blob/v1.8.0/docs/archive/v1.8.0/task/T03.json) · [基准快照](https://github.com/4everSivan/ad-flow/blob/v1.8.0/docs/archive/v1.8.0/verification/topic-query-20261117-173834.md)

## [1.7.0] - 2026-11-05

### Added

- AGENTS 项目宪法「四、测试规范」新增首条规则「本地既有测试规则优先」：先扫描项目既有测试规则与约定（原 agent 文件测试规范、构建/测试配置与命令、CI 测试入口、既有测试目录布局与命名习惯），存在则按已有规则组织与执行测试，不强行迁移测试位置或改写既有约定；原「测试文件归拢」等规则成为无既有约定时的默认规范。已有项目经 `$ad-flow --upgrade` 刷新宪法时同步获得该规则，项目自定义规则区不受影响。
- 分层总账：发版归档改为把本批次卡片的登记与主题归属写入冻结的批次总账 `docs/archive/<version>/index.json`（`$schema: adflow-archive-batch-v1`，两轨共用一份），并从现行总账移出；现行总账只登记活跃卡，`topics[*].design_doc` 照常保留，设计正文的总账链接不变。此前现行总账保留全部历史登记，每次发版只改写 `file`，规模随卡片总数线性膨胀，日常建卡与转状态都要改写这份不断增长的文件。校验器对批次总账条目执行与现行总账相同的路由硬检查（`INDEX_FILE_INVALID` / `INDEX_FILE_DEAD` / `INDEX_ID_DRIFT` / `INDEX_STATUS_DRIFT` / `ARCHIVE_NON_TERMINAL`），并据此判定 `ID_DUPLICATE` 与跨版本依赖；未声明该 schema 的批次根文件（如项目自建快照）不按清单解析。
- 校验器新增只读路由查询：`--next-id change|task` 输出覆盖现行总账、全部批次总账与归档目录的下一卡号（文本模式只打印卡号），取代通读历史登记求最大号；它同时读取本机其他工作树中的卡片文件与本地/远端跟踪分支末端的卡片文件名，最大号来自别处时以 `next_id_basis` 与 stderr 说明出处，减少多分支并行撞号，但看不到他人未推送的分支，仍不是原子预占；`--topic <主题>` 列出该主题在现行总账与各批次中的全部卡片、状态、批次与路径。两者执行完整普通复核、退出码语义不变，不能与其他模式参数或 `--warn-only` 合用。
- 新增 ADVISORY 诊断（不改变退出码，不追溯阻断）：`LEDGER_ARCHIVED_ENTRIES`（现行总账仍登记或引用归档卡，每轨聚合为一条）、`RELEASE_STRANDED`（`--release` 时批次早于本次发布、仍滞留活跃区的终态卡；按版本精确匹配的归档不会带走它们）、`TOPIC_EMPTY`（`--topic` 查无该主题）、`LEDGER_DUPLICATE_KEY`（同一总账或批次总账内卡号重名：JSON 只保留最后一条，合并冲突保留两侧登记时会静默吞掉一张卡）、`ARCHIVE_ID_COLLISION`（未登记的归档卡与其他卡撞号；未登记卡仍不作为依赖解析来源）。后两项此前完全不可见，先以 ADVISORY 观察，计划在后续版本另行记录决策后升级为阻断。
- 归档 README 新增「6. 现行总账瘦身」：旧项目经人工授权一次性把现行总账中的归档登记迁入批次总账，不改写、不移动卡片文件，以普通复核发现、`--next-id` 与各主题 `--topic` 前后一致作为等价证据。新增样例 `examples/sample-archive-index.json`。

### Changed

- CLI 回归测试从 `tests/test_adflow_verify.py` 迁至 `tools/test_adflow_verify.py`，维护命令改为 `python3 -m unittest discover -s tools -v`。回归测试与 `bump_version.py` 同属维护者资产，统一归入不安装到目标项目的 `tools/` 资产区，仓库根目录不再保留 `tests/` 目录。
- 发版归档第 3 步由“改写现行总账 `file`”改为“写入批次总账并移出现行登记”，复核改用 `--topic` 从设计主题定位归档卡并确认无新增 `ARCHIVE_UNREGISTERED`（AGENTS、归档 README、发版归档 SOP、索引路由规约、文档中心、研发 README、心智模型）。建卡取号改为 `scripts/adflow-verify --next-id`（AGENTS、C/T 卡池 README、变更 SOP、异常流手册）；任务依赖经批次总账定位归档前置卡（任务 README、任务 SOP）。旧布局继续有效：初始化与升级不迁移、不瘦身现行总账，治理文件仍为 24 个，既有硬检查对旧数据不变。
- 多分支合入规则（AGENTS 五.1、异常流手册、变更 SOP、C/T 卡池 README）：合入主干前以 `git merge --no-commit --no-ff <分支>` 在合并结果上运行校验，Exit 0 且没有 `LEDGER_DUPLICATE_KEY` / `ARCHIVE_ID_COLLISION` 时再提交，否则 `git merge --abort`。分层总账下，主干已归档进批次总账的卡与另一分支新建的同号活跃卡路径不同，可能无任何 Git 冲突地合入，此时只有校验器的 `ID_DUPLICATE` 能发现撞号。
- 总账样例改为分层布局：变更与任务总账样例只登记活跃卡，归档卡移入批次总账样例；同时移除样例主题中指向不存在卡片的 `C015` / `C020` / `T06`。回归测试核对样例遵守分层规则，并以校验器实际解析批次总账样例。

## [1.6.0] - 2026-10-26

### Added

- T 卡补齐人工核验代签：任务卡模板 `acceptance` 新增 `user_quote` 与 `signoff`，AGENTS 二.1、任务 README 与任务 SOP 在 `completed` 预检前增加“节点回执请求确认 → 记录人类原话”一步，与 AGENTS 声明的“人工核验代签”闭环及 C 卡流程一致。此前 T 卡无处记录确认，回执固定显示“按项目要求另行验收”。
- 新增 ADVISORY 诊断（不改变退出码，旧卡不追溯阻断）：`TASK_SIGNOFF_MISSING`（`completed` 任务卡缺少确认原话或代签人）、`TASKS_NOT_ALL_DONE`（`completed` 任务卡仍有 `tasks[].done` 不为 `true`）、`SIGNOFF_STALE`（`rejected` 变更卡仍保留驳回前的 `user_quote`，或返工后的终态卡沿用驳回前已记录的原话）。
- 维护者工具 `tools/bump_version.py`：`--check` 核对 23 处治理版本号与 CHANGELOG 发布标题、链接是否一致；`<X.Y.Z>` 一次性更新全部版本号并把 `[Unreleased]` 切为新版本条目、更新比较链接。不安装到目标项目，提交与打 Tag 仍由人工执行。回归测试运行 `--check`，漏改任一处即失败。

### Changed

- 节点回执「人工」行 C/T 卡统一：已确认显示原话与代签人，未确认显示“待人工确认”，驳回后显示“已驳回，返工后重新请求确认”。「同步」行在收口前把未到期的项显示为“待回填 / 待登记 / 待回写”，收口后仍缺失才显示“缺失 / 未登记 / 未回写”，避免 `verified` 等中间节点误读为缺口。
- 驳回流程明确清空驳回前的 `user_quote` / `signoff`，返工后须取得新的人工确认（AGENTS、变更 README、异常流手册、审计清单）。
- 目标项目发版顺序改为“收口 → `--release` 批次预检 Exit 0 → 归档移动 + 总账更新 + CHANGELOG 定稿 → 复核 Exit 0 → 提交后在该提交上打 Tag”，保证 Tag 指向的提交已包含归档结果与定稿的 CHANGELOG（AGENTS、归档 README、任务 README、任务 SOP、发版归档 SOP）。`sync.tag` 改为在归档步骤随归档提交填写，消除“收口时不得虚填”与“归档卡冻结”导致该字段永远无法如实填写的矛盾。
- 测试从校验器读取 `VERSION`，发版时不再需要手改测试中的版本号；README 新增技能维护与发版步骤。

### Fixed

- 修复驳回后沿用过期代签：已 `verified` 的卡被驳回后，`--to verified` 预检会接受驳回前的确认原话。C 卡 `--record` 现在于 `gate.signed_quote` / `gate.signed_rejection_count` 记下所依据的原话与驳回次数；驳回卡残留原话，或返工后仍沿用该原话时报 `SIGNOFF_STALE`，并保留旧记录直至写入新原话；回执不再把驳回前的原话显示为有效确认。仅对本版 `--record` 记录过的卡生效，不追溯旧卡。
- 补齐 v1.5.0 遗漏的 CHANGELOG 比较链接：新增 `[1.5.0]`，`[Unreleased]` 改为从 `v1.5.0` 比较。

## [1.5.0] - 2026-10-20

### Added

- 校验器新增只读发版批次预检 `--release <version>`：本批次（按卡片 `version`，缺失时回退总账登记）活跃卡未达本轨终态报 `RELEASE_NOT_TERMINAL`（Exit 4），无 `version` 的未收口卡报 `RELEASE_SCOPE_UNKNOWN`（Exit 6），找不到批次卡片报 `RELEASE_BATCH_EMPTY`（ADVISORY）。发版与归档门禁由“逐卡人工核定”改为可执行预检，发布范围仍由人工确认；该参数为可选项，不改变默认门禁，也不在初始化或升级中运行。
- `--mode init` 新增 `TOOL_VERSION_DRIFT`：已安装 `scripts/adflow_verify.py` 的版本须与 `docs/index.json.adflow_version` 一致，避免升级后项目仍运行缺少新门禁的旧校验器。
- 新增 ADVISORY 诊断：`DEP_NOT_READY`（任务已 `in_progress` 但前置未 `completed`）、`ARCHIVE_UNREGISTERED`（归档卡未经现行总账路由）、`TAG_DUPLICATE`（`AGENTS.md` 含多个版本不同的初始化标签）、`PLACEHOLDER_UNRENDERED`（初始化后元数据仍为 `MyProject` / `YYYY-MM-DD`）。均不改变退出码。
- 卡片节点回执：`scripts/adflow-verify --card <卡号> --receipt` 在状态同步后执行完整复核（退出码语义不变），按固定格式输出 Markdown 回执——标题（`from → to`）、批次/分支/设计行、验收表，以及「门禁」「同步」「人工」「驳回」「改动」事实行全部取自卡片与本次复核，执行者只填写「未覆盖」「需要你」。AGENTS 模板新增二.3 规定请求人工确认、`verified`、`closed`、`completed`、`rejected` 各节点统一转交该回执，C/T 卡池 README、文档中心与 SOP 的“同步后复核”一步改用此命令。`--record` 预检时额外记录 `gate.from_status`，回执据此显示真实发生的状态转换。
- 技能与 workflow 明确模板占位符渲染契约：项目名与元数据日期在初始化时填写真实值，正文格式示例保留占位符，升级保留既有项目名与创建日期。

### Changed

- AGENTS 模板、归档 README、文档中心、任务 README 与发版归档 SOP 的发版顺序统一为“收口 → `--release` 批次预检 Exit 0 → 归档移动 + 总账更新 → 复核 Exit 0 → 打 Tag / CHANGELOG 定稿”；修正任务 SOP 与发版归档 SOP 中“先打 Tag 再归档”的旧顺序。
- 升级刷新归档 README 时保留项目的归档批次清单及勘误登记。
- 样例对齐现行模板：变更卡与任务卡补齐 `version`、`sync`、`gate` 并在收尾回调中运行校验器，移除清空 `local/` 测试数据的破坏性回调；设计样例改为四章结构与英文元数据，改经变更总账查询历史卡，不再直接链接会随归档移动的卡片文件。新增测试保证样例字段集合与模板同步。

### Fixed

- 里程碑成员判定兼容 `milestones[].tasks` 清单、任务卡中的里程碑 ID、标题及带归档后缀的标题，修复 `MILESTONE_STATUS_DRIFT` 漏报；区分 `M1` 与 `M10`，诊断按任务号稳定排序。此修复在 v1.4.0 标签之后合入，本版首次随正式发布交付。
- 归档扫描通过卡号文件名或 `id` 识别缺少 `status` 的卡片，以 `JSON_TYPE`（Exit 4）报告，不再静默跳过；总账快照和非卡片报告仍不受检。
- 初始化占位符检查仅匹配字符串元数据，避免对象或数组字段触发 `TypeError`，保持占位符诊断的 `ADVISORY` 口径。
- `changes` / `tasks` 与既有 `rejections` 一同校验为对象数组或 null；非法类型返回 `JSON_TYPE`（Exit 4），不再使节点回执崩溃或静默丢弃内容。
- 修复 `ARCHIVE_NON_TERMINAL` 漏检：此前只检查经总账路由的归档卡，绕过总账直接放入 `docs/archive/<version>/{change,task}/` 的非终态卡仍保持 Exit 0。现增加归档目录物理扫描（跳过总账快照 `index.json` 与非卡片资料），与总账路由同口径判定。
- 修复 `CHANGELOG_LINK_MISSING` 漏报：此前以子串匹配卡号，CHANGELOG 模板注释中的语法示例 `C001` 会让首张 C 卡永远“已互链”，`C0011` 也会误命中 `C001`。现忽略 HTML 注释并按整词匹配。
- 修复零沉淀检查漏报：卡号紧邻中文（如“修复C001问题”）时 `\b` 无法识别，残留待办不被阻断。现改用 ASCII 边界匹配。
- 修复 `workflow.yaml` 状态路由：第 1 步输出状态名与第 2、3 步条件不一致（`ALREADY_INITIALIZED` 与 `ALREADY_INITIALIZED_UP_TO_DATE`；`NEEDS_UPGRADE` 及版本冲突状态会落入迁移确认与快照步骤）。迁移确认与隔离快照现仅作用于 `ONGOING_*` 状态，并补齐 `VERSION_NEWER` / `VERSION_CONFLICT` 状态。

## [1.4.0] - 2026-10-14

### Added

- 新增发版与归档门禁（INV_RELEASE_ARCHIVE_GATE）：打 Tag、发布或移卡入归档前，本发布批次 C 卡须全部 `closed`、T 卡须全部 `completed` 且普通校验 Exit 0；严禁非终态卡进入归档区，明确「收口 → 校验 Exit 0 → 归档移动 + 总账更新 → 复核校验 Exit 0 → 打 Tag / CHANGELOG 定稿」顺序；Exit 4 期间禁止发布、归档与主干合入。规则写入 AGENTS.md 模板、归档 README 与发版归档 SOP。
- 校验器新增 `ARCHIVE_NON_TERMINAL` 确定性违规（Exit 4）：归档区卡片状态非 `closed`/`completed` 即阻断，补齐归档前置自 v1.1.0 起仅存在于文本的门禁覆盖。该提升为记录在案的适用性/迁移决策：存量项目升级后，历史冻结非终态卡会暴露为 Exit 4，属预期暴露而非升级引入的故障；按归档 README「历史批次账实修复」流程人工处置，升级只报告不改写。
- 校验器新增 `MILESTONE_STATUS_DRIFT` 旁路诊断（ADVISORY）：里程碑标记 `completed` 而成员任务未完成时报告，不影响退出码；list 型里程碑结构（无状态字段）自动跳过。
- 新增归档批次账实不符修复 SOP（异常流手册第四节 + 归档 README「历史批次账实修复」，随升级分发到已初始化项目）：盘点暴露 → 人工三口径处置（补收加豁免标注 / 回迁活跃区 / 废弃注明理由，严禁伪造证据字段）→ 派生矛盾修正 → 勘误登记 → 治理修复建卡 → 复核恢复 Exit 0。

### Changed

- 修正发版归档 SOP 与归档 README 中「归档前普通校验 Exit 0」的过度承诺：非终态活跃卡没有状态前置要求，Exit 0 不证明批次全部终态；归档前须逐卡核定，归档后复核须再次 Exit 0。
- AGENTS.md 模板补充发布、归档与主干合入的阻断条件与操作顺序；推送、部署仍需独立授权，发版紧迫性不扩大权限。

### Fixed

- 修复发布未受门禁约束即移动卡片、导致非终态卡冻结进归档区的账实不符漏洞：此类"卡片与总账一致但状态非终态、gate 与 sync.commit 全部缺失"的历史事故，此后在归档复核中即被 `ARCHIVE_NON_TERMINAL` 阻断，不再静默保持 Exit 0。
- 修正 `MILESTONE_STATUS_DRIFT` 的成员判定：此前只把任务卡 `milestone` 字段与里程碑 ID 精确比对，凡该项目把里程碑标题（或带“(已发版归档)”一类后缀的标题）写入该字段，诊断即静默漏报。现改为解析 `milestones[].tasks` 成员清单，并接受里程碑 ID、标题与去后缀标题三种别名；前缀匹配限定在整词边界（`M1` 不误匹配 `M10`），输出按任务号排序稳定。新增 4 项回归用例覆盖真实登记形态、跨里程碑误配与成员全完成时的静默。

## [1.3.0] - 2026-10-13

### Added

- 新增 JSON 代码编写规范及 Python、Go、JavaScript、TypeScript、Java、Shell、C++、Rust 语言模板，保留 Google 与 Rust 官方来源。初始化可多选或只用通用规则，生成 `docs/standards/coding.json` 并关联 README、AGENTS 与顶层索引。
- 编码规范沿用项目已有工具配置，升级保留既有规范内容；初始化校验核对已登记文件及 JSON 可读性，兼容未安装该文件的旧项目，不新增格式门禁、审批或日常命令。

### Changed

- 将代码规范与 C/T 卡片模板集中到 `docs/standards/`，代码规范及 workflow 执行说明使用英文，其他模板保留中文正文与原有英文字段；扩充命名、注释、API 文档、错误处理和测试要求，补充各语言的文档格式。旧项目路径保持只读兼容，明确同步时保留自定义规则与历史记录。
- 统一全部 10 个 README 模板的用途、入口、规范和执行指引；公共约定集中说明，C/T 收口、待办移出与按批次归档保持可独立执行。
- 设计正文大纲统一为四章，明确批准规则、实现事实与验收证据的关系；校正路径、元数据和资源边界，环境入口改为分级处理说明，不新增治理状态、审批或日常命令。

### Fixed

- 修正英文化范围：恢复 README、AGENTS、设计大纲、指南、索引及卡片说明的原有语言；保留 `docs/standards/` 路径与详细编码要求，注释语言遵循项目约定。
- 修复归档任务依赖解析、索引登记卡丢失漏检和按轨状态校验，保持原有卡片状态与命令。
- 修复批量 `--record` 失败后的门禁自锁：重评本次记录卡的真实前提，保留全局违规阻断及只读门禁追责。
- 补齐 C/T 模板发布批次与 T 卡提交字段，将驳回、Hotfix 和编号冲突说明放入已有日常规则。
- 同版本退出前核对安装完整性，未完成时续做缺失步骤；保护根目录构建输入，保留无标准标题的原 Agent 规则并统一旧入口。
- 用现有 T 卡说明批准设计的实现进度，不新增基线体系、卡片状态、审批或日常步骤。
- 规范升级流程明确物理删除旧路径模板（`docs/devel/change/template.json` 与 `docs/devel/task/template.json`）；启用 `standards` 规范后禁止旧模板残留（`LEGACY_TEMPLATE_EXISTS` 门禁），消除双份模板歧义。

## [1.2.0] - 2026-10-10

### Added

- 标准库校验器 `scripts/adflow-verify`：按活跃卡片状态检查设计挂接、证据字段、提交祖先、索引、零沉淀和依赖等已覆盖前提；提供初始化骨架检查 `--mode init`、结构化输出 `--json`、观察模式 `--warn-only` 与真实结果回写 `--record`，不安装 Git hook 或外部 CI。
- 目标状态预检 `--card ID --to STATE`：在内存检查 `verified`、`closed` 或 `completed` 的前提，可仅回写指定卡的 `gate`；不修改卡片或索引状态，全局问题仍参与结果判定。
- `ADVISORY` 旁路诊断：报告缺失设计主题、依赖环路和终态验收项未全为 `true`，不改变退出码，不追溯提高旧项目硬门槛。
- 隔离工程夹具下的 CLI 回归测试，覆盖旧版兼容、只读预检、指定卡回写、违规记录及项目内工具独立运行。

### Changed

- 保留一次初始化、按需升级和日常独立治理；日常使用目标项目内的规则、模板、索引与工具，无需技能源目录。不新增技能子命令、卡片状态或审批阶段。
- 初始化、升级和收口步骤接入校验器；C/T 模板增加 `gate` 与收尾检查，升级刷新工具副本但不改写已有业务卡片、待办、索引登记和 `gate`。
- 区分授权、当前阶段步骤与来源资料；明确已捕获快照只读、升级使用独立快照，初始化保护既有 `local/`，后续授权构建、测试和部署可写入对应产物及报告。
- 涉及已有实例的操作优先参考部署报告并核对运行态，报告缺失或漂移时结合指南排查；纯单元测试不依赖部署报告。
- 在既有节点内执行生成、机械与语义评估、局部修复和重验，最多 3 轮，相同阻断连续两次则汇报；不承诺固定 Token 或延迟收益。
- README 补齐 1.2.0 改进、首次初始化、日常使用、版本路由、校验命令、退出码和能力边界；发布记录统一版本链接与分类。

### Fixed

- 初始化与升级在创建备份前，确保目标项目根 `.gitignore` 排除 `_adflow_backup/`，保留已有规则并避免重复追加；校验忽略效果，单独报告已被 Git 跟踪的备份。
- 修复重复卡号被字典覆盖而漏检的问题，并将全局或其他卡的违规计入完整检查的回写结果，避免局部 `gate` 错记通过。
- 修复 `--warn-only` 将硬违规误报为 Exit 0 的情况；降级观察存在违规时返回 6，禁止与正式 `--record` 合用。
- 校验器兼容任务索引的 `tasks` 与既有 `cards` 字段，不迁移旧数据；初始化索引、设计矩阵和待办表不再预登记示例事项。
- 修复 `workflow.yaml` Step 7 的 `execution_rules` YAML 序列格式。
- 统一初始化清单为 23 个治理文件（含 10 个目录 README）加 2 个工具文件，修正旧字段、步数和目录说明。

## [1.1.0] - 2026-09-24

### Added

- 23 个标准化治理文件，覆盖文档中心、静态资源、操作指南、设计基线、C/T 卡片、待办、环境治理与历史归档。
- 环境与缓存治理目录 `docs/devel/env/`，提供环境清单、分级清理指引和依赖恢复步骤。
- C/T 卡片模板中的 `branch`、`precheck` 与 `callback.before/after` 字段，用于声明执行分支、已完成性预检与准备、收尾命令。
- `$ad-flow`、`/ad-flow`、`ad-flow`、`adflow` 及明确初始化意图等技能入口。
- 存量文档隔离备份与设计基线重构流程：保留旧资产，依据旧文档和源码生成系统总体设计及模块设计。

### Changed

- 移除根目录 `adflow.config.json`，治理元数据统一存于 `AGENTS.md` 初始化标签与 `docs/index.json`。
- 规范要求 `design_doc` 指向真实设计正文及匹配的 `@topic`，禁止使用目录 `README.md` 代替设计文档。此版本尚未包含后续加入的可执行校验器。
- 规范要求将构建产物、运行数据及实测报告收拢至 `local/`，避免生成物进入源码和 Git。
- 再次调用技能时按目标版本同步项目规则、目录 README 与卡片模板，并保留已有业务设计、卡片及自定义规则。

[Unreleased]: https://github.com/4everSivan/ad-flow/compare/v1.12.0...HEAD
[1.12.0]: https://github.com/4everSivan/ad-flow/compare/v1.11.0...v1.12.0
[1.11.0]: https://github.com/4everSivan/ad-flow/compare/v1.10.1...v1.11.0
[1.10.1]: https://github.com/4everSivan/ad-flow/compare/v1.10.0...v1.10.1
[1.10.0]: https://github.com/4everSivan/ad-flow/compare/v1.9.0...v1.10.0
[1.9.0]: https://github.com/4everSivan/ad-flow/compare/v1.8.1...v1.9.0
[1.8.1]: https://github.com/4everSivan/ad-flow/compare/v1.8.0...v1.8.1
[1.8.0]: https://github.com/4everSivan/ad-flow/compare/v1.7.0...v1.8.0
[1.7.0]: https://github.com/4everSivan/ad-flow/compare/v1.6.0...v1.7.0
[1.6.0]: https://github.com/4everSivan/ad-flow/compare/v1.5.0...v1.6.0
[1.5.0]: https://github.com/4everSivan/ad-flow/compare/v1.4.0...v1.5.0
[1.4.0]: https://github.com/4everSivan/ad-flow/compare/v1.3.0...v1.4.0
[1.3.0]: https://github.com/4everSivan/ad-flow/compare/v1.2.0...v1.3.0
[1.2.0]: https://github.com/4everSivan/ad-flow/compare/v1.1.0...v1.2.0
[1.1.0]: https://github.com/4everSivan/ad-flow/releases/tag/v1.1.0
