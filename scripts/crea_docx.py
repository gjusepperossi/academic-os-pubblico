#!/usr/bin/env python3
"""Uso: crea_docx.py --titolo "..." --uscita x.docx --controllo rapporto.json bozza.md
       crea_docx.py --titolo "..." --uscita x.docx --complessiva L01.md L02.md

La bozza inizia con tre righe:   # MATERIA  /  Lezione N — GG/MM/AAAA  /  argomento
I riquadri si scrivono come citazione:   > DEFINIZIONE — titolo   /   > testo..."""
import argparse, json, re, sys
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

FONT = "Arial"
# etichetta: (colore bordo e titolo, sfondo)
RIQUADRI = {
    "DEFINIZIONE": ("2F5597", "E8F0FA"),
    "DISTINZIONE": ("7030A0", "F3ECF9"),
    "TESTO NORMATIVO": ("595959", "F2F2F2"),
    "OPINIONE DEL DOCENTE": ("C55A11", "FFF2E5"),
    "ESEMPIO DEL DOCENTE": ("38761D", "EAF5EA"),
    "SENTENZA": ("1F7A8C", "E6F4F7"),
}
ETICHETTA = re.compile(r"^\**\[?(%s)\]?\**\s*(?:[—–:-]\s*(.*))?$" % "|".join(RIQUADRI), re.I)
BLU = "1F3864"

def nodo(nome, **attributi):
    x = OxmlElement("w:" + nome)
    for k, v in attributi.items():
        x.set(qn("w:" + k), str(v))
    return x

def campo(paragrafo, istruzione):
    f = nodo("fldSimple", instr=istruzione)
    paragrafo._p.append(f)

def ricco(p, testo, misura=None):
    for pezzo in re.split(r"(\*\*.+?\*\*|\*[^*\s][^*]*?\*)", testo):
        if pezzo.startswith("**") and pezzo.endswith("**") and len(pezzo) > 4:
            r = p.add_run(pezzo[2:-2]); r.bold = True
        elif pezzo.startswith("*") and pezzo.endswith("*") and len(pezzo) > 2:
            r = p.add_run(pezzo[1:-1]); r.italic = True
        elif pezzo:
            r = p.add_run(pezzo)
        else:
            continue
        if misura:
            r.font.size = Pt(misura)

def spazi(p, dopo=6, prima=0, linea=1.2):
    f = p.paragraph_format
    f.space_after, f.space_before, f.line_spacing = Pt(dopo), Pt(prima), linea

def riga_sotto(p, colore=BLU):
    bordo = nodo("pBdr")
    bordo.append(nodo("bottom", val="single", sz=8, space=6, color=colore))
    p._p.get_or_add_pPr().insert_element_before(bordo, "w:shd", "w:tabs", "w:spacing", "w:ind", "w:jc", "w:rPr")

def centrato(doc, testo, misura, grassetto=False, corsivo=False, colore=None):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    spazi(p, dopo=3, linea=1.0)
    r = p.add_run(testo)
    r.font.size, r.bold, r.italic = Pt(misura), grassetto, corsivo
    if colore:
        r.font.color.rgb = RGBColor.from_string(colore)
    return p

def intestazione(testo, titolo):
    """Separa le righe iniziali della bozza: (materia, lezione, argomento, resto)."""
    righe = testo.lstrip().splitlines()
    if not righe or not righe[0].startswith("# "):
        return titolo, "", "", testo
    materia, lezione, argomento, i = righe[0][2:].replace("**", "").strip(), "", "", 1
    vecchio = re.match(r"(.+?)\s*[–—-]\s*Lezione\s+(\d+)\s*\(([\d/.]+)\)\s*:?\s*(.*)", materia)
    if vecchio:
        materia, lezione, argomento = vecchio[1], "Lezione %s — %s" % (vecchio[2], vecchio[3]), vecchio[4]
    else:
        while i < len(righe) and not righe[i].startswith(("#", ">", "|", "-")):
            r = righe[i].strip().strip("*")
            if r:
                if not lezione and re.match(r"Lezione\b", r):
                    lezione = r
                elif lezione and not argomento:
                    argomento = r
                else:
                    break
            i += 1
    return materia, lezione, argomento, "\n".join(righe[i:])

