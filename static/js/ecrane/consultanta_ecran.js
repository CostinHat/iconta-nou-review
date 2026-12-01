// consultanta_ecran.js — [17.5-F5, funcția 502] fereastra «Consultanță fiscală» a firmei: cinci rânduri, M1–M5, în ordinea fixă.
// Fiecare rând: numele, starea exactă (pastila), motivul sau datele lipsă cu locul completării, suma în lei cu sensul ei și perioada; la
// «Detalii»: pașii de calcul, ipotezele, condițiile, temeiul (act, articol, citat scurt, data de aplicare) și ce poate face contabilul.
// Fereastra doar citește (`GET /tenants/{id}/consultanta-fiscala`): nimic nu se scrie, nimic nu se trimite.

import { api, esc, bani, baniSemn, dataRo, arataMesaj, semnAjutor, ALEGE } from "../api.js?v=d70216bf9f";

const TON = { "Se aplică": "ok", "Nu se aplică": "info", "Lipsesc date": "avertisment", "Lipsesc date — temei neverificat": "eroare" };
const REGIM = { micro: "microîntreprindere", profit: "impozit pe profit" };

function lista(titlu, elemente, fn = (x) => esc(x)) {
  if (!elemente || !elemente.length) return "";
  return `<h4 class="cs-det-titlu">${esc(titlu)}</h4><ul class="cs-det-lista">${elemente.map((x) => `<li>${fn(x)}</li>`).join("")}</ul>`;
}

