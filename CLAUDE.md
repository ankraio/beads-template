# Project Instructions for AI Agents

This file provides instructions and context for AI coding agents working on **this repo** — the beads tracker itself, not a codebase that uses one.

## Beads Issue Tracker

This project uses **bd (beads)** for issue tracking. Run `bd prime` to see full workflow context and commands.

### Quick Reference

```bash
bd-ready              # Find available work (bd ready, without loading the whole backlog)
bd show <id>          # View issue details
bd update <id> --claim  # Claim work
bd close <id>         # Complete work
```

### Rules

- Use `bd` for ALL task tracking — do NOT use TodoWrite, TaskCreate, or markdown TODO lists
- Run `bd prime` for detailed command reference and session close protocol
- Knowledge is split by audience. What the team needs (the tracker, incidents, shared rules) goes in a runbook in the repository it concerns, or in a `bd remember` note: both sync to everyone. One person's working preferences stay in the harness memory (`MEMORY.md`), which stays on one machine.

**Architecture in one line:** issues live in a local Dolt DB; sync uses `refs/dolt/data` on your git remote; `.beads/issues.jsonl` is a passive export. See https://github.com/gastownhall/beads/blob/main/docs/core-concepts/sync-concepts.md for details and anti-patterns.

## Agent Context Profiles

The Beads block is task-tracking guidance, not permission to override repository, user, or orchestrator instructions.

- **Conservative (default)**: Use `bd` for task tracking. Do not run git commits, git pushes, or Dolt remote sync unless explicitly asked. At handoff, report changed files, validation, and suggested next commands.
- **Minimal**: Keep tool instruction files as pointers to `bd prime`; use the same conservative git policy unless active instructions say otherwise.
- **Team-maintainer**: Only when the repository explicitly opts in, agents may close beads, run quality gates, commit, and push as part of session close. A current "do not commit" or "do not push" instruction still wins.

Once you have adopted this template as your team's tracker, the workspace `CLAUDE.md` (maintained as `templates/workspace-CLAUDE.md`) supersedes the profile above with whatever your team decided — PR-first by default. The one exception is the sync hook's own `chore: sync issue export` commits, which land on `main` by design.

## What this repo is

This repo **is** the issue tracker, not a codebase that uses one. Start at
[README.md](README.md); the operations guide is [SETUP.md](SETUP.md).

There is nothing to build. The shipped artifacts are shell scripts, two
GitHub workflows (the nightly sweep, and `tests.yml` which runs every offline
suite below on pull requests), and docs:

```bash
bash -n scripts/bd-health scripts/bd-dup-check scripts/bd-sweep-merged \
        scripts/bd-reconcile-fork scripts/bd-resolve-conflicts \
        scripts/bd-setup-sync \
        scripts/bd-setup-report \
        scripts/test-bd-precreate-check                                  # syntax
python3 -m py_compile scripts/bd-precreate-check scripts/bd_launchd.py \
        scripts/bd_head.py scripts/bd-brief scripts/bd-correct \
        scripts/bd-find scripts/bd-park scripts/bd-undefer-due scripts/bd-ready \
        scripts/beads-precreate-guard.py                                 # syntax
sh -n templates/beads-sync.sh
jq empty templates/workspace-settings.json                               # valid JSON
scripts/test-bd-dup-check                                                # offline tests
scripts/test-bd-precreate-check                                          # offline tests
scripts/test-bd-sweep-merged                                             # offline tests
scripts/test-bd-sweep-merged-e2e                                         # offline tests
scripts/test-bd-health                                                   # offline tests
scripts/test-bd-hygiene                                                  # offline tests (fake bd-health)
scripts/test-bd-export-jsonl                                             # offline tests
scripts/test-bd-brief                                                    # offline tests (fake bd)
scripts/test-bd-correct                                                  # offline tests (fake bd)
scripts/test-bd-undefer-due                                              # offline tests (fake bd)
scripts/test-bd-park                                                     # offline tests (fake bd)
scripts/test-bd-find                                                     # offline tests (fake bd)
scripts/test-bd-ready                                                    # offline tests (fake bd over a scratch Dolt store)
scripts/test-bd-launchd-env                                              # offline tests (fake launchctl; the launchd jobs' socket env)
scripts/test-bd-setup-sync                                               # offline tests
scripts/test-beads-sync                                                  # offline tests
scripts/test-beads-sync-e2e                                              # offline tests (fake bd + dolt)
scripts/test-bd-resolve-conflicts                                        # offline tests (needs dolt; scratch store)
scripts/test-bd-recover-git-upload                                       # offline tests
scripts/test-bd-dolt-remote-children                                     # offline tests
scripts/test-checkout-staleness                                          # offline tests
scripts/bd-health                                                        # live check
scripts/bd-health --targets                                              # live, the backlog targets only
scripts/bd-sweep-merged                                                  # dry run, closes nothing
scripts/bd-reconcile-fork                                                # dry run, imports nothing
scripts/bd-undefer-due                                                   # dry run, reopens nothing
scripts/bd-park                                                          # dry run, parks nothing
scripts/bd-find <words>                                                  # read only: search every bead
scripts/bd-ready                                                         # read only: ready work
scripts/bd-resolve-conflicts <repo>                                     # dry run, resolves nothing
scripts/bd-setup-sync <repo>                                             # check only, installs nothing
scripts/bd-setup-report <repo>                                           # report only, never writes
```

