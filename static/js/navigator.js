// navigator.js — managerul de ferestre (inima shell-ului).
//
// DESKTOP rolului:
//   bara albastră sus: logo + iConta + context rol + user + IEȘIRE (portocaliu, dreapta)
//   bara albastru-gri dedesubt (cabinet/asistent): firma în lucru
//   client: doar bara albastră (o singură firmă)
// FEREASTRĂ de lucru (modală, centrală peste overlay umbrit):
//   ← stânga-sus -> UN PAS ÎNAPOI pe traseul parcurs (apare doar când există drum);
//   X dreapta-sus -> ÎNCHIDE fereastra (acasă). Traseul e memorat de navigator (nav.mergi).

import { mutaPastrandFocusul } from "./ds_piese.js?v=4a0c9a5450";
import { uitaFereastra, memoreazaFereastra, memoreazaCampul } from "./restaurare.js?v=2e679a8748";   // [15.1, 725; 15.1-E3, 725.3]
import { sesiune } from "./sesiune.js?v=6c87afbac5";
import { api, esc, inchidereDialog, cate, ultimaCerere, dataRo, semnAjutor, semnAjutorGrup, confirmaCaseta } from "./api.js?v=4380f82fc7";  // esc canonic (cap.10): strip-html data-lossy inlocuit
import { deschideAnsamblu } from "./ecrane/ansamblu.js?v=26b7462a53";  // [bun_venit_v1] "?" general (ansamblu)
import { baraDeJos } from "./cadru.js?v=3acab9d015";   // [15.1-E2, pct.3] bara de jos a ferestrei de lucru
import { puneCautarea, firmaInLucruDinLista } from "./cautare.js?v=7051ff225e";   // [lotul 13, 681] căutarea globală din antet (versiunea o pune `versioneaza_assets.py --scrie`)
import * as _coaja from "./coaja.js?v=2776271008";  // [DS cap.25] contractul proprietar<->chirias
import * as _versiune from "./versiune.js?v=9a0ee2174b";      // [R129] anunta o publicare noua, fara sa intrerupa
import { numeDeSalut } from "./ecrane/salut.js?v=11b536ae17";   // [269] numele din salut, același loc ca pagina principală
import { reimprospateazaDrepturi } from "./drepturi.js?v=34d0fb0afd";   // [265] drepturile recitite pe ceasul aplicației

// [p21_bara_lant] contextul barei 1 ca LANT, citit din sesiune.user() (sursa unica)
function _functieAsistent(u) {
  return u.poate_valida ? "Asistent senior" : "Asistent junior";
}
function _numeUtilizator(u) {
  return [u.nume, u.prenume].filter(Boolean).join(" ") || u.email || "";
}
function contextBara(u) {
  switch (u.rol) {
    case "client":  // [p90_client_bara] cabinet (slab) + firma clientului
      return { verigi: [
        ...(u.nume_firma ? [{ text: "Cabinet de contabilitate · " + u.nume_firma, slab: true }] : []),
        { text: u.nume_tenant || u.nume || "" },
      ] };
    // [17.5-Q10, AC188] cabinetul și utilizatorul: „<numele cabinetului> · <utilizatorul>”, o singură verigă pe un singur rând, cu elipsă
    // când nu încape și textul întreg la trecerea mouse-ului (`title`); căutarea și „Ieși din cont” rămân în bară, fără derulare laterală
    case "angajat":
      return { verigi: [  // [p23_bara_fix]
        { text: (u.nume_firma || "") + " · " + _numeUtilizator(u), identitate: true },
        { text: _functieAsistent(u), slab: true, functie: true },   // [265] rescrisă la o schimbare de drepturi
      ] };
    case "superadmin": // [p37_admin_desktop]
      return { verigi: [ { text: "Admin iConta" } ] };
    default:
      return { verigi: [
        { text: (u.nume_firma || "") + " · " + _numeUtilizator(u), identitate: true },
      ] };
  }
}

// ── [lotul 11, deficiența 445, comanda Costin 11.1 pct.21, verbatim: „orice buton «Deschide X» dintr-un refuz întoarce în formularul de
// plecare, cu datele intacte.”] Inventarul lotului 11: ce s-a TASTAT se păstra la „←” (pct.1b, mai jos), dar (1) un formular în care omul
// doar a ales / a apăsat se redesena de la zero; (2) X din destinație arunca tot drumul, cu formularul; (3) numai patru ecrane spuneau
// „Înapoi la <formular>”, iar butoanele puse automat lângă refuz (api.js) nu treceau `inapoiLa`. UN mecanism, aici:
//   - `nav.dinRefuz()` (chemat de `butonSpreEcran` chiar înainte de `deschide`): fereastra de dedesubt se păstrează ORICUM (elementul ei,
//     cu valorile, rândurile și refuzul afișat), iar fereastra nouă ține minte unde întoarce (`intoarcere`);
//   - săgeata ferestrei-destinație spune „← Înapoi la <formular>”, iar X o închide numai pe ea și întoarce la formular;
//   - `nav.titluCurent()` dă destinației numele formularului (`inapoiLa` implicit).
// Gard: verificator INTOARCERE_DIN_REFUZ + `core/test_lot11_u0_intoarcere.py` (în browser) + e2e `test_def_445_*`.
let _dinRefuz = 0;
// [17.5-F7, AC207] entitatea din antetul ferestrei: „<nume> · CUI <cod>” = zona numelui + zona CUI-ului (separate, ca o scurtare a numelui să nu atingă
// niciodată codul); fără „· CUI ” (ex. „Panou Admin”) = numai zona numelui
function _entitateHtml(t) {
  const m = String(t || "").match(/^(.*?)\s*(· CUI .+)$/);
  return m ? `<span class="fir-firma-nume">${esc(m[1])}</span><span class="fir-firma-cui">${esc(m[2])}</span>` : `<span class="fir-firma-nume">${esc(t)}</span>`;
}

function _butonInapoi(sus, areInapoi) {
  const optiuni = sus.optiuni || {};
  if (optiuni.lat === "mic") return "";   // [AC143] fereastra mică de confirmare n-are „←”: renunțarea e „✕” sau „Renunță”
  const ascuns = areInapoi ? "" : ' style="display:none"';
  if (sus.intoarcere && sus.intoarcere.titlu && !(sus.pasi && sus.pasi.length)) {
    const t = esc("Înapoi la " + sus.intoarcere.titlu);
    // AC377. Dacă revenirea indică exact firma deja vizibilă în antet, păstrăm
    // destinația în numele accesibil al săgeții și lăsăm loc numelui și CUI-ului.
    const numeFirma = sus.firma && sus.firma.nume + (sus.firma.cui ? " · CUI " + sus.firma.cui : "");
    if (optiuni.sageataSimpla || (numeFirma && sus.intoarcere.titlu === numeFirma && optiuni.lat !== "nota")) return `<button class="nav-sageata nav-inapoi" title="${t}" aria-label="${t}"${ascuns}><span aria-hidden="true">←</span></button>`;   // [AC180] fereastra unui card: numai săgeata, destinația stă în aria-label și title
    return `<button class="nav-sageata nav-inapoi nav-inapoi-la" title="${t}" aria-label="${t}"${ascuns}><span aria-hidden="true">←</span><span>${t}</span></button>`;
  }
  return `<button class="nav-sageata nav-inapoi" title="Înapoi" aria-label="Înapoi"${ascuns}><span aria-hidden="true">←</span></button>`;
}

// [16.8, 759] ieșirea din cont NU arată ca „înapoi”: pictogramă de ieșire (săgeată care iese dintr-un cadru, ca pictogramele vecine); în previzualizarea portalului
// client butonul închide previzualizarea și o spune cu text (sesiune.iesi() închide fila)
function _ieseDinCont() {
  if (sesiune.estePreview()) return `<button class="nav-iesire nav-iesire-preview" id="nav-iesire" title="Închide previzualizarea" aria-label="Închide previzualizarea">Închide previzualizarea</button>`;
  return `<button class="nav-iesire" id="nav-iesire" title="Ieși din cont" aria-label="Ieși din cont"><svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><path d="M16 17l5-5-5-5"/><path d="M21 12H9"/></svg></button>`;
}

