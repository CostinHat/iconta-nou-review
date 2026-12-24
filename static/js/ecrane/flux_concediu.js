// [cm_flux_v1] Concediu medical — introducere certificat + calcul + lista.
// Design System: cap.2 (form la buton), cap.4 (casete date), cap.1 (butoane), cap.5 (confirmaCaseta), cap.6 (mesaj succes).
// Modul ES de sine statator. nav/t/sal vin ca parametri.
import { api, semnAjutor, ultimaCerere, cate, esc, confirmaCaseta, dataRo, bani, baniCamp, pct, eroareCamp, curataEroriCamp, numarCuSerie, ALEGE, cereAlegerile, daNu, refuzPeRand, arataRefuzul, arataMesaj, selectDaNu, MESAJ_NUMAR_RO } from "../api.js?v=3a4bdf5ed0";
// [17.5-Z1, AC424] refuzul perioadei inverse a certificatului: un singur text, spus o singură dată
const MESAJ_ORDINE_CM = "Data de sfârșit nu poate fi înaintea datei de început.";
// [17.5-Z4, AC891] accidentul de muncă / boala profesională (02/03/04): regimul îl decide avizul casei de pensii / DSP (Legea 346/2002 art. 32)
const CODURI_ACCIDENT = ["02", "03", "04"];
const MESAJ_AVIZ = "Alege dacă există avizul casei teritoriale de pensii sau al direcției de sănătate publică: de el depinde regimul indemnizației.";
import { cerereSincrona } from "./rip_ecran.js?v=ed43bf55cb";   // [17.5-Z4] cererea sincronă comună
import { meniuActiuni } from "../ds_piese.js?v=7b530358a6";
import { ciornaFormular } from "../ciorna_formular.js?v=22572f14c3";  // [267, clasa] ciorna formularelor lungi de creare
import { sumaRo } from "./sal_sume.js?v=cd0be29c82";  // [lotul 13, 655] suma scrisă de om, prin `numarRo`
// [lotul 11, 440] numele câmpurilor din refuzul serverului (`salariati_api.salveaza_concediu`, corpul cererii) -> id-ul de pe ecran
const CAMPURI_CONCEDIU = { aviz_accident: "cm-aviz", aviz_numar: "cm-aviz-nr", aviz_data: "cm-aviz-data", urgenta_accident: "cm-urgenta-acc", serie: "cm-serie", numar: "cm-numar", cod: "cm-cod", cod_urgenta: "cm-urgenta", cnp_ingrijit: "cm-cnp-ingrijit",
  venit_realizat: "cm-venit", data_acordare: "cm-acord", data_inceput: "cm-inceput", data_sfarsit: "cm-sfarsit", diagnostic: "cm-diag",
  spitalizare: "cm-spital", program_national: "cm-program-national", zile_cm: "cm-zile", venituri_6_luni: "cm-ven6", zile_6_luni: "cm-zile6",
  este_continuare: "cm-continuare", serie_initiala: "cm-serie-ini", numar_initial: "cm-numar-ini" };

// [cm_coduri_v1 22.08.2026] Lista de coduri NU mai traieste aici. Denumirea vine din
// nomenclator (`core/nomenclator_cm.py`), procentul din registru (`salarizare.procent_cm`,
// doua variante datate ale OUG 158/2005 art.17(1)), iar eticheta se compune LA RANDARE, pe
// data certificatului. Scrisa de mana, lista omitea 11/91/92 - coduri legale pe care
// aplicatia le accepta - deci bloca introducerea lor. Vezi DECIZII.md D3.
let CM_CODURI_CACHE = null;

async function coduriCM(tenantId, laData) {
  const cheie = laData || "";
  if (CM_CODURI_CACHE && CM_CODURI_CACHE.cheie === cheie) return CM_CODURI_CACHE.lista;
  const q = laData ? `?la_data=${encodeURIComponent(laData)}` : "";
  const r = await api.get(`/tenants/${tenantId}/concedii/coduri${q}`);
  CM_CODURI_CACHE = { cheie, lista: r.coduri || [] };
  return CM_CODURI_CACHE.lista;
}

function optiuniCM(lista) {
  // eticheta se COMPUNE aici: cod + denumire + procent. Niciuna nu e scrisa in fisierul asta.
  return lista.map((c) => {
    const p = c.procent_text ? ` (${esc(c.procent_text)})` : "";
    return `<option value="${esc(c.cod)}">${esc(c.cod)} \u2014 ${esc(c.denumire)}${p}</option>`;
  }).join("");
}

