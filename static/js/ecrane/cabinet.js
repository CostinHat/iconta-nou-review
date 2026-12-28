import { TITLU_CONTOR, ecranContorAI, actualizeazaContorAI } from "./contor_ai.js?v=f5e7363241";   // [17.5-Z25] contorul din factură
// cabinet.js — desktopul cabinetului (admin_firma / superadmin).
// Banda de salut cu „Recomandă” și „Suport” (salut.js, aceeași la asistent) + cardurile pastel, fiecare cu sinteza lui.
// Click pe card -> deschide fereastra/funcția corespunzătoare.

import { api, semnAjutor, confirmaCaseta, esc, dataRo, bani, ICOANE, CULORI_CARD, arataMesaj, dataIso, cate, dupaNumar } from "../api.js?v=4380f82fc7";  /* esc_nc27 */
import { semaforCard as _semaforCard, semaforCardControl } from "./semafor.js?v=5f072d24c2";  // [p87_asistent] [224]
import { sesiune } from "../sesiune.js?v=6c87afbac5";
import * as _coaja from "../coaja.js?v=2776271008";  // [DS cap.25] contractul proprietar<->chirias
import { randeazaListaFirme } from "./firme.js?v=10c68c390b";
import { ecranConsultanta } from "./consultanta_ecran.js?v=f305797c94";   // [17.5-F6, Cabinet 3 b)] intrarea directă în funcția 502
import { ecranOperatiuni } from "./operatiuni_ecran.js?v=eed0bdbea4";   // [17.5-F6, Cabinet 3 a)] intrarea directă în funcția 501
import { tabelDS } from "../ds_piese.js?v=4a0c9a5450";   // [17.5-F6] lista firmelor fiecărui card de consultanță
import { randeazaMigrare } from "./migrare.js?v=d8dfb0fc78";
import { randeazaControl } from "./control.js?v=d2dc98938d";
import { randeazaActivitateCabinet } from "./activitate_cabinet.js?v=92d4772081"; // [p17_activitate]
import { randeazaJurnalActiuni } from "./jurnal_actiuni.js?v=41b3d89f95";   // [17.5-L2, J1] jurnalul acțiunilor
import { randeazaSetari } from "./setari.js?v=81f6c78b62"; // [p28_setari]
import { randeazaRaporteaza } from "./raporteaza.js?v=64b3ad9fa0"; // [p34_raporteaza] din Sinteza zilei („sesizări noi”)
import { paginaPrincipala, legaBenzile } from "./salut.js?v=11b536ae17"; // [225 + 231] banda de sus, aceeași la ambele roluri
import { randeazaPachete } from "./pachete.js?v=2fb690d91e"; // [p63_pachete]
import { randeazaTermene, etichetaZile } from "./termene.js?v=17683d9f85";
import { randeazaValidat, titluCardCoada, noteDeValidatInCoada } from "./validat.js?v=c634aa6864";
import { randeazaSupervizor } from "./supervizor.js?v=1e447c47be"; // [supervizor] rulare LA CERERE
import { randeazaAsistenti } from "./asistenti.js?v=c9c1edcd22";
import { randeazaCapacitate } from "./capacitate.js?v=696bc88a86"; // [p71_capacitate]
import { randeazaTipare } from "./tipare.js?v=6ceb0b2ba6"; // [p72_tipare]

// iconițe SVG inline (autonome, fără dependență externă de rețea)
function svg(nume, culoare) {
  return `<svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="${culoare}" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICOANE[nume]}</svg>`;
}

// fereastră placeholder până construim ecranul real al fiecărui card
function inLucru(titlu) {
  return (nav) => nav.deschide(titlu, (corp) => {
    corp.innerHTML = `<p class="ecran-nota">„${titlu}" — ecran în construcție.</p>`;
  });
}

// definiția celor 9 carduri (sinteză = text inițial; unele se actualizează din date live)
const DEF = [  /* cab_ordine_v3 — [deficiența 203, retestul Costin 09.10: „cardurile trebuie ordonate după lucrul zilnic”] întâi ce
   cere acțiune azi (de validat, restanțe, scadențe), apoi lucrul pe firme și ziua, apoi lunarul, echipa și contul, la urmă sesizările;
   ordinea e păzită de `frontend_test/e2e/e2e_bloc_a.py::ORDINE_CABINET` */
  { cheie:"validat",   titlu:"De validat",     icon:"clipboard", ...CULORI_CARD.piersica,
    // [lotul 13, e2e 203] fără cifră până vin datele: textul de pornire „4 declarații de validat și trimis” era o cifră inventată, pe care
    // contabilul o vedea cât timp (sau dacă) /coada nu răspundea — și pe care testul o lua drept cifra cozii
    sinteza:'se încarcă…', actiune:inLucru("De validat") },
  { cheie:"control",   titlu:"Control fiscal", icon:"shield",    ...CULORI_CARD.teal,
    sinteza:'se încarcă…',
    actiune:inLucru("Control fiscal") },
  { cheie:"termene",   titlu:"Termene",        icon:"calendar",  ...CULORI_CARD.verde,
    sinteza:"Următoarea scadență: …", actiune:inLucru("Termene") },
  { cheie:"firme",     titlu:"Firme",          icon:"building",  ...CULORI_CARD.albastru,
    sinteza:"se încarcă…", actiune:inLucru("Firme") },
  { cheie:"brief",     titlu:"Sinteza zilei",  icon:"brief",     ...CULORI_CARD.violet,
    sinteza:"Vezi prioritățile zilei", actiune:inLucru("Sinteza zilei") },
  { cheie:"activitate", titlu:"Activitate",     icon: "activitate",    ...CULORI_CARD.piersica,
    sinteza:"Activitate recentă", actiune:inLucru("Activitate") },
  { cheie:"pachete",   titlu:"Pachete lunare", icon:"mail",      ...CULORI_CARD.albastru,
    sinteza:"Trimite pachetul lunar către clienți", actiune:inLucru("Pachete lunare") },
  { cheie:"supervizor", titlu:"Supervizor",    icon:"trend",     ...CULORI_CARD.violet,
    sinteza:"Confruntarea dintre declarații, pe firmele tale",
    actiune:inLucru("Supervizor") },
  { cheie:"capacitate", titlu:"Capacitate",     icon:"gauge",     ...CULORI_CARD.verde,
    sinteza:"Cum stă echipa cu ritmul", actiune:inLucru("Capacitate") },
  { cheie:"consolidare", titlu:"Consolidare", icon: "consolidare", ...CULORI_CARD.ardezie,
    sinteza:"Cifrele tuturor firmelor" },  // consolidare_fe_v1
  { cheie:"asistenti", titlu:"Asistenți",      icon:"users",     ...CULORI_CARD.piersica,
    sinteza:'<b class="tip-figura">·</b> asistenți în echipă', actiune:inLucru("Asistenți") },
  { cheie:"setari",    titlu:"Setări cont",    icon:"settings",  ...CULORI_CARD.ardezie,
    sinteza:"Parolă și date de profil", actiune:inLucru("Setări cont") },
  // [deficiența 225 redeschisă, comanda Costin 12.10.2026] „Suport” și „Recomandă” nu mai sunt carduri: sunt benzile de deasupra
  // cardurilor (salut.js), la ambele roluri
];

// [coada_vizibila_mono_v1] titlul ferestrei cozii urmează starea patru-ochi (actualizat de actualizeazaValidat):
// „De validat" cu patru-ochi ACTIV, „De depus" DEZACTIVAT — să nu contrazică titlul cardului/conținutul.
let _coadaTitlu = "De validat";

