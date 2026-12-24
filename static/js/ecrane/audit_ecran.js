// audit_ecran.js — [17.5-Z14, AC378] fereastra «Audit» a firmei.
// Exercițiul ales arată, în ordine: verdictul (auditul obligatoriu sau nu, cu temeiul), ultimele două bilanțuri cu cele trei criterii și pragurile citite
// din corpus (OMFP 1802/2014 pct. 563 alin. (2)), diferența până la prag pe fiecare criteriu și avertizarea de apropiere (criteriul spus pe ecran),
// regula aplicabilă, termenul situațiilor financiare cu raportul de audit (Legea 82/1991 art. 36), fișa auditorului și cererile lui cu termen și stare.
// «Exportă dosarul de audit (ZIP)» descarcă dintr-un clic balanța, registrul jurnal, cartea mare, registrul-inventar, extrasele și jurnalul modificărilor.
// Categoria entității (pct. 563 alin. (1), pct. 564) schimbă numai încadrarea afișată; nu se salvează.

import { api, esc, bani, baniRotund, cantitate, dataRo, arataMesaj, descarca, ALEGE } from "../api.js?v=3a4bdf5ed0";
import { tabelDSHtml } from "../ds_piese.js?v=fb29c24463";

const intreg = (v) => (v == null ? "necunoscut" : cantitate(v));
const lei = (v) => (v == null ? "necunoscut" : bani(v));

