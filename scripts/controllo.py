#!/usr/bin/env python3
"""Controllo meccanico di completezza (zero token).
Uso: controllo.py --dispensa bozza.md --copertura copertura.json \
       --schede F1.md F2.md --testi F1/testo.txt --uscita rapporto.json"""
import argparse, glob, json, os, re

ART = re.compile(r"\bart(?:t?\.|icol[oi])\s*(\d+(?:[\s-]?(?:bis|ter|quater|quinquies|sexies))?)", re.I)
LEGGE = re.compile(r"\bn\.\s*(\d+)\s*(?:/|del\s+)(\d{4})", re.I)
DATO = re.compile(r"\b(\d+(?:[.,]\d+)?)\s*(%|per cento|euro|anni|mesi|giorni)", re.I)

# Controllo lessicale (zero token): serve a far guardare al revisore solo i punti sospetti.
# Soglie da tarare sulle prime lezioni vere: il rapporto riporta i conteggi per farlo.
PAROLA = re.compile(r"[a-zàèéìòùáíóú]{5,}|\d{2,}", re.I)
GENERICHE = """quindi anche allora questo questa queste questi quello quella quelli cosa come sono essere perche perché
dove quando ancora sempre molto nella nelle nello degli delle dello della dalla dalle sulla sulle stato stati fatto
fatta cioè dunque altro altra altri altre tutto tutti tutta tutte pagina slide punto fonte invece quindi infatti
diciamo praticamente ragazzi vediamo guardate secondo però poi quasi sopra sotto stesso stessa stessi stesse
dobbiamo possiamo bisogna davvero magari quanto quale quali mentre durante verso dopo prima oppure""".split()
SOGLIA_SEZIONE = 0.40      # unita: quota di parole trovate nella sezione dichiarata
SOGLIA_DISPENSA = 0.60     # ...e nell'intera dispensa
SOGLIA_PASSAGGIO = 0.50    # passaggio dell'originale: quota di parole trovate nella dispensa
PAROLE_PASSAGGIO = 120
MAX_PASSAGGI = 60
SOGLIA_COMPLETA_UNITA = 0.25
SOGLIA_COMPLETA_PASSAGGI = 0.40
SOGLIA_COMPLETA_ESCLUSE = 0.30

def radice(w):
    return w.lower()[:6]

RADICI_GENERICHE = {radice(w) for w in GENERICHE}

def radici(testo):
    t = re.sub(r"\[[^\]]*\]", " ", testo)
    t = re.sub(r"\((?:pag|slide|p\.|pp\.)[^)]*\)", " ", t, flags=re.I)
    return {radice(w) for w in PAROLA.findall(t)} - RADICI_GENERICHE

def quota(rad, presenti):
    return len(rad & presenti) / len(rad) if rad else 1.0

def corpi_sezioni(dispensa):
    """Radici delle parole di ogni sezione, sottosezioni comprese (chiave = titolo in minuscolo)."""
    corpo, pila = {}, []
    for riga in dispensa.splitlines():
        m = re.match(r"^(#+)\s*(.*)$", riga)
        if m:
            liv, titolo = len(m.group(1)), m.group(2).strip().lower()
            pila = [x for x in pila if x[0] < liv] + [(liv, titolo)]
            corpo.setdefault(titolo, [])
            continue
        for _, t in pila:
            corpo[t].append(riga)
    return {t: radici("\n".join(r)) for t, r in corpo.items()}

def passaggi_originale(percorso, presenti):
    """Divide l'originale in blocchi di circa 120 parole e dice quanto ciascuno e riscontrato nella dispensa."""
    parole = [(w, n) for n, riga in enumerate(leggi(percorso).splitlines(), 1) for w in riga.split()]
    out = []
    for i in range(0, len(parole), PAROLE_PASSAGGIO):
        blocco = parole[i:i + PAROLE_PASSAGGIO]
        rad = radici(" ".join(w for w, _ in blocco))
        if len(rad) < 12:
            continue
        out.append({"file": percorso, "righe": "%d-%d" % (blocco[0][1], blocco[-1][1]),
                    "inizio": " ".join(w for w, _ in blocco[:12]),
                    "copertura_lessicale": round(quota(rad, presenti), 2)})
    return out

def estrai(testo):
    return {
        "articoli": {re.sub(r"[\s-]", "", a.lower()) for a in ART.findall(testo)},
        "leggi": {"%s/%s" % x for x in LEGGE.findall(testo)},
        "dati": {"%s %s" % (a, b.lower()) for a, b in DATO.findall(testo)},
    }

def leggi(p):
    with open(p, encoding="utf-8", errors="replace") as f:
        return f.read()