export async function fluxConcediu(nav, t, sal, dupaSalvare) {
  // sal = { id, nume } (salariatul selectat)
  const numeSal = [sal.prenume, sal.nume].filter(Boolean).join(" ") || "salariat fără nume";   // [258] nu id-ul intern
  // [lotul 13, 673] fereastră nouă, centrată, cât ecranul (nu un pas în fereastra salariatului); certificatul nou are fereastra lui
  nav.deschide("Concediu medical · " + numeSal, (corp) => randeaza(corp), { lat: "tabel" });
  let rezultatSalvat = "";   // rezultatul ultimului certificat salvat, arătat deasupra listei la întoarcerea în ea (DS cap.27)

  const accident = (c) => CODURI_ACCIDENT.includes(String(c.cod || "").padStart(2, "0"));
  const butonSterge = (c) => `<button class="buton-sters buton-mic" data-sterge="${c.id}" data-actiune="DELETE /tenants/{tenant_id}/salariati/{salariat_id}/concedii/{cm_id}">\u0218terge</button>`;
  // [17.5-Z4, AC891] certificatul de accident salvat fără aviz: «Avizul a sosit» e acțiunea obișnuită, «Șterge» trece în meniul «Acțiuni» (DS v2.110)
  const randActiuni = (c) => (accident(c) && !c.aviz)
    ? `<button class="buton-secundar buton-mic" data-aviz="${c.id}" data-actiune="POST /tenants/{tenant_id}/salariati/{salariat_id}/concedii/{cm_id}/aviz">Avizul a sosit</button>${meniuActiuni([butonSterge(c)])}`
    : butonSterge(c);

  async function randeaza(corp) {
    corp.innerHTML = `<p class="ecran-nota">Se \u00eencarc\u0103...</p>`;
    let lista = [];
    try {
      const r = await api.get(`/tenants/${t.id}/salariati/${sal.id}/concedii`);
      lista = (r && r.concedii) || [];
    } catch (e) {   // [17.5-Z4, AC612] motivul serverului, escapat; fără motiv, ce nu s-a putut face
      corp.innerHTML = `<p class="ecran-nota">Nu s-au putut încărca concediile medicale${e && e.mesaj ? ": " + esc(e.mesaj) : "."}</p>`; return;
    }

    const randuriLista = !lista.length
      ? `<div class="stare-goala">Niciun concediu medical \u00eenregistrat.</div>`
      : lista.map((c) => `
        <div class="pf-frand">
          <div class="pf-frand-text">
            <div class="pf-frand-nume">${esc(numarCuSerie(c.serie, c.numar))} \u00b7 cod ${esc(c.cod || "")} \u00b7 ${cate(c.zile, "zi", "zile")}</div>
            <div class="pf-frand-sub">${dataRo(c.data_inceput)} \u2192 ${dataRo(c.data_sfarsit)} \u00b7 indemniza\u021bie brut\u0103 ${bani(c.indemnizatie || 0)} lei \u00b7 net ${bani(c.net || 0)} lei${
              c.aviz ? ` \u00b7 aviz ${esc(c.aviz.numar)} din ${dataRo(c.aviz.data)}${c.aviz.urgenta ? ", urgen\u021b\u0103" : ""}` : (accident(c) ? " \u00b7 f\u0103r\u0103 aviz (regimul bolii obi\u0219nuite)" : "")}</div>
          </div>
          ${randActiuni(c)}
        </div>`).join("");

    corp.innerHTML = `
      <h2 class="pf-titlu">Concedii medicale ${semnAjutor("F122")}</h2>
      <p class="pf-sub">Salariat: <strong>${esc(numeSal)}</strong></p>
      <p class="pf-intro">Certificatele de concediu medical ale salariatului. Prima zi din fiecare certificat nu se pl\u0103te\u0219te (OUG 91/2025, p\u00e2n\u0103 la 31.12.2027).
        <button class="buton-primar" id="cm-nou" data-actiune="POST /tenants/{tenant_id}/salariati/{salariat_id}/concedii" style="margin-left:12px">+ Certificat nou</button></p>
      <div id="cm-form-zona">${rezultatSalvat ? `<div id="cm-rezultat">${rezultatSalvat}</div>` : ""}</div>
      <div class="pf-lista">${randuriLista}</div>`;
    rezultatSalvat = "";

    corp.querySelector("#cm-nou").addEventListener("click", () => {
      nav.deschide("Certificat nou · " + numeSal, (c2) => deschideFormular(c2), { lat: "tabel" });
    });

    corp.querySelectorAll("[data-aviz]").forEach((b) => b.addEventListener("click", () => {
      const cert = lista.find((c) => String(c.id) === b.dataset.aviz);
      nav.deschide("Avizul accidentului · " + numeSal, (c3) => formularAviz(c3, cert, corp), { lat: "tabel" });
    }));

    corp.querySelectorAll("[data-sterge]").forEach((b) => b.addEventListener("click", () => {
      confirmaCaseta(b, "\u0218tergi acest concediu medical? Ac\u021biunea nu poate fi anulat\u0103.", async () => {
        try {
          await api.del(`/tenants/${t.id}/salariati/${sal.id}/concedii/${b.dataset.sterge}`);
          randeaza(corp);
          if (dupaSalvare) dupaSalvare();
        } catch (e) {
          refuzPeRand(b, e.mesaj || "eroare");
        }
      }, { textOk: "\u0218terge" });
    }));
  }

  // [17.5-Z4, AC891] rezultatul calculului, cu sumele în câmpuri etichetate (`data-camp`); la accidentul confirmat, partea angajatorului
  // e a primelor 3 zile (Legea 346/2002 art. 34), restul din fondul de accidente de muncă; `diferenta` = suma nouă minus suma salvată
  function panouRezultat(c, titlu, diferenta) {
    const acc = !!c.accident_confirmat;
    return `
          <div class="panou" style="margin-top:12px;max-width:520px">
            <div class="pf-frand-nume" style="color:var(--verde);margin-bottom:8px">\u2713 ${esc(titlu)}</div>
            <div class="pac-rez-rand"><span>Media zilnic\u0103</span><b>${bani(c.media_zilnica || 0)} lei</b></div>
            <div class="pac-rez-rand"><span>Procent</span><b>${pct(c.procent || 0)}</b></div>
            <div class="pac-rez-rand"><span>Zile pl\u0103tite (dup\u0103 diminuare ${c.diminuare ? "1 zi" : "0"})</span><b>${c.zile_platite || 0}</b></div>
            <div class="pac-rez-rand"><span>${acc ? "Suportat angajator (primele 3 zile)" : "Suportat angajator (zile 2\u20136)"}</span><b>${bani(c.brut_ang || 0)} lei</b></div>
            <div class="pac-rez-rand"><span>${acc ? "Din fondul de accidente de munc\u0103 (din ziua 4)" : "Suportat FNUASS (din ziua 7)"}</span><b>${bani(c.brut_fnuass || 0)} lei</b></div>
            <div class="pac-rez-rand" style="border-top:1px solid var(--linie);margin-top:6px;padding-top:6px"><span>Indemniza\u021bie brut\u0103</span><b data-camp="indemnizatie">${bani(c.brut || 0)} lei</b></div>
            ${diferenta == null ? "" : `<div class="pac-rez-rand"><span>Diferen\u021b\u0103 fa\u021b\u0103 de suma pl\u0103tit\u0103</span><b data-camp="diferenta">${bani(diferenta)} lei</b></div>`}
            <div class="pac-rez-rand"><span>CASS</span><b>${bani(c.cass || 0)} lei</b></div>
            <div class="pac-rez-rand"><span>Impozit</span><b>${bani(c.impozit || 0)} lei</b></div>
            <div class="pac-rez-rand"><span><b>Net</b></span><b>${bani(c.net || 0)} lei</b></div>
          </div>`;
  }

  // câmpurile avizului: numărul, data și urgența (Da / Nu), aceleași în certificatul nou și în «Avizul a sosit»
  const campuriAviz = () => `
          <label class="camp"><span class="camp-eticheta">Num\u0103rul avizului<span class="oblig">*</span></span><input type="text" id="cm-aviz-nr" class="camp-input"></label>
          <label class="camp"><span class="camp-eticheta">Data avizului<span class="oblig">*</span></span><input type="date" id="cm-aviz-data" class="camp-input"></label>
          <div class="camp"><span class="camp-eticheta">Urgen\u021b\u0103 medico-chirurgical\u0103<span class="oblig">*</span></span>${selectDaNu('id="cm-urgenta-acc"', null, "Urgență medico-chirurgicală")}<span class="camp-ajutor">Da: procentul urgen\u021bei (Legea 346/2002 art. 33 alin. (3)). Nu: procentul de baz\u0103 (art. 33 alin. (1)).</span></div>`;
  // lipsurile avizului, lângă câmpurile lor; întoarce true dacă lipsește ceva
  const lipsuriAviz = (zona) => {
    let lipsa = false;
    if (!(zona.querySelector("#cm-aviz-nr").value || "").trim()) { eroareCamp(zona, "cm-aviz-nr", "Completează numărul avizului."); lipsa = true; }
    if (!zona.querySelector("#cm-aviz-data").value) { eroareCamp(zona, "cm-aviz-data", "Completează data avizului."); lipsa = true; }
    if (cereAlegerile(zona, ["#cm-urgenta-acc"]) || daNu(zona.querySelector("#cm-urgenta-acc")) === null) { eroareCamp(zona, "cm-urgenta-acc", "Alege dacă accidentul este urgență medico-chirurgicală."); lipsa = true; }
    return lipsa;
  };

  function formularAviz(corp, cert, corpLista) {
    corp.innerHTML = `<h2 class="pf-titlu">Avizul accidentului</h2>
      <p class="pf-intro">Certificatul ${esc(numarCuSerie(cert.serie, cert.numar))} (cod ${esc(cert.cod)}) s-a salvat f\u0103r\u0103 aviz, \u00een regimul bolii obi\u0219nuite (${bani(cert.indemnizatie || 0)} lei). Cu avizul casei teritoriale de pensii sau al direc\u021biei de s\u0103n\u0103tate public\u0103, indemniza\u021bia se recalculeaz\u0103 dup\u0103 Legea 346/2002, f\u0103r\u0103 reintroducerea certificatului.</p>
      <div data-formular style="max-width:720px"><div class="grila-campuri" style="max-width:none">${campuriAviz()}</div>
        <div class="bara-fixa"><p style="margin-top:14px">
          <button class="buton-primar" id="cm-aviz-salveaza" data-actiune="POST /tenants/{tenant_id}/salariati/{salariat_id}/concedii/{cm_id}/aviz">Salveaz\u0103 avizul \u0219i recalculeaz\u0103</button>
          <button class="buton-secundar" id="cm-aviz-renunta" style="margin-left:10px">Renun\u021b\u0103</button></p>
        <div id="cm-rezultat"></div></div></div>`;
    corp.querySelector("#cm-aviz-renunta").addEventListener("click", () => nav.inapoi());
    const btn = corp.querySelector("#cm-aviz-salveaza");
    btn.addEventListener("click", async () => {
      const rez = corp.querySelector("#cm-rezultat");
      rez.innerHTML = "";
      curataEroriCamp(corp);
      if (lipsuriAviz(corp)) return;
      btn.disabled = true;
      try {
        const r = await api.post(`/tenants/${t.id}/salariati/${sal.id}/concedii/${cert.id}/aviz`, {
          aviz_numar: corp.querySelector("#cm-aviz-nr").value.trim(), aviz_data: corp.querySelector("#cm-aviz-data").value,
          urgenta_accident: daNu(corp.querySelector("#cm-urgenta-acc")) });
        rez.innerHTML = panouRezultat(r.calcul || {}, "Aviz salvat, certificat recalculat", r.diferenta);
        randeaza(corpLista);
        if (dupaSalvare) dupaSalvare();
      } catch (e) {
        btn.disabled = false;
        arataRefuzul(corp, e && e.mesaj ? e : { ...(e || {}), mesaj: "Nu s-a putut salva avizul." }, rez, { campuri: {} });
      }
    });
  }

  async function deschideFormular(corp) {
    corp.innerHTML = `<h2 class="pf-titlu">Datele certificatului</h2><div id="cm-form-zona"></div>`;
    const zona = corp.querySelector("#cm-form-zona");
    const optCod = optiuniCM(await coduriCM(t.id, null));
    zona.innerHTML = `
      <div class="cm-form" data-formular style="display:block;margin:12px 0;max-width:720px">
        <div class="grila-campuri" style="max-width:none">
          <label class="camp"><span class="camp-eticheta">Serie</span><input type="text" id="cm-serie" class="camp-input" placeholder="ex. AB"></label>
          <label class="camp"><span class="camp-eticheta">Num\u0103r</span><input type="text" id="cm-numar" class="camp-input" placeholder="ex. 1234567"></label>
          <label class="camp" style="grid-column:span 2"><span class="camp-eticheta">Cod indemniza\u021bie</span><select id="cm-cod" class="camp-input">${ALEGE}${optCod}</select></label>
          <div id="cm-aviz-zona" style="grid-column:span 2;display:none">
            <div class="camp"><span class="camp-eticheta">Avizul casei de pensii / direc\u021biei de s\u0103n\u0103tate publice<span class="oblig">*</span></span>${selectDaNu('id="cm-aviz"', null, "Avizul casei de pensii / direcției de sănătate publice")}<span class="camp-ajutor">Da: regimul accidentului de munc\u0103 (Legea 346/2002), f\u0103r\u0103 diminuare, primele 3 zile la angajator. Nu: regimul bolii obi\u0219nuite (OUG 158/2005, ca la codul 01); c\u00e2nd avizul sose\u0219te, \u00eel completezi din lista certificatelor.</span></div>
            <div id="cm-aviz-detalii" class="grila-campuri" style="max-width:none;display:none">${campuriAviz()}</div>
          </div>
          <label class="camp" id="cm-venit-zona" style="grid-column:span 2;display:none"><span class="camp-eticheta">Venit brut realizat \u00een perioada CM, dup\u0103 reducerea timpului (lei)<span class="oblig">*</span></span><input type="text" inputmode="decimal" id="cm-venit" class="camp-input"></label>
          <label class="camp" id="cm-urgenta-zona" style="grid-column:span 2;display:none"><span class="camp-eticheta" id="cm-urgenta-eticheta">Cod urgen\u021b\u0103 medico-chirurgical\u0103<span class="oblig">*</span></span><input type="number" id="cm-urgenta" class="camp-input" min="1" max="177" placeholder="1\u2013177"><span class="camp-ajutor" id="cm-urgenta-ajutor">Cod din nomenclatorul urgen\u021belor medico-chirurgicale (HG 423/2020). D112 \u00eel cere obligatoriu la codul 06.</span></label>
          <label class="camp" id="cm-cnp-zona" style="grid-column:span 2;display:none"><span class="camp-eticheta">CNP-ul persoanei \u00eengrijite<span class="oblig">*</span></span><input type="text" id="cm-cnp-ingrijit" class="camp-input" maxlength="13" inputmode="numeric" placeholder="13 cifre"><span class="camp-ajutor">CNP-ul copilului (cod 09/91/92) sau al pacientului cu afec\u021biuni oncologice (cod 17) pentru care s-a eliberat certificatul. D112 \u00eel cere obligatoriu (regula DUK S97).</span></label>
          <label class="camp"><span class="camp-eticheta">Data acord\u0103rii</span><input type="date" id="cm-acord" class="camp-input"></label>
          <label class="camp"><span class="camp-eticheta">Data \u00eenceput<span class="oblig">*</span></span><input type="date" id="cm-inceput" class="camp-input"></label>
          <label class="camp"><span class="camp-eticheta">Data sf\u00e2r\u0219it <span class="oblig">*</span></span><input type="date" id="cm-sfarsit" class="camp-input"></label>
          <label class="camp"><span class="camp-eticheta">Zile lucr\u0103toare CM<span class="oblig">*</span></span><input type="number" id="cm-zile" class="camp-input" min="0" placeholder="ex. 8"><span id="cm-zile-avert" role="status"></span></label>
        </div>
        <div class="pf-frand-nume" style="margin:14px 0 6px">Episod de boală</div>
        <div class="camp" style="max-width:420px"><span class="camp-eticheta">Certificat de continuare (același episod de boală)<span class="oblig">*</span></span>${selectDaNu('id="cm-continuare"', null, "Certificat de continuare")}</div>
        <div id="cm-episod-zona" style="display:none;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin-top:8px">
          <label class="camp"><span class="camp-eticheta">Seria certificatului inițial<span class="oblig">*</span></span><input type="text" id="cm-serie-ini" class="camp-input" placeholder="ex. AB"><span class="camp-ajutor">Seria și numărul certificatului inițial al episodului (tipărite pe certificatul de continuare). Indemnizația se calculează pe durata întregului episod (OUG 158/2005 art.17(1)): adăugarea continuării poate ridica procentul certificatelor anterioare (procentul valabil se vede în dreptul codului).</span></label>
          <label class="camp"><span class="camp-eticheta">Numărul certificatului inițial<span class="oblig">*</span></span><input type="text" id="cm-numar-ini" class="camp-input" placeholder="ex. 1234567"></label>
        </div>
        <div class="pf-frand-nume" style="margin:14px 0 6px">Baza de calcul (ultimele 6 luni)</div>
        <div class="grila-campuri" style="max-width:none">
          <label class="camp"><span class="camp-eticheta">Venituri brute 6 luni<span class="oblig">*</span></span><input type="text" inputmode="decimal" id="cm-ven6" class="camp-input" placeholder="suma total\u0103"><span class="camp-ajutor">Suma veniturilor brute din ultimele 6 luni lucrate (din statele de plat\u0103). Baza = aceast\u0103 sum\u0103 \u00eemp\u0103r\u021bit\u0103 la zilele lucr\u0103toare.</span></label>
          <label class="camp"><span class="camp-eticheta">Zile lucr\u0103toare 6 luni<span class="oblig">*</span></span><input type="number" id="cm-zile6" class="camp-input" min="1" placeholder="ex. 126"><span class="camp-ajutor">Total zile lucr\u0103toare din acelea\u0219i 6 luni (ex. ~126 pentru 6 luni pline).</span></label>
        </div>
        <!-- [17.5-J2, J2-R4] propunerea bazei stă imediat sub Venituri / Zile, înainte de Diagnostic, Spitalizare și Pacient: sub ele cădea sub bara fixă -->
        <p class="camp-ajutor" id="cm-baza-propusa" role="status"></p>   <!-- [17.5-J, AC109] propunerea bazei din statele de plată -->
        <!-- [17.5-K57, AC790] stagiul de asigurare dovedit extern: se cere numai când evidența firmei nu arată 6 luni (salariat angajat de curând) -->
        <label class="camp"><span class="camp-eticheta">Dovada stagiului de asigurare (dacă salariatul e angajat de mai puțin de 6 luni)</span><input type="text" id="cm-stagiu" class="camp-input" placeholder="ex. adeverința de stagiu nr. … din …"><span class="camp-ajutor">OUG 158/2005 art. 7: concediul cere 6 luni de asigurare în ultimele 12. Când evidența firmei nu le arată, scrie documentul care le dovedește (adeverința angajatorului anterior sau a casei de sănătate). Sumele din baza de calcul nu dovedesc stagiul.</span></label>
        <div class="grila-campuri" style="max-width:none">
          <label class="camp"><span class="camp-eticheta">Diagnostic (op\u021bional)</span><input type="text" id="cm-diag" class="camp-input"></label>
          <!-- [lotul 07.10 B, DS cap.17] DA/NU situaționale: alese de om, nu căsuțe nebifate („Nu” ales de ecran) -->
          <div class="camp"><span class="camp-eticheta">Spitalizare (prima zi se plătește)<span class="oblig">*</span></span>${selectDaNu('id="cm-spital"', null, "Spitalizare")}</div>
          <div class="camp"><span class="camp-eticheta">Pacient în program național de sănătate (D112 D_9a)<span class="oblig">*</span></span>${selectDaNu('id="cm-program-national"', null, "Pacient în program național de sănătate")}</div>
        </div>
        <div class="bara-fixa"><p style="margin-top:14px">
          <button class="buton-primar" id="cm-calc" data-actiune="POST /tenants/{tenant_id}/salariati/{salariat_id}/concedii">Calculeaz\u0103 \u0219i salveaz\u0103</button>
          <button class="buton-secundar" id="cm-renunta" style="margin-left:10px">Renun\u021b\u0103</button>
        </p>
        <div id="cm-rezultat"></div></div>
      </div>`;
    const selCod = zona.querySelector("#cm-cod");
    const venitZona = zona.querySelector("#cm-venit-zona");
    selCod.addEventListener("change", () => { venitZona.style.display = selCod.value === "10" ? "" : "none"; });  // [cod10] camp conditionat
    const urgentaZona = zona.querySelector("#cm-urgenta-zona");
    // [cod06] D_11 cod urgență; [lotul 11, C92] la codul 10 același câmp poartă numărul avizului medicului expert (D112 D_13, „D_13#null
    // pentru D_9 = 10”, DUK regula S102) — până la 22.10.2026 se arăta numai la 06, deci un certificat cod 10 nu putea trece de DUK
    const CAMP_URGENTA = {
      "06": { eticheta: "Cod urgen\u021b\u0103 medico-chirurgical\u0103", max: "177", exemplu: "1\u2013177",
              ajutor: "Cod din nomenclatorul urgen\u021belor medico-chirurgicale (HG 423/2020). D112 \u00eel cere obligatoriu la codul 06." },
      "10": { eticheta: "Num\u0103rul avizului medicului expert", max: "", exemplu: "",
              ajutor: "Obligatoriu la codul 10: \u00eel cere D112 (D_13)." },
    };
    // [lotul 11, C92, aceeași clasă] 05 / 51: codul bolii infecto-contagioase (D112 D_12, „daca D_9= (05,51) atunci D_12#null”, „D_12<= 36”)
    CAMP_URGENTA["05"] = CAMP_URGENTA["51"] = { eticheta: "Cod boal\u0103 infecto-contagioas\u0103", max: "36", exemplu: "1\u201336",
      ajutor: "Codul bolii de pe certificat (grupa A sau boala pentru care se instituie izolarea). Obligatoriu la codurile 05 \u0219i 51: \u00eel cere D112 (D_12)." };
    selCod.addEventListener("change", () => {
      const c = CAMP_URGENTA[selCod.value];
      urgentaZona.style.display = c ? "" : "none";
      if (!c) return;
      zona.querySelector("#cm-urgenta-eticheta").firstChild.nodeValue = c.eticheta;
      zona.querySelector("#cm-urgenta-ajutor").textContent = c.ajutor;
      const inpUrg = zona.querySelector("#cm-urgenta");
      if (c.max) inpUrg.max = c.max; else inpUrg.removeAttribute("max");
      inpUrg.placeholder = c.exemplu;
    });
    // [17.5-Z4, AC891] alegerea avizului numai la 02/03/04; numărul, data și urgența numai la aviz «Da»
    const avizZona = zona.querySelector("#cm-aviz-zona");
    const avizSel = zona.querySelector("#cm-aviz");
    const avizDetalii = zona.querySelector("#cm-aviz-detalii");
    const arataAviz = () => {
      avizZona.style.display = CODURI_ACCIDENT.includes(selCod.value) ? "" : "none";
      avizDetalii.style.display = daNu(avizSel) === true ? "grid" : "none";
    };
    selCod.addEventListener("change", arataAviz);
    avizSel.addEventListener("change", arataAviz);
    const cnpZona = zona.querySelector("#cm-cnp-zona");
    selCod.addEventListener("change", () => { cnpZona.style.display = ["09","91","92","17"].includes(selCod.value) ? "" : "none"; });  // [D_8/D_8a] CNP persoana ingrijita, camp conditionat
    const chkCont = zona.querySelector("#cm-continuare");
    const episodZona = zona.querySelector("#cm-episod-zona");
    chkCont.addEventListener("change", () => { episodZona.style.display = daNu(chkCont) === true ? "grid" : "none"; });  // [CM-episod] campuri certificat initial, conditionat


    // [267, clasa „formularele lungi”] certificatul început rămâne la închidere / ieșirea din pagină și revine la redeschidere;
    // ciorna se șterge la salvare și la „Renunță”. [495, clasa] ciorna stă pe server (utilizator + firmă): se regăsește și pe alt calculator
    const ciorna = ciornaFormular(zona, "iconta_ciorna_cm:" + t.id + ":" + sal.id,
      ["cm-serie", "cm-numar", "cm-cod", "cm-venit", "cm-urgenta", "cm-cnp-ingrijit", "cm-acord", "cm-inceput", "cm-sfarsit", "cm-zile",
       "cm-continuare", "cm-serie-ini", "cm-numar-ini", "cm-ven6", "cm-zile6", "cm-stagiu", "cm-diag", "cm-spital", "cm-program-national"],
      { tenantId: t.id, formular: "concediu_medical:" + sal.id });
    const refacute = () => { selCod.dispatchEvent(new Event("change")); chkCont.dispatchEvent(new Event("change")); };
    if (ciorna.refacuta) refacute();
    ciorna.gata.then((deLaServer) => { if (deLaServer && zona.isConnected) refacute(); });
    zona.querySelector("#cm-renunta").addEventListener("click", () => { ciorna.sterge(); nav.inapoi(); });

    // Auto-calcul zile lucratoare (FARA sarbatori legale, OUG 158/2005 art.10) intre inceput
    // si sfarsit; contabilul poate suprascrie. Calendarul e pe backend (sursa unica), NU
    // reimplementat in JS cu getDay() - vechiul cod ignora sarbatorile -> zile CM gresite in D112.
    // [C102] Raspunsul vine dupa `await`: un raspuns depasit (datele s-au schimbat intre timp) nu se scrie, iar cifra scrisa de
    // contabil nu se inlocuieste. [C102.1, lotul 12] Propunerea se scrie cat timp campul e GOL sau are inca propunerea ecranului
    // (neatins de om) — pana la 24.10.2026 orice tasta in camp, chiar golit dupa, oprea propunerea pentru totdeauna. Nu se scrie in
    // campul in care omul are cursorul (ar lipi cifrele, „1010 zile”); cand il paraseste gol, propunerea vine. Peste zilele lucratoare
    // ale intervalului: avertisment langa camp (iar la salvare serverul cere confirmarea, `salariati_api.salveaza_concediu`).
    const cerereZile = ultimaCerere();   // [C103] mecanismul unic
    const inpZile = zona.querySelector("#cm-zile");
    const avertZile = zona.querySelector("#cm-zile-avert");
    let propusa = null;        // ultima propunere scrisă de ecran (text), ca să se știe dacă cifra din câmp e a omului
    let zileInterval = null;   // zilele lucrătoare ale intervalului ales, după calendarul serverului
    const scrisaDeOm = () => { const v = (inpZile.value || "").trim(); return v !== "" && v !== propusa; };
    const avertizeazaZile = () => {
      const z = parseInt(inpZile.value, 10);
      arataMesaj(avertZile, zileInterval != null && Number.isInteger(z) && z > zileInterval
        ? `Între ${dataRo(zona.querySelector("#cm-inceput").value)} și ${dataRo(zona.querySelector("#cm-sfarsit").value)} sunt ${cate(zileInterval, "zi lucrătoare", "zile lucrătoare")} (fără weekend și sărbători legale), iar aici scrie ${cate(z, "zi", "zile")}. Verifică cifra de pe certificat.`
        : "", "avert");
    };
    const recalcZile = async () => {
      const di = zona.querySelector("#cm-inceput").value;
      const ds = zona.querySelector("#cm-sfarsit").value;
      const actuala = cerereZile();
      if (!di || !ds || ds < di) { zileInterval = null; avertizeazaZile(); return; }
      try {
        const r = await api.get(`/util/zile-lucratoare?start=${di}&end=${ds}`);
        if (!actuala() || !r || typeof r.zile !== "number") return;
        zileInterval = r.zile;
        if (!scrisaDeOm() && document.activeElement !== inpZile) { inpZile.value = r.zile; propusa = String(r.zile); }
        avertizeazaZile();
      } catch { /* auto-calcul best-effort; contabilul poate completa manual */ }
    };
    zona.querySelector("#cm-inceput").addEventListener("change", recalcZile);
    zona.querySelector("#cm-sfarsit").addEventListener("change", recalcZile);
    // [17.5-Z1, AC424] perioada inversată (sfârșitul înaintea începutului) se spune o singură dată, lângă «Data sfârșit» (câmpul care o corectează),
    // la ieșirea din câmp și la apăsare (fără copie în caseta de lângă buton); corectată oricare dintre date, motivul pleacă
    const verificaOrdinea = () => {
      const di = zona.querySelector("#cm-inceput").value, ds = zona.querySelector("#cm-sfarsit").value;
      const campSf = zona.querySelector("#cm-sfarsit");
      const eroare = zona.querySelector('.msg-eroare[data-camp="cm-sfarsit"]');
      if (di && ds && ds < di) {
        if (!eroare || eroare.textContent !== MESAJ_ORDINE_CM) eroareCamp(zona, "cm-sfarsit", MESAJ_ORDINE_CM, { inRezumat: false });
      } else if (eroare && eroare.textContent === MESAJ_ORDINE_CM) curataEroriCamp(campSf.closest("label") || campSf.parentElement);
    };
    zona.querySelector("#cm-inceput").addEventListener("change", verificaOrdinea);
    zona.querySelector("#cm-sfarsit").addEventListener("change", verificaOrdinea);
    inpZile.addEventListener("input", avertizeazaZile);
    inpZile.addEventListener("blur", () => { if (!(inpZile.value || "").trim()) recalcZile(); });
    // ciorna refăcută cu date, dar fără zile: propunerea vine din intervalul ei (cifra din ciornă, dacă e, rămâne a omului)
    if (ciorna.refacuta) recalcZile();
    ciorna.gata.then((deLaServer) => { if (deLaServer && zona.isConnected) recalcZile(); });

    // [17.5-J, AC109] baza de calcul PROPUSĂ din statele de plată ale celor 6 luni încheiate dinaintea datei de început (serverul, `core/baza_cm.py`).
    // Se scrie numai în câmpurile încă goale sau cu propunerea ecranului (nu peste cifra omului); defalcarea lunară se trimite la salvare numai
    // cât timp AMBELE câmpuri au încă valorile propuse (altfel calea veche: venit și zile pe sumă). Raspunsul depășit nu se scrie (mecanismul unic).
    const cerereBaza = ultimaCerere();
    const inpVen6 = zona.querySelector("#cm-ven6");
    const inpZile6 = zona.querySelector("#cm-zile6");
    const mesajBaza = zona.querySelector("#cm-baza-propusa");
    let bazaPropusa = null;   // {venituri_lunare} cât timp propunerea e în câmpuri
    let venPropus = null, zilePropuse = null;   // valorile propuse de ecran (numere); câmpul poate reformata textul, deci se compară valorile, nu șirurile
    const lunaRo = (iso) => dataRo(iso, "luna_an");
    const interval = (a, b) => (a.slice(0, 4) === b.slice(0, 4) ? `${lunaRo(a).split(" ")[0]}\u2013${lunaRo(b)}` : `${lunaRo(a)}\u2013${lunaRo(b)}`);
    const nemodificat = (inp, propus, citeste) => { const v = (inp.value || "").trim(); return v === "" || (propus !== null && citeste(inp) === propus); };
    const venDin = (inp) => Math.round(sumaRo(inp) * 100);   // în bani, ca să nu compare zecimale
    const zileDin = (inp) => parseInt(inp.value, 10);
    const propuneBaza = async () => {
      const di = zona.querySelector("#cm-inceput").value;
      const actuala = cerereBaza();
      if (!di) return;
      let r;
      try { r = await api.get(`/tenants/${t.id}/salariati/${sal.id}/baza-cm?data_inceput=${di}`); } catch { return; }
      if (!actuala() || !r) return;
      if (!nemodificat(inpVen6, venPropus, venDin) || !nemodificat(inpZile6, zilePropuse, zileDin)) { bazaPropusa = null; return; }   // valoarea omului rămâne
      if (!r.propus) {
        inpVen6.value = ""; inpZile6.value = ""; venPropus = zilePropuse = null; bazaPropusa = null;
        arataMesaj(mesajBaza, "Nu există state de plată pentru cele 6 luni; introdu baza de mână.", "avert");
        return;
      }
      inpVen6.value = baniCamp(r.venit); inpZile6.value = String(r.zile);   // [17.5-F12, AC241] valoarea unui câmp editabil: reprezentarea tehnică, nu afișarea
      venPropus = venDin(inpVen6); zilePropuse = zileDin(inpZile6);
      bazaPropusa = { venituri_lunare: r.venituri_lunare };
      arataMesaj(mesajBaza, `Propus din statele de plată: ${bani(r.venit)} lei brut, ${cate(r.zile, "zi lucrătoare", "zile lucrătoare")} (${interval(r.prima_luna, r.ultima_luna)}). Poți modifica.`, "info");
    };
    zona.querySelector("#cm-inceput").addEventListener("change", propuneBaza);
    if (ciorna.refacuta) propuneBaza();
    ciorna.gata.then((deLaServer) => { if (deLaServer && zona.isConnected) propuneBaza(); });

    zona.querySelector("#cm-calc").addEventListener("click", async () => {
      const rez = zona.querySelector("#cm-rezultat");
      rez.innerHTML = "";
      curataEroriCamp(zona);
      // [FAPT_FISCAL_NECERUT] fără alegere nu se trimite; [lotul 11, 440] alegerile lipsă și câmpurile greșite se arată DEODATĂ (un singur `return`)
      let faraAlegere = false; if (cereAlegerile(zona, ["#cm-cod"])) faraAlegere = true;
      if (cereAlegerile(zona, ["#cm-continuare", "#cm-spital", "#cm-program-national"])) faraAlegere = true;   // [lotul 13, 676] Da / Nu = butoane alăturate (mecanismul comun)
      const inceput = zona.querySelector("#cm-inceput").value;
      const sfarsit = zona.querySelector("#cm-sfarsit").value;
      const zile = parseInt(zona.querySelector("#cm-zile").value, 10);
      const ven6 = sumaRo(zona.querySelector("#cm-ven6"));   // [lotul 13, 655] „30.000” = treizeci de mii
      const zile6 = parseInt(zona.querySelector("#cm-zile6").value, 10);
      const codSel = zona.querySelector("#cm-cod").value;
      const urg = parseInt(zona.querySelector("#cm-urgenta").value, 10);
      const cnpI = (zona.querySelector("#cm-cnp-ingrijit").value || "").trim();
      // [G10 Faza 1] validari preventive COLECTATE (tiparul erori_generare), plasate langa fiecare camp - fara fail-fast
      const eC = [];
      if (!inceput) eC.push(["cm-inceput", "Completează data de început a concediului."]);
      if (!sfarsit) eC.push(["cm-sfarsit", "Completează data de sfârșit a concediului."]);
      else if (inceput && sfarsit < inceput) eC.push(["cm-sfarsit", MESAJ_ORDINE_CM]);
      if (!zile || zile < 1) eC.push(["cm-zile", "Zilele lucrătoare CM trebuie să fie cel puțin 1."]);
      if (Number.isNaN(ven6)) eC.push(["cm-ven6", MESAJ_NUMAR_RO]);
      else if (!ven6 || ven6 <= 0) eC.push(["cm-ven6", "Completează veniturile brute pe 6 luni (baza de calcul)."]);
      const venitCod10 = sumaRo(zona.querySelector("#cm-venit"));
      if (codSel === "10" && Number.isNaN(venitCod10)) eC.push(["cm-venit", MESAJ_NUMAR_RO]);
      if (!zile6 || zile6 < 1) eC.push(["cm-zile6", "Completează zilele lucrătoare din cele 6 luni."]);
      if (codSel === "06" && (!urg || urg < 1 || urg > 177)) eC.push(["cm-urgenta", "La codul 06 completează codul de urgență (1–177, HG 423/2020)."]);
      if (["05", "51"].includes(codSel) && !(urg >= 1 && urg <= 36)) eC.push(["cm-urgenta", "La codurile 05 și 51 completează codul bolii infecto-contagioase (1–36) — D112 îl cere (D_12)."]);  // [lotul 11, C92]
      if (codSel === "10" && !(Number.isInteger(urg) && urg >= 1)) eC.push(["cm-urgenta", "La codul 10 completează numărul avizului medicului expert (un număr întreg) — D112 îl cere (D_13)."]);  // [lotul 11, C92]
      if (["09","91","92","17"].includes(codSel) && !/^\d{13}$/.test(cnpI)) eC.push(["cm-cnp-ingrijit", "La codurile de îngrijire copil (09/91/92) sau pacient oncologic (17) completează CNP-ul persoanei îngrijite (13 cifre) — D112 îl cere obligatoriu."]);
      if (codSel === "10" && !((zona.querySelector("#cm-venit").value || "").trim())) eC.push(["cm-venit", "La codul 10 completează venitul brut realizat în perioada CM."]);
      // [CM-episod] la continuare, seria+numarul certificatului INITIAL sunt obligatorii (episodul se leaga pe ele)
      if (daNu(zona.querySelector("#cm-continuare")) === true) {
        if (!(zona.querySelector("#cm-serie-ini").value || "").trim()) eC.push(["cm-serie-ini", "Completează seria certificatului inițial al episodului (de pe certificatul de continuare)."]);
        if (!(zona.querySelector("#cm-numar-ini").value || "").trim()) eC.push(["cm-numar-ini", "Completează numărul certificatului inițial al episodului."]);
      }
      // [17.5-Z1, AC424] perioada inversată stă numai lângă câmpul ei (o singură apariție); celelalte lipsuri intră și în caseta de lângă buton
      const cuAccident = CODURI_ACCIDENT.includes(codSel);
      if (cuAccident && (cereAlegerile(zona, ["#cm-aviz"]) || daNu(avizSel) === null)) { eroareCamp(zona, "cm-aviz", MESAJ_AVIZ); faraAlegere = true; }   // mesajul avizului peste cel general
      if (cuAccident && daNu(avizSel) === true && lipsuriAviz(zona)) faraAlegere = true;
      if (eC.length || faraAlegere) { eC.forEach(([camp, mesaj]) => eroareCamp(zona, camp, mesaj, { inRezumat: mesaj !== MESAJ_ORDINE_CM })); return; }

      const inc = new Date(inceput);
      const payload = {
        serie: zona.querySelector("#cm-serie").value,
        numar: zona.querySelector("#cm-numar").value,
        cod: zona.querySelector("#cm-cod").value,
        cod_urgenta: zona.querySelector("#cm-urgenta").value || null,
        cnp_ingrijit: (zona.querySelector("#cm-cnp-ingrijit").value || "").trim() || null,
        venit_realizat: Number.isNaN(venitCod10) ? null : venitCod10,
        data_acordare: zona.querySelector("#cm-acord").value || null,
        data_inceput: inceput,
        data_sfarsit: zona.querySelector("#cm-sfarsit").value || null,
        diagnostic: zona.querySelector("#cm-diag").value,
        spitalizare: daNu(zona.querySelector("#cm-spital")),
        program_national: daNu(zona.querySelector("#cm-program-national")),  // [D_9a] marcaj program national de sanatate
        zile_cm: zile,
        venituri_6_luni: ven6,
        zile_6_luni: zile6,
        este_continuare: daNu(zona.querySelector("#cm-continuare")),
        serie_initiala: (zona.querySelector("#cm-serie-ini").value || "").trim() || null,
        // [17.5-K57, AC790] dovada externă a stagiului (documentul numit); fără ea, serverul cere stagiul din evidența firmei
        drept_cm_dovedit: !!(zona.querySelector("#cm-stagiu").value || "").trim(),
        referinta_stagiu: (zona.querySelector("#cm-stagiu").value || "").trim() || null,
        numar_initial: (zona.querySelector("#cm-numar-ini").value || "").trim() || null,
        // [17.5-Z4, AC891] avizul accidentului (numai la 02/03/04)
        ...(cuAccident ? { aviz_accident: daNu(avizSel), aviz_numar: (zona.querySelector("#cm-aviz-nr").value || "").trim() || null,
          aviz_data: zona.querySelector("#cm-aviz-data").value || null, urgenta_accident: daNu(zona.querySelector("#cm-urgenta-acc")) } : {}),
        an: inc.getFullYear(),
        luna: inc.getMonth() + 1,
      };
      // [17.5-J, AC109] valorile propuse, neatinse: defalcarea lunară (plafonul lunar se aplică pe ea); orice câmp modificat sau șters = calea veche
      if (bazaPropusa && venPropus !== null && venDin(inpVen6) === venPropus && zileDin(inpZile6) === zilePropuse) payload.venituri_lunare = bazaPropusa.venituri_lunare;
      const btn = corp.querySelector("#cm-calc");
      // [C102.1] zilele peste cele lucrătoare ale intervalului: serverul nu salvează, întreabă (`cod` CONFIRMA_ZILE_PESTE_INTERVAL);
      // întrebarea stă lângă buton, iar „Salvează cu N zile” retrimite certificatul cu confirmarea
      const salveaza = async (corpCerere) => {
        btn.disabled = true; btn.textContent = "Se salveaz\u0103\u2026";
        try {
          // [17.5-Z4, AC612] cerere sincronă: rezultatul ori refuzul (cu motivul serverului) e pe ecran când apăsarea s-a încheiat
          const r = cerereSincrona("POST", `/tenants/${t.id}/salariati/${sal.id}/concedii`, corpCerere);
          if (r && r.cod === "CONFIRMA_ZILE_PESTE_INTERVAL") {
            btn.disabled = false; btn.textContent = "Calculeaz\u0103 \u0219i salveaz\u0103";
            confirmaCaseta(btn.parentElement || btn, esc(r.mesaj), () => salveaza({ ...corpCerere, confirma_zile_peste_interval: true }),
              { textOk: `Salvează cu ${cate(r.zile_cm, "zi", "zile")}`, textNu: "Corectez zilele" });
            return;
          }
          await dupaSalvareCertificat(r);
        } catch (e) {
          btn.disabled = false; btn.textContent = "Calculeaz\u0103 \u0219i salveaz\u0103";
          // [lotul 11, 440] refuzul serverului: fiecare eroare lângă câmpul ei, textul în zona rezultatului (și în caseta „NU s-a salvat.”)
          arataRefuzul(zona, e && e.mesaj ? e : { ...(e || {}), mesaj: "Nu s-a putut salva concediul." }, rez, { campuri: CAMPURI_CONCEDIU });
        }
      };
      const dupaSalvareCertificat = async (r) => {
        ciorna.sterge();
        const c = r.calcul || {};
        rez.innerHTML = panouRezultat(c, "Concediu salvat", null);
        // [418c / 410, DS cap.27] lista se reface ACUM, cu noul concediu, iar rezultatul calculului rămâne deasupra ei (înainte lista se
        // redesena după 1,4 s și îl ștergea); [lotul 13, 673] fereastra certificatului se închide, lista se redesenează cu rezultatul
        rezultatSalvat = rez.innerHTML;
        nav.inapoi();
        if (dupaSalvare) dupaSalvare();
      };
      await salveaza(payload);
    });
  }
}

