#!/usr/bin/env python3
"""Uso: prepara_fonte.py FILE CARTELLA_USCITA
Produce testo.txt, le immagini delle pagine da guardare e manifest.json."""
import json, os, shutil, subprocess, sys

def esegui(*cmd):
    return subprocess.run(cmd, check=True, capture_output=True, text=True).stdout

def immagine(percorso, uscita):
    from PIL import Image, ImageOps
    try:
        import pillow_heif
        pillow_heif.register_heif_opener()
    except ImportError:
        pass
    im = ImageOps.exif_transpose(Image.open(percorso)).convert("RGB")
    im.thumbnail((1600, 1600))
    dest = os.path.join(uscita, "pagina-001.png")
    im.save(dest)
    return [dest]

def note_relatore(percorso):
    try:
        from pptx import Presentation
        righe = []
        for n, slide in enumerate(Presentation(percorso).slides, 1):
            if slide.has_notes_slide:
                t = slide.notes_slide.notes_text_frame.text.strip() if slide.notes_slide.notes_text_frame else ""
                if t:
                    righe.append("[Note slide %d] %s" % (n, t))
        return "\n".join(righe)
    except Exception as e:
        return "[Note del relatore non lette: %s]" % e

def pdf(percorso, uscita, tutte):
    info = dict(r.split(":", 1) for r in esegui("pdfinfo", percorso).splitlines() if ":" in r)
    n = int(info.get("Pages", "0").strip())
    misure = info.get("Page size", "").split()
    orizzontale = len(misure) >= 3 and float(misure[0]) > float(misure[2])
    con_immagini = set()
    for r in esegui("pdfimages", "-list", percorso).splitlines()[2:]:
        c = r.split()
        if len(c) > 4 and c[0].isdigit() and int(c[3]) > 150 and int(c[4]) > 150:
            con_immagini.add(int(c[0]))
    testo, pagine = [], []
    for i in range(1, n + 1):
        t = esegui("pdftotext", "-layout", "-f", str(i), "-l", str(i), percorso, "-").strip()
        testo.append("===== PAGINA %d =====\n%s" % (i, t))
        if tutte or orizzontale or i in con_immagini or len(t) < 200:
            radice = os.path.join(uscita, "pagina-%03d" % i)
            esegui("pdftoppm", "-png", "-singlefile", "-f", str(i), "-l", str(i),
                   "-scale-to", "1100", percorso, radice)
            pagine.append(radice + ".png")
    return "\n\n".join(testo), pagine, n

def main():
    sorgente, uscita = sys.argv[1], sys.argv[2]
    os.makedirs(uscita, exist_ok=True)
    est = os.path.splitext(sorgente)[1].lower()
    testo, pagine, n, avvisi = "", [], 0, []
    if est in (".txt", ".md", ".csv"):
        testo, n = open(sorgente, encoding="utf-8", errors="replace").read(), 1
    elif est in (".jpg", ".jpeg", ".png", ".heic", ".heif", ".webp"):
        pagine, n = immagine(sorgente, uscita), 1
    elif est == ".pdf":
        testo, pagine, n = pdf(sorgente, uscita, False)
    elif est in (".pptx", ".ppt", ".odp", ".docx", ".doc", ".odt", ".rtf"):
        tmp = os.path.join(uscita, "conv")
        os.makedirs(tmp, exist_ok=True)
        esegui("soffice", "--headless", "--convert-to", "pdf", "--outdir", tmp, sorgente)
        creato = os.path.join(tmp, os.path.splitext(os.path.basename(sorgente))[0] + ".pdf")
        slide = est in (".pptx", ".ppt", ".odp")
        testo, pagine, n = pdf(creato, uscita, slide)
        if est == ".pptx":
            testo += "\n\n" + note_relatore(sorgente)
    else:
        avvisi.append("Formato non gestito: " + est)
    with open(os.path.join(uscita, "testo.txt"), "w", encoding="utf-8") as f:
        f.write(testo)
    if not testo.strip() and not pagine:
        avvisi.append("Nessun contenuto estratto: fonte non valida")
    m = {"testo": os.path.join(uscita, "testo.txt"), "pagine_totali": n,
         "pagine_da_guardare": pagine, "caratteri": len(testo), "avvisi": avvisi}
    with open(os.path.join(uscita, "manifest.json"), "w") as f:
        json.dump(m, f, indent=1)
    print(json.dumps(m, indent=1))

if __name__ == "__main__":
    main()
