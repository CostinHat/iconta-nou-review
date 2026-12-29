// admin_activitate.js — Admin iConta: activitate + business cabinete (doar superadmin).
// Sumar + lista cu firme/utilizatori/recomandari/actiuni, suspenda/reactiveaza, „Fișa” -> fereastra cabinetului.
import { api, atributeInactiv, semnAjutor, dataRo, confirmaCaseta, esc, cate, arataMesaj, arataRefuzul, bani, cantitate, descarca } from "../api.js?v=4380f82fc7";  /* audit_cab_lot2_v1 + esc_nc27 */
import { tabelDS } from "../ds_piese.js?v=81d876d05d";
import { randeazaJurnalActiuni } from "./jurnal_actiuni.js?v=41b3d89f95";
import { ecranGratuitate } from "./admin_facturare.js?v=c42af7246d";

// [lotul 13, deficiența 645 — anexa comenzii 13.1, decizia Costin + arhitect 24.10.2026, verbatim: „motiv obligatoriu din listă fixă —
// neplată, la cererea cabinetului, încălcarea termenilor, acces suspect / securitate, la cererea unei autorități — plus notă internă
// opțională. […] nota internă nu se arată. […] Email către administratorul cabinetului la suspendare, cu același motiv. Cine, când, motivul
// și reactivarea rămân în jurnal.”] Cheile sunt ale serverului (`core/uc_admin.MOTIVE_SUSPENDARE`, CHECK-ul din bază); serverul refuză
// orice altă valoare. Cinci opțiuni -> butoane alăturate, nimic ales din oficiu (clasa 676: lista scurtă nu e listă derulantă).
export const MOTIVE_SUSPENDARE = [
  ["neplata", "Neplată"],
  ["cerere_cabinet", "La cererea cabinetului"],
  ["incalcare_termeni", "Încălcarea termenilor"],
  ["securitate", "Acces suspect / securitate"],
  ["autoritate", "La cererea unei autorități"],
];

// confirmarea suspendării, arătată de lista redesenată după închiderea ferestrei de suspendare (`nav.inapoi` o redesenează)
let _mesajUrmator = null;

// [17.5-Z25, AC1034 pct.4] filtrele listei; «nou» și «fără activitate» se socotesc pe 30 de zile
const _zile = (v) => (v ? (Date.now() - new Date(v).getTime()) / 86400000 : Infinity);
let _filtru = "toate";
const FILTRE = [["toate", "Toate", () => true], ["nou", "Noi", (c) => _zile(c.creat_la) <= 30], ["activ", "Active", (c) => c.activ && _zile(c.ultima_activitate) <= 30],
  ["inactiv", "Fără activitate", (c) => c.activ && _zile(c.ultima_activitate) > 30], ["restant", "Restante", (c) => c.restante > 0], ["gratuit", "Gratuite", (c) => c.gratuit],
  ["suspendat", "Suspendate", (c) => !c.activ], ["test", "De test", (c) => c.de_test]];

export async function randeazaAdminActivitate(corp, nav) {
  const f = corp.closest(".fereastra");
  if (f) f.classList.add("fer-larg-simplu");
  corp.innerHTML = `<p class="ecran-nota">Se încarcă...</p>`;
  const m = _mesajUrmator;
  _mesajUrmator = null;
  await randeaza(corp, nav, m);
}

// [lotul 13, 644 b] „«Angajați» în bară și pe cabinet înseamnă conturile de utilizator, nu salariați: eticheta devine «utilizatori».”
function cifreCabinet(c) {
  return `${cate(c.nr_firme ?? 0, "firmă", "firme")} · ${cate(c.nr_utilizatori ?? 0, "utilizator", "utilizatori")} · ${cate(c.nr_facturi ?? 0, "factură emisă", "facturi emise")} · ${cate(c.nr_declaratii ?? 0, "declarație depusă", "declarații depuse")} · ${cate(c.nr_recomandari ?? 0, "recomandare", "recomandări")}`;
}

function stareSuspendare(c) {
  if (c.activ) return "";
  const motiv = c.motiv_suspendare ? `· motivul: ${esc(c.motiv_suspendare)}` : "· motivul nu s-a înregistrat";
  const din = c.suspendat_la ? ` · din ${dataRo(c.suspendat_la, "cu_ora")}` : "";
  return `<div class="pf-frand-sub ac-suspendat">Suspendat ${motiv}${din}</div>`;
}

