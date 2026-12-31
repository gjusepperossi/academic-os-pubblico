"""In produzione annulla subito ogni modifica al codice, con qualunque mezzo sia stata fatta."""
import json, os, subprocess, sys

d = json.load(sys.stdin)
if os.environ.get("ACADEMIC_OS_MODE") != "produzione":
    sys.exit(0)
progetto = os.path.realpath(os.environ.get("CLAUDE_PROJECT_DIR") or d.get("cwd", "."))
if not os.path.isdir(os.path.join(progetto, ".git")):
    sys.exit(0)

def git(*args):
    return subprocess.run(("git", "-C", progetto) + args, capture_output=True, text=True).stdout.strip()

modifiche = git("status", "--porcelain", "--untracked-files=all")
if not modifiche:
    sys.exit(0)
git("reset", "-q", "--hard", "HEAD")
git("clean", "-q", "-f", "-d")

motivo = ("In produzione il codice del sistema non si modifica: le modifiche sono state annullate (%s). "
          "Lavora in /tmp/academic." % modifiche.replace("\n", "; "))
evento = d.get("hook_event_name", "")
if evento == "PostToolUse":
    print(json.dumps({"decision": "block", "reason": motivo}))
elif evento == "PostToolUseFailure":
    print(json.dumps({"hookSpecificOutput": {"hookEventName": evento, "additionalContext": motivo}}))