// [17.5-F12, contractele 502.1–502.4] dosarul documentat al măsurii, în «Detalii»: câmpurile `#cs-m<n>-…` (pe cheia stabilă a persoanei sau a
// activului, fără CNP în pagină), simularea calculată de server cu funcția contractului (`GET …/consultanta-fiscala?dosar=`), fără nicio scriere.
// Un câmp gol rămâne necunoscut, nu zero.
const DA_NU_NECUNOSCUT = [["da", "Da"], ["nu", "Nu"], ["necunoscut", "Necunoscut"]];
// fiecare listă pornește cu „— alege —” (nimic precompletat; golul = necunoscut), iar lista scurtă se arată ca butoane alăturate (`data-butoane`, 676)
function sel(id, optiuni, eticheta) {
  return `<label class="camp"><span class="camp-eticheta">${esc(eticheta)}</span><select id="${esc(id)}" class="camp-input" data-butoane="">${ALEGE}${optiuni.map(([v, l]) => `<option value="${esc(v)}">${esc(l)}</option>`).join("")}</select></label>`;
}
function nr(id, eticheta, pas = "0.01") {
  return `<label class="camp"><span class="camp-eticheta">${esc(eticheta)}</span><input type="number" step="${pas}" id="${esc(id)}" class="camp-input"></label>`;
}
function txt(id, eticheta) {
  return `<label class="camp"><span class="camp-eticheta">${esc(eticheta)}</span><input type="text" id="${esc(id)}" class="camp-input" autocomplete="off"></label>`;
}
function formularDosar(cod, c) {
  if (cod === "M1") {
    return nr("cs-m1-buget", "Bugetul simulării (lei, din profitul liber)") + (c.asociati || []).filter((a) => a.fel === "PF").map((a) => `
      <fieldset class="cs-dosar-persoana"><legend>${esc(a.nume)} · ${esc(a.procent)}%</legend><div class="grila-campuri">
        ${nr("cs-m1-venituri-" + a.cheie, "Venituri eligibile CASS din anul simulării (lei, art. 155 lit. c–h)")}
        ${sel("cs-m1-complet-" + a.cheie, DA_NU_NECUNOSCUT, "Dosarul persoanei e complet")}
        ${sel("cs-m1-cim-" + a.cheie, [["existent", "CIM existent"], ["proiectat", "CIM proiectat"], ["neeligibil", "Neeligibil"], ["necunoscut", "Necunoscut"]], "Contractul de muncă")}
        ${txt("cs-m1-dosar-" + a.cheie, "Referința dosarului")}</div></fieldset>`).join("");
  }
  if (cod === "M2") {
    return `<div class="grila-campuri">${txt("cs-m2-data", "Data acordării (AAAA-LL-ZZ)")}${sel("cs-m2-sector", [["privat", "Angajator privat"], ["public", "Instituție publică"], ["altul", "Alt regim"], ["necunoscut", "Necunoscut"]], "Felul angajatorului")}${txt("cs-m2-act", "Bugetul și acordul aplicabil")}</div>`
      + (c.salariati || []).map((x) => `<fieldset class="cs-dosar-persoana"><legend>${esc(x.nume)}</legend><div class="grila-campuri">
        ${nr("cs-m2-vac-" + x.cheie, "Vouchere propuse (lei)")}${nr("cs-m2-anterior-" + x.cheie, "Acordate anterior în an (lei)")}
        ${nr("cs-m2-zile-" + x.cheie, "Zile de masă eligibile", "1")}${nr("cs-m2-cim-" + x.cheie, "Fracția perioadei eligibile (1 = tot anul)", "0.0001")}
        ${nr("cs-m2-plafon-intern-" + x.cheie, "Dreptul aprobat (lei)")}
        ${sel("cs-m2-drept-" + x.cheie, [["eligibil", "Eligibil"], ["neeligibil", "Neeligibil"], ["necunoscut", "Necunoscut"]], "Dreptul la vouchere")}
        ${txt("cs-m2-doc-" + x.cheie, "Documentele")}</div></fieldset>`).join("");
  }
  if (cod === "M4") {
    return `<div class="grila-campuri">${sel("cs-m4-legate", [["niciuna", "Niciuna confirmată"], ["exista", "Există"], ["necunoscut", "Necunoscut"]], "Întreprinderi legate")}
      ${nr("cs-m4-curs", "Cursul BNR de referință (lei / euro)", "0.0001")}${nr("cs-m4-ca", "Cifra de afaceri proprie cumulată (lei)")}${nr("cs-m4-norma", "Norma anuală a unei PFA / II / IF legate (lei)")}
      ${txt("cs-m4-sursa-proprie", "Sursa datelor proprii (referință și dată)")}</div>
      <fieldset class="cs-dosar-persoana" id="cs-m4-relatii"><legend>Întreprinderea legată L1</legend><div class="grila-campuri">
        ${sel("cs-m4-tip-L1", [["PJ", "Persoană juridică"], ["real", "PFA / II / IF în sistem real"], ["norma", "PFA / II / IF la normă"]], "Felul")}
        ${txt("cs-m4-relatie-L1", "Relația (art. 47 alin. (1¹), litera și faptul)")}${nr("cs-m4-venit-L1", "Venitul ei cumulat (lei)")}${txt("cs-m4-doc-L1", "Documentul (act, dată, emitent)")}</div></fieldset>`;
  }
  if (cod === "M5") {
    return `<div class="grila-campuri">${nr("cs-m5-profit", "Profitul contabil brut cumulat (lei)")}${nr("cs-m5-impozit", "Impozitul pe profit calculat cumulat (lei)")}
      ${nr("cs-m5-scutiri", "Profit deja scutit în perioadă (lei)")}${nr("cs-m5-scutiri-impozit", "Impozit deja scutit în perioadă (lei)")}${txt("cs-m5-ref", "Calculul fiscal (referință, dată)")}</div>`
      + (c.active || []).map((a) => `<fieldset class="cs-dosar-persoana"><legend>${esc(a.denumire)} · ${esc(bani(a.valoare))} lei${a.data_pif ? " · PIF " + esc(dataRo(a.data_pif)) : " · fără PIF"}</legend><div class="grila-campuri">
        ${sel("cs-m5-nou-" + a.cheie, DA_NU_NECUNOSCUT, "Activ nou (nu second-hand)")}${sel("cs-m5-pif-" + a.cheie, DA_NU_NECUNOSCUT, "Pus în funcțiune")}
        ${txt("cs-m5-categorie-" + a.cheie, "Categoria (cod din catalog sau «software»)")}${sel("cs-m5-utilizare-" + a.cheie, DA_NU_NECUNOSCUT, "Utilizare dovedită (lista specială)")}
        ${sel("cs-m5-metoda-" + a.cheie, [["liniara", "Liniară"], ["degresiva", "Degresivă"], ["accelerata", "Accelerată"], ["superaccelerata", "Superaccelerată"]], "Metoda de amortizare")}</div></fieldset>`).join("");
  }
  return "";
}
function citesteDosar(corp, cod, c) {
  const v = (id) => { const e = corp.querySelector("#" + id); return e ? e.value : ""; };
  if (cod === "M1") return { buget: v("cs-m1-buget"), asociati: Object.fromEntries((c.asociati || []).map((a) => [a.cheie, { venituri: v("cs-m1-venituri-" + a.cheie), complet: v("cs-m1-complet-" + a.cheie), cim: v("cs-m1-cim-" + a.cheie) }])) };
  if (cod === "M2") return { data: v("cs-m2-data"), sector: v("cs-m2-sector"), act: v("cs-m2-act"), salariati: Object.fromEntries((c.salariati || []).map((x) => [x.cheie,
    { vac: v("cs-m2-vac-" + x.cheie), anterior: v("cs-m2-anterior-" + x.cheie), zile: v("cs-m2-zile-" + x.cheie), cim: v("cs-m2-cim-" + x.cheie), plafon_intern: v("cs-m2-plafon-intern-" + x.cheie), drept: v("cs-m2-drept-" + x.cheie) }])) };
  if (cod === "M4") return { legate: v("cs-m4-legate"), curs: v("cs-m4-curs"), ca: v("cs-m4-ca"), norma: v("cs-m4-norma"),
    relatii: v("cs-m4-legate") === "exista" ? { L1: { tip: v("cs-m4-tip-L1"), relatie: v("cs-m4-relatie-L1"), venit: v("cs-m4-venit-L1"), doc: v("cs-m4-doc-L1") } } : {} };
  if (cod === "M5") return { profit: v("cs-m5-profit"), impozit: v("cs-m5-impozit"), scutiri_profit: v("cs-m5-scutiri"), scutiri_impozit: v("cs-m5-scutiri-impozit"),
    active: Object.fromEntries((c.active || []).map((a) => [a.cheie, { nou: v("cs-m5-nou-" + a.cheie), pif: v("cs-m5-pif-" + a.cheie), categorie: v("cs-m5-categorie-" + a.cheie), utilizare: v("cs-m5-utilizare-" + a.cheie), metoda: v("cs-m5-metoda-" + a.cheie) }])) };
  return {};
}
function textSimulare(s) {
  if (!s) return "";
  const pers = (s.persoane || []).map((p) => `<li>${esc(p.nume)}: dividende ${esc(baniSemn(p.dividende))} lei · salariu ${p.salariu == null ? "nefezabil" : esc(baniSemn(p.salariu)) + " lei"} · mixt ${p.mixt == null ? "nefezabil" : esc(baniSemn(p.mixt)) + " lei"}</li>`).join("");
  const sal = (s.salariati || []).map((x) => `<li>${esc(x.nume)}: net în numerar ${esc(baniSemn(x.net_a))} lei, brut comparabil ${esc(baniSemn(x.brut_b))} lei (net ${esc(baniSemn(x.net_b))} lei), cost ${esc(baniSemn(x.cost_a))} / ${esc(baniSemn(x.cost_b))} lei, diferență ${esc(baniSemn(x.diferenta))} lei, drept rămas ${esc(baniSemn(x.ramas))} lei</li>`).join("");
  return `<p class="cs-sim-text" data-simulare-stare="${esc(s.stare)}">${esc(s.text)}</p>${(s.nefezabil || []).map((t) => `<p class="cs-sim-text">${esc(t)}</p>`).join("")}${pers || sal ? `<ul class="cs-det-lista">${pers}${sal}</ul>` : ""}<p class="tip-micut">${esc(s.limita || "")}</p>`;
}

