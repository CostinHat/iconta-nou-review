// cautare.js — CĂUTAREA GLOBALĂ din antet (lotul 13, deficiența 681; decizia Costin 25.10.2026, comanda 13.1, verbatim: „Căsuță de căutare
// în antet, mereu vizibilă; scrii o funcție, o declarație sau un nume («diurnă», «tichet», «D112», un salariat) și te duce în fereastra
// potrivită, pentru firma în lucru. Proba: «Decont deplasare / diurnă» nu se găsește azi fără să știi că e în Operațiuni → Personal și
// deconturi.”). DS cap.9 „Căutarea globală”.
//
// PRECIZAREA din 26.10.2026 (Costin, comanda 13.1, verbatim): „căutarea este a funcțiilor aplicației (scrii «D300», «stat de plată», «NIR» și
// te duce în fereastra respectivă), nu căutare de documente sau date. Căsuța trebuie să fie accesibilă din fiecare fereastră de lucru (pe bara
// de sus a ferestrei, lângă traseu), nu doar în antetul paginii, care e acoperit de ferestre; plus scurtătura Ctrl+K de oriunde.” Deci:
// (1) rezultatele sunt FUNCȚII — cardurile ferestrei firmei, operațiunile speciale, declarațiile (numele unui salariat e dată, nu se caută);
// (2) aceeași componentă se montează în antetul paginii ȘI în bara de sus a fiecărei ferestre de lucru, lângă traseu (`puneCautarea` cu
// `{ inainte, id }`, chemată de navigator la fiecare desenare a ferestrei); (3) Ctrl+K (Cmd+K) pune cursorul în căsuța ferestrei de sus, iar
// fără ferestre în cea din antet.
//
// Rezultatele vin de la server (`GET /eu/cautare`, `core/cautare.py`). Lista apare sub căsuță numai cât omul scrie (nimic nu se deschide
// singur); fiecare rezultat e un buton (DS cap.2a, 674); alegerea (clic / Enter) deschide fereastra potrivită PESTE ce e deschis — ce s-a
// tastat într-o fereastră de dedesubt se păstrează (DS cap.3, `nav` păstrează corpul ferestrei). Operațiunile refuzate rolului nu apar (`permis`).
// Gard: `core/test_lot13_ds_cautare.py` (server + structură) + e2e `frontend_test/e2e/e2e_lot13_ds.py::test_def_681_*`.
import { api, esc, ultimaCerere } from "./api.js?v=3a4bdf5ed0";
import { permis } from "./drepturi.js?v=34d0fb0afd";
import { sesiune } from "./sesiune.js?v=6c87afbac5";   // [17.5-F8, AC235] rolul, pentru destinațiile numai ale administratorului

const ASTEPTARE_MS = 200;
const TEXT_FARA_FIRMA = "Alege rezultatul, apoi firma în care vrei să lucrezi.";

function _fereastraSus() {
  const f = [...document.querySelectorAll(".fereastra")];
  return f.length ? f[f.length - 1] : null;
}

// elementul `sel` în fereastra de sus, cât apare (ecranele se încarcă după o cerere)
function _asteapta(sel, ms = 20000) {
  return new Promise((rez, resp) => {
    const t0 = Date.now();
    const caut = () => {
      const f = _fereastraSus();
      const el = f && f.querySelector(sel);
      if (el) { rez(el); return; }
      if (Date.now() - t0 > ms) { resp(new Error("nu a apărut " + sel)); return; }
      setTimeout(caut, 80);
    };
    caut();
  });
}

// [17.5-Z7, AC802] înregistrarea întreagă a firmei în lucru (cu regimul contabil cerut de fereastra firmei), din lista firmelor contului;
// folosită și de bara «În lucru» (navigator.js) la redeschiderea firmei
export async function firmaInLucruDinLista(nav) {
  const tid = nav.firmaInLucruId && nav.firmaInLucruId();
  if (!tid) return null;
  const r = await api.get("/tenants");
  return ((r && r.tenants) || []).find((t) => Number(t.id) === Number(tid)) || null;
}

// fereastra firmei în lucru: cea de sus, dacă e deja ea (are cardurile firmei), altfel se deschide peste ce e deschis
async function _fereastraFirmei(nav, t) {
  const sus = _fereastraSus();
  if (sus && sus.querySelector('[id^="fa-"]') && String(sus.getAttribute("aria-label") || "").startsWith(String(t.nume || ""))) return;
  const { deschideFirma } = await import("./ecrane/firme.js?v=05f9f70c5c");
  deschideFirma(t, nav);
  await _asteapta('[id^="fa-"]');
}