async function randeaza(corp, nav, mesajOk) {
  if (nav && nav.setInapoi) nav.setInapoi(undefined);
  let cabinete = [];
  try {
    const r = await api.get("/admin/activitate/cabinete");
    cabinete = (r && r.cabinete) || [];
  } catch {
    corp.innerHTML = `<p class="ecran-nota">Nu s-a putut încărca activitatea.</p>`;
    return;
  }
  if (!cabinete.length) {
    corp.innerHTML = `
      <h2 class="pf-titlu">Activitate cabinete ${semnAjutor("F109")}</h2>
      <div class="stare-goala">Niciun cabinet încă. Apar automat aici când se înregistrează primul (self-service).</div>`;
    return;
  }

  // [lotul 13, 674 / 675] fiecare rând are aceleași două butoane, în aceeași ordine: „Fișa” (fereastră nouă — 673) și „Suspendă” /
  // „Reactivează”; textul rândului nu mai e o acțiune pe care se dă clic
  const randuri = cabinete.map((c, i) => {
    const stare = (c.activ ? "" : `<span class="mig-stare mig-rosu">suspendat</span>`)
      + (c.de_test ? `<span class="mig-stare mig-gri" title="Cabinet de test: alerta de acces anormal nu-l semnalează">de test</span>` : "");   // [715.1, 14.3]
    const cls = c.activ ? "buton-sters" : "buton-secundar";   // Suspendă (ștergere de acces) / Reactivează
    return `
      <div class="pf-frand" data-zebra="${i % 2}" data-cabinet="${c.id}">
        <div class="pf-frand-text">
          <div class="pf-frand-nume">${esc(c.nume || "—")}</div>
          <div class="pf-frand-sub">${cifreCabinet(c)} · ultima activitate: ${dataRo(c.ultima_activitate, "cu_ora")}${c.creat_la ? ` · creat: ${dataRo(c.creat_la, "cu_ora")}${c.cale ? ` (${esc(c.cale)})` : ""}` : ""}</div>
          ${stareSuspendare(c)}
        </div>
        ${stare}
        <button class="buton-secundar" data-fisa="${i}" style="margin-left:10px" data-fara-actiune="deschide fișa cabinetului (citire)">Fișa</button>
        <button class="buton-secundar" data-de-test="${i}" style="margin-left:8px" data-actiune="POST /admin/cabinete/{firm_id}/de-test">${c.de_test ? "Scoate marcajul de test" : "Marchează ca test"}</button>
        <button class="${cls}" data-toggle="${i}" style="margin-left:8px"
          data-actiune="${c.activ ? "POST /admin/cabinete/{firm_id}/suspenda" : "POST /admin/cabinete/{firm_id}/reactiveaza"}">${c.activ ? "Suspendă" : "Reactivează"}</button>
      </div>`;
  }).join("");

  // [17.5-L23, AC771] lista poartă numele cardului și al traseului («Activitate cabinete»), cu semnul de ajutor al ferestrei
  corp.innerHTML = `
    <h2 class="pf-titlu">Activitate cabinete ${semnAjutor("F109")}</h2>
    <div class="rezumat-fix">
      <div class="fa-actiuni"><button class="buton-secundar" id="ac-anaf" data-fara-actiune="deschide starea ANAF a cabinetelor">Starea ANAF</button></div>
      <div class="rap-tabs" role="group" aria-label="Filtru">${FILTRE.map(([k, t, fn]) => `<button type="button" class="rap-tab" aria-pressed="false" data-filtru="${k}" data-fara-actiune="filtru al listei">${t} <b>${cabinete.filter(fn).length}</b></button>`).join("")}</div>
      <label class="camp" style="max-width:340px;margin-bottom:10px"><span class="camp-eticheta">Caută cabinet</span><input type="text" id="ac-cauta" class="camp-input" placeholder="nume cabinet"></label>
      <div id="ac-mesaj"></div>
    </div>
    <div class="pf-lista zebra-lista" id="ac-lista" data-zona-derulare>${randuri}</div>
    <p class="stare-goala" id="ac-gol" hidden>Niciun cabinet la acest filtru.</p>
  `;
  if (mesajOk) arataMesaj(corp.querySelector("#ac-mesaj"), mesajOk, "ok");

  // [ac_cauta] căutarea și filtrul ales se combină; filtrul rămâne la revenirea din fișă
  const filtreaza = () => {
    const q = corp.querySelector("#ac-cauta").value.trim().toLowerCase(), fn = FILTRE.find((f) => f[0] === _filtru)[2];
    let n = 0;
    corp.querySelectorAll("#ac-lista .pf-frand").forEach((rand, i) => {
      const da = fn(cabinete[i]) && (!q || (cabinete[i].nume || "").toLowerCase().includes(q));
      rand.style.display = da ? "" : "none";
      if (da) { rand.dataset.zebra = String(n % 2); n += 1; }
    });
    corp.querySelectorAll("[data-filtru]").forEach((b) => { const da = b.dataset.filtru === _filtru; b.classList.toggle("rap-tab-activ", da); b.setAttribute("aria-pressed", String(da)); });
    corp.querySelector("#ac-gol").hidden = n > 0;
  };
  corp.querySelector("#ac-cauta").addEventListener("input", filtreaza);
  corp.querySelectorAll("[data-filtru]").forEach((b) => b.addEventListener("click", () => { _filtru = b.dataset.filtru; filtreaza(); }));
  corp.querySelector("#ac-anaf").addEventListener("click", () => nav.deschide("Starea ANAF", ecranAnaf, { lat: "larg" }));
  filtreaza();
  // [lotul 13, 673] fișa cabinetului e o acțiune din fereastră: fereastră nouă, nu un bloc desfăcut sub listă
  corp.querySelectorAll("#ac-lista [data-fisa]").forEach((b) => b.addEventListener("click", () => {
    const c = cabinete[Number(b.dataset.fisa)];
    nav.deschide(`Fișa cabinetului ${c.nume || ""}`, (corpF) => deschideFisa(corpF, nav, c), { lat: "larg" });
  }));

  // [715.1, comanda 14.3] marcajul „cabinet de test”: excepția alertei de acces urmează marcajul, nu numele cabinetului
  corp.querySelectorAll("#ac-lista [data-de-test]").forEach((btn) => btn.addEventListener("click", (ev) => {
    ev.stopPropagation();
    const c = cabinete[Number(btn.dataset.deTest)];
    const nou = !c.de_test;
    confirmaCaseta(btn.parentElement || btn, nou
      ? `Marchezi „${esc(c.nume)}” ca cabinet de test? Alerta de acces anormal nu-l va mai semnala.`
      : `Scoți marcajul de test de la „${esc(c.nume)}”? Alerta de acces anormal îl va semnala din nou.`, async () => {
      try {
        await api.post(`/admin/cabinete/${c.id}/de-test`, { de_test: nou });
        corp.innerHTML = `<p class="ecran-nota">Se actualizează...</p>`;
        await randeaza(corp, nav, nou ? `Cabinetul „${c.nume}” e marcat ca test.` : `Marcajul de test a fost scos de la „${c.nume}”.`);
      } catch (e) {
        arataMesaj(corp.querySelector("#ac-mesaj"), (e && e.mesaj) || "Marcajul nu s-a putut schimba.", "eroare");
      }
    }, { textOk: nou ? "Marchează" : "Scoate marcajul" });
  }));
  corp.querySelectorAll("#ac-lista [data-toggle]").forEach((btn) => {
    btn.addEventListener("click", (ev) => {
      ev.stopPropagation();
      const c = cabinete[Number(btn.dataset.toggle)];
      if (c.activ) {
        // [645] suspendarea cere motivul: fereastră nouă, centrată (673), nu o întrebare pe rând
        nav.deschide(`Suspendă cabinetul ${c.nume || ""}`, (corpS) => formularSuspendare(corpS, c, (m) => {
          _mesajUrmator = m;
          nav.inapoi();
        }));
        return;
      }
      confirmaCaseta(btn.parentElement || btn, `Reactivezi accesul cabinetului „${esc(c.nume)}”? Logarea cu parola și cu linkul de logare merg din nou.`, async () => {  // audit_cab_lot2_v1
        try {
          await api.post(`/admin/cabinete/${c.id}/reactiveaza`, {});
          corp.innerHTML = `<p class="ecran-nota">Se actualizează...</p>`;
          await randeaza(corp, nav, `Cabinetul „${c.nume}” e activ din nou; reactivarea e în jurnalul lui.`);
        } catch (e) {
          arataMesaj(corp.querySelector("#ac-mesaj"), (e && e.mesaj) || "Cabinetul nu s-a putut reactiva.", "eroare");
        }
      }, { textOk: "Reactivează" });
    });
  });
}

