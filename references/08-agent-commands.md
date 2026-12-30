# 08 - Agent Command Surface

The human speaks natural language. The agent runs these commands itself, never asks the human to type them or remember flags, and reports the outcome in natural language plus the fixed receipt. Do not hand the human this command list.

Run everything from the target project root with the installed `scripts/adflow-verify`. This file maps situations to commands. The write protocol behind them (what may be written, when a write is refused, how to recover) lives in one place, the installed documentation center: [写入与交接](../templates/docs/README.md.tpl#5-写入与交接).

## Read-only

| Situation | Command | Use of the output |
|---|---|---|
| Process or installation check | `--json`, `--mode init --json` | Read `findings[].code`, `msg` and `hint`; group by `summary.codes`; fix the root cause the hint names. `--json --compact` keeps counts and shows one sample per group |
| Unfamiliar code | `--list-checks [--check-code CODE] --json` | Severity, meaning, default fix, and `blocks_sync`: whether the finding also refuses this card's `--sync`. This catalog is the authority; do not restate it in prose |
| Pick up or inspect a card | `--context ID`, `--resume ID`, `--review ID [--base REF]` | Compare with the real branch, worktree and diff. `reasons` block the phase, `notes` only inform, `changed_since_test` names the files that made the test stale |
| Choose work, report progress | `--ready`, `--board` | Suggestions, not closure or release checks |
| Find a topic | `--topic NAME [--scope active\|history]` | `active` reads live ledgers and active card files only; `history` reads batch ledgers and legacy routes, never archived card bodies; without `--scope`, the full result with ordinary exit semantics |
| Need only a card number | `--next-id change\|task` | A suggestion, never a reservation |
| Before archiving or tagging | `--release VERSION` | Exit 0 is required. Opt-in and read-only; never run during initialization or upgrade |
| Card checkpoint | `--card ID --receipt` | Forward the fact rows verbatim, even on failure; fill only 未覆盖 and 需要你 |
| Trial observation | `--warn-only` | Downgrades ERROR to WARN; never passing evidence |

For explicitly scoped batch receipts use `--card T01,T02 --receipt`. See [scheduling and acceptance](../templates/docs/devel-README.md.tpl) for the requires, integration and rejection inputs. Record separate handoffs and confirmations per card. Bind the tested combination before requesting confirmation. A new integration run retires the previous confirmation. Retrying the same binding keeps it.

## Writes

Before A6, use the [discussion and batch contract](../templates/docs/design/README.md.tpl). The plan rechecks design content on apply. A missing branch defaults to the actual local branch where available.

| Situation | Command | Before and after |
|---|---|---|
| Create a card | `--scaffold new-card --plan --track change\|task --design-topic NAME --title TEXT --card-version VER --branch NAME [--design-doc PATH] [--todo TEXT] [--milestone NAME] --json` | Tasks need a milestone. If `executable` is `false`, supply `missing` and clear `blocked_by`, then plan again |
| Create a small-change card | Add `--light`, omit the topic | Only within the [light-card conditions](../templates/docs/change/README.md.tpl#轻量卡). If the human asked to see the result first, wait for their confirmation before closing. Closing measures the real commits: a design edit is refused, and more than 100 lines, counted together with unsigned light cards on the same branch, needs the human's confirmation |
| Apply the plan | Same inputs, `--plan` replaced by `--apply PLAN_ID`; several cards with `--batch FILE` | Only when `executable` is `true`. Confirm with `applied`, then fill the business fields. Never hand-copy a template, hand-edit a ledger entry or delete a todo row the plan describes |
| Take or return a card | `--card ID --claim NAME`, `--unclaim NAME` | Confirm with `updated`, also on Exit 6. Read `notes`. Later writes on an owned card need `--actor NAME`. Ownership is coordination, not permission |
| Save a handoff, bind a test run | `--card ID --checkpoint FILE` | Bind each passing run with `evidence_run_id`; changed code, checks or evidence need a fresh run. Returns the updated receipt directly |
| Move a card to its next state | `--card ID --to STATE --sync` (or `--record` first) | `--sync` runs target preflight internally, writes the real gate, state and seal atomically, and returns the receipt. Needs Exit 0, current evidence and, except for small light cards, this round's human confirmation. A check that cannot be met now stays `false` with its `gap` reason, for the human to accept. A refusal lists every gap |
| Stop pursuing a card | `--card ID --cancel REASON --confirm-quote "USER WORDS"` | The human decides. The ID stays reserved |
| Card commit lost to a squash or rebase | `--card ID --relink COMMIT [--confirm-quote "USER WORDS"]` | The finding names a candidate commit. Run it once per card and keep the source branch until all are linked. The quote is needed only when the tool cannot match the changes; the human must have looked at the merged result |
| Interrupted write | `--recover DIGEST [--rollback]` | Inspect the manifest first. If the original preconditions changed, restore the inputs or roll back only that operation |

## Maintenance

| Situation | Command | Rules |
|---|---|---|
| Check for a stable release | `--check-update [--force] --json` | Ordinary checks share a 24-hour user cache; `--force` bypasses only that cooldown; `ADFLOW_NO_UPDATE_CHECK=1` disables probes. On `UPDATE_AVAILABLE` report the current version, the available version and the link. An `error` is not proof of being current |
| Upgrade | `--upgrade VERSION --confirm-quote "USER WORDS" --json` | See [upgrade](10-upgrade-and-cleanup.md) |
| Clean caches | `--clean [--target cache] --json` | Only on request, never as part of other work. Backup and `local/` follow the [two-step cleanup](10-upgrade-and-cleanup.md#protected-cleanup) |

## Rules

- `hint` is the default repair path. When it points to human evidence, historical archives, real commits or existing assets, follow the named SOP or ask the human. Never rewrite evidence.
- Never write a final state, a gate or a seal by hand. Final states come from `--sync` and `--cancel` only.
- Exit 0 means the covered structure passed, not that behavior was tested or accepted. Exit 4 blocks. Exit 6 needs judgment and is not a pass for closure. The exit code describes the whole project; `applied` and `updated` tell whether this write happened.
- Run no daily writes during initialization or upgrade.
