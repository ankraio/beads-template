"""The shell command a launchd job that runs bd starts with, and the check for jobs without it.

Imported by the job installers written in Python (scripts/bd-park and
scripts/bd-undefer-due) when they write their launchd plist. scripts/bd-hygiene
renders the same line in shell, and scripts/test-bd-launchd-env holds them
byte-identical. Run as a script, it is the check
`scripts/bd-dolt-server status` prints:

    python3 -I scripts/bd_launchd.py check <beads-repo> [<LaunchAgents dir>]

Why. On a host that runs the supervised dolt server (scripts/bd-dolt-server),
every bd must be told the server's socket (BEADS_DOLT_SERVER_SOCKET): a bd that
is not judges from a stale pid file that no server is running and starts its
own on the same data directory, which locks the supervised one out. Sessions
get the socket from the env block of <workspace>/.claude/settings.local.json; a
launchd job gets only what its command exports. On 2026-12-01 a server host
rebooted, the hygiene job's boot-time run started bd without the socket, and
bd's own server held the data directory for twelve minutes while every session
on the host got "Dolt server unreachable". The jobs therefore read every
BEADS_DOLT_* key from that env block at each run (not at install:
`bd-dolt-server install` and `uninstall` change it, and a job must follow).
"""

import os
import pathlib
import plistlib
import re
import sys

PATH_EXPORT = "export PATH=/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"
# Every BEADS_DOLT_* key of the env block as a shell export, quoted by jq.
# Written into the plist between single quotes, so the double quotes stay
# plain: escaping them (\") hands jq a backslash, jq refuses to compile, the
# 2>/dev/null hides it and nothing is exported. bd-hygiene's template did
# exactly that until 2026-12-01.
DOLT_ENV_JQ = r'.env // {} | to_entries[] | select(.key|startswith("BEADS_DOLT_")) | "export \(.key)=\(.value|@sh)"'


def dolt_env_export(workspace):
    """The `eval` that exports the workspace's BEADS_DOLT_* settings; a no-op without them."""
    settings = pathlib.Path(workspace) / ".claude" / "settings.local.json"
    return f"eval \"$(jq -r '{DOLT_ENV_JQ}' '{settings}' 2>/dev/null)\""


def job_command(beads_dir, workspace, script, *arguments):
    """The /bin/sh -c command of a launchd job that runs `script`, which runs bd."""
    return " ".join([f"{PATH_EXPORT}; export BEADS_DIR='{beads_dir}'; {dolt_env_export(workspace)}; "
                     f"exec '{script}'", *arguments])


def exports_dolt_env(command, environment):
    """Whether a job's command or its EnvironmentVariables give bd the BEADS_DOLT_* settings."""
    if any(key.startswith("BEADS_DOLT_") for key in environment):
        return True
    return "export BEADS_DOLT_" in command or f"jq -r '{DOLT_ENV_JQ}'" in command


def job_text(plist):
    """A job's command line and EnvironmentVariables; its raw text when it does not parse.

    launchd loads plists that plistlib refuses (a hand-edited one need not be
    well-formed XML), so an unparsable one is searched as text rather than skipped.
    """
    try:
        with plist.open("rb") as handle:
            job = plistlib.load(handle)
    except OSError:
        return "", {}
    except Exception:  # plistlib raises expat, ValueError and InvalidFileException alike
        try:
            return plist.read_bytes().decode("utf-8", "replace"), {}
        except OSError:
            return "", {}
    if not isinstance(job, dict):
        return "", {}
    arguments = job.get("ProgramArguments") or ([job["Program"]] if job.get("Program") else [])
    environment = job.get("EnvironmentVariables")
    return " ".join(str(argument) for argument in arguments), environment if isinstance(environment, dict) else {}


def unsafe_jobs(repo, agents_dir):
    """(plist, script, reason) for each launchd job that runs a script from `repo` with BEADS_DIR and no BEADS_DOLT_*."""
    roots = {f"{repo}/scripts/", f"{os.path.realpath(repo)}/scripts/"}
    script_in = re.compile("|".join(re.escape(root) for root in sorted(roots)) + r"[^'\" ;]+")
    found = []
    for plist in sorted(pathlib.Path(agents_dir).glob("*.plist")):
        command, environment = job_text(plist)
        script = script_in.search(command)
        if not script:
            continue
        if "BEADS_DIR" not in environment and "BEADS_DIR=" not in command:
            continue
        if exports_dolt_env(command, environment):
            continue
        reason = ("names BEADS_DOLT_ but its export does not work (escaped quotes in the jq program?)"
                  if "BEADS_DOLT_" in command else "exports BEADS_DIR and no BEADS_DOLT_*")
        found.append((plist, script.group(0), reason))
    return found


def main(argv):
    if len(argv) not in (2, 3) or argv[0] != "check":
        print("usage: bd_launchd.py check <beads-repo> [<LaunchAgents dir>]", file=sys.stderr)
        return 2
    agents_dir = argv[2] if len(argv) == 3 else pathlib.Path.home() / "Library" / "LaunchAgents"
    found = unsafe_jobs(argv[1].rstrip("/"), agents_dir)
    for plist, script, reason in found:
        print(f"{plist}\t{script}\t{reason}")
    return 3 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
