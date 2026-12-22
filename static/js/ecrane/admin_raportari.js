// admin_raportari.js — Panou Admin iConta (superadmin) pentru modulul Raporteaza.
// Doua casute (tab-uri): "De la utilizatori" (pentru_admin=false) si "Pentru tine" (pentru_admin=true).
// Master-detail: lista stanga, firul + raspuns dreapta.
// Backend: GET /raportari/admin, GET /raportari/{id}, POST /raportari/{id}/mesaj,
//          POST /raportari/{id}/citit, POST /raportari/{id}/pentru-admin,
//          POST /raportari/mesaj/{mid}/imagine, GET /raportari/fisiere/{fid}.
// [270d / C36, 15.10.2026] Cererile de import din alta aplicatie apar in „De la utilizatori”, cu aplicatia in titlu; fisierele
// firului (capturi si exporturi) se arata si se descarca prin ruta autentificata, nu din /static.

import { api, semnAjutor, esc, refuzPeRand, cate, arataMesaj, ALEGE } from "../api.js?v=c840d2e2af";
import { fisiereHTML, legaFisiere } from "./raporteaza.js?v=caad58985c";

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
let _activ = null;    // id sesizare deschisa
let _cuInchise = false;  // [inchidere_v1] istoricul: arata si sesizarile inchise
let _toate = [];      // cache lista (sursa unica, filtram local)
// [17.5-L23, AC763] indicația selecției goale numește locul listei: «din stânga» lângă listă, «de mai sus» când lista stă deasupra (CSS, după lățime)
const GOL_FIR = `<div class="rap-gol">Alege o sesizare <span class="rap-gol-lat">din stânga</span><span class="rap-gol-ingust">de mai sus</span>.</div>`;

export async function randeazaAdminRaportari(corp, nav) {
  if (nav && nav.setInapoi) nav.setInapoi(undefined);
  // largeste fereastra (split master-detail), ca la ecranul de solduri
  const f = corp.closest(".fereastra");
  if (f) f.classList.add("fer-larg");
  _tab = "useri"; _activ = null;

  corp.innerHTML = `
    <h2 class="pf-titlu">${esc(nav.titluCurent ? nav.titluCurent() : "")} ${semnAjutor("F152")}</h2>
    <p class="mig-intro">Sesizările de la utilizatori și cele care trebuie tratate de tine. Bulina roșie = fără răspuns.</p>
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
      <span class="tip-desc" id="rap-numar" role="status"></span> <span id="rap-inchise-loc"></span></div>
    <div class="rap-split" data-fara-zona>   <!-- [17.5-L23, AC763] lista și firul își au zonele lor de derulare: zona navigatorului nu le amestecă (fila cu ≥ 8 sesizări muta firul în listă) -->
      <div class="rap-col-lista"><div id="rap-lista" class="rap-lista"><p class="ecran-nota">Se încarcă…</p></div></div>
      <div class="rap-col-fir" id="rap-fir">${GOL_FIR}</div>
    </div>
  `;
  corp.querySelectorAll(".rap-tab").forEach((b) =>
    b.addEventListener("click", () => {
      _tab = b.dataset.tab; _activ = null;
      corp.querySelectorAll(".rap-tab").forEach((x) => x.classList.toggle("rap-tab-activ", x === b));
      corp.querySelector("#rap-fir").innerHTML = `${GOL_FIR}`;
      randeazaLista(corp, nav);
    }));

  corp.querySelector("#rap-copy-tot").addEventListener("click", () => copiazaTot(corp));
  _cauta = "";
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
}

