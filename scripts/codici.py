#!/usr/bin/env python3
"""Testo VIGENTE degli articoli dei codici, dal servizio ufficiale Normattiva Open Data.
Uso: codici.py cp:357 cp:371-bis cpp:192 cc:2043 --uscita articoli.md
Codici: cp, cpp, cc, cpc, cost. Non inventa nulla: se non è certo scrive lo stato e basta."""
import argparse, datetime, http.client, os, re, sys, time, urllib.error, urllib.request, zipfile
import xml.etree.ElementTree as ET

INDIRIZZO = ("https://api.normattiva.it/t/normattiva.api/bff-opendata/v1/api/v1/collections/"
             "download/collection-preconfezionata?nome=Codici&formato=AKN&formatoRichiesta=V")
# codice: (nome, codice redazionale, estremi nella URN)
CODICI = {
    "cp": ("Codice penale", "030U1398", "1930-10-19;1398"),
    "cpp": ("Codice di procedura penale", "088G0492", "1988-09-22;447"),
    "cc": ("Codice civile", "042U0262", "1942-03-16;262"),
    "cpc": ("Codice di procedura civile", "040U1443", "1940-10-28;1443"),
    "cost": ("Costituzione", "047U0001", "costituzione"),
}

def locale(x):
    return x.tag.rsplit("}", 1)[-1]

TENTATIVI = 8

def scarica(cartella, indirizzo=None):
    """Scarica a pezzi e riprende da dove si e interrotto (errore tipico: IncompleteRead su file grandi).
    Il file si chiama codici.zip solo se e completo e leggibile."""
    indirizzo = indirizzo or INDIRIZZO
    os.makedirs(cartella, exist_ok=True)
    zip_ = os.path.join(cartella, "codici.zip")
    if zipfile.is_zipfile(zip_):
        return zip_
    parziale = zip_ + ".parte"
    ultimo = None
    for tentativo in range(TENTATIVI):
        fatti = os.path.getsize(parziale) if os.path.exists(parziale) else 0
        richiesta = urllib.request.Request(indirizzo, headers={"Range": "bytes=%d-" % fatti} if fatti else {})
        try:
            with urllib.request.urlopen(richiesta, timeout=120) as r:
                if fatti and r.status != 206:      # il server non riprende: si riparte da zero
                    fatti = 0
                with open(parziale, "ab" if fatti else "wb") as f:
                    while True:
                        pezzo = r.read(1 << 16)
                        if not pezzo:
                            break
                        f.write(pezzo)
        except http.client.IncompleteRead as e:     # il pezzo arrivato e valido: si tiene e si riprende
            with open(parziale, "ab" if fatti else "wb") as f:
                f.write(e.partial)
            ultimo = e
        except urllib.error.HTTPError as e:
            if e.code == 416 and zipfile.is_zipfile(parziale):   # gia tutto scaricato
                break
            if e.code == 416:
                os.remove(parziale)
            ultimo = e
        except (urllib.error.URLError, OSError, http.client.HTTPException) as e:
            ultimo = e
        if os.path.exists(parziale) and zipfile.is_zipfile(parziale):
            break
        time.sleep(min(2 * (tentativo + 1), 10))
    if not (os.path.exists(parziale) and zipfile.is_zipfile(parziale)):
        raise RuntimeError("download incompleto dopo %d tentativi (%s)" % (TENTATIVI, ultimo))
    os.replace(parziale, zip_)
    return zip_

def documenti(zip_, sigla):
    """Solo i file che SONO quel codice (nome del file o dati identificativi), non quelli che lo citano."""
    _, redazionale, urn = CODICI[sigla]
    chiavi = (redazionale.lower(), urn if sigla != "cost" else "stato:costituzione")
    with zipfile.ZipFile(zip_) as z:
        for nome in z.namelist():
            if not nome.lower().endswith(".xml"):
                continue
            try:
                radice = ET.fromstring(z.read(nome))
            except ET.ParseError:
                continue
            identita = " ".join(v for x in radice.iter() if locale(x).startswith("FRBR")
                                for v in x.attrib.values()).lower()
            if redazionale.lower() in nome.lower() or any(k in identita for k in chiavi):
                yield nome, radice

def numero(testo):
    m = re.search(r"(\d+)(?:\s*[-.]?\s*(bis|ter|quater|quinquies|sexies|septies|octies))?", testo or "", re.I)
    return (m[1] + ("-" + m[2].lower() if m[2] else "")) if m else ""

def righe(articolo):
    fuori = []
    def visita(x):
        if locale(x) in ("p", "num", "heading"):
            t = re.sub(r"\s+", " ", "".join(x.itertext())).strip()
            if t:
                fuori.append(t)
            return
        if x.text and x.text.strip():
            fuori.append(re.sub(r"\s+", " ", x.text).strip())
        for figlio in x:
            visita(figlio)
            if figlio.tail and figlio.tail.strip():
                fuori.append(re.sub(r"\s+", " ", figlio.tail).strip())
    visita(articolo)
    return fuori

def cerca(zip_, sigla, richiesto):
    trovati = []
    for _, radice in documenti(zip_, sigla):
        in_allegato = {id(a) for blocco in radice.iter() if locale(blocco) in ("attachments", "attachment")
                       for a in blocco.iter() if locale(a) == "article"}
        for a in radice.iter():
            if locale(a) != "article":
                continue
            num = next((f for f in a if locale(f) == "num"), None)
            if num is not None and numero("".join(num.itertext())) == richiesto:
                trovati.append((id(a) in in_allegato, "\n".join(righe(a))))
    # negli atti di approvazione il codice sta nell'allegato: ha la precedenza sugli articoli del decreto
    if any(allegato for allegato, _ in trovati):
        trovati = [t for t in trovati if t[0]]
    testi = sorted({t for _, t in trovati})
    if len(testi) == 1:
        return "trovato", testi[0]
    return ("ambiguo" if testi else "non trovato"), ""

def main():
    a = argparse.ArgumentParser()
    a.add_argument("articoli", nargs="*")
    a.add_argument("--uscita", required=True)
    a.add_argument("--cartella", default="/tmp/academic/codici")
    o = a.parse_args()
    oggi = datetime.date.today().strftime("%d/%m/%Y")
    try:
        zip_, errore = scarica(o.cartella), ""
    except Exception as e:
        zip_, errore = None, "%s: %s" % (type(e).__name__, e)
    blocchi, conta = [], 0
    for voce in o.articoli:
        sigla, _, n = voce.lower().partition(":")
        if sigla not in CODICI or not numero(n):
            blocchi.append("## %s\nStato: richiesta non valida" % voce)
            continue
        stato, testo = cerca(zip_, sigla, numero(n)) if zip_ else ("non disponibile", "")
        conta += stato == "trovato"
        blocco = "## %s, art. %s\nStato: %s" % (CODICI[sigla][0], numero(n), stato)
        if testo:
            blocco += "\nFonte: Normattiva, testo vigente al %s\n\n%s" % (oggi, testo)
        blocchi.append(blocco)
    with open(o.uscita, "w", encoding="utf-8") as f:
        f.write("\n\n".join(blocchi) + ("\n\nERRORE DI SCARICAMENTO: " + errore if errore else "") + "\n")
    print("Articoli trovati: %d su %d%s" % (conta, len(o.articoli), " - " + errore if errore else ""))

if __name__ == "__main__":
    main()