def blocco_titolo(doc, materia, lezione, argomento):
    p = centrato(doc, materia.upper(), 18, grassetto=True, colore=BLU)
    if lezione:
        p = centrato(doc, lezione, 13, grassetto=True)
    if argomento:
        p = centrato(doc, argomento, 12, corsivo=True)
    riga_sotto(p)
    p.paragraph_format.space_after = Pt(12)

def corpo(contenitore, riga, primo=None, misura=None):
    """Aggiunge un paragrafo, un punto elenco o un punto numerato."""
    punto = re.match(r"(\s*)[-*•]\s+(.*)", riga)
    numero = re.match(r"\s*\d+[.)]\s+", riga)
    p = primo or contenitore.add_paragraph()
    if punto:
        p.style = "List Bullet 2" if len(punto.group(1)) >= 2 else "List Bullet"
        ricco(p, punto.group(2), misura)
        spazi(p, dopo=3, linea=1.15)
    else:
        if numero:
            # il numero resta scritto: evita numerazioni che continuano tra sezioni
            p.style = "List Paragraph"
        ricco(p, riga.strip(), misura)
        spazi(p, dopo=4 if numero else 6)
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

def riquadro(doc, etichetta, titolo, righe):
    colore, sfondo = RIQUADRI[etichetta]
    t = doc.add_table(rows=1, cols=1)
    cella = t.cell(0, 0)
    cella.width = Cm(16)
    proprieta = cella._tc.get_or_add_tcPr()
    bordi = nodo("tcBorders")
    for lato in ("top", "left", "bottom", "right"):
        bordi.append(nodo(lato, val="single", sz=24, space=0, color=colore) if lato == "left"
                     else nodo(lato, val="nil"))
    proprieta.append(bordi)
    proprieta.append(nodo("shd", val="clear", fill=sfondo))
    margini = nodo("tcMar")
    for lato, w in (("top", 120), ("left", 200), ("bottom", 80), ("right", 200)):
        margini.append(nodo(lato, w=w, type="dxa"))
    proprieta.append(margini)
    p = cella.paragraphs[0]
    spazi(p, dopo=4, linea=1.0)
    r = p.add_run(etichetta + (" — " + titolo.replace("*", "") if titolo else ""))
    r.bold, r.font.size = True, Pt(9.5)
    r.font.color.rgb = RGBColor.from_string(colore)
    for riga in righe:
        corpo(cella, riga, misura=10.5)
        cella.paragraphs[-1].paragraph_format.space_after = Pt(4)
    spazi(doc.add_paragraph(), dopo=0, linea=0.8)

def tabella(doc, righe):
    n = max(len(x) for x in righe)
    t = doc.add_table(rows=len(righe), cols=n, style="Table Grid")
    for a, riga in enumerate(righe):
        for b, testo in enumerate(riga):
            cella = t.cell(a, b)
            p = cella.paragraphs[0]
            spazi(p, dopo=2, linea=1.0)
            ricco(p, testo, 10)
            if a == 0 or b == 0:
                cella._tc.get_or_add_tcPr().append(nodo("shd", val="clear", fill=BLU if a == 0 else "F2F2F2"))
            if a == 0:
                for r in p.runs:
                    r.bold, r.font.color.rgb = True, RGBColor(255, 255, 255)
    spazi(doc.add_paragraph(), dopo=0, linea=0.8)

