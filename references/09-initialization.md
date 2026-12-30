# 09 - Initialization

Read this to initialize a project without ad-flow, or to finish an incomplete installation. Template-to-target mappings are in [workflow.yaml](../workflow.yaml); the [boundaries in SKILL.md](../SKILL.md#2-boundaries) apply throughout. Execute the steps in order and read only the templates the current step needs.

## Step 1: Survey assets

Inspect source indicators, existing documentation, agent rule files and planning directories (lists in `workflow.yaml` Step 1). Directory names are candidates, not proof: source, tests and build or runtime inputs are not documentation, and neither is a `*.txt` file by extension (`requirements.txt`, `CMakeLists.txt`). Classify the project as `EMPTY_PROJECT`, `ONGOING_CODE_ONLY` or `ONGOING_CODE_AND_DOCS`.

Then collect what Step 2 has to show:

- **Same-name files:** every destination in the Step 4–6 mappings that already exists.
- **Documentation site:** whether something publishes from `docs/`, for example `mkdocs.yml`, `docusaurus.config.*`, `.readthedocs.yaml`, `book.toml`, `docs/conf.py`, `docs/_config.yml`, `docs/.vitepress/`, `docs/CNAME`, `docs/.nojekyll` or `docs/index.html`. Files added there may be published, and `docs/README.md` or an index page may be the site's homepage.
- **Coding standards:** `python`, `go`, `javascript`, `typescript`, `java`, `shell`, `cpp`, `rust`, `frontend`, or common-only; several are allowed. Recommend languages shown by manifests and authored source and `frontend` when the project has user-interface source, not by dependencies, generated files, backups or template examples. For frontend code, when no rule template is specified, default to the project's existing patterns and conventions. Explicit choices win; otherwise state the detected defaults, with common-only for an empty or uncertain stack. This is a preference, not another approval gate.

## Step 2: Authorize work on existing assets

Skip this for an empty project, with `--yes`, or when the user already authorized this initialization. Otherwise show the plan with real paths and ask:

> 检测到当前项目已有代码或文档。接入 ad-flow 会：
> 1. 把现有文档复制一份到 `_adflow_backup/`（不进 Git），原文件都留在原处；
> 2. 新增治理文件；
> 3. 以下同名文件会合并，保留你的原有内容：<清单，没有则写“无”>；
> 4. <检测到从 docs/ 发布的文档站点时：新增文件可能随站点发布，需要你决定是否在站点配置中排除>
>
> 是否确认初始化？[y/N]

On rejection, exit without edits.

## Step 3: Copy a snapshot

Originals stay where they are. Moving a tracked `docs/` would look like a deletion to Git and break a site that builds from it.

1. Apply the backup Git exclusion.
2. Create `_adflow_backup/README.md` if absent, stating that captured snapshots are read-only and that humans own later cleanup.
3. Copy the documentation, agent rule files and same-name files to the same relative paths under `_adflow_backup/original_docs/`, and compare every copy. Replace the first `set --` line with the confirmed paths:

<!-- @adflow:snapshot-begin -->
```sh
set -eu
set -- docs README.md
dest=_adflow_backup/original_docs
for path in "$@"; do
  if [ -e "$dest/$path" ]; then echo "snapshot already exists: $path" >&2; exit 1; fi
done
for path in "$@"; do
  mkdir -p "$dest/$(dirname "$path")"
  cp -Rp "$path" "$dest/$path"
  diff -r "$path" "$dest/$path"
done
```
<!-- @adflow:snapshot-end -->

If a destination already exists, stop; never overwrite a snapshot or repeat this step in a repair pass. For a code-only project, analysis drafts may go to a fresh `_adflow_backup/analyzed_drafts/`.

**Same-name files** are merged, never replaced:

| Existing file | Handling |
|---|---|
| `AGENTS.md`, `Agent.md`, `agents.md` | Step 4 |
| A directory README | Keep the project's title and text, then append the governance sections. Links such as `docs/README.md#5-写入与交接` must still resolve |
| `docs/index.json` or another mapped JSON file | Add the governance keys to an object without touching existing keys. If a key already has another meaning, stop and ask |
| `CHANGELOG.md` | Keep every entry and heading. An existing unreleased section in any spelling, such as `## Unreleased`, is used as is; add an empty `## [Unreleased]` only when there is none |
| Coding standards | Keep byte-for-byte (Step 6) |
| Anything under `scripts/adflow*` that is not the ad-flow verifier | Stop and ask |

If the content cannot be merged without loss, leave the file unchanged, continue independent work and ask. Change a site configuration only when the user asked for it.

## Step 4: Install project rules

Render `templates/AGENTS.md.tpl` to `${target_dir}/AGENTS.md` with `<!-- @ad-flow: initialized v1.13.0 -->`.

- First collect project-specific rules from every distinct existing agent file, with their source, under `## 项目自定义规则 (Project Custom Rules)` (also recognize `## Project Custom Rules`).
- An untagged original without that section keeps its rules in full. In a previously managed file, keep text outside the identifiable managed sections and drop old initialization markers and managed rules. Keep uncertain text and report conflicts; do not drop rules silently.
- Only then turn distinct legacy `Agent.md` or `agents.md` files into pointers to `AGENTS.md` without stale tags. Check for case-insensitive paths first, so the canonical file is not overwritten.

## Step 5: Install the 10 directory READMEs

Use the Step 5 mappings and keep each template's structure and metadata. The design README provides the outline for real designs; do not create a placeholder design.

**Placeholders (Steps 4–6):** replace `MyProject` with the project name and `YYYY-MM-DD` with the actual date in the Markdown metadata header and in the JSON fields `created`, `last_change` and `updated_at`. Examples in document bodies keep their placeholders. On upgrade, keep existing names and `created` dates. Leftovers are reported as `PLACEHOLDER_UNRENDERED`.

## Step 6: Install indexes, templates and tools

- **Indexes and buffers** start empty. Register only real project assets, never sample cards or designs.
- **Verifier:** copy `scripts/adflow_verify.py`, the executable `scripts/adflow-verify` and the `scripts/adflow/` modules in the `verifier-files` manifest verbatim, keeping the executable bit. Its read-only commands leave no bytecode in the project. The result is **24 governance files plus 12 verifier files**; runtime directories and synthesized designs are extra.
- **Coding standards:** compose `docs/standards/coding.json` from the base template with each selected profile `templates/coding-standards/<name>.json` placed whole under `languages[name]` (`frontend` uses the same `languages` map; `{}` for common-only). Write UTF-8 JSON without comments; keep `common`, precedence and sources; include no skill-source paths or inheritance between profiles. Preserve an existing coding-standards document byte-for-byte, including a legacy `docs/devel/coding-standards.json`, unless the user asks to change it; if two copies differ, report before replacing either. Do not install tools, rewrite formatter configs or reformat source.
- Register the three standard paths in `docs/index.json.standards`. The standards directory needs no README.
- **Language:** English for coding standards; Chinese for READMEs, AGENTS, designs, guides, todo and card descriptions. Metadata keys, identifiers and commands stay as they are. Keep project facts, custom rules and quotations verbatim.

**Optional CI check.** Without it nothing runs the verifier except an agent that remembers to. If the project uses GitHub Actions, offer [templates/ci/adflow.yml](../templates/ci/adflow.yml) as `.github/workflows/adflow.yml` and install it only when the user agrees. It fails on Exit 4, warns on Exit 6, and fetches full history. For another CI system, offer the same commands. It is not one of the 24 files, and later upgrades leave it alone.

## Step 7: Reconstruct evidence-based designs

When documents or source exist, write `docs/devel/design/00-系统总体设计.md` and domain documents `01~NN-[模块中文名].md` from them. Keep established design filenames and links when resuming or synchronizing.

- Describe architecture, boundaries, requirements, interfaces and rules the inspected sources support. Record source locations and unresolved conflicts, and keep uncertain conclusions explicit instead of filling gaps.
- Use the four-chapter outline from the design README, metadata (`created`, `last-change`, `status`; `version` only where applicable), `<!-- @topic: TopicName -->` and `[变更总账 (TopicName)](../change/index.json#TopicName)`.
- Register each design in the design README module matrix and in `docs/devel/index.json` under the `design` subsystem's `designs` array as `{file, topic, status, title}`. Older installations without `designs` stay valid.

## Step 8: Check, repair and report

1. **Mechanical checks.** In the target run `scripts/adflow-verify --mode init --json` and `scripts/adflow-verify --json`. Then run the skill's own copy, `python3 <skill>/scripts/adflow_verify.py <target> --mode init --json`: at the same version it compares the 12 verifier files byte-for-byte and names a broken file even when the installed command cannot start. Success needs Exit 0. Report an existing Exit 6 for human decision instead of calling it passed.
2. **Git checks.** `git status --porcelain` shows no deletion caused by this run. When a backup exists, `git check-ignore --no-index` covers the backup README and nested snapshots, and `git ls-files -- _adflow_backup/` lists backups that were already tracked; report those and do not untrack them. Outside Git, read the root ignore rule and do not create a repository.
3. **Semantic checks.** Compare design claims with their sources, design registrations, snapshot integrity and untouched runtime data. For newly composed standards, confirm that `common` holds nonempty English rule arrays, `languages` holds exactly the selected profiles, and each profile has formatting, naming, documentation, rules and official sources; for preserved standards, compare bytes. State the profile selection and that existing project tools take precedence. The verifier does not judge coding style.
4. **Bounded repair.** Fix only generated or managed assets within the authorization and re-run the affected checks, at most 3 passes. Stop when the same blocker persists twice or new authority or facts are needed. Keep partial work, report the exact blocker, and never repeat the snapshot or relax a gate.
5. **Report** generated files, merged files, mechanical results, semantic evidence and what remains unverified, separately. List the entrypoints (`AGENTS.md`, `docs/README.md`, the design README, the deployment and environment guides, `coding.json`) and any synthesized designs. Promise no token or latency savings without measurements.
