// admin_raportari.js — Panou Admin iConta (superadmin) pentru modulul Raporteaza.
// Doua casute (tab-uri): "De la utilizatori" (pentru_admin=false) si "Pentru tine" (pentru_admin=true).
// [17.5-Z25, AC1050] Lista pe toată lățimea; sesizarea se deschide în fereastra ei, ca o conversație (fir_chat.js; DS cap.2a și 9).
// Backend: GET /raportari/admin, GET /raportari/{id}, POST /raportari/{id}/mesaj,
//          POST /raportari/{id}/citit, POST /raportari/{id}/pentru-admin,
//          POST /raportari/mesaj/{mid}/imagine, GET /raportari/fisiere/{fid}.
// [270d / C36, 15.10.2026] Cererile de import din alta aplicatie apar in „De la utilizatori”, cu aplicatia in titlu; fisierele
// firului (capturi si exporturi) se arata si se descarca prin ruta autentificata, nu din /static.

import { api, atributeInactiv, semnAjutor, esc, refuzPeRand, cate, arataMesaj, ALEGE } from "../api.js?v=4380f82fc7";
import { deschideFir } from "./fir_chat.js?v=ea1eaa9bbf";

const LUNI = ["ian.","feb.","mar.","apr.","mai","iun.",
              "iul.","aug.","sep.","oct.","noi.","dec."];

function dataScurta(iso) {
  if (!iso) return "";
  const d = new Date(iso);
  if (isNaN(d)) return iso;
  const azi = new Date();
  const ora = `${String(d.getHours()).padStart(2,"0")}:${String(d.getMinutes()).padStart(2,"0")}`;
  if (d.toDateString() === azi.toDateString()) return `azi ${ora}`;
  return `${d.getDate()} ${LUNI[d.getMonth()]} ${ora}`;
}

function titluFir(r) {  // subiect sau inceputul primului mesaj; cererea de import: aplicatia
  // [17.5-K1, AC515] textul întreg (rândul crește pe două linii, fără tăiere și fără suprapunere)
  return r.tip === "cerere_import" ? `Cerere import din ${r.aplicatie || ""}`
    : ((r.subiect && r.subiect.trim()) || (r.text || "").trim() || "(sesizare)");
}
// [17.5-L2, AC437] în listă: subiectul scris de utilizator sau cel generat de server fără datele firmei-client; cererea de import: aplicația
function titluLista(r) {
  return r.tip === "cerere_import" ? `Cerere import din ${r.aplicatie || ""}` : (r.subiect_lista || titluFir(r));
}
// [17.5-K1, AC514 / AC529] filele: „De la utilizatori” = toate sesizările oamenilor (și cele escaladate rămân aici); „De la AI” = coada escaladărilor
// (asistentul AI le-a trimis la echipă, sau mutate de tine); „Nerăspunse” = firele cu un mesaj al utilizatorului fără răspuns, nelegate de un răspuns
// dat în alt fir. Un fir apare o singură dată în fiecare filă, cu același ID în toate.
const FILE = { useri: () => true, tine: (r) => !!r.pentru_admin, nerasp: (r) => !!r.nerasp };
const _inFila = (r, fila) => (FILE[fila] || FILE.useri)(r);
let _cauta = "";
const ETICHETE = { noua: "de răspuns", raspuns: "răspuns dat", inchisa: "închisă" };   // starea, văzută de echipă

function copiazaTot(corp) {
  const lista = _toate.filter((r) => _inFila(r, _tab));
  if (!lista.length) return;
  const blocuri = lista.map((r, i) => {
    const cap = `[${i + 1}] ${r.cabinet || ""}${r.autor ? " · " + r.autor : ""} (${dataScurta(r.ultim_mesaj_la || r.creat_la)})`;
    return `${cap}\n${titluFir(r)}\n${r.text || ""}`.trim();
  });
  const txt = blocuri.join("\n\n----------\n\n");
  const btn = corp.querySelector("#rap-copy-tot-text");
  navigator.clipboard.writeText(txt).then(() => {
    if (btn) { const v = btn.textContent; btn.textContent = `Copiat (${lista.length})`; setTimeout(() => (btn.textContent = v), 1400); }
  }).catch(() => {});
}

