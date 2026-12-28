"""What the top of a bead is, and whether its log has outrun it.

Imported by scripts/bd-brief and scripts/bd-correct, so the two can never
disagree about what a corrected bead looks like.

Why this exists (a review of one tracker on 2026-11-30). A bead is written once
and then appended to: 59 of 60 sampled beads whose comments take the original
claim back still had the title and description they were filed with. Agents
read beads constantly (413 of 536 sessions in three days ran `bd show`), the
comments print oldest first, and two thirds of those reads cut the output. So
the part of a bead most likely to be read was the part least likely to be
current.

The convention that fixes it has three pieces, all plain text so that `bd show`,
`bd search`, the export and a human reading over a shoulder all see the same
thing:

  1. A correction goes at the TOP of the description, as a dated line:

         Now known (2026-11-30): the cause is the full disk, not browser updates.

     Newest first when there are several. The original description stays
     below it, byte for byte.
  2. `bd-correct` also leaves a comment that starts `CORRECTION <date>:` and
     carries a `bd-correct:` line, so the log says when the top moved and what
     the title used to be.
  3. When someone reads the correction-like comments and the top is still
     right, they say so with a comment that starts `head-check <date>:`.

`unanswered()` is the test both tools share: a comment that reads like a
correction and is newer than the last time the top was corrected or checked.
"""

import datetime
import json
import os
import re
import subprocess

HEAD_LINE = re.compile(r"^Now known \((\d{4}-\d{2}-\d{2})\): (\S.*)$")
HOLDS = re.compile(r"^\s*head-check (\d{4}-\d{2}-\d{2})\b")
RECORD = re.compile(r"^bd-correct: ", re.M)
VERIFY = re.compile(r"^\s*verify[ :]+(\d{4}-\d{2}-\d{2})", re.I)

# The words agents use when they take something back. It is the pattern the
# review used to find 2,561 beads, and it is deliberately wide: in a classified
# sample of 60 hits, 17 corrected the bead's own claim, 26 corrected an earlier
# comment and 17 were about something else. Wide is right here because a hit
# costs one read (the comment is shown, or queued for a check) and a miss
# leaves a wrong claim at the top of a bead. `bd-correct --holds` is how a
# false hit is dismissed for good.
#
# CORRECTION in capitals is a common convention for taking a statement back
# ("CORRECTION: ..."), so it counts in that case only: the lower-case word is
# mostly noise ("the docs correction in acme-4f2k").
CORRECTION = re.compile(
    r"(was|is|were|proved|turned out|turns out) (wrong|incorrect|false|mistaken|not true)"
    r"|not the (root )?cause|misdiagnos|wrong diagnosis|wrong premise"
    r"|premise (is|was) (wrong|false)|false premise|retract|disproved|disproven|refuted"
    r"|does not reproduce|could not reproduce|cannot reproduce|not reproducible"
    r"|false alarm|false positive|red herring"
    r"|my (earlier|previous|original) (claim|diagnosis|read|comment|statement|assumption)"
    r"|correction:|correction (to|of) |(?-i:\bCORRECTION\b)"
    r"|the (description|title|bead) (is|was) (wrong|misleading|stale|out of date|inaccurate)"
    r"|no longer (true|accurate|holds)|never (was|happened)|was never the"
    r"|(original|earlier|initial) (diagnosis|hypothesis|theory|assumption|claim) ",
    re.I,
)

BD = os.environ.get("BD_BIN", "bd")


class BdError(Exception):
    pass


def today():
    """UTC date as YYYY-MM-DD. BD_HEAD_TODAY pins it for the tests."""
    return os.environ.get("BD_HEAD_TODAY") or datetime.datetime.now(
        datetime.timezone.utc).strftime("%Y-%m-%d")


def days_between(earlier, later):
    """Whole days from one YYYY-MM-DD (or ISO timestamp) to another, or None."""
    try:
        first = datetime.date.fromisoformat(earlier[:10])
        second = datetime.date.fromisoformat(later[:10])
    except (TypeError, ValueError):
        return None
    return (second - first).days


