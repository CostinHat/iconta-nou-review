// abonament_ecran.js — [17.5-Z25, AC1031] Setări cont › Abonament, numai pentru șeful de cabinet: ce urmează să plătească, datele de facturare,
// contul pentru plată și facturile lui. Sumele vin de la server, din aceleași funcții ca factura.
import { api, esc, bani, dataRo, cate, arataMesaj, arataRefuzul, descarca, refuzPeRand, numarCuSerie } from "../api.js?v=4380f82fc7";
import { tabelDS } from "../ds_piese.js?v=1e8710c64e";

export const lunaText = (iso) => dataRo(iso, "luna_an");

export function randuriFactura(randuri) {
  return randuri.map((r) => {
    const ce = r.fel === "documente peste limită" ? `${cate(r.cantitate, "document", "documente")} peste limită, ${lunaText(r.luna)}`
      : `${r.fel === "abonament" ? "Abonament" : "Firme adăugate în anul plătit"}, ${lunaText(r.luna)}: ${cate(r.cantitate, "firmă", "firme")}`;
    return `<li>${esc(ce)} = <b>${bani(r.suma)} lei</b></li>`;
  }).join("");
}

const CAMPURI = [["denumire", "Denumire"], ["cui", "CUI"], ["adresa", "Adresă"], ["oras", "Localitate"], ["judet", "Județ"], ["email_facturi", "A doua adresă de email pentru facturi (opțional)"]];