function randeazaLista(corp, nav) {
  const q = (_cauta || "").trim().toLowerCase();
  const seCauta = (r) => !q || [titluFir(r), r.cabinet, r.autor, r.text].some((x) => String(x || "").toLowerCase().includes(q));
  const inchise = _toate.filter((r) => _inFila(r, _tab) && r.stare === "inchisa").length;
  // [17.5-K1, AC516] lista filtrată are câte un rând pe fir: numărătoarea e a ID-urilor distincte (nu a mesajelor, nici a cutiei listei)
  const vazute = new Set();
  const lista = _toate.filter((r) => _inFila(r, _tab) && (_cuInchise || r.stare !== "inchisa") && seCauta(r) && !vazute.has(r.id) && vazute.add(r.id));

  // contoare pe tab-uri: [AC529] bulina = fir nerăspuns (nu starea „răspuns” a ultimului mesaj al asistentului AI)
  const nr = (f) => _toate.filter((r) => _inFila(r, f) && r.nerasp).length;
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

  const cont = corp.querySelector("#rap-lista");
  if (!lista.length) {
    cont.innerHTML = `<div class="rap-gol stare-goala">${q ? "Nicio sesizare nu se potrivește căutării." : _tab === "tine" ? "Nicio sesizare de la AI." : _tab === "nerasp" ? "Nicio sesizare fără răspuns." : "Nicio sesizare de la utilizatori."}</div>`;
    return;
  }
  cont.innerHTML = `<div class="rap-cap" aria-hidden="true"><span>Cabinet</span><span>Utilizator</span><span>Subiect</span><span>Dată</span></div>`;
  lista.forEach((r) => {
    const faraRaspuns = !!r.nerasp;
    const rand = document.createElement("button");
    rand.className = "rap-rand" + (r.id === _activ ? " rap-rand-activ" : "");
    // [17.5-L2, AC437, decizia Costin 09.12.2026 10:04] un singur rând, în coloane: cabinet, utilizator, subiect, dată — fără rând al doilea;
    // subiectul din listă e cel scris de utilizator sau cel generat fără denumirea și CUI-ul firmei-client (`raportari_api.subiect_lista`)
    const semne = [r.triaj_decizie === "escaladare" ? "escaladată de asistentul AI" : "", r.acoperita_de ? `răspuns în firul #${r.acoperita_de}` : ""].filter(Boolean);
    rand.innerHTML = `
      <span class="rap-c rap-c-cabinet"><span class="rap-bulina ${faraRaspuns ? "rap-bulina-on" : ""}" aria-label="${faraRaspuns ? "fără răspuns" : "cu răspuns"}"></span><span class="rap-cabinet">${esc(r.cabinet || "")}</span></span>
      <span class="rap-c rap-autor">${esc(r.autor || "")}</span>
      <span class="rap-c rap-subiect">${esc(titluLista(r))}${semne.length ? ` <span class="rap-semn">· ${esc(semne.join(" · "))}</span>` : ""}</span>
      <span class="rap-c rap-cand">${dataScurta(r.ultim_mesaj_la || r.creat_la)}</span>
    `;
    rand.dataset.fir = String(r.id);
    rand.addEventListener("click", () => deschideSesizare(corp, nav, r.id));  // master-detail: firul in coloana dreapta, acelasi ecran
    cont.appendChild(rand);
  });
}

