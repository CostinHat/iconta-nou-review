import { uuidLocal } from "../uuid_local.js?v=dddd90d4d5";
import { completarePartener } from "./partener_evidenta.js?v=d7be5d6c26";
// emitere_ecran.js  // [p124_orfani]  // [p123_scot_butoane] — emitere facturi (reutilizabil: portal client, gratuit, cabinet).
// Flux:
//   1. daca numerotarea nu e configurata -> intreaba "ai mai emis facturi?"
//      DA -> serie + ultimul numar (continuitate); NU -> serie optionala, start 1
//   2. formular emitere: beneficiar (CUI verificat ANAF) + linii (cota auto) + total live
// Apelare: randeazaEmitere(corp, nav, tenantId, { inapoi, dupaEmitere })
// [cap.24 batch 3b] randuri dinamice: model pozitional cu valori + re-randare integrala + stergere/rand (splice);
// validarea per-linie o face BACKENDUL (facturi_api.linii_campuri_lipsa -> 422.campuri {camp,eticheta}); frontendul
// NU mai filtreaza randuri si plaseaza erorile langa campul lor prin eroareCamp (cap.6 mecanism A).
import { cardRezumat, rezumatHtml } from "../ds_piese.js?v=1e8710c64e";   // [15.1, F-A.1] caseta SPV de după emitere
import { api, ultimaCerere, pastreazaCampulActiv, arataMesaj, cate, bani, baniSemn, cursValutar, dataRo, esc, eroareCamp, curataEroriCamp, semnAjutor, semnAjutorGrup, dataIso, cantitate, stocLaAlegere, confirmaCaseta, focusFaraSalt, aduInVedere, numarCuSerie, arataRefuzul, cereCompletate } from "../api.js?v=4380f82fc7";
import { inactiv, activ } from "../api.js?v=4380f82fc7";   // [17.5-Q3, F172 / F252] starea butonului de emitere, cu motivul scris în bară de cadru
import { siraCarduri } from "../carduri.js?v=83757ff6e9";
import { textStareSpv } from "./spv_stare.js?v=a73d995b01";  /* [lotul 6, 275c] */
import { sesiune } from "../sesiune.js?v=6c87afbac5";
import { optiuniTara as _optiuniTara, taraDinCui, nepotrivireTara } from "./tari_partener.js?v=e18eadcd15";   // [lotul 12, C160] sursa unică
import { butonSpreEcran } from "./ecran_destinatie.js?v=b3d45000bd";  // [lotul 07.10 pct.2] refuzul care trimite în alt ecran are buton spre el
import { propuneNumeAnaf } from "./nume_anaf.js?v=d59cd56b02";   // [lotul 11, 444] numele ANAF vs fișa clientului
import { ciornaPeServer } from "../ciorna_formular.js?v=22572f14c3";   // [495] ciorna facturii pe server (transportul comun al ciornelor)
import { legaDateAnaf } from "./date_anaf.js?v=503d474ed1";   // [lotul 12, 459.1] datele aduse de la ANAF / VIES țin de CUI-ul lor
import { centreActive, htmlCentru, valoareCentru } from "./centre_cost_linie.js?v=d776200e2b";   // [lotul 13, 536] centrul de cost al liniei

// [15.1-E5, pct.1] cardul ciornei: card-rezumat informativ cu butonul S „Renunță la factură” (confirmarea și ștergerea ciornei o face ecranul, la clic)
const cardCiorna = (text) => rezumatHtml({ ton: "info", text, intreg: true,   // [17.5-Q4, 853] data și ora ultimei modificări se citesc întregi, fără „…”
  actiuneHtml: '<button type="button" class="buton-secundar buton-s" id="em-renunta" data-fara-actiune="ciorna e a celui care o scrie: oricine vede formularul poate renunța la ciorna lui, fără un drept anume">Renunță la factură</button>' });

export async function randeazaEmitere(corp, nav, tenantId, opt = {}) {
  const inapoi = opt.inapoi || (() => nav && nav.inapoi && nav.inapoi());
  corp.innerHTML = `<p class="ecran-nota">Se încarcă…</p>`;

  // citesc numerotarea; daca nu e configurata (serie null si urmator 1 fara facturi) -> config
  let num = { serie: null, urmator_numar: 1, configurata: false };
  // data emiterii implicită = azi (local); cotele permise se cer LA EA, nu la „azi” de pe server
  try { num = await api.get(`/tenants/${tenantId}/facturi/numerotare?data=${dataIso()}`); } catch {}
  // [tva_din_profil_v1] platitor_tva e deja in profil (Date firma/ANAF) - il citim ca sa NU re-intrebam (#16)
  let tvaProfil = null, tvaIncasare = null;
  // [AC1002] clientul din portal nu cere rutele cabinetului (vector, articole, centre): regimul de TVA vine cu numerotarea
  const eClient = !!opt.client || sesiune.rol() === "client";
  if (eClient) { if (typeof num.platitor_tva === "boolean") tvaProfil = num.platitor_tva; } else try {
    const _v = await api.get(`/tenants/${tenantId}/vector`);
    if (_v && typeof _v.platitor_tva === "boolean") tvaProfil = _v.platitor_tva;
    tvaIncasare = (_v && _v.tva_incasare) || null;   // [lotul 10, deficiența 428] regimul TVA la încasare, din perioadele firmei
  }
  catch { tvaProfil = null; }  // vector indisponibil -> intreaba (nu presupune)

  if (eClient && !num.configurata) {
    corp.innerHTML = '<p class="ecran-nota">Cabinetul trebuie să configureze numerotarea înainte de prima factură.</p>';
    return;
  }
  const neconfigurat = !num.configurata;  // numerotare_configurata_v1
  if (neconfigurat) {
    if (nav.titluCurent?.() !== "Configurare emitere") {
      nav.mergi("Configurare emitere", (c) => configureazaNumerotare(c, nav, tenantId, opt, tvaProfil, tvaIncasare));
    } else configureazaNumerotare(corp, nav, tenantId, opt, tvaProfil, tvaIncasare);
  } else {
    // [punte_stoc_v1] F172: la firma de CABINET cu gestiune cantitativa (are articole), incarca
    // articolele de stoc pentru selectorul pe linie. Portalul client NU tine
    // gestiune -> nu se incarca, emit exact ca azi (fara poarta, fara articol_id).
    opt.articole = [];
    if (!eClient) {
      try { opt.articole = (await api.get(`/tenants/${tenantId}/stocuri/articole`)).articole || []; } catch { opt.articole = []; }
    }
    opt.centre = eClient ? [] : await centreActive(tenantId);   // [lotul 13, 536] centrele active ale firmei (portalul clientului n-are)
    opt.tvaProfil = tvaProfil;   // [lot 19 pct.4d] neplatitor -> liniile nu poarta TVA (CF art.310 alin.(10) lit.b))
    opt.tvaIncasare = tvaIncasare;   // [lotul 11, C85] „Schimbă seria” deschide aceeași Configurare emitere: și ea arată sistemul TVA la încasare
    await incarcaCiorna(tenantId);   // [495] ciorna de pe server (sau copia netrimisă din browser), înainte de prima desenare
    formularEmitere(corp, nav, tenantId, num, opt);
  }
}

// ---------- CONFIGURARE NUMEROTARE (o data) ----------
function configureazaNumerotare(corp, nav, tenantId, opt, tvaProfil = null, tvaIncasare = null) {
  if (nav && nav.setInapoi) nav.setInapoi(opt.inapoi || undefined);  // emitere_inapoi_v1
  const inapoi = opt.inapoi || (() => nav.inapoi());
  corp.removeAttribute("data-formular");   // [17.5-F7, AC205] numai formularul facturii e formularul butonului „Emite factură”
  // [17.5-F12, AC245] la o firmă care are deja serie, «Schimbă seria / numerotarea» arată seria curentă și numărul de la care continuă și oferă
  // schimbarea lor, fără întrebările primei configurări; aceeași rută (PUT …/facturi/numerotare) și aceleași validări
  if (opt.curenta && opt.curenta.serie) return schimbaNumerotarea(corp, nav, tenantId, opt, tvaProfil, tvaIncasare);
  corp.innerHTML = `

    <h2 class="pf-titlu">Configurare emitere <span class="semne-ajutor">${semnAjutorGrup(["F048", "F180"], "Configurare emitere")}</span></h2>
    <p class="pf-intro">Înainte de prima factură: numerotarea (ca să fie neîntreruptă) și regimul de TVA.</p>
    ${tvaProfil === null ? `<div class="em-config-camp" style="margin-bottom:12px">
      <label>Firma e plătitoare de TVA?<span class="oblig">*</span></label>
      <div class="em-optiuni">
        <button class="buton-secundar em-buton-sec" id="em-tva-da">Da, plătitoare</button>
        <button class="buton-secundar em-buton-sec" id="em-tva-nu">Nu</button>
      </div>
    </div>` : `<p class="pf-intro" id="em-config-regim">Regim TVA: <b>${tvaProfil ? "plătitoare de TVA" : "neplătitoare"}</b>${tvaProfil ? textRegimIncasare(tvaIncasare) : ""} (din profilul firmei).</p>`}
    <div class="em-config">
      <div class="em-intrebare">Ai mai emis facturi până acum (în alt program sau pe hârtie)?</div>
      <div class="em-optiuni">
        <button data-fara-actiune="arată câmpurile răspunsului; scrierea e pe „Continuă”" class="buton-primar" id="em-da">Da, am mai emis</button>
        <button data-fara-actiune="arată câmpurile răspunsului; scrierea e pe „Continuă”" class="buton-secundar em-buton-sec" id="em-nu">Nu, încep acum</button>
      </div>
      <!-- [lotul 13, 673 — DS cap.2a v2.104] răspunsul la întrebare arată câmpurile lui, chiar sub întrebare, în același formular (nu un
           formular scris în pagină de buton): cele două secțiuni sunt desenate o dată, „Da” / „Nu” o arată pe a lui -->
      <div class="em-config-form" id="em-config-form">
        <div id="em-config-da" hidden>
          <div class="em-config-camp">
            <label for="em-serie">Seria facturilor (ex: KAI-)<span class="oblig">*</span></label>
            <input class="camp-input" id="em-serie" placeholder="ex: KAI-" autocomplete="off">
          </div>
          <div class="em-config-camp">
            <label for="em-ultim">Numărul ultimei facturi emise</label>
            <input class="camp-input" id="em-ultim" type="number" placeholder="ex: 147">
          </div>
          <p class="em-hint">Vom continua de la numărul următor.</p>
          <button class="buton-primar" id="em-salveaza-config" data-actiune="PUT /tenants/{tenant_id}/facturi/numerotare|POST /tenants/{tenant_id}/firma-profil/regim-tva">Continuă</button>
        </div>
        <div id="em-config-nu" hidden>
          <div class="em-config-camp">
            <label for="em-serie2">Seria facturilor (ex: FCT-)<span class="oblig">*</span></label>
            <input class="camp-input" id="em-serie2" placeholder="ex: FCT-" autocomplete="off">
          </div>
          <p class="em-hint">Prima factură va avea numărul 1.</p>
          <button class="buton-primar" id="em-salveaza-config2" data-actiune="PUT /tenants/{tenant_id}/facturi/numerotare|POST /tenants/{tenant_id}/firma-profil/regim-tva">Continuă</button>
        </div>
      </div>
    </div>`;

  const zona = corp.querySelector("#em-config-form");
  const tvaDinProfil = tvaProfil !== null;   // [tva_din_profil_v1] profilul stie -> nu re-intrebam, nu suprascriem (#16)
  let platitorTva = tvaProfil;  // null daca profilul nu stie -> obligatoriu ales
  const bTvaDa = corp.querySelector("#em-tva-da"), bTvaNu = corp.querySelector("#em-tva-nu");
  if (bTvaDa && bTvaNu) {
    bTvaDa.addEventListener("click", () => { platitorTva = true; bTvaDa.classList.add("buton-activ"); bTvaNu.classList.remove("buton-activ"); });
    bTvaNu.addEventListener("click", () => { platitorTva = false; bTvaNu.classList.add("buton-activ"); bTvaDa.classList.remove("buton-activ"); });
  }

  const bDa = corp.querySelector("#em-da"), bNu = corp.querySelector("#em-nu");
  const arataRaspuns = (da) => {
    corp.querySelector("#em-config-da").hidden = !da;
    corp.querySelector("#em-config-nu").hidden = da;
    bDa.classList.toggle("buton-activ", da);
    bNu.classList.toggle("buton-activ", !da);
    curataEroriCamp(zona);
    focusFaraSalt(corp.querySelector(da ? "#em-serie" : "#em-serie2"));
  };
  bDa.addEventListener("click", () => arataRaspuns(true));
  bNu.addEventListener("click", () => arataRaspuns(false));
  zona.querySelector("#em-salveaza-config").addEventListener("click", async () => {
    const serie = zona.querySelector("#em-serie").value.trim() || null;
    // [lotul 11, 440] toate câmpurile deodată, fiecare marcat lângă el (`cereCompletate` / `eroareCamp`), nu primul într-un <p> de mână
    curataEroriCamp(corp);
    let lipsa = cereCompletate(zona, [{ id: "em-serie", mesaj: "Completează seria: numărul facturii se dă într-o serie (CF art.319 alin.(20) lit.a)." }]);
    if (serie && /^\d+$/.test(serie)) lipsa = eroareCamp(zona, "em-serie", "Seria conține doar cifre. Seria e un prefix cu litere (ex: KAI- sau FCT-). Numărul ultimei facturi se pune în câmpul următor.") || lipsa;
    const ultim = parseInt((zona.querySelector("#em-ultim").value || "").trim(), 10);
    if (!Number.isFinite(ultim) || ultim < 1) lipsa = eroareCamp(zona, "em-ultim", "Completează numărul ultimei facturi emise (nu se poate presupune numărul 1).") || lipsa;
    const start = ultim + 1;   // #10: cerut explicit, nu fabricat
    if (platitorTva === null) lipsa = eroareCamp(corp, "em-tva-da", "Alege dacă firma e plătitoare de TVA.") || lipsa;
    if (lipsa) return;
    await salveazaConfig(tenantId, serie, start, tvaDinProfil ? null : platitorTva);
    if (opt.dupaSalvare) opt.dupaSalvare(); else nav.mergi("Emite factură", (c) => randeazaEmitere(c, nav, tenantId, opt));   // [pct.4] din „Schimbă seria”: înapoi la factură
  });

  zona.querySelector("#em-salveaza-config2").addEventListener("click", async () => {
    const serie = zona.querySelector("#em-serie2").value.trim() || null;
    curataEroriCamp(corp);   // [lotul 11, 440] toate deodată, lângă câmpuri
    let lipsa = cereCompletate(zona, [{ id: "em-serie2", mesaj: "Completează seria: numărul facturii se dă într-o serie (CF art.319 alin.(20) lit.a)." }]);
    if (serie && /^\d+$/.test(serie)) lipsa = eroareCamp(zona, "em-serie2", "Seria conține doar cifre. Seria e un prefix cu litere (ex: KAI- sau FCT-).") || lipsa;
    if (platitorTva === null) lipsa = eroareCamp(corp, "em-tva-da", "Alege dacă firma e plătitoare de TVA.") || lipsa;
    if (lipsa) return;
    await salveazaConfig(tenantId, serie, 1, tvaDinProfil ? null : platitorTva);
    if (opt.dupaSalvare) opt.dupaSalvare(); else nav.mergi("Emite factură", (c) => randeazaEmitere(c, nav, tenantId, opt));   // [pct.4] din „Schimbă seria”: înapoi la factură
  });
}

// [17.5-F12, AC245] schimbarea seriei la o firmă care are deja serie: seria curentă și următorul număr se văd, iar câmpurile pornesc de la ele
// (valorile firmei, nu o propunere); validările sunt cele ale primei configurări (seria cerută, nu numai cifre; numărul cel puțin 1)
function schimbaNumerotarea(corp, nav, tenantId, opt, tvaProfil, tvaIncasare) {
  const c = opt.curenta;
  corp.innerHTML = `
    <h2 class="pf-titlu">Numerotare facturi <span class="semne-ajutor">${semnAjutorGrup(["F048", "F180"], "Numerotare facturi")}</span></h2>
    <p class="pf-intro" id="em-numerotare-curenta">Seria curentă: <b>${esc(c.serie)}</b> · următorul număr: <b>${esc(String(c.urmator))}</b>.</p>
    ${tvaProfil === null ? "" : `<p class="pf-intro" id="em-config-regim">Regim TVA: <b>${tvaProfil ? "plătitoare de TVA" : "neplătitoare"}</b>${tvaProfil ? textRegimIncasare(tvaIncasare) : ""} (din profilul firmei).</p>`}
    <div class="em-config-form" id="em-config-form">
      <div class="em-config-camp">
        <label for="em-serie-noua">Seria facturilor<span class="oblig">*</span></label>
        <input class="camp-input" id="em-serie-noua" autocomplete="off" value="${esc(c.serie)}">
      </div>
      <div class="em-config-camp">
        <label for="em-numar-nou">Următorul număr<span class="oblig">*</span></label>
        <input class="camp-input" id="em-numar-nou" type="number" min="1" value="${esc(String(c.urmator))}">
      </div>
      <p class="em-hint">Schimbă seria sau numărul numai când firma trece la o serie nouă: numerotarea unei serii rămâne neîntreruptă.</p>
      <button class="buton-primar" id="em-salveaza-numerotare" data-actiune="PUT /tenants/{tenant_id}/facturi/numerotare">Salvează numerotarea</button>
    </div>`;
  const zona = corp.querySelector("#em-config-form");
  zona.querySelector("#em-salveaza-numerotare").addEventListener("click", async () => {
    const serie = zona.querySelector("#em-serie-noua").value.trim() || null;
    curataEroriCamp(corp);
    let lipsa = cereCompletate(zona, [{ id: "em-serie-noua", mesaj: "Completează seria: numărul facturii se dă într-o serie (CF art.319 alin.(20) lit.a)." }]);
    if (serie && /^\d+$/.test(serie)) lipsa = eroareCamp(zona, "em-serie-noua", "Seria conține doar cifre. Seria e un prefix cu litere (ex: KAI- sau FCT-). Numărul se pune în câmpul următor.") || lipsa;
    const start = parseInt((zona.querySelector("#em-numar-nou").value || "").trim(), 10);
    if (!Number.isFinite(start) || start < 1) lipsa = eroareCamp(zona, "em-numar-nou", "Completează următorul număr al seriei (cel puțin 1).") || lipsa;
    if (lipsa) return;
    await salveazaConfig(tenantId, serie, start, null);
    if (opt.dupaSalvare) opt.dupaSalvare(); else nav.mergi("Emite factură", (c) => randeazaEmitere(c, nav, tenantId, opt));
  });
}

// [lotul 11, deficiența 428, retestul pe producție] „Configurare emitere nu arată sistemul”: arăta TVA la încasare numai dacă se aplica AZI,
// deci o perioadă care începe luna viitoare (opțiunea exercitată luna asta, CF art.282 alin.(3^1)) nu se vedea deloc. Acum: perioadele, în
// cuvintele serverului (`regim_tva_incasare.stare().text`), și dacă se aplică azi. Ce înseamnă pentru factura din formular o spune serverul,
// la data ei (`facturi/numerotare?data=` -> `tva_incasare`).
function textRegimIncasare(t) {
  if (!t) return "";
  if (t.text) return `, <b>TVA la încasare</b> ${esc(t.text)}${t.aplica_azi ? " — se aplică azi" : " — azi nu se aplică"}`;
  return t.fara_data ? ", aplică <b>TVA la încasare</b> (data de la care se aplică nu e scrisă în Date firmă)" : "";
}