// [17.5-A5, AC639] Calculatorul de concediu medical (F249), de sine stătător, din Salariați: aceeași rută ca înainte
// (`POST /tenants/{id}/calcul-cm`, `uc_tenants.calcul_cm_endpoint`), fără niciun certificat salvat și fără stat modificat. Arată lunile
// bazei (cu sursa fiecăreia: stat emis / recalculată), baza, media zilnică, procentul, zilele plătite (angajator / FNUASS) și indemnizația,
// plus proveniența bazei (`baza_temei`). O intrare incompletă se refuză lângă câmp, fără calcul.
export async function calculatorCM(corp, nav, t, salariati, an, luna) {
  const optSal = (salariati || []).map((s) => `<option value="${esc(String(s.id))}">${esc(s.nume || "salariat fără nume")}</option>`).join("");
  const optCod = optiuniCM(await coduriCM(t.id, null));
  const ziua1 = `${an}-${String(luna).padStart(2, "0")}-01`;
  corp.innerHTML = `
    <div class="rezumat-fix"><h2 class="pf-titlu">Calculator concediu medical ${semnAjutor("F249")}</h2>
    <p class="pf-intro">Calculează indemnizația unui certificat înainte să-l introduci: media pe ultimele 6 luni și procentul codului. Nu salvează nimic.</p></div>
    <div class="grila-campuri" id="ccm-form">
      <label class="camp"><span class="camp-eticheta">Salariatul<span class="oblig">*</span></span><select id="ccm-sal" class="camp-input">${ALEGE}${optSal}</select></label>
      <label class="camp"><span class="camp-eticheta">Cod indemnizație<span class="oblig">*</span></span><select id="ccm-cod" class="camp-input">${ALEGE}${optCod}</select></label>
      <label class="camp"><span class="camp-eticheta">Data certificatului<span class="oblig">*</span></span><input type="date" id="ccm-data" class="camp-input" value="${esc(ziua1)}"></label>
      <label class="camp"><span class="camp-eticheta">Zile lucrătoare de concediu<span class="oblig">*</span></span><input type="number" min="1" step="1" id="ccm-zile" class="camp-input"></label>
      <label class="camp"><span class="camp-eticheta">Zile ale episodului (dacă e continuare)</span><input type="number" min="1" step="1" id="ccm-episod" class="camp-input" placeholder="= zilele certificatului"></label>
    </div>
    <div class="bara-fixa"><p><button class="buton-primar" id="ccm-calculeaza" data-actiune="POST /tenants/{tenant_id}/calcul-cm">Calculează indemnizația</button></p>
    <div id="ccm-msg"></div></div>
    <div id="ccm-rezultat"></div>`;
  const v = (id) => corp.querySelector("#" + id).value.trim();
  corp.querySelector("#ccm-calculeaza").addEventListener("click", async () => {
    curataEroriCamp(corp);
    const zm = corp.querySelector("#ccm-msg");
    zm.innerHTML = "";
    const err = [];
    if (!v("ccm-sal")) err.push(["ccm-sal", "Alege salariatul."]);
    if (!v("ccm-cod")) err.push(["ccm-cod", "Alege codul de indemnizație de pe certificat."]);
    if (!v("ccm-data")) err.push(["ccm-data", "Scrie data certificatului."]);
    const zile = Number(v("ccm-zile"));
    if (!v("ccm-zile") || !Number.isInteger(zile) || zile < 1) err.push(["ccm-zile", "Scrie zilele lucrătoare de concediu (număr întreg, cel puțin 1)."]);
    const episod = v("ccm-episod") ? Number(v("ccm-episod")) : null;
    if (episod !== null && (!Number.isInteger(episod) || episod < zile)) err.push(["ccm-episod", "Zilele episodului sunt cel puțin zilele certificatului (număr întreg)."]);
    if (err.length) { err.forEach(([id, m]) => eroareCamp(corp, id, m)); corp.querySelector("#ccm-rezultat").innerHTML = ""; return; }
    const [a, l] = v("ccm-data").split("-").map(Number);
    let r;
    try {
      r = await api.post(`/tenants/${t.id}/calcul-cm`, { salariat_id: Number(v("ccm-sal")), an: a, luna: l, zile_lucratoare_cm: zile, cod: v("ccm-cod"),
        data_certificat: v("ccm-data"), zile_episod: episod || zile });
    } catch (e) { corp.querySelector("#ccm-rezultat").innerHTML = ""; arataRefuzul(corp, e, zm); return; }
    const lunaRo = (x) => dataRo(`${x.an}-${String(x.luna).padStart(2, "0")}-01`, "luna_an_numeric");
    corp.querySelector("#ccm-rezultat").innerHTML = `
      <h3 class="pf-subtitlu">Lunile bazei</h3>
      <table class="fd-tabel" id="ccm-luni"><thead><tr><th>Luna</th><th class="fd-td-num">Venit brut (lei)</th><th class="fd-td-num">Zile lucrate</th><th>Sursa</th></tr></thead>
        <tbody>${(r.luni_baza || []).map((x) => `<tr><td>${esc(lunaRo(x))}</td><td class="fd-td-num">${x.venit === null ? "—" : bani(x.venit)}</td><td class="fd-td-num">${esc(String(x.zile_lucrate))}</td><td>${esc(x.sursa)}</td></tr>`).join("")}</tbody></table>
      <table class="fd-tabel" id="ccm-calcul"><tbody>
        <tr><td>Baza (venitul pe ${cate(r.luni_in_baza, "lună", "luni")})</td><td class="fd-td-num"><b>${bani(r.venituri_baza)} lei</b></td></tr>
        <tr><td>Zile lucrate în baza de calcul</td><td class="fd-td-num"><b>${esc(String(r.zile_baza))}</b></td></tr>
        <tr><td>Media zilnică</td><td class="fd-td-num"><b>${bani(r.media_zilnica)} lei</b></td></tr>
        <tr><td>Procentul codului</td><td class="fd-td-num"><b>${pct(r.procent)}</b></td></tr>
        <tr><td>Zile plătite (din care angajator / FNUASS)</td><td class="fd-td-num"><b>${esc(String(r.zile_platite))}</b> (${esc(String(r.zile_ang))} / ${esc(String(r.zile_fnuass))})</td></tr>
        <tr><td>Indemnizația brută (angajator / FNUASS)</td><td class="fd-td-num"><b>${bani(r.brut)} lei</b> (${bani(r.brut_ang)} / ${bani(r.brut_fnuass)})</td></tr>
      </tbody></table>
      <div class="caseta-info" id="ccm-provenienta"><span class="ci-mesaj">Proveniența bazei: ${esc(r.baza_temei || "")}.</span></div>`;
  });
}
