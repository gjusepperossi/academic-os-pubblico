/**
 * Academic OS - Dashboard.
 * App web privata: si pubblica con "Esegui come: me" e "Chi ha accesso: solo io".
 * Legge e scrive SOLO il Registro. Non avvia Claude e non contiene token:
 * il pulsante aggiunge una richiesta in "esecuzioni", poi ciclo() la avvia entro 5 minuti.
 * Usa le funzioni di Codice.gs (righe_, scrivi_, adesso_).
 */
var STATI_ATTIVI = ['richiesta', 'avviata', 'in_corso'];
var DECISIONI = ['autorizzata', 'negata', 'revocata'];

function doGet() {
  return HtmlService.createHtmlOutputFromFile('Pagina')
    .setTitle('Academic OS')
    .addMetaTag('viewport', 'width=device-width, initial-scale=1')
    .addMetaTag('apple-mobile-web-app-capable', 'yes')
    .addMetaTag('mobile-web-app-capable', 'yes');
}

/* ---------- LETTURA ---------- */
function datiDashboard() {
  var reg = registroDash_();
  var leggi = function (nome) { return righe_(reg.getSheetByName(nome)); };
  var imp = {};
  leggi('impostazioni').forEach(function (r) { imp[r.chiave] = r.valore; });

  var ultimaDecisione = {};
  leggi('autorizzazioni').forEach(function (r) { if (r.lezione_id) ultimaDecisione[r.lezione_id] = r; });

  var file = leggi('file');
  var fontiPerLezione = {};
  file.forEach(function (r) {
    if (r.lezione_id && r.stato !== 'doppione' && r.stato !== 'escluso') {
      (fontiPerLezione[r.lezione_id] = fontiPerLezione[r.lezione_id] || [])
        .push({ nome: r.nome_attuale, tipo: r.tipo, url: 'https://drive.google.com/file/d/' + r.file_id + '/view' });
    }
  });

  var esecuzioni = leggi('esecuzioni').slice(-30).reverse();
  var dispense = leggi('dispense').map(function (r) {
    r.url = r.file_id ? 'https://drive.google.com/file/d/' + r.file_id + '/view' : '';
    return r;
  });

  var calendario = calendario_(reg);
  var c = collegamenti_(imp);
  var materiali = materiali_(reg, file, c.fileInArrivo || [], c.fileInMaterie || []);
  return {
    ora: adesso_(),
    daOrganizzare: c.nDaOrganizzare || 0,
    daChiarire: c.nDaChiarire || 0,
    massimo: imp.max_dispense_per_esecuzione || '',
    esecuzioni: esecuzioni.map(pulisci_),
    lezioni: leggi('lezioni').map(pulisci_),
    materie: leggi('materie').map(pulisci_),
    dispense: dispense.map(pulisci_),
    richieste: leggi('richieste').filter(function (r) { return r.stato !== 'chiusa'; }).map(pulisci_),
    decisioni: Object.keys(ultimaDecisione).map(function (k) { return pulisci_(ultimaDecisione[k]); }),
    fonti: fontiPerLezione,
    materiali: materiali,
    calendario: calendario,
    collegamenti: c
  };
}

/** Programma settimanale: tutte le attivita, da circa 4 mesi fa in poi. La scheda manca finche non arriva il primo programma. */
function calendario_(reg) {
  var s = reg.getSheetByName('calendario');
  if (!s) return [];
  var da = Utilities.formatDate(new Date(Date.now() - 120 * 86400000), 'Europe/Rome', 'yyyy-MM-dd');
  return righe_(s).filter(function (r) { return r.data && r.data >= da; }).map(pulisci_);
}

/** Materiali che la prossima elaborazione userebbe, piu quelli messi da parte. Le scelte sono per file_id. */
function materiali_(reg, file, inArrivo, inMaterie) {
  var esclusi = {};
  var s = reg.getSheetByName('esclusioni');
  if (s) righe_(s).forEach(function (r) { if (r.file_id) esclusi[r.file_id] = r.decisione === 'esclusa'; });
  var voci = {}, ordine = [];
  function metti(id, nome, dove) {
    if (!voci[id]) { voci[id] = { id: id, nome: nome, dove: dove }; ordine.push(id); }
  }
  var nelRegistro = {};
  file.forEach(function (r) {
    if (!r.file_id) return;
    nelRegistro[r.file_id] = r;
    if (r.stato === 'doppione') return;
    var daUsare = r.stato === 'nuovo' || r.stato === 'modificato' || (r.stato === 'classificato' && !r.usato_in_versione);
    if (r.stato !== 'escluso' && !daUsare) return;
    metti(r.file_id, r.nome_attuale, r.lezione_id ? (r.materia + ' (' + r.lezione_id + ')') : 'Da smistare');
  });
  // File arrivati su Drive e non ancora nel Registro (che si aggiorna solo all'elaborazione).
  inArrivo.forEach(function (f) { if (!nelRegistro[f.id]) metti(f.id, f.nome, f.dove); });
  (inMaterie || []).forEach(function (f) { if (!nelRegistro[f.id]) metti(f.id, f.nome, f.dove); });
  return ordine.slice(0, 80).map(function (id) {
    return { id: id, nome: voci[id].nome, dove: voci[id].dove, escluso: !!esclusi[id] };
  });
}

