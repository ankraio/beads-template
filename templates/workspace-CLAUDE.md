# Workspace rules

<!--
  TEMPLATE — copy to the ROOT of your workspace as CLAUDE.md:
      cp templates/workspace-CLAUDE.md <workspace>/CLAUDE.md

  The workspace root is not a git repo, so this file cannot live there under
  version control. It is maintained HERE and copied out, which is the only
  way every teammate's agents get the same rules. If you change the rules,
  change them in this template and tell the team to re-copy — or better, let
  `scripts/bd-setup-sync` tell them.

  EDIT ME: the list of repos below, and add whatever machine-wide rules your
  team needs (build/lint concurrency, sandbox paths, house style). Everything
  under "Beads Issue Tracker" is the part that makes bd work the same way for
  everyone, and is meant to be kept close to as-is.
-->

These rules apply to every repo and worktree under this workspace (`api`, `web`, `worker`, `infra`, `.worktrees/*`, …).


<!-- BEGIN BEADS INTEGRATION v:1 profile:minimal hash:6cd5cc61 -->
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

**Where it lives:** the tracker is the dedicated repo `beads/` in this workspace. The workspace-root `.beads` is a symlink into `beads/.beads`, and `BEADS_DIR` (set in `.claude/settings.json` env and `.envrc`) makes `bd` resolve from inside the sub-repos and worktrees too — plain directory walking stops at each sub-repo's git boundary. Never set `BEADS_DIR` globally: a second workspace with its own tracker would silently share this one's database. The workspace root itself is NOT a git repo — commits and `bd dolt push` happen inside `beads/` (automated by the `beads-sync.sh` session hooks).

Full install and wiring instructions: `beads/SETUP.md`.

### Progress hygiene (avoid double work)

Auto-closing a bead when its PR merges needs the link recorded in **both directions**. Miss either and the bead parks in `in_review` forever. On 2026-08-17 a sweep found **263 such beads**, some months old, and the cause was direction 1 below being skipped essentially every time.

- **1. The bead must record its PR** (this is the one that was missing). `bd-sweep-merged` harvests PR references from the bead's own description and comments; a bead with none prints `no PR references found — skipping` and can never close, no matter how correct the PR is. So after `gh pr create`, paste the PR back — **as a full URL**:
  ```bash
  bd comment <bead-id> "PR: https://github.com/<org>/<repo>/pull/<n>"
  ```
  Use the URL, not `<repo>#<n>`. The short form is only resolvable when that repo happens to be checked out as a **sibling directory of this workspace** (the sweep builds its repo vocabulary from `*/.git`), so it silently harvests nothing for any repo you have not cloned — and it makes bead closure depend on each person's local directory layout, which is exactly wrong for a shared tracker. One bead filed with `<org>/<repo>#2` reported `no PR references found` until the URL was added.