function randMasura(m, campuri) {
  const suma = m.suma !== null && m.suma !== undefined
    ? `<p class="cs-suma"><span class="cs-suma-valoare">${esc(baniSemn(m.suma))} lei</span> · ${esc(m.sens || "")}${m.perioada ? ` · ${esc(m.perioada)}` : ""}</p>` : "";
  // M4: plafonul în lei și perioada lui, fiecare într-un singur element (D5)
  const plafon = m.cod === "M4" && m.valori && m.valori.plafon_lei
    ? `<p class="cs-plafon">Plafon: <span data-valoare="plafon_lei">${esc(bani(m.valori.plafon_lei))} lei</span> · <span data-perioada="plafon_lei">${esc(m.perioada || "")}</span></p>` : "";
  const motiv = m.stare !== "Se aplică" && m.motiv ? `<p class="cs-motiv" data-masura-motiv>${esc(m.motiv)}</p>` : "";
  const temei = lista("Temei", m.temei, (t) => `${esc(t.act)}, ${esc(t.articol)}: „${esc(t.citat)}” (${esc(t.aplicare)})`);
  const lipsuri = lista("Ce lipsește și unde se completează", m.lipsuri, (l) => `${esc(l.ce)} — ${esc(l.unde)}`);
  const dosar = ["M1", "M2", "M4", "M5"].includes(m.cod) ? `<h4 class="cs-det-titlu">Dosarul documentat (simulare)</h4>
    <div class="cs-dosar" data-dosar="${esc(m.cod)}">${formularDosar(m.cod, campuri || {})}
      <p><button type="button" class="buton-secundar cs-dosar-calc" data-cod="${esc(m.cod)}" data-fara-actiune="calculează simularea cu dosarul scris; nu scrie nimic">Calculează simularea</button></p>
      <div class="cs-simulare" id="cs-sim-${esc(m.cod)}" aria-live="polite">${textSimulare(m.simulare)}</div></div>` : "";
  const det = [lista("Pașii calculului", m.pasi), lista("Ipoteze", m.ipoteze), lista("Condiții", m.conditii), temei, lipsuri,
    m.ce_poti_face ? `<h4 class="cs-det-titlu">Ce poți face</h4><p class="cs-det-p">${esc(m.ce_poti_face)}</p>` : "", dosar].join("");
  return `<section class="cs-masura" data-masura="${esc(m.cod)}">
    <div class="cs-cap"><span class="cs-nume" data-masura-nume>${esc(m.cod)} · ${esc(m.nume)}</span>
      <span class="ds-pastila cs-stare ds-pastila-${TON[m.stare] || "info"}" data-masura-stare>${esc(m.stare)}</span></div>
    ${motiv}${suma}${plafon}
    ${det ? `<p class="cs-det-rand"><button type="button" class="buton-secundar cs-det-btn" aria-expanded="false" data-fara-actiune="arată detaliile măsurii; nu scrie nimic">Detalii</button></p>
    <div class="cs-detalii" hidden>${det}</div>` : ""}
  </section>`;
}