// [p73_sinteza_azi] deschide un ecran existent dupa cheie (refoloseste ecranele, nu duplica)
function deschideEcran(cheie, nav, continut) {
  if (cheie === "validat") return nav.deschide(_coadaTitlu, (corp) => randeazaValidat(corp, nav, { titlu: _coadaTitlu }), { nivel: "cabinet" });
  if (cheie === "supervizor") return nav.deschide("Supervizor", (corp) => randeazaSupervizor(corp, nav), { nivel: "cabinet" });
  if (cheie === "activitate") return nav.deschide("Activitatea echipei", (corp) => randeazaActivitateCabinet(corp, nav), { nivel: "cabinet" });
  if (cheie === "capacitate") return nav.deschide("Capacitate", (corp) => randeazaCapacitate(corp, nav), { nivel: "cabinet" });
  if (cheie === "tipare") return nav.deschide("Tipare de erori", (corp) => randeazaTipare(corp, nav), { nivel: "cabinet" });
  if (cheie === "raport") return nav.deschide("Suport", (corp) => randeazaRaporteaza(corp, nav), { nivel: "cabinet" });
  if (cheie === "termene") return nav.deschide("Termene", (corp) => randeazaTermene(corp, nav), { nivel: "cabinet" });   // [17.5-M, AC017] rândurile din «Priorități»
}

// [17.5-M] elementul unei cifre / al unui rând din Sinteza zilei: buton numai când are încotro duce (o cifră zero nu e acțiune), altfel text; un singur loc
function elementCifra(eButon, cheie, interior) {
  const eticheta_ = eButon ? "button" : "span";
  return `<${eticheta_} class="sa-cifra${eButon ? " sa-clic" : ""}" data-ecran="${cheie || ""}">${interior}</${eticheta_}>`;
}

// [p73_sinteza_azi] panou de intampinare: sinteza zilei, totul clickabil spre ecranele de detaliu
async function randeazaSintezaAzi(corp, nav) {  // [p74_brief_modal] Sinteza ca fereastra (nav.deschide)
  const azi = dataIso();
  const sfx = "?de=" + azi + "&pana=" + azi;
  let cen = { totaluri: {}, pe_asistent: [] };
  let jur = { evenimente: [] };
  let rap = { necitite: 0 };
  let _eroareAzi = false;  // [catch_vizibil_v1] 500 pe datele panoului != "zi linistita cu zero"
  try { cen = await api.get("/asistenti/echipa/centralizator" + sfx); } catch { _eroareAzi = true; }
  try { jur = await api.get("/asistenti/echipa/jurnal" + sfx + "&limit=5"); } catch { _eroareAzi = true; }
  try { rap = await api.get("/raportari/contor"); } catch {}
  // [lotul 13, deficiența 568: „«1 de validat», deși coada are 5 note (Ana, 19.10) + 1 declarație; sinteza numără doar ce a intrat azi.”]
  // „de validat” = coada ÎNTREAGĂ de acum (starea `la_senior`), nu numai ce a intrat azi: centralizatorul fără interval, ca emailul de
  // seară (`sinteza_zilnica.sinteza_cabinet`, `de_validat`)
  let deValidat = null;
  try { const c = await api.get("/asistenti/echipa/centralizator"); deValidat = ((c || {}).totaluri || {}).in_asteptare || 0; } catch { _eroareAzi = true; }
  if (_eroareAzi) { corp.innerHTML = `<p class="ecran-nota">Nu s-a putut încărca activitatea de azi (eroare de server).</p>`; return; }
  // [17.5-M, AC017] «Priorități»: restanțele și cele mai apropiate scadențe, din aceeași sursă ca cardul Termene (/termene)
  let prioritati = "";
  try {
    const tr = await api.get("/termene");
    const restante = tr.restante || 0;
    const apropiate = (tr.grupuri || []).filter((g) => g.zile >= 0).sort((a, b) => String(a.termen).localeCompare(String(b.termen))).slice(0, 3);
    // [17.5-M2] rândul din «Priorități» e un rând al listei (`.sa-asist`), nu o cifră (`.sa-cifra`): cifrele zilei rămân cele 6 numărate de e2e_pilot_x07 (f.5)
    const rd = (continut) => `<button type="button" class="sa-asist sa-clic" data-ecran="termene"><span class="sa-asist-nume">${continut}</span></button>`;
    const randuriP = [];
    if (restante > 0) randuriP.push(rd(`<b>${restante}</b> ${dupaNumar(restante, "declarație restantă", "declarații restante")}`));
    apropiate.forEach((g) => {
      const nrFirme = (g.items || []).reduce((sumaF, it) => sumaF + (it.nr_firme || 0), 0);
      const tipuri = (g.items || []).map((it) => String(it.tip || "").toUpperCase()).join(", ");
      randuriP.push(rd(`${esc(tipuri)} · ${dataRo(g.termen)} · ${etichetaZile(g.zile)} · ${cate(nrFirme, "firmă", "firme")}`));
    });
    prioritati = randuriP.length
      ? `<div class="sa-asist-lista" data-prioritati-fara-derulare>${randuriP.join("")}</div>`
      : `<p class="stare-goala--inline">Nicio restanță și nicio scadență în următoarele 60 de zile.</p>`;
  } catch {
    prioritati = `<p class="ecran-nota">Scadențele nu s-au putut încărca.</p>`;
  }

  const t = cen.totaluri || {};
  const aziLung = dataRo(new Date(), "lung");

  function cifra(val, eticheta, cheie, accent) {
    const cc = accent || "#1a1d21";
    // [lotul 17.2] o cifră zero nu e acțiune: se desenează ca text; butonul apare numai la cifră > 0
    return elementCifra(Boolean(cheie) && val > 0, cheie, `
      <span class="sa-num" style="color:${cc}">${val}</span>
      <span class="sa-desc">${eticheta}</span>`);
  }
  const cifre = [
    cifra(t.create || 0, dupaNumar(t.create || 0, "declarație pregătită", "declarații pregătite"), "activitate"),
    cifra(t.aprobate || 0, dupaNumar(t.aprobate || 0, "declarație validată", "declarații validate"), "activitate", (t.aprobate ? "var(--verde)" : null)),
    cifra(t.respinse || 0, dupaNumar(t.respinse || 0, "declarație respinsă", "declarații respinse"), "tipare", (t.respinse ? "var(--rosu)" : null)),
    cifra(t.depuse || 0, dupaNumar(t.depuse || 0, "declarație depusă", "declarații depuse"), "activitate", (t.depuse ? "var(--verde)" : null)),
    cifra(deValidat || 0, "de validat", "validat", (deValidat ? "var(--galben-text)" : null)),
    cifra(rap.necitite || 0, dupaNumar(rap.necitite || 0, "sesizare nou\u0103", "sesiz\u0103ri noi"), "raport", (rap.necitite ? "var(--rosu)" : null)),
  ].join("");

  let asist = "";
  const pa = (cen.pe_asistent || []).filter((a) => (a.create_ || 0) > 0 || (a.respinse || 0) > 0);
  if (pa.length) {
    asist = pa.map((a) => `
      <button class="sa-asist sa-clic" data-ecran="capacitate">
        <span class="sa-asist-nume">${esc(a.nume)}</span>
        <span class="sa-asist-cifre">${cate(a.create_ || 0, "declarație pregătită", "declarații pregătite")}${a.respinse ? " · " + cate(a.respinse, "respinsă", "respinse") : ""}</span>
      </button>`).join("");
  } else {
    asist = `<p class="stare-goala--inline">Niciun asistent n-a produs încă azi.</p>`;
  }

  const ACT = { pregatit:"a pregătit", aprobat:"a aprobat", respins:"a respins", depus:"a depus", emis:"a emis" };   // [17.5-A4, AC729] factura emisă
  let jurnal = "";
  const ev = (jur.evenimente || []).slice(0, 5);
  if (ev.length) {
    jurnal = ev.map((e) => {
      const act = ACT[e.actiune] || e.actiune || "";
      const cl = e.actiune === "respins" ? "pct-rosu" : "pct-verde";
      const ora = e.cand ? new Date(e.cand).toLocaleTimeString("ro-RO",{hour:"2-digit",minute:"2-digit"}) : "";
      return `<li class="sa-ev"><span class="sa-pct ${cl}"></span>
        <span class="sa-ev-txt"><b>${esc(e.cine)}</b> ${act}
        ${esc(e.eticheta || "")} ${e.firma ? "· " + esc(e.firma) : ""}</span>
        <span class="sa-ev-ora">${ora}</span></li>`;
    }).join("");
  } else {
    jurnal = `<li class="stare-goala--inline">Nicio activitate încă azi.</li>`;
  }

  corp.innerHTML = `
    <h2 class="pf-titlu">${esc(nav.titluCurent ? nav.titluCurent() : "")} ${semnAjutor("F083")}</h2>
    <p class="ecran-nota">${aziLung}</p>
    <div data-zona-derulare>
    <div class="sa-sectiune">
          <div class="sa-cap">Priorități</div>
          ${prioritati}
        </div>
    <div class="sa-sectiune">
          <div class="sa-cap">Ast\u0103zi \u00een cabinet</div>
          <div class="sa-cifre">${cifre}</div>
        </div>
        <div class="sa-doua">
          <div class="sa-sectiune sa-flex1">
            <div class="sa-cap">Produc\u021bia echipei</div>
            <div class="sa-asist-lista">${asist}</div>
          </div>
          <div class="sa-sectiune sa-flex1">
            <div class="sa-cap-rand">
              <span class="sa-cap">Ultimele evenimente</span>
              <button class="btn-link" data-ecran="activitate">Vezi tot</button>
            </div>
            <ul class="sa-jurnal">${jurnal}</ul>
          </div>
        </div>
    </div>`;   // [17.5-M4, AC017] un singur înveliș de derulare sub nota cu data; Priorități rămâne tabel DS, fără zonă proprie
  corp.querySelectorAll("button[data-ecran]").forEach((el) => {
    const cheie = el.getAttribute("data-ecran");
    if (!cheie) return;
    el.addEventListener("click", () => deschideEcran(cheie, nav, corp));
  });
}

