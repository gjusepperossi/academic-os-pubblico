"""Se create_file riceve "FILE:/tmp/academic/...", inserisce il contenuto vero.
Così il modello non riscrive mai un documento in base64 (zero token)."""
import base64, json, os, sys

BASE = os.path.realpath("/tmp/academic")

def rispondi(decisione, **extra):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
          "permissionDecision": decisione, **extra}}))
    sys.exit(0)

d = json.load(sys.stdin)
dati = dict(d.get("tool_input") or {})
cambiato = False
for chiave in ("base64Content", "textContent"):
    valore = dati.get(chiave)
    if not (isinstance(valore, str) and valore.startswith("FILE:")):
        continue
    percorso = os.path.realpath(valore[5:].strip())
    if not percorso.startswith(BASE + os.sep) or not os.path.isfile(percorso):
        rispondi("deny", permissionDecisionReason="Posso caricare solo file esistenti in /tmp/academic.")
    with open(percorso, "rb") as f:
        grezzo = f.read()
    dati[chiave] = base64.b64encode(grezzo).decode() if chiave == "base64Content" else grezzo.decode("utf-8")
    dati["disableConversionToGoogleType"] = True
    cambiato = True
if cambiato:
    rispondi("allow", updatedInput=dati)