export function ecranAudit(corp, nav, t) {
  const S = { an: new Date().getFullYear() - 1, categorie: "", adaugare: false };
  const incarca = async () => {
    let r;
    try {
      r = await api.get(`/tenants/${t.id}/audit?exercitiu=${encodeURIComponent(S.an)}&categorie=${encodeURIComponent(S.categorie)}`);
    } catch (e) {
      corp.innerHTML = `<div id="au-mesaj"></div>`;
      arataMesaj(corp.querySelector("#au-mesaj"), (e && e.mesaj) || "Datele auditului nu s-au putut citi.", "eroare");
      return;
    }
    deseneaza(r);
  };

  const deseneaza = (r) => {
    const p = r.praguri;
    const crit = [["total_active", "Total active (lei)", lei], ["cifra_afaceri_neta", "Cifra de afaceri netă (lei)", lei],
                  ["nr_mediu_salariati", "Nr. mediu de salariați", intreg]];
    const bilanturi = tabelDSHtml({
      coloane: [{ titlu: "Exercițiul" }, ...crit.map(([, titlu]) => ({ titlu, tip: "num" })), { titlu: "Criterii depășite" }],
      randuri: [
        ...(p ? [{ celule: ["Prag (pct. 563 alin. (2))", ...crit.map(([c, , f]) => f(p[c])), "—"] }] : []),
        ...r.bilanturi.map((b) => ({ celule: [String(b.an), ...crit.map(([c, , f]) => (b.lipsa ? "lipsă" : f(b[c]))),
          b.lipsa ? "datele lipsesc" : b.criterii_depasite == null ? "necunoscut" : `${b.criterii_depasite} din 3`] })),
      ],
      subsol: "Ultimele două bilanțuri: exercițiul ales și cel precedent",
    });
    const diferente = r.diferente.length ? tabelDSHtml({
      coloane: [{ titlu: "Criteriul" }, { titlu: "Valoare", tip: "num" }, { titlu: "Prag", tip: "num" }, { titlu: "Diferența până la prag", tip: "num" }],
      randuri: r.diferente.map((d) => {
        const f = d.criteriu === "nr_mediu_salariati" ? intreg : lei;
        return { celule: [d.eticheta, f(d.valoare), f(d.prag), `${f(d.diferenta)} ${d.depasit ? "peste prag" : "sub prag"}`] };
      }),
      subsol: `Exercițiul ${r.exercitiu}`,
    }) : "";
    const apropiere = r.apropiere.length
      ? `<div class="caseta-atentie" id="au-apropiere" role="status"><div class="ca-mesaj">Aproape de prag (criteriul aplicației: un criteriu nedepășit care a ajuns la cel puțin ${r.pct_apropiere}% din prag): ${
        r.apropiere.map((a) => `${esc(a.eticheta)} — mai sunt ${esc(a.criteriu === "nr_mediu_salariati" ? intreg(a.ramas) : lei(a.ramas))} până la prag`).join("; ")}.</div></div>` : "";
    const fisa = r.fisa || {};
    const cereri = tabelDSHtml({
      coloane: [{ titlu: "Obiectul cererii" }, { titlu: "Termen", tip: "data" }, { titlu: "Stare" }],
      randuri: r.cereri.map((c) => ({ atribute: { "data-cerere": c.id }, celule: [c.obiect, dataRo(c.termen), { text: c.stare,
        html: `<select class="camp-input au-stare" data-cerere="${esc(c.id)}" aria-label="Starea cererii ${esc(c.obiect)}" data-actiune="POST /tenants/{tenant_id}/audit/cereri/{cerere_id}/stare">${ALEGE}${
          r.stari.map((s) => `<option value="${esc(s)}"${s === c.stare ? " selected" : ""}>${esc(s)}</option>`).join("")}</select>` }] })),
      subsol: r.cereri.length ? `Cererile auditorului pentru exercițiul ${r.exercitiu}` : "Nicio cerere a auditorului pentru acest exercițiu.",
    });
    corp.innerHTML = `
      <div class="dec-perioada-rand">
        <label class="camp camp-mic"><span class="camp-eticheta">Exercițiul</span>
          <input id="au-exercitiu" class="camp-input" type="number" min="2000" max="${new Date().getFullYear()}" value="${esc(r.exercitiu)}"></label>
        <label class="camp"><span class="camp-eticheta">Categoria entității</span>
          <select id="au-categorie" class="camp-input"><option value=""${r.categorie ? "" : " selected"}>Entitate mică sau microentitate — după criteriile de mărime</option>${r.categorii.filter((c) => c.cod).map((c) => `<option value="${esc(c.cod)}"${c.cod === r.categorie ? " selected" : ""}>${esc(c.eticheta)}</option>`).join("")}</select></label>
      </div>
      <p class="ecran-nota" id="au-verdict" role="status">${esc(r.verdict)}</p>
      <p class="ecran-nota" id="au-motiv">${esc(r.motiv)}</p>
      <h3 class="pf-subtitlu">Încadrarea pe ultimele două bilanțuri</h3>
      ${bilanturi}
      ${diferente}
      ${apropiere}
      ${r.regula ? `<p class="ecran-nota" id="au-regula">${esc(r.regula)}</p>` : ""}
      <p class="ecran-nota" id="au-termen">Termenul situațiilor financiare cu raportul de audit: <b>${esc(dataRo(r.termen_situatii))}</b></p>
      ${r.termen_mutat ? `<p class="ecran-nota">Ziua de 31 mai cade într-o zi nelucrătoare: ultima zi de depunere este prima zi lucrătoare următoare (Legea 82/1991 art. 36 alin. (1) și (1^1); sărbătorile legale din Codul muncii art. 139).</p>` : ""}
      <h3 class="pf-subtitlu">Fișa auditorului</h3>
      ${r.activ ? "" : `<div class="caseta-info" role="note"><div class="ci-mesaj">${esc(r.neactiv)}</div></div>`}
      <div class="dec-perioada-rand">
        <label class="camp"><span class="camp-eticheta">Numele auditorului ori al firmei de audit</span><input id="au-auditor" class="camp-input" type="text" autocomplete="off" value="${esc(fisa.auditor || "")}"${r.activ ? "" : " disabled"}></label>
        <label class="camp camp-mic"><span class="camp-eticheta">Nr. în Registrul public ASPAAS</span><input id="au-aspaas" class="camp-input" type="text" autocomplete="off" value="${esc(fisa.nr_aspaas || "")}"${r.activ ? "" : " disabled"}></label>
        <label class="camp"><span class="camp-eticheta">Contractul de audit (număr și dată)</span><input id="au-contract" class="camp-input" type="text" autocomplete="off" value="${esc(fisa.contract || "")}"${r.activ ? "" : " disabled"}></label>
      </div>
      <p><button type="button" class="buton-secundar" id="au-salveaza-fisa" data-actiune="PUT /tenants/{tenant_id}/audit/fise/{exercitiu}"${r.activ ? "" : " disabled"}>Salvează fișa auditorului</button></p>
      <div id="au-mesaj-fisa"></div>
      <h3 class="pf-subtitlu">Cererile auditorului</h3>
      ${cereri}
      <p><button type="button" class="buton-secundar" id="au-adauga-cerere" data-actiune="POST /tenants/{tenant_id}/audit/cereri"${r.activ && r.fisa ? "" : ` disabled title="Salvează întâi fișa auditorului: cererile se țin pe fișă."`}>Adaugă cerere</button></p>
      ${r.activ && !r.fisa ? `<p class="ecran-nota">Salvează întâi fișa auditorului: cererile se țin pe fișa exercițiului.</p>` : ""}
      <div id="au-cerere-noua"></div>
      <div id="au-mesaj-cerere"></div>
      <p><button type="button" class="buton-primar" id="au-export" data-actiune-principala data-fara-actiune="descarcă dosarul de audit; citește, nu scrie">Exportă dosarul de audit (ZIP)</button></p>
      <div id="au-mesaj-export"></div>`;

    const $ = (s) => corp.querySelector(s);
    $("#au-exercitiu").addEventListener("change", (e) => {
      const an = parseInt(e.target.value, 10);
      if (an && an !== S.an && an >= 2000 && an <= new Date().getFullYear()) { S.an = an; S.adaugare = false; incarca(); }
    });
    $("#au-categorie").addEventListener("change", (e) => { S.categorie = e.target.value; incarca(); });
    // o salvare în curs ține butoanele care scriu inactive până la redesenare: un al doilea clic nu lucrează pe fereastra veche
    const ocupat = () => corp.querySelectorAll("#au-salveaza-fisa, #au-adauga-cerere, #au-salveaza-cerere").forEach((b) => { b.disabled = true; });
    const liber = () => corp.querySelectorAll("#au-salveaza-fisa, #au-salveaza-cerere").forEach((b) => { b.disabled = !r.activ; });
    corp.querySelector("#au-salveaza-fisa").addEventListener("click", async () => {
      ocupat();
      try {
        await api.put(`/tenants/${t.id}/audit/fise/${S.an}`, { auditor: $("#au-auditor").value, nr_aspaas: $("#au-aspaas").value, contract: $("#au-contract").value },
          { pastreazaLaPlecare: true });   // [17.5-Z15, C476] salvarea nu se pierde dacă omul închide imediat fereastra
        await incarca();
        arataMesaj(corp.querySelector("#au-mesaj-fisa"), `Fișa auditorului pentru exercițiul ${S.an} este salvată.`, "succes");
      } catch (e) { liber(); arataMesaj($("#au-mesaj-fisa"), (e && e.mesaj) || "Fișa nu s-a salvat.", "eroare"); }
    });
    const formular = () => {
      $("#au-cerere-noua").innerHTML = S.adaugare ? `<div class="dec-perioada-rand">
          <label class="camp"><span class="camp-eticheta">Obiectul cererii</span><input id="au-obiect" class="camp-input" type="text" autocomplete="off"></label>
          <label class="camp camp-mic"><span class="camp-eticheta">Termenul cererii</span><input id="au-termen-cerere" class="camp-input" type="date"></label>
        </div>
        <p><button type="button" class="buton-secundar" id="au-salveaza-cerere" data-actiune="POST /tenants/{tenant_id}/audit/cereri">Salvează cererea</button></p>` : "";
      if (S.adaugare) corp.querySelector("#au-salveaza-cerere").addEventListener("click", async () => {
        ocupat();
        try {
          await api.post(`/tenants/${t.id}/audit/cereri`, { exercitiu: S.an, obiect: $("#au-obiect").value, termen: $("#au-termen-cerere").value },
            { pastreazaLaPlecare: true });   // [17.5-Z15, C476] cererea nu se pierde dacă omul închide imediat fereastra
          S.adaugare = false;
          await incarca();
          arataMesaj(corp.querySelector("#au-mesaj-cerere"), "Cererea este adăugată, în starea «de trimis».", "succes");
        } catch (e) { liber(); arataMesaj($("#au-mesaj-cerere"), (e && e.mesaj) || "Cererea nu s-a salvat.", "eroare"); }
      });
    };
    $("#au-adauga-cerere").addEventListener("click", () => { S.adaugare = true; formular(); });
    formular();
    corp.querySelectorAll(".au-stare").forEach((sel) => sel.addEventListener("change", async () => {
      try {
        await api.post(`/tenants/${t.id}/audit/cereri/${encodeURIComponent(sel.dataset.cerere)}/stare`, { stare: sel.value }, { pastreazaLaPlecare: true });
      } catch (e) { arataMesaj($("#au-mesaj-cerere"), (e && e.mesaj) || "Starea cererii nu s-a schimbat.", "eroare"); }
    }));
    $("#au-export").addEventListener("click", async () => {
      try {
        await descarca(`/tenants/${t.id}/audit/dosar?exercitiu=${encodeURIComponent(S.an)}`, `dosar_audit_${S.an}.zip`);
      } catch (e) { arataMesaj($("#au-mesaj-export"), (e && e.mesaj) || "Dosarul nu s-a putut exporta.", "eroare"); }
    });
  };
  incarca();
}