// [645] fereastra suspendării: motivul (obligatoriu, butoane alăturate), nota internă (opțională), acțiunea jos
function formularSuspendare(corp, c, dupa) {
  let motiv = null;
  // [17.5-L23, AC771] formularul (`data-formular`) e al butonului «Suspendă accesul»: fără motiv ales, bara îl arată inactiv, cu «Completează: Motivul suspendării»
  corp.innerHTML = `<div data-formular>
    <h2 class="pf-titlu">Suspendă cabinetul ${semnAjutor("F109")}</h2>
    <p class="pf-intro"><b>${esc(c.nume || "")}</b> — cabinetul vede motivul la logare; administratorii lui primesc un email cu același motiv.</p>
    <fieldset class="camp" id="sus-motiv" style="border:0;padding:0;margin:0 0 12px">
      <legend class="camp-eticheta">Motivul suspendării<span class="oblig">*</span></legend>
      <div role="group" aria-label="Motivul suspendării" style="display:flex;flex-wrap:wrap;gap:8px">
        ${MOTIVE_SUSPENDARE.map(([k, t]) => `<button type="button" class="buton-secundar" data-motiv="${k}" aria-pressed="false" data-fara-actiune="alegerea motivului, în formular">${t}</button>`).join("")}
      </div>
    </fieldset>
    <div class="camp" style="margin-bottom:10px"><label for="sus-nota" class="camp-eticheta">Notă internă (opțional — n-o vede cabinetul)</label>
      <textarea class="camp-input" id="sus-nota" rows="3" maxlength="1000" style="resize:vertical;min-height:70px"></textarea></div>
    <div class="bara-fixa">
      <button class="buton-sters" id="sus-trimite" data-actiune-principala data-actiune="POST /admin/cabinete/{firm_id}/suspenda">Suspendă accesul</button>
      <div id="sus-msg"></div>
    </div></div>`;
  corp.querySelectorAll("[data-motiv]").forEach((b) => b.addEventListener("click", () => {
    motiv = b.dataset.motiv;
    corp.querySelectorAll("[data-motiv]").forEach((x) => {
      const ales = x === b;
      x.classList.toggle("buton-activ", ales);
      x.setAttribute("aria-pressed", String(ales));
    });
    corp.querySelector("#sus-msg").innerHTML = "";
  }));
  const b = corp.querySelector("#sus-trimite");
  b.addEventListener("click", () => {
    const msg = corp.querySelector("#sus-msg");
    if (!motiv) { arataMesaj(msg, "Alege motivul suspendării.", "eroare"); return; }
    const eticheta = (MOTIVE_SUSPENDARE.find((m) => m[0] === motiv) || [])[1] || "";
    confirmaCaseta(b, `Suspenzi accesul cabinetului „${esc(c.nume)}” (motivul: ${esc(eticheta.toLowerCase())})? Logarea se taie imediat, datele rămân.`, async () => {
      try {
        const r = await api.post(`/admin/cabinete/${c.id}/suspenda`, { motiv, nota_interna: corp.querySelector("#sus-nota").value.trim() || null });
        const em = r.destinatari ? ` Emailul cu motivul a plecat la ${cate(r.emailuri_trimise, "administrator", "administratori")} din ${r.destinatari}.`
          : " Cabinetul nu are niciun administrator activ cu email: emailul nu a plecat.";
        await dupa(`Cabinetul „${c.nume}” e suspendat (motivul: ${r.motiv}).${em}`);
      } catch (e) { arataRefuzul(corp, e, msg, { campuri: { motiv: "sus-motiv", nota_interna: "sus-nota" } }); }
    }, { textOk: "Suspendă" });
  });
}

