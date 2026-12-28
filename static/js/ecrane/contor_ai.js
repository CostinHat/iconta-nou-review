// contor_ai.js — [17.5-Z25, AC1031; Costin, 27.12.2026] contorul «Documente citite de AI». Pe pagina cabinetului apare un singur contor, cu totalul
// lunii în curs; fereastra lui arată calculul pe fiecare firmă. Cifrele vin din aceeași funcție ca factura (`facturare_cabinete.contor`).
import { api, esc, bani, cate } from "../api.js?v=4380f82fc7";

export const TITLU_CONTOR = "Documente citite de AI";

export function sintezaContor(d) {
  return `<b class="tip-figura">${d.documente}</b> luna aceasta · ${d.gratuit ? "gratuit" : `de plată ${bani(d.lei)} lei`}`;
}

export async function actualizeazaContorAI(grila) {
  const loc = grila.querySelector('[data-cheie="contor_ai"]');
  if (!loc) return;
  try { loc.innerHTML = sintezaContor(await api.get("/cabinet/contor-ai")); }
  catch { loc.textContent = "Contorul nu s-a putut citi."; }
}

export function ecranContorAI(corp) {
  const azi = new Date();
  const luna = azi.getFullYear() + "-" + String(azi.getMonth() + 1).padStart(2, "0");
  corp.innerHTML = `<div class="rezumat-fix"><h2 class="pf-titlu">${TITLU_CONTOR}</h2><p class="pf-intro" id="ca-total" role="status"></p></div>
    <label class="camp" style="max-width:220px"><span class="camp-eticheta">Luna</span><input class="camp-input" id="ca-luna" type="month" value="${luna}" max="${luna}" data-actiune-camp="GET /cabinet/contor-ai"></label>
    <div id="ca-lista"></div>`;
  const camp = corp.querySelector("#ca-luna"), total = corp.querySelector("#ca-total"), lista = corp.querySelector("#ca-lista");
  let rand = 0;
  async function citeste() {
    const al_meu = ++rand;
    total.textContent = lista.textContent = "";
    if (!camp.value) return;
    const [an, l] = camp.value.split("-").map(Number);
    let d;
    try { d = await api.get(`/cabinet/contor-ai?an=${an}&luna=${l}`); }
    catch { if (al_meu === rand) total.textContent = "Contorul nu s-a putut citi. Încearcă din nou."; return; }
    if (al_meu !== rand) return;
    total.innerHTML = `${cate(d.documente, "document", "documente")} · ${d.gratuit ? "gratuit în această lună" : `de plată <b>${bani(d.lei)} lei</b>`}.
      Sunt incluse ${d.incluse_pe_firma} pe firmă, în fiecare lună. Fiecare document în plus costă ${bani(d.pret)} lei.`;
    if (!d.firme.length) { lista.innerHTML = `<p class="stare-goala--inline">Nicio firmă în cabinet.</p>`; return; }
    lista.innerHTML = `<table class="fd-tabel"><thead><tr><th>Firma</th><th class="fd-td-num">Documente</th><th class="fd-td-num">Peste</th><th class="fd-td-num">Lei</th></tr></thead><tbody>${d.firme.map((f) =>
      `<tr><td>${esc(f.nume)}</td><td class="fd-td-num">${f.documente}</td><td class="fd-td-num">${f.peste}</td><td class="fd-td-num">${bani(f.lei)}</td></tr>`).join("")}</tbody></table>`;
  }
  camp.addEventListener("change", citeste);
  citeste();
}
