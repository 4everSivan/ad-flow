# 10 - Preserving Upgrade and Protected Cleanup

Read this for an older or unversioned ad-flow project, an explicit synchronization request, or a cleanup request. The [boundaries in SKILL.md](../SKILL.md#2-boundaries) apply throughout.

## Two ways to upgrade

- **By command, preferred:** a confirmed `--upgrade VERSION --confirm-quote "USER WORDS" --json`. It downloads both official releases and uses them as merge inputs for the steps below. It needs a POSIX worktree lock, Git, canonical templates and a known release base, and never touches the host skill. Projects from v1.10.0 run their own `scripts/adflow-verify`. For v1.4.0 to v1.9.0, or when the installed command refuses because it mistakes the project for the skill package, run the skill's copy: `python3 <skill>/scripts/adflow_verify.py <target> --upgrade ...`.
- **By hand:** follow the steps below when the command refuses for a reason it cannot resolve, such as an older layout or a version before v1.4.0. A refusal writes nothing and names the file and the conflicting line. Fix that and retry before falling back to these steps.

Report custom verifier patches and unresolved merge conflicts without replacing them. If installation fails, the command reverses unchanged writes and keeps the snapshot and ignore rule; check `rollback_conflicts` before continuing. Judge success by `applied` and each verification result. Existing process violations are separate from installation results.

## Steps

1. **Snapshot.** Apply the backup Git exclusion, then snapshot the managed governance files into a fresh `_adflow_backup/upgrade_snapshot/<run_id>/`.
2. **Project rules.** Refresh the managed `AGENTS.md` rules from the template. Preserve project-specific rules from every distinct agent file as in [initialization Step 4](09-initialization.md#step-4-install-project-rules). Keep the previous initialization marker for now.
3. **READMEs.** Refresh the guidelines in the 10 directory READMEs. Preserve project content, especially the design module matrix and the archive batch list (`归档批次清单`) with any linked errata.
4. **Standards, templates and verifier.**
   - Move existing coding standards to `docs/standards/coding.json` byte-for-byte. If legacy and canonical copies differ, report the conflict before replacing either.
   - Refresh managed template defaults and keep custom C/T template fields. Merge `docs/index.json.standards` without replacing other fields; drop an obsolete managed coding pointer only after its canonical target is verified.
   - After the snapshot, reference updates and canonical validation, delete the legacy template copies `docs/devel/change/template.json` and `docs/devel/task/template.json`, so those directories hold only active cards, README and `index.json`.
   - Copy the 12 verifier files verbatim.
   - Keep guide content and established guide filenames; point links and indexes at the actual files.
   - Replace deprecated `$schema` URLs (`https://ad-flow.org/schemas/*.v1.json`) in templates, live ledgers and cards with the plain identifiers `adflow-{task,change}-{card,index}-v1`, after snapshotting them and without touching any other card field or `gate` block.
   - Do not translate business cards, custom rules or quotations.
5. **Publish the version last.** Set the canonical tag and `docs/index.json.adflow_version` to `1.11.0`, preserve other fields, and re-read both. These writes are not atomic across files; if interrupted between them, report the version conflict read-only instead of guessing.
6. **Check and report.** Run the [Step 8 loop](09-initialization.md#step-8-check-repair-and-report) without `--record`. Report the synchronized scope, preserved assets, results and unresolved project findings separately. Do not call the project fully compliant while checks fail.

## What an upgrade never does

- Rewrite, translate or re-gate existing cards, or run `--record`.
- Rewrite archived card states. `ARCHIVE_NON_TERMINAL` findings go to the human with the archive README's remediation flow.
- Compact live ledgers. Archived entries still routed there stay valid and show up as `LEDGER_ARCHIVED_ENTRIES`; moving them is a separate, human-authorized flow.
- Run the release preflight.
- Impose new coverage retroactively. Which rules apply to old cards is recorded in the [audit checklist](05-audit-checklist.md#四诊断目录版本兼容与校验边界).

## Protected cleanup

Only when the human explicitly names the backup or `local/` directory for deletion:

1. Run `scripts/adflow-verify --clean --target backup --plan --json`, or the same with `local`.
2. Show the exact inventory, file count, byte total and plan ID. Explain what is lost (snapshots, runtime data or reports) and check for programs still writing there.
3. Wait for explicit confirmation of this inventory. An earlier instruction does not count, and confirmation is never invented.
4. Keep the target and replace `--plan` with `--apply PLAN_ID --confirm-quote "USER WORDS"`. If the inventory changed, plan again and ask again.
5. Report any partial removal.

Cleanup never follows links and never runs as part of initialization, upgrade or other work.