export function desktopCabinet(continut, nav) {
  randeazaPanou(continut, nav);
  // [p74_brief_modal] Sinteza zilei: doar la click pe card, NU automat (decis 12.07.2026)
}

// [lotul 17.2] cardurile de conducere a cabinetului stau într-o secțiune pliabilă (piesa .firme-grup-btn a lotului 17.1), pliată
// implicit; starea se ține numai în memorie (variabilă de modul): „✕” dintr-o fereastră o păstrează, reîncărcarea paginii o pliază
const CARDURI_SEF = ["activitate", "pachete", "supervizor", "capacitate", "consolidare", "asistenti"];
let _sefDeschis = false;
function desenazaSectiuneaSefului(grila, carduri) {
  if (![...carduri.children].some((c) => !c.hidden)) return;   // toate ascunse prin drepturi: secțiunea nu se desenează
  const sec = document.createElement("section");
  sec.className = "firme-grup";
  sec.setAttribute("aria-labelledby", "fg-sef");
  sec.innerHTML = `<h3 class="pf-subtitlu ds-grup-titlu" id="fg-sef"><button type="button" class="firme-grup-btn" aria-expanded="${_sefDeschis}" aria-controls="fgc-sef"><svg class="firme-grup-sageata" viewBox="0 0 16 16" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 4l4 4-4 4"/></svg><span>Pentru șeful de cabinet</span></button></h3><div class="cab-grila" id="fgc-sef"${_sefDeschis ? "" : " hidden"}></div>`;
  sec.querySelector("#fgc-sef").appendChild(carduri);
  const btn = sec.querySelector(".firme-grup-btn");
  btn.addEventListener("click", () => {
    _sefDeschis = btn.getAttribute("aria-expanded") !== "true";
    btn.setAttribute("aria-expanded", String(_sefDeschis));
    sec.querySelector("#fgc-sef").hidden = !_sefDeschis;
  });
  grila.appendChild(sec);
}

// [17.5-F6, Cabinet 1–4 și 7, DS v2.135] Secțiunea «Consultanță»: funcțiile de consultanță apar pe pagina cabinetului numai ca un card aici
// (nu în grila principală, nu la șef). Aceeași piesă de pliere ca secțiunea șefului, pliată implicit, starea numai în memorie; ultimul copil
// al grilei principale (după secțiunea șefului, când există). O văd toți utilizatorii care au firme, fiecare pe firmele lui (ruta
// /cabinet/consultanta), independent de drepturile de conducere; fără nicio firmă accesibilă nu se desenează. Cifrele vin din rezumatele pe
// firmă (nu se recalculează nimic la deschidere). Orice funcție viitoare de acest fel intră ca un card nou aici.
const CARDURI_CONSULTANTA = [
  { cheie: "hotarari_aga", titlu: "Hotărâri AGA", icon: "clipboard", ...CULORI_CARD.verde },
  { cheie: "consultanta", titlu: "Consultanță fiscală", icon: "trend", ...CULORI_CARD.teal },
];
let _consultantaDeschis = false;

function _sintezaConsultanta(cheie, card) {
  const n = card.n || 0;
  const rec = card.in_recalculare ? ` · ${card.in_recalculare} în recalculare` : "";
  if (cheie === "hotarari_aga") {
    return (n ? `<b class="tip-figura">${n}</b> ${dupaNumar(n, "firmă cu profit de distribuit", "firme cu profit de distribuit")}`
      : "Nicio firmă cu profit de distribuit") + rec;
  }
  const firme = n ? `<b class="tip-figura">${n}</b> ${dupaNumar(n, "firmă", "firme")}` : "Nicio firmă";
  const economie = Number(card.economie) ? ` · ${bani(card.economie)} lei/an` : "";
  return firme + economie + rec;
}

function _titluConsultanta(r) {
  const n = r.firme_distincte || 0;
  return n ? `Consultanță · ${cate(n, "firmă", "firme")}` : "Consultanță";
}

function _tFirma(f) {
  return { id: f.tenant_id, nume: f.nume, cui: f.cui, tip_firma: f.tip_firma, regim_contabil: f.regim_contabil };
}