// stare modul
let _tab = "useri";   // "useri" (pentru_admin=false) | "tine" (pentru_admin=true)
let _activ = null;    // ultima sesizare deschisă: la întoarcere lista rămâne la fila, căutarea și rândul ei
let _revine = false;
let _cuTest = false;  // cabinetele de test sunt ascunse până le cere administratorul
let _cuInchise = false;  // [inchidere_v1] istoricul: arata si sesizarile inchise
let _toate = [];      // cache lista (sursa unica, filtram local)
export async function randeazaAdminRaportari(corp, nav) {
  if (nav && nav.setInapoi) nav.setInapoi(undefined);
  const f = corp.closest(".fereastra");
  if (f) f.classList.add("fer-larg");
  if (!_revine) { _tab = "useri"; _activ = null; _cauta = ""; }
  _revine = false;

  corp.innerHTML = `
    <h2 class="pf-titlu">${esc(nav.titluCurent ? nav.titluCurent() : "")} ${semnAjutor("F152")}</h2>
    <p class="mig-intro">Sesizările de la utilizatori și cele care trebuie tratate de tine. Cifra de pe filă și bulina roșie arată câte așteaptă răspuns.</p>
    <div class="rap-tabs">
      <button class="rap-tab rap-tab-activ" data-tab="useri">De la utilizatori <span class="rap-tab-nr" id="rap-nr-useri"></span></button>
      <button class="rap-tab" data-tab="tine">De la AI <span class="rap-tab-nr" id="rap-nr-tine"></span></button>
      <button class="rap-tab" data-tab="nerasp"><span data-k1="nerasp">Nerăspunse</span> <span class="rap-tab-nr" id="rap-nr-nerasp"></span></button>
      <span class="rap-tabs-spatiu"></span>
      <button class="buton-secundar rap-copy-tot" id="rap-copy-tot" title="Copiază toate reclamațiile din această filă">
        <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15V5a2 2 0 0 1 2-2h10"/></svg>
        <span id="rap-copy-tot-text">Copiază tot</span>
      </button>
    </div>
    <div class="rap-filtre"><input type="search" class="camp-input rap-cauta" id="rap-cauta" placeholder="Caută: subiect, cabinet, autor" aria-label="Caută în sesizări">
      <span class="tip-desc" id="rap-numar" role="status"></span> <span id="rap-inchise-loc"></span> <span id="rap-test-loc"></span></div>
    <div id="rap-lista" class="rap-lista rap-lista-lata" data-fara-zona><p class="ecran-nota">Se încarcă…</p></div>
  `;
  corp.querySelectorAll(".rap-tab").forEach((b) => {
    b.classList.toggle("rap-tab-activ", b.dataset.tab === _tab);
    b.addEventListener("click", () => {
      _tab = b.dataset.tab; _activ = null;
      corp.querySelectorAll(".rap-tab").forEach((x) => x.classList.toggle("rap-tab-activ", x === b));
      randeazaLista(corp, nav);
    });
  });

  corp.querySelector("#rap-copy-tot").addEventListener("click", () => copiazaTot(corp));
  corp.querySelector("#rap-cauta").value = _cauta;
  corp.querySelector("#rap-cauta").addEventListener("input", (e) => { _cauta = e.target.value; randeazaLista(corp, nav); });

  await incarcaLista(corp, nav);
}

async function incarcaLista(corp, nav) {
  try {
    const date = await api.get("/raportari/admin");
    _toate = Array.isArray(date) ? date : (date.raportari || []);
  } catch {
    corp.querySelector("#rap-lista").innerHTML = `<p class="ecran-nota">Nu s-au putut încărca sesizările.</p>`;
    return;
  }
  randeazaLista(corp, nav);
  const ultim = _activ && corp.querySelector(`.rap-rand[data-fir="${_activ}"]`);
  if (ultim) ultim.scrollIntoView({ block: "nearest" });
}

