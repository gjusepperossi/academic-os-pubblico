/**
 * Academic OS - motore Google (gratuito, gira nel tuo account).
 * Fa solo lavoro meccanico: crea l'archivio, fa l'inventario, riconosce i doppioni,
 * rinomina e sposta, avvia Claude. Non cancella MAI nulla.
 * Richiede il servizio avanzato "Drive API" (menu Servizi).
 * Il token di Claude sta nelle Proprieta dello script, mai in questo codice.
 */
var NOME_RADICE = 'Academic OS';
var NOME_REGISTRO = 'Registro Academic OS';
var MINUTI_SCADENZA = 90;

var CARTELLE = ['00 - Da organizzare', '01 - Da chiarire', '02 - Materie',
  '03 - Programmi settimanali', '04 - Configurazione', '05 - Resoconti',
  '90 - Lavorazione (non toccare)', '99 - Doppioni'];

var SCHEDE = {
  impostazioni: ['chiave', 'valore'],
  materie: ['materia', 'docente', 'data_esame', 'prossimo_numero'],
  lezioni: ['lezione_id', 'materia', 'numero', 'data', 'ora', 'argomento', 'stato_lezione',
    'stato_dispensa', 'fase', 'tipi_fonte', 'versione', 'tentativi', 'errore', 'aggiornato'],
  file: ['file_id', 'nome_originale', 'nome_attuale', 'percorso', 'mime', 'dimensione',
    'impronta', 'modificato', 'stato', 'materia', 'lezione_id', 'tipo', 'usato_in_versione', 'note'],
  dispense: ['lezione_id', 'versione', 'file_id', 'nome', 'creata', 'esito_controllo', 'fonti', 'impronta'],
  richieste: ['id', 'quando', 'tipo', 'riferimento', 'testo', 'stato', 'risposta'],
  autorizzazioni: ['quando', 'lezione_id', 'decisione', 'origine'],
  esclusioni: ['quando', 'file_id', 'nome', 'decisione', 'origine'],
  calendario: ['settimana', 'data', 'inizio', 'fine', 'titolo', 'tipo', 'materia', 'docente', 'aula', 'lezione_id', 'origine'],
  esecuzioni: ['run_id', 'richiesta', 'origine', 'stato', 'avviata', 'battito', 'conclusa', 'url', 'messaggio'],
  operazioni: ['op_id', 'quando', 'file_id', 'nuovo_nome', 'destinazione', 'stato', 'esito']
};

/* ---------- INSTALLAZIONE (si esegue una volta; ripeterla non crea doppioni) ---------- */
function installa() {
  var props = PropertiesService.getScriptProperties();
  var radice = props.getProperty('RADICE_ID')
    ? DriveApp.getFolderById(props.getProperty('RADICE_ID'))
    : figlia_(DriveApp.getRootFolder(), NOME_RADICE);
  props.setProperty('RADICE_ID', radice.getId());
  CARTELLE.forEach(function (nome) { figlia_(radice, nome); });

  var registro;
  if (props.getProperty('REGISTRO_ID')) {
    registro = SpreadsheetApp.openById(props.getProperty('REGISTRO_ID'));
  } else {
    registro = SpreadsheetApp.create(NOME_REGISTRO);
    DriveApp.getFileById(registro.getId()).moveTo(radice);
    props.setProperty('REGISTRO_ID', registro.getId());
  }
  Object.keys(SCHEDE).forEach(function (nome) {
    var s = registro.getSheetByName(nome) || registro.insertSheet(nome);
    var h = SCHEDE[nome];
    s.getRange(1, 1, s.getMaxRows(), h.length).setNumberFormat('@');
    s.getRange(1, 1, 1, h.length).setValues([h]).setFontWeight('bold');
    s.setFrozenRows(1);
  });
  var vuoto = registro.getSheetByName('Foglio1') || registro.getSheetByName('Sheet1');
  if (vuoto) registro.deleteSheet(vuoto);

  imposta_('max_dispense_per_esecuzione', '4', false);
  imposta_('radice_id', radice.getId(), true);
  imposta_('lavorazione_id', figlia_(radice, '90 - Lavorazione (non toccare)').getId(), true);
  imposta_('configurazione_id', figlia_(radice, '04 - Configurazione').getId(), true);
  imposta_('resoconti_id', figlia_(radice, '05 - Resoconti').getId(), true);

  ScriptApp.getProjectTriggers().forEach(function (t) { ScriptApp.deleteTrigger(t); });
  ScriptApp.newTrigger('ciclo').timeBased().everyMinutes(5).create();
  console.log('Installazione completata. Registro: ' + registro.getUrl());
}