export function creeazaNavigator(radacina, desktopRandator) {
  const stiva = [];        // ferestre deschise
  // [deficiența 207, retestul Costin 09.10: „Pachete lunare: câmpul «Firmă» nu vine cu firma în lucru”] firma în lucru are și id-ul,
  // ca ecranele generale (Pachete lunare, Declarații) să pornească pe ea; se ține în sesiunea tabului, ca o reîncărcare să n-o piardă
  const CHEIE_FIRMA_LUCRU = "iconta_firma_in_lucru";
  let firmaInLucru = null; // numele firmei-client procesate (bara de jos)
  let firmaInLucruId = null;
  // [17.5-Z7, AC802] redeschiderea firmei în lucru: fereastra firmei cere
  // înregistrarea ei întreagă (regimul contabil decide cardurile), din lista firmelor contului, ca la căutare (`cautare.js::firmaInLucruDinLista`)
  async function _redeschideFirma() {
    const [m, t] = await Promise.all([import("./ecrane/firme.js?v=10c68c390b"), firmaInLucruDinLista(nav)]);
    if (t) m.deschideFirma(t, nav);
  }
  let firmaInLucruCui = "";
  let _firmaNoua = false;   // [15.1-E2] o firmă a fost pusă în lucru de la ultima fereastră deschisă: fereastra următoare e a ei (bara de sus)
  let _firmaFereastra = null;   // [17.5-F11, AC240] firma ferestrei următoare, cerută explicit (`nav.deschideLaFirma`)
  try { const v = JSON.parse(sessionStorage.getItem(CHEIE_FIRMA_LUCRU) || "null"); if (v && v.nume) { firmaInLucru = v.nume; firmaInLucruId = v.id || null; firmaInLucruCui = v.cui || ""; } } catch { /* sesiune fără stocare: pornește fără firmă */ }

  // Identitatea portalului vine din firma contului activ, inclusiv în previzualizare.
  let contextPortal;
  function puneFirmaPortal(fir, titlu) {
    const sesiuneCurenta = sesiune.token();
    if (!contextPortal || contextPortal.sesiune !== sesiuneCurenta) {
      const cerere = api.get("/portal/firma");
      contextPortal = { sesiune: sesiuneCurenta, cerere };
    }
    const context = contextPortal;
    context.cerere.then(r => {
      if (!fir.isConnected || sesiune.token() !== context.sesiune) return;
      const nume = r.firma?.nume || r.nume;
      if (!nume || !r.firma?.cui) {
        if (contextPortal === context) contextPortal = null;
        return;
      }
      const _titluFirma = nume + " · CUI " + r.firma.cui;
      fir.title = _titluFirma + " › " + titlu;
      fir.innerHTML = `<span class="fir-firma" title="${esc(_titluFirma)}">${_entitateHtml(_titluFirma)}</span>`
        + `<span class="fir-sep" aria-hidden="true">›</span><span class="fir-acum" aria-current="page">${esc(titlu)}</span>`;
    }).catch(() => {
      if (contextPortal === context) contextPortal = null;
    });
  }

  // [17.5-Z21, AC947] ferestrele fără semn de ajutor propriu: titlul lor -> funcționalitatea din registru (FUNCTIONALITATI.csv). Semnul se pune
  // lângă titlu numai când ecranul nu are deja unul, deci un ecran care și-l scrie singur rămâne cum e.
  const AJUTOR_FEREASTRA = [["Model factură", "F048"], ["Audit", "F292"], ["Alege facturile", "F073"], ["Conturile bancare ale firmei", "F011"], ["Din factură", "F044"],
    ["Alege factura", "F044"], ["Alege NIR-ul", "F044"], ["Inventar", "F089"], ["Stoc pe locații", "F089"], ["Transfer", "F089"], ["Reclasificare", "F089"], ["Fișa:", "F089"], ["Analitică", "F140"], ["NIR-urile lunii", "F088"], ["Articole de verificat", "F089"], ["Configurează magazinul", "F102"], ["Modifică configurarea", "F102"], ["Magazin online", "F102"], ["Mișcări, fișe de magazie", "F089"], ["De unde vin cifrele", "F279"],
    ["Înainte de preluare în iConta.eu", "F183"], ["Plan de conturi", "F280"]];
  function _semnAjutorFereastra(corp) {
    const h = corp.querySelector("h2");
    if (!h || h.querySelector(".ajutor-btn")) return;
    const titlu = h.textContent.trim(), gasit = AJUTOR_FEREASTRA.find(([t]) => titlu.startsWith(t));
    if (gasit) h.insertAdjacentHTML("beforeend", " " + semnAjutor(gasit[1]));
  }
  const poateAlegeFirma = rol => rol === "admin_firma" || rol === "angajat";
  function leagaAlegerea(zona) {
    const buton = zona.querySelector("button[data-schimba-firma]");
    if (buton) buton.addEventListener("click", async () => {
      const m = await import("./ecrane/firme.js?v=10c68c390b");
      m.alegeFirmaDinBara(nav);
    });
  }

  let observaAntet;
  function randeazaDesktop() {
    if (observaAntet) observaAntet.disconnect();
    radacina.innerHTML = "";
    const u = sesiune.user() || {};
    const ctx = contextBara(u);
    const areBaraJos = u.rol !== "client";

    _coaja.uitaLocurile();   // [DS cap.25] coaja se re-randeaza: locurile vechi nu mai exista
    const ecran = document.createElement("div");
    ecran.className = "desktop";

    // --- antet (banner): inveleste tot chrome-ul de sus intr-un singur <header> landmark,
    // ca subbara/bara3/toasturile sa nu mai fie continut in afara oricarui landmark (axe: region). ---
    const antet = document.createElement("header");
    antet.className = "bara-antet";
    // --- bara albastră ---
    const bara = document.createElement("div");
    bara.className = "bara";
    bara.innerHTML = `
      <img class="bara-logo-img" src="/static/logo_simbol.png" alt="">
      <span class="bara-marca">iConta.eu</span>
      ${ctx.verigi.map((v) => `<span class="bara-chevron" aria-hidden="true">\u203a</span>` +
        `<span class="${v.slab ? "bara-veriga-slab" : "bara-veriga"}${v.identitate ? " bara-identitate" : ""}"${v.functie ? " data-functie-asistent" : ""}${v.identitate ? ` title="${esc(v.text)}"` : ""}>${esc(v.text)}</span>`).join("")}
      <span class="bara-spatiu"></span>
      <button class="nav-ghid" id="nav-ghid" title="Prezentarea aplicației (ansamblu)" aria-label="Prezentarea aplicației (ansamblu)"><svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="3" width="7" height="7" rx="1.3"/><rect x="14" y="3" width="7" height="7" rx="1.3"/><rect x="3" y="14" width="7" height="7" rx="1.3"/><rect x="14" y="14" width="7" height="7" rx="1.3"/></svg><span class="nav-ghid-q">?</span></button>
      <button class="nav-clopot" id="nav-clopot" data-deschide="notificari" title="Notificări" aria-label="Notificări"><svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.7 21a2 2 0 0 1-3.4 0"/></svg><span class="nav-clopot-badge" id="nav-clopot-badge"></span></button>
      ${_ieseDinCont()}
    `;
    bara.querySelector("#nav-iesire").addEventListener("click", async (ev) => {
      const buton = ev.currentTarget;
      buton.disabled = true;
      try { await sesiune.iesi(); }
      catch {
        buton.disabled = false;
        buton.textContent = "Reîncearcă ieșirea din cont";
        buton.setAttribute("aria-label", "Ieșirea nu a fost confirmată. Reîncearcă ieșirea din cont.");
      }
    });
    // [lotul 13, deficiența 681] căutarea globală: în antet, mereu vizibilă, pentru contabil și asistent (nu pentru clientul din portal)
    if (u.rol !== "client") puneCautarea(bara, nav);
    bara.querySelector("#nav-ghid").addEventListener("click", deschideAnsamblu);  // [bun_venit_v1]
    antet.appendChild(bara);
    // [p58_clopot] clopotel notificari -- dupa append, ca badge-ul sa fie in DOM  // [p65_clopot_dom]
    _clopotInit(bara, ecran);
    _sumarLogin(ecran);  // [p64_sumar_toast]

    // --- bara albastru-gri (firma în lucru) ---
    if (areBaraJos) {
      const subbara = document.createElement("div");
      subbara.className = "subbara";
      const icon = `<svg class="subbara-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 21h18"/><path d="M5 21V5a2 2 0 0 1 2-2h6a2 2 0 0 1 2 2v16"/><path d="M19 21V11a2 2 0 0 0-2-2h-2"/><path d="M9 7h2M9 11h2M9 15h2"/></svg>`;
      // ICRD_SUBBARA_ADMIN_SUMAR_V1
      if (u.rol === "superadmin") {
        subbara.classList.add("subbara--admin");
        // [15.10.2026, deficiența 256] textul centralizatorului stă în span-ul LUI: rescrierea întregii bare (innerHTML) ștergea
        // anunțul „Versiune nouă” pus între timp de `_versiune.aseaza()` — superadminul nu afla niciodată de publicare.
        subbara.innerHTML = `${icon}<span class="subbara-gol" data-sumar-admin>Se încarcă centralizatorul...</span>`;
        const sumarAdmin = subbara.querySelector("[data-sumar-admin]");
        // [lotul 13, 644 a — clasa 286] „După suspendare bara de sus rămâne «2 cabinete active» până la reîncărcare”: centralizatorul se
        // recitește după orice scriere reușită pe un cabinet (`iconta:schimbare` din api.js, cu căile scrise), ca pagina principală (286)
        const citesteSumarAdmin = () => import("./api.js?v=4380f82fc7").then(({ api }) => api.get("/admin/activitate/cabinete")).then((r) => {
          const cabinete = (r && r.cabinete) || [];
          const active = cabinete.filter((c) => c.activ).length;
          const firme = cabinete.reduce((s2, c) => s2 + (c.nr_firme || 0), 0);
          const utilizatori = cabinete.reduce((s2, c) => s2 + (c.nr_utilizatori || 0), 0);   // [644 b] conturile, nu salariații
          const facturi = cabinete.reduce((s2, c) => s2 + (c.nr_facturi || 0), 0);
          const declaratii = cabinete.reduce((s2, c) => s2 + (c.nr_declaratii || 0), 0);
          const recomandari = cabinete.reduce((s2, c) => s2 + (c.nr_recomandari || 0), 0);
          sumarAdmin.className = "subbara-admin-sumar";
          sumarAdmin.textContent = `${cate(active, "cabinet activ", "cabinete active")} · ${cate(firme, "firmă", "firme")} · ${cate(utilizatori, "utilizator", "utilizatori")} · ${cate(facturi, "factură emisă", "facturi emise")} · ${cate(declaratii, "declarație depusă", "declarații depuse")} · ${cate(recomandari, "recomandare", "recomandări")}`;
        }).catch(() => {
          sumarAdmin.textContent = "Centralizatorul nu a putut fi încărcat.";
        });
        citesteSumarAdmin();
        const laSchimbareCabinet = (ev) => {
          if (!sumarAdmin.isConnected) { window.removeEventListener("iconta:schimbare", laSchimbareCabinet); return; }
          if (((ev.detail && ev.detail.cai) || []).some((c) => String(c).startsWith("/admin/cabinete/"))) citesteSumarAdmin();
        };
        window.addEventListener("iconta:schimbare", laSchimbareCabinet);
      } else {
        // [17.5-Z2, AC802] firma în lucru din bară se poate redeschide: buton care deschide fereastra ei (cu id-ul știut), altfel textul ei
        subbara.innerHTML = firmaInLucru
          ? `${icon}<span class="subbara-cheie">În lucru:</span> ${firmaInLucruId != null
            ? `<button type="button" class="btn-link subbara-firma" data-redeschide-firma data-fara-actiune="deschide fereastra firmei în lucru" title="Deschide fereastra firmei ${esc(firmaInLucru)}">${esc(firmaInLucru)}</button>`
            : `<span class="subbara-firma">${esc(firmaInLucru)}</span>`}`   /* [331] spațiul și în text, nu numai în `gap` */
          : `${icon}<span class="subbara-gol">Firmă activă: Nicio firmă selectată</span>`;
        const redeschide = subbara.querySelector("[data-redeschide-firma]");
        if (redeschide) redeschide.addEventListener("click", _redeschideFirma);
      }
      antet.appendChild(subbara);
      // [DS cap.25, 21.08.2026] Proprietarul isi DECLARA locul inchiriabil. Chiriasii (ecrane) cer
      // loc prin `coaja.pune(...)`, nu si-l iau cu `document.querySelector(".subbara")`.
      _coaja.inregistreazaLoc(_coaja.LOCURI.BARA_DE_STARE, subbara);
      // [R129] Al doilea chirias al barii: daca s-a gasit deja o versiune noua, anuntul revine
      // dupa re-randarea cojii (care sterge locurile si le declara din nou).
      _versiune.aseaza();
      _versiune.aseazaActualizat();   // [256] „s-a actualizat la versiunea nouă”, după o reîncărcare făcută de aplicație
    }
    // [p25_bara3] bara 3 motivationala — doar asistent (angajat)
    if (u.rol === "angajat") {
      const bara3 = document.createElement("div");
      bara3.className = "bara3";
      bara3.innerHTML = `<span class="bara3-gol">se încarcă realizările tale…</span>`;
      antet.appendChild(bara3);
      urmaresteBara3(bara3);
    }

    ecran.appendChild(antet);   // [a11y_landmark] banner cu tot chrome-ul de sus, INAINTE de main
    const continut = document.createElement("main");
    continut.className = "desktop-continut";
    ecran.appendChild(continut);
    radacina.appendChild(ecran);
    const masoaraAntet = () => radacina.style.setProperty("--margine-firma-in-lucru", Math.max(0, antet.getBoundingClientRect().bottom) + "px");
    observaAntet = new ResizeObserver(masoaraAntet);
    observaAntet.observe(antet);
    masoaraAntet();

    desktopRandator(continut, nav);
    _anunturiBanner(ecran);  /* anunturi_fe_v1 */
    randeazaFerestre();
  }

  // [comanda Costin 05.10.2026 pct.1b] „un contabil nu pierde niciodată ce a completat — … nici când e trimis să completeze
  // altceva”. Măsurat: refuzul emiterii trimitea la Date firmă, iar la „Înapoi” `randeazaFerestre` redesena factura de la zero.
  // Acum: o fereastră (sau un pas) în care omul a TASTAT ceva (`input`/`change`) își păstrează ELEMENTUL `.fereastra-corp` — cu
  // valorile, rândurile adăugate și ascultătorii lui — când se deschide altceva peste ea; la revenire, elementul se pune la loc în
  // locul redesenării și primește `nav:revenire` (un ecran care vrea să-și reîmprospăteze datele ascultă evenimentul). O fereastră
  // neatinsă se redesenează ca înainte. Gard: `core/test_sesiune_fara_pierdere.py` + proba din browser.
  function _corpCurent() { return radacina.querySelector(".fereastra-corp"); }
  function _dePastrat(oricum = false) {
    const c = _corpCurent();
    if (!c || (!c.__murdar && !oricum)) return null;   // [445] `oricum`: deschiderea dintr-un refuz păstrează formularul și neatins
    const f = c.closest(".fereastra");
    return { corp: c, clase: f ? f.className : "" };
  }
  function _marcheazaModificari(corp) {
    if (corp.__ascultaModificari) return;
    corp.__ascultaModificari = true;
    const murdar = (e) => { if (e.isTrusted) corp.__murdar = true; };
    corp.addEventListener("input", murdar, true);
    corp.addEventListener("change", murdar, true);
  }
  window._navPeAcasa = () => stiva.length === 0;   // [256] pe pagina principală (nicio fereastră deschisă)
  window._navAreModificari = () => {
    const c = _corpCurent();
    return !!((c && c.__murdar) || stiva.some((x) => x.pastrat || (x.pasi || []).some((p) => p.pastrat)));
  };

  // ── [lotul 12, C140 (găsită la 485)] SĂGEATA = UN PAS ÎNAPOI, întâi în ecran (DS cap.3: „duce MEREU exact un pas înapoi în ierarhia
  // ecranului”). Un ecran care se redesenează pe loc (editorul de șablon din Contracte, previzualizarea unui import) își declară pasul de
  // dinainte cu `nav.setInapoi(fn)`. Ordinea veche — pas pe traseu -> fereastră -> `setInapoi` — nu ajungea niciodată la `setInapoi` pe a
  // doua fereastră sau într-un pas: „←” din editor închidea Contracte. Acum: (1) pasul intern al ecranului, o singură dată (se consumă
  // înainte de chemare); (2) pasul de pe traseu (`nav.mergi`); (3) fereastra. Ca un `setInapoi` vechi să nu ajungă în alt ecran: un ecran
  // desenat de la început pornește fără pas intern (rădăcina își spune singură, DS cap.3), iar pasul / fereastra la care se revine cu
  // elementul păstrat (pct.1b) își primește înapoi și pasul intern. X nu se schimbă: închide fereastra (deficiența 4); Esc nu închide
  // ferestrele de lucru (DECIZII 04.10.2026). Garda: `core/test_lot12_inapoi_sageata.py` + e2e `test_def_c140_*`.
  // [16.8, 759] UNA singură condiția „←”: apare numai când există un pas înapoi real (altă fereastră dedesubt, pas intern al ecranului sau pas pe traseu);
  // altfel fereastra are numai „✕”. O folosesc și desenul barei, și actualizarea după `setInapoi`.
  const _areInapoiReal = (sus) => stiva.length > 1 || typeof sus.inapoi === "function" || _pasVazut(sus) >= 0;   // traseu_automat_v1
  // [17.5-F11, AC237, DS v2.138 (1)] „←” reface drumul parcurs de om: un pas pus pe traseu de ecran singur, la prima lui desenare, înainte de orice clic
  // (`auto`: Operațiuni speciale deschise direct la o operație desenează lista și trec imediat în formular), nu e un pas pe care omul l-a văzut. Întoarcerea
  // sare peste el: altfel „←” redesena ecranul, care punea din nou același pas (fereastra rămânea pe loc, oricâte apăsări). Indicele ultimului pas văzut, -1 = niciunul.
  function _pasVazut(sus) {
    let i = sus.pasi ? sus.pasi.length - 1 : -1;
    while (i >= 0 && sus.pasi[i].auto) i -= 1;
    return i;
  }
  function _arataSageata() {
    const b = radacina.querySelector(".nav-inapoi");
    const sus = stiva[stiva.length - 1];
    if (b && sus) b.style.display = _areInapoiReal(sus) ? "" : "none";
  }
  function _laPas(sus, idx) {   // întoarcerea la pasul `idx` de pe traseu (săgeata, firul, `inapoiPas`)
    const p = sus.pasi[idx];
    sus.pasi.length = idx;
    sus.curent = p.randator;
    sus.titluCurent = p.titlu || "";  // breadcrumb_v1
    sus.scrollY = p.scrollY || 0;
    sus.pastrat = p.pastrat || null;   // [pct.1b]
    sus.inapoi = p.inapoi || null;     // [C140] pasul intern al pasului păstrat; `randeazaFerestre` îl scoate dacă pasul se redesenează
    sus.neatins = false;               // [17.5-F11] un pas la care se revine a fost văzut: ce pune el pe traseu de aici înainte nu mai e automat
  }

  // [17.5-K1, AC512, sesizarea 3575/2: „butonul X și tasta Escape nu închid fereastra; a trebuit reîncărcată pagina”] un pas de import (Solduri
  // inițiale, Solduri parteneri, Asociați …) se declară cu `nav.inchidereImport(murdar)`: pe el X ȘI Esc închid numai fereastra activă (cea de
  // dedesubt rămâne; pe ultima, pagina principală), focusul revine la elementul care a deschis-o, iar o previzualizare nesalvată (`murdar()`) cere
  // întâi confirmarea, cu „Rămân în fereastră” = închiderea anulată. Nimic nu se salvează și pagina nu se reîncarcă. Celelalte ferestre de lucru
  // rămân pe regula lor (Esc nu le închide, DECIZII 04.10.2026).
  let _declansatorCerut = null;
  const _textEl = (x) => (x.textContent || "").replace(/\s+/g, " ").trim();
  const _escPas = (sus) => !!(sus && sus.escInchide && sus.escInchide.pas === (sus.curent || sus.randator));
  function _focusDeclansator(d) {
    if (!d) return;
    // declanșatorul însuși, dacă fereastra de dedesubt nu s-a redesenat; altfel elementul lui (id / data-cheie), apoi cel cu aceeași piesă și același text
    // fereastra de dedesubt se poate redesena după o cerere: se caută până la 3 s
    const gaseste = () => (d.el && d.el.isConnected ? d.el : d.sel ? document.querySelector(d.sel) : null)
      || (d.piesa ? [...document.querySelectorAll(d.piesa)].find((x) => _textEl(x) === d.text) : null);
    const t0 = Date.now();
    const incearca = () => {
      const el = gaseste();
      if (el && el.focus) { el.focus({ preventScroll: true }); return; }
      if (Date.now() - t0 < 3000) setTimeout(incearca, 100);
    };
    setTimeout(incearca, 50);   // după închiderea confirmării (care își readuce focusul) și după redesenarea ferestrei de dedesubt
  }
  function _inchideActiva() {
    const sus = stiva[stiva.length - 1];
    if (!sus) return;
    const fa = () => {
      const d = sus.declansator;
      if (stiva.length > 1) nav.inapoi(); else nav.acasa();
      _focusDeclansator(d);
    };
    if (_escPas(sus) && sus.escInchide.murdar()) {
      confirmaCaseta(null, "Ce ai încărcat în această fereastră nu e salvat. Închizi fereastra fără să salvezi?", fa,
                     { textOk: "Închide fără să salvezi", textNu: "Rămân în fereastră" });
      return;
    }
    fa();
  }
  document.addEventListener("keydown", (e) => {
    if (e.key !== "Escape" || !stiva.length || document.getElementById("caseta-atentie-activa")) return;
    if (!_escPas(stiva[stiva.length - 1])) return;
    e.preventDefault();
    _inchideActiva();
  });
  // [17.5-Z5, AC932] fereastra firmei în lucru îi scrie deja numele și CUI-ul în antet: numele din bară nu mai urcă peste ea, iar fereastra își păstrează înălțimea
  function _poartaFirmaInLucru() {
    const f = stiva[stiva.length - 1].firma;
    return Boolean(f) && f.id != null && String(f.id) === String(firmaInLucruId);
  }
  function randeazaFerestre() {
    // [15.1, 673.2 / 446.2] o fereastră mică (nota, confirmarea) stă PESTE fereastra de dedesubt, care rămâne vizibilă și inertă: nu apare ecranul
    // cabinetului în spatele ei. Fereastra de dedesubt e overlay-ul ei deja desenat (nu se redesenează: nicio cerere, niciun efect)
    const _suprapuse = [...radacina.querySelectorAll(".fereastra-overlay")];
    const _latSus = stiva.length ? (stiva[stiva.length - 1].optiuni || {}).lat : null;
    const _mica = stiva.length > 1 && (_latSus === "mic" || _latSus === "nota");
    const _fundal = _mica ? _suprapuse.find((o) => o.dataset.nivel === String(stiva.length - 2)) : null;
    _suprapuse.forEach((o) => { if (o !== _fundal) o.remove(); });
    if (_fundal) { _fundal.classList.add("fundal"); _fundal.setAttribute("inert", ""); _fundal.setAttribute("aria-hidden", "true"); }
    // [17.5-Z2, AC802] cât e deschisă o fereastră de lucru, bara «În lucru» poartă numai firma (redeschiderea ei): îndemnurile paginii principale din
    // bară (validarea în doi) stau pe pagina principală, unde se iau deciziile cabinetului
    radacina.classList.toggle("cu-ferestre", stiva.length > 0);
    // [17.5-Z7, AC802, C445] peste fereastra de lucru (cât ecranul), numele firmei în lucru din bară rămâne apăsabil: numai el urcă peste stratul
    // ferestrei (stil.css, `.firma-peste-fereastra`); peste o fereastră mică sau o notă (confirmări, dialoguri) nu urcă — dialogul își păstrează exclusivitatea
    radacina.classList.toggle("firma-peste-fereastra", stiva.length > 0 && _latSus !== "mic" && _latSus !== "nota" && !_poartaFirmaInLucru());
    if (stiva.length === 0) return;
    const sus = stiva[stiva.length - 1];
    const pastrat = sus.pastrat && sus.pastrat.pentru === (sus.curent || sus.randator) ? sus.pastrat : null;
    sus.pastrat = null;
    if (!pastrat) sus.inapoi = null;   // [C140] ecran desenat de la început: niciun pas intern până nu și-l declară el

    const overlay = document.createElement("div");
    overlay.className = "fereastra-overlay";  /* fereastra-de-lucru: doar X (DS cap.9, DECIZII 04.10.2026 — Esc nu aruncă un formular) */
    overlay.dataset.nivel = String(stiva.length - 1);
    const fer = document.createElement("div");
    fer.className = "fereastra";
    // [a11y_landmark] fereastra de lucru e un dialog modal: role=dialog e frontiera de landmark
    // (continutul ei nu mai declanseaza regula axe "region") + nume accesibil din titlul ferestrei.
    fer.setAttribute("role", "dialog");
    fer.setAttribute("aria-modal", "true");
    fer.setAttribute("aria-label", String(sus.titluCurent || sus.titlu || "Fereastră de lucru"));
    // Sageata apare DOAR cand exista un "inapoi" real (`_areInapoiReal`): mai multe ferestre pe stiva, un pas pe traseu sau o functie interna 'inapoi' (ex: migrare in cascada)
    const areInapoi = _areInapoiReal(sus);
    // [15.1, 713 / 681.1 / 701] bara de sus: numai firma în lucru (nume · CUI) și numele ferestrei curente, FĂRĂ traseu (nu acumulează ecranele vizitate);
    // „←” face un pas înapoi. Firma: titlul ferestrei ei din stivă („<nume> · CUI <cod>”), altfel firma în lucru a navigatorului.
    // [15.1-D, 3a] fereastra de cabinet nu poartă firma în lucru de dinainte: bara spune cabinetul. Contextul barei: firma ferestrei (titlul ei „<nume> · CUI <cod>” sau firma pusă în lucru la deschidere); altfel, la cabinet, numele
    // cabinetului cu CUI; la Panou Admin (fără firmă sau cabinet în lucru), „Panou Admin”; clientul din portal, firma lui
    const _u = sesiune.user() || {};
    const _deFirma = sus.firma ? sus.firma.nume + (sus.firma.cui ? " · CUI " + sus.firma.cui : "") : "";
    const _titluFirma = _u.rol === "client" ? (_u.nume_tenant || "") : _deFirma || (_u.rol === "superadmin" ? "Panou Admin"
      : String(_u.nume_firma || "") + (_u.nume_firma && _u.cui_firma ? " · CUI " + _u.cui_firma : ""));
    const _curent = String(sus.titluCurent || sus.titlu || "");
    const _doarFirma = _titluFirma && (_curent === _titluFirma || /· CUI /.test(_curent));
    const _fereastraMica = _latSus === "mic" || _latSus === "nota";   // fereastra mică n-are firul firmei: numai numele ei
    // [17.5-F7, AC207] entitatea (firma sau cabinetul, „<nume> · CUI <cod>”) are două zone: numele, care se poate scurta cu „…” (numele întreg în `title`),
    // și CUI-ul, întreg, niciodată scurtat (DS «Antetul ferestrei poartă entitatea»; gard: verificator_conformitate.py::reguli_f7)
    // [17.5-F10, C250] aceeași piesă și când entitatea e chiar fereastra curentă (fereastra firmei): fără învelișul `.fir-firma`, numele lung se rupea pe rânduri
    // și împingea CUI-ul sub bara de sus, în loc să se scurteze cu „…”
    const selectorFirma = Boolean(sus.firma) && poateAlegeFirma(_u.rol);
    const entitateText = `<span class="fir-firma" title="${esc(_titluFirma)}">${_entitateHtml(_titluFirma)}</span>`;
    const _entitate = selectorFirma
      ? `<button type="button" class="btn-link schimba-firma" data-schimba-firma data-context-q7="rol">${entitateText}</button>`
      : entitateText;
    const drumHtml = (_titluFirma && !_doarFirma && !_fereastraMica ? `${_entitate}<span class="fir-sep" aria-hidden="true">›</span>` : "")
      + `<span class="fir-acum" aria-current="page">${_doarFirma ? _entitate : esc(_curent)}</span>`;
    // [16.8, 759] bara de sus a ferestrei de lucru: „←” numai unde există un pas înapoi real, firma sau cabinetul, „›” fereastra curentă, căutarea și „✕” (închiderea,
    // 40 × 40, ultimul element din bară, pe orice fereastră: prima, deschisă peste alta, mare sau mică).
    fer.innerHTML = `
      <div class="fereastra-antet">
        ${_butonInapoi(sus, areInapoi)}
        <span class="fereastra-fir" title="${esc((_titluFirma && !_doarFirma && !_fereastraMica ? _titluFirma + " › " : "") + (_doarFirma ? _titluFirma : _curent))}">${drumHtml}</span>
        ${selectorFirma && _fereastraMica && !_doarFirma ? `<button type="button" class="btn-link schimba-firma" data-schimba-firma data-context-q7="rol">${_latSus === "nota" ? entitateText : esc(sus.firma.nume)}</button>` : ""}
        <span class="fereastra-spatiu"></span>
        <button class="nav-x" title="Închide" aria-label="Închide"><span aria-hidden="true">✕</span></button>
      </div>
      <div class="fereastra-corp" tabindex="0"></div>
    `;
    leagaAlegerea(fer);
    if (_u.rol === "client" && !_fereastraMica)
      puneFirmaPortal(fer.querySelector(".fereastra-fir"), _curent);
    // [lotul 13, 681 — precizarea din 26.10.2026] căutarea funcțiilor, accesibilă din fiecare fereastră de lucru: în bara ei de sus, lângă
    // traseu (antetul paginii e acoperit de ferestre). Fereastra mică (numai o confirmare) n-o are; clientul din portal n-are căutare deloc.
    if ((sus.optiuni || {}).lat !== "mic" && (sesiune.user() || {}).rol !== "client") puneCautarea(fer.querySelector(".fereastra-antet"), nav,
      { id: "cautare-fereastra", inainte: fer.querySelector(".fereastra-spatiu") });
    const bInapoi = fer.querySelector(".nav-inapoi");
    // [15.1-E2] „←” și „Renunță” (bara de jos) fac același pas înapoi
    const _pasInapoi = () => {  // traseu_automat_v1
        // [C140] ordinea: pasul intern al ecranului (o dată) -> pasul de pe traseu -> fereastra. [fir_pop_v1 10.08.2026] Acumularea de
        // ferestre / pași venea din ecrane care-și declarau ca pas intern ecranul ferestrei de dedesubt; rădăcina unei ferestre sau a unui
        // pas nu-și declară pas intern (DS cap.3) — garda `core/test_lot12_inapoi_sageata.py` o face imposibilă.
        if (typeof sus.inapoi === "function") { const f = sus.inapoi; sus.inapoi = null; f(); _arataSageata(); return; }
        // [17.5-F11, AC237] pașii puși singuri la prima desenare (`auto`) se sar: întoarcerea merge la ultimul pas văzut sau, fără el, în fereastra de dedesubt
        if (sus.pasi && sus.pasi.length) { const i = _pasVazut(sus); if (i >= 0) { _laPas(sus, i); randeazaFerestre(); return; } }
        nav.inapoi();
    };
    if (bInapoi) bInapoi.addEventListener("click", _pasInapoi);
    // [445] fereastra deschisă dintr-un refuz: X o închide pe ea și întoarce la formularul de plecare (păstrat), nu aruncă tot drumul
    const _bX = fer.querySelector(".nav-x");
    if (_bX) _bX.addEventListener("click", () => (_escPas(sus) ? _inchideActiva() : sus.intoarcere && stiva.length > 1 ? nav.inapoi() : nav.acasa()));
    overlay.appendChild(fer);
    radacina.appendChild(overlay);
    fer.classList.toggle("fer-larg", (sus.optiuni || {}).lat === "larg");
    // [08.10.2026, decizia Costin W5] fereastra cu tabele se lățește cât îi cere conținutul, până la marginea ecranului (DS cap.9)
    fer.classList.toggle("fer-tabel", (sus.optiuni || {}).lat === "tabel");
    // [lotul 13, deficiența 673 — clasa, DS cap.2a „Acțiunile din ferestre”; comanda 13.1, verbatim: „Se extinde la orice acțiune din orice
    // fereastră: deschide o fereastră nouă, centrată; fereastra de lucru (formular, detalii) ocupă ecranul ca fereastra cu tabel, fără
    // derulare; fereastra mică rămâne doar pentru confirmări”] fereastra deschisă PESTE alta (o acțiune dintr-o fereastră) e fereastră de
    // lucru cât ecranul (`fer-lucru`), oricine ar fi ecranul și oricât de lată ar fi cerut-o (`larg`); `{ lat: "lucru" }` o cere și pe prima
    // fereastră, `{ lat: "mic" }` o ține mică (numai o confirmare). Deficiența 509 („ferestrele care își pierd alinierea … se redimensionează
    // să folosească ecranul”, ex. Marjă agenții de turism) e aceeași regulă: fereastra deschisă din fereastra firmei nu mai e de 680 px.
    const _lat = (sus.optiuni || {}).lat;
    fer.classList.toggle("fer-lucru", _lat === "lucru" || (_lat !== "mic" && _lat !== "tabel" && _lat !== "nota"));   // [15.1-D4] orice fereastră de lucru, de la orice nivel (cabinet, Panou Admin, firmă), ia ecranul; numai confirmarea, nota și tabelul pe tot ecranul au regula lor
    fer.classList.toggle("fer-nota", _lat === "nota");
    fer.classList.toggle("fer-mic", _lat === "mic");   // [15.1, 673.1] nota deschisă dintr-o listă sau dintr-un document: fereastra ei, centrată, de 720 px
    if (pastrat) {   // [pct.1b] revenire la o fereastră în care omul lucra: elementul ei, nu o redesenare
      fer.querySelector(".fereastra-corp").replaceWith(pastrat.corp);
      if (pastrat.clase) fer.className = pastrat.clase;
      pastrat.corp.dispatchEvent(new CustomEvent("nav:revenire"));
    } else {
      (sus.curent || sus.randator)(fer.querySelector(".fereastra-corp"), nav);  // traseu_automat_v1
    }
    if (sus.scrollY) { const _cp = fer.querySelector(".fereastra-corp"); (_cp.querySelector(".zona-derulare") || _cp).scrollTop = sus.scrollY; } /* scroll_memorat_v1 */
    /* stelute_rosii_v2: orice * din etichete devine rosu, oricand apare */
    const _corp = fer.querySelector(".fereastra-corp");
    _marcheazaModificari(_corp);
    // [15.1-E2, pct.3] bara de jos a ferestrei de lucru (72 px, acțiunea principală L + „Renunță” M): o singură piesă, aici, pe orice fereastră de
    // lucru; „Renunță” face ce face „←” (pasul intern, pasul de pe traseu, fereastra). Confirmarea și nota (fereastra mică) n-o au.
    if ((fer.classList.contains("fer-lucru") || fer.classList.contains("fer-tabel")) && !_corp.__baraJos)
      _corp.__baraJos = baraDeJos(fer, _corp, { renunta: () => _pasInapoi() });
    if (pastrat && _corp.__steaza) return;   // observatorul elementului păstrat merge deja
    const _steaza = () => { /* titlu_firma_v2 + titlu_global_v1 */
      // [deficiența 331, 18.10.2026] titlul pus aici cât ecranul se încarcă iese când ecranul își scrie titlul lui (mai adânc, într-un
      // panou — „Conectare SPV” apărea de două ori); clasa: orice ecran care se încarcă într-un copil și își pune singur titlul
      const pus = _corp.querySelector(":scope > h2[data-titlu-pus]");
      if (pus && _corp.querySelectorAll("h2").length > 1) pus.remove();
      // [17.5-F8 pct. 12 e, AC236] fereastra de citit care își poartă numele numai în antet (`data-fara-titlu`: cardurile prezentării) nu primește și titlul în corp
      if (!_corp.querySelector("h2, [data-fara-titlu]") && (sus.titluCurent || sus.titlu) && [..._corp.children].some((x) => !x.matches(".fereastra-jos"))) {
        const h = document.createElement("h2");
        h.dataset.titluPus = "navigator";
        h.className = "pf-titlu";
        h.textContent = sus.titluCurent || sus.titlu;  // titlul pasului curent, nu al ferestrei (ferestra poarta entitatea - DS cap.1)
        _corp.prepend(h);
      }
      _semnAjutorFereastra(_corp);   // [17.5-Z21, AC947]
      {  // cap9_titlu_v11: titlul ecranului = DOAR titlul; entitatea traieste in bara mare de sus, nu se dubleaza aici
      }
      _corp.querySelectorAll("label, .camp-eticheta").forEach((l) => {
      l.childNodes.forEach((n) => {
        if (n.nodeType === 3 && n.textContent.includes("*")) {
          const span = document.createElement("span");
          span.innerHTML = n.textContent.replace(/\*/g, '<b style="color:#e11d1d">*</b>');
          n.replaceWith(span);
        }
      });
    }); };
    _steaza();
    _corp.__steaza = true;
    // [deficiența 285, comanda Costin 16.10.2026, verbatim în DECIZII] „nicio fereastră nu are derulare; acțiunea principală și mesajele
    // de refuz/eroare se văd mereu (… detaliul facturii, derulare orizontală)”. Fereastra al cărei conținut e mai lat decât ea se
    // lățește singură (`fer-tabel`, decizia W5, DS cap.9): nu mai depinde de ecranul care ar fi trebuit s-o ceară. Se verifică la
    // fiecare schimbare a conținutului și la redimensionare.
    // [lotul 10, deficiențele 421 și 424, comanda Costin 10.1 pct.5, verbatim în DECIZII] „Regula: ferestrele cu tabele se deschid
    // aproape pe tot ecranul (cum e deja Balanța de verificare); rezumatul stă fix sus și acțiunea principală fix jos; se derulează doar
    // tabelul din mijloc, niciodată lateral.” Orice fereastră care CONȚINE un tabel (`<table>` sau lista-tabel declarată
    // `.mig-sold-tabel`) devine fereastră cu tabel (`fer-tabel`, DS cap.9 v2.96), oricine ar fi ecranul. Clasa nu se mai scoate cât
    // fereastra e deschisă: „Se încarcă…” dintre două luni ar strânge-o și ar lăți-o la loc la fiecare lună. Tabelul care nici așa nu
    // încape (corpul nu derulează lateral) se strânge în trepte, cât e nevoie (`fer-strans`, apoi `fer-rupt`: litera și celula mai mici,
    // apoi textul rupt oriunde — stil.css „FEREASTRA CU TABEL”); fiecare treaptă se măsoară imediat, fără să aștepte altă schimbare.
    // Cutia previzualizării (`.mig-prev-cutie`, 349) nu mai derulează ea însăși, deci depășirea ei se vede în corp.
    // Fereastra se ia din corp, nu din închidere: la revenirea într-o fereastră păstrată (pct.1b) corpul stă într-o fereastră nouă.
    const _prealata = () => _corp.scrollWidth > _corp.clientWidth + 1;
    const _cuTabel = () => !!_corp.querySelector("table, .mig-sold-tabel");
    // [lotul 14, 687 — clasă, toate ferestrele de lucru] Comanda Costin 14.1, verbatim: „fiecare fereastră de lucru încape pe un singur ecran,
    // fără derulare […]. Excepție: tabelele lungi (registre, balanțe) — se derulează doar tabelul, titlul, filtrele și acțiunile rămân fixe.”
    // Tabelul cel mai înalt al ferestrei de lucru (`table` sau lista-tabel `.mig-sold-tabel`, de nivel întâi, vizibil) își primește o zonă proprie
    // de derulare (`.zona-derulare`: un div în jurul lui, dacă nu are deja una), iar strămoșii lui până la corp devin coloane (`.lant-zona`) și
    // corpul `.cu-zona` (stil.css „FIECARE FEREASTRĂ DE LUCRU ÎNCAPE PE UN ECRAN”): titlul, filtrele, cardurile și acțiunile din afara tabelului au
    // înălțimea lor, iar zona ia restul și derulează ea. Idempotent: rulează la fiecare schimbare a conținutului fără să mai schimbe nimic.
    const _zonaDerulare = () => {
      const f = _corp.closest(".fereastra") || fer;
      if (f.classList.contains("fer-mic")) return;
      const lucru = f.classList.contains("fer-tabel") || f.classList.contains("fer-lucru");
      if (_corp.hasAttribute("data-zona-eliberata")) return;   // [17.5-K] zona eliberată: corpul derulează, zona nu se pune la loc cât corpul poartă marca
      // o fereastră care nu e „de lucru” (prima fereastră, lățime implicită) primește zona numai când corpul ei chiar derulează
      if (!lucru && !_corp.querySelector(".zona-derulare") && _corp.scrollHeight <= _corp.clientHeight + 1) return;
      // zona o poate declara ecranul însuși (`data-zona-derulare`: o listă care nu e tabel — „Ce oprește închiderea”)
      const marcata = [..._corp.querySelectorAll("[data-zona-derulare]")].find((x) => x.offsetParent !== null);
      if (marcata) {
        if (!marcata.classList.contains("zona-derulare")) marcata.classList.add("zona-derulare");
        _marcheazaLantul(marcata);
        return;
      }
      // altfel: tabelul sau lista cea mai înaltă (un container cu cel puțin 8 copii de același fel, ex. `.pf-lista`, `.mig-lista`)
      const nivel1 = (e) => !e.parentElement.closest("table") && !e.closest("template, details, .rezumat-fix, .bara-fixa, .fereastra-jos") && e.offsetParent !== null;
      const inalt = (e) => (e.closest(".zona-derulare") ? e.closest(".zona-derulare").scrollHeight : e.offsetHeight);
      const candidate = [..._corp.querySelectorAll("table, .mig-sold-tabel")].filter(nivel1);
      for (const e of [_corp, ..._corp.querySelectorAll("div, ul, ol, tbody")]) {
        if (e.tagName === "TBODY" || (e !== _corp && !nivel1(e)) || e.children.length < 8) continue;
        const semn = {};
        for (const k of e.children) { const s = k.tagName + "." + String(k.className || "").split(" ")[0]; semn[s] = (semn[s] || 0) + 1; }
        const [s, n] = Object.entries(semn).sort((a, b) => b[1] - a[1])[0];
        if (/optiune|card/.test(s) || e.closest("[data-fara-zona]")) continue;
        if (e !== _corp && e.querySelector("input:not([type=hidden]), select, textarea")) continue;   // o listă cu câmpuri (bife, formular) nu e „date de derulat”   // grilele de meniu și containerele marcate `data-fara-zona` (grila câmpurilor unui formular) nu sunt date de derulat   // grilele de meniu (butoane-card ale ferestrei firmei) nu sunt date de derulat
        if (n >= 8 && (e.offsetHeight >= 200 || e.classList.contains("zona-derulare"))) candidate.push(e === _corp ? { corp: true, semn: s } : e);
      }
      if (!candidate.length) { if (lucru) _corp.classList.remove("cu-zona"); return; }
      const cuInaltime = candidate.filter((x) => !x.corp);
      let tinta = cuInaltime.length ? cuInaltime.reduce((a, b) => (inalt(b) > inalt(a) ? b : a)) : null;
      const doarCorp = candidate.find((x) => x.corp);
      let zona = tinta && tinta.closest(".zona-derulare");
      if (tinta && (!zona || !_corp.contains(zona))) {
        if (tinta.offsetHeight < 120) { if (lucru) _corp.classList.remove("cu-zona"); return; }   // un tabel scurt nu cere zonă proprie
        // o listă (nu tabel) devine ea însăși zona; un tabel primește un div în jurul lui
        if (tinta.tagName === "TABLE" || tinta.matches(".mig-sold-tabel")) {
          zona = document.createElement("div");
          zona.className = "zona-derulare";
          tinta.before(zona);
          mutaPastrandFocusul(zona, tinta);
        } else { zona = tinta; zona.classList.add("zona-derulare"); }
      } else if (!tinta && doarCorp) {
        // copiii corpului însuși sunt lista (ex. firmele supervizorului): șirul lor se pune într-un div
        const sir = [..._corp.children].filter((k) => k.tagName + "." + String(k.className || "").split(" ")[0] === doarCorp.semn);
        if (sir.length < 8) return;
        zona = _corp.querySelector(":scope > .zona-derulare");
        if (!zona) { zona = document.createElement("div"); zona.className = "zona-derulare"; sir[0].before(zona); }
        sir.forEach((k) => { if (k.parentElement !== zona) mutaPastrandFocusul(zona, k); });
      }
      if (!zona) return;
      _marcheazaLantul(zona);
      // rândul evidențiat de ecran (`val-evidentiat`: deschis din notificare / din factură) a fost adus în vedere ÎNAINTE ca zona să existe; zona
      // nouă începe sus, deci rândul se aduce din nou în vedere, o singură dată per zonă
      if (!zona.__evidentiat) { zona.__evidentiat = true; const ev = zona.querySelector(".val-evidentiat"); if (ev) ev.scrollIntoView({ block: "center" }); }
    };
    // lanțul de strămoși ai zonei devine coloană (`.lant-zona`) și nu se strânge sub ce are în afara zonei plus înălțimea minimă a zonei: altfel
    // conținutul din jurul ei s-ar suprapune, în loc să deruleze corpul
    const _marcheazaLantul = (zona) => {
      let nevoie = parseFloat(getComputedStyle(zona).minHeight) || 88, copil = zona;   // [15.1-E3, 12] zona are cel puțin două rânduri (88 px); 120 lăsa „Mișcări, fișe de magazie” cu derularea paginii la 1366 × 768; [17.5-B] sau pragul pus de `_noteInZona`
      for (let p = zona.parentElement; p && p !== _corp; p = p.parentElement) {
        if (!p.classList.contains("lant-zona")) p.classList.add("lant-zona");   // [AC1016] clasa pusă deja nu se rescrie (ar anunța o schimbare)
        for (const k of p.children) if (k !== copil && k.offsetParent !== null) nevoie += k.getBoundingClientRect().height;
        p.style.minHeight = Math.ceil(nevoie) + "px";
        copil = p;
      }
      if (!_corp.classList.contains("cu-zona")) _corp.classList.add("cu-zona");
    };
    // [17.5-B, 814 / 815 / 793 — clasă, toate ferestrele cu zonă de derulare, DS cap.9 v2.111] Zona de derulare nu rămâne sub prag (40% din corp sub 700 px, 50% peste;
    // la 17.5-B peste 700 px pragul doar declanșează mutarea): ce stă în afara ei și nu e acțiune se mută în zonă, în ordinea asta — (1) notele (`p.ecran-nota`, `.tn-explicatii`),
    // (2) secțiunile vecine zonei pe lanțul ei (subtitluri, grile, „puse deoparte”), cele mai apropiate întâi, (3) carduri-rezumat și casete de informare din rezumatul lipit sus, (4) căutarea și filtrul rezumatului, (5) rândurile de total marcate `data-secundar` (contoare, nu sume) din bara fixă —
    // câte una, până zona atinge pragul. Elementele își păstrează ordinea și id-urile (ecranul le găsește tot prin `querySelector`); un element mutat rămâne în zonă
    // (nu se pune la loc: fereastra se deschide din nou la fiecare drum). Zona scurtă, fără ce muta, primește pragul ca minim (`--zona-min`) numai dacă încape fără ca
    // fereastra să deruleze.
    const _noteInZona = () => {
      const zona = _corp.querySelector(".zona-derulare");
      if (!zona || !zona.offsetParent || !_corp.classList.contains("cu-zona")) return;
      const deruleaza = () => _corp.scrollHeight > _corp.clientHeight + 2;
      if (zona.style.getPropertyValue("--zona-min") && deruleaza()) { zona.style.removeProperty("--zona-min"); _marcheazaLantul(zona); }   // minimul pus mai devreme nu mai încape (conținutul de jos a crescut între timp)
      const prag = (window.innerWidth <= 700 ? 0.4 : 0.5) * _corp.clientHeight;
      if (!(prag > 0) || zona.clientHeight >= prag - 0.5) return;
      const taiata = () => zona.scrollHeight > zona.clientHeight + 2;
      // un element se mută numai dacă are conținut la vedere acum și nu e zonă de mesaj / rezultat (ele se umplu după o acțiune și trebuie să rămână lângă butonul lor)
      const vazut = (e) => (e.offsetParent !== null || e.getClientRects().length > 0) && e.offsetHeight >= 16 && !e.matches('[aria-live], [role="status"], [role="alert"], [id$="-mesaj"], [id$="-msg"], [id$="-rez"]');
      const SARIT = ".rezumat-fix, .bara-fixa, .fereastra-jos, .zona-derulare, h2, [class*='ds-tabel']";   // piesele tabelului DS (subsolul cu totalul, cutia) rămân lipite de tabel
      const dinZona = (e) => zona.contains(e) || e.contains(zona);
      const urmatorul = () => {
        const note = [..._corp.querySelectorAll("p.ecran-nota, .tn-explicatii")].filter((e) => !dinZona(e) && !e.closest(".rezumat-fix, .bara-fixa, .fereastra-jos") && vazut(e));
        if (note.length) return { e: note[0], dupa: !!(zona.compareDocumentPosition(note[0]) & Node.DOCUMENT_POSITION_FOLLOWING) };
        const vecini = [];
        for (let copil = zona, p = zona.parentElement; copil !== _corp && p; copil = p, p = p.parentElement) {
          const frati = [...p.children], i = frati.indexOf(copil);
          for (let j = i - 1; j >= 0; j--) vecini.push({ e: frati[j], dupa: false });
          for (let j = i + 1; j < frati.length; j++) vecini.push({ e: frati[j], dupa: true });
        }
        // [17.5-L2, AC755 — clasă] cardurile-opțiune ale unui meniu (`.firme-optiune`: «Destinatari», «Mesaj», «Anunțuri trimise») sunt acțiuni, nu note:
        // grila lor rămâne deasupra și în afara listei, oricâte rânduri ar avea lista (DS cap.9)
        const CARD_ACTIUNE = ".firme-meniu, .firme-optiune, .cab-card";
        const v = vecini.find((x) => !x.e.matches(SARIT) && vazut(x.e) && !x.e.closest("[data-fara-zona]") && !x.e.querySelector("input, select, textarea, form, [data-fara-zona]")
          && !x.e.matches(CARD_ACTIUNE) && !x.e.querySelector(CARD_ACTIUNE));   // câmpurile de formular și cardurile-acțiune rămân în afara zonei
        if (v) return v;
        const rez = _corp.querySelector(".rezumat-fix");
        const sus = rez ? [...rez.children].reverse().find((e) => vazut(e) && (e.matches(".sir-carduri, .cf-sumar") || (e.matches(".ds-rezumat") && !e.querySelector("input, select, button:not(.ds-rezumat-plie)")))) : null;
        if (sus) return { e: sus, dupa: false };
        const caut = rez ? [...rez.querySelectorAll(".tn-cautare")].reverse().find(vazut) : null;   // (4) la urmă, căutarea și filtrul rezumatului (două rânduri de 44 px sub 700 px)
        const sec = [..._corp.querySelectorAll(".bara-fixa .fd-tot-rand[data-secundar]")].reverse().find(vazut);   // (5) totalurile secundare ale barei fixe (contoare: ele nu sunt sume) — vezi `data-secundar`
        if (sec) return { e: sec, dupa: false };
        return caut ? { e: caut.parentElement.tagName === "SPAN" && caut.parentElement.children.length === 1 ? caut.parentElement : caut, dupa: false } : null;
      };
      let urm, mutat = false;
      while (taiata() && zona.clientHeight < prag - 0.5 && (urm = urmatorul())) {
        mutat = true;
        urm.e.setAttribute("data-in-zona", "");   // marcă: ce a mutat `_noteInZona` (diagnostic; stilul nu se sprijină pe ea)
        if (!urm.e.__acasa) urm.e.__acasa = { parinte: urm.e.parentElement, urmator: urm.e.nextSibling, precedent: urm.e.previousSibling };   // [17.5-Q10, F011/F012] locul de unde a plecat (vezi `_readuAcasa`)
        if (urm.dupa) zona.append(urm.e); else zona.prepend(urm.e);
        _marcheazaLantul(zona);
      }
      // [17.5-Q10, F046 / F054 / F118 — clasă] ce a mutat cadrul în capul zonei (căutarea, totalurile, explicațiile) nu împinge primul rând al listei sub
      // marginea ei: la deschidere zona pornește cu primul rând în vedere (sub capul lipit al tabelului); ce e deasupra lui se vede derulând zona în sus
      if (mutat && !zona.__primulRand) {
        zona.__primulRand = true;
        const rand = [...zona.querySelectorAll("tbody tr, .pf-frand, li")].find((r) => r.offsetParent !== null && !r.closest("[data-in-zona]"));
        if (rand) {
          const rz = zona.getBoundingClientRect(), rr = rand.getBoundingClientRect();
          if (rr.bottom > rz.bottom - 1) {
            const cap = rand.closest("table") && rand.closest("table").querySelector("thead");
            zona.scrollTop += rr.top - rz.top - (cap ? cap.getBoundingClientRect().height : 0);
          }
        }
      }
      if (zona.clientHeight < prag - 0.5) {   // nu mai e nimic de mutat (sau zona nu e tăiată): pragul devine minim doar dacă încape fără să deruleze fereastra
        zona.style.setProperty("--zona-min", Math.ceil(prag) + "px");
        _marcheazaLantul(zona);
        if (deruleaza()) { zona.style.removeProperty("--zona-min"); _marcheazaLantul(zona); }
      }
      // [17.5-K, AC082, DS cap.9] fereastra marcată `data-zona-eliberabila` (ecranul o pune numai când zona ei nu are loc): zona încă sub 40% din corp și tăiată
      // renunță la derularea proprie, iar corpul derulează (un singur loc de derulare, ca la Facturi); decizia se ia o singură dată, până la închiderea ferestrei
      // [17.5-Q10, F031 / F034 / F070 / F089 — clasă, DS cap.9: o singură derulare] zona strânsă sub 40% din corp, într-un corp care derulează și el,
      // ar fi a doua derulare concurentă (corpul 533 în 502 și lista de 88 px): zona se eliberează la fel, iar corpul rămâne singurul care derulează
      const douaDerulari = deruleaza() && !_corp.querySelector(".zona-derulare .zona-derulare");
      // [17.5-Q12, F034 Aspect] și lângă bara lipită care a ajuns să curgă în corp (`.bara-fixa-libera`, caseta de blocaj): zona strânsă rămânea o fâșie
      // (D394 pasul 2 la 1366×768: 137–172 px), iar corpul nu derula; eliberată, conținutul, avertismentele și caseta se citesc într-o singură derulare
      const langaBaraLibera = !!_corp.querySelector(".bara-fixa.bara-fixa-libera");
      if ((_corp.hasAttribute("data-zona-eliberabila") || douaDerulari || langaBaraLibera) && zona.clientHeight < 0.4 * _corp.clientHeight && taiata()) {
        zona.classList.remove("zona-derulare");
        zona.removeAttribute("tabindex");
        zona.style.removeProperty("--zona-min");
        for (let p = zona.parentElement; p && p !== _corp; p = p.parentElement) { p.classList.remove("lant-zona"); p.style.minHeight = ""; }
        _corp.classList.remove("cu-zona");
        _corp.setAttribute("data-zona-eliberata", "");
      }
    };
    const _lateste = () => {
      const f = _corp.closest(".fereastra") || fer;
      if (!f.classList.contains("fer-tabel") && (_cuTabel() || _prealata())) f.classList.add("fer-tabel");
      if (f.classList.contains("fer-tabel")) for (const treapta of ["fer-strans", "fer-rupt"]) { if (!_prealata()) break; f.classList.add(treapta); }
      const rez = _corp.querySelector(".rezumat-fix");   // antetul tabelului se lipește sub rezumatul lipit sus
      _corp.style.setProperty("--rezumat-h", (rez ? rez.offsetHeight : 0) + "px");
      // [lotul 11, decizia Costin 10.3: „Totalurile … fix”] rândul de total (`tfoot`) se lipește jos, deasupra barei de acțiune (DS cap.9 v2.100)
      const bara = [..._corp.querySelectorAll(".bara-fixa")].pop();
      // [17.5-Q10, F031 / F034 / F078] bara lipită jos mai înaltă de 30% din corp (caseta de blocaj, rezumatul refuzului) curge în corp, fără derulare
      // proprie (`.bara-fixa-libera`, stil.css): un singur loc de derulare; redevine lipită când scade sub 25%
      if (bara && _corp.clientHeight > 0) {
        const h = bara.offsetHeight, libera = bara.classList.contains("bara-fixa-libera");
        if (!libera && h > 0.3 * _corp.clientHeight) bara.classList.add("bara-fixa-libera");
        else if (libera && bara.scrollHeight < 0.25 * _corp.clientHeight) bara.classList.remove("bara-fixa-libera");
      }
      if (bara) _corp.style.setProperty("--bara-h", bara.classList.contains("bara-fixa-libera") ? "0px" : bara.offsetHeight + "px"); else _corp.style.removeProperty("--bara-h");
      _zonaDerulare();   // [lotul 14, 687]
      _noteInZona();   // [17.5-B]
      _corp.querySelectorAll(".zona-derulare").forEach((z) => { if (!z.hasAttribute("tabindex")) z.tabIndex = 0; });   // o zonă care derulează se poate parcurge de la tastatură (a11y)
    };
    _lateste();
    // [lotul 12, comanda Costin 12.2 pct.9, deficiența 617 — clasa „după o acțiune pe rând fereastra sare sus”, DS cap.9 v2.102] Un ecran
    // care se redesenează după o acțiune pe un rând trece prin „Se încarcă…”: conținutul scade la un rând, derularea cade la 0 și, când
    // lista revine, omul e sus, nu la rândul pe care a lucrat (56 de redesenări de felul ăsta, în 9 ecrane). Navigatorul ține minte
    // derularea din clipa clicului într-un rând (celula unui tabel, detaliul unui rând, rândul-card `.pf-frand` / `.val-card`, un rând de
    // listă) și, dacă în cel mult 10 s ecranul trece prin „Se încarcă…”, o pune la loc când conținutul revine. Clicurile din rezumatul de
    // sus (luna ←/→, filtrele) nu intră: acolo vine altă listă. Gard: `core/test_lot12_ui2_derulare.py`.
    let _clicPeRand = null, _susDeRefacut = null;
    // [lotul 14, 687] derularea o ține zona tabelului (`.zona-derulare`), nu corpul: se ține minte și se pune la loc pe cea care derulează
    const _derulant = () => _corp.querySelector(".zona-derulare") || _corp;
    _corp.addEventListener("click", (e) => {
      if (e.target.closest("td, .tn-detaliu, .pf-frand, .val-card, .mig-sold-rand, li") && !e.target.closest(".rezumat-fix"))
        _clicPeRand = { la: Date.now(), sus: _derulant().scrollTop };
    }, true);
    const _seIncarca = () => { const k = [..._corp.children].filter((x) => !x.matches("h2[data-titlu-pus], .fereastra-jos"));
      return k.length === 1 && k[0].matches("p.ecran-nota"); };
    let _zonaCurenta = null;
    const _derulare = () => {
      if (_seIncarca()) {
        if (_susDeRefacut == null && _clicPeRand && _clicPeRand.sus > 0 && Date.now() - _clicPeRand.la < 10000) _susDeRefacut = _clicPeRand.sus;
        _clicPeRand = null;
        return;
      }
      // [lotul 14, 687] redesenarea pe loc (fără „Se încarcă…”) înlocuiește și zona de derulare: dacă vine după un clic într-un rând (nu în rezumat),
      // derularea zonei vechi se pune pe cea nouă — aceeași regulă ca pentru derularea corpului; fără clic (luna schimbată, altă listă) lista începe sus
      const z = _corp.querySelector(".zona-derulare");
      if (z && z !== _zonaCurenta) {
        if (_zonaCurenta && _susDeRefacut == null && _clicPeRand && _clicPeRand.sus > 0 && Date.now() - _clicPeRand.la < 10000) _susDeRefacut = _clicPeRand.sus;
        _zonaCurenta = z;
        _clicPeRand = null;
      }
      if (_susDeRefacut != null) {
        const v = _susDeRefacut; _susDeRefacut = null; _derulant().scrollTop = v;
        // [15.1-E5] cadrul (tabelul DS, grupurile) mai rearanjează conținutul în cadrul următor: dacă derularea a căzut între timp la 0, se pune iar la loc
        requestAnimationFrame(() => requestAnimationFrame(() => { const d = _derulant(); if (v > 0 && d.scrollTop === 0 && d.scrollHeight > v) d.scrollTop = v; }));
      }
    };
    // [17.5-F11, AC237 / AC239, DS v2.138 (1)] fereastra la care se revine („←” din fereastra deschisă peste ea, redesenarea după firma pusă în lucru) își
    // regăsește derularea: zona tabelului se face abia în `_lateste`, după desenare (punerea de mai sus cădea pe corp), deci derularea ținută se pune pe zonă
    // pe același drum ca derularea de după un clic pe rând (acum sau, la ecranul care se încarcă, când conținutul sosește)
    if (!pastrat && sus.scrollY > 0) { _susDeRefacut = sus.scrollY; _derulare(); }
    // [17.5-Q10, F011/F012 — clasă: orice ecran care își rescrie lista] un element mutat de `_noteInZona` în zona de derulare (cardurile, căutarea, notele) dispărea
    // când ecranul își rescria lista (innerHTML pe containerul zonei): la a doua redesenare ecranul nu-și mai găsea căutarea și arăta „Nu s-au putut încărca liniile.”.
    // Elementul scos astfel din pagină se pune la loc acolo de unde l-a luat cadrul (dacă locul lui e încă în fereastră), cu tot cu conținut și ascultători; apoi
    // `_lateste` îl mută din nou în zona nouă dacă e cazul. Un element scos odată cu locul lui (ecranul rescrie tot corpul) nu se readuce.
    const _readuAcasa = (inregistrari) => {
      for (const r of inregistrari) for (const n of r.removedNodes) {
        if (n.nodeType !== 1) continue;
        const mutate = n.matches("[data-in-zona]") ? [n] : [...n.querySelectorAll("[data-in-zona]")];
        for (const e of mutate) {
          const a = e.__acasa;
          if (e.isConnected || !a || !a.parinte || !a.parinte.isConnected || !_corp.contains(a.parinte)) continue;
          // [17.5-Z14, C470] vecinul de după el a ieșit și el din pagină fără să fi fost mutat în zonă: ecranul și-a redesenat locul (ex. `corp.innerHTML`
          // la «Salvează fișa auditorului»), deci elementul e conținut vechi — readus, ar dubla controlul redesenat (două `#au-adauga-cerere`)
          const plecat = (x) => x && !x.isConnected && !x.__acasa;
          if (a.urmator ? plecat(a.urmator) : plecat(a.precedent)) continue;
          e.removeAttribute("data-in-zona");
          if (a.urmator && a.urmator.parentElement === a.parinte) a.parinte.insertBefore(e, a.urmator); else a.parinte.appendChild(e);
        }
      }
    };
    new MutationObserver((inregistrari) => { _readuAcasa(inregistrari); _steaza(); _lateste(); _derulare(); }).observe(_corp, { childList: true, subtree: true, attributes: true, attributeFilter: ["hidden"] });   // [lotul 14] zona întâi, apoi derularea ei; și fila care se arată / se ascunde (`hidden`)
    if (window.ResizeObserver) new ResizeObserver(_lateste).observe(_corp);
  }

  // [15.1-E3, 725.3] F5 / Ctrl+R readuce ORICE fereastră, cu datele ei: fiecare fereastră își ține „pasul” (butonul de navigare pe care a apăsat omul ca s-o deschidă:
  // card, filă, buton fără scriere — numai asemenea butoane, ca redeschiderea să nu repete o acțiune); drumul ferestrei de sus = pașii ferestrelor din stivă. O
  // fereastră deschisă altfel (fără pas cunoscut) nu se poate readuce: F5 duce la ecranul cabinetului, ca până acum.
  const _NAVIGARE = ".cab-card, .firme-optiune, .rap-tab, [data-fara-actiune]";
  const _selectorPas = (b) => {
    if (b.id) return `[id="${CSS.escape(b.id)}"]`;   // selectorul butonului (nu un text afișat omului)
    const cheie = b.matches(".cab-card") ? b.querySelector("[data-cheie]") : null;
    if (cheie) return `button.cab-card:has([data-cheie='${String(cheie.dataset.cheie).replace(/[^\w-]/g, "")}'])`;
    if (b.dataset && b.dataset.op) return `button[data-op="${String(b.dataset.op).replace(/[^\w-]/g, "")}"]`;
    return null;
  };
  let _pasApasat = null;
  document.addEventListener("click", (e) => {
    const b = e.target instanceof Element ? e.target.closest("button, a, [role='tab']") : null;
    _pasApasat = b && b.matches(_NAVIGARE) ? { sel: _selectorPas(b), t: Date.now() } : null;
    // [17.5-F11, AC237] un clic în fereastra de sus (al omului sau al unui drum care imită omul: căutarea, readucerea după F5) o face văzută: un pas pus de aici înainte nu e automat
    if (stiva.length) stiva[stiva.length - 1].neatins = false;
  }, true);
  const _memoreazaDrum = () => {
    if (!stiva.length) return;
    // ferestrele de DUPĂ fereastra firmei (cea cu „· CUI”): drumul până la firmă îl refac restaurarea însăși (Firme › firma, după nume); fără fereastră de firmă (ecrane de cabinet) drumul e toată stiva
    const iFirma = stiva.map((s) => / \u00b7 CUI /.test(String(s.titlu))).lastIndexOf(true);
    const intrari = iFirma >= 0 ? stiva.slice(iFirma + 1) : stiva.slice();
    if (!intrari.length || intrari.some((s) => !s.pasRestaurare)) { uitaFereastra(); return; }
    memoreazaFereastra({ nume: iFirma >= 0 ? (firmaInLucru || "") : "", drum: intrari.map((s) => s.pasRestaurare), campuri: {} });
  };
  const _laCamp = (e) => { if (!e.isTrusted) return; const f = document.querySelector(".fereastra:last-of-type"); if (f && e.target instanceof Element && f.contains(e.target)) memoreazaCampul(e.target); };
  document.addEventListener("input", _laCamp, true);
  document.addEventListener("change", _laCamp, true);

  const nav = {
    deschide(titlu, randator, optiuni) {
      const firmaCeruta = _firmaFereastra;   // [17.5-F11] firma dată de `deschideLaFirma` (o singură deschidere)
      _firmaFereastra = null;
      // [256] de pe pagina principală, cu o versiune nouă deja știută și fără formular început: întâi versiunea nouă (reîncărcare)
      if (!stiva.length && _versiune.reincarcaInLocDeDeschidere()) return;
      const c = document.querySelector(".fereastra-corp");
      const dinRefuz = _dinRefuz && Date.now() - _dinRefuz < 1000;   // [445] cerută de `butonSpreEcran` chiar înainte
      _dinRefuz = 0;
      let intoarcere = null;
      if (c && stiva.length) {
        const jos = stiva[stiva.length - 1];
        jos.scrollY = (c.querySelector(".zona-derulare") || c).scrollTop; /* scroll_memorat_v1; [lotul 14] zona, când tabelul derulează în ea */
        const p = _dePastrat(dinRefuz);   // [pct.1b] fereastra de dedesubt își păstrează ce s-a tastat în ea; [445] din refuz: oricum
        if (p) jos.pastrat = Object.assign(p, { pentru: jos.curent || jos.randator });
        // [17.5-F5, AC202 / D6] o fereastră auxiliară (ajutorul «?») cere `intoarcere`: „✕” o închide numai pe ea și revine în fereastra din care s-a deschis
        if (dinRefuz || (optiuni && optiuni.intoarcere)) intoarcere = { titlu: String(jos.titluCurent || jos.titlu || "") };
      }
      const parinte = stiva.length ? stiva[stiva.length - 1] : null;   // [717, 14.3] luna ferestrei din care se deschide aceasta (dacă își știe luna; o fereastră fără lună, ca fereastra firmei, o lasă să treacă mai departe)
      // [15.1-E2] firma ferestrei (bara de sus): cea pusă în lucru chiar înainte de deschidere, altfel a ferestrei din care se deschide aceasta;
      // fereastra de cabinet (deschisă fără firmă) n-o are și bara spune cabinetul, nu ultima firmă lucrată
      // [17.5-F11, AC240] sau firma cerută explicit (`deschideLaFirma`), și când era deja în lucru
      const firma = optiuni?.nivel === "cabinet" ? null : firmaCeruta || (_firmaNoua && firmaInLucru ? { nume: firmaInLucru, cui: firmaInLucruCui, id: firmaInLucruId } : (parinte && parinte.firma) || null);
      _firmaNoua = false;
      const pasRestaurare = _pasApasat && Date.now() - _pasApasat.t < 3000 ? _pasApasat.sel : null;
      _pasApasat = null;
      const _act = _declansatorCerut || document.activeElement;   // [17.5-K1, AC512] declanșatorul ferestrei: focusul revine la el la închiderea ei
      _declansatorCerut = null;
      const declansator = _act && _act !== document.body && _act.closest ? { el: _act, sel: _act.id ? "#" + CSS.escape(_act.id) : _act.dataset && _act.dataset.cheie ? `[data-cheie="${CSS.escape(_act.dataset.cheie)}"]` : null,
        piesa: _act.tagName.toLowerCase() + [..._act.classList].map((c) => "." + CSS.escape(c)).join(""), text: _textEl(_act) } : null;
      stiva.push({ pasRestaurare, titlu, randator, curent: randator, pasi: [], neatins: true, optiuni: optiuni || {}, intoarcere, firma, declansator, lunaParinte: parinte && (parinte.luna || parinte.lunaParinte) ? { ...(parinte.luna || parinte.lunaParinte) } : null }); randeazaFerestre(); _memoreazaDrum(); },
    // [17.5-K1, AC512] pasul curent e un import: X și Esc închid fereastra activă, cu confirmare când `murdar()` spune că e ceva nesalvat
    inchidereImport(murdar) { const s = stiva[stiva.length - 1]; if (s) s.escInchide = { pas: s.curent || s.randator, murdar: typeof murdar === "function" ? murdar : () => false }; },
    // [717, 14.3] „Orice fereastră deschisă dintr-o altă fereastră păstrează luna din care vii”: fereastra cu lună o publică (`seteazaLuna`), cea nouă o citește
    // (`lunaParinte`) ca lună de pornire, dacă apelantul nu i-a dat una; ecranele fără lună nu se ating
    seteazaLuna(an, luna) { const s = stiva[stiva.length - 1]; if (s) s.luna = { an, luna }; },
    // luna pe care o știe ACUM fereastra de sus (o redesenare a ferestrei — `randator` rechemat — nu o aruncă înapoi pe luna curentă)
    lunaCurenta() { const s = stiva[stiva.length - 1]; return s && s.luna ? { ...s.luna } : null; },
    lunaParinte() { const s = stiva[stiva.length - 1]; return s && s.lunaParinte ? { ...s.lunaParinte } : null; }, /* fereastra_optiuni_v1 + traseu_automat_v1 */
    // [445] următoarea `deschide` vine dintr-un buton „Deschide X” al unui refuz (`ecran_destinatie.butonSpreEcran`)
    dinRefuz() { _dinRefuz = Date.now(); },
    // [17.5-Z2, AC816] ecranul care își află titlul abia după răspuns (coada: «De validat» / «De depus») îl schimbă și în bara ferestrei
    // (traseul, numele dialogului), din aceeași stare: titlul pasului curent al ferestrei de sus, fără redesenare
    redenumeste(titlu, corp) {
      const sus = stiva[stiva.length - 1];
      const t = String(titlu || "").trim();
      const fer = corp && corp.closest ? corp.closest(".fereastra") : null;
      const susDom = [...radacina.querySelectorAll(".fereastra-overlay:not(.fundal) .fereastra")].pop();
      if (!sus || !t || (fer && fer !== susDom)) return;
      const vechi = String(sus.titluCurent || sus.titlu || "");
      if (sus.pasi && sus.pasi.length) sus.titluCurent = t; else sus.titlu = t;
      if (!susDom) return;
      susDom.setAttribute("aria-label", t);
      const acum = susDom.querySelector(".fereastra-fir .fir-acum");
      if (acum && !acum.querySelector(".fir-firma") && acum.textContent.trim() === vechi) acum.textContent = t;
      const fir = susDom.querySelector(".fereastra-fir");
      if (fir && fir.title) fir.title = fir.title.replace(new RegExp(vechi.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "$"), t);
    },
    // [445] titlul ferestrei de sus (pasul curent), ca destinația să spună „Înapoi la <titlu>”
    titluCurent() { const s = stiva[stiva.length - 1]; return s ? String(s.titluCurent || s.titlu || "") : ""; },
    inapoi() {
      stiva.pop();
      // [17.5-Z2, AC785] istoricul, fereastra și firma în lucru rămân pe aceeași firmă: întoarcerea într-o fereastră a altei firme (F1 → F6 → F7,
      // apoi «←» de două ori: selectorul, apoi F6) pune firma acelei ferestre în lucru (bara «În lucru», interogările), nu lasă ultima aleasă.
      // Selectorul și ferestrele de cabinet (fără firmă) nu schimbă firma în lucru.
      const sus = stiva[stiva.length - 1];
      if (sus && sus.firma && sus.firma.id != null && String(sus.firma.id) !== String(firmaInLucruId)) {
        nav.setFirmaInLucru(sus.firma.nume, sus.firma.id, sus.firma.cui);
        _firmaNoua = false;
      } else randeazaFerestre();
      if (!stiva.length) { uitaFereastra(); _versiune.laAcasa(); } else _memoreazaDrum();   // [256] ultima fereastră închisă = acasă
    },
    inapoiPas() {  // faza_b_traseu_v1: un pas inapoi pe traseu, programatic (dupa o actiune reusita)
      if (!stiva.length) return;
      // [C140] după o acțiune reușită se iese din pas, nu se ia pasul intern al ecranului (`setInapoi`)
      const sus = stiva[stiva.length - 1];
      if (sus.pasi && sus.pasi.length) {
        _laPas(sus, sus.pasi.length - 1);
        randeazaFerestre();
      } else nav.inapoi();
    },
    reiaPasul() {  // [C140] pasul curent, de la început (cu argumentele lui): din previzualizarea unui import, înapoi la alegerea fișierului
      if (!stiva.length) return;
      stiva[stiva.length - 1].scrollY = 0;
      randeazaFerestre();
    },
    mergi(titlu, fn) {  // traseu_automat_v1 + breadcrumb_v1: pas cu titlu pe traseu
      if (!stiva.length) return;
      if (typeof titlu === "function") { fn = titlu; titlu = ""; }  // compat: mergi(fn)
      const sus = stiva[stiva.length - 1];
      const c = document.querySelector(".fereastra-corp");
      const p = _dePastrat();   // [pct.1b] pasul de dinainte își păstrează ce s-a tastat în el
      sus.pasi.push({ randator: sus.curent || sus.randator, scrollY: c ? (c.querySelector(".zona-derulare") || c).scrollTop : 0,
                      titlu: sus.titluCurent || sus.titlu || "",
                      pastrat: p ? Object.assign(p, { pentru: sus.curent || sus.randator }) : null,
                      auto: !!sus.neatins,   // [17.5-F11, AC237] pasul de dinainte n-a primit niciun clic de la desenare: omul nu l-a văzut, „←” îl sare
                      inapoi: p ? sus.inapoi : null });   // [C140] pasul intern merge cu elementul păstrat
      sus.neatins = true;   // [17.5-F11] pasul nou e desenat acum, încă fără niciun clic
      sus.curent = fn;
      sus.titluCurent = titlu || "";
      sus.scrollY = 0;
      randeazaFerestre();   // [C140] pasul nou pornește fără pas intern (`randeazaFerestre`)
    },
    setInapoi(fn) {  // sageata_dinamica_v1
      if (!stiva.length) return;
      stiva[stiva.length - 1].inapoi = fn;
      _arataSageata();
    },
    acasa() { stiva.length = 0; _firmaNoua = false; uitaFereastra(); randeazaFerestre(); _versiune.laAcasa(); },   // [15.1, 725] închis de om: F5 nu o mai redeschide   // [256] pagina principală se încarcă în versiunea nouă
    // setează firma procesată (bara de jos) și re-randează desktopul
    setFirmaInLucru(nume, id = null, cui = "") {
      firmaInLucru = nume; firmaInLucruId = nume ? id : null; firmaInLucruCui = nume ? String(cui || "") : ""; _firmaNoua = !!nume;
      try { if (nume) sessionStorage.setItem(CHEIE_FIRMA_LUCRU, JSON.stringify({ nume, id: firmaInLucruId, cui: firmaInLucruCui })); else sessionStorage.removeItem(CHEIE_FIRMA_LUCRU); } catch { /* fără stocare */ }
      // [17.5-F11, AC237 / AC239] desktopul se redesenează cu fereastra de sus: derularea ei se ține, ca fereastra redesenată (și „←” de mai târziu) s-o regăsească
      const sus = stiva[stiva.length - 1], c = [...radacina.querySelectorAll(".fereastra-overlay:not(.fundal) .fereastra-corp")].pop();
      if (sus && c) sus.scrollY = (c.querySelector(".zona-derulare") || c).scrollTop;
      randeazaDesktop();
    },
    // [17.5-F11, AC237 / AC239 / AC240, DS v2.138 (1)] o funcție a unei firme deschisă direct dintr-o fereastră de cabinet (Hotărâri AGA, Consultanță fiscală,
    // Control fiscal): firma devine firma în lucru (bara «În lucru»), iar fereastra nouă îi poartă numele și CUI-ul în antet, oricare era firma în lucru înainte
    // (pusă din nou numai dacă e alta: redesenarea barei nu se repetă — [396]). Fereastra firmei nu se pune în stivă: omul n-a văzut-o, deci „←” readuce fereastra
    // de cabinet din care a plecat, cu derularea și conținutul ei. `t` = { id, nume, cui }.
    deschideLaFirma(t, titlu, randator, optiuni) {
      _declansatorCerut = document.activeElement;   // [17.5-K1, AC512] înainte ca bara firmei să redeseneze fereastra de dedesubt
      if (String(firmaInLucruId) !== String(t.id) || firmaInLucru !== t.nume || firmaInLucruCui !== String(t.cui || "")) nav.setFirmaInLucru(t.nume || "", t.id, t.cui || "");
      _firmaFereastra = { nume: t.nume || "", cui: String(t.cui || ""), id: t.id != null ? t.id : null };   // [17.5-Z2, AC785] și id-ul firmei
      nav.deschide(titlu, randator, optiuni);
    },
    firmaInLucruId() { return firmaInLucruId; },
  };

  randeazaDesktop();
  // [R129, 03.09.2026] Urmarirea versiunii publicate porneste O DATA, la construirea cojii.
  // NU re-randeaza nimic la detectie: aseaza un nod in locul declarat mai sus. *O re-randare ar fi
  // pierdut exact formularul pe jumatate completat pe care decizia lui Costin il apara.*
  _versiune.porneste();
  // [deficiența 265, comanda Costin 15.10.2026] „Ecranul urmează drepturile fără re-autentificare.” Pe același ceas cu versiunea: dacă
  // bifele s-au schimbat, drepturi.js a reaplicat deja poarta pe pagină; aici se pun în sesiune (fără redesenare), se rescrie eticheta
  // senior/junior, iar cardurile paginii principale se redesenează — acum, dacă omul e pe pagina principală fără formular început,
  // altfel la întoarcerea acasă. Clientul și previzualizarea portalului n-au poartă (app.js), deci nici drepturi de recitit.
  if (sesiune.rol() !== "client" && !(sesiune.estePreview && sesiune.estePreview())) {
    let carduriVechi = false;
    _versiune.peAcelasiCeas("drepturi", async () => {
      const nou = await reimprospateazaDrepturi();
      if (nou) {
        const u = sesiune.actualizeazaInLoc(nou.bife) || {};
        const et = radacina.querySelector("[data-functie-asistent]");
        if (et && u.rol === "angajat") et.textContent = _functieAsistent(u);
        carduriVechi = true;
      }
      if (carduriVechi && !stiva.length && !window._navAreModificari()) {
        const continut = radacina.querySelector(".desktop-continut");
        if (continut) { carduriVechi = false; desktopRandator(continut, nav); }
      }
    });
  }
  // [clopot_routing] expune nav-ul curent pentru routing-ul notificarilor din clopotel.
  // Handler-ul clopotelului (functie de modul, in afara acestui closure) il citea deja prin
  // window._navGlobal, dar nu era atribuit nicaieri -> routing mort. Aici se realizeaza pattern-ul.
  window._navGlobal = nav;
  return nav;
}


