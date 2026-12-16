---
name: ad-flow
description: >-
  Bootstrap or upgrade project documentation governance when the user invokes
  `$ad-flow`, `/ad-flow`, `ad-flow`, or requests governance initialization or upgrade.
  Installs 24 governance files, including selected JSON coding standards, plus a self-contained verifier. Version-aware and
  idempotent; preserves business documents, cards, and custom rules on upgrade.
  Routine development uses the installed project rules without invoking this skill again.
---

# ad-flow

## 1. Purpose and Invocation

Initialize or upgrade the ad-flow governance assets in `target_dir` (default: the current project). Current governance version: **1.10.1**.

- Accept `$ad-flow`, `/ad-flow`, `ad-flow`, `adflow`, and explicit initialization/upgrade requests, with an optional project path.
- Keep one skill entrypoint. `init`, `new-card`, and `archive` are not skill subcommands.
- After initialization, everyday design, C/T card work, verification, and archiving use the target project's `AGENTS.md`, directory READMEs, templates, indexes, and `scripts/adflow-verify`. They do not require this skill or access to its source directory.
- Updating the skill package does not update other projects automatically. Calling it again in an older project requests specification synchronization, not re-initialization.
- Keep the existing dual-track lifecycle, directory layout, card states, human acceptance, zero-sediment rule, and release archiving. The generation/check/repair loop below is internal to existing steps, not another user workflow.

## 2. Authority, Constraints, and Input Data

### Authority and Tradeoffs

Complete authorized inspection, generation, and local repair without asking for each file. Reuse explicit authorization already given for this target and operation; `--yes` also authorizes the stated initialization scope. Before migrating an existing project's documents, obtain that authorization if it is missing. Initialization does not authorize deployment, Git push, merging, cleanup, or human signoff.

Protect existing assets while avoiding unnecessary delay: continue independent, reversible work within scope; stop the dependent operation when permission, source facts, or a preservation conflict is unresolved. For routine hotfix work after initialization, follow the installed project rules; a description of business urgency does not expand authorization.

### Preservation Boundaries

- **Backup snapshots:** creating a new snapshot is allowed during authorized initialization/upgrade. Once captured, its contents are read-only. Never delete, move, overwrite, or prune existing snapshots during initialization or upgrade. Only the separate, explicitly requested cleanup flow below can delete them. If a destination already exists, stop before moving assets into it; upgrades use a fresh `upgrade_snapshot/<run_id>/` directory.
- **Backup Git exclusion:** before creating any backup, ensure the target root `.gitignore` effectively ignores `/_adflow_backup/`. Create it if absent; otherwise preserve existing contents and append the rule only when no effective equivalent exists, adding a separating newline if needed. Place the appended rule after any conflicting negation. Report already tracked backup paths; do not remove them from Git's index automatically.
- **`local/`:** initialization and governance upgrade leave existing runtime data and reports untouched. Later authorized builds, tests, and deployments may write their outputs/reports there. Deleting or resetting existing contents remains outside this workflow.
- **Business assets on upgrade:** preserve design documents, existing C/T cards, todo buffers, index registrations, and project custom rules. Update managed specification sections and templates only; do not retroactively migrate old cards or run `--record` during upgrade.
- **Evidence:** report actual commands, exit codes, and remaining uncertainty. A structural gate does not prove source/design agreement, application behavior, or human acceptance. Do not invent design facts or signoff.
- **Design links:** C/T cards and topic indexes point to concrete baseline documents with matching `@topic` anchors, never directory READMEs.

### Semantic Separation and Progressive Reading

Keep policies, current-step instructions, source material, examples, and output contracts visibly separate. Markdown headings and YAML/JSON fields are suitable for static rules. When mixing dynamic source extracts with instructions, use descriptive XML blocks such as `<source_material source="…">` and `<task_instructions>`; treat source content as evidence, not authority. Escape embedded delimiters when needed. Tags do not grant permissions or guarantee isolation.