// [645] jurnalul suspendărilor: cine, când, motivul, nota internă (o vede numai Admin iConta), reactivarea
function htmlSuspendari(lst) {
  if (!lst.length) return "";
  const rand = (s) => `<tr><td>${s.suspendat_la ? dataRo(s.suspendat_la, "cu_ora") : "dată neînregistrată"}</td><td>${esc(s.suspendat_de || "—")}</td>
    <td>${esc(s.motiv_suspendare || "neînregistrat (suspendare de dinainte de jurnal)")}</td><td>${esc(s.nota_interna || "—")}</td>
    <td>${s.reactivat_la ? `${dataRo(s.reactivat_la, "cu_ora")}${s.reactivat_de ? " · " + esc(s.reactivat_de) : ""}` : "încă suspendat"}</td></tr>`;
  return `<h3 class="pf-subtitlu" style="margin-top:14px">Suspendări</h3>
    <table class="fd-tabel" id="ac-suspendari"><thead><tr><th>Suspendat la</th><th>De</th><th>Motivul</th><th>Notă internă</th><th>Reactivat</th></tr></thead>
    <tbody>${lst.map(rand).join("")}</tbody></table>`;
}

// [17.5-Z25, AC1034] fișa cabinetului: tot ce ține de administrarea lui, nimic contabil al firmelor. Utilizatorii apar numai cu codul.
const _data = (v) => (v && /^\d{4}-\d\d-\d\dT/.test(v) ? dataRo(v, "cu_ora") : v && /^\d{4}-\d\d-\d\d$/.test(v) ? dataRo(v) : esc(v || "—"));
const _rand = (e, v) => `<tr><td>${esc(e)}</td><td>${v}</td></tr>`;
const _sectiune = (titlu, html) => `<h3 class="pf-subtitlu" style="margin-top:14px">${titlu}</h3>${html}`;