// [17.10.2026, lotul 7 pct.2.1] Locul din aplicație numit de o notificare (email / WhatsApp: `/deschide/<cheie>` -> `/#deschide=<cheie>`;
// clopoțelul: `deschide:<cheie>`): elementul desktopului cu `data-deschide="<cheie>"` se apasă. Cheile: `core/notificari.DESCHIDERI`.
export function deschideCheie(cheie) {
  if (window._navGlobal) window._navGlobal.acasa();
  if (cheie === "abonament" && window._navGlobal) {   // [17.5-Z25, AC1031] factura de abonament: direct în Setări cont › Abonament
    import("./ecrane/abonament_ecran.js?v=a6b281b4e7").then((m) => window._navGlobal.deschide("Abonament", m.ecranAbonament, { nivel: "cabinet" }));
    return true;
  }
  if (cheie === "suport" && window._navGlobal) {   // [17.5-Z25, AC1034] cererea de acord: direct în Setări cont › Acces suport
    import("./ecrane/suport_ecran.js?v=270d0a187d").then((m) => window._navGlobal.deschide("Acces suport", (c) => m.ecranSuport(c, window._navGlobal), { nivel: "cabinet" }));
    return true;
  }
  const el = document.querySelector(`[data-deschide="${String(cheie).replace(/[^\w-]/g, "")}"]`);
  if (el) el.click();
  return !!el;
}