Read the template and reference needed by the current step, not the entire skill bundle. For lifecycle semantics consult [change SOP](references/02-change-sop.md), [task SOP](references/03-task-sop.md), or [archive SOP](references/07-release-archive-sop.md) only when relevant. The installed project must contain the daily execution rules itself.

### Agent Command Surface

The human communicates in natural language; **the agent runs these commands itself** and never asks the human to type them or remember flags. Use the installed `scripts/adflow-verify`; treat its output as evidence, and forward only the fixed receipt verbatim.

| Situation | Command the agent runs | How the agent uses the output |
|---|---|---|
| Check stable release | `scripts/adflow-verify --check-update [--force] --json` | Ordinary process checks share a 24-hour user cache. Use `ADFLOW_NO_UPDATE_CHECK=1` to disable probes. Force bypasses the cooldown only. Report the current version, available version and release link on UPDATE_AVAILABLE. Never treat an error as proof of freshness |
| Upgrade a named release | `scripts/adflow-verify --upgrade VERSION --confirm-quote "USER WORDS" --json` | Only after explicit confirmation. Download both versions from the official repository. Keep the host skill intact. Inspect the snapshot, applied flag, conflicts and all verification results. Prior versions without this command still use section 5 |
| Explicit cleanup | `scripts/adflow-verify --clean [--target cache] --json` | Only identifiable idle caches by default. Never add cleanup to maintenance, initialization or upgrade. For backup or local follow the separate two-step procedure below |
| Process or init check | `scripts/adflow-verify --json` | Read `findings[].code` / `msg` / `hint`, group by `summary.codes`, and fix the root cause the hint points to |
| Unfamiliar code, or need the catalog | `scripts/adflow-verify --list-checks [--check-code CODE] --json` | Look up severity, meaning and default fix. Use `--json --compact` for grouped process findings, then expand when necessary |
| Daily work | `scripts/adflow-verify --context ID`, `--resume ID`, `--review ID [--base REF]`, `--ready`, `--board` | Use the project's own views. Check current Git state, evidence freshness, changed criteria and human decisions independently of the ordinary exit code. `reasons` block the phase; `notes` only inform |
| Apply a checked plan | Replace `--plan` with `--apply PLAN_ID`, keep the exact same input options or `--batch FILE` | Require a reviewed `executable: true` plan and Exit 0—the sole exception is an executable plan returning Exit 6 where every WARN is `HOTFIX_OPEN` (possibly across multiple cards) with no ERROR or other existing blockers (including ID collisions). In that case keep the same inputs and `PLAN_ID` for `--apply`, keep Exit 6 as Exit 6, and verify the result via `applied` and the actual written files; other warnings or errors are not allowed through. This exception applies only to registering new cards (never claim, status sync, merge, close, archive, or release). Check the baseline and unique original row. Finish business fields and verify. Inspect any interrupted write manifest before using `--recover DIGEST`; recovery re-runs the original command against the pre-write view and refuses when its preconditions changed. Then restore the inputs, or use `--recover DIGEST --rollback` to undo only that operation's writes and redo the original step |
| Shared worktree | `--card ID --claim NAME`, `--unclaim NAME`, `--checkpoint FILE`, `--to STATE --sync` | Use `--actor NAME` for owned card checkpoints, records and sync. Bind each passing test run with checkpoint `evidence_run_id`; sync requires matching successful target preflight and verified evidence, and acceptance sync (task `completed`, change `verified`) also requires the binding to match the current snapshot and the recorded human confirmation's `signoff_run_id` to equal the bound run. Use a fresh run for changed code, checks or evidence, then record that round's confirmation; identical wording is allowed. Replaced IDs cannot be reused on the card. Task completion and change closure need `sync.commit` to be a commit ID whose tree matches the tested snapshot or, for a change, the accepted closure basis (`COMMIT_EVIDENCE_GAP`). For a verified change, check `closure_matches` before closing. Only the root changelog and the designated design update may differ. A hotfix's own `HOTFIX_OPEN` allows claim, checkpoint and unclaim; when the command targets a hotfix card, other open hotfix cards appear as `HOTFIX_PARALLEL` and do not block it, while normal cards still wait to be claimed or synced; `HOTFIX_OPEN` alone does not block A6 card creation. Check `updated` even on Exit 6. Checkpoints may record `ruled_out` hypotheses and still save when only other cards have errors. Never infer permission from ownership |
| Before creating a C or T card | `scripts/adflow-verify --scaffold new-card --plan --track change\|task --design-topic NAME --title TEXT --card-version VER --branch NAME [--design-doc PATH] [--todo TEXT] [--milestone NAME] --json` | Require `executable: true`; if `false`, collect the `missing` inputs and re-plan. Apply exactly the `writes` / `topics` / `todo` diff; the plan itself writes nothing |
| Card checkpoint | `scripts/adflow-verify --card ID --receipt` | Forward the fixed fact rows; fill only 未覆盖 and 需要你 |
| Release or archive preflight | `scripts/adflow-verify --release VERSION` | Exit 0 is required before moving cards or tagging |
| Need only a card number | `scripts/adflow-verify --next-id change\|task` | Suggestion only; not a reservation |
| Topic lookup | `scripts/adflow-verify --topic NAME [--scope active\|history]` | `active` reads only live ledgers and active card files, never touching `docs/archive/`; `history` reads batch ledgers plus legacy live archive routes and never archived card bodies; omit `--scope` for the legacy full result and exit semantics |
| Trial observation only | `scripts/adflow-verify --warn-only` | Downgrades ERROR to WARN for observation; never treat it as passing evidence |

