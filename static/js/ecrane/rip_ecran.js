// [rip] Registru incasari/plati (partida simpla PFA/II/IF) + Fisa D212
import { api, ultimaCerere, cate, dupaNumar, bani, esc, confirmaCaseta, dataRo, arataMesaj, semnAjutor, dataIso, ALEGE, cereAlegerile, curataEroriCamp, atributeInactiv } from "../api.js?v=4380f82fc7";  /* investigatie_identitate_v1 */
import { sesiune } from "../sesiune.js?v=6c87afbac5";

// [17.5-Z4, AC871 / AC875] Scrierile registrului care trebuie să fie în bază când apăsarea se încheie (importul ciornelor, corectura în loc,
// închiderea și redeschiderea lunii): cererea se face sincron, cu tokenul sesiunii; răspunsul ori refuzul serverului se întorc pe loc.
// Un refuz are forma erorilor din api.js ({ mesaj, status }), ca ecranul să-l arate la fel.
export function scrieSincron(metoda, cale, corp) { return cerereSincrona(metoda, cale, corp); }
// [17.5-Z4, AC873] aceeași cerere sincronă și pentru o citire care trebuie să fie pe ecran când schimbarea filtrului s-a încheiat
export function cerereSincrona(metoda, cale, corp) {
  const x = new XMLHttpRequest();
  x.open(metoda, cale, false);
  x.setRequestHeader("Content-Type", "application/json");
  const tk = sesiune.token();
  if (tk) x.setRequestHeader("Authorization", "Bearer " + tk);
  x.send(corp == null ? null : JSON.stringify(corp));
  let date = null;
  try { date = JSON.parse(x.responseText || "null"); } catch { date = null; }
  if (x.status >= 200 && x.status < 300) {
    // notele interne validate automat la partida simplă (antetele middleware-ului, ca în api.js)
    const ant = (h) => { try { const v = x.getResponseHeader(h); return v ? JSON.parse(decodeURIComponent(v)) : null; } catch { return null; } };
    if (date && typeof date === "object") { const ni = ant("X-Iconta-Note-Interne"), nr = ant("X-Iconta-Note-Interne-Refuzate"); if (ni) date.interne = ni; if (nr) date.interneRefuzate = nr; }
    return date;
  }
  const d = date && date.detail;
  const mesaj = typeof d === "string" ? d : (d && d.mesaj) || (x.status === 401 ? "Sesiunea a expirat: intră din nou în cont și reia operațiunea." : "Operațiunea nu s-a putut face. Încearcă din nou.");
  // aceeași formă ca refuzul din api.js: codul, mesajul și erorile pe câmp (refuzul arătat lângă câmpurile lui, `arataRefuzul`)
  throw { mesaj, status: x.status, cod: x.status, erori_campuri: (d && typeof d === "object" && d.erori_campuri) || [], detaliu: d };
}

const CATEGORII_INC = [
  ["activitate", "\u00cencasare din activitate"],
  ["aport", "Aport numerar/bancă"],
  ["credit", "Credit / împrumut primit"],
  ["subventie", "Subvenție / fonduri"],
  ["alte_incasari", "Alte încasări"],
];
const CATEGORII_PL = [
  ["cheltuiala_deductibila", "Cheltuială deductibilă"],
  ["cheltuiala_limitata", "Cheltuială deductibilă limitat"],
  ["cheltuiala_nedeductibila", "Cheltuială nedeductibilă"],
  ["aport_retragere", "Retragere aport"],
  ["rambursare_credit", "Rambursare credit"],
];