// [17.1] un card dintr-un grup pliat al ferestrei firmei nu se vede: grupul se deschide prin butonul lui de titlu (aceeași stare ca la clicul omului) și rămâne deschis
function _deschideGrupul(el) {
  const sectiune = el.closest(".firme-grup");
  if (!sectiune) return;
  const buton = sectiune.querySelector("button.firme-grup-btn[aria-controls]");
  const zona = buton && sectiune.querySelector("#" + CSS.escape(buton.getAttribute("aria-controls")));
  if (zona?.contains(el) && zona.hidden && buton.getAttribute("aria-expanded") === "false") buton.click();
}

async function _cardul(nav, t, cheie) {
  await _fereastraFirmei(nav, t);
  const b = await _asteapta("#fa-" + cheie);
  _deschideGrupul(b);
  if (b.disabled || b.offsetParent === null) throw new Error("Fereastra „" + (b.textContent || cheie).trim().split("\n")[0]
    + "” nu se poate deschide pentru firma aceasta sau pentru rolul tău.");
  b.click();
}

// [15.1-E3, 681.2] un ecran din catalog se deschide prin pașii lui (aceiași pe care îi face contabilul: clic pe card, clic pe buton). Un pas e
// `{click: CSS, text?}` sau `{text}`; elementul se caută întâi în fereastra de sus, apoi în pagină (cardurile cabinetului stau în pagină).
async function _pasiiEcranului(pasi) {
  for (const p of pasi) {
    const t0 = Date.now();
    let el = null;
    while (!el) {
      const sus = _fereastraSus();
      const caut = (r) => {
        if (!r) return null;
        const lista = [...r.querySelectorAll(p.click || p.focus || "button, a")];
        const dupa = p.text ? lista.filter((e) => (e.textContent || "").includes(p.text)) : lista;
        return dupa.find((e) => !e.disabled) || null;
      };
      el = caut(sus) || caut(document);
      if (!el) {
        if (Date.now() - t0 > 20000) throw new Error("Fereastra „" + (p.text || p.click) + "” nu s-a putut deschide din căutare.");
        await new Promise((r) => setTimeout(r, 80));
      }
    }
    _deschideGrupul(el);
    if (p.focus) {
      el.scrollIntoView({block: "center"});
      el.focus({ preventScroll: true });
      if (document.activeElement !== el) throw new Error("Câmpul cerut nu este disponibil în fereastră.");
      continue;
    }
    el.click();
    await new Promise((r) => setTimeout(r, 250));
  }
}

// alegerea unui rezultat: fereastra potrivită, pe firma în lucru
export async function deschideRezultatul(x, nav) {
  if (x.fel === "functie" && !x.firma) return deschideRezultatul(x.deschidere, nav);
  if (x.destinatie === "alege_firma") {
    const { alegeFirmaDinBara } = await import("./ecrane/firme.js?v=05f9f70c5c");
    alegeFirmaDinBara(nav);
    return;
  }
  if (x.fel === "ecran" && !x.firma) { await _pasiiEcranului(x.pasi); return; }   // ecranele cabinetului nu cer o firmă în lucru
  if (x.fel === "destinatie") {   // [17.5-F8, AC235] destinația butonului „Deschide …” (ecran_destinatie.ECRANE), cu drepturile ei (numai administratorul, ca la refuz)
    const { ECRANE } = await import("./ecrane/ecran_destinatie.js?v=b3d45000bd");
    const e = ECRANE[x.cheie];
    if (!e) throw new Error("Fereastra nu mai există.");
    const rol = (sesiune.user() || {}).rol;
    if (e.numaiAdmin && rol !== "admin_firma" && rol !== "superadmin") throw new Error(e.faraDrept);
    e.deschide(nav, (nav.firmaInLucruId && nav.firmaInLucruId()) || null, null, null, null);
    return;
  }
  const t = await firmaInLucruDinLista(nav);
  if (!t) {
    const { alegeFirmaDinBara } = await import("./ecrane/firme.js?v=05f9f70c5c");
    alegeFirmaDinBara(nav, async (firma) => {
      try {
        const raspuns = await api.get("/eu/cautare?q=" + encodeURIComponent(x.titlu) + "&tenant_id=" + encodeURIComponent(firma.id));
        const identitate = r => r.fel + ":" + (r.id || r.cheie || r.tip);
        const rezultat = raspuns.rezultate.find(r => identitate(r) === identitate(x));
        if (!rezultat) throw new Error(x.motiv_firma || "Funcția nu este disponibilă pentru firma aleasă.");
        await _deschideLaFirma(rezultat, nav, firma);
      } catch (e) {
        nav.deschide(x.titlu, corp => {
          corp.textContent = e?.mesaj || e?.message || "Fereastra nu s-a putut deschide.";
        });
      }
    });
    return;
  }
  return _deschideLaFirma(x, nav, t);
}