async function deschideFisa(corp, nav, cabinet, mesajOk) {
  corp.innerHTML = `<p class="ecran-nota">Se încarcă fișa...</p>`;
  let d, suspendari;
  try {
    const [f, a] = await Promise.all([api.get(`/admin/cabinete/${cabinet.id}/fisa`), api.get(`/admin/activitate/cabinet/${cabinet.id}`)]);
    d = f; suspendari = (a && a.suspendari) || [];
  } catch (e) {
    corp.innerHTML = `<div class="ecran-nota">Fișa nu s-a putut încărca${e && e.mesaj ? ": " + esc(e.mesaj) : "."} Reîncearcă.</div>`;
    return;
  }
  const c = d.cabinet, f = d.folosire, ab = d.abonament, an = d.anaf, ai = d.ai;
  const inreg = d.inregistrare.campuri.map((x) => `<tr><td>${esc(x.eticheta)}</td><td>${esc(x.atunci)}</td><td>${x.acum ? esc(x.acum) : "neschimbat"}</td></tr>`).join("");
  const spv = { neconectat: "neconectat", deconectat: "deconectat — cabinetul trebuie să se reconecteze", conectat: "conectat" }[an.stare];
  corp.innerHTML = `
    <div class="rezumat-fix"><h2 class="pf-titlu">Fișa cabinetului</h2>
    <p class="pf-frand-sub"><b>${esc(c.nume || "")}</b> · ${c.activ ? "activ" : "suspendat"}${c.de_test ? " · de test" : ""} · creat ${_data(c.creat_la)}</p>
    <div class="fa-actiuni">
      <button class="buton-secundar" id="fc-jurnal" data-fara-actiune="deschide jurnalul cabinetului">Jurnal</button>
      <button class="buton-secundar" id="fc-gratuitate" data-fara-actiune="deschide gratuitatea și tariful">Gratuitate și tarif</button>
      <button class="buton-secundar" id="fc-note" data-fara-actiune="deschide notele interne">Note interne (${d.note.length})</button>
      <button class="buton-secundar" id="fc-anunt" data-fara-actiune="deschide formularul anunțului"${c.activ ? "" : atributeInactiv("Cabinetul este suspendat: nu intră în aplicație.")}>Anunț</button>
      <button class="buton-secundar" id="fc-suport" data-fara-actiune="deschide vederea de suport"${c.activ ? "" : atributeInactiv("Cabinetul este suspendat: nu poate da acordul.")}>Vedere de suport</button>
    </div>
    <div id="fc-mesaj"></div></div>
    <div data-zona-derulare id="fc-sectiuni">
    ${_sectiune("Folosire", `<table class="fd-tabel ac-fisa"><tbody>
      ${_rand("Firme active", String(f.firme_active))}${_rand("Firme inactive", String(f.firme_inactive))}
      ${_rand("Ultima activitate", _data(f.ultima_activitate))}${_rand("Ultima intrare în cont", _data(f.ultima_intrare))}
      ${_rand("Documente citite de AI, luna aceasta", String(f.documente_ai))}
      ${_rand("Venit AI, luna aceasta", bani(ai.venit_lei) + " lei")}
      ${_rand("Cost AI, luna aceasta", cantitate(Number(ai.cost_usd)) + " USD" + (ai.necunoscute ? ` (${cate(ai.necunoscute, "apel", "apeluri")} fără cost cunoscut)` : ""))}</tbody></table>`)}
    ${_sectiune("Abonament", `<table class="fd-tabel ac-fisa"><tbody>
      ${_rand("Factura lunii viitoare, la starea de azi", ab.se_factureaza ? bani(ab.urmatoarea) + " lei" : "nu se facturează")}
      ${_rand("Gratuitate", ab.gratuit ? (ab.gratuit.pana_la ? "până la " + dataRo(ab.gratuit.pana_la) : "fără termen") : "nu")}
      ${_rand("Restanțe", ab.restante ? `${cate(ab.restante, "factură", "facturi")}, ${bani(ab.rest_lei)} lei` : "niciuna")}</tbody></table>`)}
    ${_sectiune("ANAF", `<table class="fd-tabel ac-fisa"><tbody>
      ${_rand("SPV", spv + (an.expira ? `, până la ${_data(an.expira)}` : ""))}
      ${_rand("Firme cu drept în SPV", String(an.cu_drept))}${_rand("Firme fără drept în SPV", String(an.fara_drept))}
      ${_rand("Ultima citire reușită", _data(an.ultima))}
      ${_rand("e-Factura, ultimele 30 de zile", `${cate(an.efactura.trimise, "trimisă", "trimise")} · ${cate(an.efactura.respinse, "respinsă", "respinse")} · ${an.efactura.erori} cu eroare`)}</tbody></table>`)}
    ${_sectiune("Utilizatori", d.utilizatori.length ? `<table class="fd-tabel ac-fisa"><thead><tr><th>Utilizator</th><th>Ultima intrare</th><th>Acces</th></tr></thead><tbody>
      ${d.utilizatori.map((u, i) => `<tr><td>${esc(u.cod)} · ${esc(u.rol)}</td><td>${_data(u.intrat)}</td>
        <td><button class="buton-secundar buton-mic" data-reset="${i}" data-actiune="POST /admin/cabinete/{firm_id}/utilizatori/{uid}/resetare">Resetează</button></td></tr>`).join("")}</tbody></table>`
      : `<div class="stare-goala">Cabinetul nu are utilizatori activi.</div>`) + (d.dezactivati ? `<p class="tip-desc">și ${cate(d.dezactivati, "cont dezactivat", "conturi dezactivate")}</p>` : "")}
    ${_sectiune("Date de înregistrare", `<table class="fd-tabel ac-fisa"><thead><tr><th>Câmp</th><th>La înscriere</th><th>Acum</th></tr></thead><tbody>${inreg}</tbody></table>
      <table class="fd-tabel ac-fisa" style="margin-top:8px"><tbody>${d.inregistrare.fapte.map((x) => _rand(x.eticheta, _data(x.valoare))).join("")}</tbody></table>
      <button class="buton-secundar buton-mic" id="fc-dpa" data-actiune="GET /admin/dpa/{cabinet_id}/pdf"${d.inregistrare.dpa_acceptat ? "" : atributeInactiv("Cabinetul nu a acceptat încă acordul de prelucrare.")}>Descarcă acordul de prelucrare (PDF)</button>`)}
    ${_sectiune("Sesizări", d.sesizari.length ? `<table class="fd-tabel ac-fisa"><thead><tr><th>Data</th><th>Subiect</th><th>Stare</th></tr></thead><tbody>
      ${d.sesizari.map((s) => `<tr><td>${_data(s.creat_la)}</td><td>${esc(s.subiect || "—")}</td><td>${esc(s.stare || "—")}</td></tr>`).join("")}</tbody></table>`
      : `<div class="stare-goala">Cabinetul nu a trimis nicio sesizare.</div>`)}
    ${htmlSuspendari(suspendari)}
    </div>`;
  const msg = corp.querySelector("#fc-mesaj");
  if (mesajOk) arataMesaj(msg, mesajOk, "ok");
    corp.querySelector("#fc-jurnal").addEventListener("click", () =>
    nav.deschide(`Jurnalul cabinetului ${c.nume || ""}`, (x) => randeazaJurnalActiuni(x, nav, { nivel: "cabinet", cabinetId: c.id }), { lat: "larg" }));
  corp.querySelector("#fc-gratuitate").addEventListener("click", () =>
    nav.deschide(`Gratuitate și tarif: ${c.nume || ""}`, (x) => ecranGratuitate(x, nav, { id: c.id, nume: c.nume }), { lat: "larg" }));
  if (c.activ) {
    corp.querySelector("#fc-anunt").addEventListener("click", () => nav.deschide(`Anunț: ${c.nume || ""}`, (x) => ecranAnunt(x, c)));
    corp.querySelector("#fc-suport").addEventListener("click", () => nav.deschide(`Vedere de suport: ${c.nume || ""}`, (x) => ecranSuportAdmin(x, c)));
  }
  // [17.5-Z28, P8, AC1057] exemplarul acceptat al acordului de prelucrare, pentru administratorul platformei
  const _dpa = corp.querySelector("#fc-dpa");
  if (_dpa) _dpa.addEventListener("click", async () => {
    try { await descarca(`/admin/dpa/${c.id}/pdf`, `acord_prelucrare_cabinet_${c.id}.pdf`); }
    catch (e) { arataMesaj(msg, (e && e.mesaj) || "Acordul nu s-a putut descărca.", "eroare"); }
  });
  corp.querySelectorAll("[data-reset]").forEach((b) => b.addEventListener("click", () => {
    const u = d.utilizatori[Number(b.dataset.reset)];
    confirmaCaseta(b.parentElement, `Trimiți utilizatorului ${esc(u.cod)} linkul pentru o parolă nouă? Pleacă pe emailul lui și e valabil 60 de minute.`, async () => {
      try { await api.post(`/admin/cabinete/${c.id}/utilizatori/${u.id}/resetare`, {}); arataMesaj(msg, `Linkul a fost cerut pentru ${u.cod}.`, "ok"); }
      catch (e) { arataMesaj(msg, (e && e.mesaj) || "Linkul nu s-a putut trimite.", "eroare"); }
    }, { textOk: "Trimite linkul" });
  }));
  corp.querySelector("#fc-note").addEventListener("click", () => nav.deschide(`Note interne: ${c.nume || ""}`, (x) => ecranNote(x, c)));
}