/* ---------- CICLO AUTOMATICO ogni 5 minuti ---------- */
function ciclo() {
  var lucchetto = LockService.getScriptLock();
  if (!lucchetto.tryLock(1000)) return;
  try {
    applicaOperazioni_();
    portiere_();
  } finally {
    lucchetto.releaseLock();
  }
}

/** Per i collaudi: simula la pressione del pulsante della Dashboard. */
function richiediAvvio() {
  var id = 'RUN-' + Utilities.formatDate(new Date(), 'Europe/Rome', 'yyyyMMdd-HHmmss');
  foglio_('esecuzioni').appendRow([id, adesso_(), 'manuale', 'richiesta', '', '', '', '', '']);
  console.log('Richiesta creata: ' + id);
}

/** Per i collaudi: aggiorna l'inventario senza avviare Claude. */
function soloInventario() { inventario_(); applicaOperazioni_(); }

/* ---------- PORTIERE: un'esecuzione alla volta ---------- */
function portiere_() {
  var s = foglio_('esecuzioni');
  var righe = righe_(s);
  var ora = Date.now();
  var attiva = false;
  righe.forEach(function (r) {
    if (r.stato !== 'avviata' && r.stato !== 'in_corso') return;
    var ultimo = Date.parse(r.battito || r.avviata);
    if (ora - ultimo > MINUTI_SCADENZA * 60000) {
      scrivi_(s, r._riga, { stato: 'interrotta', messaggio: 'Nessun segnale: riprendera al prossimo avvio' });
    } else {
      attiva = true;
    }
  });

  var nuove = righe.filter(function (r) { return r.stato === 'richiesta'; });
  if (!nuove.length) return;
  if (attiva) {
    nuove.forEach(function (r) {
      scrivi_(s, r._riga, { stato: 'ignorata', messaggio: 'Una elaborazione e gia in corso' });
    });
    return;
  }
  var r = nuove[0];
  nuove.slice(1).forEach(function (x) {
    scrivi_(s, x._riga, { stato: 'ignorata', messaggio: 'Richiesta doppia' });
  });
  if (!/^RUN-\d{8}-\d{6}$/.test(r.run_id)) {
    scrivi_(s, r._riga, { stato: 'errore', messaggio: 'Codice richiesta non valido' });
    return;
  }
  try {
    inventario_();
    applicaOperazioni_();
    var p = PropertiesService.getScriptProperties();
    var url = p.getProperty('FIRE_URL');
    var token = p.getProperty('FIRE_TOKEN');
    if (!url || !token) throw new Error('Mancano FIRE_URL o FIRE_TOKEN nelle Proprieta dello script');
    if (url.indexOf('https://api.anthropic.com/v1/claude_code/routines/') !== 0) {
      throw new Error('FIRE_URL non e un indirizzo di Claude');
    }
    // Lo stato va scritto PRIMA della chiamata, cosi l'esecuzione trova la sua riga.
    scrivi_(s, r._riga, { stato: 'avviata', avviata: adesso_(), messaggio: '' });
    SpreadsheetApp.flush();
    var risposta = UrlFetchApp.fetch(url, {
      method: 'post',
      contentType: 'application/json',
      headers: {
        'Authorization': 'Bearer ' + token,
        'anthropic-beta': 'experimental-cc-routine-2026-04-01',
        'anthropic-version': '2023-06-01'
      },
      payload: JSON.stringify({ text: r.run_id }),
      muteHttpExceptions: true
    });
    var codice = risposta.getResponseCode();
    if (codice >= 300) throw new Error('Claude ha risposto ' + codice + ': ' + risposta.getContentText().slice(0, 200));
    var dati = JSON.parse(risposta.getContentText());
    scrivi_(s, r._riga, { url: dati.claude_code_session_url || '' });
  } catch (e) {
    // Nessun nuovo tentativo automatico: eviterebbe poco e rischierebbe due esecuzioni.
    scrivi_(s, r._riga, { stato: 'errore', messaggio: String(e.message || e).slice(0, 300) });
  }
}