async function _deschideLaFirma(x, nav, t) {
  if (x.fel === "functie") {
    // [17.5-A5, AC431 / AC453] funcția cu intenție (adeverința / fluturașul) deschide Salariați cu intenția păstrată: alegerea salariatului
    // duce direct la documentul cerut (`firme.js::intentieSalariati`)
    if (x.intentie) (await import("./ecrane/firme.js?v=05f9f70c5c")).intentieSalariati(t.id, x.intentie);
    return _deschideLaFirma(x.deschidere, nav, t);
  }
  if (x.fel === "bilant") {
    await _cardul(nav, t, "bilant");
    const selector = await _asteapta("#bl-tip");
    selector.value = x.tip;
    selector.dispatchEvent(new Event("change", { bubbles: true }));
    return;
  }
  if (x.fel === "ecran") { await _fereastraFirmei(nav, t); await _pasiiEcranului(x.pasi); return; }
  if (x.fel === "card") { await _cardul(nav, t, x.cheie); return; }
  if (x.fel === "operatiune") {
    await _cardul(nav, t, "operatiuni");
    (await _asteapta('[data-op="' + CSS.escape(x.cheie) + '"]')).click();
    return;
  }
  if (x.fel === "declaratie") {
    await _fereastraFirmei(nav, t);
    const { randeazaDeclaratii } = await import("./ecrane/declaratii.js?v=3fc2580399");
    nav.deschide("Declarații", (c2) => randeazaDeclaratii(c2, nav, { tenant_id: t.id, nume: t.nume }, { tenant_id: t.id, tip: x.tip }),
      { lat: "tabel" });
    return;
  }
}