export async function ecranAbonament(corp) {
  corp.innerHTML = `<p class="ecran-nota">Se încarcă...</p>`;
  let d;
  try { d = await api.get("/cabinet/abonament"); }
  catch { corp.innerHTML = `<p class="ecran-nota">Abonamentul nu s-a putut citi. Încearcă din nou.</p>`; return; }
  const u = d.urmatoarea;
  const urmatoarea = !d.se_factureaza ? "Cabinetul este de test și nu se facturează."
    : u.randuri.length ? `<ul>${randuriFactura(u.randuri)}</ul><p class="pf-intro">Total estimat: <b>${bani(u.total)} lei</b>. Suma se stabilește pe 1 ${lunaText(u.luna)}, după firmele active atunci.</p>`
    : `Total estimat: ${bani(u.total)} lei. Nu ai nimic de plată.`;
  const gratuit = d.gratuit ? `<p class="pf-intro">Ai gratuitate ${d.gratuit.pana_la ? `până la ${dataRo(d.gratuit.pana_la)}` : "fără termen"}.</p>` : "";
  corp.innerHTML = `
    <h2 class="pf-titlu">Abonament</h2><div class="ab-panouri" data-actiune="GET /cabinet/abonament">
    <div class="panou"><h3 class="pf-subtitlu">Factura din 1 ${lunaText(u.luna)}</h3>${gratuit}<div id="ab-urm"><p>Firme active pentru estimare: ${esc(String(u.firme))}. Documente folosite în ${lunaText(d.consum.luna)}: ${esc(String(d.consum.documente))}.</p>${urmatoarea}</div></div>
    <div class="panou"><h3 class="pf-subtitlu">Acordul de prelucrare a datelor</h3><p class="pf-intro" id="ab-dpa">Exemplarul acceptat în aplicație (PDF, cu versiunea, data, persoana și amprenta).</p>
      <button class="buton-secundar" id="ab-dpa-pdf" data-actiune="GET /cabinet/dpa/pdf">Descarcă acordul (PDF)</button></div>
    <div class="panou"><h3 class="pf-subtitlu">Datele de facturare</h3>
      <p class="pf-intro" id="ab-conf">${d.confirmate_la ? `Confirmate pe ${dataRo(d.confirmate_la)}.` : "Verifică datele și confirmă-le. Factura se emite pe ele."}</p>
      ${CAMPURI.map(([k, et]) => `<label class="camp"><span class="camp-eticheta">${et}</span><input class="camp-input" id="ab-${k}" type="${k === "email_facturi" ? "email" : "text"}" value="${esc(d.date[k])}"></label>`).join("")}
      <p class="pf-intro">Factura pleacă pe email la ${esc(d.email_sef || "adresa șefului de cabinet")}.</p>
      <div class="fa-actiuni"><button type="button" class="buton-secundar" id="ab-anaf" data-actiune="GET /cabinet/abonament/anaf">Completează din ANAF</button>
      <button type="button" class="buton-primar" id="ab-salveaza" data-actiune="POST /cabinet/abonament/date">Confirm datele</button></div>
      <div id="ab-msg"></div></div>
    <div class="panou"><h3 class="pf-subtitlu">Plata prin transfer bancar</h3>
      ${d.plata ? `<p>Beneficiar: <b>${esc(d.plata.beneficiar)}</b><br>IBAN: <b>${esc(d.plata.iban)}</b>${d.plata.banca ? `, ${esc(d.plata.banca)}` : ""}</p>` : `<p class="pf-intro">Contul pentru plată apare pe factură.</p>`}
      <p>Scrie la detaliile plății codul <b>${esc(d.cod_plata)}</b>, ca să recunoaștem plata.</p></div>
    <div class="panou"><h3 class="pf-subtitlu">Facturi</h3><div id="ab-facturi" data-actiune="GET /cabinet/abonament/facturi/{fid}/pdf"></div></div></div>`;
  const msg = corp.querySelector("#ab-msg"), camp = (k) => corp.querySelector("#ab-" + k);
  const harta = Object.fromEntries(CAMPURI.map(([k]) => [k, "ab-" + k]));
  corp.querySelector("#ab-anaf").addEventListener("click", async () => {
    arataMesaj(msg, "Se citește din ANAF...", "info");
    try {
      const r = await api.get("/cabinet/abonament/anaf?cui=" + encodeURIComponent(camp("cui").value.trim()));
      for (const k of ["denumire", "adresa", "oras", "judet"]) if (r[k]) camp(k).value = r[k];
      arataMesaj(msg, "Datele din ANAF sunt completate. Verifică-le, apoi confirmă.", "ok");
    } catch (e) { msg.textContent = ""; arataRefuzul(corp, e, msg, { campuri: harta }); }
  });
  corp.querySelector("#ab-salveaza").addEventListener("click", async () => {
    arataMesaj(msg, "Se salvează...", "info");
    try {
      await api.post("/cabinet/abonament/date", Object.fromEntries(CAMPURI.map(([k]) => [k, camp(k).value.trim()])));
      corp.querySelector("#ab-conf").textContent = `Confirmate pe ${dataRo(new Date())}.`;
      arataMesaj(msg, "Datele de facturare sunt confirmate.", "ok");
    } catch (e) { msg.textContent = ""; arataRefuzul(corp, e, msg, { campuri: harta }); }
  });
  tabelDS(corp.querySelector("#ab-facturi"), {
    coloane: [{ cheie: "nr", titlu: "Factură" }, { cheie: "total", titlu: "Total (lei)", tip: "num" }, { cheie: "scadenta", titlu: "Scadența" }, { cheie: "stare", titlu: "Stare", tip: "stare" }, { cheie: "a", titlu: "", tip: "actiuni" }],
    gol: "Nu ai încă nicio factură.",
    randuri: d.facturi.map((f) => ({ celule: { nr: numarCuSerie(f.serie, f.numar), total: bani(f.total), scadenta: dataRo(f.scadenta) }, stare: { text: f.stare, ton: f.ton },
      actiuni: [{ eticheta: "PDF", faraActiune: "descărcare", laClic: (e) => descarca(`/cabinet/abonament/facturi/${f.id}/pdf`, `factura_iconta_${f.id}.pdf`).catch((x) => refuzPeRand(e.target, (x && x.mesaj) || "PDF-ul nu s-a putut descărca.")) }] })),
  });
  // [17.5-Z28, P8, AC1057] exemplarul acceptat al acordului de prelucrare
  corp.querySelector("#ab-dpa-pdf").addEventListener("click", (e) => descarca("/cabinet/dpa/pdf", "acord_prelucrare.pdf")
    .catch((x) => refuzPeRand(e.target, (x && x.mesaj) || "Acordul nu s-a putut descărca.")));
}