async function salveazaConfig(tenantId, serie, numar_start, platitor_tva) {
  // [tva_config_v1] fara catch mut: esecul configurarii trebuie vazut (DS cap.6)
  await api.put(`/tenants/${tenantId}/facturi/numerotare`, { serie, numar_start });
  if (platitor_tva !== undefined && platitor_tva !== null)
    await api.post(`/tenants/${tenantId}/firma-profil/regim-tva`, { platitor_tva });
}

// ---------- „PLEACĂ MARFA ACUM?” ----------
// [punte_stoc_v1 → C63, decizia Costin 19.10.2026: „la transformarea în factură se pune aceeași întrebare ca la orice factură”] Caseta-
// poartă (DS cap.5 v2.14: `.caseta-poarta` > `.cp-mesaj` + `.cp-butoane`, două alegeri care merg amândouă înainte) pe care o pune serverul
// prin refuzul `INTREABA_PLEACA_MARFA`: aceeași întrebare, același text, la emiterea din formular și la „Transformă în factură” (detaliul
// proformei / avizului, `facturi_ecran.js`). `laRaspuns(true|false)` retrimite cu răspunsul; `ids` = id-urile celor două butoane.
// [17.5-Q3, F172] cele două alegeri ale porții au același aspect (niciuna nu e acțiunea principală a ferestrei): stau împreună în casetă, iar butonul care
// emite (din bară) rămâne inactiv cât poarta e deschisă — `asteaptaPoarta` / `poartaRaspunsa` în fluxul emiterii. Aceeași regulă la „Ai dovada transportului?”.
export function intrebarePleacaMarfa(zona, nrArticole, laRaspuns, ids) {
  zona.innerHTML = `
    <div class="caseta-poarta">
      <div class="cp-mesaj">Pleacă marfa acum? ${cate(nrArticole, "articol", "articole")} de pe factură se descarcă din gestiune dacă marfa pleacă fizic azi. Dacă e avans, livrare ulterioară sau serviciu, alege „Nu, doar factură”.</div>
      <div class="cp-butoane">
        <button class="buton-secundar em-buton-sec" id="${ids.da}">Da, pleacă marfa</button>
        <button class="buton-secundar em-buton-sec" id="${ids.nu}">Nu, doar factură</button>
      </div>
    </div>`;
  zona.querySelector("#" + ids.da).addEventListener("click", () => laRaspuns(true));
  zona.querySelector("#" + ids.nu).addEventListener("click", () => laRaspuns(false));
  aduInVedere(zona);
}

// [17.5-K62, AC844] Caseta-poartă a primei facturi cu linie liberă la firma fără cont de venit implicit (refuzul `ALEGE_CONT_VENIT`, nimic
// scris): contabilul alege explicit 701 / 704 / 707 (denumirile din plan, fără preselecție); „Confirmă contul și emite” retrimite cu alegerea,
// pe care serverul o scrie în profil odată cu factura; „Anulează alegerea” închide caseta fără nicio scriere.
export function intrebareContVenit(zona, det, laConfirmare, laAnulare) {
  zona.innerHTML = `
    <div class="caseta-poarta" id="em-alege-cont">
      <div class="cp-mesaj">${esc(det.mesaj || "Alege contul de venit al firmei.")}</div>
      <label class="camp"><span class="camp-eticheta"><label for="em-cont-venit-ales">Cont de venit</label></span>
        <select class="camp-input" id="em-cont-venit-ales"><option value="">— alege —</option>${(det.optiuni || []).map((o) =>
          `<option value="${esc(o.cont)}">${esc(o.cont)} — ${esc(o.denumire)}</option>`).join("")}</select></label>
      <div class="cp-butoane">
        <button type="button" class="buton-secundar em-buton-sec" id="em-cont-confirma">Confirmă contul și emite</button>
        <button type="button" class="buton-secundar em-buton-sec" id="em-cont-anuleaza">Anulează alegerea</button>
      </div>
    </div>`;
  zona.querySelector("#em-cont-confirma").addEventListener("click", () => {
    curataEroriCamp(zona);
    const v = zona.querySelector("#em-cont-venit-ales").value;
    if (!v) { eroareCamp(zona, "em-cont-venit-ales", "Alege contul de venit: 701, 704 sau 707."); return; }
    laConfirmare(v);
  });
  zona.querySelector("#em-cont-anuleaza").addEventListener("click", laAnulare);
  aduInVedere(zona);
}

// ---------- COTA ȘI CATEGORIA LINIEI ----------
// [lotul 12, comanda 12.3 pct.9, cererea pachetului fe3] forma liniei — cota (lista cotelor în vigoare la plătitor, propunerea în titlu; cota
// fixă la neplătitor, CF art.310 alin.(10) lit.b) și categoria cotei 0% — o singură sursă, pentru „Emite factură” și șablonul recurent
export function clasaCotei(cota) {
  return cota == null ? "" : (cota === 11 ? " cota-11" : cota === 0 ? " cota-0" : " cota-21");
}
// [15.1, F-A] clasa de culoare a cotei se schimbă pe elementul existent: `className = …` ar șterge `alegere-sursa` (select-ul ascuns al grupului de butoane)
export function seteazaClasaCota(el, cota) {
  el.classList.remove("cota-0", "cota-11", "cota-21");
  const c = clasaCotei(cota).trim();
  if (c) el.classList.add(c);
}
export function htmlCotaLinie(id, l, cote, platitor) {
  if (!platitor) return `<span class="em-l-cota${clasaCotei(l.cota_tva)}" id="${id}" title="Cota TVA">${l.cota_tva == null ? "—" : l.cota_tva + "%"}</span>`;
  return `<select class="camp-input em-l-cota-sel${clasaCotei(l.cota_tva)}" id="${id}" aria-label="Cota TVA" data-butoane="" title="${l.cota_propusa == null ? "Cota TVA" : "Cota TVA — propusă: " + l.cota_propusa + "%"}">
             <option value="" data-alege${l.cota_tva == null ? " selected" : ""}>—</option>
             ${cote.map((c) => `<option value="${c}"${l.cota_tva === c ? " selected" : ""}>${c === 0 ? "Fără TVA" : c + "%"}</option>`).join("")}
           </select>`;
}
// categoria de TVA a liniei cu cota 0% (la plătitor; lista vine de la server, `categorii_tva`), ascunsă cât cota nu e 0
export function htmlCategorieLinie(id, l, categ) {
  if (!categ.length) return "";
  // [15.1-E3, F-A.3] grup de butoane (cele 7 categorii fără TVA, pe un rând care se rupe), nu listă derulantă: lista rămâne sursa valorii, nevăzută
  return `<select class="camp-input em-l-categorie" id="${id}" aria-label="Categoria liniei «Fără TVA»"${l.cota_tva === 0 ? "" : " hidden"} data-butoane="7">
             <option value="" data-alege>—</option>
             ${categ.map((c) => `<option value="${esc(c.cod)}" data-buton="${esc(c.buton || c.eticheta)}"${l.categorie_tva === c.cod ? " selected" : ""}>${esc(c.eticheta)}</option>`).join("")}
           </select>`;
}

// ---------- „AI DOVADA TRANSPORTULUI?” ----------
// [lotul 12, C84, decizia Costin 12.3 pct.7: „livrarea intracomunitară de bunuri fără dovada transportului primește avertisment la emitere,
// nu refuz”] Caseta-poartă (DS cap.5 v2.14, ca „Pleacă marfa acum?”): serverul o cere prin `INTREABA_DOVADA_TRANSPORT`, după ce liniile au
// trecut; întrebarea e a serverului (`intrebare`, `intracomunitar.INTREBARE_DOVADA_TRANSPORT`). „Nu” emite factura, iar avertismentul
// (ce lipsește, ce se întâmplă cu scutirea) vine în răspunsul emiterii. Exportată, ca întrebarea mărfii, pentru „Transformă în factură”.
export function intrebareDovadaTransport(zona, intrebare, laRaspuns, ids) {
  zona.innerHTML = `
    <div class="caseta-poarta">
      <div class="cp-mesaj">${esc(intrebare || "")} Dacă nu o ai încă, factura se emite și îți spune ce lipsește.</div>
      <div class="cp-butoane">
        <button class="buton-secundar em-buton-sec" id="${ids.da}">Da, am dovada transportului</button>
        <button class="buton-secundar em-buton-sec" id="${ids.nu}">Nu încă, emite factura</button>
      </div>
    </div>`;
  zona.querySelector("#" + ids.da).addEventListener("click", () => laRaspuns(true));
  zona.querySelector("#" + ids.nu).addEventListener("click", () => laRaspuns(false));
  aduInVedere(zona);
}

// [lotul 12, C157 / C84] avertismentele emiterii (`avertismente` din răspuns: neplătitorul neînregistrat art.317, livrarea fără dovada
// transportului) sub confirmare, prin calea unică a mesajelor (DS cap.6, `arataMesaj(…, "avert")`) — factura e emisă, nu refuzată
// [lotul 13, C199 / 550 — decizia Costin, verbatim: „VIES indisponibil = avertisment și reîncercare, nu refuz (550).”] Factura s-a emis cu
// scutirea, iar VIES n-a răspuns: butonul reîncearcă verificarea codului clientului (aceeași rută ca „Verifică” de la client) și spune
// rezultatul — valid, invalid (livrarea nu e scutită: corecția prin stornare) sau din nou indisponibil.
function reverificaVies(zona, cod) {
  const b = document.createElement("button");
  b.type = "button"; b.className = "buton-secundar"; b.id = "em-vies-reincearca"; b.textContent = "Reîncearcă verificarea în VIES";
  b.dataset.actiune = "GET /tenants/{tenant_id}/verifica-vies";
  const rez = document.createElement("div"); rez.id = "em-vies-rez";
  zona.appendChild(b); zona.appendChild(rez);
  b.addEventListener("click", async () => {
    b.disabled = true;
    try {
      const v = await api.get(`/tenants/${zona.dataset.tenant}/verifica-vies?cod_tva=${encodeURIComponent(cod)}`);
      const st = v.stare || (v.valid ? "valid" : "indisponibil");
      if (st === "valid") arataMesaj(rez, `Codul ${cod} e valid în VIES${v.nume ? " (" + v.nume + ")" : ""}: scutirea livrării se păstrează.`, "ok");
      else if (st === "invalid") arataMesaj(rez, `Codul ${cod} e invalid în VIES: livrarea nu e scutită (Cod fiscal art.294 alin.(2) lit.a). Corectează factura prin stornare și emite-o cu TVA românesc.`, "eroare");
      else arataMesaj(rez, `VIES tot nu răspunde pentru ${cod}. Reîncearcă peste câteva minute.`, "avert");
    } catch (e) { arataMesaj(rez, (e && e.mesaj) || "VIES nu răspunde acum. Reîncearcă peste câteva minute.", "avert"); }
    b.disabled = false;
  });
}

// [lotul 13, 680] monedele facturii — aceeași listă la „Emite factură” și pe șablonul facturii recurente (situații identice, soluții identice)
export const MONEDE_FACTURA = [["RON", "RON (lei)"], ["EUR", "EUR"], ["USD", "USD"], ["GBP", "GBP"], ["CHF", "CHF"], ["HUF", "HUF"], ["PLN", "PLN"]];
export function optiuniMoneda(aleasa) {
  return MONEDE_FACTURA.map(([v, t]) => `<option value="${v}"${v === aleasa ? " selected" : ""}>${t}</option>`).join("");
}

const NUME_EMIS = { factura: ["Factura", "emisă"], proforma: ["Proforma", "emisă"], aviz: ["Avizul", "emis"] };
// [AC995] nota automată refuzată (`contare.stare` = „refuzata”): factura rămâne emisă și necontată, cu motivul și locul din care se contează
export function textNecontata(contare) {
  if (!contare || contare.stare !== "refuzata") return [];
  const motiv = String((contare.afirmatie || {}).motiv || "").replace(/\.\s*$/, "");
  return [`Factura a rămas necontată${motiv ? `: ${motiv}` : ""}. Verifică, apoi apasă «Contează» pe rândul ei din Istoric facturi.`];
}
export function arataAvertismenteEmitere(zona, avertismente) {
  (avertismente || []).forEach((a) => {
    const z = document.createElement("div");
    z.className = "em-avertisment-emitere";
    zona.appendChild(z);
    arataMesaj(z, a, "avert");
  });
}

// [punte_stoc_v1 → C63] ce s-a descărcat din gestiune la „Da, pleacă marfa” (gol fără descărcare) — același text la emitere și la transformare
export function textDescarcare(d) {
  if (!d) return "";
  const nd = (d.descarcate || []).length, ne = (d.erori || []).length;
  return ` · ${cate(nd, "articol descărcat", "articole descărcate")} din gestiune` + (ne ? ` (${ne} nu — stoc insuficient)` : "");
}

// [lotul 11, deficiența 428] ce s-a întâmplat cu TVA-ul unei facturi emise în sistemul TVA la încasare, din contarea ei (`contare_facturi.
// contabilizeaza`: `regim_tva_incasare`) — același text la emitere, la transformarea proformei / avizului și la stornare (gol pe regulile
// generale). Temei: CF art.282 alin.(3) (exigibil la încasare), alin.(10) (stornarea anulează întâi TVA-ul rămas neexigibil).
// [17.5-Z28, P13, AC1066] clientul din portal (rolul sesiunii, citit la fiecare apel: o schimbare de rol schimbă textul) primește aceeași
// semnificație fără conturi; contabilul păstrează textul cu 4428.
export function textTvaIncasare(contare, client = sesiune.rol() === "client") {
  const rg = contare && contare.regim_tva_incasare;
  if (rg === "incasare") return client ? " · TVA devine exigibilă la încasare; factura poartă mențiunea „TVA la încasare”"
    : " · TVA la încasare: TVA-ul e pe 4428 și devine exigibil la încasare; factura poartă mențiunea „TVA la încasare”";
  if (rg === "storno_incasare") return client ? " · TVA la încasare: stornarea anulează întâi TVA-ul încă neexigibil al facturii stornate, restul devine exigibil la data stornării"
    : " · TVA la încasare: stornarea anulează întâi TVA-ul rămas neexigibil pe factura stornată (4428), restul e exigibil la data stornării";
  return "";
}

// [lotul 11, decizia Costin 10.3: „Rotunjirea TVA: o singură regulă pe toată aplicația, cea cerută de validatorul e-Factura.”] Oglinda
// EXACTĂ (aritmetică pe întregi, fără virgulă mobilă) a regulii din `core/tva_calcul.py` (EN 16931): valoarea netă a liniei la ban
// (BR-DEC-23), baza pe cotă = suma lor (BR-S-08), TVA-ul pe cotă = baza × cotă / 100 rotunjit o dată, jumătatea în sus (BR-CO-17), TVA-ul
// total = suma pe cote (BR-CO-14). Ecranul arată ce va scrie serverul; paritatea cu Python: `core/test_lot11_t_tva_unica.py` (Node).
// Întoarce {pe_cote: {cota: {baza, tva}}, baza, tva} în lei (numere cu 2 zecimale).
// BigInt(...) și nu literalele `1n`: analizorul JS al gărzilor (acorn -> JSON, `core/arbore_js.py`) nu serializează un literal BigInt
const _BI = BigInt, _ZECE = BigInt("10");   // baza zecimală (din text: nu e o cotă)
function _zec(x) {   // număr / text -> [întreg BigInt, zecimale]
  let s = String(x == null || x === "" ? 0 : x).trim();
  if (/e/i.test(s)) s = Number(s).toFixed(10);
  const neg = s.startsWith("-"); if (neg) s = s.slice(1);
  const [i, f = ""] = s.split(".");
  return [(neg ? _BI(-1) : _BI(1)) * _BI((i || "0") + f), f.length];
}
function _laBan(n, z) {   // n / 10^z -> bani (BigInt), jumătatea departe de zero (ROUND_HALF_UP pe valoarea absolută)
  if (z <= 2) return n * _ZECE ** _BI(2 - z);
  const d = _ZECE ** _BI(z - 2), a = n < _BI(0) ? -n : n, r = (a + d / _BI(2)) / d;
  return n < _BI(0) ? -r : r;
}
export function tvaDocument(linii) {
  const baze = new Map();
  (linii || []).forEach((l) => {
    if (!l) return;
    const [c, zc] = _zec(l.cantitate), [p, zp] = _zec(l.pret_unitar);
    const net = _laBan(c * p, zc + zp);
    const cota = Number(l.cota_tva || 0);
    baze.set(cota, (baze.get(cota) || _BI(0)) + net);
  });
  const pe_cote = {};
  let baza = _BI(0), tva = _BI(0);
  baze.forEach((b, cota) => {
    const [k, zk] = _zec(cota);
    const t = _laBan(b * k, zk + 4);   // (bani / 100) × (cotă / 100) lei -> bani
    pe_cote[cota] = { baza: Number(b) / 100, tva: Number(t) / 100 };
    baza += b; tva += t;
  });
  return { pe_cote, baza: Number(baza) / 100, tva: Number(tva) / 100 };
}

// ---------- CIORNA FACTURII ----------
// [lotul 07.10 pct.2, comanda Costin 06.10.2026 — GRAV, factura pierdută a treia oară] „O factură începută rămâne păstrată
// oricum ar naviga contabilul în aplicație, până o emite sau o abandonează explicit.” Ce s-a scris e o CIORNĂ a utilizatorului pe
// firmă: scrisă la fiecare modificare, citită la deschiderea formularului, ștearsă NUMAI la emitere, la „Renunță la factură” sau
// când omul golește formularul.
// [deficiența 495, lotul 12] „Ciorna facturii e salvată doar în browser; pe alt calculator nu se regăsește.” Locul ciornei e acum
// SERVERUL (`core/ciorne_formular.py`, pe utilizator + firmă). Browserul ține doar copia NETRIMISĂ: fiecare modificare se scrie întâi
// aici (o reîncărcare imediată nu pierde ultima tastă), apoi pleacă la server; după ce serverul a primit-o, copia locală se șterge.
// La deschidere (`incarcaCiorna`), o copie rămasă în browser — netrimisă, sau ciorna veche de dinainte de 495 — se urcă întâi pe
// server și e cea refăcută; altfel se reface ciorna de pe server (scrisă de pe orice calculator).
// Gard: `core/test_lot0710_ui.py` (drumurile de ștergere, cheia pe utilizator + firmă), `core/test_lot12_emit_ciorna.py`.
function cheieCiorna(tenantId) {
  const u = sesiune.user();
  return `iconta_ciorna_factura:${u && u.id != null ? u.id : "anonim"}:${tenantId}`;
}
// [495] transportul ciornei spre server e cel comun al ciornelor de formular (`ciorna_formular.js`, `ciornaPeServer`): copia netrimisă
// în browser, trimisă după o pauză de tastare, ștearsă din browser după ce serverul a primit-o; cererile pleacă pe rând
const _transport = (tenantId) => ciornaPeServer(cheieCiorna(tenantId),
  (sesiune.user() || {}).rol === "client" ? `/portal/${tenantId}/ciorne-formular/factura` : `/tenants/${tenantId}/ciorne-formular/factura`)   /* [17.5-Z24, AC1002.1] */;
const _ciorne = {};          // tenantId -> ciorna citită la deschidere (`incarcaCiorna`) și ținută la zi de `scrieCiorna`
// La deschiderea formularului: ciorna serverului (scrisă de pe orice calculator); copia netrimisă din browser, dacă e mai nouă (sau
// serverul n-are nimic — ciorna veche, de dinainte de 495), urcă pe server și e ea cea refăcută. Una mai veche decât a serverului
// (lăsată pe calculatorul ăsta, între timp continuată pe altul) se aruncă: rămâne factura continuată.
export async function incarcaCiorna(tenantId) {
  _ciorne[tenantId] = await _transport(tenantId).incarca();
  return _ciorne[tenantId];
}
export function citesteCiorna(tenantId) {
  return _ciorne[tenantId] || null;
}
function scrieCiorna(tenantId, c) {
  _ciorne[tenantId] = c;
  _transport(tenantId).scrie(c);
}
export function stergeCiorna(tenantId) {
  const t = _transport(tenantId);
  const exista = _ciorne[tenantId] != null;   // formularul gol, tastat din nou: nicio cerere la server
  _ciorne[tenantId] = null;
  t.sterge(exista);
}