// [17.5-G1, AC727] pe rând se citesc cuvinte, nu cheile API: starea, categoria (cu deductibilitatea) și metoda; cheile și datele stocate rămân
// neschimbate. O valoare necunoscută ecranului se arată fără liniuțe de jos (nu ca o cheie), una lipsă ca „nespecificat”.
const ETICHETA_CAT = Object.fromEntries([...CATEGORII_INC, ...CATEGORII_PL].map(([k, v]) => [k, v.charAt(0).toLowerCase() + v.slice(1)]));
const ETICHETA_METODA = { banca: "prin bancă", numerar: "în numerar" };
const ETICHETA_STARE = { ciorna: "ciornă", validata: "validată" };
const cuvinte = (v) => String(v || "").replace(/_/g, " ").trim();
export function etichetaCategorie(o) {
  const cat = ETICHETA_CAT[o.categorie] || cuvinte(o.categorie) || "categorie nespecificată";
  const ded = cuvinte(o.deductibilitate);
  return ded && !/nedeductibil|limitat/.test(cat) ? `${cat} ${ded}` : cat;   // „cheltuială deductibilă integral”; nu „… nedeductibilă nedeductibil”
}
export const etichetaMetoda = (m) => ETICHETA_METODA[m] || (cuvinte(m) ? `prin ${cuvinte(m)}` : "metodă nespecificată");
export const etichetaStare = (s) => ETICHETA_STARE[s] || cuvinte(s) || "stare nespecificată";