def main():
    a = argparse.ArgumentParser()
    a.add_argument("--dispensa", required=True)
    a.add_argument("--copertura", required=True)
    a.add_argument("--schede", nargs="+", required=True)
    a.add_argument("--testi", nargs="*", default=[])
    a.add_argument("--ufficiali", nargs="*", default=[], help="fonti ufficiali: ammesse ma non obbligatorie")
    a.add_argument("--modelli", default="/tmp/academic/modello")
    a.add_argument("--uscita", required=True)
    a.add_argument("--rapporto-precedente", help="in caso di ripresa: prova del modello gia salvata")
    o = a.parse_args()

    dispensa = leggi(o.dispensa)
    titoli = [re.sub(r"^#+\s*", "", r).strip().lower() for r in dispensa.splitlines() if r.startswith("#")]
    unita, testo_unita = [], {}
    for p in o.schede:
        for codice, t in re.findall(r"^\s*- \[(F\d+-U\d+)\]\s*(.*)$", leggi(p), re.M):
            unita.append(codice)
            testo_unita[codice] = t
    try:
        copertura = json.loads(leggi(o.copertura))
    except ValueError:
        copertura = {}
    scoperte = [u for u in unita if u not in copertura]
    sezioni_false = sorted({u for u, s in copertura.items()
                            if not str(s).upper().startswith("ESCLUSA:") and str(s).strip().lower() not in titoli})
    escluse = {u: s for u, s in copertura.items() if str(s).upper().startswith("ESCLUSA:")}

    fonti = estrai("\n".join(leggi(p) for p in o.testi + o.schede))
    mie = estrai(dispensa)
    mancanti = {k: sorted(fonti[k] - mie[k]) for k in fonti}
    ammessi = estrai("\n".join(leggi(p) for p in o.ufficiali if os.path.exists(p)))
    aggiunti = {k: sorted(mie[k] - fonti[k] - ammessi[k]) for k in fonti}

    # Controllo lessicale: unita dichiarate coperte ma senza il loro contenuto, e passaggi degli originali senza riscontro.
    tutte = radici(dispensa)
    sezioni = corpi_sezioni(dispensa)
    non_riscontrate = []
    for u in unita:
        if u not in copertura or u in escluse:
            continue
        rad = radici(testo_unita.get(u, ""))
        if len(rad) < 3:
            continue
        titolo = str(copertura[u]).strip().lower()
        in_sezione = quota(rad, sezioni[titolo]) if titolo in sezioni else 0.0
        if in_sezione < SOGLIA_SEZIONE and quota(rad, tutte) < SOGLIA_DISPENSA:
            non_riscontrate.append({"id": u, "testo": testo_unita[u][:160], "sezione": copertura[u],
                                    "copertura_sezione": round(in_sezione, 2)})
    passaggi = []
    for p in o.testi:
        if os.path.exists(p):
            passaggi += passaggi_originale(p, tutte)
    passaggi_deboli = sorted((x for x in passaggi if x["copertura_lessicale"] < SOGLIA_PASSAGGIO),
                             key=lambda x: x["copertura_lessicale"])
    escluse_da_verificare = [{"id": u, "motivo": str(s), "testo": testo_unita.get(u, "")[:160]}
                             for u, s in sorted(escluse.items())]

    # Modalita di revisione: "mirata" solo se i segnali sono pochi e gli originali sono stati confrontati.
    sospette = set(scoperte) | set(sezioni_false) | {x["id"] for x in non_riscontrate}
    if not unita or not copertura:
        modalita, motivo = "completa", "nessuna unita o copertura leggibile"
    elif not passaggi:
        modalita, motivo = "completa", "nessun testo originale da confrontare"
    elif len(sospette) / len(unita) > SOGLIA_COMPLETA_UNITA:
        modalita, motivo = "completa", "troppe unita sospette (%d su %d)" % (len(sospette), len(unita))
    elif len(passaggi_deboli) / len(passaggi) > SOGLIA_COMPLETA_PASSAGGI:
        modalita, motivo = "completa", "troppi passaggi senza riscontro (%d su %d)" % (len(passaggi_deboli), len(passaggi))
    elif len(escluse) / len(unita) > SOGLIA_COMPLETA_ESCLUSE:
        modalita, motivo = "completa", "troppe unita escluse (%d su %d)" % (len(escluse), len(unita))
    else:
        modalita, motivo = "mirata", "pochi punti sospetti"

    modelli = []
    for p in glob.glob(os.path.join(o.modelli, "*.json")):
        modelli += json.loads(leggi(p)).get("modelli", [])
    if not modelli and o.rapporto_precedente:
        modelli = json.loads(leggi(o.rapporto_precedente)).get("modelli", [])
    opus = bool(modelli) and all("opus" in m for m in modelli)

    r = {
        "modello_ok": opus, "modelli": sorted(set(modelli)),
        "unita_totali": len(unita), "unita_scoperte": scoperte,
        "sezioni_inesistenti": sezioni_false, "unita_escluse": escluse,
        "nelle_fonti_ma_non_in_dispensa": mancanti,
        "in_dispensa_ma_non_nelle_fonti": aggiunti,
        "manca_punti_da_verificare": "punti da verificare" not in dispensa.lower(),
        "parole_dispensa": len(dispensa.split()),
        "modalita_revisione": modalita, "motivo_modalita": motivo,
        "unita_non_riscontrate": non_riscontrate,
        "passaggi_da_controllare": passaggi_deboli[:MAX_PASSAGGI],
        "passaggi_totali": len(passaggi), "passaggi_senza_riscontro": len(passaggi_deboli),
        "escluse_da_verificare": escluse_da_verificare,
    }
    r["da_rivedere"] = bool(scoperte or sezioni_false or not unita or r["manca_punti_da_verificare"]
                            or any(mancanti.values()) or any(aggiunti.values()) or non_riscontrate or passaggi_deboli)
    with open(o.uscita, "w", encoding="utf-8") as f:
        json.dump(r, f, ensure_ascii=False, indent=1)
    print(json.dumps(r, ensure_ascii=False, indent=1))

if __name__ == "__main__":
    main()