function collegamenti_(imp) {
  var c = { materie: {}, fileInArrivo: [], fileInMaterie: [] };
  try {
    var p = PropertiesService.getScriptProperties();
    var radice = DriveApp.getFolderById(p.getProperty('RADICE_ID'));
    c.radice = radice.getUrl();
    c.registro = 'https://docs.google.com/spreadsheets/d/' + p.getProperty('REGISTRO_ID') + '/edit';
    var it = radice.getFolders();
    while (it.hasNext()) {
      var f = it.next();
      var n = f.getName();
      // I file si contano direttamente su Drive: il Registro si aggiorna solo all'elaborazione.
      if (n === '00 - Da organizzare') { c.daOrganizzare = f.getUrl(); c.nDaOrganizzare = conta_(f); elenca_(f, 'Da organizzare', c.fileInArrivo); }
      if (n === '01 - Da chiarire') { c.daChiarire = f.getUrl(); c.nDaChiarire = conta_(f); elenca_(f, 'Da chiarire', c.fileInArrivo); }
      if (n === '03 - Programmi settimanali') c.programmi = f.getUrl();
      if (n === '05 - Resoconti') c.resoconti = f.getUrl();
      if (n === '02 - Materie') {
        var m = f.getFolders();
        while (m.hasNext()) {
          var x = m.next();
          c.materie[x.getName()] = x.getUrl();
          elenca_(x, x.getName(), c.fileInMaterie, true);   // anche i file messi direttamente nella cartella della materia
        }
      }
    }
  } catch (e) {
    c.errore = 'Collegamenti a Drive non disponibili: ' + String(e.message || e);
  }
  return c;
}

/* ---------- AZIONI (ognuna restituisce i dati aggiornati) ---------- */
/** Mette in coda un avvio, se nessuna elaborazione e gia richiesta o in corso. Ritorna true se l'ha messo in coda. */
function accodaAvvio_() {
  var lucchetto = LockService.getUserLock();
  lucchetto.waitLock(15000);
  try {
    var s = registroDash_().getSheetByName('esecuzioni');
    var righe = righe_(s);
    if (righe.some(function (r) { return STATI_ATTIVI.indexOf(r.stato) >= 0; })) return false;
    var id = 'RUN-' + Utilities.formatDate(new Date(), 'Europe/Rome', 'yyyyMMdd-HHmmss');
    if (righe.some(function (r) { return r.run_id === id; })) {
      Utilities.sleep(1100);
      id = 'RUN-' + Utilities.formatDate(new Date(), 'Europe/Rome', 'yyyyMMdd-HHmmss');
    }
    aggiungi_(s, [id, adesso_(), 'dashboard', 'richiesta', '', '', '', '', '']);
    return true;
  } finally {
    lucchetto.releaseLock();
  }
}

function premiElabora() {
  if (!accodaAvvio_()) return esito_('Un\'elaborazione è già in corso: non ne ho avviata un\'altra.');
  return esito_('Fatto: l\'elaborazione parte entro 5 minuti. Puoi chiudere la pagina.');
}

function rispondi(id, testo) {
  testo = String(testo || '').trim();
  if (!testo) return esito_('Scrivi una risposta prima di inviare.');
  if (testo.length > 3000) return esito_('Risposta troppo lunga (massimo 3000 caratteri).');
  var s = registroDash_().getSheetByName('richieste');
  var r = righe_(s).filter(function (x) { return x.id === String(id); })[0];
  if (!r) return esito_('Domanda non trovata: aggiorna la pagina.');
  if (r.stato === 'chiusa') return esito_('Questa domanda è già chiusa.');
  scrivi_(s, r._riga, { risposta: testo_(testo), stato: 'risposta' });
  return esito_('Risposta salvata: verrà usata alla prossima elaborazione.');
}

function decidi(lezioneId, decisione) {
  lezioneId = String(lezioneId || '');
  if (DECISIONI.indexOf(decisione) < 0) return esito_('Scelta non valida.');
  var reg = registroDash_();
  var esiste = righe_(reg.getSheetByName('lezioni')).some(function (r) { return r.lezione_id === lezioneId; });
  if (!esiste) return esito_('Lezione non trovata: aggiorna la pagina.');
  aggiungi_(reg.getSheetByName('autorizzazioni'), [adesso_(), lezioneId, decisione, 'dashboard']);
  if (decisione !== 'revocata') {
    var s = reg.getSheetByName('richieste');
    righe_(s).forEach(function (r) {
      if (r.tipo === 'autorizzazione' && r.stato !== 'chiusa' && r.riferimento.indexOf(lezioneId) >= 0) {
        scrivi_(s, r._riga, { stato: 'chiusa', risposta: decisione + ' (dashboard)' });
      }
    });
  }
  // Il sì non deve fermarsi: se nessuna elaborazione e attiva ne parte una; se e attiva, la riprende a fine lavoro.
  var avviata = decisione === 'autorizzata' ? accodaAvvio_() : false;
  var testi = {
    autorizzata: avviata
      ? 'Autorizzata: la dispensa parte entro 5 minuti. Puoi chiudere la pagina.'
      : 'Autorizzata: l\'elaborazione in corso la farà appena finisce il lavoro attuale.',
    negata: 'Va bene, per ora questa lezione resta ferma.',
    revocata: 'Decisione annullata: il sistema te lo richiederà.'
  };
  return esito_(testi[decisione]);
}