// [pct.3] anunțul către un singur cabinet: același drum și aceeași listă de trimiteri ca în Admin › Anunțuri
function ecranAnunt(corp, c) {
  corp.innerHTML = `<div data-formular><h2 class="pf-titlu">Anunț</h2><p class="pf-intro">Îl vede numai ${esc(c.nume || "")}, la următoarea intrare în aplicație.</p>
    <div class="camp"><label for="fa-anunt" class="camp-eticheta">Mesaj<span class="oblig">*</span></label><textarea class="camp-input" id="fa-anunt" rows="5" style="resize:vertical"></textarea></div>
    <div class="bara-fixa"><button class="buton-primar" id="fa-anunt-ok" data-actiune-principala data-actiune="POST /admin/anunturi">Trimite anunțul</button><div id="fa-anunt-msg"></div></div></div>`;
  const camp = corp.querySelector("#fa-anunt"), msg = corp.querySelector("#fa-anunt-msg");
  corp.querySelector("#fa-anunt-ok").addEventListener("click", async (e) => {
    const b = e.currentTarget; b.disabled = true;
    try { await api.post("/admin/anunturi", { mesaj: camp.value.trim(), segment: "cabinete", cabinet_ids: [c.id] }); camp.value = ""; arataMesaj(msg, "Anunțul este trimis.", "ok"); }
    catch (er) { arataRefuzul(corp, er, msg, { campuri: { mesaj: "fa-anunt" } }); } finally { b.disabled = false; }
  });
}