export async function ecranRip(corp, nav, t, opt = {}) {
  const azi = new Date();
  let an = azi.getFullYear(), luna = azi.getMonth() + 1;
  if (opt.an && opt.luna) { an = opt.an; luna = opt.luna; }   // [17.5-Z4, AC873] deschis din documentul-sursă al registrului fiscal

  const cerereNoua = ultimaCerere();   // [C103] „luna ←/→” apăsate în șir: numai registrul lunii cerute ultima ajunge pe ecran
  const deseneaza = async () => {
    corp.innerHTML = `<p class="ecran-nota">Se încarcă...</p>`;
    const actuala = cerereNoua();
    let reg = { operatiuni: [], total_incasari: "0", total_plati: "0", sold: "0" };
    try { reg = await api.get(`/tenants/${t.id}/rip/registru?an=${an}&luna=${luna}`); if (!actuala()) return; } catch { if (!actuala()) return; corp.innerHTML = `<p class="ecran-nota">Nu s-a putut încărca registrul.</p>`; return; }
    const ziAzi = dataIso();
    // [17.5-Z4, AC874] ultima zi a lunii afișate: data disponibilului cu report și a registrului-inventar
    const sfarsitLuna = `${an}-${String(luna).padStart(2, "0")}-${String(new Date(an, luna, 0).getDate()).padStart(2, "0")}`;

    // [17.5-Z4, AC875] luna închisă: motivul stă sub antet, iar scrierile lunii sunt inactive cu același motiv (serverul le refuză oricum)
    const inactivLuna = reg.inchisa ? atributeInactiv(reg.motiv_inchis) : "";
    const randuri = !(reg.operatiuni || []).length
      ? `<div class="stare-goala">Nicio opera\u021biune \u00een luna asta.</div>`
      : reg.operatiuni.map((o) => `
        <div class="pf-frand">
          <div class="pf-frand-text">
            <div class="pf-frand-nume">${dataRo(o.data_operatiune)} \u00b7 ${o.tip === "plata" ? "\u2212" : "+"}${bani(o.suma)} ${esc(o.valuta)}
              <span style="color:var(${o.status === "ciorna" ? "--galben-text" : "--verde"});font-weight:600"> \u00b7 ${esc(etichetaStare(o.status))}</span></div>
            <div class="pf-frand-sub">${esc(o.explicatie)} \u00b7 ${esc(etichetaCategorie(o))}${o.document_numar ? " \u00b7 doc " + esc(o.document_numar) : ""} \u00b7 ${esc(etichetaMetoda(o.metoda))}</div>
          </div>
          ${o.status === "ciorna" ? `<button class="buton-primar" data-val="${o.id}" data-actiune="PUT /tenants/{tenant_id}/rip/operatiuni/{op_id}/valideaza"${inactivLuna}>Valideaz\u0103</button>
          ${o.a_altuia ? `<div class="pf-frand-sub rip-a-altuia">${esc(o.a_altuia.motiv)}</div>` /* [deficiența 246] ciorna altuia: doar vedere */ : `<button class="buton-secundar" data-mod="${o.id}" data-actiune="PUT /tenants/{tenant_id}/rip/operatiuni/{op_id}"${inactivLuna}>Modific\u0103</button>
          <button class="buton-secundar" data-del="${o.id}" data-actiune="DELETE /tenants/{tenant_id}/rip/operatiuni/{op_id}"${inactivLuna}>\u0218terge</button>`}` : ""}
        </div>`).join("");

    corp.innerHTML = `
      <h2 class="pf-titlu">Registru \u00eencas\u0103ri/pl\u0103\u021bi ${semnAjutor("F077")}</h2>
      <p class="pf-intro">Luna ${dataRo(`${an}-${String(luna).padStart(2, "0")}-01`, "luna_an_numeric")}
        \u00b7 \u00eencas\u0103ri <b>${bani(reg.total_incasari)}</b> \u00b7 pl\u0103\u021bi <b>${bani(reg.total_plati)}</b> \u00b7 varia\u021bia lunii <b>${bani(reg.variatie ?? reg.sold)} lei</b>
        \u00b7 disponibil la ${dataRo(sfarsitLuna)}: <b>${bani(reg.sold_final ?? reg.sold)} lei</b> (report ${bani(reg.sold_initial ?? 0)} lei)
        <button class="buton-secundar" id="r-prev" style="margin-left:12px">\u2190 luna</button>
        <button class="buton-secundar" id="r-next">luna \u2192</button>
        <label class="camp"><span class="camp-eticheta">Alege luna</span><input type="month" id="r-perioada" class="camp-input" value="${an}-${String(luna).padStart(2, "0")}"></label></p>
      ${reg.inchisa ? `<div class="caseta-info" id="r-inchisa"><span class="ci-mesaj">${esc(reg.motiv_inchis)}</span></div>` : ""}
      <p>
        <button class="buton-secundar" id="r-imp-banca" data-actiune="POST /tenants/{tenant_id}/rip/import-banca"${inactivLuna}>Import din banc\u0103 (ciorne)</button>
        <button class="buton-secundar" id="r-imp-casa" data-actiune="POST /tenants/{tenant_id}/rip/import-casa"${inactivLuna}>Import din cas\u0103 (ciorne)</button>
        <button class="buton-secundar" id="r-d212">Fi\u0219a D212</button>
        <button class="buton-secundar" id="r-inv">Registru-inventar</button>
      </p>
      <div id="r-mesaj"></div>
      <p><button class="buton-secundar" id="r-toggle" data-actiune="POST /tenants/{tenant_id}/rip/operatiuni"${inactivLuna}>+ Opera\u021biune nou\u0103</button></p>
      <div id="r-zona" hidden style="margin-bottom:14px">
        <div class="pf-frand-nume" style="margin-bottom:8px">Opera\u021biune nou\u0103</div>
        <div class="grila-campuri">
          <label class="camp"><span class="camp-eticheta">Data<span class="oblig">*</span></span><input type="date" id="r-data" class="camp-input" value="${dataIso()}"></label>
          <label class="camp"><span class="camp-eticheta">Tip</span><select id="r-tip" class="camp-input" data-butoane="">${ALEGE}<option value="incasare">Încasare</option><option value="plata">Plată</option></select></label>
          <label class="camp"><span class="camp-eticheta">Categorie</span><select id="r-cat" class="camp-input"></select></label>
          <label class="camp"><span class="camp-eticheta">Deductibilitate</span><select id="r-ded" class="camp-input" data-butoane="" disabled>
            <option value="" data-alege>-</option><option value="integral">integral</option>
            <option value="limitat">limitat</option><option value="nedeductibil">nedeductibil</option></select></label>
          <label class="camp"><span class="camp-eticheta">Suma (lei)<span class="oblig">*</span></span><input type="number" step="0.01" id="r-suma" class="camp-input"></label>
          <label class="camp"><span class="camp-eticheta">Metod\u0103</span><select id="r-met" class="camp-input" data-butoane="">${ALEGE}<option value="numerar">Numerar</option><option value="banca">Bancă</option></select></label>
          <label class="camp"><span class="camp-eticheta">Explicație<span class="oblig">*</span></span><input type="text" id="r-expl" class="camp-input"></label>
          <label class="camp"><span class="camp-eticheta">Document nr.</span><input type="text" id="r-doc" class="camp-input"></label>
        </div>
        <p style="margin-top:10px"><button class="buton-primar" id="r-adauga" data-actiune="POST /tenants/{tenant_id}/rip/operatiuni">Adaugă (ciornă)</button></p>
      </div>
      <div class="pf-lista">${randuri}</div>`;

    const zonaMsg = corp.querySelector("#r-mesaj");
    const _tg = (btnId, zonaId) => {  /* cap2_toggle_v1 */
      const b = corp.querySelector(btnId), z = corp.querySelector(zonaId);
      if (!b || !z) return;
      b.addEventListener("click", () => {
        if (b.getAttribute("aria-disabled") === "true") { arataMesaj(zonaMsg, b.dataset.motivInactiv, "eroare"); return; }
        z.hidden = !z.hidden;
        b.classList.toggle("buton-activ", !z.hidden);
      });
    };
    _tg("#r-toggle", "#r-zona");
    corp.querySelector("#r-toggle").addEventListener("click", () => { if (corp.querySelector("#r-toggle").getAttribute("aria-disabled") !== "true") corp.querySelector("#r-toggle").hidden = !corp.querySelector("#r-zona").hidden; });   // [17.5-F, 822] cu formularul deschis acțiunea din bară e „Adaugă (ciornă)”
    const selTip = corp.querySelector("#r-tip"), selCat = corp.querySelector("#r-cat"), selDed = corp.querySelector("#r-ded");
    const umpleCat = () => {
      // [FAPT_FISCAL_NECERUT] fără tip ales nu se arată categoriile niciunuia; categoria se alege și ea
      const cats = selTip.value === "incasare" ? CATEGORII_INC : selTip.value === "plata" ? CATEGORII_PL : [];
      selCat.innerHTML = ALEGE + cats.map(([v, l]) => `<option value="${v}">${l}</option>`).join("");
      actDed();
    };
    const actDed = () => {
      const eChelt = selTip.value === "plata" && selCat.value.startsWith("cheltuiala");
      selDed.disabled = !eChelt;
      selDed.value = eChelt ? (selCat.value === "cheltuiala_limitata" ? "limitat"
        : selCat.value === "cheltuiala_nedeductibila" ? "nedeductibil" : "integral") : "";
    };
    selTip.addEventListener("change", umpleCat);
    selCat.addEventListener("change", actDed);
    umpleCat();

    corp.querySelector("#r-prev").addEventListener("click", () => { luna--; if (luna < 1) { luna = 12; an--; } deseneaza(); });
    corp.querySelector("#r-next").addEventListener("click", () => { luna++; if (luna > 12) { luna = 1; an++; } deseneaza(); });
    corp.querySelector("#r-perioada").addEventListener("change", (ev) => {   // [17.5-Z4, AC874] alegerea directă a lunii registrului
      const m = /^(\d{4})-(\d{2})$/.exec(ev.target.value || "");
      if (!m) return;
      an = +m[1]; luna = +m[2]; deseneaza();
    });

    corp.querySelector("#r-adauga").addEventListener("click", async () => {
      curataEroriCamp(corp);
      if (cereAlegerile(corp, ["#r-tip", "#r-cat", "#r-met"])) return;   // [FAPT_FISCAL_NECERUT] fără alegere nu se trimite
      try {
        await api.post(`/tenants/${t.id}/rip/operatiuni`, {
          data_operatiune: corp.querySelector("#r-data").value,
          tip: selTip.value, categorie: selCat.value,
          deductibilitate: selDed.value || null,
          suma: parseFloat(corp.querySelector("#r-suma").value || "0"),
          metoda: corp.querySelector("#r-met").value,
          explicatie: corp.querySelector("#r-expl").value,
          document_numar: corp.querySelector("#r-doc").value || null,
        });
        deseneaza();
      } catch (e) { arataMesaj(zonaMsg, e.mesaj || e.message || "eroare", "eroare"); }
    });

    corp.querySelector("#r-imp-banca").addEventListener("click", async (ev) => {
      if (ev.currentTarget.getAttribute("aria-disabled") === "true") { arataMesaj(zonaMsg, ev.currentTarget.dataset.motivInactiv, "eroare"); return; }
      try { const r = scrieSincron("POST", `/tenants/${t.id}/rip/import-banca?an=${an}&luna=${luna}`, {}); zonaMsg.innerHTML = `<p class="pf-intro"><b>${r.importate}</b> ${dupaNumar(r.importate, "ciornă importată", "ciorne importate")} din bancă.</p>`; deseneaza(); }
      catch (e) { arataMesaj(zonaMsg, e.mesaj || e.message || "eroare", "eroare"); }
    });
    corp.querySelector("#r-imp-casa").addEventListener("click", async (ev) => {
      if (ev.currentTarget.getAttribute("aria-disabled") === "true") { arataMesaj(zonaMsg, ev.currentTarget.dataset.motivInactiv, "eroare"); return; }
      try { const r = scrieSincron("POST", `/tenants/${t.id}/rip/import-casa?an=${an}&luna=${luna}`, {}); zonaMsg.innerHTML = `<p class="pf-intro"><b>${r.importate}</b> ${dupaNumar(r.importate, "ciornă importată", "ciorne importate")} din cas\u0103.</p>`; deseneaza(); }
      catch (e) { arataMesaj(zonaMsg, e.mesaj || e.message || "eroare", "eroare"); }
    });

    corp.querySelector("#r-inv").addEventListener("click", async () => {
      // [17.5-Z4, AC874] registrul-inventar la ultima zi a lunii afișate: fiecare sursă pe rândul ei, valoarea = ultima sumă a rândului;
      // fiecare document nestins în grupul categoriei lui (Creanțe / Datorii), apoi activul net
      try {
        const d = await api.get(`/tenants/${t.id}/rip/inventar/${an}?data=${sfarsitLuna}`);
        const doc = (x) => `<br>${esc([x.serie && !String(x.document).startsWith(x.serie) ? x.serie + " " + x.document : x.document, dataRo(x.data), x.tert].filter(Boolean).join(" \u00b7 "))}: <b>${bani(x.rest)}</b> lei${x.posibila
          ? ` <span class="tip-micut">(în registru există o operațiune de aceeași sumă din ${dataRo(x.posibila.data)}${x.posibila.document ? `, documentul ${esc(x.posibila.document)}` : ""}, nelegată de o factură: dacă e a acesteia, numărul facturii trebuie scris pe ea)</span>` : ""}`;
        const mf = (d.mijloace_fixe || []).map((m) =>
          `<br>${esc(m.denumire)}: intrare ${bani(m.valoare_intrare)} \u2212 amortizare ${bani(m.amortizare_cumulata)} = <b>${bani(m.valoare_ramasa)}</b> lei`).join("");
        zonaMsg.innerHTML = `<div class="pf-frand" style="display:block">
          <div class="pf-frand-nume">Registru-inventar \u00b7 ${dataRo(d.data_referinta)}</div>
          <div class="pf-frand-sub">Bancă (contul curent): <b>${bani(d.banca)}</b> lei
          <br>Casă (numerar): <b>${bani(d.casa)}</b> lei
          <br>Total disponibil în bancă și casă: <b>${bani(d.disponibilitati)}</b> lei
          <br>Creanțe (facturi emise neîncasate la dată): <b>${bani(d.total_creante)}</b> lei${(d.creante || []).map(doc).join("")}
          <br>Datorii (facturi primite neplătite la dată): <b>${bani(d.total_datorii)}</b> lei${(d.datorii || []).map(doc).join("")}
          <br>Mijloace fixe (valoare rămasă): <b>${bani(d.total_mijloace_fixe)}</b> lei${mf}
          <br>Total active: <b>${bani(d.total_activ)}</b> lei
          <br><b class="tip-total">Activ net (active minus datorii): ${bani(d.activ_net)} lei</b></div></div>`;
      } catch (e) { arataMesaj(zonaMsg, e.mesaj || e.message || "eroare", "eroare"); }
    });

    corp.querySelector("#r-d212").addEventListener("click", async () => {
      try {
        const d = await api.get(`/tenants/${t.id}/rip/d212/${an}`);
        zonaMsg.innerHTML = `
          <div class="pf-frand" style="display:block">
            <div class="pf-frand-nume">Fi\u0219a de calcul D212 \u00b7 venituri ${d.an} (sm ${bani(d.salariu_minim)} lei)</div>
            <div class="pf-frand-sub">
              Venit brut: <b>${bani(d.venit_brut)}</b> \u00b7 Cheltuieli deductibile: <b>${bani(d.cheltuieli_deductibile)}</b>${d.amortizare_fiscala > 0 ? ` (plătite ${bani(d.cheltuieli_platite_deductibile)} + amortizare fiscală ${bani(d.amortizare_fiscala)})` : ""} \u00b7 Venit net: <b>${bani(d.venit_net)}</b><br>
              CAS (25%): <b>${bani(d.cas.cas)}</b> lei${d.cas.obligatoriu ? "" : " (neobligatoriu - sub 12 salarii minime)"} \u00b7 baza ${bani(d.cas.baza)}<br>
              CASS (10%): <b>${bani(d.cass.cass)}</b> lei \u00b7 baza ${bani(d.cass.baza)}${d.cass.diferenta_minim > 0 ? ` (din care ${bani(d.cass.diferenta_minim)} lei diferen\u021ba p\u00e2n\u0103 la baza minim\u0103 de 6 salarii minime \u2014 nu se datoreaz\u0103 dac\u0103 persoana are salarii, pensii sau alte venituri cu CASS de cel pu\u021bin 6 salarii minime; atunci CASS = ${bani(d.cass.cass_pe_venit)} lei)` : ""}<br>
              Baza impozit: <b>${bani(d.baza_impozit)}</b> \u00b7 Impozit (10%): <b>${bani(d.impozit)}</b> lei<br>
              <b class="tip-total">Total datorat: ${bani(d.total_datorat)} lei</b>
              ${d.cheltuieli_limitate_de_analizat > 0 ? `<br><span style="color:var(--galben-text)">Cheltuieli limitate de analizat: ${bani(d.cheltuieli_limitate_de_analizat)} lei</span>` : ""}
              ${d.ciorne_nevalidate > 0 ? `<br><span style="color:var(--rosu)">${cate(d.ciorne_nevalidate, "ciornă nevalidată", "ciorne nevalidate")} \u2014 ${d.ciorne_nevalidate === 1 ? "neinclusă" : "neincluse"} \u00een calcul</span>` : ""}
              ${d.avertisment ? `<br><span style="color:var(--galben-text)">${esc(d.avertisment)}</span>` : ""}
            </div>
          </div>`;
      } catch (e) { arataMesaj(zonaMsg, e.mesaj || e.message || "eroare", "eroare"); }
    });

    const refuzatInactiv = (b) => { if (b.getAttribute("aria-disabled") !== "true") return false; arataMesaj(zonaMsg, b.dataset.motivInactiv, "eroare"); return true; };
    corp.querySelectorAll("[data-mod]").forEach((b) => b.addEventListener("click", () => {
      // [17.5-Z4, AC871] corectarea în loc a ciornei: același rând, aceeași legătură cu extrasul; la o ciornă importată data și suma rămân ale sursei
      if (refuzatInactiv(b)) return;
      const o = reg.operatiuni.find((x) => String(x.id) === b.dataset.mod);
      if (!o) return;
      for (const vechi of corp.querySelectorAll(".rip-corectie")) vechi.remove();
      const importata = !!(o.banca_linie_id || o.casa_operatiune_id);
      const cats = o.tip === "incasare" ? CATEGORII_INC : CATEGORII_PL;
      const rand = b.closest(".pf-frand");
      rand.insertAdjacentHTML("afterend", `<div class="pf-frand rip-corectie">
        <div class="grila-campuri">
          <label class="camp"><span class="camp-eticheta">Data</span><input type="date" id="r-ed-data" class="camp-input" value="${esc(String(o.data_operatiune).slice(0, 10))}"${importata ? " disabled" : ""}></label>
          <label class="camp"><span class="camp-eticheta">Categorie</span><select id="r-ed-cat" class="camp-input"><option value="" data-alege>— alege —</option>${cats.map(([v, l]) => `<option value="${v}"${v === o.categorie ? " selected" : ""}>${l}</option>`).join("")}</select></label>
          <label class="camp"><span class="camp-eticheta">Suma (lei)</span><input type="number" step="0.01" id="r-ed-suma" class="camp-input" value="${esc(String(o.suma))}"${importata ? " disabled" : ""}></label>
          <label class="camp"><span class="camp-eticheta">Explicație</span><input type="text" id="r-ed-expl" class="camp-input" value="${esc(o.explicatie || "")}"></label>
          <label class="camp"><span class="camp-eticheta">Document nr.</span><input type="text" id="r-ed-doc" class="camp-input" value="${esc(o.document_numar || "")}"></label>
        </div>
        <p class="ecran-nota">Corectura păstrează rândul ciornei; validarea rămâne pasul tău.${importata ? ` Operațiunea vine din ${o.banca_linie_id ? "extrasul de cont" : "registrul de casă"}: data și suma rămân ale documentului-sursă.` : ""}</p>
        <p><button class="buton-primar" id="r-ed-salveaza" data-actiune="PUT /tenants/{tenant_id}/rip/operatiuni/{op_id}">Salvează modificarea</button>
        <button class="buton-secundar" id="r-ed-renunta" data-fara-actiune="închide formularul de corectare">Renunță</button></p>
        <div id="r-ed-mesaj"></div></div>`);
      const zona = rand.nextElementSibling;
      zona.querySelector("#r-ed-renunta").addEventListener("click", () => zona.remove());
      const corpCerere = () => {
        const cat = zona.querySelector("#r-ed-cat").value;
        const c = { categorie: cat, explicatie: zona.querySelector("#r-ed-expl").value, document_numar: zona.querySelector("#r-ed-doc").value || null,
          deductibilitate: o.tip === "plata" && cat.startsWith("cheltuiala") ? (cat === "cheltuiala_limitata" ? "limitat" : cat === "cheltuiala_nedeductibila" ? "nedeductibil" : "integral") : null };
        if (!importata) { c.data_operatiune = zona.querySelector("#r-ed-data").value; c.suma = parseFloat(zona.querySelector("#r-ed-suma").value || "0"); }
        return c;
      };
      zona.querySelector("#r-ed-salveaza").addEventListener("click", () => {
        try { scrieSincron("PUT", `/tenants/${t.id}/rip/operatiuni/${o.id}`, corpCerere()); deseneaza(); }
        catch (e) { arataMesaj(zona.querySelector("#r-ed-mesaj"), e.mesaj || e.message || "eroare", "eroare"); }
      });
    }));
    corp.querySelectorAll("[data-val]").forEach((b) => b.addEventListener("click", async () => {
      if (refuzatInactiv(b)) return;
      try { await api.put(`/tenants/${t.id}/rip/operatiuni/${b.dataset.val}/valideaza`, {}); deseneaza(); }
      catch (e) { arataMesaj(zonaMsg, e.mesaj || e.message || "eroare", "eroare"); }
    }));
    corp.querySelectorAll("[data-del]").forEach((b) => b.addEventListener("click", () => {
      if (refuzatInactiv(b)) return;
      confirmaCaseta(b.parentElement || b, "\u0218tergi opera\u021biunea?", async () => {
        try { await api.del(`/tenants/${t.id}/rip/operatiuni/${b.dataset.del}`); deseneaza(); }
        catch (e) { arataMesaj(zonaMsg, e.mesaj || e.message || "eroare", "eroare"); }
      });
    }));
  };
  deseneaza();
}

// precompletari_rest_v1