- **2. The PR must delivery-cite the bead** on a `Bead: <id>` line in the body (`Beads: <a>, <b>` when it delivers several). **Body prose does NOT count** — deliberately, because PR bodies routinely list follow-up beads they *filed*, and counting prose would close unfinished work. The **PR title** and the **branch name** count only as fallbacks, ranked below the line rather than added to it: a `Bead:`/`Beads:` line, when present, is the complete list (a title id that is a listed bead's child or epic also counts); without one, the title's ids count; with neither, only the id the branch name *starts* with (after optional `fix/`-style segments). So a title or branch that names a bead the PR is only *about* does not deliver it. This part the team already does well: a 2026-08-17 sample of merged PRs was 8/8 correctly cited.
- **Name the beads you took a cause from.** When the fix builds on a cause, a mechanism or a statement about what exists that came from another bead, the PR body carries `Relied-on: <id>, <id>` (the bead the PR delivers is already on its `Bead:` line). It never counts as a delivery citation. `bd-sweep-merged` copies it onto the bead it closes, and `bd-correct` lists the fixes that relied on a bead when its top is corrected, so a wrong lead can be counted and the fixes built on it checked again.
- Then move the bead with `bd update <id> --status=in_review`. `in_progress` means someone is actively working right now.
- `beads/scripts/bd-sweep-merged` runs automatically with `--apply` from the beads-sync session hooks (actions logged to `~/.claude/logs/beads-sweep.log`); run it by hand for a dry-run report.
- The hook sweep does **not** pass `--search-citing`, because GitHub search is rate limited to ~30/min (a full pass over ~300 beads takes 10-20 minutes). That flag asks GitHub which PRs name each bead, so it is the only thing that can rescue a bead missing direction 1.
- `--search-citing` therefore runs on a schedule, not by hand: the **`nightly-review-sweep` workflow in this repo**. It is the safety net for direction 1, which makes it a single point of failure worth watching, and `scripts/bd-health` (SessionStart hook) warns when its last success is over 48h old. If that warning appears, the backlog is silently growing: check org Actions billing first, since a spending-limit block means the job never *starts* and so can emit no in-workflow alert of its own (in one tracker it was dead for eight nights and `in_review` passed 360). Draining a backlog by hand is `beads/scripts/bd-sweep-merged --search-citing`, but that is recovery, not the mechanism.

### Duplicate hygiene (avoid twin beads)

Twin beads get filed when two sessions each record the same follow-up, then get batch-launched as separate "fix <bead>" jobs and two agents race on the same change.

- **Before `bd create` for follow-up work**, search for an existing bead covering it with `bd-find <words>`, which looks in every status, closed and parked included, and in descriptions and comments (`bd list` shows open beads only, `bd search` titles only); update the existing one instead of filing a twin.
- **After `bd update <id> --claim`**, run `bd find-duplicates`. If your bead appears paired with a twin that is `in_progress`, STOP: another session is (or was) on it — compare with `bd show <a> <b>`, and either yield (close yours as the duplicate) or take over the twin, never both in parallel. Fold true dupes with `bd duplicate <dup> --of <keeper>` or `bd close <dup> --reason "duplicate of <keeper>"`.
- `beads/scripts/bd-dup-check` runs this scan report-only once an hour from one host via `bd-hygiene` (findings in `~/.claude/logs/beads-dup-check.log`), not at session start any more: `bd find-duplicates` is quadratic in open beads and took over a minute. If a pair is reported for a bead you are about to claim, resolve it first.

### Backlog hygiene (beads that stop mattering)

Nine in ten beads that ever close do so within about a week of filing; on 2026-10-24 the open backlog was 4,347 and growing 300-700 a week, with 43% untouched for a month. A verified sample of 124 of those stale beads was about 55% still valid, 20% waiting on a decision or condition nobody recorded, and 26% already done or obsolete — most of the dead ones delivered under ANOTHER bead id by a PR that never cited them. So:

- **Before `gh pr create`, search for the other beads your diff delivers** (`bd-find <subject words> --status active`) and list every one on the `Beads:` line. Close a bead only for scope that actually shipped.
- **A parent closes when its own scope ships**; the open children carry the rest. A parent held open by its children reads as undone work forever. The sweep closes a parent once its delivering pull requests have merged and every child still open was filed after the last of them merged: those are follow-ups. A child filed before that merge is part of the parent's scope, and it keeps the parent in review. An epic is the exception: `bd` refuses to close one while any child is not closed (parked and deferred ones count), so its owner closes it when its own scope is done (`bd close <epic> --force --reason "<why>"`).
- **Checks with a window get a date**: "verify after the deploy", "watch for a recurrence", a forensic look at one burst — `bd create --defer <when>` (or `--due`), so it comes back once instead of sitting open after the moment passed. Something that waits on a decision or another bead: `bd defer <id> --until <date> --reason "<what it waits on>"`, plus `bd label add <id> needs-human` for a decision. A deferred bead reopens within the hour after its date passes, with a comment that keeps the date it waited for (`beads/scripts/bd-undefer-due`, hourly on one machine). One deferred with no date never comes back, so always give a date.
- **Open means taken, or about to be.** A new bead stays open only when it has an owner, is P0 or P1, or is a child of something being worked (its parent is in progress, in review or has an owner, or another child of that parent is in progress or in review). Any other bead filed from 2026-12-01 is parked 7 days after filing, and an open bead at P2 to P4 with no owner, no pull request and no `needs-human` label is parked after 45 days without activity (`beads/scripts/bd-park`, daily on one machine). P0 and P1 are not a way round that: one with no owner, no pull request and no activity for 14 days is re-rated to P2 by the same job, with a comment naming the command that puts it back, and an incident, a security finding or a HUMAN action keeps its priority and gets a comment saying a person decides. So claim what you are taking when you file it, and file an epic's children when they are next: until then the plan stays in the epic's design field (`bd update <epic> --design "..."`). A verify verdict or any other comment automation writes is not activity. `parked` is a status, not a verdict: nobody checked the bead, it only leaves `bd ready`, `bd list` and the health counts, and `bd search` and `bd show` still find it. Take one with `bd-park --take <id>`. It comes back to open by itself when someone comments on it, gives it an owner, labels it `needs-human` or rates it P0 or P1, so a finding you want kept in view needs one of those and not a second bead.
- **Valid but not worth doing is a verdict**: `bd label add <id> accepted-risk`, then `bd close <id> --reason "<why>"`. Not a silent maybe that stays open.

### Cross-machine claims (incident-class work)

Every check above reads the LOCAL database, and sync runs only at session start/end — another machine's bead or claim filed mid-session is invisible until that session ends, and invisible entirely while `~/.claude/logs/beads-tracker-stale-<workspace>` exists (the sync hook writes that marker while this machine cannot sync; bd-dup-check then warns that every bd-side dup check is blind both ways, and healing the partition — SETUP.md "Dolt pull conflict: operator merge" — outranks new work). For **incident-class** work — anything discovered from a shared live signal several agents see at once (red `main`, a failed nightly, a CI alert channel) — the tracker structurally cannot referee the race; GitHub is the only real-time shared store, so claim there:

1. **Before filing**: `gh pr list -R <org>/<repo> --state open --search "<failing check or surface>"` and glance at recently pushed branches — an open PR or fresh branch on the incident means join or yield, never fork.
2. **After `bd create`/`--claim` on any P0/P1** (incident or not): run the claim-sync `sh <workspace>/beads/templates/beads-sync.sh <workspace>/beads --quick`, then re-run `bd find-duplicates`.
3. **Open the draft PR citing the bead BEFORE implementing** (or at minimum push the branch) — the draft PR is the cross-machine lock.
4. **Re-run the open-PR search immediately before `gh pr create`** if you did not open early.

### Tracker health

`beads/scripts/bd-health` runs report-only from the SessionStart hook and is the ONLY thing that notices when the tracker's automation dies quietly — a nightly sweep that stopped running, bd version drift against the CI pin, a swallowed Dolt sync failure, a sync hook that has not succeeded on this machine in a week, a forked tracker (`.beads/issues.jsonl` and the local Dolt store holding different issues), or a checkout the sync hook has not been able to push to GitHub for a day. If it prints a finding at session start, act on it or file a bead; do not scroll past it. Findings also go to `~/.claude/logs/beads-health.log`. The backlog sizes are not findings: how many beads sit in review or in progress untouched, and how much of the open pile has gone untouched, are targets with a limit and the value a week ago (`bd-health --targets`), measured once a day by `bd-hygiene` on its host. Printed at every session start they were true every day and nobody could act on them, which taught agents to scroll past the findings above.

A reported tracker fork is normally healed by the sync hook itself: it runs `beads/scripts/bd-reconcile-fork --apply` after every `bd dolt pull`, importing beads that reached this machine only as jsonl (a union merge — it never rewrites an issue the database already has). bd-health runs *before* that sync in the same session start, so it says which kind it found: a line reading **"Tracker fork, self-healing"** is the ordinary one — this session's own sync merges it, so do not act on it and do not file a bead for it. Any other fork wording means the hook is *not* clearing it — read `~/.claude/logs/beads-sync.log` and SETUP.md's "Tracker fork". Never hand-edit `.beads/issues.jsonl` — that makes a third lineage.

## Agent Context Profiles

The managed Beads block is task-tracking guidance, not permission to override repository, user, or orchestrator instructions.

- **PR-first (default)**: Use `bd` for task tracking. Completed code changes ship as pull requests, not as uncommitted handoffs: work in a dedicated worktree (`.worktrees/*` — never commit, branch-switch, or stash a shared checked-out tree), branch, commit, push, and open a draft PR that cites the bead id, then move the bead with `bd update <id> --status=in_review` and shepherd CI to green. Follow the per-repo PR workflow notes where they exist. Never push directly to `main`. Dolt remote sync stays hook-automated — never run `bd dolt push`/`pull` by hand; the one sanctioned extra invocation is the claim-sync (`sh <workspace>/beads/templates/beads-sync.sh <workspace>/beads --quick`) after claiming a P0/P1. A hand-run pull is unbounded and holds the embedded Dolt lock for as long as it runs, so it does not just fail — it freezes `bd` for every other session on the machine: one orphaned `bd dolt pull` held the lock 42 minutes while 13 `bd` processes from other sessions stacked up behind it, the oldest waiting 1h33m. "Pull for longer" is never the fix for a sync that is not converging.
- **Minimal**: Keep tool instruction files as pointers to `bd prime`; use the same PR-first git policy unless active instructions say otherwise.
- **Report-only (opt-in)**: When the task is analysis/review with no code change, or the user says not to commit, report changed files, validation, and suggested next commands instead of opening a PR. A current "do not commit" or "do not push" instruction always wins over the default.

## Session Completion

This protocol applies when ending a Beads implementation workflow. It is subordinate to explicit user, repository, and orchestrator instructions.

1. **File issues for remaining work** - Create beads for anything that needs follow-up
2. **Run quality gates** (if code changed) - Tests, linters, builds
3. **Update issue status** - Close finished work, update in-progress items
4. **Ship by active profile**:
   ```bash
   # PR-first (default): from the task's dedicated worktree, never the shared tree —
   git status                                  # confirm only this task's files changed
   git push -u origin <branch>
   gh pr create --draft --body-file <body.md>  # a `Bead: acme-xyz` line in the body: it is the
                                               # whole list. Body prose does NOT count.
   gh pr view <n> --json title,headRefName,body \
     | BD_SWEEP_MERGED_LIB=1 bash -c '. "$0" && cites_bead "$1"' <workspace>/beads/scripts/bd-sweep-merged <bead-id> \
     | grep -qx true || echo "NOT DELIVERY-CITED — the sweep will never close this bead"
   bd update <id> --status=in_review           # then shepherd CI to green

   # Report-only opt-in (analysis tasks, or a current "do not commit" instruction):
   git status                                  # report status and proposed commands instead
   ```
5. **Hand off** - Summarize changes, validation, issue status, PR links, and any blocked push/CI step

**Critical rules:**
- Explicit user or orchestrator instructions override this Beads block; a current "do not commit"/"do not push" always wins.
- Never commit or mutate a shared checked-out tree — PR work happens in dedicated worktrees. Never push directly to `main`.
- If a push, PR creation, or CI gate is blocked, stop and report the exact command and error.
<!-- END BEADS INTEGRATION -->