function randeazaLista(corp, nav) {
  const q = (_cauta || "").trim().toLowerCase();
  const seCauta = (r) => !q || [titluFir(r), r.cabinet, r.autor, r.text].some((x) => String(x || "").toLowerCase().includes(q));
  // [AC1050] cabinetele reale; cele de test numai la cerere (cifrele filelor numără ce se vede)
  const vizibile = _toate.filter((r) => _cuTest || !r.cabinet_de_test);
  const deTest = _toate.filter((r) => _inFila(r, _tab) && r.cabinet_de_test && (_cuInchise || r.stare !== "inchisa")).length;
  const inchise = vizibile.filter((r) => _inFila(r, _tab) && r.stare === "inchisa").length;
  // [17.5-K1, AC516] lista filtrată are câte un rând pe fir: numărătoarea e a ID-urilor distincte (nu a mesajelor, nici a cutiei listei)
  const vazute = new Set();
  const lista = vizibile.filter((r) => _inFila(r, _tab) && (_cuInchise || r.stare !== "inchisa") && seCauta(r) && !vazute.has(r.id) && vazute.add(r.id));

  // contoare pe tab-uri: [AC529] bulina = fir nerăspuns (nu starea „răspuns” a ultimului mesaj al asistentului AI)
  const nr = (f) => vizibile.filter((r) => _inFila(r, f) && r.nerasp).length;
  [["useri", "#rap-nr-useri"], ["tine", "#rap-nr-tine"], ["nerasp", "#rap-nr-nerasp"]].forEach(([f, s]) => {
    const e = corp.querySelector(s); if (e) e.textContent = nr(f) ? nr(f) : "";
  });
  const contorFire = corp.querySelector("#rap-numar");
  if (contorFire) contorFire.textContent = cate(lista.length, "sesizare", "sesizări");
  const loc = corp.querySelector("#rap-inchise-loc");
  if (loc) {
    loc.innerHTML = "";
    if (inchise) {
      const ln = document.createElement("button");
      ln.className = "btn-link";
      ln.id = "rap-inchise";
      ln.textContent = _cuInchise ? "Ascunde \u00eenchisele" : `Arat\u0103 \u0219i \u00eenchisele (${inchise})`;
      ln.addEventListener("click", () => { _cuInchise = !_cuInchise; randeazaLista(corp, nav); });
      loc.appendChild(ln);
    }
  }

  const locTest = corp.querySelector("#rap-test-loc");
  if (locTest) {
    locTest.innerHTML = "";
    if (deTest) {
      const b = document.createElement("button");
      b.className = "btn-link"; b.id = "rap-test";
      b.textContent = _cuTest ? "Ascunde cabinetele de test" : `Arată și cabinetele de test (${deTest})`;
      b.addEventListener("click", () => { _cuTest = !_cuTest; randeazaLista(corp, nav); });
      locTest.appendChild(b);
    }
  }

  const cont = corp.querySelector("#rap-lista");
  if (!lista.length) {
    cont.innerHTML = `<div class="rap-gol stare-goala">${q ? "Nicio sesizare nu se potrivește căutării." : _tab === "tine" ? "Nicio sesizare de la AI." : _tab === "nerasp" ? "Nicio sesizare fără răspuns." : "Nicio sesizare de la utilizatori."}</div>`;
    return;
  }
  cont.innerHTML = `<div class="rap-cap" aria-hidden="true"><span>Cabinet</span><span>Subiect</span><span>Utilizator</span><span>Stare</span><span>Dată</span></div>`;
  lista.forEach((r) => {
    const faraRaspuns = !!r.nerasp;
    const rand = document.createElement("button");
    rand.className = "rap-rand" + (r.id === _activ ? " rap-rand-activ" : "");
    // [17.5-L2, AC437, decizia Costin 09.12.2026 10:04] un singur rând, în coloane: cabinet, utilizator, subiect, dată — fără rând al doilea;
    // subiectul din listă e cel scris de utilizator sau cel generat fără denumirea și CUI-ul firmei-client (`raportari_api.subiect_lista`)
    const stare = r.stare === "inchisa" ? "inchisa" : faraRaspuns ? "noua" : "raspuns";
    rand.innerHTML = `
      <span class="rap-c rap-c-cabinet"><span class="rap-bulina ${faraRaspuns ? "rap-bulina-on" : ""}" aria-label="${faraRaspuns ? "fără răspuns" : "cu răspuns"}"></span><span class="rap-cabinet">${esc(r.cabinet || "")}</span></span>
      <span class="rap-c rap-subiect">${esc(titluLista(r))}${r.triaj_decizie === "escaladare" ? ` <span class="rap-semn-ai" title="Asistentul AI a trimis sesizarea la echipă">AI</span>` : ""}${r.acoperita_de ? ` <span class="rap-semn">· răspuns în firul #${r.acoperita_de}</span>` : ""}</span>
      <span class="rap-c rap-autor">${esc(r.autor || "")}</span>
      <span class="rap-c"><span class="rap-fir-stare rap-stare-${stare}">${ETICHETE[stare]}</span></span>
      <span class="rap-c rap-cand">${dataScurta(r.ultim_mesaj_la || r.creat_la)}</span>
    `;
    rand.dataset.fir = String(r.id);
    rand.addEventListener("click", () => deschideSesizare(corp, nav, r.id));
    cont.appendChild(rand);
  });
}

function deschideSesizare(corp, nav, id) {
  _activ = id; _revine = true;
  const rand = () => _toate.find((x) => x.id === id) || {};
  const reincarca = () => incarcaLista(corp, nav);
  deschideFir(nav, id, {
    parte: "echipa", titlu: "Sesizare", laSchimbare: reincarca, laCitit: reincarca,
    cap: (r) => {
      const frati = _frati(id);
      return `
      <div class="rap-fir-subiect">${esc(titluFir(r))}</div>
      <div class="rap-fir-meta">${esc(r.cabinet || "")}${r.autor ? " · " + esc(r.autor) : ""} · <span class="rap-fir-stare rap-stare-${r.stare}">${esc(ETICHETE[r.stare] || r.stare)}</span></div>
      <div class="rap-chat-actiuni">
        <button type="button" class="buton-secundar" id="rap-muta" data-actiune="POST /raportari/{rid}/pentru-admin">${rand().pentru_admin ? "Scoate din «De la AI»" : "Trimite la «De la AI»"}</button>
        <button type="button" class="buton-secundar" id="rap-inchide" data-actiune="POST /raportari/{rid}/stare"${r.stare === "inchisa" ? atributeInactiv("Sesizarea este închisă.") : ""}>Închide sesizarea</button>
        <button type="button" class="buton-secundar" id="rap-leaga-deschide" data-fara-actiune="deschide alegerea firului acoperit de răspuns"${frati.length ? "" : atributeInactiv("Cabinetul nu are alt fir deschis.")}>Leagă de alt fir</button>
      </div>
      ${triajHtml(r)}
      ${r.acoperita_de ? `<span class="rap-fir-meta" id="rap-acoperit">Răspunsul acestui fir e în firul #${esc(String(r.acoperita_de))}.</span>` : ""}`;
    },
    leaga: (corpFir, r, reia) => {
      const el = (s) => corpFir.querySelector(s);
      el("#rap-muta").addEventListener("click", async () => {
        try { await api.post(`/raportari/${id}/pentru-admin`, { valoare: !rand().pentru_admin }); await reia(); }
        catch (e) { refuzPeRand(el("#rap-muta"), (e && e.mesaj) || "Sesizarea nu s-a putut muta."); }
      });
      const inchide = el("#rap-inchide");
      if (inchide) inchide.addEventListener("click", async () => {
        inchide.disabled = true;
        try { await api.post(`/raportari/${id}/stare`, { stare: "inchisa" }); await reia(); }
        catch (e) { inchide.disabled = false; refuzPeRand(inchide, (e && e.mesaj) || "Sesizarea nu s-a putut închide."); }
      });
      el("#rap-leaga-deschide").addEventListener("click", () => nav.deschide("Leagă de alt fir", (c) => ecranLeaga(c, nav, id, async (alt) => {
        await reia();
        arataMesaj(el("#rap-chat-stare"), `Firul #${alt} e legat de răspunsul din acest fir: iese din «Nerăspunse» până la un mesaj nou în el.`, "ok");
      })));
    },
  });
}