/** Mette da parte un materiale (usare = false) o lo rimette tra quelli da usare (usare = true). */
function usaMateriale(fileId, usare) {
  fileId = String(fileId || '');
  if (!/^[A-Za-z0-9_-]{10,}$/.test(fileId)) return esito_('Materiale non valido: aggiorna la pagina.');
  var radiceId = PropertiesService.getScriptProperties().getProperty('RADICE_ID');
  var nome;
  try {
    var file = DriveApp.getFileById(fileId);
    if (!dentro_(file, radiceId)) return esito_('Questo file non è in Academic OS: non lo tocco.');
    nome = file.getName();
  } catch (e) {
    return esito_('Materiale non trovato: aggiorna la pagina.');
  }
  var lucchetto = LockService.getScriptLock();
  lucchetto.waitLock(15000);
  try {
    var reg = registroDash_();
    var s = reg.getSheetByName('esclusioni');
    if (!s) {
      s = reg.insertSheet('esclusioni');
      s.getRange(1, 1, 1, SCHEDE.esclusioni.length).setValues([SCHEDE.esclusioni]);
    }
    aggiungi_(s, [adesso_(), fileId, nome, usare ? 'usabile' : 'esclusa', 'dashboard']);
    // Se il file e gia nel Registro lo stato cambia subito; altrimenti lo fa l'inventario alla prossima elaborazione.
    var sf = reg.getSheetByName('file');
    var r = righe_(sf).filter(function (x) { return x.file_id === fileId; })[0];
    if (r && r.stato !== 'doppione') {
      if (!usare && r.stato !== 'escluso') scrivi_(sf, r._riga, { stato: 'escluso' });
      if (usare && r.stato === 'escluso') scrivi_(sf, r._riga, { stato: r.lezione_id ? 'classificato' : 'nuovo' });
    }
  } finally {
    lucchetto.releaseLock();
  }
  return esito_(usare ? 'Rimesso tra i materiali da usare.' : 'Messo da parte: non verrà usato finché non lo riattivi.');
}

function impostaEsame(materia, data) {
  data = String(data || '').trim();
  if (data && !/^\d{4}-\d{2}-\d{2}$/.test(data)) return esito_('Data non valida.');
  var s = registroDash_().getSheetByName('materie');
  var r = righe_(s).filter(function (x) { return x.materia === String(materia); })[0];
  if (!r) return esito_('Materia non trovata: aggiorna la pagina.');
  scrivi_(s, r._riga, { data_esame: data });
  return esito_(data ? 'Data d\'esame salvata.' : 'Data d\'esame tolta.');
}

/* ---------- utilita della Dashboard ---------- */
function registroDash_() {
  return SpreadsheetApp.openById(PropertiesService.getScriptProperties().getProperty('REGISTRO_ID'));
}
function esito_(messaggio) {
  var d = datiDashboard();
  d.messaggio = messaggio;
  return d;
}
function aggiungi_(s, valori) {
  s.getRange(s.getLastRow() + 1, 1, 1, valori.length).setNumberFormat('@')
    .setValues([valori.map(testo_)]);
}
/** Il testo scritto dall'utente resta testo: mai una formula (uno spazio davanti la disinnesca). */
function testo_(v) {
  v = String(v);
  return /^[=+\-@]/.test(v) ? ' ' + v : v;
}
function elenca_(cartella, dove, uscita, saltaDispense) {
  var it = cartella.getFiles();
  while (it.hasNext() && uscita.length < 300) {
    var f = it.next();
    if (f.getMimeType() === 'application/vnd.google-apps.shortcut') continue;
    uscita.push({ id: f.getId(), nome: f.getName(), dove: dove });
  }
  var sotto = cartella.getFolders();
  while (sotto.hasNext()) {
    var c = sotto.next();
    if (saltaDispense && c.getName() === 'Dispense') continue;   // le dispense prodotte non sono materiali
    elenca_(c, dove, uscita, saltaDispense);
  }
}
function conta_(cartella) {
  var n = 0, it = cartella.getFiles();
  while (it.hasNext()) { it.next(); n++; }
  var sotto = cartella.getFolders();
  while (sotto.hasNext()) n += conta_(sotto.next());
  return n;
}
function pulisci_(r) {
  var o = {};
  Object.keys(r).forEach(function (k) { if (k !== '_riga') o[k] = r[k]; });
  return o;
}