// [pct.6] vederea de suport: cerere cu motiv → acordul șefului (24 de ore) → filă separată, numai în citire
async function ecranSuportAdmin(corp, c, mesajOk) {
  let s;
  try { s = (await api.get(`/admin/cabinete/${c.id}/fisa`)).suport; }
  catch (e) { corp.innerHTML = `<p class="ecran-nota">${esc((e && e.mesaj) || "Starea nu s-a putut citi.")}</p>`; return; }
  const text = !s ? "Vezi aplicația cabinetului așa cum o vede șeful lui, fără să poți modifica nimic. Șeful primește cererea și își dă acordul pentru 24 de ore."
    : s.stare === "asteapta" ? `Cererea din ${dataRo(s.cerut_la, "cu_ora")} așteaptă acordul cabinetului.` : `Acordul este dat până la ${dataRo(s.expira_la, "cu_ora")}.`;
  corp.innerHTML = `<div data-formular><h2 class="pf-titlu">Vedere de suport</h2><p class="pf-intro">${text}</p>${s ? `<p>Motivul: ${esc(s.motiv)}</p>`
    : `<div class="camp"><label for="su-motiv" class="camp-eticheta">Motivul, îl vede cabinetul<span class="oblig">*</span></label><textarea class="camp-input" id="su-motiv" rows="3" maxlength="300" style="resize:vertical"></textarea></div>`}
    <div class="fa-actiuni">${!s ? `<button class="buton-primar" id="su-cere" data-actiune="POST /admin/cabinete/{firm_id}/suport">Cere acordul</button>`
    : `<button class="buton-primar" id="su-deschide" data-actiune="POST /admin/cabinete/{firm_id}/suport/deschide"${s.stare === "aprobat" ? "" : atributeInactiv("Așteaptă acordul cabinetului.")}>Deschide vederea</button>
       <button class="buton-secundar" id="su-inchide" data-actiune="POST /admin/cabinete/{firm_id}/suport/inchide">${s.stare === "aprobat" ? "Închide accesul" : "Retrage cererea"}</button>`}</div><div id="su-amsg"></div></div>`;
  const msg = corp.querySelector("#su-amsg");
  if (mesajOk) arataMesaj(msg, mesajOk, "ok");
  const leaga = (id, fn) => { const b = corp.querySelector(id); if (b) b.addEventListener("click", async () => { b.disabled = true; try { await fn(); } catch (e) { arataRefuzul(corp, e, msg, { campuri: { motiv: "su-motiv" } }); } finally { b.disabled = false; } }); };
  leaga("#su-cere", async () => { await api.post(`/admin/cabinete/${c.id}/suport`, { motiv: corp.querySelector("#su-motiv").value.trim() }); await ecranSuportAdmin(corp, c, "Cererea a plecat la șeful de cabinet."); });
  leaga("#su-inchide", async () => { await api.post(`/admin/cabinete/${c.id}/suport/inchide`, {}); await ecranSuportAdmin(corp, c, "Accesul este închis."); });
  leaga("#su-deschide", async () => {
    const r = await api.post(`/admin/cabinete/${c.id}/suport/deschide`, {});
    window.open(`/#${new URLSearchParams({ acces: r.token, u: JSON.stringify(r.user) }).toString()}`, "_blank");
    arataMesaj(msg, "Vederea s-a deschis într-o filă nouă. Se închide singură după o oră.", "ok");
  });
}

// [pct.5] starea ANAF a tuturor cabinetelor; e-Factura pe ultimele 30 de zile
const FILTRE_ANAF = [["toate", "Toate", () => true], ["conectat", "SPV activ", (c) => c.stare === "conectat"], ["fara", "Fără SPV", (c) => c.stare !== "conectat"],
  ["respinse", "Cu respingeri", (c) => c.efactura.respinse > 0], ["erori", "Cu erori", (c) => c.erori > 0 || c.efactura.erori > 0]];