/* ---------- INVENTARIO e DOPPIONI ---------- */
function inventario_() {
  var radice = DriveApp.getFolderById(PropertiesService.getScriptProperties().getProperty('RADICE_ID'));
  var s = foglio_('file');
  var note = {};
  var impronte = {};
  righe_(s).forEach(function (r) {
    note[r.file_id] = r;
    if (r.stato !== 'doppione' && r.impronta) impronte[r.impronta] = r.file_id;
  });
  var nuoveRighe = [];
  var esclusi = esclusi_();

  (function visita(cartella, percorso) {
    var files = cartella.getFiles();
    while (files.hasNext()) {
      var f = files.next();
      var mime = f.getMimeType();
      if (mime === 'application/vnd.google-apps.shortcut') continue;
      if (percorso === '') continue; // nella radice sta solo il Registro
      var id = f.getId();
      var modificato = f.getLastUpdated().toISOString();
      var vecchia = note[id];
      if (vecchia) {
        var cambi = { nome_attuale: f.getName(), percorso: percorso };
        if (vecchia.modificato !== modificato) {
          var nuova = impronta_(id, modificato);
          cambi.modificato = modificato;
          if (nuova !== vecchia.impronta) {
            cambi.impronta = nuova;
            cambi.dimensione = String(f.getSize());
            cambi.stato = 'modificato';
          }
        }
        // Materiali messi da parte dalla Dashboard: restano fermi, anche se il file cambia.
        if (esclusi[id] && vecchia.stato !== 'doppione') {
          cambi.stato = 'escluso';
        } else if (!esclusi[id] && vecchia.stato === 'escluso') {
          cambi.stato = cambi.stato || (vecchia.lezione_id ? 'classificato' : 'nuovo');
        }
        if (vecchia.nome_attuale !== f.getName() || vecchia.percorso !== percorso || cambi.modificato
            || (cambi.stato && cambi.stato !== vecchia.stato)) {
          scrivi_(s, vecchia._riga, cambi);
        }
        continue;
      }
      var imp = impronta_(id, modificato);
      var stato = esclusi[id] ? 'escluso' : 'nuovo';
      var nota = '';
      if (!esclusi[id] && impronte[imp] && imp.indexOf('g:') !== 0) {
        stato = 'doppione';
        nota = 'Copia identica di ' + impronte[imp];
        accoda_(id, '', '99 - Doppioni');
      } else {
        impronte[imp] = id;
      }
      nuoveRighe.push([id, f.getName(), f.getName(), percorso, mime, String(f.getSize()),
        imp, modificato, stato, '', '', '', '', nota]);
    }
    var sotto = cartella.getFolders();
    while (sotto.hasNext()) {
      var c = sotto.next();
      var n = c.getName();
      // Escluse: prodotti del sistema, configurazione, copie gia isolate.
      if (percorso === '' && /^(04|05|90|99) /.test(n)) continue;
      if (n === 'Dispense' && percorso.indexOf('02 - Materie/') === 0) continue;
      visita(c, percorso ? percorso + '/' + n : n);
    }
  })(radice, '');

  if (nuoveRighe.length) {
    s.getRange(s.getLastRow() + 1, 1, nuoveRighe.length, SCHEDE.file.length)
      .setNumberFormat('@').setValues(nuoveRighe);
  }
}

/** file_id -> true per i materiali messi da parte (vale l'ultima decisione per file). */
function esclusi_() {
  var s = SpreadsheetApp.openById(PropertiesService.getScriptProperties().getProperty('REGISTRO_ID'))
    .getSheetByName('esclusioni');
  var ultimo = {};
  if (s) righe_(s).forEach(function (r) { if (r.file_id) ultimo[r.file_id] = r.decisione; });
  var out = {};
  Object.keys(ultimo).forEach(function (k) { if (ultimo[k] === 'esclusa') out[k] = true; });
  return out;
}

