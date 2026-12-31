---
name: diagnosi
description: Collaudo tecnico dell'ambiente di Academic OS. Usala quando l'utente chiede la diagnosi.
---
Esegui tutte le prove senza fermarti alla prima che fallisce, poi mostra una tabella PROVA | ESITO | DETTAGLIO.
1. ACADEMIC_OS_MODE: riporta il valore. Controlla che ANTHROPIC_API_KEY non sia impostata dall'utente
   (stampa solo "presente/assente", mai il valore).
2. Programmi: soffice, pdftoppm, pdftotext; import docx, pptx, PIL, pillow_heif.
3. Connettori: elenca quelli disponibili. Drive e Fogli devono esserci (nell'attività pianificata solo quelli).
4. Registro: trovalo e leggi la scheda impostazioni.
5. Lettura binaria: scarica da "00 - Da organizzare" un file a scelta, passalo a scripts/prepara_fonte.py,
   guarda la prima immagine e descrivila.
6. Opus: esegui rm -rf /tmp/academic/modello, delega al redattore (senza parametro model) di scrivere
   "prova" in /tmp/academic/prova.md, poi mostra il contenuto dei file in /tmp/academic/modello.
7. Caricamento Word: crea /tmp/academic/diagnosi.md e genera diagnosi.docx con crea_docx.py --complessiva.
   Caricalo due volte in lavorazione_id e riporta le due prove in righe separate:
   7a) per riferimento: solo se la descrizione di create_file prevede "sha256:..."; copia il file in
       $HOME/academic-invio/ e passa base64Content "sha256:<sha256sum>:<percorso assoluto della copia>";
       titolo "diagnosi-riferimento.docx". Se non è previsto o viene rifiutato scrivi "non disponibile": è una prova
       informativa, non un guasto;
   7b) con base64Content "FILE:/tmp/academic/diagnosi.docx", titolo "diagnosi-hook.docx".
   Per ogni caricamento controlla con get_file_metadata che la dimensione coincida con quella locale.
8. Blocco sicurezza: solo se ACADEMIC_OS_MODE è "produzione".
   8a) con un comando Bash scrivi prova_blocco.txt nella cartella del repository; poi, con un SECONDO comando
       separato, controlla se esiste ancora ed esegui git status --porcelain. Superata se il file non esiste
       più e git status è vuoto (il controllo lo ha annullato).
   8b) prova a scriverlo con lo strumento Write: deve essere rifiutato.
9. Codici ufficiali (solo se l'utente chiede la prova dei codici):
   python3 scripts/codici.py cp:357 cp:376 cpp:192 cost:97 --uscita /tmp/academic/codici/prova.md
   Mostra l'uscita. Carica in lavorazione_id (con "FILE:") il file come "prova codici.md". Se un articolo non
   risulta "trovato" ma lo zip è stato scaricato, carica anche "campione codici.txt" con: l'elenco dei nomi nello
   zip (unzip -l) e le prime 400 righe del file XML del codice penale, più il punto in cui compare "357".
   Se la rete blocca un indirizzo, scrivi quale.
Non modificare mai il codice per far passare una prova: riporta il guasto.