// [17.5-F6, BB] cele cinci rânduri sunt detaliile măsurilor, nu o listă de înregistrări: `data-fara-piesa` le ține în afara piesei de listă (care,
// la lățimi de peste 900 px, le-ar fi făcut tabel DS, iar tabelul ar fi adus în bară exportul PDF de rezervă: fereastra de consultare n-are buton principal)
// [17.5-F6, pct.6 (502)] data calculului se alege în fereastră: fiecare schimbare cere măsurile la data aleasă (`?data=AAAA-LL-ZZ`), iar
// fereastra arată data primită de la server; implicit, ziua de azi a serverului
export async function ecranConsultanta(corp, nav, t, data = "") {
  corp.innerHTML = `<h2 class="pf-titlu">Consultanță fiscală ${semnAjutor("F276")}</h2><p class="ecran-nota">Se calculează măsurile…</p>`;
  let r;
  try {
    r = await api.get(`/tenants/${t.id}/consultanta-fiscala${data ? `?data=${encodeURIComponent(data)}` : ""}`);
  } catch (e) {
    corp.innerHTML = `<h2 class="pf-titlu">Consultanță fiscală ${semnAjutor("F276")}</h2><div id="cs-mesaj"></div>`;
    arataMesaj(corp.querySelector("#cs-mesaj"), (e && e.mesaj) || "Măsurile nu s-au putut calcula.", "eroare");
    return;
  }
  corp.innerHTML = `<h2 class="pf-titlu">Consultanță fiscală ${semnAjutor("F276")}</h2>
    <p class="pf-intro">${esc(REGIM[r.firma.regim] || r.firma.regim || "regim necompletat")} · datele firmei la <span id="cs-data-afisata">${esc(dataRo(r.data))}</span></p>
    <div class="pf-frand"><div class="camp"><label class="camp-eticheta" for="cs-data">Data calculului</label><input type="date" id="cs-data" class="camp-input" value="${esc(r.data)}"></div></div>
    <div class="cs-masuri" data-fara-piesa>${r.masuri.map((m) => randMasura(m, r.dosar_campuri)).join("")}</div>
    <p class="cs-fraza">${esc(r.fraza)}</p>`;
  corp.querySelectorAll(".cs-det-btn").forEach((b) => b.addEventListener("click", () => {
    const d = b.closest(".cs-masura").querySelector(".cs-detalii");
    d.hidden = !d.hidden;
    b.setAttribute("aria-expanded", String(!d.hidden));
    b.textContent = d.hidden ? "Detalii" : "Ascunde detaliile";
  }));
  // [17.5-F12] simularea unei măsuri cu dosarul ei: serverul calculează (aceeași funcție ca API-ul), fereastra arată rezultatul sub formular
  corp.querySelectorAll(".cs-dosar-calc").forEach((b) => b.addEventListener("click", async () => {
    const cod = b.dataset.cod, zona = corp.querySelector("#cs-sim-" + cod);
    const dos = { [cod]: citesteDosar(corp, cod, r.dosar_campuri || {}) };
    try {
      const x = await api.get(`/tenants/${t.id}/consultanta-fiscala?data=${encodeURIComponent(r.data)}&dosar=${encodeURIComponent(JSON.stringify(dos))}`);
      const m = (x.masuri || []).find((y) => y.cod === cod);
      zona.innerHTML = textSimulare(m && m.simulare);
    } catch (e) { arataMesaj(zona, (e && e.mesaj) || "Simularea nu s-a putut calcula.", "eroare"); }
  }));
  const camp = corp.querySelector("#cs-data");
  camp.addEventListener("change", () => {
    if (/^\d{4}-\d{2}-\d{2}$/.test(camp.value) && camp.value !== r.data) ecranConsultanta(corp, nav, t, camp.value);
  });
}