def split_head(description):
    """Return ([(date, text), ...], rest) for the leading `Now known` lines.

    Only an unbroken run at the very top counts. A `Now known` line further
    down is ordinary text: it is the top that readers get, so it is the top
    that has to carry the correction.
    """
    lines = (description or "").split("\n")
    head = []
    index = 0
    while index < len(lines):
        match = HEAD_LINE.match(lines[index])
        if not match:
            break
        head.append((match.group(1), match.group(2).strip()))
        index += 1
    rest = "\n".join(lines[index:])
    return head, rest.lstrip("\n")


def is_record(comment):
    """A comment bd-correct itself wrote when it moved the top."""
    return bool(RECORD.search(comment.get("text") or ""))


def is_holds(comment):
    return bool(HOLDS.match(comment.get("text") or ""))


def answered_at(description, comments):
    """The last moment the top was corrected or checked, as a sortable string.

    Comments carry a full timestamp, so a bd-correct record or a head-check
    stamp answers everything written before it and nothing written after. A
    `Now known` line that somebody wrote by hand has only a date; it answers
    the whole of that day.
    """
    moments = [c.get("created_at") or "" for c in comments if is_record(c) or is_holds(c)]
    head, _ = split_head(description)
    if head:
        moments.append(max(date for date, _ in head) + "T23:59:59Z")
    return max(moments) if moments else ""


def unanswered(description, comments):
    """Correction-like comments newer than the last correction or check."""
    since = answered_at(description, comments)
    return [
        c for c in comments
        if (c.get("created_at") or "") > since
        and not is_record(c) and not is_holds(c)
        and CORRECTION.search(c.get("text") or "")
    ]


def last_checked(description, comments):
    """Newest date on which anyone confirmed or corrected this bead, or ''."""
    dates = [date for date, _ in split_head(description)[0]]
    for comment in comments:
        text = comment.get("text") or ""
        for pattern in (HOLDS, VERIFY):
            match = pattern.match(text)
            if match:
                dates.append(match.group(1))
    return max(dates) if dates else ""


def run_bd(arguments, stdin=None, timeout=120):
    try:
        done = subprocess.run([BD] + list(arguments), input=stdin, text=True,
                              capture_output=True, timeout=timeout)
    except FileNotFoundError:
        raise BdError(f"{BD} is not on PATH")
    except subprocess.TimeoutExpired:
        raise BdError(f"bd {arguments[0]} did not answer in {timeout}s")
    return done.returncode, done.stdout, done.stderr


def _json(arguments):
    code, out, err = run_bd(list(arguments) + ["--json"])
    if code != 0:
        detail = (err or out).strip().splitlines()
        raise BdError(detail[0] if detail else f"bd {arguments[0]} exited {code}")
    try:
        return json.loads(out)
    except ValueError:
        raise BdError(f"bd {arguments[0]} did not print JSON")


def load_issue(bead_id):
    data = _json(["show", bead_id])
    if isinstance(data, list):
        data = data[0] if data else None
    if not isinstance(data, dict) or not data.get("id"):
        raise BdError(f"no bead {bead_id}")
    return data


# The record scripts/bd-sweep-merged leaves on a bead it closes: the first
# line of a comment, "Relied-on: <id>, <id>", copied from the delivering pull
# request's body. It says which beads that work took a cause from.
RELIED_QUERY = "select issue_id, text from comments where text like 'Relied-on:%'"


def relied_ids(text):
    first = (text or "").split("\n", 1)[0]
    if not first.lower().startswith("relied-on:"):
        return []
    return [word for word in re.split(r"[,\s]+", first[len("relied-on:"):].strip()) if word]


def relied_on_by(bead_id):
    """The beads whose work took a cause from bead_id, oldest id order."""
    data = _json(["sql", RELIED_QUERY])
    if not isinstance(data, list):
        return []
    return sorted({row.get("issue_id") for row in data
                   if isinstance(row, dict) and row.get("issue_id") and bead_id in relied_ids(row.get("text"))})


def load_comments(bead_id):
    data = _json(["comments", bead_id])
    if not isinstance(data, list):
        return []
    return sorted(data, key=lambda c: c.get("created_at") or "")