// fereastra cardului (DS cap. 2a): lista firmelor; clic pe o firmă -> funcția firmei, direct (fără fereastra firmei pe drum)
function randeazaListaConsultanta(corp, nav, cheie, card) {
  const def = CARDURI_CONSULTANTA.find((c) => c.cheie === cheie);
  const n = card.n || 0;
  if (cheie === "hotarari_aga") {
    corp.innerHTML = `<h2 class="pf-titlu">Hotărâri AGA ${semnAjutor("F275")}</h2>
      <p class="pf-intro">Firmele tale cu profit nerepartizat disponibil la zi și fără hotărâre de distribuire a dividendelor în anul curent.</p>
      <div id="cc-lista"></div>
      ${card.excluse && card.excluse.length ? `<h3>Firme rămase în afara listei (${card.excluse.length} din ${card.total_firme})</h3>
        <ul>${card.excluse.map(f => `<li><strong>${esc(f.nume)}</strong> — ${esc(f.motiv)}</li>`).join("")}</ul>` : ""}`;
    const randuri = card.firme.map((f) => {
      // [17.5-F11, AC237] direct la funcția firmei (`nav.deschideLaFirma`): fereastra firmei nu intră în stivă, iar «←» readuce lista «Hotărâri AGA»
      const intra = () => nav.deschideLaFirma(_tFirma(f), "Operațiuni speciale", (c2) => ecranOperatiuni(c2, nav, _tFirma(f), { op: "asociati", operatie: "dividend" }));
      return { celule: { firma: `${f.nume} · CUI ${f.cui || ""}`, profit: bani(f.disponibil),
                         ultima: f.ultima ? `nr. ${f.ultima.numar} din ${dataRo(f.ultima.data)}` : "nefăcută" },
               actiuni: [{ eticheta: "Deschide", laClic: intra, faraActiune: "navigare: Decontări asociați ale firmei, la dividend" }], laClic: intra };
    });
    tabelDS(corp.querySelector("#cc-lista"), { coloane: [{ cheie: "firma", titlu: "Firma" }, { cheie: "profit", titlu: "Profit disponibil (lei)", tip: "num" },
      { cheie: "ultima", titlu: "Ultima hotărâre" }, { tip: "actiuni", titlu: "" }], randuri,
      gol: "Nicio firmă cu profit de distribuit.", subsol: cate(n, "firmă", "firme") + (card.in_recalculare ? ` · ${card.in_recalculare} în recalculare` : "") });
    return;
  }
  corp.innerHTML = `<h2 class="pf-titlu">Consultanță fiscală ${semnAjutor("F276")}</h2>
    <p class="pf-intro">Firmele tale cu cel puțin o măsură care se aplică. Totalul adună economiile de impozit ale firmei pentru măsurile în starea „Se aplică”. Estimările condiționate și avantajul net al salariaților se văd separat.</p>
    <div id="cc-lista"></div>`;
  const randuri = card.firme.map((f) => {
    // [17.5-F11, AC239] direct la funcția firmei (`nav.deschideLaFirma`): «←» readuce lista «Consultanță fiscală» a cabinetului, nu fereastra firmei
    const intra = () => nav.deschideLaFirma(_tFirma(f), "Consultanță fiscală", (c2) => ecranConsultanta(c2, nav, _tFirma(f)), { lat: "larg" });
    return { celule: { firma: `${f.nume} · CUI ${f.cui || ""}`, aplica: (f.se_aplica || []).map((m) => `${m.cod} ${m.nume}`).join(", "),
                       lipsesc: (f.lipsesc || []).map((m) => `${m.cod} ${m.stare}`).join(", ") || "—", economie: bani(f.economie) },
             actiuni: [{ eticheta: "Deschide", laClic: intra, faraActiune: "navigare: Consultanța fiscală a firmei" }], laClic: intra };
  });
  tabelDS(corp.querySelector("#cc-lista"), { coloane: [{ cheie: "firma", titlu: "Firma" }, { cheie: "aplica", titlu: "Se aplică" },
    { cheie: "lipsesc", titlu: "Lipsesc date" }, { cheie: "economie", titlu: "Economie estimată (lei/an)", tip: "num" }, { tip: "actiuni", titlu: "" }], randuri,
    gol: "Nicio firmă cu măsuri care se aplică.",
    subsol: `${cate(n, "firmă", "firme")} · total ${bani(card.economie || 0)} lei/an` + (card.in_recalculare ? ` · ${card.in_recalculare} în recalculare` : "") });
}

// secțiunea se pune sincron, la desenarea paginii, ascunsă și cu rezumatele «se încarcă…» (cine așteaptă rezumatele paginii o așteaptă și pe
// ea); răspunsul o arată (utilizatorul are firme) sau o scoate (nicio firmă accesibilă, ori ruta n-a răspuns)
function desenazaSectiuneaConsultanta(grila, nav) {
  const sec = document.createElement("section");
  sec.className = "firme-grup cab-consultanta";
  sec.hidden = true;
  sec._gata = new Promise((gata) => { sec._anunta = gata; });
  sec.setAttribute("aria-labelledby", "fg-consultanta");
  sec.innerHTML = `<h3 class="pf-subtitlu ds-grup-titlu" id="fg-consultanta"><button type="button" class="firme-grup-btn" aria-expanded="${_consultantaDeschis}" aria-controls="fgc-consultanta"><svg class="firme-grup-sageata" viewBox="0 0 16 16" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 4l4 4-4 4"/></svg><span class="cab-consultanta-titlu">Consultanță</span></button></h3><div class="cab-grila" id="fgc-consultanta"${_consultantaDeschis ? "" : " hidden"}></div>`;
  const btn = sec.querySelector(".firme-grup-btn");
  btn.addEventListener("click", () => {
    _consultantaDeschis = btn.getAttribute("aria-expanded") !== "true";
    btn.setAttribute("aria-expanded", String(_consultantaDeschis));
    sec.querySelector("#fgc-consultanta").hidden = !_consultantaDeschis;
  });
  const zona = sec.querySelector("#fgc-consultanta");
  CARDURI_CONSULTANTA.forEach((c) => {
    const card = document.createElement("button");
    card.type = "button";
    card.className = "cab-card";
    card.style.background = c.bg;
    card.style.color = c.fg;
    card.innerHTML = `<div class="cab-card-cap">${svg(c.icon, c.fg)}<span class="cab-card-titlu">${c.titlu}</span></div><div class="cab-card-sinteza" data-cheie="${c.cheie}">se încarcă…</div>`;
    card.addEventListener("click", () => nav.deschide(c.titlu, async (corp) => {   // [17.5-Z24, AC1025] fereastra restaurată se deschide înaintea rezumatelor: le așteaptă
      if (!sec._date) { corp.innerHTML = `<p class="ecran-nota">Se încarcă…</p>`; await sec._gata; }
      if (!sec._date) { corp.innerHTML = `<p class="ecran-nota">Lista nu s-a putut citi. Încearcă din nou.</p>`; return; }
      randeazaListaConsultanta(corp, nav, c.cheie, sec._date.carduri[c.cheie]);
    }, { nivel: "cabinet", lat: "tabel" }));
    zona.appendChild(card);
  });
  grila.appendChild(sec);   // ultimul copil al grilei principale, după secțiunea șefului
}

async function actualizeazaConsultanta(grila) {
  const sec = grila.querySelector(":scope > section.cab-consultanta");
  if (!sec) return;
  let r = null;
  try {
    r = await api.get("/cabinet/consultanta");
  } catch { r = null; }
  if (!sec.isConnected) { sec._anunta(); return; }
  if (!r || !r.firme_accesibile) { sec.remove(); sec._anunta(); return; }   // fără nicio firmă accesibilă secțiunea nu se desenează
  sec._date = r;
  sec._anunta();
  sec.querySelector(".cab-consultanta-titlu").textContent = _titluConsultanta(r);
  CARDURI_CONSULTANTA.forEach((c) => {
    sec.querySelector(`[data-cheie="${c.cheie}"]`).innerHTML = _sintezaConsultanta(c.cheie, r.carduri[c.cheie]);
  });
  sec.hidden = false;
}

// [17.5-F6, Cabinet 2] aceeași secțiune pe pagina principală a asistentului (asistent.js): o vede pe firmele lui, fără drepturi de conducere
export function sectiuneaConsultanta(grila, nav) {
  desenazaSectiuneaConsultanta(grila, nav);
  actualizeazaConsultanta(grila);
}