async function deschideSesizare(corp, nav, id) {
  _activ = id;
  corp.querySelectorAll(".rap-rand").forEach((b) => b.classList.remove("rap-rand-activ"));

  const fir = corp.querySelector("#rap-fir");
  fir.innerHTML = `<p class="ecran-nota">Se încarcă firul…</p>`;

  let d;
  try {
    d = await api.get(`/raportari/${id}`);
  } catch {
    fir.innerHTML = `<p class="ecran-nota">Nu s-a putut încărca sesizarea.</p>`;
    return;
  }
  const cap = d.raportare || d;
  const mesaje = d.mesaje || cap.mesaje || [];

  // marcheaza citit (admin citeste mesajele utilizatorului)
  try { await api.post(`/raportari/${id}/citit`, {}); } catch {}

  const eTine = !!(_toate.find((x) => x.id === id) || {}).pentru_admin;
  // [17.5-K1, AC529] firele aceluiași cabinet: răspunsul dat aici poate acoperi alt fir (care iese din «Nerăspunse»)
  const frati = _toate.filter((r) => r.id !== id && r.cabinet_id != null && r.cabinet_id === (_toate.find((x) => x.id === id) || {}).cabinet_id);
  const etMutare = eTine
    ? "↩ Mută înapoi la „De la utilizatori”"
    : "Nu ține de aplicație → mută la „De la AI”";

  fir.innerHTML = `
    <div class="rap-fir-cap">
      <div class="rap-fir-subiect">${esc(titluFir(cap))}</div>
      <div class="rap-fir-meta">${esc(cap.cabinet || "")}${cap.autor ? " · " + esc(cap.autor) : ""}</div>
      ${triajHtml(cap)}
      ${cap.acoperita_de ? `<span class="rap-fir-meta" id="rap-acoperit">Răspunsul acestui fir e în firul #${esc(String(cap.acoperita_de))}.</span>` : ""}
      ${frati.length ? `<span class="rap-leaga"><label for="rap-leaga-fir">Acest răspuns acoperă și firul</label>
        <select id="rap-leaga-fir" class="camp-input" aria-label="Firul acoperit de răspuns">${ALEGE}${frati.map((r) => `<option value="${r.id}">#${r.id} · ${esc(titluFir(r))}</option>`).join("")}</select>
        <button type="button" class="buton-secundar" id="rap-leaga" data-actiune="POST /raportari/{rid}/acopera">Leagă</button></span>` : ""}
      <button class="buton-secundar rap-muta" id="rap-muta">${etMutare}</button>
      ${cap.stare !== "inchisa" ? `<button class="buton-secundar rap-muta" id="rap-inchide">\u00cenchide sesizarea</button>` : `<span class="rap-fir-stare rap-stare-inchisa">\u00eenchis\u0103</span>`}
    </div>
    <div class="rap-mesaje" id="rap-mesaje"></div>
    <div class="rap-compose">
      <textarea aria-label="Răspunsul tău" id="rap-text" class="rap-text" placeholder="Scrie răspunsul…" rows="3"></textarea>
      <div class="rap-compose-bara">
        <label class="rap-atas"><input type="file" id="rap-img" accept="image/*" hidden><span>Atașează imagine</span></label>
        <button class="buton-primar rap-trimite" id="rap-trimite">Trimite</button>
      </div>
      <div class="rap-img-nume" id="rap-img-nume"></div>
    </div>
  `;
  randeazaMesaje(fir.querySelector("#rap-mesaje"), mesaje);
  randeazaLista(corp, nav); // reflecta becul/contoarele
  // [17.5-L23, AC763] pe ecranul îngust firul stă sub listă: sesizarea aleasă se aduce în vedere, cu editorul și «Trimite» (AC517)
  if (window.matchMedia && window.matchMedia("(max-width: 900px)").matches) fir.scrollIntoView({ block: "nearest" });

  const inputImg = fir.querySelector("#rap-img");
  const numeImg = fir.querySelector("#rap-img-nume");
  inputImg.addEventListener("change", () => {
    numeImg.textContent = inputImg.files[0] ? inputImg.files[0].name : "";
  });
  fir.querySelector("#rap-trimite").addEventListener("click", () => trimiteRaspuns(corp, nav, id, fir));
  const bLeaga = fir.querySelector("#rap-leaga");
  if (bLeaga) bLeaga.addEventListener("click", async () => {
    const alt = fir.querySelector("#rap-leaga-fir").value;
    if (!alt) { refuzPeRand(bLeaga, "Alege firul pe care îl acoperă răspunsul."); return; }
    try {
      await api.post(`/raportari/${alt}/acopera`, { fir_raspuns: id });
      await incarcaLista(corp, nav);
      arataMesaj(fir.querySelector(".rap-fir-cap"), `Firul #${alt} e legat de răspunsul din acest fir: iese din «Nerăspunse» până la un mesaj nou în el.`, "ok");
    } catch (e) { refuzPeRand(bLeaga, (e && e.mesaj) || "Firele nu s-au legat."); }
  });
  fir.querySelector("#rap-muta").addEventListener("click", () => mutaSesizare(corp, nav, id, !eTine));
  const bInc = fir.querySelector("#rap-inchide");
  if (bInc) bInc.addEventListener("click", async () => {
    bInc.disabled = true;
    try { await api.post(`/raportari/${id}/stare`, { stare: "inchisa" }); await incarcaLista(corp, nav); fir.innerHTML = `<div class="rap-gol">Sesizare \u00eenchis\u0103.</div>`; }
    catch { bInc.disabled = false; refuzPeRand(bInc, "Nu s-a putut închide sesizarea. Reîncearcă."); }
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

function randeazaMesaje(cont, mesaje) {
  cont.innerHTML = "";
  if (!mesaje.length) { cont.innerHTML = `<div class="rap-gol">Fără mesaje.</div>`; return; }
  mesaje.forEach((m) => {
    const eAdmin = ["admin", "ai"].includes(m.rol_autor || m.rol);  // [triaj_ai] mesajele AI pe partea admin
    const bloc = document.createElement("div");
    bloc.className = "rap-msg " + (eAdmin ? "rap-msg-admin" : "rap-msg-user");
    const fis = fisiereHTML(m.atasamente, false);   // [C36] prin ruta autentificată; echipa iConta.eu descarcă, nu șterge
    bloc.innerHTML = `
      <div class="rap-msg-text">${esc(m.text || "")}</div>
      ${fis ? `<div class="rap-mesaj-poze">${fis}</div>` : ""}
      <div class="rap-msg-cand">${dataScurta(m.cand || m.creat_la)}</div>
    `;
    cont.appendChild(bloc);
    legaFisiere(bloc);
  });
  cont.scrollTop = cont.scrollHeight;
}

async function trimiteRaspuns(corp, nav, id, fir) {
  const ta = fir.querySelector("#rap-text");
  const text = (ta.value || "").trim();
  const inputImg = fir.querySelector("#rap-img");
  const fisier = inputImg.files[0] || null;
  // [R157, 05.09.2026] Aici era un `return` gol: apasat cu casuta goala, ecranul nu facea
  // nimic si NU spunea nimic — singurul verdict care e defect in campanie. Serverul stie
  // raspunsul (`raportari_api.adauga_mesaj` -> `TEXT_GOL`), dar cererea nu pleca niciodata.
  if (!text && !fisier) {
    const b0 = fir.querySelector("#rap-trimite");
    refuzPeRand(b0, "Scrie un răspuns sau atașează o imagine înainte de a trimite.");
    return;
  }

  const btn = fir.querySelector("#rap-trimite");
  btn.disabled = true; btn.textContent = "Se trimite…";
  try {
    const r = await api.post(`/raportari/${id}/mesaj`, { text });
    const mid = r.mesaj_id;   // [C5 clasa, 07.10.2026] ruta întoarce numai `mesaj_id`; alternativele `id` și `mesaj.id` nu existau (citiri moarte)
    if (fisier && mid != null) {
      const fd = new FormData();
      fd.append("fisier", fisier);
      await api.postForm(`/raportari/mesaj/${mid}/imagine`, fd);
    }
  } catch {
    btn.disabled = false; btn.textContent = "Trimite";
    refuzPeRand(btn, "Nu s-a putut trimite răspunsul.");
    return;
  }
  await incarcaLista(corp, nav);
  await deschideSesizare(corp, nav, id);
}

async function mutaSesizare(corp, nav, id, valoare) {
  try {
    await api.post(`/raportari/${id}/pentru-admin`, { valoare });
  } catch {
    corp.querySelectorAll(".msg-eroare").forEach((x) => x.remove());
    corp.insertAdjacentHTML("afterbegin", '<p class="msg-eroare">Nu s-a putut muta sesizarea.</p>');
    return;
  }
  _activ = null;
  corp.querySelector("#rap-fir").innerHTML = `<div class="rap-gol">Mutată. Alege altă sesizare.</div>`;
  await incarcaLista(corp, nav);
}

// audit_cab_lot1_v1

// faza_b2_traseu_v1
