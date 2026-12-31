"""Alla fine del redattore annota quale modello ha scritto davvero."""
import json, os, sys

d = json.load(sys.stdin)
percorso = os.path.expanduser(d.get("agent_transcript_path") or "")
modelli = set()
try:
    with open(percorso, encoding="utf-8") as f:
        for riga in f:
            try:
                o = json.loads(riga)
            except ValueError:
                continue
            m = o.get("message") if isinstance(o, dict) else None
            if o.get("type") == "assistant" and isinstance(m, dict):
                nome = m.get("model")
                if nome and not nome.startswith("<"):
                    modelli.add(nome)
except OSError:
    pass
os.makedirs("/tmp/academic/modello", exist_ok=True)
with open("/tmp/academic/modello/%s.json" % (d.get("agent_id") or "redattore"), "w") as f:
    json.dump({"modelli": sorted(modelli)}, f)