// VEDEREA 1: panoul cu cele 9 carduri
function randeazaPanou(continut, nav) {
  continut.innerHTML = paginaPrincipala(sesiune.user());   // [269] numele din salut: `numeDeSalut` (salut.js)
  legaBenzile(continut, nav, "cabinet");
  const grila = continut.querySelector(".cab-grila");
  const cardurileSefului = document.createDocumentFragment();
  DEF.forEach((c) => {
    const card = document.createElement("button");
    card.className = "cab-card";
    card.style.background = c.bg;
    card.style.color = c.fg;
    card.innerHTML = `
      <div class="cab-card-cap">${svg(c.icon, c.fg)}<span class="cab-card-titlu">${c.titlu}</span></div>
      <div class="cab-card-sinteza" data-cheie="${c.cheie}">${c.sinteza}</div>
    `;
    // "Firme" intră în meniul cu 2 opțiuni (parte din desktop); restul deschid fereastră
    if (c.cheie === "firme") {
      card.addEventListener("click", () => nav.deschide("Firme", (corp) => randeazaMeniuFirme(corp, nav), { nivel: "cabinet" }));
    } else if (c.cheie === "control") {
      card.addEventListener("click", () => nav.deschide("Control fiscal", (corp) => randeazaControl(corp, nav), { nivel: "cabinet", lat: "lucru" }));
    } else if (c.cheie === "termene") {
      card.addEventListener("click", () => nav.deschide("Termene", (corp) => randeazaTermene(corp, nav), { nivel: "cabinet" }));
    } else if (c.cheie === "validat") {
      card.addEventListener("click", () => nav.deschide(_coadaTitlu, (corp) => randeazaValidat(corp, nav, { titlu: _coadaTitlu }), { nivel: "cabinet" }));
    } else if (c.cheie === "supervizor") {  // [supervizor] rulare la cerere
      card.addEventListener("click", () => nav.deschide("Supervizor", (corp) => randeazaSupervizor(corp, nav), { nivel: "cabinet" }));
    } else if (c.cheie === "asistenti") {
      card.addEventListener("click", () => nav.deschide("Asistenți", (corp) => randeazaAsistenti(corp, nav), { nivel: "cabinet" }));
    } else if (c.cheie === "activitate") {  // [p76_comasare_font] meniu Activitate (jurnal + tipare)
      card.addEventListener("click", () => nav.deschide("Activitate", (corp) => randeazaMeniuActivitate(corp, nav), { nivel: "cabinet" }));
    } else if (c.cheie === "consolidare") {  // consolidare_fe_v1
      card.addEventListener("click", () => nav.deschide("Consolidare", (corp) => randeazaConsolidare(corp, nav), { nivel: "cabinet" }));
    } else if (c.cheie === "capacitate") {  // [p71_capacitate]
      card.addEventListener("click", () => nav.deschide("Capacitate", (corp) => randeazaCapacitate(corp, nav), { nivel: "cabinet" }));
    } else if (c.cheie === "brief") {  // [p74_card_brief]
      card.addEventListener("click", () => nav.deschide("Sinteza zilei", (corp) => randeazaSintezaAzi(corp, nav), { nivel: "cabinet" }));
    } else if (c.cheie === "setari") {  // [p28_setari]
      card.addEventListener("click", () => nav.deschide("Setări cont", (corp) => randeazaSetari(corp, nav), { nivel: "cabinet" }));
    } else if (c.cheie === "pachete") {  // [p63_pachete]
      card.addEventListener("click", () => nav.deschide("Pachete lunare", (corp) => randeazaPachete(corp, nav), { nivel: "cabinet" }));
    } else {
      card.addEventListener("click", () => c.actiune(nav));
    }
    (CARDURI_SEF.includes(c.cheie) ? cardurileSefului : grila).appendChild(card);
  });
  if (sesiune.rol() === "admin_firma") {   // [17.5-Z25, AC1031 D.0; C506] contorul stă în secțiunea șefului, în locul vechiului card «Consumul AI»
    const { bg, fg } = CULORI_CARD.teal, card = document.createElement("button");
    card.className = "cab-card"; card.style.background = bg; card.style.color = fg; card.dataset.actiune = "GET /cabinet/contor-ai";
    card.innerHTML = `<div class="cab-card-cap">${svg("gauge", fg)}<span class="cab-card-titlu">${TITLU_CONTOR}</span></div><div class="cab-card-sinteza" data-cheie="contor_ai">se încarcă…</div>`;
    card.addEventListener("click", () => nav.deschide(TITLU_CONTOR, ecranContorAI, { nivel: "cabinet", lat: "tabel" }));
    cardurileSefului.appendChild(card);
  }
  desenazaSectiuneaSefului(grila, cardurileSefului);
  desenazaSectiuneaConsultanta(grila, nav);   // [17.5-F6, Cabinet 1] imediat după secțiunea șefului, ultima

  const contoare = () => {
    actualizeazaFirme(grila);
    actualizeazaControl(grila);
    actualizeazaTermene(grila);
    actualizeazaActivitate(grila);
    actualizeazaValidat(grila);
    actualizeazaAsistenti(grila);
    actualizeazaContorAI(grila);
    actualizeazaConsultanta(grila);   // [17.5-F6] rezumatele secțiunii «Consultanță»
  };
  contoare();
  // [deficiența 286, clasa 265] după orice scriere reușită (validare, respingere, depunere, notă nouă), contoarele se recitesc pe loc —
  // fără reîncărcarea paginii; încă o dată după 3 s, când rezumatul firmelor (recalculat în fundal de server) e la zi
  const laSchimbare = () => {
    if (!grila.isConnected) { window.removeEventListener("iconta:schimbare", laSchimbare); return; }
    contoare();
    setTimeout(() => { if (grila.isConnected) contoare(); }, 3000);
  };
  window.addEventListener("iconta:schimbare", laSchimbare);
  _educatiePatruOchi(continut);
  _indicatorPatruOchi();  // [p51_edu]
}

// VEDEREA 2: meniul Firme — două opțiuni (existente / migrare cabinet)
// [p76_comasare_font] meniul Activitate: doua optiuni (jurnal/centralizator + tipare)
// [p_activ_alerta] sinteza card Activitate: gol daca e curat, altfel N tipare
async function actualizeazaActivitate(grila) {
  const zona = grila.querySelector('[data-cheie="activitate"]');
  if (!zona) return;
  try {
    const r = await api.get("/asistenti/echipa/semafor");
    const n = (r.counts?.rosu || 0) + (r.counts?.galben || 0);
    window._activAlerta = n;
    zona.innerHTML = n === 0 ? "Activitate recentă" : `<b>${n}</b> ${dupaNumar(n, "asistent necesită atenție", "asistenți necesită atenție")}`;
  } catch {}
}
function randeazaMeniuActivitate(corp, nav) {
  // [17.5-F12, AC238.b] semnul «?» pe titlu (anexa arhitectului, C5 · F273)
  corp.innerHTML = `
    <h2 class="pf-titlu">Activitate ${semnAjutor("F273")}</h2>
    <div class="firme-optiuni">
      <button class="firme-optiune" id="opt-jurnal">
        <div class="firme-optiune-icon" style="background:#e9f0fe; color:#1d4ed8">
          <svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 6h16M4 12h16M4 18h10"/></svg>
        </div>
        <div class="firme-optiune-titlu">Activitatea echipei</div>
        <div class="firme-optiune-desc">Centralizator și jurnal cronologic: cine ce a pregătit, validat, depus</div>
      </button>
      <button class="firme-optiune" id="opt-tipare" data-actiune="GET /tipare|GET /tipare/ai">
        <div class="firme-optiune-icon accent-roz">
          <svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 17l6-6 4 4 8-8"/><path d="M17 7h4v4"/></svg>
        </div>
        <div class="firme-optiune-titlu">Tipare de erori ${window._activAlerta ? '<span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:var(--rosu-semafor);margin-left:6px"></span>' : ""}</div>
        <div class="firme-optiune-desc">Unde se greșește des și de ce — educație din respingerile reale</div>
      </button>
      <button class="firme-optiune" id="opt-jurnal-actiuni" data-actiune="GET /jurnal-actiuni">
        <div class="firme-optiune-icon accent-albastru">
          <svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 4h10v16H9z"/><path d="M5 8h4M5 12h4M5 16h4M12 8h4M12 12h4"/></svg>
        </div>
        <div class="firme-optiune-titlu">Jurnalul acțiunilor</div>
        <div class="firme-optiune-desc">Cine ce a făcut, când, pe ce firmă și document — cu codul operatorului și PDF</div>
      </button>
    </div>
  `;
  // [17.5-L2, J1 pct.4] vederea cabinetului (filtrul «Firma» dă vederea firmei); drepturile le aplică serverul
  corp.querySelector("#opt-jurnal-actiuni").addEventListener("click", () =>
    nav.deschide("Jurnalul acțiunilor", (c) => randeazaJurnalActiuni(c, nav, { nivel: "cabinet" }), { nivel: "cabinet", lat: "tabel" }));
  corp.querySelector("#opt-jurnal").addEventListener("click", () =>
    nav.deschide("Activitatea echipei", (c) => randeazaActivitateCabinet(c, nav), { nivel: "cabinet" }));
  corp.querySelector("#opt-tipare").addEventListener("click", () =>
    nav.deschide("Tipare de erori", (c) => randeazaTipare(c, nav), { nivel: "cabinet" }));
}