Run the report-only scripts against the live tracker before shipping a
change to them — they are safe (`bd-health`, `bd-dup-check` and
`bd-setup-report` never mutate; `bd-sweep-merged` and `bd-reconcile-fork`
without `--apply` are dry runs).

## Architecture Overview

- **`.beads/`** — the Dolt database (gitignored), the passive `issues.jsonl`
  export (gitignored too: a local file the sync hook rewrites once per full
  sync), and `interactions.jsonl`, which bd appends to and the hook commits.
  The jsonl is never the source of truth; it is regenerated from the
  database. It left git because it is a full export, and GitHub refuses a
  file over 100 MB: in the tracker this grew in, every push of an export
  commit was declined (GH001) on every machine for eight days, the hook ran
  that push with its output thrown away, so no interaction record was
  published and nothing said so, and the commits that could not be pushed
  refilled `.git` with 100 MB loose blobs. The hook now logs why a push
  failed and leaves a marker, and `bd-health` reports one that has stood for
  a day.
- **`scripts/`** — report-only health and duplicate checks, plus the two scripts
  that mutate: the merged-PR sweep (closes beads, never opens or edits) and the
  fork reconcile (imports beads the local store is missing, never rewrites one
  it has). Both are dry-run by default and need `--apply`. Two more are for
  whoever is reading or working a bead, and `bd-setup-sync` links both next to
  `bd` on every machine: `bd-brief <id>` prints a bead newest state first and
  never writes, and `bd-correct <id> "<what we know now>"` puts a dated
  `Now known` line at the top of a description (the original stays below it,
  byte for byte, read back after the write and saved to a file before it),
  and then names the beads whose fixes took their cause from the corrected
  one: a PR body's `Relied-on: <id>, <id>` line, which `bd-sweep-merged`
  copies onto the bead it closes and which never counts as a delivery
  citation.
  The rule they serve is in `templates/PRIME.md`; the reasons and the numbers
  are in the header of `scripts/bd_head.py`, which both import. A third
  mutating script, `bd-undefer-due`, reopens a deferred bead once its date has
  passed (bd itself never reads the date again); it is a dry run without
  `--apply` and SETUP.md has its section. A fourth, `bd-park`, moves an open
  P2 to P4 bead nobody took for 45 days to the custom status `parked` (frozen:
  out of `bd ready`, `bd list` and the open counts, still found by
  `bd search`), and brings one back when someone acts on it. What automation
  writes is not activity: a verify stamp and the verdict comments are the
  tracker checking a bead, not someone taking it, and counting them would keep
  every bead a scheduled check calls valid open for ever. It also holds the
  gate at filing: a bead filed from 2026-12-01 that nobody took is parked 7
  days after filing, unless it is a child of something being worked. A week
  and not zero, because nine in ten beads that ever close do so within about
  a week of filing, and whoever takes one finds it among the open beads; the
  pre-create guard says the rule beside the `bd create`. And it runs the
  priority clock: an open P0 or P1 with no owner, no pull request and no
  activity for 14 days is re-rated to P2, because P0 and P1 are exempt from
  parking and most such beads had nobody on them. An
  incident, a security finding or a HUMAN action is never lowered by the
  clock; it keeps its priority and gets a comment saying a person decides.
  Its rule is in the script header and `scripts/test-bd-park` pins it;
  SETUP.md has its section. And `bd-find <words>`, read only, answers "what
  does the tracker already know about this?" before a cause is relied on or a
  finding filed: every word anywhere in any bead, closed and parked included,
  comments too. It searches a local cache refreshed with what changed since
  its last run, because a LIKE scan over the text columns runs into bd's 10 s
  read timeout, and reads the beads it shows again live.
  `scripts/test-bd-find` pins it, with `scripts/testdata/fake-bd-find` as bd;
  SETUP.md has its section.
- **`templates/`** — files copied out to where they work (workspace-root
  `CLAUDE.md`, `.claude/settings.json`, `.beads/PRIME.md`), plus the sync hook,
  which the settings reference in place. They are versioned here. **Edit team rules here**, not only in
  your local copy, or teammates' agents drift apart. Their combined content is
  the SETUP VERSION (`scripts/bd-setup-sync`), so touching any of them is what
  tells every machine it has something to pick up — and adding a new
  distributed file means adding it to `setup_manifest`, or it is invisible
  again.
- **`.beads-setup/heartbeats/`** — one committed file per machine saying which
  setup version it is running and when it last checked. Written by
  `bd-setup-sync`, read by `bd-setup-report`. Never edit by hand.
- **`.github/workflows/`** — the nightly sweep, which cannot detect its own
  death, so `scripts/bd-health` watches it from the laptop session hooks
  instead, and `tests.yml`, which runs every offline suite on pull requests.

## Conventions & Patterns