// [17.5-K1, AC529] firele aceluiași cabinet: răspunsul dat aici poate acoperi alt fir (care iese din «Nerăspunse»)
const _frati = (id) => { const eu = _toate.find((x) => x.id === id) || {}; return _toate.filter((x) => x.id !== id && x.cabinet_id != null && x.cabinet_id === eu.cabinet_id && x.stare !== "inchisa"); };

function ecranLeaga(corp, nav, id, gata) {
  corp.innerHTML = `<div data-formular><h2 class="pf-titlu">Leagă de alt fir</h2><p class="pf-intro">Răspunsul din această sesizare acoperă și firul ales, care iese din «Nerăspunse».</p>
    <label class="camp"><span class="camp-eticheta">Firul acoperit</span><select id="rap-leaga-fir" class="camp-input">${ALEGE}${_frati(id).map((x) => `<option value="${x.id}">#${x.id} · ${esc(titluFir(x))}</option>`).join("")}</select></label>
    <div class="bara-fixa"><button type="button" class="buton-primar" id="rap-leaga" data-actiune-principala data-actiune="POST /raportari/{rid}/acopera">Leagă</button></div></div>`;
  const leaga = corp.querySelector("#rap-leaga");
  leaga.addEventListener("click", async () => {
    const alt = corp.querySelector("#rap-leaga-fir").value;
    if (!alt) { refuzPeRand(leaga, "Alege firul pe care îl acoperă răspunsul."); return; }
    try { await api.post(`/raportari/${alt}/acopera`, { fir_raspuns: id }); nav.inapoi(); await gata(alt); }
    catch (e) { refuzPeRand(leaga, (e && e.mesaj) || "Firele nu s-au legat."); }
  });
}

// [lotul 13, deficiența 573 — „La sesizarea escaladată nu se vede clasificarea/motivul AI”] decizia triajului și motivul ei, numai aici
// (utilizatorul vede doar confirmarea, cu diacritice)
function triajHtml(cap) {
  if (cap.triaj_decizie === "escaladare") {
    return `<div class="caseta-info rap-triaj" id="rap-triaj"><div class="ci-mesaj">Asistentul AI a trimis sesizarea la echipă. Motivul: ${esc(cap.triaj_motiv || "nespus")}</div></div>`;
  }
  if (cap.triaj_decizie === "raspuns") {
    return `<div class="caseta-info rap-triaj" id="rap-triaj"><div class="ci-mesaj">Asistentul AI a răspuns singur (răspunsul e în fir).</div></div>`;
  }
  return "";
}

// audit_cab_lot1_v1

// faza_b2_traseu_v1