function randeazaMeniuFirme(corp, nav) {
  // [17.5-F12, AC238.b] semnul «?» pe titlu (anexa arhitectului, C1 · F269)
  corp.innerHTML = `
    <h2 class="pf-titlu">Firme ${semnAjutor("F269")}</h2>
    <div class="firme-optiuni">
      <button class="firme-optiune" id="opt-existente">
        <div class="firme-optiune-icon" style="background:#e9f0fe; color:#1d4ed8">
          <svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 21h18"/><path d="M5 21V5a2 2 0 0 1 2-2h6a2 2 0 0 1 2 2v16"/><path d="M19 21V11a2 2 0 0 0-2-2h-2"/><path d="M9 7h2M9 11h2M9 15h2"/></svg>
        </div>
        <div class="firme-optiune-titlu">Firme existente</div>
        <div class="firme-optiune-desc">Vezi portofoliul, caută o firmă și deschide-o ca să lucrezi pe ea</div>
      </button>
      <button class="firme-optiune" id="opt-migrare">
        <div class="firme-optiune-icon accent-verde">
          <svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3v12M8 11l4 4 4-4"/><path d="M4 17v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-2"/></svg>
        </div>
        <div class="firme-optiune-titlu">Migrare cabinet</div>
        <div class="firme-optiune-desc">Adu-ți tot cabinetul în iConta.eu — firmele se validează automat la ANAF</div>
      </button>
    </div>
  `;
  corp.querySelector("#opt-existente").addEventListener("click", () =>
    nav.deschide("Firme existente", (c) => randeazaListaFirme(c, nav, null), { nivel: "cabinet" })
  );
  corp.querySelector("#opt-migrare").addEventListener("click", () =>
    nav.deschide("Migrare cabinet", (c) => randeazaMigrare(c, nav), { nivel: "cabinet" })
  );
}

// Firme: sinteză din date live (/tenants)
async function actualizeazaFirme(grila) {
  const zona = grila.querySelector('[data-cheie="firme"]');
  if (!zona) return;
  try {
    const r = await api.get("/tenants");
    const lista = (r && r.tenants) || [];
    const total = lista.length;
    const active = lista.filter((t) => t.activ).length;
    zona.innerHTML = active ? `<b>${active}</b> ${dupaNumar(active, "firmă activă", "firme active")}` : "Nicio firmă activă";
  } catch (e) {   // [17.5-Z4, AC612] pe card, motivul serverului escapat (rezerva din api.js când lipsește), nu o liniuță
    zona.innerHTML = `Numărul firmelor nu s-a putut încărca: ${esc((e && e.mesaj) || "")}`;
  }

  // reminder de migrare: dacă există pași în lucru, doar semnalul scurt pe card
  try {
    const s = await api.get("/migrare/status");
    const rem = (s && s.reminder) || [];
    if (rem.length) {
      const card = zona.closest(".cab-card");
      if (card) {
        const el = document.createElement("div");
        el.className = "cab-reminder";
        el.innerHTML = `<div class="cab-reminder-cap">⬇ Migrare nefinalizată</div>`;
        card.appendChild(el);
        card.classList.add("cab-card-alert");
      }
    }
  } catch {}
}


// Control fiscal: sinteza din /control-fiscal
// [p87_asistent] _semaforCard importat din semafor.js (alias mai jos)

async function actualizeazaControl(grila) {
  const zona = grila.querySelector('[data-cheie="control"]');
  if (!zona) return;
  try {
    const r = await api.get("/control-fiscal");
    const s = (r && r.sumar) || {};
    zona.innerHTML = semaforCardControl(s);   // [deficiența 224] un rând: patru buline, numărul de firme în fiecare stare, fără text
  } catch {}
}


// Termene: sinteza din /termene (urmatoarea scadenta)
export async function actualizeazaTermene(grila) {
  const zona = grila.querySelector('[data-cheie="termene"]');
  if (!zona) return;
  try {
    const r = await api.get("/termene");
    if (!Array.isArray(r?.grupuri) || !Array.isArray(r.neevaluate)) throw new Error("Date incomplete");
    const aproape = r.grupuri.filter((g) => g.zile >= 0 && g.zile <= 7)
      .reduce((n, g) => n + g.items.reduce((suma, i) => suma + i.nr_firme, 0), 0);
    zona.innerHTML = _semaforCard([
      { n: r.restante, cls: "pct-rosu", txt: dupaNumar(r.restante, "restanță", "restanțe") },
      { n: aproape, cls: "pct-galben", txt: dupaNumar(aproape, "scadență apropiată", "scadențe apropiate") },
      { n: r.neevaluate.length, cls: "pct-gri", txt: dupaNumar(r.neevaluate.length, "firmă neevaluată", "firme neevaluate") },
    ], "Nicio scadență apropiată", 1);
  } catch { zona.textContent = "Termenele nu au putut fi verificate."; }
}

