// sesiune.js — SURSA UNICĂ pentru sesiune: token, user, rol.
// Tot ce ține de "cine ești" trece pe aici. Nimeni altcineva nu citește
// localStorage direct. Asta omoară problema veche (token citit din locuri
// diferite, rol dedus greșit).
// [izolare_tab_v1] sessionStorage = sesiune izolata per-tab: doua cabinete
// in doua taburi nu se mai suprascriu reciproc (bug NISTOR<->BOGDAN, 12.07.2026).

const CHEIE_TOKEN = "iconta_token";
const CHEIE_USER = "iconta_user";
// [F-preview] token de PREVIZUALIZARE portal pe cheie PROPRIE in sessionStorage (per-tab izolat, ca
// izolare_tab_v1 - NU localStorage, deci sesiunea cabinet din tab-ul ei ramane intacta). DETERMINIST:
// supravietuieste re-render/reload; are precedenta absoluta -> tab-ul preview foloseste DOAR tokenul
// preview (read-only pe backend), niciodata tokenul real copiat de window.open (bugul in-memory).
const CHEIE_PV_TOKEN = "iconta_pv_token";
const CHEIE_PV_USER = "iconta_pv_user";

let _iese = false;
let _abonati = [];  // callback-uri notificate la schimbarea sesiunii

function _user() {
  try { return JSON.parse(sessionStorage.getItem(CHEIE_USER)); }
  catch { return null; }
}

function _pvUser() {
  try { return JSON.parse(sessionStorage.getItem(CHEIE_PV_USER)); }
  catch { return null; }
}

function _anunta() {
  for (const f of _abonati) try { f(); } catch (e) { console.error(e); }
}

export const sesiune = {
  token() {
    // preview are PRECEDENTA absoluta (tab-ul preview nu foloseste niciodata tokenul cabinet copiat)
    return sessionStorage.getItem(CHEIE_PV_TOKEN) || sessionStorage.getItem(CHEIE_TOKEN);
  },

  user() {
    return _pvUser() || _user();
  },

  rol() {
    const u = _pvUser() || _user();
    return u ? u.rol : null;
  },

  esteLogat() {
    return !!(sessionStorage.getItem(CHEIE_PV_TOKEN) || sessionStorage.getItem(CHEIE_TOKEN));
  },

  // [F-preview] activeaza previzualizarea portal: token + user pe cheile PV (sessionStorage, per-tab)
  intraPreview(token, user) {
    sessionStorage.setItem(CHEIE_PV_TOKEN, token);
    sessionStorage.setItem(CHEIE_PV_USER, JSON.stringify(Object.assign({ preview: true }, user || {})));
    _anunta();
  },

  estePreview() {
    return !!sessionStorage.getItem(CHEIE_PV_TOKEN);
  },

  // setează sesiunea după login reușit (token + user din răspunsul serverului)
  // [bun_venit_v1] dupa ce s-a aratat prezentarea de bun-venit: flag local = vazut (fara re-trigger)
  marcheazaBunVenit() {
    try { const u = _user(); if (u) { u.bun_venit_vazut = true; sessionStorage.setItem(CHEIE_USER, JSON.stringify(u)); } }
    catch (_e) { /* sessionStorage indisponibil -> ignora */ }
  },
  intra(token, user) {
    sessionStorage.setItem(CHEIE_TOKEN, token);
    sessionStorage.setItem(CHEIE_USER, JSON.stringify(user));
    _anunta();
  },

  // [comanda Costin 05.10.2026 pct.1a] token nou pentru ACEEAȘI sesiune (reînnoire sau reautentificare peste ecran): FĂRĂ
  // `_anunta()` — un anunț ar redesena aplicația (`app.js: sesiune.laSchimbare(randeaza)`) și ar pierde exact ecranul pe care
  // reînnoirea îl apără.
  reinnoieste(token, user) {
    sessionStorage.setItem(CHEIE_TOKEN, token);
    if (user) sessionStorage.setItem(CHEIE_USER, JSON.stringify(Object.assign({}, _user() || {}, user)));
  },

  // șterge sesiunea (logout sau token expirat)
  iesireInCurs() { return _iese; },

  async iesi() {
    if (_iese) return;
    const token = this.token();
    _iese = true;
    try {
      if (token) {
        const raspuns = await fetch("/auth/iesire", { method: "POST", headers: { Authorization: "Bearer " + token } });
        if (!raspuns.ok && raspuns.status !== 401) throw new Error("Ieșirea nu a fost confirmată. Încearcă din nou.");
      }
      if (this.token() === token) this.inchideLocal();
    } finally { _iese = false; }
  },

  inchideLocal() {
    if (sessionStorage.getItem(CHEIE_PV_TOKEN)) {  // [F-preview] logout in preview = curata cheile PV + inchide tab
      sessionStorage.removeItem(CHEIE_PV_TOKEN);
      sessionStorage.removeItem(CHEIE_PV_USER);
      window.close();
      return;
    }
    sessionStorage.removeItem(CHEIE_TOKEN);
    sessionStorage.removeItem(CHEIE_USER);
    sessionStorage.removeItem("iconta_firma_in_lucru");   // [deficiența 207] firma în lucru e a sesiunii, nu a tabului
    _anunta();
  },

  // [p48_compet] actualizeaza campuri ale userului fara re-login (ex: competente)
  actualizeazaUser(partial) {
    const u = _user() || {};
    const nou = Object.assign({}, u, partial || {});
    sessionStorage.setItem(CHEIE_USER, JSON.stringify(nou));
    _anunta();
    return nou;
  },
  // [deficiența 265] câmpuri ale userului schimbate PESTE ecranul deschis (bifele recitite de drepturi.js): FĂRĂ `_anunta()` — un
  // anunț ar redesena aplicația (`app.js: sesiune.laSchimbare(randeaza)`) și ar pierde exact ecranul pe care omul lucrează.
  actualizeazaInLoc(partial) {
    const u = _user();
    if (!u) return null;
    const nou = Object.assign({}, u, partial || {});
    sessionStorage.setItem(CHEIE_USER, JSON.stringify(nou));
    return nou;
  },
  // ascultă schimbările de sesiune (login/logout) -> re-randare
  laSchimbare(callback) {
    _abonati.push(callback);
  },
};