def aggiungi(doc, testo, scarto=0):
    """scarto: nella complessiva la numerazione delle sezioni continua tra le lezioni."""
    righe, i, massimo = testo.splitlines(), 0, scarto
    sposta = lambda m: m[1] + str(int(m[2]) + scarto)
    while i < len(righe):
        r = righe[i].rstrip()
        if scarto:
            r = re.sub(r"(§\s*)(\d+)", sposta, r)
        if not r or re.fullmatch(r"\s*[-_*═─]{3,}\s*", r):
            i += 1
            continue
        h = re.match(r"(#{1,4})\s+(.*)", r)
        if h:
            titolo = h.group(2).replace("**", "")
            livello = max(1, min(3, len(h.group(1)) - 1))
            num = re.match(r"(\d+)([.\s].*)", titolo)
            if num:
                numero = int(num[1]) + scarto
                massimo = max(massimo, numero)
                titolo = str(numero) + num[2]
            doc.add_heading(titolo, level=livello)
        elif r.lstrip().startswith("|"):
            tab = []
            while i < len(righe) and righe[i].lstrip().startswith("|"):
                celle = [c.strip() for c in righe[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-+:?", c) for c in celle):
                    tab.append(celle)
                i += 1
            tabella(doc, tab)
            continue
        elif r.startswith(">"):
            blocco = []
            while i < len(righe) and righe[i].startswith(">"):
                x = re.sub(r"^>\s?", "", righe[i].rstrip())
                if scarto:
                    x = re.sub(r"(§\s*)(\d+)", sposta, x)
                if x.strip():
                    if ETICHETTA.match(x.strip()) and blocco:
                        break  # due riquadri attaccati
                    blocco.append(x)
                i += 1
            if not blocco:
                continue
            e = ETICHETTA.match(blocco[0].strip())
            if e:
                riquadro(doc, e[1].upper(), (e[2] or "").strip(), blocco[1:])
            else:
                for x in blocco:
                    corpo(doc, x)
                    doc.paragraphs[-1].paragraph_format.left_indent = Cm(1)
            continue
        else:
            corpo(doc, r)
        i += 1
    return massimo

def stile(doc, nome, misura, colore=None, prima=0, dopo=0):
    s = doc.styles[nome]
    s.font.name, s.font.size = FONT, Pt(misura)
    caratteri = s.element.get_or_add_rPr().get_or_add_rFonts()
    for k in list(caratteri.attrib):
        if k.endswith("Theme"):
            del caratteri.attrib[k]
    for k in ("ascii", "hAnsi", "cs", "eastAsia"):
        caratteri.set(qn("w:" + k), FONT)
    if colore:
        s.font.color.rgb, s.font.bold, s.font.italic = RGBColor.from_string(colore), True, False
        f = s.paragraph_format
        f.space_before, f.space_after, f.keep_with_next = Pt(prima), Pt(dopo), True

def main():
    a = argparse.ArgumentParser()
    a.add_argument("--titolo", required=True)
    a.add_argument("--uscita", required=True)
    a.add_argument("--controllo")
    a.add_argument("--complessiva", action="store_true")
    a.add_argument("fonti", nargs="+")
    o = a.parse_args()
    if not o.complessiva:
        if not o.controllo or not json.load(open(o.controllo)).get("modello_ok"):
            sys.exit("BLOCCATO: non risulta che la bozza sia stata scritta da Opus.")
    doc = Document()
    s = doc.sections[0]
    s.page_height, s.page_width = Cm(29.7), Cm(21)
    s.left_margin = s.right_margin = s.top_margin = s.bottom_margin = Cm(2.5)
    stile(doc, "Normal", 11)
    stile(doc, "Heading 1", 15, BLU, prima=18, dopo=8)
    stile(doc, "Heading 2", 12.5, "2F5597", prima=12, dopo=6)
    stile(doc, "Heading 3", 11.5, "404040", prima=10, dopo=4)
    piede = s.footer.paragraphs[0]
    piede.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    campo(piede, "PAGE")
    scarto = 0
    for f in o.fonti:
        materia, lezione, argomento, resto = intestazione(open(f, encoding="utf-8").read(), o.titolo)
        blocco_titolo(doc, materia, lezione, argomento)
        ultimo = aggiungi(doc, resto, scarto)
        if o.complessiva:
            scarto = ultimo
    doc.save(o.uscita)
    print("Creato", o.uscita)

if __name__ == "__main__":
    main()