// Căsuța de căutare. `bara` = bara în care se montează (antetul paginii sau antetul unei ferestre); `opt.inainte` = elementul înaintea căruia
// se pune (implicit spațiul care împinge butoanele la dreapta, în antetul paginii); `opt.id` = id-ul căsuței (unic pe pagină: antetul
// paginii `cautare-globala`, fereastra `cautare-fereastra`).
export function puneCautarea(bara, nav, opt = {}) {
  const id = opt.id || "cautare-globala";
  const ingust = matchMedia("(max-width: 700px)");   // [17.5-K, AC020] aceeași interogare ca CSS-ul căsuței (stil.css, media 700 px)
  const TEXT_LUNG = "Caută o funcție: D300, stat de plată, NIR…";
  const idRez = opt.id ? opt.id + "-rez" : "cautare-rez";   // lista antetului paginii își păstrează id-ul de la început (`#cautare-rez`)
  const loc = document.createElement("div");
  loc.className = "cautare-globala" + (opt.inainte ? " cautare-in-fereastra" : "");
  loc.innerHTML = `<input type="search" id="${id}" class="cautare-camp" autocomplete="off" spellcheck="false"
      placeholder="${ingust.matches ? "Caută" : TEXT_LUNG}" aria-label="Caută o funcție a aplicației (Ctrl+K)" title="Ctrl+K"
      role="combobox" aria-expanded="false" aria-controls="${idRez}" aria-autocomplete="list">
    <div class="cautare-rez" id="${idRez}" role="listbox" aria-label="Rezultatele căutării" hidden></div>`;
  bara.insertBefore(loc, opt.inainte || bara.querySelector(".bara-spatiu"));
  const inp = loc.querySelector("#" + id);
  // textul de îndemn urmează lățimea în orice moment; ascultătorul se scoate la primul eveniment la care căsuța nu mai e în pagină
  const urmeazaLatimea = () => {
    if (!inp.isConnected) { ingust.removeEventListener("change", urmeazaLatimea); return; }
    inp.placeholder = ingust.matches ? "Caută" : TEXT_LUNG;
  };
  ingust.addEventListener("change", urmeazaLatimea);
  const lista = loc.querySelector("#" + idRez);
  let ceas = null, rezultate = [], activ = -1;
  const cerereNoua = ultimaCerere();   // [C103] numai răspunsul ultimei căutări ajunge în listă

  const inchide = () => { lista.hidden = true; inp.setAttribute("aria-expanded", "false"); activ = -1; };
  const marcheaza = () => lista.querySelectorAll("button.cautare-item").forEach((b, i) => {
    b.classList.toggle("buton-activ", i === activ);
    b.setAttribute("aria-selected", i === activ ? "true" : "false");
  });
  const deseneaza = (mesaj) => {
    lista.innerHTML = (mesaj ? `<p class="cautare-mesaj" role="status">${esc(mesaj)}</p>` : "")
      + rezultate.map((x, i) => `<button type="button" class="btn-link cautare-item" role="option" data-i="${i}"
          data-fara-actiune="deschide fereastra găsită; acțiunea o face fereastra"><span class="cautare-titlu">${esc(x.titlu)}</span>
          <span class="cautare-unde">${esc(x.unde || "")}</span></button>`).join("");
    lista.hidden = false;
    inp.setAttribute("aria-expanded", "true");
    activ = -1;
    lista.querySelectorAll("button.cautare-item").forEach((b) => b.addEventListener("click", () => alege(Number(b.dataset.i))));
  };
  const alege = async (i) => {
    const x = rezultate[i];
    if (!x) return;
    try {
      inchide();
      inp.value = "";
      await deschideRezultatul(x, nav);
    } catch (e) {
      rezultate = [];
      deseneaza((e && (e.mesaj || e.message)) || "Fereastra nu s-a putut deschide.");
    }
  };
  const cauta = async (q) => {
    const actuala = cerereNoua();
    const tid = nav.firmaInLucruId && nav.firmaInLucruId();
    let r;
    try {
      r = await api.get("/eu/cautare?q=" + encodeURIComponent(q) + (tid ? "&tenant_id=" + encodeURIComponent(tid) : ""));
    } catch (e) {
      if (!actuala()) return;
      rezultate = [];
      deseneaza((e && e.mesaj) || "Căutarea nu s-a putut face — reîncearcă.");
      return;
    }
    if (!actuala()) return;   // a sosit răspunsul unei căutări mai vechi
    // acțiunea unei operațiuni se compune ca la butoanele ei (`actiuneOp`); cele refuzate rolului nu apar
    const { actiuneOp } = await import("./ecrane/operatiuni_ecran.js?v=d4f930f16e");
    if (!actuala()) return;
    const accesibil = x => x.ruta ? permis(actiuneOp(x)) : (!x.actiune || permis(x.actiune));
    rezultate = ((r && r.rezultate) || []).filter(x => accesibil(x) && (!x.deschidere || accesibil(x.deschidere)));
    const deFirma = rezultate.some((x) => (x.fel !== "card" && x.fel !== "operatiune" && x.fel !== "ecran") || (x.fel === "ecran" && !x.firma)) || tid;
    deseneaza(rezultate.length ? (deFirma ? "" : TEXT_FARA_FIRMA) : `Nimic găsit pentru „${q}”.`);
  };
  inp.addEventListener("input", () => {
    clearTimeout(ceas);
    const q = inp.value.trim();
    if (q.length < 2) { cerereNoua(); inchide(); return; }
    ceas = setTimeout(() => cauta(q), ASTEPTARE_MS);
  });
  inp.addEventListener("keydown", (e) => {
    const n = rezultate.length;
    if (e.key === "Escape") { inchide(); inp.blur(); return; }
    if (lista.hidden || !n) return;
    if (e.key === "ArrowDown") { e.preventDefault(); activ = (activ + 1) % n; marcheaza(); }
    else if (e.key === "ArrowUp") { e.preventDefault(); activ = (activ - 1 + n) % n; marcheaza(); }
    else if (e.key === "Enter") { e.preventDefault(); alege(activ < 0 ? 0 : activ); }
  });
  // fereastra se redesenează (căsuța nouă, cea veche iese din DOM): ascultătorul vechi se scoate, nu se adună câte unul pe fiecare desenare
  const laClic = (e) => {
    if (!loc.isConnected) { document.removeEventListener("pointerdown", laClic, true); return; }
    if (!loc.contains(e.target)) inchide();
  };
  document.addEventListener("pointerdown", laClic, true);
  return inp;
}

// Ctrl+K (Cmd+K) de oriunde: cursorul în căsuța ferestrei de sus (ferestrele acoperă antetul paginii), altfel în cea din antet. Fără nicio
// căsuță (clientul din portal n-are căutare) tasta rămâne a browserului.
export function focuseazaCautarea() {
  const ferestre = [...document.querySelectorAll(".fereastra .cautare-camp")];
  const inp = ferestre.length ? ferestre[ferestre.length - 1] : document.querySelector(".bara .cautare-camp");
  if (!inp) return false;
  inp.focus({ preventScroll: true });
  inp.select();
  return true;
}

document.addEventListener("keydown", (e) => {
  if ((e.ctrlKey || e.metaKey) && !e.altKey && !e.shiftKey && String(e.key).toLowerCase() === "k" && focuseazaCautarea()) e.preventDefault();
});