// [deficiența 488, lotul 12] „lista de articole fără căutare, greu de folosit la sute de articole”. Căutarea într-o listă derulantă:
// la fiecare tastă în `intrare`, lista păstrează numai opțiunile care conțin textul (în eticheta lor sau în `data-cauta`, ex. codul de
// bare), fără diacritice și majuscule; opțiunea goală („— fără articol —”, „— alege —”) și cea deja aleasă rămân mereu, deci căutarea nu
// schimbă alegerea. Nimic potrivit: o linie inactivă spune asta. Generică — orice listă lungă a aplicației o poate primi.
function _faraDiacritice(t) {
  return String(t || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim();
}
export function cautaInLista(intrare, lista) {
  const toate = [...lista.options].map((o) => ({ html: o.outerHTML, valoare: o.value,
    text: _faraDiacritice(o.textContent + " " + (o.dataset.cauta || "")) }));
  intrare.addEventListener("input", () => {
    const q = _faraDiacritice(intrare.value), ales = lista.value;
    const pastrate = toate.filter((o) => o.valoare === "" || o.valoare === ales || !q || o.text.includes(q));
    // [17.5-Q8, DS.4 / F023] „nimic” numai când nicio opțiune nu conține textul — și cea deja aleasă contează (căutarea „Marfa A” cu „Marfa A” aleasă
    // nu mai scrie „Nimic din listă…” deasupra ei)
    const nimic = q && !toate.some((o) => o.valoare !== "" && o.text.includes(q))
      ? `<option value="" disabled>Nimic din listă nu conține „${esc(intrare.value.trim())}”</option>` : "";
    const goale = pastrate.filter((o) => o.valoare === "").map((o) => o.html).join("");
    lista.innerHTML = goale + nimic + pastrate.filter((o) => o.valoare !== "").map((o) => o.html).join("");
    lista.value = ales;
  });
}

// [17.5-Q8, STOC.6] amprenta acestei deschideri a aplicației: răspunsurile porților de emitere păstrate în ciornă valorează numai în ea
const _SESIUNE_PAGINII = Math.random().toString(36).slice(2) + Date.now().toString(36);

// ---------- FORMULAR EMITERE ----------
// [331] UM-ul propus unei linii de servicii: cod E48 în e-Factura și D406 (`efactura_send._UM`, `d406.UOM_UNECE`); îl folosește și șablonul
// facturii recurente (lotul 13, regula UM)
export const UM_SERVICIU = "serv.";

// [17.5-Z21, AC853.1] după emitere, câmpurile documentului emis (antet, client, linii, clasificare) sunt numai de citit; confirmarea, butoanele ei
// și bara de jos rămân active
export function ingheataDocumentul(corp) {
  corp.dataset.emisa = "1";
  corp.querySelectorAll("#em-fila-factura, #em-fila-tva").forEach((z) =>
    z.querySelectorAll("input, select, textarea, button").forEach((e) => { e.disabled = true; }));
}

function formularEmitere(corp, nav, tenantId, num, opt) {
  const dinPortal = !!opt.client || sesiune.rol() === "client";
  const actiuneEmitere = dinPortal ? "POST /portal/{tenant_id}/facturi/emite" : "POST /tenants/{tenant_id}/facturi/emite";
  delete corp.dataset.emisa;   // [17.5-Z21, AC853.1] formular nou
  if (nav && nav.setInapoi) nav.setInapoi(opt.inapoi || undefined);  // emitere_inapoi_v1
  // [lotul 07.10 B, DS cap.17 corectat] PRESELECȚIE PERMISĂ: moneda RON e cazul uzual, se vede înainte de emitere și se schimbă
  let monedaSel = "RON";
  // [B1 D300] Tara partenerului decide ruta in generator (RO->intern, UE->livrare IC/taxare inversa, non-UE->export): lista țărilor și
  // deducerea din CUI stau în `tari_partener.js` (sursa unică, și pentru șablonul facturii recurente — lotul 12, C160)
  // [C61, decizia Costin 19.10.2026 „Da, câmpuri și la român”] județul clientului român: codul (ISO 3166-2:RO, ca `dcod_JudetAuto` din
  // ANAF și `efactura_send._JUD`), afișat cu numele; aceeași listă ca `factura_pdf.JUDETE_NUME` (paritatea: core/test_c61_adresa_client_ro.py)
  const JUDETE_RO = [["AB","Alba"],["AR","Arad"],["AG","Argeș"],["BC","Bacău"],["BH","Bihor"],["BN","Bistrița-Năsăud"],["BT","Botoșani"],
    ["BV","Brașov"],["BR","Brăila"],["BZ","Buzău"],["CS","Caraș-Severin"],["CL","Călărași"],["CJ","Cluj"],["CT","Constanța"],["CV","Covasna"],
    ["DB","Dâmbovița"],["DJ","Dolj"],["GL","Galați"],["GR","Giurgiu"],["GJ","Gorj"],["HR","Harghita"],["HD","Hunedoara"],["IL","Ialomița"],
    ["IS","Iași"],["IF","Ilfov"],["MM","Maramureș"],["MH","Mehedinți"],["MS","Mureș"],["NT","Neamț"],["OT","Olt"],["PH","Prahova"],
    ["SM","Satu Mare"],["SJ","Sălaj"],["SB","Sibiu"],["SV","Suceava"],["TR","Teleorman"],["TM","Timiș"],["TL","Tulcea"],["VS","Vaslui"],
    ["VL","Vâlcea"],["VN","Vrancea"],["B","București"]];
  // [lotul 07.10 B, DS cap.17 corectat] țara se DEDUCE din CUI-ul partenerului (`taraDinCui`), vizibil și modificabil; fără prefix = RO
  // [274b] categoria de TVA a liniei cu 0% (core/categorii_tva, de la server): obligatorie la plătitor; la neplătitor e „O”, automat
  const CATEG = num.categorii_tva || [];
  const C331 = num.categorii_331 || [];
  const optiuniTara = _optiuniTara();
  const inapoi = opt.inapoi || (() => nav.inapoi());
  const numarProxim = numarCuSerie(num.serie, String(num.urmator_numar));   // [lotul 11, 443] „F6 nr. 1”, nu „F61”
  // [17.5-F7, AC205] fereastra e formularul butonului „Emite factură” (`data-formular`, piesa cadrului): câmpurile cerute (`required`) primesc „*”, iar cât unul
  // vizibil și activ e gol, butonul e cenușiu cu „Completează: …” în bară (cadru.js `_lipsuri`); refuzul serverului rămâne plasa
  corp.setAttribute("data-formular", "");

  corp.innerHTML = `

    <div class="em-ciorna" id="em-ciorna" role="note"></div>
    <div class="pr-cap">
      <h2 class="pf-titlu">Emite factură <span class="semne-ajutor">${semnAjutorGrup(["F025", "F172", "F252", "F254"], "Emite factură")}</span></h2>
      <span class="em-numar" id="em-emisa-nr" role="status" style="margin-left:auto;margin-right:6px" hidden></span>
      <span class="em-numar" id="em-numar">${num.serie ? `Seria <b>${esc(numarCuSerie(num.serie, ""))}</b> · ` : ""}nr. <b>${esc(String(num.urmator_numar))}</b></span>
    </div>
    <div class="rap-tabs" style="align-items:center">
      <div role="tablist" aria-label="Părțile facturii" style="display:flex;gap:6px">
      <button type="button" class="rap-tab rap-tab-activ" role="tab" aria-selected="true" data-fila="factura" data-fara-actiune="alegerea secțiunii — nu scrie nimic">Factură<span class="rap-tab-nr"></span></button>
      <button type="button" class="rap-tab" role="tab" aria-selected="false" data-fila="tva" data-fara-actiune="alegerea secțiunii — nu scrie nimic">Clasificare TVA și bon fiscal<span class="rap-tab-nr"></span></button>
      </div>
      <div class="em-pregatire" id="em-pregatire" role="note" style="margin-left:auto;padding-bottom:4px"></div>
    </div>
    <div class="em-fila em-fila-doua" id="em-fila-factura" data-fila="factura" role="tabpanel">
    <div>
    <div class="em-sectiune em-date-doc" style="margin-top:4px">
      <div class="em-doc-antet"><div class="em-eticheta">Document</div></div>
      <div class="em-tip-rand"><span class="camp-eticheta" id="em-tip-et">Tipul documentului</span>
        <select id="em-tip" class="camp-input" aria-labelledby="em-tip-et" data-butoane="">
          <option value="factura" selected>Factură</option>
          <option value="proforma">Proforma</option>
          <option value="aviz">Aviz de însoțire</option>
        </select></div>
      <div class="em-date-rand">
        <label class="camp"><span class="camp-eticheta">Seria și numărul</span>
          <span class="em-serie-nr" id="em-serie-nr">${num.serie ? esc(num.serie) + " · " : "fără serie (se cere la emitere) · "}următorul număr: ${esc(String(num.urmator_numar))}</span>
          <button type="button" class="btn-link" id="em-schimba-serie" data-actiune="PUT /tenants/{tenant_id}/facturi/numerotare">Schimbă seria / numerotarea</button></label>
        <label class="camp"><span class="camp-eticheta">Data emiterii<span class="oblig">*</span></span>
          <input class="camp-input" id="em-data" type="date" value="${dataIso()}"></label>
        <label class="camp"><span class="camp-eticheta">Data scadenței</span>
          <input class="camp-input" id="em-scadenta" type="date"></label>
      </div>
      <p class="camp-ajutor" id="em-scadenta-ajutor" title="Scadența intră în scadențar; o factură fără scadență nu are termen de plată urmărit.">${num.scadenta_zile ? `Propusă la ${cate(num.scadenta_zile, "zi", "zile")} de la emitere (${esc(num.scadenta_temei || "")}); o poți schimba.` : "Scadența intră în scadențar; fără ea, factura nu are termen de plată urmărit."}</p>
      <div class="caseta-info" id="em-tva-incasare" role="note" hidden><div class="ci-mesaj"></div></div>
    </div>

    <div class="em-sectiune" style="margin:12px 0 0">
      <div class="em-eticheta">Client</div>
      <div class="em-client-grila">
      <div><label class="camp-eticheta" for="em-cui">CUI beneficiar</label>
      <div class="em-benef">
        <input class="camp-input em-cui" id="em-cui" placeholder="ex: RO12345678" autocomplete="off" required>
        <button class="buton-secundar em-buton-sec" id="em-verifica">Verifică</button>  <!-- [p114_buton_anaf: eticheta neutra, acopera ANAF+VIES] -->
      </div>
      <label class="set-bifa em-pf" for="em-pf"><input type="checkbox" id="em-pf"><span id="em-pf-et">Partener persoană fizică fără cod fiscal</span></label></div>
      <div><label class="camp-eticheta" for="em-tara">Țara partenerului</label>   <!-- [17.5-F154, AC326] lângă codul fiscal: identitatea partenerului (cod + țară) se vede și se corectează împreună -->
      <select class="camp-input" id="em-tara">${optiuniTara}</select></div>
      <div><label class="camp-eticheta" for="em-nume">Denumire beneficiar<span class="oblig">*</span></label>
      <input class="camp-input em-nume" id="em-nume" autocomplete="off" required></div>
      <div class="em-client-lat"><label class="camp-eticheta" for="em-adresa">Adresă beneficiar (art. 319)</label>
      <textarea class="camp-input em-adresa" id="em-adresa" rows="1" autocomplete="off" required></textarea></div>
      </div>
      <div class="em-cui-stare" id="em-cui-stare"></div>
      <div class="camp-ajutor" id="em-cui-sursa"></div>
    </div>

    </div>
    <div>
    <div class="em-sectiune" style="margin-top:4px">
      <div class="em-eticheta">Sume</div>
      <div class="camp-eticheta">Linie: denumire · cantitate · preț unitar <span class="oblig">*</span> <details class="ds-detalii-linie"><summary>▾ detalii</summary><span class="tip-micut">${opt.tvaProfil === false ? "(firma nu e plătitoare de TVA: liniile nu poartă TVA — regim special de scutire, art. 310 Cod fiscal)" : "(la un articol din stoc, cota TVA vine din articol; la o linie fără articol, cota e propusă pe baza denumirii — verifică încadrarea și schimb-o din listă dacă e altfel; răspunderea corectitudinii cotei îți aparține, iar schimbarea se consemnează)"}</span></details></div>
      <div class="em-linie-antet" aria-hidden="true"><span>Denumire</span><span class="ant-cant">Cant.</span><span class="ant-um">UM</span><span class="ant-pret">Preț</span><span class="ant-cota">Cotă</span><span></span></div>
      <div class="em-linii" id="em-linii"></div>
      <button class="buton-secundar em-buton-sec" id="em-add-linie" data-fara-actiune="rând în formular; salvarea formularului poartă acțiunea">+ Adaugă linie</button>
    </div>

    <div class="em-total" id="em-total"></div>
    <div class="em-moneda-rand">
      <label class="em-moneda-eticheta" for="em-moneda">Monedă</label>
      <select class="camp-input" id="em-moneda" data-actiune-camp="${dinPortal ? "POST /portal/{tenant_id}/facturi/previzualizare-lei" : "POST /tenants/{tenant_id}/facturi/previzualizare-lei"}">
        ${optiuniMoneda("RON")}
      </select>
      <span class="em-moneda-nota" id="em-moneda-nota"></span>
    </div>
    <div class="fd-valuta" id="em-valuta" aria-live="polite" hidden></div>
    </div>
    </div>
    <div class="em-fila" id="em-fila-tva" data-fila="tva" role="tabpanel" hidden>
    <div class="em-sectiune" style="margin-top:4px">
      <div class="em-eticheta">Clasificare TVA (D300)</div>
      <div class="em-grila-doc">
      <div><label class="camp-eticheta" for="em-oras" id="em-oras-et">Localitatea clientului</label>
      <input class="camp-input" id="em-oras" type="text" maxlength="100"></div>
      <div><label class="camp-eticheta em-ro" for="em-judet">Județul clientului</label>
      <select class="camp-input em-ro" id="em-judet"><option value="">— alege —</option>${JUDETE_RO.map(([c, n]) => `<option value="${c}">${esc(n)}</option>`).join("")}</select></div>
      <div><label class="camp-eticheta" for="em-tipop">Tip operațiune</label>
      <select class="camp-input" id="em-tipop" data-butoane="">
        <option value="normal" selected>Operațiune normală</option>
        <option value="avans">Avans încasat</option>
        <option value="regularizare_avans">Regularizare avans</option>
      </select>
      <div id="em-alege-avans" hidden><label class="camp-eticheta" for="em-avans">Avans documentat disponibil</label>
      <select class="camp-input" id="em-avans"><option value="">— alege —</option></select>
      <label class="camp-eticheta" for="em-avans-baza">Baza de regularizat (lei)</label>
      <input class="camp-input" id="em-avans-baza" type="number" step="0.01" min="0.01"><span id="em-avans-stare" role="status"></span></div></div>
      <div><label class="camp-eticheta" for="em-bon-nr">Emisă pe baza bonului fiscal — nr. bon (dacă e cazul)</label>
      <input class="camp-input" id="em-bon-nr" type="text" maxlength="30" placeholder="ex. 0042"></div>
      <div><label class="camp-eticheta" for="em-bon-data">Data bonului fiscal</label>
      <input class="camp-input" id="em-bon-data" type="date"></div>
      <!-- câmpurile care apar numai la nevoie (regiunea clientului străin, categoria taxării inverse) stau la urmă: celula lor goală nu se vede -->
      <div><label class="camp-eticheta em-strain" for="em-regiune" hidden>Regiunea clientului (provincie, land, comitat)</label>
      <input class="camp-input em-strain" id="em-regiune" type="text" maxlength="100" hidden></div>
      <div><label class="camp-eticheta" for="em-c331" id="em-c331-et" hidden>Categoria produsului cu taxare inversă (art.331; codul din D394)</label>
      <select class="camp-input" id="em-c331" hidden><option value="">— alege —</option>${C331.map((c) => `<option value="${esc(c.cod)}">${esc(c.eticheta)}</option>`).join("")}</select></div>
      </div>
      <p class="camp-ajutor">Pentru o factură cerută de client pentru un bon deja emis: vânzarea e în raportul Z, deci factura nu se mai numără a doua oară (D300, D394, evidență, stoc). Pe factură apare „conform bon fiscal nr./data”.</p>
    </div>
    </div>
    <div class="bara-fixa"><div class="em-rezultat" id="em-rezultat"></div><div class="em-actiuni">
      <button class="buton-primar em-emite" id="em-emite" data-actiune="${actiuneEmitere}">Emite factură</button>
    </div></div>`;

  // [comanda Costin 05.10.2026 pct.2] „Datele firmei care blochează emiterea se verifică la deschiderea «Emite factură», nu după
  // completarea întregului formular.” Lipsurile vin de la server (aceeași regulă ca refuzul emiterii, `capital_social.lipsa`).
  // „Emite” rămâne inactiv cu motivul vizibil; la revenirea din Date firmă (`nav:revenire`) se reverifică.
  // [lotul 14, 687] formularul pe două file (un singur panou la vedere; toate câmpurile rămân în pagină). Un câmp refuzat dintr-o filă
  // ascunsă aduce fila la vedere (eroarea nu se pierde), iar eticheta filei poartă numărul câmpurilor refuzate.
  const arataFila = (fila) => {
    corp.querySelectorAll(".em-fila").forEach((p) => { p.hidden = p.dataset.fila !== fila; });
    corp.querySelectorAll(".rap-tab[data-fila]").forEach((b) => { b.classList.toggle("rap-tab-activ", b.dataset.fila === fila); b.setAttribute("aria-selected", String(b.dataset.fila === fila)); });
  };
  const marcheazaFile = () => corp.querySelectorAll(".rap-tab[data-fila]").forEach((b) => {
    const n = corp.querySelectorAll(`#em-fila-${b.dataset.fila} .camp-invalid`).length;
    const nr = b.querySelector(".rap-tab-nr"), txt = n ? String(n) : "";
    if (nr.textContent !== txt) nr.textContent = txt;   // numai când se schimbă: scrierea aceluiași text ar chema din nou observatorul de mai jos
  });
  corp.querySelectorAll(".rap-tab[data-fila]").forEach((b) => b.addEventListener("click", () => arataFila(b.dataset.fila)));
  new MutationObserver((ms) => {
    for (const m of ms) for (const nod of m.addedNodes) {
      const f = nod.nodeType === 1 && nod.matches(".msg-eroare") ? nod.closest(".em-fila") : null;
      if (f && f.hidden && !corp.querySelector(".em-fila:not([hidden]) .camp-invalid")) arataFila(f.dataset.fila);
    }
    marcheazaFile();
  }).observe(corp, { childList: true, subtree: true });
  corp.addEventListener("input", () => setTimeout(marcheazaFile, 0));
  corp.addEventListener("change", () => setTimeout(marcheazaFile, 0));
  const zonaPreg = corp.querySelector("#em-pregatire");
  const btnEmite = corp.querySelector("#em-emite");
  let motivDateFirma = "";
  // [AC848] neplătitorul: cifra de afaceri a anului față de plafonul scutirii (CF art.310), la data facturii (`facturi/numerotare?data=`)
  let plafonScutire = (num && num.plafon_scutire) || null;
  const MOTIV_PLAFON = "Factura depășește plafonul regimului special de scutire";
  function aratăPregatirea(n) {
    const lipsuri = (n && n.lipsuri_firma) || [];
    if (!lipsuri.length) {
      zonaPreg.innerHTML = "";
      if (motivDateFirma && btnEmite.dataset.motivInactiv === motivDateFirma) activ(btnEmite);
      motivDateFirma = "";
      btnEmite.disabled = false;
      return;
    }
    // [lotul 14, 687] lipsurile din Date firmă = un card de un rând (textul întreg în fereastra lui), cu butonul „Deschide Date firmă” alături
    zonaPreg.innerHTML = `<div style="display:flex;flex-wrap:wrap;gap:10px;align-items:center"><div id="em-pregatire-card"></div><div class="ca-actiuni" id="em-pregatire-actiuni"></div></div>`;
    siraCarduri(zonaPreg.querySelector("#em-pregatire-card"), [{ id: "lipsuri", ton: "eroare", titlu: "Înainte de a emite",
      text: `Înainte de a emite lipsește din Date firmă: ${lipsuri.join(", ")}.${n.mesaj_la_salvare ? " " + n.mesaj_la_salvare : ""}`,   // [17.5-S, 11] și ce va cere salvarea: tot ce lipsește, într-un singur loc
      deschide: (c) => { c.innerHTML = `<h2 class="pf-titlu">Înainte de a emite ${semnAjutor("F286")}</h2><div class="caseta-atentie"><div class="ca-mesaj pe-randuri">${esc(n.mesaj_lipsuri || "")}</div></div>`; } }], nav);
    btnEmite.disabled = true;
    motivDateFirma = "Completează întâi în Date firmă: " + lipsuri.join(", ");
    inactiv(btnEmite, motivDateFirma);
    butonSpreEcran(zonaPreg.querySelector("#em-pregatire-actiuni"), "date_firma", nav, tenantId,
      { id: "em-date-firma-sus", clasa: "buton-secundar", inapoiLa: "factură", camp: n.camp_ecran || null, marcheaza: n.campuri_lipsa || [] });
  }
  function aratăNumarul(n) {
    const sn = corp.querySelector("#em-serie-nr"), nr = corp.querySelector("#em-numar");
    if (sn) sn.textContent = (n.serie ? n.serie + " · " : "fără serie (se cere la emitere) · ") + "următorul număr: " + n.urmator_numar;
    // [17.5-K59, AC789] seria în antet în aceeași formă ca în Istoric facturi (`numarCuSerie` taie separatorul de la capăt: „F3X”, nu „F3X-”)
    if (nr) nr.innerHTML = (n.serie ? `Seria <b>${esc(numarCuSerie(n.serie, ""))}</b> · ` : "") + `nr. <b>${esc(String(n.urmator_numar))}</b>`;
  }
  // [lotul 11, deficiența 428] sistemul TVA la încasare LA DATA FACTURII, în cuvintele serverului (`tva_incasare.text_regim_emitere`):
  // TVA pe 4428 cu mențiunea „TVA la încasare”, sau — înaintea intrării / după ieșire — TVA la emitere (CF art.282 alin.(3), (7))
  function aratăRegimulTva(n) {
    const z = corp.querySelector("#em-tva-incasare");
    const t = n && n.tva_incasare;
    z.hidden = !t;
    z.querySelector(".ci-mesaj").textContent = t ? t.mesaj : "";
  }
  aratăPregatirea(num);
  aratăRegimulTva(num);
  // reîncarcă ce depinde de Date firmă și de DATA facturii: lipsurile, numerotarea, cotele permise la data aleasă
  const cererePregatire = ultimaCerere();   // [C103] data facturii schimbată în șir: numai numerotarea și cotele ultimei date ajung pe ecran
  async function reincarcaPregatirea() {
    if (corp.dataset.emisa === "1") return;   // [17.5-Z21, AC853.1] documentul e emis: pregătirea celui următor vine cu «Factură nouă»
    const actuala = cererePregatire();
    const data = (corp.querySelector("#em-data") || {}).value || dataIso();
    try {
      const n = await api.get(`/tenants/${tenantId}/facturi/numerotare?data=${encodeURIComponent(data)}`);
      if (!actuala() || corp.dataset.emisa === "1") return;
      aratăPregatirea(n); aratăNumarul(n); aratăRegimulTva(n);
      plafonScutire = n.plafon_scutire || null;
      recalc();
      const cote = (n.cote_permise && n.cote_permise.length) ? n.cote_permise : [];
      // altă perioadă de cote -> lista pe fiecare linie; [C103] cantitatea / prețul scrise între timp pe o linie nu se pierd
      if (cote.join(",") !== COTE.join(",")) {
        COTE = cote;
        // [15.1, F-A] o cotă care nu era valabilă la data nouă nu rămâne aplicată pe linie (21% la 15.06.2025): linia cere iar cota; 0% (fără TVA) rămâne
        linii.forEach((l) => { if (l && l.cota_tva != null && l.cota_tva !== 0 && !cote.includes(l.cota_tva)) { l.cota_tva = null; l.cota_propusa = null; } });
        pastreazaCampulActiv(corp, deseneazaLinii);
      }
    } catch { if (!actuala()) return; /* rămâne starea de dinainte */ }
  }
  // [17.5-F7, AC206] după emitere: numai numărul următor (seria și numărul din antet și din rândul „Seria și numărul”); butonul emis rămâne inactiv
  async function reincarcaNumarul() {
    const data = (corp.querySelector("#em-data") || {}).value || dataIso();
    try { aratăNumarul(await api.get(`/tenants/${tenantId}/facturi/numerotare?data=${encodeURIComponent(data)}`)); } catch { /* rămâne numărul de dinainte */ }
  }
  corp.addEventListener("nav:revenire", reincarcaPregatirea);
  corp.querySelector("#em-data").addEventListener("change", reincarcaPregatirea);
  // [lotul 07.10 pct.18] scadența PROPUSĂ = data emiterii + termenul legal (serverul dă zilele și temeiul, Legea 72/2013
  // art.3 alin.(3) lit.a); urmărește data emiterii până când omul o schimbă — de atunci rămâne a lui.
  const inScad = corp.querySelector("#em-scadenta");
  let scadentaScrisa = false;
  function propuneScadenta() {
    if (scadentaScrisa || !num.scadenta_zile) return;
    const d = (corp.querySelector("#em-data") || {}).value;
    if (!d) return;
    const t = new Date(d + "T00:00:00");
    t.setDate(t.getDate() + Number(num.scadenta_zile));
    inScad.value = `${t.getFullYear()}-${String(t.getMonth() + 1).padStart(2, "0")}-${String(t.getDate()).padStart(2, "0")}`;
  }
  inScad.addEventListener("input", () => { scadentaScrisa = true; });
  inScad.addEventListener("change", () => { scadentaScrisa = true; });
  corp.querySelector("#em-data").addEventListener("change", propuneScadenta);
  corp.querySelector("#em-data").addEventListener("change", () => recalc());
  // [17.5-Z1, AC782] județul, țara și bifa persoanei fizice schimbă starea emiterii (modelul întreg, `recalc`)
  ["#em-judet", "#em-tara", "#em-pf"].forEach((id) => { const e = corp.querySelector(id); if (e) e.addEventListener("change", () => recalc()); });
  ["#em-cui", "#em-nume", "#em-adresa"].forEach((id) => { const e = corp.querySelector(id); if (e) e.addEventListener("input", () => recalc()); });   // [lotul 10, 7g] altă dată a facturii, alt curs BNR
  propuneScadenta();
  // [comanda Costin 05.10.2026 pct.4] seria se vede și se poate stabili: configurarea numerotării, într-o fereastră PESTE factură
  corp.querySelector("#em-schimba-serie").addEventListener("click", () =>
    nav.deschide("Numerotare facturi", (c2) => configureazaNumerotare(c2, nav, tenantId,
      Object.assign({}, opt, { dupaSalvare: () => nav.inapoi(), curenta: num.serie ? { serie: num.serie, urmator: num.urmator_numar } : null }), opt.tvaProfil, opt.tvaIncasare)));

  const zonaLinii = corp.querySelector("#em-linii");
  const linii = [];
  const articole = opt.articole || [];        // [punte_stoc_v1] F172: articole de stoc (gol la gratuit)
  let pleacaMarfaCurent = null;               // raspunsul la poarta "pleaca marfa acum?" pt emiterea curenta
  let semnMarfa = null;                       // [lotul 07.10 pct.17] articolele pentru care s-a dat răspunsul
  let dovadaTransportCurent = null;           // [lotul 12, C84] răspunsul la „Ai dovada transportului?” (livrarea intracomunitară)
  let semnDovada = null;                      // liniile de livrare intracomunitară pentru care s-a dat răspunsul

  // [lotul 13, regula UM — `facturi.MESAJ_UM_LIPSA`] UM-ul liniei noi pornește gol (nu „buc”): îl alege omul, sau vine vizibil de la
  // articolul / produsul din nomenclator; gol la emitere -> refuzul serverului lângă câmp
  const linieNoua = () => ({ descriere: "", cantitate: "", um: "", pret_unitar: "", cota_tva: null, cota_propusa: null, articol_id: null,
    categorie_tva: null, centru_cost_id: null });   // [lotul 13, 536] centrul de cost: gol = fără centru
  const centre = opt.centre || [];
  // [comanda Costin 05.10.2026 pct.3] „contabilul poate corecta cota; schimbarea rămâne consemnată (propus → ales, cine, când)”.
  // Cotele oferite = cele permise la data facturii, de la server (aceeași sursă ca validarea emiterii).
  let COTE = (num.cote_permise && num.cote_permise.length) ? num.cote_permise : [];   // se reîncarcă la schimbarea datei
  const platitor = opt.tvaProfil !== false;
  const _val = (x) => (x === "" || x == null) ? "" : esc(String(x));

  // randeaza O linie DIN MODEL (id-uri pozitionale em-l{i}-*, ca backendul sa lege eroarea de camp). Stergere/rand.
  function randLinie(i) {
    const l = linii[i];
    const inputsHtml = `
      <textarea class="camp-input em-l-den" id="em-l${i}-descriere" rows="1" data-actiune-camp="${dinPortal ? "POST /portal/{tenant_id}/facturi/cota-linie" : "POST /tenants/{tenant_id}/produse/potriveste"}" placeholder="Denumire (ex: pâine, consultanță)" aria-label="Denumire articol" autocomplete="off">${_val(l.descriere)}</textarea>
      <input class="camp-input em-l-cant" id="em-l${i}-cantitate" type="number" step="0.001" value="${_val(l.cantitate)}" placeholder="Cant." aria-label="Cantitate" title="Cantitate">
      <input class="camp-input em-l-um" id="em-l${i}-um" maxlength="10" value="${_val(l.um)}" aria-label="Unitate de măsură" title="Unitate de măsură">
      <input class="camp-input em-l-pret" id="em-l${i}-pret_unitar" type="number" step="0.01" value="${_val(l.pret_unitar)}" placeholder="Preț" aria-label="Preț unitar" title="Preț unitar">
      ${htmlCotaLinie("em-l" + i + "-cota", l, COTE, platitor)}
      <button type="button" class="buton-sters em-l-sterge" data-idx="${i}" title="Șterge">×</button>
      ${platitor ? htmlCategorieLinie("em-l" + i + "-categorie", l, CATEG) : ""}
      ${htmlCentru("em-l" + i + "-centru", "em-l-centru", centre, l.centru_cost_id, "Centrul de cost al liniei " + (i + 1))}`;
    if (articole.length) {
      // [deficiența 488, lotul 12] deasupra listei, căutarea după denumire sau cod de bare (`cautaInLista`); alegerea rămâne a omului
      const selArticol = `
        <input type="text" class="camp-input em-l-cauta-articol" id="em-l${i}-cauta-articol" aria-label="Caută articolul în stoc" placeholder="Caută articolul în stoc…" autocomplete="off" style="margin-bottom:4px">
        <select class="camp-input em-l-articol" id="em-l${i}-articol" aria-label="Articol de stoc" style="margin-bottom:6px">
          <option value="" data-optiune-goala>— fără articol (serviciu) —</option>
          ${articole.map((a) => `<option value="${a.id}"${String(a.id) === String(l.articol_id) ? " selected" : ""} data-den="${esc(a.denumire)}" data-um="${esc(a.um || "")}" data-cauta="${esc(a.barcode || "")}">${esc(a.denumire)} · ${esc(stocLaAlegere(a))}</option>`).join("")}
        </select>`;
      // [05.10.2026, comanda Costin pct.9] pe o firmă cu stoc, linia fără articol spune că marfa nu se descarcă din gestiune
      // [lotul 07.10 B, C12b] o atenționare, nu o eroare: casetă informativă (DS cap.5 — roșul rămâne pentru ce blochează)
      const faraArt = `<div class="caseta-info em-l-fara-articol" id="em-l${i}-fara-articol"${(l.descriere && !l.articol_id) ? "" : " hidden"}><span class="ci-mesaj">Linie fără articol de stoc: marfa de pe ea nu se descarcă din gestiune. Dacă e marfă, alege articolul; dacă e serviciu, lasă așa.</span></div>`;
      return `<div class="em-linie-wrap" data-idx="${i}">${selArticol}<div class="em-linie">${inputsHtml}</div>${faraArt}<div class="em-l-cota-mesaj" id="em-l${i}-cota-mesaj"></div></div>`;
    }
    return `<div class="em-linie" data-idx="${i}">${inputsHtml}</div>`;
  }

  // [deficiența 326, 18.10.2026] clientul din alt stat UE, cu codul de TVA VALID în VIES (verificat pe ecran): o linie de SERVICIU are
  // locul prestării la client (CF art.278 alin.(2)) — se propune cota 0 cu categoria „serviciu_extern”, nu 21%. Numai propunere, pe
  // liniile la care omul n-a ales el cota; schimbarea clientului (alt CUI / altă țară) o retrage.
  let viesValid = null;   // țara (codul VIES) pentru care codul de TVA al clientului a ieșit valid
  const clientUeVies = () => !!viesValid && corp.querySelector("#em-tara").value === viesValid && viesValid !== "RO";
  function propuneServiciuExtern(l) {
    if (!platitor || l.tipLinie !== "servicii" || l.cotaAleasa) return;
    const p = linii.indexOf(l);
    if (clientUeVies()) {
      l.cota_tva = 0; l.cota_propusa = 0; l.categorie_tva = "serviciu_extern"; l.categoriePropusa = true;
      setCota(l, "0%", 0);
      const sc = zonaLinii.querySelector("#em-l" + p + "-categorie");
      if (sc) { sc.hidden = false; sc.value = "serviciu_extern"; }
      actualizeazaC331();
    } else if (l.categoriePropusa) {   // clientul nu mai e UE valid: propunerea se retrage la cota denumirii
      l.categoriePropusa = false; l.categorie_tva = null;
      l.cota_tva = l.cotaDenumire == null ? null : l.cotaDenumire; l.cota_propusa = l.cota_tva;
      setCota(l, l.cota_tva == null ? "—" : `${l.cota_tva}%`, l.cota_tva);
    }
  }
  const repropuneLiniile = () => { linii.forEach(propuneServiciuExtern); recalc(); };

  // actualizeaza afisajul cotei pt OBIECTUL l la pozitia lui CURENTA (splice-safe cu fetch-ul async in zbor)
  function setCota(l, text, cota) {
    const p = linii.indexOf(l);
    if (p < 0) return;
    aratăCategoria(l);   // [274b] orice cotă stabilită (aleasă, propusă, golită) decide dacă se cere categoria
    const el = zonaLinii.querySelector("#em-l" + p + "-cota");
    if (!el) return;
    const cls = (cota === 11 ? " cota-11" : cota === 0 ? " cota-0" : cota != null ? " cota-21" : "");
    if (el.tagName === "SELECT") {   // plătitor: lista de cote, propunerea preselectată
      el.value = cota == null ? "" : String(cota);
      seteazaClasaCota(el, cota);
      el.title = l.cota_propusa == null ? "Cota TVA" : "Cota TVA — propusă: " + l.cota_propusa + "%";
      return;
    }
    el.textContent = text;
    el.className = "em-l-cota" + cls;
  }

  // [274b] categoria se cere numai pe linia cu 0%; o cotă schimbată de pe 0% o golește. Categoria produsului (art.331) se cere cât timp
  // o linie e cu taxare inversă.
  function aratăCategoria(l) {
    const p = linii.indexOf(l);
    const sc = p < 0 ? null : zonaLinii.querySelector("#em-l" + p + "-categorie");
    if (sc) {
      sc.hidden = l.cota_tva !== 0;
      if (l.cota_tva !== 0) { sc.value = ""; l.categorie_tva = null; }
    }
    actualizeazaC331();
  }
  function actualizeazaC331() {
    const are = linii.some((x) => x.categorie_tva === "taxare_inversa");
    ["#em-c331", "#em-c331-et"].forEach((s) => { const e = corp.querySelector(s); if (e) e.hidden = !are; });
  }

  // [pct.1b] ce a venit din PROPUNERE (prețul de vânzare din nomenclator, UM-ul articolului) nu e ales de om: când denumirea se
  // schimbă, propunerea nu mai e a liniei și se golește. Ce a scris omul (`pretPropus` / `umPropus` false) rămâne neatins.
  function golestePropunerea(l, pret, um) {
    if (l.pretPropus) { l.pret_unitar = ""; l.pretPropus = false; if (pret) pret.value = ""; }
    if (l.umPropus) { l.um = ""; l.umScris = false; l.umPropus = false; if (um) um.value = ""; }
  }

  // inputurile scriu in MODEL (nu re-randeaza -> fara pierdere de focus la tastare). Fetch-ul cotei capteaza
  // OBIECTUL l (nu indexul), deci scrie corect chiar daca intre timp un splice a reindexat lista.
  function legaLinie(i) {
    const l = linii[i];
    const den = zonaLinii.querySelector("#em-l" + i + "-descriere");
    const cant = zonaLinii.querySelector("#em-l" + i + "-cantitate");
    const pret = zonaLinii.querySelector("#em-l" + i + "-pret_unitar");
    const um = zonaLinii.querySelector("#em-l" + i + "-um");
    const faraArt = zonaLinii.querySelector("#em-l" + i + "-fara-articol");
    const selArt = zonaLinii.querySelector("#em-l" + i + "-articol");
    const aratăFaraArticol = () => { if (faraArt) faraArt.hidden = !(l.descriere && !l.articol_id); };
    const del = zonaLinii.querySelector('.em-l-sterge[data-idx="' + i + '"]');
    let timer = null;
    const cerereCota = ultimaCerere();   // [C103] denumirea scrisă în reprize: numai propunerea pentru ultima denumire ajunge pe linie
    den.addEventListener("input", () => {
      l.descriere = den.value.trim();
      // [comanda Costin 06.10.2026 pct.1c] denumirea scrisă de mână, diferită de articolul ales, DEZLEAGĂ linia de articol: altfel
      // „Carte – Ghid contabil 2026” pleca la emitere cu articolul „Marfa A” și se descărca din stocul lui (măsurat: articol_id
      // păstrat în cererea de emitere). Alegerea din listă scrie ea însăși denumirea articolului — aceea nu dezleagă.
      if (l.articol_id && selArt) {
        const o = selArt.selectedOptions[0];
        if (!o || (o.dataset.den || "").trim() !== l.descriere) { l.articol_id = null; selArt.value = ""; }
      }
      // [pct.1b] „Un preț pe care nu l-a ales nimeni nu se propune.” Prețul și UM-ul venite din propunere (articolul ales /
      // nomenclatorul) erau ale denumirii vechi: se golesc; propunerea denumirii noi (dacă are una) le pune la loc.
      golestePropunerea(l, pret, um);
      aratăFaraArticol();
      l.cota_tva = null;  // reset -> se repotriveste
      l.cotaAleasa = false; l.categoriePropusa = false; l.tipLinie = null; l.categorie_tva = null;   // [326] denumire nouă, propunere nouă
      clearTimeout(timer);
      const actuala = cerereCota();   // și o denumire scurtă / neplătitorul (fără cerere) opresc propunerea cerută înainte
      const d = l.descriere;
      if (d.length < 3) { setCota(l, "—"); recalc(); return; }
      // [lot 19 pct.4d] neplatitor: cota e 0 prin lege, nu o propunere — fara apel de potrivire (care ar fi dat 21)
      if (opt.tvaProfil === false) { l.cota_tva = 0; setCota(l, "0%", 0); recalc(); return; }
      setCota(l, "…");
      const zCota = zonaLinii.querySelector("#em-l" + linii.indexOf(l) + "-cota-mesaj");
      if (zCota) zCota.innerHTML = "";
      timer = setTimeout(async () => {
        try {
          const r = await api.post(dinPortal ? `/portal/${tenantId}/facturi/cota-linie` : `/tenants/${tenantId}/produse/potriveste`, { denumire: d, articol: !!l.articol_id, ...(dinPortal ? {} : { document_ai: documentAi }) });
          if (!actuala()) return;
          if (r && !r.ok && r.cod === "ARTICOL_FARA_COTA") {   // [274a] articolul de stoc fără cotă în nomenclator: se spune, cu drumul spre Produse
            const z = zonaLinii.querySelector("#em-l" + linii.indexOf(l) + "-cota-mesaj");
            if (z) {
              z.innerHTML = `<div class="caseta-atentie"><div class="ca-mesaj pe-randuri">${esc(r.mesaj)}</div></div>`;
              butonSpreEcran(z.querySelector(".caseta-atentie"), r.ecran, nav, tenantId, { clasa: "buton-secundar", inapoiLa: "factură" });
            }
            setCota(l, "—");
          } else if (r && r.ok) {
            // [lotul 12, C189] propunerea sosită DUPĂ ce omul a ales cota pe linie nu i-o mai înlocuiește: rămâne numai ca propunere
            // (titlul listei, jurnalul „propus → ales”, comanda Costin 05.10.2026 pct.3)
            l.cota_propusa = r.cota;
            if (l.cotaAleasa) { setCota(l, "", l.cota_tva); recalc(); return; }
            l.cota_tva = r.cota; l.cota_propusa = r.cota; l.cotaDenumire = r.cota; l.tipLinie = r.tip || null;
            setCota(l, r.cota === 0 ? "0%" : `${r.cota}%`, r.cota);
            // [05.10.2026, comanda Costin pct.9] din nomenclator: prețul și UM, numai unde omul n-a scris deja altceva
            const p = linii.indexOf(l);
            // [lotul 11, 449, patch B/P5] la cota 0 din nomenclator, categoria de TVA a produsului (și bunul cu taxare inversă) se propune
            if (r.cota === 0 && r.categorie_tva && !l.cotaAleasa) {
              l.categorie_tva = r.categorie_tva; l.categoriePropusa = true;
              const sc2 = zonaLinii.querySelector("#em-l" + p + "-categorie");
              if (sc2) { sc2.hidden = false; sc2.value = r.categorie_tva; }
              const c3 = corp.querySelector("#em-c331");
              if (r.categorie_331 && c3 && !c3.value) c3.value = r.categorie_331;
              actualizeazaC331();
            }
            if (r.um && !l.umScris) { l.um = r.um; l.umPropus = true; const e = zonaLinii.querySelector("#em-l" + p + "-um"); if (e) e.value = r.um; }
            if (monedaSel === "RON" && r.pret_unitar && (l.pret_unitar === "" || l.pret_unitar == null)) {   // prețul de vânzare din nomenclator: propunere
              l.pret_unitar = r.pret_unitar; l.pretPropus = true;
              const e = zonaLinii.querySelector("#em-l" + p + "-pret_unitar"); if (e) e.value = r.pret_unitar;
            }
            // [331, 18.10.2026] serviciul nu e „buc”: UM propus „serv.” (E48, „service unit”, UN/ECE Rec.20 — acceptat de validatorul
            // e-Factura ANAF și în lista D406), numai unde omul n-a scris altceva și nomenclatorul n-a dat UM
            if (l.tipLinie === "servicii" && !r.um && !l.umScris) {
              l.um = UM_SERVICIU; l.umPropus = true; const e = zonaLinii.querySelector("#em-l" + p + "-um"); if (e) e.value = UM_SERVICIU;
            }
            propuneServiciuExtern(l);   // [326]
          }
        } catch { if (!actuala()) return; }
        recalc();
      }, 550);
    });
    const selCota = zonaLinii.querySelector("select#em-l" + i + "-cota");
    if (selCota) selCota.addEventListener("change", () => {   // [pct.3] contabilul alege; propunerea rămâne pentru jurnal
      l.cota_tva = selCota.value === "" ? null : Number(selCota.value);
      l.cotaAleasa = true; l.categoriePropusa = false;   // [326] alegerea omului nu mai e înlocuită de propunere
      setCota(l, "", l.cota_tva);
      // [lotul 10, 10.2 pct.7d, deficiența 415] „mesajul roșu «Articolul n-are cota TVA» rămâne după ce cota a fost aleasă pe linie”:
      // mesajul spunea „alege cota pe linie” — aleasă, linia nu mai e cea refuzată, deci mesajul ei (cu butonul spre Produse) dispare
      // (DS cap.6 v2.92, clasa 290: eroarea dispare când câmpul e corectat). Golită la loc („—”), linia rămâne fără cotă și emiterea o cere.
      if (l.cota_tva != null) { const z = zonaLinii.querySelector("#em-l" + linii.indexOf(l) + "-cota-mesaj"); if (z) z.innerHTML = ""; }
      recalc();
    });
    const selCentru = zonaLinii.querySelector("#em-l" + i + "-centru");   // [lotul 13, 536]
    if (selCentru) selCentru.addEventListener("change", () => { l.centru_cost_id = valoareCentru(selCentru.value); });
    const selCateg = zonaLinii.querySelector("#em-l" + i + "-categorie");
    if (selCateg) selCateg.addEventListener("change", () => { l.categorie_tva = selCateg.value || null; l.cotaAleasa = true; l.categoriePropusa = false; actualizeazaC331(); recalc(); });
    cant.addEventListener("input", () => { l.cantitate = parseFloat(cant.value) || 0; recalc(); });
    um.addEventListener("input", () => { l.um = um.value.trim(); l.umScris = true; l.umPropus = false; });
    // [pct.1b] prețul golit rămâne GOL (era `|| 0`: un câmp șters pleca drept preț 0, pe care nu-l scrisese nimeni)
    pret.addEventListener("input", () => { const v = parseFloat(pret.value); l.pret_unitar = Number.isFinite(v) ? v : ""; l.pretPropus = false; recalc(); });
    const cautaArt = zonaLinii.querySelector("#em-l" + i + "-cauta-articol");
    if (cautaArt && selArt) cautaInLista(cautaArt, selArt);   // [488] lista se strânge; articolul ales rămâne în ea
    if (selArt) selArt.addEventListener("change", () => {  // [punte_stoc_v1] F172
      l.articol_id = selArt.value ? parseInt(selArt.value, 10) : null;
      const o = selArt.selectedOptions[0];
      aratăFaraArticol();
      if (l.articol_id && o && o.dataset.den) {
        l.descriere = o.dataset.den;
        den.value = o.dataset.den;
        den.dispatchEvent(new Event("input"));  // completeaza denumirea + declanseaza potrivirea cotei
      }
      // UM-ul articolului din stoc, DUPĂ denumire: denumirea nouă golește propunerea de dinainte (`golestePropunerea`), iar UM-ul articolului
      // e al liniei de acum (lotul 13, regula UM: o linie cu articol din nomenclator își ia UM-ul articolului — nu „buc”, nu gol)
      if (l.articol_id && o && o.dataset.um) { l.um = o.dataset.um; l.umScris = true; l.umPropus = true; um.value = o.dataset.um; }
    });
    del.addEventListener("click", () => { const p = linii.indexOf(l); if (p >= 0) linii.splice(p, 1); deseneazaLinii(); });
  }

  // re-randare INTEGRALA din model (cap.24 regula 1): NU se muta noduri individual; valorile tastate pe randurile
  // ramase supravietuiesc (sunt in model). Se re-leaga listenerii cu indici proaspeti.
  function deseneazaLinii() {
    zonaLinii.innerHTML = linii.map((_, i) => randLinie(i)).join("");
    // [15.1-E3, F-A.3] categoriile fără TVA sunt grup de butoane (`data-butoane`, desenat de `alegereButoane`), apar când e aleasă „Fără TVA”
    linii.forEach((_, i) => legaLinie(i));
    recalc();
  }

  // [R142, 04.09.2026] O COTA NECUNOSCUTA NU E O COTA DE ZERO.
  //
  // Pana azi linia de mai jos scria `(l.cota_tva || 0)`, deci o linie fara cota stabilita intra in
  // suma cu TVA zero — iar ecranul afisa «TVA 0,00» si «Total = Baza» pe o firma PLATITOARE de TVA.
  // Gasit apasand, in lotul 12: formular umplut, cota nealeasa, si totalul afirma linistit ca
  // factura n-are TVA. *Cifra de aici e ce citeste contabilul si ce pleaca mai departe; „Total =
  // Baza" pe un platitor de TVA e o afirmatie falsa despre bani.*
  //
  // Ecranul STIA deja raspunsul, cu doua sute de linii mai sus: coloana COTA a liniei randeaza „—"
  // cand `cota_tva == null` (randLinie). Acelasi ecran spunea „nu se stie" intr-o coloana si „zero"
  // in alta, despre acelasi lucru.
  //
  // CE NU SE SCHIMBA, si se declara: clasa `cota || 0` din restul aplicatiei ramane inchisa — garda
  // R29 o declara explicit in afara domeniului ei („defaultul pe ZERO, alta clasa, legitima in
  // aritmetica, 18 instante reale"), iar decizia lui Costin (04.09) e ca se repara INSTANTA de aici,
  // pentru ca aici cifra e citita de om, nu clasa. Celelalte 18 raman unde sunt.
  //
  // O linie de valoare ZERO nu blocheaza totalul: la valoare zero, TVA-ul e zero orice cota ar avea,
  // deci necunoasterea ei nu schimba nimic. Asa, o linie goala nou-adaugata nu face totalul „—".
  // [AC848] valoarea fără TVA a facturii, în lei (numai la RON: la valută conversia o face serverul la emitere, unde se judecă oricum)
  function valoareLei() {
    if (monedaSel && monedaSel !== "RON") return null;
    return linii.reduce((s, l) => s + (l ? (Number(l.cantitate) || 0) * (Number(l.pret_unitar) || 0) : 0), 0);
  }
  function depasirePlafon() {
    const v = valoareLei();
    if (!plafonScutire || v == null) return 0;
    const dupa = Number(plafonScutire.baza) + v, plafon = Number(plafonScutire.plafon);
    return dupa > plafon ? Math.round((dupa - plafon) * 100) / 100 : 0;
  }
  function textPlafon() {
    const v = valoareLei();
    if (!plafonScutire || v == null) return "";
    const baza = Number(plafonScutire.baza), plafon = Number(plafonScutire.plafon), dupa = baza + v;
    const dif = Math.round(Math.abs(plafon - dupa) * 100) / 100;
    const aproape = dupa <= plafon && (plafon - dupa) <= plafon * 0.1;
    const concluzie = dupa > plafon
      ? `Depășește plafonul cu ${bani(dif)} lei: factura care depășește plafonul nu se emite fără TVA — rezolvă întâi regimul (înregistrarea în scopuri de TVA de la data depășirii, Date firmă › TVA și declarații).`
      : `Diferența până la plafon: ${bani(dif)} lei${aproape ? " — te apropii de plafon (sub 10% rămas)" : ""}.`;
    return `<div class="caseta-${dupa > plafon ? "atentie" : "info"}" id="em-plafon-scutire"><span class="ci-mesaj">Plafonul regimului special de scutire (art. 310 Cod fiscal): ${bani(plafon)} lei.
      Cifra de afaceri din ${esc(plafonScutire.sursa)}: ${bani(baza)} lei; cu această factură: ${bani(dupa)} lei. ${concluzie}${plafonScutire.lipsa ? " " + esc(plafonScutire.lipsa) : ""}</span></div>`;
  }
  function recalc() {
    const faraCategorie = platitor ? linii.findIndex(l => l.cota_tva === 0 && !l.categorie_tva) : -1;
    const faraPret = monedaSel && monedaSel !== "RON" ? linii.findIndex(l => l.articol_id && (l.pret_unitar === "" || l.pret_unitar == null)) : -1;
    const motivPret = "Completează prețul în ";
    const motivCategorie = "Completează categoria «Fără TVA» la linia ";
    // [17.5-Z1, AC782] starea «Emite factură» se calculează din întregul model, oricare filă e deschisă: câmpurile cerute ale formularului (și cele
    // de pe fila ascunsă), moneda, prețul fiecărei linii și județul clientului român identificat prin cod (e-Factura și D394 îl cer; câmpul stă pe
    // fila «Clasificare TVA și bon fiscal») — același motiv pe ambele file, în forma piesei („Completează: …”, cadru.js `_lipsuri`)
    const motivModel = "Completează: ";
    const clientRo = (corp.querySelector("#em-tara") || {}).value === "RO" && !((corp.querySelector("#em-pf") || {}).checked);
    const lipsaModel = [];
    for (const c of corp.querySelectorAll("#em-fila-factura [required], #em-fila-tva [required]")) {
      if (c.disabled || (clientRo && c.id === "em-judet") || String(c.value || "").trim()) continue;
      const et = c.id && corp.querySelector(`label[for="${c.id}"]`);
      lipsaModel.push(String(et ? et.textContent : c.getAttribute("aria-label") || "câmp obligatoriu").replace(/\*/g, "").replace(/\s+/g, " ").trim());
    }
    if (!monedaSel) lipsaModel.push("Moneda");
    // linia începută (denumire sau articol) fără preț; o factură fără nicio linie începută cere linia; rândul gol lângă linii începute nu e încă
    // o linie (îl judecă serverul, la emitere, ca înainte)
    const incepute = linii.map((l, i) => [l, i]).filter(([l]) => l && (String(l.descriere || "").trim() || l.articol_id));
    if (!incepute.length) lipsaModel.push("cel puțin o linie (denumirea și prețul)");
    incepute.forEach(([l, i]) => { if (l.pret_unitar === "" || l.pret_unitar == null) lipsaModel.push(`prețul la linia ${i + 1}`); });
    // [17.5-Z28, P15.9] linia începută fără cantitate: «Emite» rămâne inactiv cu motivul, în locul refuzului tehnic al serverului
    incepute.forEach(([l, i]) => { if (l.cantitate === "" || l.cantitate == null) lipsaModel.push(`cantitatea la linia ${i + 1}`); });
    if (clientRo && !String((corp.querySelector("#em-judet") || {}).value || "").trim()) lipsaModel.push("județul clientului (fila «Clasificare TVA și bon fiscal»)");
    const peste = depasirePlafon();
    if (motivDateFirma) {
      inactiv(btnEmite, motivDateFirma);
    } else if (peste) {
      inactiv(btnEmite, `${MOTIV_PLAFON} cu ${bani(peste)} lei (art. 310 Cod fiscal): rezolvă întâi regimul — înregistrarea în scopuri de TVA de la data depășirii, în Date firmă › TVA și declarații.`);
    } else if (faraCategorie >= 0) {
      inactiv(btnEmite, motivCategorie + (faraCategorie + 1) + ".");
    } else if (faraPret >= 0) {
      inactiv(btnEmite, motivPret + monedaSel + " la linia " + (faraPret + 1) + ".");
    } else if (lipsaModel.length) {
      inactiv(btnEmite, motivModel + lipsaModel.join(", ") + ".");
    } else if ([motivCategorie, motivPret, motivModel, MOTIV_PLAFON].some(prefix => (btnEmite.dataset.motivInactiv || "").startsWith(prefix))) {
      activ(btnEmite);
    }
    let baza = 0, tva = 0, faraCota = 0;
    linii.forEach((l) => {
      if (!l) return;
      const val = (l.cantitate || 0) * (l.pret_unitar || 0);
      baza += val;
      if (val !== 0 && (l.cota_tva === null || l.cota_tva === undefined)) { faraCota++; return; }
    });
    // [lotul 11, decizia 10.3] TVA-ul pe regula unică (e-Factura, `tvaDocument` = `core/tva_calcul.py`): pe cotă, rotunjit o dată — nu pe
    // linie (fosta regulă a ecranului, 23.08.2026: 50 × 3 × 19,99 la 21% dădea 629,50; regula e-Factura dă 629,69, ca serverul)
    const _t = tvaDocument(linii.filter((l) => l && l.cota_tva !== null && l.cota_tva !== undefined));
    baza = tvaDocument(linii.map((l) => l && { cantitate: l.cantitate, pret_unitar: l.pret_unitar, cota_tva: 0 })).baza;
    tva = _t.tva;
    const cu = (x) => `${bani(x)} ${monedaSel || ""}`;   // `bani()` e formatorul canonic (api.js); aici doar i se adauga moneda
    const nestiut = faraCota > 0;
    corp.querySelector("#em-total").innerHTML = `
      <div class="em-total-rand"><span>Bază</span><b>${cu(baza)}</b></div>
      <div class="em-total-rand"><span>TVA</span><b>${nestiut ? "—" : cu(tva)}</b></div>
      ${opt.tvaProfil === false ? `<p class="ecran-nota" id="em-total-neplatitor">TVA 0: firma nu e înregistrată în scopuri de TVA, deci factura nu poartă TVA (regim special de scutire, art. 310 Cod fiscal).</p>` : ""}
      <div class="em-total-rand em-total-mare"><span>Total</span><b>${nestiut ? "—" : cu(baza + tva)}</b></div>
      ${nestiut ? `<p class="ecran-nota" id="em-total-nota">TVA-ul nu se poate calcula încă: cota nu e stabilită pe ${cate(faraCota, "linie", "linii")}. Se propune automat din denumire — scrie denumirea articolului (sau alege-l din stoc) și așteaptă propunerea.</p>` : ""}
      ${textPlafon(baza)}`;
    actualizeazaLei(nestiut);   // [lotul 10, 7g] factura în valută: cursul BNR și sumele în lei, înainte de emitere
    salveazaCiorna();   // [lotul 07.10 pct.2] modelul liniilor se schimbă și fără tastă: cota propusă, o linie ștearsă
  }

  // [lotul 10, comanda 10.2 pct.7g] „Factură în valută: cursul BNR și TVA-ul în lei nu se văd înainte de emitere.” La o monedă străină,
  // sub totaluri: cursul BNR cu care VA emite serverul (data lui) și TVA-ul / totalul în lei — calculate de server (`facturi_api.
  // previzualizare_lei`: același curs, aceeași conversie ca la emitere, CF art.319 alin.(20) lit.j: „suma taxei colectate, exprimate în
  // lei”), nu aici: ecranul nu duplică regula (interdicția 4). Cererea pleacă după ce omul s-a oprit din scris; un răspuns întârziat,
  // pentru o stare deja schimbată, nu se mai afișează. Cât cota nu e stabilită pe o linie cu valoare, sumele în lei sunt „—”, ca totalul.
  let leiTimer = null;
  const cerereLei = ultimaCerere();   // [C103] moneda, data sau o linie schimbate în șir: numai conversia ultimei cereri ajunge pe ecran
  function actualizeazaLei(nestiut) {
    const z = corp.querySelector("#em-valuta");
    if (!z) return;
    clearTimeout(leiTimer);
    const actuala = cerereLei();
    if (!monedaSel || monedaSel === "RON") { z.hidden = true; z.innerHTML = ""; return; }
    const moneda = monedaSel, data = (corp.querySelector("#em-data") || {}).value || dataIso();
    // DS cap.24 regula 2: lista trimisă e lista de pe ecran, nefiltrată — cât un rând e incomplet, numai cursul (ca la cota nestabilită)
    const incomplet = linii.some((l) => !l || l.cantitate === "" || l.cantitate == null || l.pret_unitar === "" || l.pret_unitar == null);
    const cerere = { moneda, data_emitere: data, linii: (nestiut || incomplet) ? null : linii
      .map((l) => ({ cantitate: l.cantitate, pret_unitar: l.pret_unitar, cota_tva: l.cota_tva })) };
    // refuzul cursului (DS cap.6 v2.93, 410): zona sub monedă, cu titlul ei; mesajul îl pune `arataMesaj`
    const zonaRefuzului = () => {
      z.hidden = false;
      z.innerHTML = `<div class="fd-valuta-titlu">Conversie în lei (art. 319 Cod fiscal)</div><div id="em-valuta-mesaj"></div>`;
      return z.querySelector("#em-valuta-mesaj");
    };
    const reincearca = " La emitere vei putea reîncerca sau scrie cursul de mână, cu data lui.";
    leiTimer = setTimeout(async () => {
      let r;
      try { r = await api.post(dinPortal ? `/portal/${tenantId}/facturi/previzualizare-lei` : `/tenants/${tenantId}/facturi/previzualizare-lei`, cerere); }
      catch (e) {
        if (!actuala()) return;
        if (z.isConnected) arataMesaj(zonaRefuzului(), `${(e && e.mesaj) || "Cursul BNR nu s-a putut citi acum."}${reincearca}`, "eroare");
        return;
      }
      if (!actuala()) return;   // între timp s-a schimbat moneda, data sau o linie
      if (!z.isConnected) return;
      z.hidden = false;
      if (!r || !r.ok) {
        arataMesaj(zonaRefuzului(), `${(r && r.mesaj) || ""}${r && r.cod === "MONEDA_NECOTATA" ? "" : reincearca}`, "eroare");
        return;
      }
      const sume = r.tva_lei != null;
      z.innerHTML = `
        <div class="fd-valuta-titlu">Conversie în lei (art. 319 Cod fiscal), cum o va scrie factura</div>
        <div class="fd-tot-rand"><span>Curs BNR ${esc(moneda)}</span><span id="em-valuta-curs"><b>${cursValutar(r.curs)}</b> din ${esc(dataRo(r.data_curs))}</span></div>
        <div class="fd-tot-rand"><span>TVA în lei</span><span id="em-valuta-tva"><b>${sume ? bani(r.tva_lei) + " lei" : "—"}</b></span></div>
        <div class="fd-tot-rand"><span>Total în lei</span><span id="em-valuta-total">${sume ? bani(r.total_lei) + " lei" : "—"}</span></div>
        ${r.curs_zilei_lipsa ? `<div id="em-valuta-lipsa"></div>`
          : `<div class="fd-valuta-sub">Ultimul curs comunicat de BNR înaintea datei facturii (${esc(dataRo(data))}); se fixează la emitere.</div>`}`;
      // [460] cursul zilei lipsește (ultimul comunicat înaintea datei facturii): ce lipsește și ce se folosește, spus de server (DS cap.6: avert)
      if (r.curs_zilei_lipsa) arataMesaj(z.querySelector("#em-valuta-lipsa"), r.curs_zilei_lipsa.mesaj, "avert");
    }, 350);
  }

  corp.querySelector("#em-add-linie").addEventListener("click", () => { linii.push(linieNoua()); deseneazaLinii(); salveazaCiorna(); });
  // [lotul 07.10 pct.2] ciorna: câmpurile simple, după id; liniile din model; moneda; răspunsul la „Pleacă marfa acum?”
  const CAMPURI_CIORNA = ["em-cui", "em-nume", "em-adresa", "em-oras", "em-judet", "em-regiune",   // [C61] și localitatea / județul
    "em-data", "em-scadenta", "em-tara", "em-tipop", "em-bon-nr", "em-bon-data", "em-tip"];
  const areContinut = () => ["em-cui", "em-nume", "em-adresa", "em-bon-nr"].some((id) => ((corp.querySelector("#" + id) || {}).value || "").trim())
    || linii.some((l) => l && (l.descriere || l.pret_unitar || l.cantitate || l.articol_id));
  let ciornaPornita = false;   // nimic nu se scrie până nu s-a citit (altfel prima redesenare ar suprascrie ciorna cu gol)
  function salveazaCiorna() {
    if (!ciornaPornita) return;
    if (!areContinut()) { stergeCiorna(tenantId); const z0 = corp.querySelector("#em-ciorna"); if (z0) z0.innerHTML = ""; return; }
    // [15.1-E5, pct.1] „Renunță la factură” e butonul S al cardului ciornei, nu un buton din mijlocul formularului: cardul apare cât există o ciornă
    const zc0 = corp.querySelector("#em-ciorna");
    if (zc0 && !zc0.querySelector("#em-renunta")) zc0.innerHTML = cardCiorna("Factura începută se păstrează singură. Rămâne până o emiți sau apeși „Renunță la factură”.");
    // [lotul 07.10 B, C12a] și ce a spus ANAF despre client (plătitor / neplătitor TVA): restaurarea îl arată din nou, ca text
    // [lotul 12, C166] la fel răspunsurile negative (CUI negăsit, cod invalid în VIES, ANAF / VIES care nu răspund); „se verifică…” nu e un
    // răspuns: o ciornă lăsată în timpul verificării nu-l păstrează (la revenire n-ar mai veni nimic după el)
    const _st = corp.querySelector("#em-cui-stare");
    const c = { v: 1, documentAi, salvat_la: new Date().toISOString(), linii: linii.map((l) => Object.assign({}, l)), moneda: monedaSel,
                scadentaScrisa, pleacaMarfa: pleacaMarfaCurent, semnMarfa, sesiuneMarfa: _SESIUNE_PAGINII, campuri: {},
                stareCui: _st && !_st.dataset.seVerifica ? { text: _st.textContent, rau: _st.classList.contains("em-cui-rau") } : null };
    CAMPURI_CIORNA.forEach((id) => { const e = corp.querySelector("#" + id); if (e) c.campuri[id] = e.value; });
    c.tertPf = !!(corp.querySelector("#em-pf") || {}).checked;   // [17.5-F7, AC204] bifa persoanei fizice fără cod fiscal
    scrieCiorna(tenantId, c);
  }
  const ciorna = citesteCiorna(tenantId);
  const documentAi = ciorna?.documentAi || uuidLocal();
  if (ciorna && Array.isArray(ciorna.linii) && ciorna.linii.length) {
    ciorna.linii.forEach((l) => linii.push(Object.assign(linieNoua(), l)));
    Object.entries(ciorna.campuri || {}).forEach(([id, v]) => { const e = corp.querySelector("#" + id); if (e && v != null) e.value = v; });
    if (ciorna.moneda) { monedaSel = ciorna.moneda; const sm = corp.querySelector("#em-moneda"); if (sm) sm.value = monedaSel; }
    if (ciorna.tertPf) corp.querySelector("#em-pf").checked = true;   // [17.5-F7, AC204] starea câmpului CUI o pune `aratăPf` mai jos
    if (ciorna.stareCui && ciorna.stareCui.text) {
      const st = corp.querySelector("#em-cui-stare");
      st.className = "em-cui-stare" + (ciorna.stareCui.rau ? " em-cui-rau pe-randuri" : "");   // ca la răspunsul verificării
      st.innerHTML = ciorna.stareCui.rau ? esc(ciorna.stareCui.text) : `<span class="em-cui-info">${esc(ciorna.stareCui.text)}</span>`;
    }
    scadentaScrisa = !!ciorna.scadentaScrisa;
    // [17.5-Q8, STOC.6 / F172] răspunsul la „Pleacă marfa acum?” rămâne numai în aceeași deschidere a aplicației (revenirea din Date firmă, a doua
    // apăsare pe „Emite”); o factură începută și păstrată de altă dată (altă zi, altă sesiune) pune întrebarea din nou
    const aceeasiSesiune = ciorna.sesiuneMarfa === _SESIUNE_PAGINII;
    pleacaMarfaCurent = aceeasiSesiune && ciorna.pleacaMarfa != null ? ciorna.pleacaMarfa : null;
    semnMarfa = aceeasiSesiune ? (ciorna.semnMarfa || null) : null;
    // [818, decizia Costin 08.11.2026] o ciornă dintr-o zi trecută se redeschide cu data de azi, iar cardul spune data veche
    const dataCiorna = (ciorna.campuri || {})["em-data"];
    const aziIso = dataIso();
    let notaData = "";
    if (dataCiorna && dataCiorna < aziIso) {
      corp.querySelector("#em-data").value = aziIso;
      notaData = `Data facturii din ciornă era ${dataRo(dataCiorna)}; am pus data de azi.`;   // la început: cardul DS taie textul la 90 de caractere
      if (scadentaScrisa && inScad.value && inScad.value < aziIso) { scadentaScrisa = false; notaData += " Scadența a fost propusă din nou."; }
      propuneScadenta();   // ce depinde de dată se recitește ca la o schimbare de dată făcută de om: scadența, regimul TVA și cotele, cursul BNR
      reincarcaPregatirea();
      recalc();
    }
    const zc = corp.querySelector("#em-ciorna");
    const cand = ciorna.salvat_la ? new Date(ciorna.salvat_la) : null;
    zc.innerHTML = cardCiorna(`${notaData ? notaData + " " : ""}Factura începută${cand ? " (ultima modificare: " + dataRo(ciorna.salvat_la.slice(0, 10)) + ", " + String(cand.getHours()).padStart(2, "0") + ":" + String(cand.getMinutes()).padStart(2, "0") + ")" : ""} a fost păstrată, așa cum ai lăsat-o. Rămâne până o emiți sau apeși „Renunță la factură”.`);
    // [lotul 11, 428] data restaurată din ciornă (alta decât azi): ce depinde de dată — regimul TVA la încasare, cotele — se recitește la ea
    if (dataCiorna && dataCiorna > aziIso) reincarcaPregatirea();
  } else {
    linii.push(linieNoua());  // prima linie
  }
  deseneazaLinii();
  ciornaPornita = true;
  corp.addEventListener("input", salveazaCiorna);
  corp.addEventListener("change", salveazaCiorna);
  corp.querySelector("#em-ciorna").addEventListener("click", (ev) => {
    const bR = ev.target instanceof Element && ev.target.closest("#em-renunta");
    if (!bR) return;
    confirmaCaseta(bR, "Renunți la factura începută? Ce ai scris pe ea se șterge; nu se emite nimic.", () => {
      stergeCiorna(tenantId);
      randeazaEmitere(corp, nav, tenantId, opt);
    }, { textOk: "Da, renunț la factură", textNu: "Continui factura" });   // [330] nu două „Renunță” alăturate
  });

  // [274b] clientul din afara României: localitatea și regiunea lui (adresa de livrare a livrării intracomunitare în e-Factura)
  // [C61] clientul român: localitatea și județul (lista), precompletate din ANAF la „Verifică”; aceeași localitate, alt nume la străin
  const aratăStrain = () => {
    const s = corp.querySelector("#em-tara").value !== "RO";
    corp.querySelectorAll(".em-strain").forEach((e) => { e.hidden = !s; });
    corp.querySelectorAll(".em-ro").forEach((e) => { e.hidden = s; });
    corp.querySelector("#em-oras-et").textContent = s ? "Localitatea clientului (adresa de livrare din e-Factura)" : "Localitatea clientului";
  };
  aratăStrain();   // țara restaurată din ciornă arată câmpurile ei
  // [deficiența 304, rest din 290] refuzul calculat pentru clientul de dinainte (categoria față de țară) nu mai rămâne pe ecran după
  // schimbarea clientului: erorile liniilor și mesajul de jos se scot la orice schimbare a clientului (CUI, țară, denumire), inclusiv când
  // țara se pune din cod (CUI-ul, VIES) — acolo nu se declanșează niciun „change”
  // [lotul 12, 304 redeschisă: „după «Emite» cu clientul român și categoria «livrare intracomunitară», CUI-ul schimbat lasă pe ecran caseta
  // «NU s-a salvat» și fereastra refuzului cu «(țara clientului: RO)»”] tot refuzul emiterii pleacă: și caseta „NU s-a salvat.” de lângă
  // buton, și fereastra „Am înțeles” a refuzului (pusă de api.js când textul lui întreg nu e pe ecran) — și încă de la prima tastă în CUI /
  // denumire, nu abia la ieșirea din câmp
  const curataRefuzulClientului = () => {
    curataEroriCamp(corp);
    const r = corp.querySelector("#em-rezultat"); if (r) r.innerHTML = "";
    (corp.closest(".fereastra") || corp).querySelectorAll(".refuz-salvare").forEach((x) => x.remove());
    const f = document.getElementById("refuz-nevazut");
    if (f && String(f.dataset.ruta || "").startsWith(`/tenants/${tenantId}/facturi`)) f.remove();
  };
  // [17.5-L23, AC769] bonul fiscal deja facturat se semnalează la câmp imediat ce numărul și data lui sunt scrise (aceeași condiție ca refuzul
  // final de la emitere, care rămâne): factura existentă, numită; un bon nefacturat nu primește nicio avertizare
  const cerereBon = ultimaCerere();
  const verificaBon = async () => {
    const actuala = cerereBon();
    const nr = corp.querySelector("#em-bon-nr"), zi = corp.querySelector("#em-bon-data");
    const vechi = corp.querySelector('.msg-eroare[data-camp="em-bon-nr"][data-bon-dublura]');
    if (vechi) { vechi.remove(); nr.classList.remove("camp-invalid"); nr.removeAttribute("aria-invalid");
      const d = (nr.getAttribute("aria-describedby") || "").split(/\s+/).filter((x) => x && !x.startsWith("eroare-"));
      if (d.length) nr.setAttribute("aria-describedby", d.join(" ")); else nr.removeAttribute("aria-describedby"); }
    const numar = nr.value.trim(), data = zi.value;
    if (!numar || !data) return;
    let r;
    try { r = await api.get(`/tenants/${tenantId}/facturi?bon_nr=${encodeURIComponent(numar)}&bon_data=${encodeURIComponent(data)}`); } catch { return; }
    if (!actuala() || nr.value.trim() !== numar || zi.value !== data) return;
    // [17.5-Z2, AC815] serviciul întoarce numai facturile active pe bon (fără stornări și fără originalele neutralizate de ele):
    // toate se numesc, în ordinea emiterii, nu doar prima găsită
    const active = ((r && r.facturi) || []).slice().sort((a, b) => a.id - b.id).map((x) => x.numar);
    if (!active.length) return;
    const ce = active.length === 1 ? `factura ${active[0]}` : `facturile ${active.slice(0, -1).join(", ")} și ${active[active.length - 1]}`;
    eroareCamp(corp, "em-bon-nr", `Bonul fiscal ${numar} din ${dataRo(data)} are deja ${ce}. Nu se poate emite o a doua factură pentru același bon.`);
    const sp = corp.querySelector('.msg-eroare[data-camp="em-bon-nr"]');
    if (sp) sp.dataset.bonDublura = "1";
  };
  ["#em-bon-nr", "#em-bon-data"].forEach((q) => corp.querySelector(q).addEventListener("change", verificaBon));
  corp.querySelector("#em-tara").addEventListener("change", () => {
    curataRefuzulClientului(); aratăStrain(); repropuneLiniile();
    // [712, 14.2] țara schimbată cu mâna față de codul fiscal al clientului: motivul apare chiar atunci, nu abia la „Emite”
    const motiv = nepotrivireTara(corp.querySelector("#em-cui").value, corp.querySelector("#em-tara").value), st = corp.querySelector("#em-cui-stare");
    if (motiv && st) { st.textContent = motiv; st.className = "em-cui-stare em-cui-rau pe-randuri"; }
    else if (st && /nu se potrivește cu codul fiscal/.test(st.textContent)) { st.textContent = ""; st.className = "em-cui-stare"; }   // țara a revenit la a codului
  });
  corp.querySelector("#em-nume").addEventListener("input", curataRefuzulClientului);
  // [lotul 12, 459.1, comanda Costin 12.2 pct.5] denumirea, adresa, localitatea și județul aduse de „Verifică” (ANAF sau VIES) țin de
  // CUI-ul verificat: la tastarea altui CUI pleacă, dacă omul nu le-a schimbat (`date_anaf.js`, F188). Linia de stare o golește mai jos
  // handlerul 304 (și clasa „răspuns negativ”, și „se verifică…”), deci nu se mai dă aici.
  const anaf = legaDateAnaf(corp.querySelector("#em-cui"),
    ["#em-nume", "#em-adresa", "#em-oras", "#em-judet"].map((id) => corp.querySelector(id)));
  corp.querySelector("#em-cui").addEventListener("input", () => {
    curataRefuzulClientului();
    // [304, aceeași clasă] răspunsul verificării de dinainte (plătitor / negăsit / VIES, firma inactivă) era al CUI-ului vechi
    const st = corp.querySelector("#em-cui-stare");
    if (st) { st.textContent = ""; st.className = "em-cui-stare"; delete st.dataset.seVerifica; }
    const av = corp.querySelector("#em-avert-inactiv");
    if (av) av.remove();
  });
  corp.querySelector("#em-cui").addEventListener("change", (ev) => {
    viesValid = null;   // [326] alt cod: verificarea VIES de dinainte nu mai e a lui
    const t = taraDinCui(ev.target.value), sel = corp.querySelector("#em-tara");
    // [17.5-L2, AC422] lista cu căutare a țării (piesa DS) se redesenează din sursa ei numai la «change»: fără el, sursa spunea Germania, iar
    // lista vizibilă rămânea «România»
    if (t && sel && sel.value !== t) { sel.value = t; sel.dispatchEvent(new Event("change", { bubbles: true })); salveazaCiorna(); }
    curataRefuzulClientului();
    aratăStrain();
    completeazaPartener(ev.target.value);
  });
  // [17.5-K57, AC798] la ieșirea din CUI: denumirea, adresa, localitatea și județul din fișa clientului aceleiași firme, cu proveniența
  // spusă; ce a scris contabilul rămâne, iar o valoare diferită din fișă se spune. «Verifică» (ANAF) rămâne acțiune separată.
  const completeazaPartener = dinPortal ? (() => {}) : completarePartener(corp, tenantId, "clienti", "#em-cui", "#em-cui-sursa",
      [["nume","em-nume","Denumirea"],["adresa","em-adresa","Adresa"],["oras","em-oras","Localitatea"],["judet","em-judet","Județul"]], salveazaCiorna);
  // verificare CUI
  // [deficiența 303, comanda Costin 17.10.2026 7.2] „«Verifică» CUI nu arată nimic cât așteaptă ANAF; pare stricat”: butonul spune
  // „Se verifică…” și e blocat cât așteaptă; un ANAF care nu răspunde se spune cu mesajul serverului, nu cu „verificarea a eșuat”
  const bVerif = corp.querySelector("#em-verifica");
  // [17.5-F7, AC204] bifa „Partener persoană fizică fără cod fiscal” = excepția explicită a serverului (`tert_pf`, `facturi_api.cere_cod_partener`): bifată,
  // câmpul CUI devine inactiv, cu motivul, și nu mai e cerut (nici „*”, nici în „Completează: …”), iar emiterea trimite `tert_pf: true` cu CUI-ul gol, chiar dacă
  // în câmp rămăsese un cod; debifată, câmpul redevine editabil și obligatoriu
  let cerereAvans = 0;
  const selectorAvans = corp.querySelector("#em-avans");
  const bazaAvans = corp.querySelector("#em-avans-baza");
  selectorAvans.addEventListener("change", () => {
    const disponibil = selectorAvans.selectedOptions[0]?.dataset.baza || "";
    bazaAvans.value = disponibil;
    bazaAvans.max = disponibil;
    recalc();   // [17.5-Z25, AC1062] avansul ales și baza lui intră în starea butonului «Emite factură»
  });
  for (const ev of ["input", "change"]) bazaAvans.addEventListener(ev, recalc);
  async function incarcaAvansuri() {
    if (dinPortal) return;
    const versiune = ++cerereAvans, regularizare = corp.querySelector("#em-tipop").value === "regularizare_avans";
    const cui = corp.querySelector("#em-cui").value.trim(), data = corp.querySelector("#em-data").value;
    corp.querySelector("#em-alege-avans").hidden = !regularizare;
    selectorAvans.required = regularizare;
    bazaAvans.required = regularizare;
    bazaAvans.value = "";
    selectorAvans.replaceChildren(new Option("— alege —", ""));
    const stare = corp.querySelector("#em-avans-stare");
    stare.textContent = "";
    const pf = !!corp.querySelector("#em-pf")?.checked, nume = pf ? corp.querySelector("#em-nume").value.trim() : "";
    if (!regularizare || !(pf ? nume : cui) || !data) return;
    try {
      const r = await api.get(`/tenants/${tenantId}/avansuri-disponibile?${new URLSearchParams({cui: pf ? "" : cui, nume, moneda: corp.querySelector("#em-moneda").value, data})}`);
      if (versiune !== cerereAvans) return;
      for (const a of r.avansuri) {
        const opt = new Option(`${numarCuSerie(a.serie, a.numar)} din ${dataRo(a.data_emitere)} · bază ${bani(a.baza)} + TVA ${bani(a.tva)} ${a.moneda === "RON" ? "lei" : a.moneda}`, a.casa_id ?? a.extras_id);
        opt.dataset.camp = a.casa_id ? "avans_casa_id" : "avans_extras_id";
        opt.dataset.baza = a.baza; opt.dataset.tva = a.tva; selectorAvans.add(opt);
      }
      if (!r.avansuri.length) stare.textContent = "Niciun avans disponibil pentru client la această dată și în această monedă.";
    } catch { if (versiune === cerereAvans) stare.textContent = "Lista avansurilor nu s-a putut citi."; }
    recalc();
  }
  for (const id of ["em-tipop","em-cui","em-data","em-moneda","em-pf","em-nume"]) corp.querySelector("#" + id)?.addEventListener("change", incarcaAvansuri);
  incarcaAvansuri();
  const MOTIV_PF = "Partenerul e persoană fizică fără cod fiscal: codul fiscal nu se cere.";
  const bifaPf = corp.querySelector("#em-pf"), inCui = corp.querySelector("#em-cui");
  const ePf = () => !!(bifaPf && bifaPf.checked);
  function aratăPf() {
    const pf = ePf();
    inCui.disabled = pf; inCui.required = !pf; bVerif.disabled = pf;
    if (pf) {
      inCui.title = MOTIV_PF; inCui.setAttribute("data-motiv-inactiv", MOTIV_PF); inCui.setAttribute("aria-describedby", "em-pf-et");   // motivul vizibil: bifa însăși
      const et = corp.querySelector('label[for="em-cui"]');
      if (et) et.querySelectorAll(".oblig").forEach((x) => x.remove());   // necerut: fără „*” (cadrul îl pune înapoi la debifare, `required`)
    } else { inCui.removeAttribute("title"); inCui.removeAttribute("data-motiv-inactiv"); inCui.removeAttribute("aria-describedby"); }
  }
  aratăPf();
  bifaPf.addEventListener("change", () => { curataRefuzulClientului(); aratăPf(); salveazaCiorna(); });
  bVerif.addEventListener("click", async () => {
    if (bVerif.disabled) return;
    bVerif.disabled = true; bVerif.setAttribute("aria-busy", "true"); bVerif.textContent = "Se verifică…";
    try { await verificaCui(); } finally { bVerif.disabled = false; bVerif.removeAttribute("aria-busy"); bVerif.textContent = "Verifică"; }
  });
  // [deficiența 305] VIES dă adresa ca text (de obicei „strada\ncod poștal localitate”): localitatea e ultimul rând fără codul poștal; un
  // ultim rând care e numai codul poștal (Eircode, „D02 X285”) lasă localitatea pe rândul dinainte
  const localitateDinAdresa = (adresa) => {
    const r = String(adresa || "").split(/\n|,/).map((x) => x.trim()).filter(Boolean);
    while (r.length > 1 && /^[A-Z]{0,3}\d[\dA-Z\s-]{0,7}$/i.test(r[r.length - 1]) && r[r.length - 1].length <= 9) r.pop();
    const ultim = r.length > 1 ? r[r.length - 1] : "";
    return ultim.replace(/^[A-Z]{0,3}[-\s]?\d[\d\s-]*\s+/i, "").trim();
  };
  async function verificaCui() {
    const cui = corp.querySelector("#em-cui").value.trim();
    const stare = corp.querySelector("#em-cui-stare");
    if (!cui) return;
    // [vies_emitere_v1] cod TVA UE (prefix stat membru != RO) -> verificare VIES, nu ANAF
    const pfx = (cui.slice(0, 2) || "").toUpperCase();
    const UE = ["AT","BE","BG","CY","CZ","DE","DK","EE","EL","ES","FI","FR","HR","HU","IE","IT","LT","LU","LV","MT","NL","PL","PT","SE","SI","SK","XI"];
    if (UE.includes(pfx)) {
      stare.textContent = "se verifică în VIES…";
      stare.className = "em-cui-stare";
      stare.dataset.seVerifica = "1";
      try {
        const v = await api.get(`/tenants/${tenantId}/verifica-vies?cod_tva=${encodeURIComponent(cui)}`);
        if (v && v.valid) {
          delete stare.dataset.seVerifica;
          // unele state (ex. DE) nu divulga nume/adresa -> VIES intoarce "---"
          const adr = v.adresa && v.adresa !== "---" ? v.adresa.trim() : null;
          anaf.pune([v.nume && v.nume !== "---" ? v.nume : null, adr], { suprascrie: true });
          if (adr) anaf.pune([null, null, localitateDinAdresa(v.adresa)]);   // [305] localitatea clientului străin, din adresa VIES (numai în câmpul gol)
          const sel = corp.querySelector("#em-tara");
          if (sel && (v.tara || pfx) && sel.value !== (v.tara || pfx)) {
            const t = v.tara || pfx;   // codurile VIES ale listei (Grecia = EL)
            if ([...sel.options].some((o) => o.value === t)) { sel.value = t; curataRefuzulClientului(); aratăStrain(); }
          }
          stare.innerHTML = `<span class="em-cui-info">valid în VIES · ${esc(v.tara || pfx)}</span>`;
          stare.className = "em-cui-stare";
          viesValid = v.tara || pfx; repropuneLiniile();   // [326] liniile de serviciu deja scrise primesc categoria
          salveazaCiorna();
        } else {
          delete stare.dataset.seVerifica;
          stare.textContent = "cod TVA invalid în VIES — scutirea intracomunitară nu se aplică";
          stare.className = "em-cui-stare em-cui-rau pe-randuri";
          salveazaCiorna();   // [C166] și răspunsul negativ intră în ciornă
        }
      } catch (e) {
        delete stare.dataset.seVerifica;
        stare.textContent = (e && e.mesaj) || "VIES nu răspunde acum — încearcă din nou peste un minut.";
        stare.className = "em-cui-stare em-cui-rau pe-randuri";
        salveazaCiorna();   // [C166]
      }
      return;
    }
    stare.textContent = "se verifică la ANAF…";
    stare.className = "em-cui-stare";
    stare.dataset.seVerifica = "1";
    try {
      // [lotul 11, 444] numele scris pe factură pleacă la server ÎNAINTE de a fi înlocuit cu cel de la ANAF (`nume_dat_diferit`)
      const r = await api.get(`/tenants/${tenantId}/verifica-cui/${encodeURIComponent(cui)}?nume=${encodeURIComponent(corp.querySelector("#em-nume").value.trim())}`);
      delete stare.dataset.seVerifica;
      if (r && r.gasit) {
        // [C61] localitatea și județul domiciliului fiscal (aceeași adresă ca `adresa`), modificabile; PDF-ul nu le repetă când adresa
        // le cuprinde deja (`factura_pdf.adresa_tert`). „Verifică” e cerut de om: datele ANAF intră și peste ce era scris (județul numai
        // dacă e în listă)
        anaf.pune([r.denumire, r.adresa, r.localitate, r.judet], { suprascrie: true });
        // [p113_doar_gri] doar info TVA cu gri, fara verde/bifa/"gasita"
        stare.innerHTML = `<span class="em-cui-info">${r.platitor_tva ? "plătitor TVA" : "neplătitor TVA"}</span>`;
        stare.className = "em-cui-stare";
        propuneNumeAnaf(stare, r, tenantId, { fel: "clienti", pre: "em" });   // [lotul 11, 444] fișa clientului cu alt nume decât ANAF: se spune și se propune actualizarea
        salveazaCiorna();   // [lotul 07.10 B, C12a] răspunsul ANAF intră în ciornă: restaurarea îl arată
        // [p109_avert_inactiv] avertisment mare pentru firma INACTIVA
        const av = corp.querySelector("#em-avert-inactiv");
        if (av) av.remove();
        if (r.inactiv) {
          const box = document.createElement("div");
          box.id = "em-avert-inactiv";
          box.className = "em-avert-inactiv";
          box.innerHTML = `
            <div class="em-avert-titlu">⚠ Atenție: firmă inactivă fiscal la ANAF</div>
            <div class="em-avert-text">
              Dacă emiți factura către această firmă:<br>
              • beneficiarul <b>nu își poate deduce cheltuiala și nici TVA-ul</b> de pe factura ta (art. 11 Cod fiscal);<br>
              • o firmă inactivă poate fi în curs de dizolvare — există risc real de <b>neplată</b>;<br>
              • tranzacția poate atrage <b>controale ANAF</b>.<br>
              Verifică situația înainte de a continua. Poți emite, dar pe răspunderea ta.
            </div>`;
          stare.parentNode.insertBefore(box, stare.nextSibling);
        }
      } else {
        stare.textContent = "CUI negăsit la ANAF";
        stare.className = "em-cui-stare em-cui-rau pe-randuri";
        salveazaCiorna();   // [C166] și „CUI negăsit” intră în ciornă
      }
    } catch (e) {
      delete stare.dataset.seVerifica;
      stare.textContent = (e && e.mesaj) || "ANAF nu răspunde acum la verificarea CUI — încearcă din nou peste un minut.";
      stare.className = "em-cui-stare em-cui-rau pe-randuri";
      salveazaCiorna();   // [C166]
    }
  }

  // emitere
  // selector moneda -> actualizeaza starea + totalurile + nota
  const selMon = corp.querySelector("#em-moneda");
  const notaMon = corp.querySelector("#em-moneda-nota");
  if (selMon) {
    selMon.addEventListener("change", () => {
      const schimbata = monedaSel !== selMon.value;
      monedaSel = selMon.value;
      if (schimbata) {
        linii.forEach((l, i) => {
          if (!l.pretPropus) return;
          l.pret_unitar = "";
          l.pretPropus = false;
          corp.querySelector("#em-l" + i + "-pret_unitar").value = "";
        });
      }
      if (notaMon) notaMon.textContent = monedaSel === "RON"
        ? "" : `Prețurile din nomenclator sunt în lei. Completează prețul de vânzare în ${monedaSel} pentru fiecare articol. TVA se convertește în lei la cursul BNR (art. 319).`;
      recalc();
    });
  }

  // plaseaza erorile field-keyed din 422 (backendul: {camp: em-l{i}-..., eticheta}, purtate de api.js ca
  // {camp, mesaj}) LANGA campul lor (cap.6 mecanism A). Cele fara #camp in DOM -> zona generica (fallback B).
  function plaseazaErori(rez, e) {
    curataEroriCamp(corp);
    // [lotul 11, 440] drumul unic al refuzului (`arataRefuzul`): câmpurile `em-l{i}-…` lângă ele, textul fiecărui refuz fără câmp în zonă
    const eris = (e && e.erori_campuri) || [];
    rez.textContent = "";
    arataRefuzul(corp, eris.length || (e && e.mesaj) ? e : { mesaj: "Emiterea a eșuat. Încearcă din nou." }, rez);
    rez.className = rez.textContent ? "em-rezultat em-rau" : "em-rezultat";
    totaluriLaVedere();
  }
  // [17.5-F7, AC203] refuzul emiterii stă o singură dată, întreg, în zona lipită de lângă „Emite factură”; totalurile facturii (Bază, TVA, Total) rămân la
  // vedere deasupra ei: corpul se derulează cât să le aducă deasupra zonei lipite (după ce refuzul s-a așezat și după reverificarea casetei din api.js, 700 ms)
  function totaluriLaVedere() {
    const aduce = () => {
      const t = corp.querySelector("#em-total");
      if (!t || !t.isConnected || !t.getClientRects().length) return;
      const lipite = [...corp.querySelectorAll(".bara-fixa, .fereastra-jos")].filter((b) => /sticky|fixed/.test(getComputedStyle(b).position) && b.getClientRects().length);
      const rc = corp.getBoundingClientRect(), rt = t.getBoundingClientRect();
      const jos = Math.min(rc.bottom, ...lipite.map((b) => b.getBoundingClientRect().top));
      if (rt.bottom > jos - 8) corp.scrollTop += rt.bottom - jos + 8;
      else if (rt.top < rc.top + 8) corp.scrollTop -= rc.top + 8 - rt.top;
    };
    requestAnimationFrame(() => requestAnimationFrame(aduce));
    setTimeout(aduce, 750);
  }

  async function trimiteEmitere(cursManual) {
    const rez = corp.querySelector("#em-rezultat");
    curataEroriCamp(corp);
    // NU se filtreaza randuri (cap.24 regula 2): lista trimisa = lista randata. Un rand incomplet se
    // valideaza pe backend si se raporteaza langa campul lui, nu dispare tacit.
    const payload = {
      linii: linii.map((l) => ({
        descriere: l.descriere, cantitate: l.cantitate, um: (l.um || "").trim(),
        pret_unitar: (l.pret_unitar === "" || l.pret_unitar == null) ? null : l.pret_unitar, cota_tva: l.cota_tva,   // [pct.1b] gol = lipsă
        cota_propusa: l.cota_propusa,   // [pct.3] pentru jurnalul „propus → ales”
        articol_id: l.articol_id || null,  // [punte_stoc_v1] F172
        categorie_tva: l.cota_tva === 0 ? (l.categorie_tva || null) : null,   // [274b] categoria liniei cu 0%
        centru_cost_id: l.centru_cost_id || null,   // [lotul 13, 536] centrul de cost al liniei (rândul de venit al notei îl poartă)
      })),
      // [274b] categoria produsului la taxarea inversă; localitatea și regiunea clientului străin (adresa de livrare din e-Factura)
      // [C61] la clientul român localitatea și județul (codul din listă) — scrise pe factură și pe PDF
      categorie_331: (() => { const e = corp.querySelector("#em-c331"); return e && !e.hidden ? (e.value || null) : null; })(),
      tert_oras: (corp.querySelector("#em-oras").value || "").trim() || null,
      tert_judet: ((corp.querySelector(corp.querySelector("#em-tara").value !== "RO" ? "#em-regiune" : "#em-judet") || {}).value || "").trim() || null,
      tert_nume: corp.querySelector("#em-nume").value.trim() || null,
      tert_cui: ePf() ? null : (corp.querySelector("#em-cui").value.trim() || null),   // [17.5-F7, AC204] bifată: fără cod, oricare ar fi textul rămas în câmp
      tert_pf: ePf(),
      tert_adresa: corp.querySelector("#em-adresa").value.trim() || null,
      cere_adresa_beneficiar: true,   // [17.5-Q12, F045] serverul refuză factura fără adresa beneficiarului (art.319 alin.(20) lit.f), cu celelalte refuzuri
      moneda: monedaSel,
      tert_tara: corp.querySelector("#em-tara").value,              // [B1 D300] — dedusă din CUI, vizibilă înainte de emitere (DS cap.17)
      tip_operatiune: corp.querySelector("#em-tipop").value,    // [B1 D300] — „normală” vizibil (cazul uzual), schimbabilă
      // [decizia A 02.10] factura emisă pe baza bonului fiscal (HG 1/2016 pct.97 alin.(1)); validarea e pe server
      bon_fiscal_nr: ((corp.querySelector("#em-bon-nr") || {}).value || "").trim() || null,
      bon_fiscal_data: (corp.querySelector("#em-bon-data") || {}).value || null,
      // [comanda Costin 05.10.2026 pct.4] data emiterii și scadența, stabilite pe formular
      data_emitere: (corp.querySelector("#em-data") || {}).value || null,
      data_scadenta: (corp.querySelector("#em-scadenta") || {}).value || null,
    };
    if (payload.tip_operatiune === "regularizare_avans" && selectorAvans.value) {
      const opt = selectorAvans.selectedOptions[0];
      Object.assign(payload, { [opt.dataset.camp]: Number(opt.value), avans_baza: bazaAvans.value || null });
    }
    if (cursManual != null) payload.curs_manual = cursManual;
    payload.din_ecran = true;   // [17.5-K63, AC844] emiterea din ecran: aici (și numai aici) se cere alegerea contului de venit al firmei
    if (contVenitAles) payload.cont_venit_implicit_ales = contVenitAles;   // [17.5-K62, AC844] alegerea din caseta primei facturi
    if (pleacaMarfaCurent !== null) payload.pleaca_marfa = pleacaMarfaCurent;  // [punte_stoc_v1] raspuns poarta
    if (dovadaTransportCurent !== null) payload.dovada_transport = dovadaTransportCurent;   // [lotul 12, C84] răspunsul întrebării

    const btn = corp.querySelector("#em-emite");
    if (btn) { btn.disabled = true; btn.textContent = "Se emite…"; }
    const rez2 = corp.querySelector("#em-rezultat");
    rez2.dataset.tenant = String(tenantId);   // [lotul 13, C199] reîncercarea VIES de după emitere (`reverificaVies`)
    try {
      const selTip = corp.querySelector("#em-tip");
      if (selTip) payload.tip = selTip.value;
      const r = await api.post(dinPortal ? `/portal/${tenantId}/facturi/emite` : `/tenants/${tenantId}/facturi/emite`, payload);
      const notaStoc = textDescarcare(r.descarcare);  // [punte_stoc_v1] rezultatul descarcarii de gestiune, daca poarta a fost DA
      // [deficiența 327, 18.10.2026] „a fost trimisă către contabil” numai când emite clientul (portalul); contabilul care emite e chiar
      // contabilul. Butonul nu rămâne „Se emite…”: factura e emisă (o a doua emitere nu se oferă). Mesajul de după emitere (și caseta
      // SPV) nu mai are derulare proprie (285): butonul nu mai are nimic de făcut, deci nu trebuie ținut vizibil sub mesaj.
      const notaTvai = esc(textTvaIncasare(r.contare));   // [lotul 11, 428] factura în sistemul TVA la încasare: unde e TVA-ul
      // [lotul 12, 443.1] „Factura F62 emisă” / „Factura F1A14 emisă”: seria și numărul separat, ca în Istoric („F1A nr. 14”)
      const [numeDoc, emisDoc] = NUME_EMIS[payload.tip] || NUME_EMIS.factura;   // [AC992] proforma și avizul nu sunt facturi
      rez2.innerHTML = `✓ ${numeDoc} <b>${esc(numarCuSerie(r.serie, r.numar))}</b> ${emisDoc} · total ${baniSemn(r.total)} ${monedaSel}${notaStoc}${notaTvai}.${sesiune.rol() === "client" ? (payload.tip === "aviz" ? " A fost trimis către contabil." : " A fost trimisă către contabil.") : ""}`;
      rez2.className = "em-rezultat em-bun em-emisa";
      // [17.5-Z2, AC802] după emitere formularul nu rămâne plin cu clientul, liniile și stocul de dinainte: «Factură nouă» redeschide
      // formularul gol, cu stocul recitit (cel scăzut de factura emisă); confirmarea rămâne până la apăsare
      {
        const bn = document.createElement("button");
        bn.type = "button"; bn.className = "buton-secundar"; bn.id = "em-factura-noua"; bn.style.marginTop = "8px"; bn.style.marginRight = "8px";
        bn.dataset.faraActiune = "golește formularul pentru factura următoare; emiterea ei poartă acțiunea";
        bn.textContent = "Factură nouă";
        bn.addEventListener("click", () => {
          // ciorna facturii emise (și scrierea ei amânată) se șterge întâi: ștergerea intră în coada transportului, înaintea citirii pe care
          // o face formularul redeschis, deci acesta pornește gol (cu stocul recitit)
          _transport(tenantId).sterge(true);
          _ciorne[tenantId] = null;
          if (nav && nav.reiaPasul) nav.reiaPasul();
        });
        rez2.appendChild(bn);   // în același pas cu confirmarea: butonul există de cum apare «emisă»
      }
      arataAvertismenteEmitere(rez2, r.avertismente);   // [lotul 12, C157 / C84] emisă, cu ce trebuie știut
      if (payload.tip === "factura" && !opt.client && sesiune.rol() !== "client") arataAvertismenteEmitere(rez2, textNecontata(r.contare));   // [AC995] emisă, dar fără notă contabilă
      if (r.vies_de_reverificat) reverificaVies(rez2, r.vies_de_reverificat);   // [lotul 13, C199 / 550] VIES n-a răspuns: reîncercarea
      // [17.5-Q3, F252] factura e emisă: butonul rămâne inactiv cu motivul lui (cadrul îl scrie în bară), nu cu „Completează datele cerute…” al unui formular necompletat
      if (btn) { btn.textContent = `${emisDoc[0].toUpperCase()}${emisDoc.slice(1)} ✓`; inactiv(btn, `${numeDoc} e ${emisDoc}: o a doua emitere nu se oferă.`); }
      // [17.5-F7, AC206] rândul numerotării arată numărul care urmează efectiv, citit de la server (aceeași cerere ca reîncărcarea numerotării), nu cel dinaintea emiterii
      reincarcaNumarul();
      // [17.5-Z21, AC853.1] antetul numește întâi documentul emis (numărul care urmează rămâne lângă el), iar câmpurile lui nu se mai modifică:
      // formularul documentului următor vine din «Factură nouă»
      const zNr = corp.querySelector("#em-emisa-nr");
      if (zNr) { zNr.textContent = `${numeDoc} ${emisDoc}: ${numarCuSerie(r.serie, r.numar)} · urmează`; zNr.hidden = false; }
      ingheataDocumentul(corp);
      stergeCiorna(tenantId);   // [lotul 07.10 pct.2] emisă: ciorna și-a terminat rostul
      { const zcEmisa = corp.querySelector("#em-ciorna"); if (zcEmisa) zcEmisa.innerHTML = ""; }   // [15.1, F-A.1] anunțul „Factura începută… a fost păstrată” nu rămâne după emitere
      ciornaPornita = false;
      // [391, retestul 19.10.2026: „după emitere (F1A7) e încă oferit «Renunță la factură», cu mesajul fals «Ce ai scris se șterge; nu se
      // emite nimic»”] factura e emisă: nu mai e nimic la care să renunți
      const bRenunta = corp.querySelector("#em-renunta");
      if (bRenunta) bRenunta.remove();
      const cRenunta = document.getElementById("caseta-atentie-activa");
      if (cRenunta && corp.contains(cRenunta)) cRenunta.remove();
      // [deficiența 275c] firma neconectată la SPV (sau fără drept pentru CUI): se spune DE LA EMITERE, cu drumul spre conectare — și
      // formularul nu mai pleacă singur, ca mesajul să poată fi citit
      let stSpv = null;
      if ((sesiune.user() || {}).rol !== "client") try { stSpv = await api.get(`/tenants/${tenantId}/spv/stare`); }   // [17.5-Z24, AC1023] conectarea SPV e a cabinetului
       catch (e) {
        const z = document.createElement("div");
        rez2.appendChild(z);
        arataMesaj(z, `Starea SPV a firmei nu s-a putut citi (${e.mesaj || "eroare"}): o vezi în lista facturilor, pe rândul facturii.`, "avert");
      }
      const tSpv = stSpv ? textStareSpv(stSpv) : null;
      if (tSpv && tSpv.spreConectare) {
        // [15.1, F-A.1] starea SPV de după emitere: card-rezumat de un rând („SPV: fără drept pentru această firmă” + „Deschide Conectare SPV”), explicația și
        // termenul de transmitere pliate sub „▾ detalii” — nu un zid de text roșu
        // [307] termenul de 5 zile e al facturii OBLIGATORII (client stabilit / înregistrat în scopuri de TVA în România)
        const strain = ((corp.querySelector("#em-tara") || {}).value || "RO").toUpperCase() !== "RO"
          && !/^(RO|\d)/i.test(((corp.querySelector("#em-cui") || {}).value || "").trim());
        const [scurtSpv, ...restSpv] = String(tSpv.text).split(/(?<=\.)\s+/);
        const detaliiSpv = [restSpv.join(" "), "Factura emisă rămâne netrimisă în SPV; " + (strain
          ? "pentru un client care nu e stabilit în România, transmiterea în RO e-Factura nu e obligatorie (OUG 120/2021 art.10 alin.(1))."
          : "termenul de transmitere e de 5 zile lucrătoare de la emitere (OUG 120/2021 art.10 alin.(7)).")].filter(Boolean).join(" ");
        const z = cardRezumat({ text: scurtSpv.replace(/\.$/, ""), ton: "avertisment", detalii: detaliiSpv });
        z.style.marginTop = "8px";
        rez2.appendChild(z);
        const rand = z.querySelector(".ds-rezumat");
        butonSpreEcran(rand, "conectare_spv", nav, tenantId, { clasa: "buton-secundar" });
      }
      // [418c / 410, DS cap.27] confirmarea emiterii rămâne pe ecran; istoricul se deschide la cererea omului, nu singur după 1,2 s
      if (opt.dupaEmitere) {
        const b = document.createElement("button");
        b.type = "button"; b.className = "buton-secundar"; b.id = "em-spre-istoric"; b.style.marginTop = "8px";
        // [17.5-K57, AC801] istoricul se deschide pe luna facturii emise, cu rândul ei focalizat; butonul spune documentul și firma
        const ziEm = String(r.data_emitere || (corp.querySelector("#em-data") || {}).value || "").slice(0, 10);
        const firmaEm = (() => { try { return (JSON.parse(sessionStorage.getItem("iconta_firma_in_lucru") || "null") || {}).nume || ""; } catch { return ""; } })();
        const felEm = { proforma: "proforma", aviz: "avizul" }[(corp.querySelector("#em-tip") || {}).value] || "factura";   // [17.5-Z24, AC914.1]
        b.textContent = `Vezi ${felEm} ${numarCuSerie(r.serie, r.numar)}${firmaEm ? " (" + firmaEm + ")" : ""} în Istoric facturi, ${dataRo(ziEm.slice(0, 7) + "-01", "luna_an")} \u2192`;
        b.addEventListener("click", () => opt.dupaEmitere({ factura_id: r.factura_id, data: ziEm }));
        rez2.appendChild(b);
      }
    } catch (e) {
      const det = e && e.mesaj;
      const cursIndisp = e && e.cod === 409 && det && typeof det === "object" && det.cod === "CURS_INDISPONIBIL";
      const serieLipsa = e && e.detaliu && e.detaliu.cod === "SERIE_LIPSA";
      const spreEcran = e && e.detaliu && typeof e.detaliu === "object" && e.detaliu.ecran && e.detaliu.ecran !== "numerotare";
      if (e && e.detaliu && e.detaliu.cod === "ALEGE_CONT_VENIT") {
        intreabaContVenit(e.detaliu);   // [17.5-K62, AC844] prima factură cu linie liberă: contul de venit al firmei, ales explicit
      } else if (e && e.detaliu && e.detaliu.cod === "INTREABA_PLEACA_MARFA") {
        intreabaPleacaMarfa();   // [304] liniile au trecut: abia acum întrebarea
      } else if (e && e.detaliu && e.detaliu.cod === "INTREABA_DOVADA_TRANSPORT") {
        intreabaDovada(e.detaliu.intrebare);   // [lotul 12, C84] după linii și după „Pleacă marfa acum?”
      } else if (cursIndisp) {
        arataCursIndisponibil(det);
      } else if (serieLipsa) {
        arataSerieLipsa(e.detaliu);
      } else if (spreEcran) {
        arataRefuzCuEcran(e.detaliu);
      } else {
        plaseazaErori(rez2, e);
      }
      if (btn) { btn.disabled = false; btn.textContent = "Emite factură"; }
    }
  }

  // [lot 19 d12 → lotul 07.10 pct.2] Refuzul care trimite în ALT ecran (capitalul social, metoda de stoc, orice `detaliu.ecran`):
  // butonul deschide ecranul PESTE factură, iar „←” readuce formularul exact cum era (și ciorna îl păstrează pe orice alt drum).
  function arataRefuzCuEcran(det) {
    const rez = corp.querySelector("#em-rezultat");
    rez.className = "em-rezultat";
    rez.innerHTML = `
      <div class="em-curs-box">
        <div class="em-curs-titlu">⚠ ${esc(det.mesaj || "")}</div>
        <div class="em-curs-actiuni" id="em-refuz-actiuni"></div>
      </div>`;
    butonSpreEcran(rez.querySelector("#em-refuz-actiuni"), det.ecran, nav, tenantId,
      { id: det.ecran === "date_firma" ? "em-deschide-date-firma" : null, inapoiLa: "factură", camp: det.camp_ecran || null });
  }

  // [06.10.2026, comanda Costin §6.1] Seria obligatorie (CF art.319 alin.(20) lit.a): refuzul NU blochează — seria se
  // stabilește chiar aici, numărul următor rămâne același, iar emiterea continuă cu factura scrisă.
  function arataSerieLipsa(det) {
    const rez = corp.querySelector("#em-rezultat");
    rez.className = "em-rezultat";
    rez.innerHTML = `
      <div class="em-curs-box">
        <div class="em-curs-titlu">⚠ ${esc(det.mesaj || "")}</div>
        <label class="camp"><span class="camp-eticheta">Seria facturilor (ex: FCT)<span class="oblig">*</span></span>
          <input class="camp-input" id="em-serie-noua" autocomplete="off" maxlength="12"></label>
        <label class="camp"><span class="camp-eticheta">Numărul primei facturi din serie (gol = 1; dacă seria a mai fost folosită, după ultima emisă în ea)</span>
          <input class="camp-input" id="em-serie-start" type="number" min="1" step="1" autocomplete="off"></label>
        <div class="em-curs-actiuni">
          <button class="buton-primar" id="em-serie-si-emite" data-actiune="PUT /tenants/{tenant_id}/facturi/numerotare">Stabilește seria și emite</button>
        </div>
      </div>`;
    const inp = rez.querySelector("#em-serie-noua");
    focusFaraSalt(inp);
    rez.querySelector("#em-serie-si-emite").addEventListener("click", async () => {
      curataEroriCamp(rez);
      const serie = inp.value.trim();
      if (!serie) { eroareCamp(rez, "em-serie-noua", "Completează seria (legea cere numărul facturii într-o serie)."); return; }
      if (/^\d+$/.test(serie)) { eroareCamp(rez, "em-serie-noua", "Seria e un prefix cu litere (ex: FCT), nu un număr."); return; }
      // [lotul 13, 542] seria nouă pornește de la 1 (serverul: `facturi_api.urmatorul_in_serie`) sau de la numărul ales aici
      const st = rez.querySelector("#em-serie-start").value.trim();
      if (st && !(/^\d+$/.test(st) && Number(st) >= 1)) { eroareCamp(rez, "em-serie-start", "Numărul primei facturi e un număr întreg, de la 1."); return; }
      try {
        await api.put(`/tenants/${tenantId}/facturi/numerotare`, st ? { serie, numar_start: Number(st) } : { serie });
      } catch (er) {
        const ec = (er && er.erori_campuri) || [];
        const pe = ec.find((x) => x.camp === "numar_start");
        eroareCamp(rez, pe ? "em-serie-start" : "em-serie-noua", (pe && pe.mesaj) || (er && er.mesaj) || "Seria nu s-a putut salva."); return;
      }
      await reincarcaPregatirea();
      porniEmitere();
    });
  }

  function arataCursIndisponibil(det) {
    const rez = corp.querySelector("#em-rezultat");
    rez.className = "em-rezultat";
    rez.innerHTML = `
      <div class="em-curs-box">
        <div class="em-curs-titlu">⚠ Cursul BNR nu e disponibil momentan (${det.moneda}, ${dataRo(det.data)}).</div>
        <div class="em-curs-actiuni">
          <button class="buton-primar em-curs-retry" id="em-curs-retry">Reîncearcă</button>
          <button data-actiune="${actiuneEmitere}" class="buton-secundar em-buton-sec" id="em-curs-manual">Introdu manual</button>
        </div>
      </div>`;
    rez.querySelector("#em-curs-retry").addEventListener("click", () => trimiteEmitere(null));
    // [lotul 13, 673 — DS cap.2a v2.104] „Introdu manual” deschide o fereastră nouă cu cursul (înainte: câmpul apărea în zona rezultatului);
    // „Emite cu acest curs” întoarce la factură (formularul ei, completat, e păstrat de navigator) și emite de acolo
    rez.querySelector("#em-curs-manual").addEventListener("click", () => {
      nav.deschide("Cursul introdus de mână", (c2) => {
        c2.innerHTML = `
          <div class="em-curs-manual">
            <label for="em-curs-val">Curs ${det.moneda} → RON pentru ${dataRo(det.data)}</label>
            <input type="number" step="0.0001" id="em-curs-val" placeholder="ex. 5.2438" class="camp-input">
            <button class="buton-primar" id="em-curs-ok" data-actiune="${actiuneEmitere}">Emite cu acest curs</button>
            <div class="em-curs-avertisment">Introdu cursul BNR valabil pentru data facturii. Răspunderea corectitudinii îți revine.</div>
          </div>`;
        focusFaraSalt(c2.querySelector("#em-curs-val"));
        c2.querySelector("#em-curs-ok").addEventListener("click", () => {
          curataEroriCamp(c2);
          const v = parseFloat(c2.querySelector("#em-curs-val").value);
          if (!v || v <= 0) { eroareCamp(c2, "em-curs-val", "Scrie cursul BNR al zilei facturii (un număr mai mare ca 0)."); return; }
          nav.inapoi();
          trimiteEmitere(v);
        });
      });
    });
  }

  // [punte_stoc_v1] F172: poarta "pleaca marfa acum?" INAINTE de emitere, la firma CV cu linie de
  // articol (caseta-poarta, DS cap.5 v2.14). Fara articole -> emitere directa, flux identic cu azi.
  function porniEmitere() {
    curataEroriCamp(corp);
    // [lotul 12, C84] răspunsul la „Ai dovada transportului?” rămâne numai pentru aceleași linii de livrare intracomunitară (ca marfa)
    if (dovadaTransportCurent !== null && semnDovada !== semnLivrareIc()) dovadaTransportCurent = null;
    const tip = corp.querySelector("#em-tip").value;
    const cuArticole = linii.filter((l) => l && l.articol_id).length;
    // [decizia A 02.10] factura din bon nu descarcă gestiunea (marfa a ieșit cu bonul) -> fără poartă
    const dinBon = !!((corp.querySelector("#em-bon-nr") || {}).value || "").trim();
    if (cuArticole && tip === "factura" && !dinBon) {
      // [lotul 07.10 pct.17] întrebarea s-a pus deja pentru exact aceste articole: răspunsul rămâne (seria stabilită din
      // refuz, revenirea din Date firmă, a doua apăsare pe „Emite”); se pune din nou numai dacă s-au schimbat articolele.
      if (pleacaMarfaCurent !== null && semnMarfa === semnArticole()) { trimiteEmitere(null); return; }
      // [deficiența 304] întâi serverul verifică liniile (fără răspuns la întrebare): un refuz vine acum, nu după „Pleacă marfa acum?”;
      // numai dacă liniile trec, serverul cere răspunsul (`INTREABA_PLEACA_MARFA`) și atunci se pune întrebarea
      pleacaMarfaCurent = null;
      trimiteEmitere(null);
    } else {
      pleacaMarfaCurent = null;
      trimiteEmitere(null);
    }
  }
  // [17.5-Q3, F172] cât o poartă („Pleacă marfa acum?”, „Ai dovada transportului?”) e deschisă, „Emite factură” din bară e inactiv, cu motivul: răspunsul e
  // una din cele două alegeri din casetă (fiecare emite o singură dată); nu există a treia acțiune și nici o a doua cale de emitere
  const MOTIV_POARTA = "Răspunde întâi la întrebarea de deasupra: alegerea ta emite factura.";
  const asteaptaPoarta = () => { const b = corp.querySelector("#em-emite"); if (b) inactiv(b, MOTIV_POARTA); };
  const poartaRaspunsa = () => { const b = corp.querySelector("#em-emite"); if (b && b.getAttribute("data-motiv-inactiv") === MOTIV_POARTA) activ(b); };
  let contVenitAles = null;   // [17.5-K62, AC844] contul de venit ales în caseta primei facturi (trimis numai cu retrimiterea ei)
  function intreabaContVenit(det) {
    const rez = corp.querySelector("#em-rezultat");
    rez.className = "em-rezultat";
    asteaptaPoarta();
    intrebareContVenit(rez, det, (cont) => { poartaRaspunsa(); contVenitAles = cont; trimiteEmitere(null); },   // alegerea rămâne pentru întrebările următoare ale aceleiași emiteri
      () => { contVenitAles = null; rez.innerHTML = ""; poartaRaspunsa(); });
  }
  function intreabaDovada(intrebare) {
    const rez = corp.querySelector("#em-rezultat");
    rez.className = "em-rezultat";
    asteaptaPoarta();
    intrebareDovadaTransport(rez, intrebare, (da) => {
      poartaRaspunsa();
      dovadaTransportCurent = da; semnDovada = semnLivrareIc(); trimiteEmitere(null);
    }, { da: "em-dovada-da", nu: "em-dovada-nu" });
  }
  function semnLivrareIc() {
    // cheie internă (nu se afișează): liniile de livrare intracomunitară pentru care s-a răspuns
    return linii.filter((l) => l && l.categorie_tva === "livrare_ic").map((l) => [l.descriere, l.cantitate, l.pret_unitar].join(":")).join(",");
  }
  function intreabaPleacaMarfa() {
    const rez = corp.querySelector("#em-rezultat");
    rez.className = "em-rezultat";
    asteaptaPoarta();
    intrebarePleacaMarfa(rez, linii.filter((l) => l && l.articol_id).length, (da) => {
      poartaRaspunsa();
      pleacaMarfaCurent = da; semnMarfa = semnArticole(); salveazaCiorna(); trimiteEmitere(null);
    }, { da: "em-poarta-da", nu: "em-poarta-nu" });
  }
  function semnArticole() {
    // cheie internă (nu se afișează): articolele și cantitățile pentru care s-a răspuns
    return linii.filter((l) => l && l.articol_id).map((l) => [l.articol_id, l.cantitate].join(":")).join(",");
  }
  corp.querySelector("#em-emite").addEventListener("click", porniEmitere);
}

// audit_cab_lot1_v1

// emitere_inapoi_v1

// numerotare_configurata_v1

// fara_precompletari_v1
// emitere_std_v1 · batch 3b: randuri dinamice cap.24 (model pozitional + re-randare + stergere splice + backend autoritar 422.campuri)