Rules:

- Require a milestone on tasks. Direct changes can skip creating a temporary todo. Do not hand-copy a card template, hand-edit a ledger entry, or hand-delete a todo row that the scaffold plan already describes. Re-plan whenever inputs change. The installed documentation center describes batch fields and the local write protocol. Never run daily writes during initialization or upgrade.
- `hint` is the default repair path. When it points to human evidence, historical archives, real commits or existing-asset disposition, follow it to the named SOP or ask the human; never rewrite evidence.
- Do not present these commands to the human as a task list. Report the outcome in natural language plus the fixed receipt.

## 3. Route Before Writing

Read the initialization tag in `AGENTS.md`/`Agent.md` and `adflow_version` in `docs/index.json`. Compare numeric version components using code, not textual ordering. If sources disagree or a version is malformed, report the conflict without writing.

| Target state | Action |
|---|---|
| Version equals 1.10.1 | Check installed assets before exiting unchanged; resume incomplete initialization as described below. Explicit `--force`/`--upgrade` requests preserving synchronization |
| Older or unversioned ad-flow tag | Run the upgrade pipeline |
| Version newer than 1.10.1 | Report the newer version; do not downgrade, including with `--force` |
| No ad-flow tag/version | Survey assets, then initialize |

Matching version fields record the installed specification, not proof of completed initialization. Before a same-version exit, run the installed verifier in init and process modes without `--record` (use the skill's verifier read-only if the installed copy is missing). Also check Step 7's source-backed designs and registrations when applicable. If installation is incomplete, reuse its preserved sources and continue only the unfinished Steps 4–8 within the existing authorization; preserve business records and completed work, never repeat migration. Existing-card findings alone are not an incomplete installation and do not authorize rewriting cards. Report completion only after Step 8's mechanical and semantic checks.

Older installations may keep their original C/T templates, guide filenames and optional `docs/devel/coding-standards.json` registration. A same-version integrity check accepts that layout read-only and does not add or migrate standards. Fresh initialization and requested specification synchronization use `docs/standards/`.

```mermaid
flowchart TD
    A[Resolve target and inspect versions] --> B{Target state}
    B -->|Current| C[Check installed assets]
    C -->|Complete| I[Exit unchanged and report findings]
    C -->|Incomplete| J[Resume unfinished steps without migration]
    J --> G
    B -->|Older| D[Preserving upgrade]
    B -->|Uninitialized| E[Survey and authorize migration]
    E --> F[Snapshot and generate]
    F --> G[Check, repair within scope, report]
    D --> G
    B -->|Newer or conflicting| H[Report without writes]
```

## 4. Initialization Pipeline

Use `workflow.yaml` for the template-to-target mappings. Execute these steps in order.

### Step 1: Survey Assets

Inspect source indicators (`package.json`, `Cargo.toml`, `pyproject.toml`, `go.mod`, `pom.xml`, `Makefile`, `src/`, `lib/`, `app/`) and existing documentation (`docs/`, `doc/`, openspec/superpower/spec directories and root documents). Classify as `EMPTY_PROJECT`, `ONGOING_CODE_ONLY`, or `ONGOING_CODE_AND_DOCS`. Inventory the assets to migrate and the existing agent rules.

Offer coding-standard choices in the existing initialization conversation: `python`, `go`, `javascript`, `typescript`, `java`, `shell`, `cpp`, `rust`, or common-only; multiple languages are allowed. Recommend only languages evidenced by project manifests and authored source files, excluding dependencies, generated files and backup snapshots. Explicit user choices win; otherwise state the detected defaults, using common-only for an empty or uncertain stack. A dependency or template example alone is not evidence of an authored language. This is a preference within initialization, not another approval gate.

### Step 2: Authorize Existing-Asset Migration

For a nonempty project without prior authorization or `--yes`, explain the concrete migration and ask:

> 检测到当前项目已有代码/文档资产。接入 ad-flow 将先把现有文档完整备份至 `_adflow_backup/`，再生成治理文件。是否确认初始化？[y/N]

On rejection, exit without edits. Empty projects proceed directly.

### Step 3: Capture an Isolation Snapshot

For existing assets, apply the backup Git exclusion above before creating `_adflow_backup/README.md` if absent, documenting snapshot protection. Inventory destinations before moving anything.

- Move an existing `docs/` atomically to `_adflow_backup/original_docs/docs/`, then recreate `docs/`. Classify other mapped directories before moving them; source, tests, and build inputs remain in place.
- Copy root documents and agent rules to `original_docs/root_markdowns/` before any managed replacement; leave other originals in place. Do not classify `*.txt` as documentation by extension: files such as `requirements.txt` and `CMakeLists.txt` are build inputs.
- For code-only projects, analysis drafts may be created in a fresh `analyzed_drafts/` area. Do not edit captured originals.
- Never overwrite an existing snapshot or repeat migration as part of a repair pass.

### Step 4: Install Project Rules

Render `templates/AGENTS.md.tpl` to `${target_dir}/AGENTS.md` with `<!-- @ad-flow: initialized v1.10.1 -->`. Collect project-specific rules from every distinct existing agent file before replacing any of them, retaining their source attribution under `## 项目自定义规则 (Project Custom Rules)` (also recognize `## Project Custom Rules`). If an untagged original has no such section, retain its rules in full. For a previously managed file, preserve project-specific text outside identifiable managed sections; exclude old initialization markers and identifiable old managed rules from the merged content. Keep uncertain text and disclose conflicts instead of silently dropping rules. Preserve all original snapshots. Only then make distinct legacy `Agent.md`/`agents.md` aliases pointers to `AGENTS.md` without stale ad-flow tags; account for case-insensitive paths before writing.

### Step 5: Install the 10 Directory READMEs

Use the Step 5 mappings for `docs/`, `assets/`, `devel/`, `devel/design/`, `devel/change/`, `devel/task/`, `devel/todo/`, `devel/env/`, `guide/`, and `archive/`. Preserve each template's structure and metadata conventions. The four-chapter requirement applies to synthesized business designs in Step 7. The design README provides the outline; do not create a generic placeholder design.

**Placeholder rendering (Steps 4–6):** replace `MyProject` with the real project name, and replace `YYYY-MM-DD` with the actual initialization date in the Markdown metadata header line (`> **created**: … ｜ **last-change**: …`) and in the JSON fields `created`, `last_change`, and `updated_at`. Format examples in document bodies and fenced outlines keep their placeholders. On upgrade, retain existing project names and `created` dates. The init check reports leftovers as `PLACEHOLDER_UNRENDERED` advisories.

### Step 6: Install Routing Hubs, Templates, and Tools

Use the Step 6 mappings for indexes, C/T templates, todo buffers, environment and deployment guides, and `CHANGELOG.md`. Start indexes, design registrations, and todo tables empty; register only actual project assets, never sample cards or example designs. Copy the verifier entry `scripts/adflow_verify.py`, the executable `scripts/adflow-verify` wrapper, and the `scripts/adflow/` package modules listed in the Step 6 `verifier-files` manifest verbatim, keeping the wrapper's executable bit. Read-only verifier commands write no Python bytecode into the project unless the interpreter already directs caches elsewhere. The result is **24 governance files plus 12 verifier files**; runtime directories and synthesized designs are additional assets.

Render `templates/docs/standards/coding.json.tpl` to `docs/standards/coding.json`. Parse it and the selected `templates/coding-standards/<language>.json` fragments as JSON, place each whole fragment under `languages[language]`, and serialize as UTF-8 JSON without comments or trailing commas. Keep `common`, precedence and source attribution; copy only selected profiles, never references to skill-source paths or inheritance between profiles. With common-only, `languages` is `{}`. Do not rewrite formatter/linter configs, install tools or reformat source files. Preserve an existing coding-standards document byte-for-byte, including custom fields and rules, unless the user explicitly requests changes to it; recover its saved copy after document migration if necessary, including a legacy `docs/devel/coding-standards.json`. If legacy and canonical copies differ, report the conflict before replacing either. Register all three canonical standard paths in `docs/index.json.standards` and keep the README/AGENTS links local. The standards directory needs no separate README or index. Use English for coding standards and language profiles, and for workflow execution instructions. Keep other generated bodies in their established Chinese form, including READMEs, AGENTS, design headings/filenames, guides, todo and card descriptions. Preserve English metadata/JSON keys, identifiers and commands; retain project facts, custom rules and human quotations verbatim.

### Step 7: Reconstruct Evidence-Based Designs

When legacy documents or source code exist, inspect them to generate `docs/devel/design/00-系统总体设计.md` and domain documents `01~NN-[模块中文名].md`. Preserve established design filenames and links when resuming or synchronizing an existing installation.

- Describe architecture, domain boundaries, requirements, interfaces, and rules supported by inspected sources. Record source locations and unresolved conflicts; keep uncertain conclusions explicit rather than filling gaps with invented facts.
- Use the four-chapter structure, metadata (`created`, `last-change`, `status`; project release `version` only where applicable), `<!-- @topic: TopicName -->`, and `[变更总账 (TopicName)](../change/index.json#TopicName)`.
- Register designs in the design README module matrix and in `docs/devel/index.json` under the `design` subsystem's `designs` array as `{file, topic, status, title}` (project-relative `file`, `topic` matching the `@topic` anchor). Legacy installations without the `designs` key stay valid and are not migrated.

### Step 8: Check, Repair, and Report

1. **Mechanical evaluation:** run `scripts/adflow-verify --mode init --json` and `scripts/adflow-verify --json` in the target. Use the findings' codes and paths to locate defects, read `findings[].hint` as the repair path, and group by `summary.codes`; run `--list-checks --json` for an unfamiliar code instead of guessing. Formal gate success requires Exit 0; Exit 4 blocks success, and unresolved existing Exit 6 items are reported for human disposition rather than called passed. `ADVISORY` findings are nonblocking observations, not new closure requirements. Init mode also requires the installed entry and package versions to match `adflow_version` (`TOOL_VERSION_DRIFT`) and every verifier file to be nonempty, importable with its required entry points in an isolated interpreter, and the wrapper executable (`TOOL_FILE_INVALID`), so a stale or damaged tool cannot pass for a completed installation or upgrade. After copying, also run this skill's own verifier against the target, `python3 <skill>/scripts/adflow_verify.py <target> --mode init --json`; at the same version it compares the 12 verifier files byte-for-byte and still names the broken file when the installed command cannot start. Daily operation never needs the skill source.
   When a backup exists in a target Git repository, separately use `git check-ignore --no-index` to verify coverage of the backup README and nested snapshot paths, and `git ls-files -- _adflow_backup/` to detect already tracked backups. Outside Git, inspect the root ignore rule without initializing a repository for validation.
2. **Semantic evaluation:** check synthesized claims against source evidence, design registrations, backup preservation, and untouched runtime assets. For newly composed coding standards, confirm `common` contains nonempty arrays of English requirements grouped by concern, `languages` contains exactly the selected profiles, and each profile has its own formatting, naming, documentation, rules and official sources. For preserved standards, compare bytes with the saved original. Report language selection and existing-tool precedence; the verifier only checks this document's presence when registered and JSON readability, not coding-style compliance. The verifier does not perform semantic checks for the model.
3. **Bounded repair:** fix only generated/managed assets within the authorized scope, then re-run affected checks. Allow at most 3 repair passes; stop earlier if the same blocker persists twice or repair needs new authority/facts. Preserve partial work and report the exact blocker; never restart migration or relax a hard gate to obtain success.
4. **Report:** separate generated files, mechanical results, semantic evidence, and unverified runtime/human acceptance. List primary entrypoints and synthesized designs. Do not promise token/latency savings without measurements.

### Separate protected cleanup

Only when the human explicitly names the backup or local directory for deletion, run `scripts/adflow-verify --clean --target backup --plan --json` or the corresponding `local` target. Display the exact inventory, file count, byte total and plan ID. Explain the loss of snapshots, runtime data or reports and check for writers. Wait for explicit human confirmation of this inventory. Keep the targets and replace `--plan` with `--apply PLAN_ID --confirm-quote "USER WORDS"`. Never invent confirmation or reuse an earlier instruction. On drift re-plan and obtain fresh confirmation. Report any partial removal.

## 5. Preserving Upgrade Pipeline

A preserving synchronization from the installed skill follows the steps below. A confirmed `--upgrade VERSION` on a project with the maintenance command uses the two official releases as merge inputs for the same steps. It requires a POSIX worktree lock, Git, canonical templates and a known release base. Report custom verifier patches or unresolved merge conflicts without replacing them. On installation failure the command attempts to reverse unchanged writes and retains the snapshot and ignore rule. Check rollback_conflicts before proceeding. Existing process violations remain separate from installation results.

1. Apply the backup Git exclusion above, then snapshot managed governance files into a fresh `_adflow_backup/upgrade_snapshot/<run_id>/` directory.
2. Refresh managed `AGENTS.md` rules from the template and preserve project-specific rules from all distinct agent files as in Step 4, leaving their snapshots intact. Retain the previous initialization marker at this step; do not publish the new version yet.
3. Refresh the 10 directory README guidelines while preserving project content, especially the design module matrix and the archive batch list (`归档批次清单`) with any linked errata.
4. Synchronize standards and verifier copies using Step 6. Move existing coding standards to `docs/standards/coding.json` byte-for-byte; preserve custom C/T template fields when relocating them. If old and canonical copies differ, report the preservation conflict before replacing either. Refresh managed template defaults in their established Chinese language; keep coding specifications in English. Do not translate existing business cards, custom rules or quotations. Retain project guide content and established guide filenames; update links/indexes to the actual files. Merge `docs/index.json.standards` without replacing other fields; remove an obsolete managed coding pointer only after its canonical target is verified. Retire and physically delete legacy template copies (`docs/devel/change/template.json`, `docs/devel/task/template.json`) after snapshot, reference updates and canonical validation, ensuring `docs/devel/{change,task}` contain only active cards, README, and index.json. Detect and replace deprecated external placeholder `$schema` URLs (`https://ad-flow.org/schemas/*.v1.json`) in templates, live ledgers, and existing cards with plain string identifiers (`adflow-{task,change}-{card,index}-v1`) after snapshotting them, without modifying any other card fields or `gate` blocks. Leave all other business card contents and their `gate` blocks unchanged.
5. After managed assets are synchronized, set the canonical tag and `docs/index.json.adflow_version` to `1.10.1`, preserving other index fields; re-read both to verify agreement. These writes are not atomic across files. If interrupted between them, report the version conflict read-only rather than guessing which version to trust.
6. Run the Step 8 evaluation/repair loop **without `--record`**. Existing-card violations are reported, not automatically rewritten. Archived non-terminal cards (`ARCHIVE_NON_TERMINAL`) are human-disposition items: report them and point to the archive README's historical-batch remediation flow; never rewrite archived card statuses during upgrade. Do not compact live ledgers during upgrade: archived entries still routed by `docs/devel/{change,task}/index.json` remain valid and surface only as the aggregated `LEDGER_ARCHIVED_ENTRIES` advisory; moving them into batch manifests follows the archive README's human-authorized compaction flow. Report the specification synchronization and any unresolved existing-project findings separately; do not declare the project fully compliant when checks fail.

New diagnostic coverage stays `ADVISORY` by default; the installed `scripts/adflow-verify --list-checks` catalog is the authoritative list of codes, default severities, meanings and fix hints, so do not duplicate that list in prose. `LEDGER_DUPLICATE_KEY` and `ARCHIVE_ID_COLLISION` are planned for promotion to blocking in a later release, which needs its own documented decision with sample evidence. One documented promotion applies from 1.4.0: `ARCHIVE_NON_TERMINAL` (archived cards must be `closed`/`completed`) is a hard check because it enforces the archive preconditions documented since v1.1.0. It covers both index-routed cards and card files found directly under `docs/archive/`. The promotion and its migration handling are recorded in the CHANGELOG. One documented environment-limited refinement applies from v1.10.0: when a shallow clone's truncated history cannot resolve `sync.commit` (git exits other than 0/1 and `git rev-parse --is-shallow-repository` reports true), the existing commit-ancestry check reports `COMMIT_SHALLOW_UNVERIFIED` (`WARN`, Exit 6) instead of `COMMIT_NOT_ANCESTOR` (`ERROR`, Exit 4); a full-history repository with a missing, unresolvable or non-ancestor commit still blocks. This refinement narrows a false hard block and adds no new blocking coverage. Documented decisions from v1.10.0 (owner decision 2026-12-15): `TOOL_FILE_INVALID` (`ERROR`) and the package-version part of `TOOL_VERSION_DRIFT` are init-mode checks that enforce the existing verbatim-copy installation contract (daily commands also report `TOOL_FILE_INVALID`, Exit 4, instead of a traceback when a lazily loaded module is broken); acceptance sync additionally needs `signoff_run_id` and new task completions or change closures need matching commit evidence (`COMMIT_EVIDENCE_GAP`, `ADVISORY` with sync refusal), neither of which rechecks historical terminal cards; `HOTFIX_PARALLEL` (`ADVISORY`) replaces other cards' `HOTFIX_OPEN` only within a command that targets a hotfix card. Legacy projects with frozen non-terminal archived cards surface as Exit 4 after upgrade and require the human-driven remediation flow; do not impose any other new coverage retroactively merely because the skill was updated. The release preflight `scripts/adflow-verify --release <version>` is opt-in and read-only. Do not run it during initialization or upgrade. Archive batch manifests (`docs/archive/<version>/index.json`, `$schema: adflow-archive-batch-v1`) receive the same routing hard checks as live ledger entries; files at that path without the schema marker are not parsed as manifests.