Every script in `scripts/` carries a long header explaining the incident that
motivated it. **Those headers are the documentation** — read the one for a
script before changing it, and update it when the behaviour changes. The
recurring design rules they encode:

- **Absence is not a negative answer.** Every verdict that can fail to be
  computed has its own value and its own exit code: `DEGRADED` is not "not
  merged", `lane-unavailable` is not "no findings", `unverifiable` is not
  "drift", `silent` is not "current". Collapsing any of these into a boolean is
  how each of the incidents in README.md became invisible.
- **A watchdog cannot live inside the thing it watches.** The nightly sweep is
  watched from laptop session hooks, not from a step inside the workflow.
- **Report-only unless the header says otherwise**, and both mutating scripts
  are dry-run by default.
- **Suppression is never silent.** The duplicate checker names and counts every
  pair it suppresses, and refuses per-family rules.
- **Distribution is the hard part.** Anything this repo ships by copying it
  outside a git repo must be added to `setup_manifest` in `bd-setup-sync`, or
  nothing will ever notice a machine running the old copy.

### Progress hygiene

- **Cite the bead id in every PR** — on a `Bead: <id>` line in the body
  (`Beads: <a>, <b>` for several). This is what lets automation close the
  bead when the PR merges — and in multi-PR features, every PR must cite it
  or the bead can close before the siblings land. A mention elsewhere in the
  body prose does NOT count as delivery: bodies routinely name beads they
  filed as follow-ups or cite parent features, and those must never close a
  bead. The PR title and the branch name count too, but they are RANKED below
  the line, not pooled with it: a `Bead:`/`Beads:` line, when present, is the
  complete list of what the PR delivers (a title id in a listed bead's family
  also counts — `Bead: acme-x` over a title ending `(acme-x.3)`, or the
  reverse: the epic in the title, its children on the line); without one, the
  title's ids count; with neither, only the id the branch name *starts* with
  (after optional `fix/`-style segments). So a title or branch that names a
  bead the PR is only *about* does not deliver it.
- **Set `in_review` when the PR opens**: `bd update <id> --status=in_review`.
  `in_progress` means someone is actively working right now. The status lives
  in DB-backed config and syncs with the tracker, so a machine that does not
  list it yet gets it with the next pull. Adding a status to the tracker is
  SETUP.md "Adding a custom status", never a bare `bd config set`: the
  setting is one list, so a command that names only one status deletes the
  others, and bd does not commit a `bd config set`, then refuses to pull
  over the uncommitted key, so the machine keeps pushing and stops receiving
  (`bd dolt commit` does not clear it on bd 1.1.0). The sync hook names that
  refusal and the repair (`pull_refused_dirty_config`), and `bd-park` refuses
  to write on a tracker without `parked` rather than set the list itself.
- **Run the matching test suite after touching any script.** Each judgement
  function is pinned offline: source the script with `BD_SWEEP_MERGED_LIB=1`,
  `BD_HEALTH_LIB=1` or `BD_SETUP_SYNC_LIB=1`, or `templates/beads-sync.sh` with
  `BEADS_SYNC_LIB=1`, to get its
  helpers without touching bd or GitHub. `test-bd-sweep-merged-e2e` additionally
  drives the whole close path with a fake `bd` and a fake `gh` on `PATH`, so
  **changing how `bd-sweep-merged` invokes `gh` means changing that file too** —
  it fails loudly on a call it does not model rather than inventing a verdict.
- **`templates/beads-sync.sh` never lets one session's sync wedge the machine.**
  Every dolt step is bounded (`BEADS_DOLT_STEP_TIMEOUT`, default 300s) and
  escalates to SIGKILL, because a wedged `bd dolt pull` ignores SIGTERM. The
  lock is reclaimed by owner liveness, never by age, and abandoned lock holders
  are reaped by parentage. The rules are pinned offline by
  `scripts/test-beads-sync`; `scripts/test-beads-sync-e2e` drives whole runs.
- **`scripts/bd-resolve-conflicts`** resolves a conflicted Dolt merge
  mechanically so an unattended sync completes: ours as the base, their closes
  re-applied through `bd close`, our closes never reopened, counter tables take
  the MAX. Schema conflicts, id collisions and tables outside its whitelist
  stop for a human. It is driven against a real scratch Dolt store by
  `scripts/test-bd-resolve-conflicts`.
- **`scripts/bd-export-jsonl`** is the one writer of `.beads/issues.jsonl` on a
  machine. bd's own `export.auto` is off, and the hook calls this once per full
  sync, after the pull and the reconcile. It refuses to drop records the file
  holds that the database lacks.
- **`scripts/bd-precreate-check`** scores a proposed bead against the open ones
  before it is filed; `scripts/beads-precreate-guard.py` is the PreToolUse hook
  around it. Scores are relative to the corpus, so
  `scripts/test-bd-precreate-check` runs against the synthetic
  `scripts/testdata/dup-corpus.json`, never a live tracker.
- **`scripts/bd-recover-git-upload`** and **`scripts/bd-dolt-remote-children`**
  recover an oversized or stuck Dolt upload to the git remote without rewriting
  history. See `docs/dolt-bounded-upload.md`.
