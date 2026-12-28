# Beads: the tracker rules that survive compaction

Work items live in the shared Dolt tracker; `bd` is the only interface. Ids look like `acme-8u72`. The full rules are in the workspace `CLAUDE.md`; this is the short form.

## A bead is a lead, not a fact
- Read a bead with `bd-brief <id>`: corrections, the last verify verdict and the newest comments come first, then the description as filed. `bd show <id>` prints the oldest text first, so a read cut with `head` keeps the part most likely to be out of date. (Not on PATH yet: `"$BEADS_DIR/../scripts/bd-brief" <id>`.)
- The title and description say what the author believed on the day the bead was filed. Before you rely on a cause, a mechanism or a statement about what exists, check it on `origin/main` or live, and say what you checked.
- Ask the tracker first what it already knows: `bd-find <words>` matches every word anywhere in every bead, closed and parked included, in descriptions, close reasons and comments too, and shows each one's status, age, close reason and correction. A closed bead's reason often says the premise was wrong. `bd search` matches titles only, reads several words as one phrase and leaves closed beads out. (Not on PATH yet: `"$BEADS_DIR/../scripts/bd-find" <words>`.)
- When you find a bead's title or description is wrong, fix the top, not only the log: `bd-correct <id> "<what we know now>" --title "<new title>"`. It puts a dated `Now known` line above the description, keeps the original below it, and records the old title in a comment. A correction that lives only in a comment is read by almost nobody. If you read a correction-like comment and the top still holds: `bd-correct <id> --holds "<why>"`.

## Every task
- Find and claim: `bd-ready` (what `bd ready` lists, several times faster; not on PATH yet: `"$BEADS_DIR/../scripts/bd-ready"`) → `bd-brief <id>` → `bd update <id> --claim`, then `bd find-duplicates` once. An `in_progress` twin means yield or take over, never race.
- Work in a worktree under `.worktrees/`, never in a shared checked-out tree.
- Ship as a PR that cites the bead id on a `Bead: <id>` line in the body (`Beads: <a>, <b>` for several). The title and branch name count only when there is no such line; body prose never does. Then record the PR on the bead and park it:
  `bd comment <id> "PR: https://github.com/<org>/<repo>/pull/<n>"` and `bd update <id> --status=in_review`. Automation closes it when the PR merges.
- When the fix builds on a cause, a mechanism or a statement about what exists that you took from another bead, name it in the PR body: `Relied-on: <id>, <id>`. It is a record, not a delivery citation: the sweep copies it onto the bead, and `bd-correct` lists the fixes built on a bead whose top turns out wrong.
- File follow-ups only after searching (`bd-find <words>`): `bd create --title=... --description=... --type=task|bug|feature --priority=2` (priority is numeric, 0 critical to 4 backlog; `--parent=<id>` for children).
- Before opening a PR, `bd search` for other open beads the diff also delivers and put them on the `Beads:` line too: work shipped under another bead id is the biggest source of dead beads. A parent closes when its own scope ships.
- Checks with a window ("verify after deploy", a forensic look at one burst) are filed with `--defer <when>` or `--due`. Waiting on a decision or another bead: `bd defer <id> --until <date> --reason ...` (+ `needs-human` for a decision). A deferred bead reopens on its date; one with no date never comes back, so always give one. Valid but not worth doing: label `accepted-risk` and close with the reason.
- Open means taken. A new bead stays open only when it has an owner, is P0 or P1, or is a child of something being worked. Any other bead is parked 7 days after filing, and an open bead nobody touched for 45 days is parked too. A P0 or P1 nobody took for 14 days is re-rated to P2 with a comment that says how to put it back, except an incident, a security finding or a HUMAN action, which keeps its priority and gets a comment saying a person decides. So claim what you are taking when you file it (`bd update <id> --claim`), and keep the plan for later work in the epic's design field (`bd update <epic> --design "..."`) instead of filing its children ahead.
- `parked` means nobody took the bead. It does not mean wrong: nobody checked it. A parked bead is out of `bd ready` and `bd list`, and `bd search` still finds it. Take one with `bd-park --take <id>`; a comment on it brings it back to open.
- Incident-class work (red main, failed nightly, an alert everyone sees): search open PRs on GitHub first, and open the draft PR before implementing. The PR is the cross-machine lock.

## Never
- `bd dolt push` / `bd dolt pull` by hand. The session hooks own sync. The one exception is the claim-sync after claiming a P0/P1: `sh <workspace>/beads/templates/beads-sync.sh <workspace>/beads --quick`.
- `bd edit` (opens `$EDITOR` and hangs). Use `bd update <id> --title=... --description=... --notes=...`.
- `bd init --force` (destructive). Repair is `bd bootstrap`.
- TodoWrite, TaskCreate, or markdown TODO lists for task tracking.
- Hand-editing `.beads/issues.jsonl` (it is an export, not the truth).

## Session close
1. `bd close <id...>` for finished work; leave `in_review` for anything with an open PR.
2. Quality gates if code changed. 3. `git status`. 4. PR-first: push the branch and open the PR. Never push to `main`.

## Knowledge
Stored notes are not injected here. Before touching sync, Dolt, the sweep, or a past incident: `bd memories <keyword>`. Add one with `bd remember "..."`. Tracker health: `scripts/bd-health`. Setup and runbooks: `beads/SETUP.md`.