// Coada pe ecranul principal: patru-ochi ACTIV -> "De validat" (la_senior); DEZACTIVAT -> "De depus".
// [coada_vizibila_mono_v1] Fluxul declarație->coadă e necondiționat, deci ȘI afișajul trebuie să existe
// indiferent de patru-ochi. Cu patru-ochi OFF (mono-utilizator) nu există validare în doi: tot ce e în
// coadă (la_senior + aprobata) e „de depus", altfel coada rămânea invizibilă și nu se putea depune.
export async function actualizeazaValidat(grila, asistent = false) {
  const zona = grila.querySelector('[data-cheie="validat"]');
  if (!zona) return;
  const card = zona.closest(".cab-card");
  const titluEl = card ? card.querySelector(".cab-card-titlu") : null;
  try {
    const [rc, rpo] = await Promise.all([api.get("/coada"), api.get("/eu/patru-ochi")]);
    if (!Array.isArray(rc?.coada) || typeof rpo?.efectiv !== "boolean") throw new Error("Date incomplete");
    const coada = rc.coada;
    // [po_efectiv_v1] `efectiv` = politica AND aplicabilitate (aceeasi stare pe care o foloseste
    // enforcement-ul la aprobare). Pe `activ` brut, cardul zicea "De validat" pe un cabinet cu un
    // singur validator, unde nimeni nu are pe cine astepta.
    const patruOchi = !!(rpo && rpo.efectiv);
    // [lotul 07.10 pct.10-11, comanda Costin 06.10.2026] „Cardul arată «3 nevalidate», fereastra «Note de validat (2)». Numerele
    // se potrivesc.” Notele de validat se numără ca în fereastră (validat.js: `fel === "nota"`, `la_senior`; serverul le dă deja
    // pe DOCUMENT), cu eticheta lor; declarațiile rămân declarații. Înainte, notele (inclusiv cele deja validate, `aprobata`)
    // intrau în „nevalidate”, iar titlul „De depus” acoperea notele de validat.
    const noteDeValidat = noteDeValidatInCoada(coada);   // [lotul 13, 563] note, nu documente — aceeași funcție ca fereastra „De validat”
    const declaratii = coada.filter((c) => c.fel !== "nota");
    // [R41 partea II] „de depus" numara DOAR ce e gata de depus — `gata_de_depus` vine de la
    // server (coada_api.gata_de_depus), aceeasi definitie pe care o foloseste poarta care refuza
    // depunerea. Pana azi cardul numara tot ce e in coada, deci spunea „3 declaratii de depus"
    // despre trei declaratii pe care serverul le refuza. Cifra si eticheta ei sunt o afirmatie
    // despre starea lucrurilor, nu un contor de randuri.
    const aprobate = declaratii.filter((c) => c.stare === "aprobata");
    const apGata = aprobate.filter((c) => c.gata_de_depus).length;
    // NUMAI ce e inca in lucru. Un element `depusa` a iesit din coada: a-l numara ca
    // „nevalidat, de deschis" ar trimite omul dupa o lucrare terminata. Aceeasi populatie
    // ca pe ecran (validat.js), altfel cele doua cifre sunt despre lucruri diferite.
    const inLucruLista = declaratii.filter((c) => c.stare === "la_senior" || c.stare === "aprobata");
    // [297] declarația DEPĂȘITĂ (datele-sursă s-au schimbat după generare) nu e „neverificată”: se generează din nou — numită separat
    const depasite = inLucruLista.filter((c) => c.depasita).length;
    const titlu = titluCardCoada({ patruOchi, note: noteDeValidat });
    if (!asistent) {
      _coadaTitlu = titlu;
      if (titluEl) titluEl.textContent = titlu;
    }
    const inAsteptare = declaratii.filter((c) => c.stare === "la_senior" && !c.depasita).length;
    const deVerificat = inLucruLista.filter((c) => !c.gata_de_depus && !c.depasita && (!patruOchi || c.stare !== "la_senior")).length;
    const parti = [
      { n: noteDeValidat, txt: dupaNumar(noteDeValidat, "notă", "note") },
      { n: patruOchi ? inAsteptare : 0, txt: "de validat" },
      { n: patruOchi ? apGata : inLucruLista.filter((c) => c.gata_de_depus && !c.depasita).length, txt: "de depus" },
      { n: deVerificat, txt: "de verificat" },
      { n: depasite, cls: "pct-rosu", txt: dupaNumar(depasite, "depășită", "depășite") },
    ];
    zona.innerHTML = _semaforCard(parti, "Nimic de validat", 1);
  } catch (e) {
    zona.textContent = "Coada nu s-a putut încărca; deschide cardul pentru detalii.";   // [lotul 13, e2e 203] nu rămâne textul de pornire
  }
}

async function actualizeazaAsistenti(grila) {
  const zona = grila.querySelector('[data-cheie="asistenti"]');
  if (!zona) return;
  try {
    /* [patch10_card_sem] */
    /* [verde_derivat 24.08.2026] Verdele de aici era SCRIS, nu derivat: `randuri || <pct-verde>`
       picta „Echipa activa" SI cand /asistenti/echipa/semafor ARUNCA (catch) sau intorcea !ok — adica
       exact cand nu se comparase nimic. P6: absenta unei contradictii nu e o verificare, iar omul nu
       poate deosebi un verde derivat de unul scris. Starea are acum TREI valori; cand nu se poate
       deriva, semaforul LIPSESTE (absenta e onesta). CONFORMITATE R30 + core/test_verde_derivat.py. */
    let pastila = ""; let randuri = ""; let derivat = false;
    try {
      const sm = await api.get("/asistenti/echipa/semafor");
      if (sm && sm.ok) {
        derivat = true;
        const c = sm.counts || {rosu:0, galben:0, verde:0};
        const na = (c.rosu || 0) + (c.galben || 0);
        randuri = na === 0 ? "" : _semaforCard([
          { n: na, cls: c.rosu ? "pct-rosu" : "pct-galben", txt: dupaNumar(na, "activitate care necesită atenție", "activități care necesită atenție") },
        ], "");
      }
    } catch {}
    zona.innerHTML = randuri || (derivat ? `<span class="cab-stare"><span class="cab-pct pct-verde"></span>Echipă activă</span>` : "");  // [p76_comasare_font] [verde_derivat]
  } catch {}
}


// [p51_edu] banner educatie patru-ochi (apare cand creste nr de validatori)
// [po_efectiv_v1 20.08.2026] Indicatorul are TREI stari, nu doua, fiindca patru-ochi are doua axe:
// POLITICA patronului (`activ`, explicita, persistenta) x APLICABILITATE (`posibil`, aritmetica,
// calculata live). Pana azi afisa "Validarea in doi ✓" ori de cate ori `activ` — MINCINOS pe un
// cabinet cu un singur validator, unde enforcement-ul permitea deja auto-aprobarea. Un cabinet care
// CREDE ca are control in doi si n-are e mai rau decat o coada blocata: bifa se da DOAR pe `efectiv`,
// iar starea suspendata se NUMESTE (trecerea granitei nu e tacuta). Vezi DECIZII 20.08.2026.
async function _indicatorPatruOchi() {  /* po_indicator_v1 */
  // [DS cap.25, 21.08.2026] Chiriasul CERE loc, nu si-l ia. Inainte: querySelector(".subbara").
  if (!_coaja.cereLoc(_coaja.LOCURI.BARA_DE_STARE)) return;   // locul poate lipsi (rol client)
  let st;
  try { st = await api.get("/eu/patru-ochi"); } catch { return; }
  if (!st || !st.activ) return;            // politica oprita -> nimic de aratat
  const efectiv = !!st.efectiv;            // politica AND aplicabilitate = ce se aplica DE FAPT
  const el = document.createElement("button");
  el.id = "po-indicator";
  el.className = "subbara-edu btn-link";
  el.style.fontWeight = "600";
  if (efectiv) {
    el.style.color = "var(--verde-inchis)";  // a11y: verde care trece 4.5:1 pe bara (DS v2.42)
    el.textContent = "Validarea \u00een doi asisten\u021bi \u2713";
    el.title = "Apas\u0103 pentru a dezactiva";
  } else {
    // NU verde si FARA bifa: politica e pornita, dar nu e in vigoare. --ardezie = 9.85:1 pe bara #dfe4ea.
    el.style.color = "var(--ardezie)";
    el.textContent = "Validarea \u00een doi: suspendat\u0103 \u2014 e\u0219ti singurul validator";
    el.title = "R\u0103m\u00e2ne pornit\u0103 \u0219i reintr\u0103 \u00een vigoare c\u00e2nd al doilea coleg prime\u0219te dreptul de validare. Apas\u0103 pentru a o opri de tot.";
  }
  el.setAttribute("aria-label", el.textContent + " \u2014 " + el.title);  // a11y: info title si in numele accesibil
  el.addEventListener("click", () => {
    const _intrebare = efectiv
      ? "Dezactivezi validarea \u00een doi? Declara\u021biile vor putea fi depuse de cine le-a preg\u0103tit."
      : "Opre\u0219ti de tot validarea \u00een doi? Acum e suspendat\u0103 (e\u0219ti singurul validator), dar dac\u0103 o opre\u0219ti, nu va mai reintra \u00een vigoare c\u00e2nd apare al doilea validator.";
    confirmaCaseta(el.parentElement || el, _intrebare, async () => {  // audit_cab_lot2_v1
      try {
        await api.post("/eu/patru-ochi", { activ: false });
        el.remove();
        _educatiePatruOchi(document.querySelector(".desktop-continut"));
      } catch (e) {
        /* [catch_scriere 27.07.2026] setarea patru-ochi nesalvata parea salvata:
           elementul disparea oricum. Control intern - nu are voie sa taca. */
        arataMesaj(el, (e && e.mesaj) || "Nu s-a putut salva setarea. Încearcă din nou.", "eroare");
      }
    }, { textOk: efectiv ? "Dezactiveaz\u0103" : "Opre\u0219te de tot" });
  });
  _coaja.pune(_coaja.LOCURI.BARA_DE_STARE, "po-indicator", el);   // idempotent: inlocuieste, nu dubleaza
}
async function _educatiePatruOchi(continut) {  // [p55_decizie]
  let date;
  try { date = await api.get("/eu/educatie"); } catch { return; }
  const ed = (date.educatii || []).find((e) => e.cheie === "patru-ochi");
  if (!ed) return;
  // [DS cap.25] mesaj persistent in bara de stare — CERUT, nu luat.
  if (!_coaja.cereLoc(_coaja.LOCURI.BARA_DE_STARE)) return;
  const el = document.createElement("span");
  el.id = "edu-4ochi";
  el.className = "subbara-edu";
  el.innerHTML = `Po\u021bi activa validarea \u00een doi (patru ochi): nimeni nu depune ce a preg\u0103tit singur.
    <button class="btn-link" id="edu-activ" data-actiune="POST /eu/patru-ochi">Activeaz\u0103</button> \u00b7
    <button class="btn-link" id="edu-nu" data-actiune="POST /eu/educatie/patru-ochi/vazut">Nu acum</button>`;
  if (!_coaja.pune(_coaja.LOCURI.BARA_DE_STARE, "edu-4ochi", el)) return;
  el.querySelector("#edu-activ").addEventListener("click", async () => {
    try {
      await api.post("/eu/patru-ochi", { activ: true });
      el.innerHTML = `<span style="color:var(--verde);font-weight:600">Validarea \u00een doi este activ\u0103.</span>`;
      setTimeout(() => el.remove(), 6000);
    } catch (e) { el.insertAdjacentHTML("beforeend", ` <span class="msg-eroare">${esc(e.mesaj || e.message)}</span>`); }
  });
  el.querySelector("#edu-nu").addEventListener("click", async () => {
    try { await api.post("/eu/educatie/patru-ochi/vazut", {}); } catch {}
    el.remove();
  });

}
// [p81_raport_text]


