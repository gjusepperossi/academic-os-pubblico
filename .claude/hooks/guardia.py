"""Blocca, in modo non aggirabile dal modello, le azioni vietate."""
import json, os, re, sys

def nega(motivo):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
          "permissionDecision": "deny", "permissionDecisionReason": motivo}}))
    sys.exit(0)

d = json.load(sys.stdin)
nome, dati = d.get("tool_name", ""), d.get("tool_input") or {}

if re.search(r"(trash_file|share_file)$", nome):
    nega("Academic OS non cancella e non condivide mai file.")

if nome in ("Agent", "Task") and dati.get("subagent_type") == "redattore":
    if dati.get("model") not in (None, "", "opus"):
        nega("Il redattore usa solo Opus: richiamalo senza il parametro model.")

if os.environ.get("ACADEMIC_OS_MODE") == "produzione":
    progetto = os.path.realpath(os.environ.get("CLAUDE_PROJECT_DIR") or d.get("cwd", "."))
    if nome in ("Write", "Edit", "NotebookEdit"):
        percorso = os.path.realpath(dati.get("file_path") or dati.get("notebook_path") or "")
        if percorso == progetto or percorso.startswith(progetto + os.sep):
            nega("In produzione il codice del sistema non si modifica. Lavora in /tmp/academic.")
    if nome == "Bash" and re.search(r"\bgit\b[^\n;&|]*\b(push|commit)\b", dati.get("command", "")):
        nega("In produzione non si fanno commit né push.")