function impronta_(id, modificato) {
  var meta = Drive.Files.get(id, { fields: 'md5Checksum' });
  return meta.md5Checksum || ('g:' + modificato); // i file Google non hanno impronta
}

/* ---------- RINOMINA E SPOSTAMENTI chiesti da Claude ---------- */
function applicaOperazioni_() {
  var s = foglio_('operazioni');
  var radiceId = PropertiesService.getScriptProperties().getProperty('RADICE_ID');
  righe_(s).forEach(function (r) {
    if (r.stato !== 'da_fare') return;
    try {
      if (!r.file_id) { // solo creazione di una cartella
        percorso_(r.destinazione);
        scrivi_(s, r._riga, { stato: 'fatto', esito: '' });
        return;
      }
      var file = DriveApp.getFileById(r.file_id);
      if (!dentro_(file, radiceId)) throw new Error('File fuori da Academic OS: non lo tocco');
      var cartella = percorso_(r.destinazione);
      if (r.nuovo_nome) {
        var nome = r.nuovo_nome.replace(/[\/\\]/g, '-');
        var vecchia = file.getName().match(/\.[A-Za-z0-9]{1,5}$/);
        if (vecchia && !/\.[A-Za-z0-9]{1,5}$/.test(nome)) nome += vecchia[0];
        file.setName(nome);
      }
      file.moveTo(cartella);
      scrivi_(s, r._riga, { stato: 'fatto', esito: '' });
    } catch (e) {
      scrivi_(s, r._riga, { stato: 'errore', esito: String(e.message || e).slice(0, 300) });
    }
  });
}

function percorso_(testo) {
  var parti = String(testo || '').split('/').map(function (p) { return p.trim(); });
  if (!parti[0] || parti.indexOf('..') >= 0 || parti.indexOf('') >= 0 || CARTELLE.indexOf(parti[0]) < 0) {
    throw new Error('Destinazione non ammessa: ' + testo);
  }
  var c = DriveApp.getFolderById(PropertiesService.getScriptProperties().getProperty('RADICE_ID'));
  parti.forEach(function (p) { c = figlia_(c, p); });
  return c;
}

function dentro_(elemento, radiceId) {
  var genitori = elemento.getParents();
  while (genitori.hasNext()) {
    var g = genitori.next();
    if (g.getId() === radiceId || dentro_(g, radiceId)) return true;
  }
  return false;
}

function accoda_(fileId, nome, destinazione) {
  foglio_('operazioni').appendRow(['OP-' + Utilities.getUuid().slice(0, 8), adesso_(), fileId,
    nome, destinazione, 'da_fare', '']);
}

/* ---------- utilita ---------- */
function figlia_(genitore, nome) {
  var it = genitore.getFoldersByName(nome);
  return it.hasNext() ? it.next() : genitore.createFolder(nome);
}
function foglio_(nome) {
  return SpreadsheetApp.openById(PropertiesService.getScriptProperties().getProperty('REGISTRO_ID'))
    .getSheetByName(nome);
}
function righe_(s) {
  var dati = s.getDataRange().getDisplayValues();
  var h = dati.shift() || [];
  return dati.map(function (v, i) {
    var o = { _riga: i + 2 };
    h.forEach(function (k, j) { o[k] = v[j]; });
    return o;
  });
}
function scrivi_(s, riga, campi) {
  var h = s.getRange(1, 1, 1, s.getLastColumn()).getValues()[0];
  Object.keys(campi).forEach(function (k) {
    var j = h.indexOf(k);
    if (j >= 0) s.getRange(riga, j + 1).setNumberFormat('@').setValue(campi[k]);
  });
}
function imposta_(chiave, valore, sovrascrivi) {
  var s = foglio_('impostazioni');
  var r = righe_(s).filter(function (x) { return x.chiave === chiave; })[0];
  if (!r) s.appendRow([chiave, valore]);
  else if (sovrascrivi) scrivi_(s, r._riga, { valore: valore });
}
function adesso_() { return new Date().toISOString(); }
