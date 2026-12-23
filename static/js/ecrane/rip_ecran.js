// [rip] Registru incasari/plati (partida simpla PFA/II/IF) + Fisa D212
import { api, ultimaCerere, cate, dupaNumar, bani, esc, confirmaCaseta, dataRo, arataMesaj, semnAjutor, dataIso, ALEGE, cereAlegerile, curataEroriCamp } from "../api.js?v=d724c61db1";  /* investigatie_identitate_v1 */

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

export async function ecranRip(corp, nav, t) {
  const azi = new Date();
  let an = azi.getFullYear(), luna = azi.getMonth() + 1;

  const cerereNoua = ultimaCerere();   // [C103] „luna ←/→” apăsate în șir: numai registrul lunii cerute ultima ajunge pe ecran
  const deseneaza = async () => {
    corp.innerHTML = `<p class="ecran-nota">Se încarcă...</p>`;
    const actuala = cerereNoua();
    let reg = { operatiuni: [], total_incasari: "0", total_plati: "0", sold: "0" };
    try { reg = await api.get(`/tenants/${t.id}/rip/registru?an=${an}&luna=${luna}`); if (!actuala()) return; } catch { if (!actuala()) return; corp.innerHTML = `<p class="ecran-nota">Nu s-a putut încărca registrul.</p>`; return; }
    const ziAzi = dataIso();

    const randuri = !(reg.operatiuni || []).length
      ? `<div class="stare-goala">Nicio opera\u021biune \u00een luna asta.</div>`
      : reg.operatiuni.map((o) => `
        <div class="pf-frand">
          <div class="pf-frand-text">
            <div class="pf-frand-nume">${dataRo(o.data_operatiune)} \u00b7 ${o.tip === "plata" ? "\u2212" : "+"}${bani(o.suma)} ${esc(o.valuta)}
              <span style="color:var(${o.status === "ciorna" ? "--galben-text" : "--verde"});font-weight:600"> \u00b7 ${esc(etichetaStare(o.status))}</span></div>
            <div class="pf-frand-sub">${esc(o.explicatie)} \u00b7 ${esc(etichetaCategorie(o))}${o.document_numar ? " \u00b7 doc " + esc(o.document_numar) : ""} \u00b7 ${esc(etichetaMetoda(o.metoda))}</div>
          </div>
          ${o.status === "ciorna" ? `<button class="buton-primar" data-val="${o.id}" data-actiune="PUT /tenants/{tenant_id}/rip/operatiuni/{op_id}/valideaza">Valideaz\u0103</button>
          ${o.a_altuia ? `<div class="pf-frand-sub rip-a-altuia">${esc(o.a_altuia.motiv)}</div>` /* [deficiența 246] ciorna altuia: doar vedere */ : `<button class="buton-secundar" data-del="${o.id}" data-actiune="DELETE /tenants/{tenant_id}/rip/operatiuni/{op_id}">\u0218terge</button>`}` : ""}
        </div>`).join("");

    corp.innerHTML = `
      <h2 class="pf-titlu">Registru \u00eencas\u0103ri/pl\u0103\u021bi ${semnAjutor("F077")}</h2>
      <p class="pf-intro">Luna ${dataRo(`${an}-${String(luna).padStart(2, "0")}-01`, "luna_an_numeric")}
        \u00b7 \u00eencas\u0103ri <b>${bani(reg.total_incasari)}</b> \u00b7 pl\u0103\u021bi <b>${bani(reg.total_plati)}</b> \u00b7 sold <b>${bani(reg.sold)} lei</b>
        <button class="buton-secundar" id="r-prev" style="margin-left:12px">\u2190 luna</button>
        <button class="buton-secundar" id="r-next">luna \u2192</button></p>
      <p>
        <button class="buton-secundar" id="r-imp-banca" data-actiune="POST /tenants/{tenant_id}/rip/import-banca">Import din banc\u0103 (ciorne)</button>
        <button class="buton-secundar" id="r-imp-casa" data-actiune="POST /tenants/{tenant_id}/rip/import-casa">Import din cas\u0103 (ciorne)</button>
        <button class="buton-secundar" id="r-d212">Fi\u0219a D212</button>
        <button class="buton-secundar" id="r-inv">Registru-inventar</button>
      </p>
      <div id="r-mesaj"></div>
      <p><button class="buton-secundar" id="r-toggle" data-actiune="POST /tenants/{tenant_id}/rip/operatiuni">+ Opera\u021biune nou\u0103</button></p>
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
        z.hidden = !z.hidden;
        b.classList.toggle("buton-activ", !z.hidden);
      });
    };
    _tg("#r-toggle", "#r-zona");
    corp.querySelector("#r-toggle").addEventListener("click", () => { corp.querySelector("#r-toggle").hidden = !corp.querySelector("#r-zona").hidden; });   // [17.5-F, 822] cu formularul deschis acțiunea din bară e „Adaugă (ciornă)”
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

    corp.querySelector("#r-imp-banca").addEventListener("click", async () => {
      try { const r = await api.post(`/tenants/${t.id}/rip/import-banca?an=${an}&luna=${luna}`, {}); zonaMsg.innerHTML = `<p class="pf-intro"><b>${r.importate}</b> ${dupaNumar(r.importate, "ciornă importată", "ciorne importate")} din bancă.</p>`; deseneaza(); }
      catch (e) { arataMesaj(zonaMsg, e.mesaj || e.message || "eroare", "eroare"); }
    });
    corp.querySelector("#r-imp-casa").addEventListener("click", async () => {
      try { const r = await api.post(`/tenants/${t.id}/rip/import-casa?an=${an}&luna=${luna}`, {}); zonaMsg.innerHTML = `<p class="pf-intro"><b>${r.importate}</b> ${dupaNumar(r.importate, "ciornă importată", "ciorne importate")} din cas\u0103.</p>`; deseneaza(); }
      catch (e) { arataMesaj(zonaMsg, e.mesaj || e.message || "eroare", "eroare"); }
    });

    corp.querySelector("#r-inv").addEventListener("click", async () => {
      try {
        const d = await api.get(`/tenants/${t.id}/rip/inventar/${an}`);
        const mf = (d.mijloace_fixe || []).map((m) =>
          `<br>${esc(m.denumire)}: intrare ${bani(m.valoare_intrare)} \u2212 amortizare ${bani(m.amortizare_cumulata)} = <b>${bani(m.valoare_ramasa)}</b> lei`).join("");
        zonaMsg.innerHTML = `<div class="pf-frand" style="display:block">
          <div class="pf-frand-nume">Registru-inventar \u00b7 31.12.${d.an}</div>
          <div class="pf-frand-sub">Mijloace fixe (valoare rămasă): <b>${bani(d.total_mijloace_fixe)}</b> lei${mf}
          <br>Disponibilități (RIP validat): <b>${bani(d.disponibilitati)}</b> lei
          <br><b class="tip-total">Total activ: ${bani(d.total_activ)} lei</b></div></div>`;
      } catch (e) { arataMesaj(zonaMsg, e.mesaj || e.message || "eroare", "eroare"); }
    });

    corp.querySelector("#r-d212").addEventListener("click", async () => {
      try {
        const d = await api.get(`/tenants/${t.id}/rip/d212/${an}`);
        zonaMsg.innerHTML = `
          <div class="pf-frand" style="display:block">
            <div class="pf-frand-nume">Fi\u0219a de calcul D212 \u00b7 venituri ${d.an} (sm ${bani(d.salariu_minim)} lei)</div>
            <div class="pf-frand-sub">
              Venit brut: <b>${bani(d.venit_brut)}</b> \u00b7 Cheltuieli deductibile: <b>${bani(d.cheltuieli_deductibile)}</b> \u00b7 Venit net: <b>${bani(d.venit_net)}</b><br>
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

    corp.querySelectorAll("[data-val]").forEach((b) => b.addEventListener("click", async () => {
      try { await api.put(`/tenants/${t.id}/rip/operatiuni/${b.dataset.val}/valideaza`, {}); deseneaza(); }
      catch (e) { arataMesaj(zonaMsg, e.mesaj || e.message || "eroare", "eroare"); }
    }));
    corp.querySelectorAll("[data-del]").forEach((b) => b.addEventListener("click", () => {
      confirmaCaseta(b.parentElement || b, "\u0218tergi opera\u021biunea?", async () => {
        try { await api.del(`/tenants/${t.id}/rip/operatiuni/${b.dataset.del}`); deseneaza(); }
        catch (e) { arataMesaj(zonaMsg, e.mesaj || e.message || "eroare", "eroare"); }
      });
    }));
  };
  deseneaza();
}

// precompletari_rest_v1