async function ecranAnaf(corp) {
  corp.innerHTML = `<p class="ecran-nota">Se încarcă...</p>`;
  let d;
  try { d = (await api.get("/admin/anaf")).cabinete; }
  catch (e) { corp.innerHTML = `<p class="ecran-nota">${esc((e && e.mesaj) || "Starea ANAF nu s-a putut citi.")}</p>`; return; }
  let ales = "toate";
  corp.innerHTML = `<h2 class="pf-titlu">Starea ANAF</h2><p class="pf-intro">Conectarea SPV a cabinetelor și facturile trimise prin e-Factura în ultimele 30 de zile.</p>
    <div class="rap-tabs" role="group" aria-label="Filtru">${FILTRE_ANAF.map(([k, t, fn]) => `<button type="button" class="rap-tab" data-fanaf="${k}" data-fara-actiune="filtru al listei">${t} <b>${d.filter(fn).length}</b></button>`).join("")}</div><div id="aa-lista"></div>`;
  const efactura = (c) => [c.efactura.trimise ? cate(c.efactura.trimise, "trimisă", "trimise") : "nimic trimis", c.efactura.respinse && cate(c.efactura.respinse, "respinsă", "respinse"), c.efactura.erori && `${c.efactura.erori} cu eroare`,
    c.erori && `${cate(c.erori, "firmă", "firme")} cu eroare SPV`, c.fara_drept && `${cate(c.fara_drept, "firmă", "firme")} fără drept SPV`].filter(Boolean).join(", ");
  const TON = { conectat: "ok", deconectat: "eroare", neconectat: "info" };
  const deseneaza = () => {
    corp.querySelectorAll("[data-fanaf]").forEach((b) => { const da = b.dataset.fanaf === ales; b.classList.toggle("rap-tab-activ", da); b.setAttribute("aria-pressed", String(da)); });
    tabelDS(corp.querySelector("#aa-lista"), { gol: "Niciun cabinet la acest filtru.",
      coloane: [{ cheie: "cabinet", titlu: "Cabinet" }, { cheie: "stare", titlu: "SPV", tip: "stare" }, { cheie: "ef", titlu: "e-Factura" }],
      randuri: d.filter(FILTRE_ANAF.find((f) => f[0] === ales)[2]).map((c) => ({ stare: { text: { conectat: "activ", deconectat: "oprit", neconectat: "nu" }[c.stare], ton: TON[c.stare] }, celule: { cabinet: c.cabinet, ef: efactura(c) } })) });
  };
  corp.querySelectorAll("[data-fanaf]").forEach((b) => b.addEventListener("click", () => { ales = b.dataset.fanaf; deseneaza(); }));
  deseneaza();
}

// notele interne despre cabinet: le vede numai administratorul platformei
async function ecranNote(corp, c, mesajOk) {
  let note;
  try { note = (await api.get(`/admin/cabinete/${c.id}/fisa`)).note; }
  catch (e) { corp.innerHTML = `<p class="ecran-nota">${esc((e && e.mesaj) || "Notele nu s-au putut citi.")}</p>`; return; }
  corp.innerHTML = `<div data-formular><h2 class="pf-titlu">Note interne</h2><p class="pf-intro">Cabinetul nu le vede.</p>
    <div class="camp"><label for="fc-nota" class="camp-eticheta">Notă nouă<span class="oblig">*</span></label><textarea class="camp-input" id="fc-nota" rows="3" maxlength="1000" style="resize:vertical"></textarea></div>
    <div class="bara-fixa"><button class="buton-primar" id="fc-nota-ok" data-actiune-principala data-actiune="POST /admin/cabinete/{firm_id}/note">Salvează nota</button><div id="fc-nota-msg"></div></div></div>
    ${note.length ? note.map((n) => `<div class="sol-rand sol-cabinet"><div class="sol-meta">${_data(n.scrisa_la)}</div><div>${esc(n.text)}</div></div>`).join("") : `<div class="stare-goala">Nu ai scris încă nicio notă despre acest cabinet.</div>`}`;
  const msg = corp.querySelector("#fc-nota-msg");
  if (mesajOk) arataMesaj(msg, mesajOk, "ok");
  corp.querySelector("#fc-nota-ok").addEventListener("click", async () => {
    try { await api.post(`/admin/cabinete/${c.id}/note`, { nota: corp.querySelector("#fc-nota").value.trim() }); await ecranNote(corp, c, "Nota e salvată."); }
    catch (e) { arataRefuzul(corp, e, msg, { campuri: { nota: "fc-nota" } }); }
  });
}