export function deschideDinAdresa() {
  const m = (location.hash || "").match(/^#deschide=([\w-]+)$/);
  if (!m) return false;
  history.replaceState(null, "", location.pathname + location.search);
  return deschideCheie(m[1]);
}

// [p58_clopot] clopotel notificari (badge + panou)
// [deficiența 492, lotul 12: „contorul «pregătite» se actualizează abia după reîncărcare”] Bara realizărilor asistentului se citea o dată,
// la construirea barei. Acum se recitește pe ACELAȘI semnal ca clopoțelul și contoarele paginii principale (422): `iconta:schimbare`,
// după orice scriere reușită prin `api.*` (nota trimisă la validare, retrimiterea) și când clopoțelul vede o schimbare din afară (colegul
// a validat sau a respins -> „acceptate din prima”). Răspunsul unei citiri vechi nu se scrie peste unul nou (`ultimaCerere`, C103).
// [lotul 07.10 pct.4] eticheta spune „luna aceasta”: cererea o cere pe luna curentă (înainte: tot istoricul).
export function urmaresteBara3(bara3) {
  const cerereNoua = ultimaCerere();
  const citeste = async () => {
    const actuala = cerereNoua();
    const _azi = new Date(), _de = `${_azi.getFullYear()}-${String(_azi.getMonth() + 1).padStart(2, "0")}-01`;
    let cal = null;
    try { const { api } = await import("./api.js?v=4380f82fc7"); cal = await api.get(`/eu/calitate?de=${_de}`); } catch { cal = null; }
    if (!actuala()) return;
    // [p26_motivationale] iteram peste lista din backend - oricate, flexibil
    const lista = ((cal && cal.ok && cal.motivationale) || []).filter((m) =>
      !(m.cheie === "pregatite" && Number(m.valoare) === 0) &&
      !(m.cheie === "acceptate" && m.valoare === "—"));
    bara3.innerHTML = lista.map((m, i) =>
      (i ? `<span class="bara3-sep">·</span>` : "") +
      `<span class="bara3-item"><b>${esc(String(m.valoare))}</b> ${esc(m.eticheta)}</span>`
    ).join("");
  };
  const laSchimbare = () => {
    if (!bara3.isConnected) { window.removeEventListener("iconta:schimbare", laSchimbare); return; }
    citeste();
  };
  window.addEventListener("iconta:schimbare", laSchimbare);
  citeste();
  return citeste;
}

async function _clopotActualizeazaBadge(container) {  // [p66_badge_ref]
  const badge = (container || document).querySelector("#nav-clopot-badge");
  if (!badge) return;
  try {  // generalizare_zi_v1: notificarile sunt de cabinet; pe client nu interogam (evita 403)
    const { sesiune } = await import("./sesiune.js?v=6c87afbac5");
    if (((sesiune.user() || {}).rol) === "client") {
      badge.style.display = "none";
      const btn = (container || document).querySelector("#nav-clopot");
      if (btn) btn.style.display = "none";
      return;
    }
  } catch {}
  try {
    const { api } = await import("./api.js?v=4380f82fc7");
    const r = await api.get("/notificari/contor");
    // [17.5-S, 563] insigna numără și notele de validat (aceeași N ca cifra cardului); coada care nu se poate citi nu ascunde nimic: insigna arată necititele
    let deValidat = 0;
    try {
      const { noteDeValidatInCoada } = await import("./ecrane/validat.js?v=c634aa6864");
      deValidat = noteDeValidatInCoada(((await api.get("/coada")) || {}).coada || []);
    } catch { deValidat = 0; }
    badge.__noteDeValidat = deValidat;
    const n = ((r && r.necitite) || 0) + deValidat;
    badge.textContent = n > 0 ? (n > 9 ? "9+" : String(n)) : "";
    badge.style.display = n > 0 ? "flex" : "none";
    return n;
  } catch { badge.style.display = "none"; }
  return null;
}

// [lotul 11, deficiența 422 — clasa 286, decizia Costin 10.3: „contorul «De validat» și clopoțelul nu se actualizează după acțiuni; se
// repară.”] Insigna se citea o dată, la construirea barei. Acum, un singur mecanism, aici, nu câte un apel pe ecran:
//   - după ORICE scriere reușită prin `api.*` (validare, respingere, ciornă generată, ștergere, trimitere la validare) vine semnalul
//     `iconta:schimbare` (api.js, 286): insigna și lista deschisă a clopoțelului se recitesc;
//   - ce schimbă ALTCINEVA (asistentul trimite o notă la validare, colegul validează) nu trece prin `api.js`-ul acestei file: contorul se
//     recitește la CLOPOT_INTERVAL_MS și la întoarcerea în filă; când s-a schimbat, semnalul pleacă mai departe (`din: "notificari"`), ca
//     pagina principală să-și recitească contoarele („De validat”, „De depus” — cabinet.js) fără reîncărcare.
// Gard: `core/test_lot11_j_contoare.py` (în browser, pe codul real al navigatorului și al lui api.js).
export const CLOPOT_INTERVAL_MS = 60000;
export function urmaresteClopotul(bara) {   // exportată pentru gard (o folosește numai `_clopotInit`)
  let ultim = null;
  const reia = async (dinAfara, cai = []) => {
    const n = await _clopotActualizeazaBadge(bara);
    if (n === null) return;
    const schimbat = ultim !== null && n !== ultim;
    if (dinAfara && schimbat) {
      window.dispatchEvent(new CustomEvent("iconta:schimbare", { detail: { cai: [], din: "notificari" } }));
    }
    ultim = n;
    // lista deschisă: la o scriere (alta decât „le-am văzut”, pe care o face chiar deschiderea ei) sau la o schimbare din afară
    const lista = document.querySelector("#nav-clopot-panou #clopot-lista");
    if (lista && lista.__reia && (dinAfara ? schimbat : !cai.every((c) => c === "/notificari/citit"))) lista.__reia();
  };
  const laSchimbare = (ev) => {
    if (!bara.isConnected) { window.removeEventListener("iconta:schimbare", laSchimbare); return; }
    if (ev.detail && ev.detail.din === "notificari") return;   // semnalul pornit chiar de aici
    reia(false, (ev.detail && ev.detail.cai) || []);
  };
  window.addEventListener("iconta:schimbare", laSchimbare);
  const ceas = setInterval(() => {
    if (!bara.isConnected) { clearInterval(ceas); return; }
    if (document.visibilityState === "visible") reia(true);
  }, CLOPOT_INTERVAL_MS);
  document.addEventListener("visibilitychange", () => { if (document.visibilityState === "visible" && bara.isConnected) reia(true); });
  return reia;
}

async function _clopotDeschideDeValidat(optiuni) {
  try {
    const { randeazaValidat } = await import("./ecrane/validat.js?v=c634aa6864");
    window._navGlobal.acasa();
    window._navGlobal.deschide("De validat", (corp, nn) => randeazaValidat(corp, nn, optiuni), { nivel: "cabinet" });
  } catch (e) { console.warn("[clopot] nu s-a putut deschide De validat:", e); }
}

export const textNoteDeValidat = (n) => `${cate(n, "notă", "note")} de validat`;   // „1 notă de validat”, „6 note de validat”

// [17.5-S, 563] primul rând din panou, deasupra listei și în afara ei (reumplerea listei nu-l șterge): câte note așteaptă validarea, cu drumul spre fereastra „De validat”; fără note, rândul lipsește
function _clopotRandNote(panou, bara) {
  const loc = panou.querySelector("#clopot-note-loc");
  const badge = bara.querySelector("#nav-clopot-badge");
  const n = (badge && badge.__noteDeValidat) || 0;
  if (!loc) return;
  if (!n) { loc.innerHTML = ""; return; }
  const rand = document.createElement("button");   // ca rândurile notificărilor: același element, aceeași clasă
  rand.type = "button"; rand.className = "clopot-item clopot-note"; rand.id = "clopot-note-validat";
  rand.innerHTML = `<div class="clopot-text"><b>${textNoteDeValidat(n)}</b> — deschide fereastra „De validat”</div>`;
  rand.addEventListener("click", () => { panou.remove(); _clopotDeschideDeValidat({}); });
  loc.replaceChildren(rand);
}

function _clopotInit(bara, ecran) {  // [p60_clopot]
  const btn = bara.querySelector("#nav-clopot");
  if (!btn) return;
  urmaresteClopotul(bara)(false);  // [p66_badge_ref] bara ca referinta; [422] și după fiecare scriere / schimbare din afară
  btn.addEventListener("click", async (e) => {
    e.stopPropagation();
    let panou = ecran.querySelector("#nav-clopot-panou");
    if (panou) { panou.remove(); return; }
    panou = document.createElement("div");
    panou.className = "clopot-panou";
    panou.id = "nav-clopot-panou";
    panou.innerHTML = `<div class="clopot-cap"><span>Notificări</span><span class="semne-ajutor">${semnAjutorGrup(["F062", "F115", "F164"], "Notificări")}</span></div><div id="clopot-note-loc"></div><div class="clopot-lista" id="clopot-lista"><div class="clopot-gol">Se încarcă…</div></div>`;
    ecran.appendChild(panou);
    const { api } = await import("./api.js?v=4380f82fc7");
    const lista = panou.querySelector("#clopot-lista");
    // [422] lista deschisă se reumple la o schimbare (o notificare rezolvată de validarea de alături, una nouă de la un coleg)
    const umple = async () => {
    let date;
    try { date = await api.get("/notificari"); } catch { date = { notificari: [] }; }
    if (!lista.isConnected) return;
    const items = (date.notificari || []);
    _clopotRandNote(panou, bara);
    if (!items.length) {
      lista.innerHTML = `<div class="clopot-gol">Nicio notificare.</div>`;
    } else {
      lista.innerHTML = "";
      items.forEach((n) => {
        const it = document.createElement("button");
        // [retest 07.10 seara, S4] notificarea rezolvată (elementul și-a schimbat starea) nu mai e „de făcut”: o spune și nu mai
        // apare ca necitită
        const REZ = { validat: "rezolvată: validată", respins: "rezolvată: respinsă", inlocuit: "rezolvată: înlocuită",
                      inexistent: "rezolvată: elementul nu mai există" };   // [08.10 pct.4]
        it.className = "clopot-item" + (n.citit || n.rezolvata ? "" : " clopot-necitit");
        it.innerHTML = `<div class="clopot-text">${esc(n.text||"")}</div><div class="clopot-cand">${_clopotData(n.cand)}${n.rezolvata ? " · " + esc(REZ[n.rezolvata] || "rezolvată") : ""}</div>`;
        it.addEventListener("click", async () => {
          panou.remove();
          // [lotul 07.10 pct.8, comanda Costin 06.10.2026] „Click pe notificarea «Notă pregătită, de validat» doar închide lista;
          // trebuie să ducă la nota de validat.” `validat[:<coada_id>]` deschide „De validat” la element; `jurnal:<firmă>:<notă>
          // [:<an>:<lună>]` (cel care a pregătit nota n-are „De validat”) deschide Registrul jurnal al firmei, în luna notei.
          // [17.10.2026, lotul 7 pct.2.3] `deschide:<cheie>` (notificările de platformă ale superadminului) apasă elementul
          // `[data-deschide="<cheie>"]` al desktopului — același drum ca linkul din email / WhatsApp (`deschideDinAdresa`)
          if (typeof n.link === "string" && n.link.startsWith("deschide:")) {
            deschideCheie(n.link.slice("deschide:".length));
          }
          else if (typeof n.link === "string" && (n.link === "validat" || n.link.startsWith("validat:")) && window._navGlobal) {
            const id = parseInt(n.link.split(":")[1], 10);
            await _clopotDeschideDeValidat(Number.isFinite(id) ? { evidentiaza: id } : {});
          }
          else if (typeof n.link === "string" && n.link.startsWith("jurnal:") && window._navGlobal) {
            const [, tid, nid, an, luna] = n.link.split(":").map((x) => parseInt(x, 10));
            if (!Number.isFinite(tid)) { console.warn("[clopot] link jurnal malformat:", n.link); return; }
            try {
              const { api } = await import("./api.js?v=4380f82fc7");
              const { ecranJurnal } = await import("./ecrane/firme.js?v=10c68c390b");
              const t = ((await api.get("/tenants")).tenants || []).find((x) => x.id === tid);
              if (!t) { console.warn("[clopot] firma notificării nu e în lista ta:", tid); return; }
              window._navGlobal.acasa();
              window._navGlobal.deschide(`Registru jurnal · ${t.nume}`, (corp, nn) => ecranJurnal(corp, nn, t,
                Object.assign({ evidentiaza: Number.isFinite(nid) ? nid : null }, Number.isFinite(an) && Number.isFinite(luna) ? { an, luna } : {})),
                { lat: "tabel" });   // [394] Registrul jurnal se deschide lat de pe orice drum
            } catch (e) { console.warn("[clopot] nu s-a putut deschide Registrul jurnal:", e); }
          }
          // [F164_routing] notificare de control fiscal -> deschide ecranul FIRMEI respective (nu portofoliul).
          // Format link: "control-fiscal:{tid}". tid malformat -> log + fallback (ramai pe ecran, nu ecran alb).
          else if (typeof n.link === "string" && n.link.startsWith("control-fiscal:") && window._navGlobal) {
            const tid = parseInt(n.link.slice("control-fiscal:".length), 10);
            if (!Number.isFinite(tid)) { console.warn("[clopot] link control-fiscal malformat:", n.link); return; }
            try {
              const { randeazaControl } = await import("./ecrane/control.js?v=d2dc98938d");  // ?v=1 aliniat cu cabinet/asistent — fara versiune ar instantia o a doua copie a modulului
              window._navGlobal.deschide("Control fiscal", (corp, nn) => randeazaControl(corp, nn, tid), { nivel: "cabinet", lat: "lucru" });
            } catch (e) { console.warn("[clopot] nu s-a putut deschide control fiscal:", e); }
          }
        });
        lista.appendChild(it);
      });
    }
    };
    await umple();
    lista.__reia = umple;
    // [p60_clopot] deschiderea panoului = le-am vazut -> marcheaza toate citite + stinge badge
    try { await api.post("/notificari/citit", {}); } catch {}
    await _clopotActualizeazaBadge(bara);  // [p66_badge_ref]
    if (panou.isConnected) _clopotRandNote(panou, bara);
    // inchide la click in afara
    setTimeout(() => {
      const off = (ev) => { if (!panou.contains(ev.target) && ev.target !== btn && !btn.contains(ev.target)) { panou.remove(); document.removeEventListener("click", off); } };
      document.addEventListener("click", off);
    }, 0);
  });
}

// [p64_sumar_toast] toast de bun-venit la login (o singura data per sesiune browser)
function _sumarTextTip(tip, n) {
  const map = {
    // [validare_note 06.10.2026] coada poartă declarații ȘI note: „lucrare” le numește pe amândouă
    de_validat: cate(n, "lucrare de validat", "lucrări de validat"),
    aprobata: cate(n, "lucrare validată", "lucrări validate"),
    respinsa: cate(n, "lucrare respinsă", "lucrări respinse"),
    depusa: cate(n, "declarație depusă", "declarații depuse"),
  };
  return map[tip] || cate(n, "notificare", "notificări");
}
async function _sumarLogin(ecran) {
  try {
    if (sessionStorage.getItem("iconta_sumar_aratat") === "1") return;
    const { api } = await import("./api.js?v=4380f82fc7");
    const r = await api.get("/notificari/sumar");
    const total = (r && r.necitite) || 0;
    sessionStorage.setItem("iconta_sumar_aratat", "1");
    if (total <= 0) return;
    // [deficiența 198, retestul Costin 09.10: „«Buna, Dobrescu!» e fără diacritice”] salutul, ca desktopul: [269] `numeDeSalut`
    const nume = numeDeSalut(sesiune.user());
    const detalii = (r.pe_tip || []).map((x) => _sumarTextTip(x.tip, x.n)).join(", ");
    const t = document.createElement("div");
    t.className = "sumar-toast";
    t.setAttribute("role", "status");  // [a11y_landmark] toast = live region (polite), nu continut orfan
    t.innerHTML = `<div class="sumar-toast-cap">${nume ? "Bună, " + esc(nume) + "!" : "Bine ai revenit!"}</div>` +
      `<div class="sumar-toast-corp">${esc(detalii)}</div>`;
    ecran.appendChild(t);
    requestAnimationFrame(() => t.classList.add("sumar-toast-vizibil"));
    const inchide = () => { t.classList.remove("sumar-toast-vizibil"); setTimeout(() => t.remove(), 300); };
    const inchidere = document.createElement("button");
    inchidere.type = "button";
    inchidere.className = "btn-link";
    inchidere.textContent = "Închide";
    inchidere.addEventListener("click", inchide);
    t.appendChild(inchidere);
    setTimeout(inchide, 7000);
  } catch {}
}
function _clopotData(iso) {
  if (!iso) return "";
  const d = new Date(iso); if (isNaN(d)) return "";
  const azi = new Date();
  const ora = `${String(d.getHours()).padStart(2,"0")}:${String(d.getMinutes()).padStart(2,"0")}`;
  if (d.toDateString() === azi.toDateString()) return `azi ${ora}`;
  // [17.5-A4, AC731] zilele anterioare în formatul unic zz.ll.aaaa hh:mm (`dataRo`, „cu_ora”): 09.12.2025 se deosebește de 09.12.2026
  return dataRo(d, "cu_ora");
}


// anunturi_fe_v1: bannere anunturi de la Admin iConta, cu confirmare
async function _anunturiBanner(ecran) {
  const u = sesiune.user() || {};
  if (u.rol === "client" || u.rol === "superadmin") return;
  let d;
  try {
    const { api } = await import("./api.js?v=4380f82fc7");
    d = await api.get("/eu/anunturi");
  } catch { return; }
  const lista = (d && d.anunturi) || [];
  if (!lista.length) return;
  const cont = ecran.querySelector(".desktop-continut");
  if (!cont) return;
  lista.forEach((a) => {  /* anunt_modal_v2: modal central */
    const el = document.createElement("div");
    el.className = "fereastra-overlay";
    el.style.zIndex = "300";
    el.setAttribute("role", "dialog");
    el.setAttribute("aria-modal", "true");
    el.setAttribute("aria-label", "Mesaj de la iConta.eu");
    el.dataset.deschidere = "aplicatie";   // [325] anunțul iConta.eu se arată singur (decizie), nu de un clic
    el.innerHTML = `<div class="fereastra" style="max-width:520px">
      <div class="fereastra-antet"><span class="fereastra-spatiu"></span></div>
      <div class="fereastra-corp" tabindex="0">
        <h2 class="pf-titlu">Mesaj de la iConta.eu</h2>
        <p class="tip-micut anunt-data">Trimis pe ${dataRo(a.data_afisare || a.creat_la)}</p>   <!-- [lotul 13, 646 d] fereastra anunțului arată data -->
        <p class="anunt-text">${esc(a.mesaj || "")}</p>
        <button class="buton-primar anunt-ok">Am \u00een\u021beles</button>
      </div></div>`;
    // [dialog_inchidere 04.10.2026] X în antet + Esc = „Am înțeles” (DECIZII 04.10.2026): închiderea CONFIRMĂ
    // citirea — un X care închide fără confirmare ar fi o ușă înapoi spre același anunț la intrarea următoare.
    const confirma = async () => {
      try {
        const { api } = await import("./api.js?v=4380f82fc7");
        await api.post(`/eu/anunturi/${a.id}/confirma`, {});
        el.remove();
      } catch (e) {
        /* [catch_scriere 27.07.2026] confirmarea nesalvata parea salvata - anuntul
           disparea de pe ecran dar reapare la reincarcare, fara explicatie. */
        const t = el.querySelector(".anunt-text") || el;
        t.textContent = "Nu s-a putut confirma. Reîncarcă pagina și încearcă din nou.";
      }
    };
    document.body.appendChild(el);
    const inchide = inchidereDialog(el, confirma, el.querySelector(".fereastra-antet"));
    el.querySelector(".anunt-ok").addEventListener("click", inchide);
  });
}
// sageata_dinamica_v1

// traseu_automat_v1

// breadcrumb_v1

// faza_b_traseu_v1

// provenienta_v1

// uniformizare_fir_v1

// fir_doar_parinti_v1

export function prezintaLaPrimaIntrare() {
  const utilizator = sesiune.user();
  if (utilizator && utilizator.bun_venit_vazut === false && !sesiune.estePreview() && utilizator.rol !== "client") {
    deschideAnsamblu();
  }
}