// ---------- CONSOLIDARE ----------  // consolidare_fe_v1
export async function randeazaConsolidare(corp, nav) {
  corp.innerHTML = `<p class="ecran-nota">Se \u00eencarc\u0103\u2026</p>`;
  let d = null;
  try { d = await api.get("/cabinet/consolidare"); }
  catch (e) { arataMesaj(corp, e.mesaj || e.message || "eroare", "eroare"); return; }
  const lei = (v) => bani(v);
  const cap = `
    <div class="pf-frand" style="font-weight:600">
      <div class="pf-frand-text" style="flex:2">Firma</div>
      <span style="flex:1;text-align:right">Venituri</span>
      <span style="flex:1;text-align:right">Cheltuieli</span>
      <span style="flex:1;text-align:right">Profit / venit net</span>
      <span style="flex:1;text-align:right">Cash</span>
    </div>`;
  const rand = (nume, k, bold) => `
    <div class="pf-frand" style="${bold ? "font-weight:700;border-top:2px solid #ccc" : ""}">
      <div class="pf-frand-text" style="flex:2;overflow:hidden;text-overflow:ellipsis;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical" title="${esc(nume)}">${esc(nume)}</div>
      <span style="flex:1;text-align:right">${k ? lei(k.venituri) : "\u2014"}</span>
      <span style="flex:1;text-align:right">${k ? lei(k.cheltuieli) : "\u2014"}</span>
      <span style="flex:1;text-align:right;${k && rezultat(k, bold) < 0 ? "color:var(--rosu)" : ""}"${k && k.venit_net != null && !bold ? ' title="Venit net din registrul de încasări și plăți (partidă simplă)"' : ""}>${k ? textRezultat(k, bold) : "\u2014"}</span>
      <span style="flex:1;text-align:right">${k ? cash(k, bold) : "\u2014"}</span>
    </div>`;
  // [17.5-Z4, AC901] rândul unei firme în partidă simplă arată venitul net (din registrul de încasări și plăți), nu profitul; totalul le ține
  // separat: profitul societăților și venitul net al persoanelor fizice nu se adună
  const rezultat = (k, total) => (!total && k.venit_net != null ? k.venit_net : k.profit);
  const textRezultat = (k, total) => lei(rezultat(k, total));
  // totalul venitului net al persoanelor în partidă simplă: rândul lui, sub «Total» (o sumă pe celulă; profitul și venitul net nu se adună)
  const randVenitNet = (k) => (k && Number(k.venit_net) ? `
    <div class="pf-frand" style="font-weight:700">
      <div class="pf-frand-text" style="flex:2" title="Venitul net din registrele de încasări și plăți (partidă simplă)">Total venit net (partidă simplă)</div>
      <span style="flex:1;text-align:right">\u2014</span>
      <span style="flex:1;text-align:right">\u2014</span>
      <span style="flex:1;text-align:right;${Number(k.venit_net) < 0 ? "color:var(--rosu)" : ""}">${lei(k.venit_net)}</span>
      <span style="flex:1;text-align:right">\u2014</span>
    </div>` : "");
  // [17.5-A4, AC435] cash-ul negativ al unei firme (casa și banca cu sold creditor) e marcat pe rândul ei, cu explicația în text accesibil
  // (titlul și eticheta citită de cititorul de ecran) și trimiterea la Control fiscal, unde se vede contul creditor
  function cash(k, total) {
    if (total || !(Number(k.cash) < 0)) return lei(k.cash);
    const motiv = `Cash negativ: casa și banca au sold creditor de ${bani(Math.abs(Number(k.cash)))} lei — imposibil în realitate; verifică în Control fiscal contul creditor (5121 / 5311).`;
    // valoarea rămâne exact cifra API-ului (textul celulei); semnalul e culoarea, pictograma de atenție și explicația (titlu / etichetă accesibilă)
    return `<span class="msg-eroare" role="note" title="${esc(motiv)}" aria-label="${esc(motiv)}"><svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3l10 18H2z"/><path d="M12 10v5M12 18v.01"/></svg>${lei(k.cash)}</span>`;
  }
  // [17.5-A5, AC750] o firmă fără balanță citită (indicatori indisponibili) face totalul parțial: eticheta „Total parțial” și caseta care
  // numește firmele lipsă; cu toate balanțele citite, „Total”, ca până acum
  const lipsa = (d.firme || []).filter((f) => !f.kpi);
  const etTotal = lipsa.length ? "Total parțial" : "Total";
  const avertLipsa = lipsa.length ? `<div class="caseta-atentie" id="cons-partial"><div class="ca-mesaj">Total parțial: balanța nu s-a putut citi pentru ${lipsa.map((f) => `<b>${esc(f.nume)}</b>`).join(", ")} (indicatori indisponibili). Totalul cuprinde numai ${cate((d.firme || []).length - lipsa.length, "firmă", "firme")} din ${(d.firme || []).length}; redeschide fereastra după ce balanța e din nou disponibilă.</div></div>` : "";
  corp.innerHTML = `
    <h2 class="pf-titlu">Consolidare portofoliu ${semnAjutor("F274")}</h2>
    <p class="pf-intro">Cumulat de la \u00eenceputul anului p\u00e2n\u0103 la ${dataRo(`${d.an}-${String(d.luna).padStart(2, "0")}`, "luna_an")} inclusiv (luna \u00een curs cuprinde \u00eenregistr\u0103rile de p\u00e2n\u0103 azi). Valori \u00een lei.</p>
    ${avertLipsa}
    <div class="pf-lista zebra-lista">
      ${cap}
      ${(d.firme || []).map((f) => rand(f.nume, f.kpi)).join("")}
    </div>
    <div class="bara-fixa pf-lista" id="cons-total">${rand(etTotal, d.total, true)}${randVenitNet(d.total)}</div>`;   // [lotul 11, decizia Costin 10.3: „Totalurile … fix”] totalul portofoliului rămâne jos, în vedere (DS cap.9 v2.100)
}

// cab_culori_v2

// audit_cab_lot2_v1

// provenienta_v1
