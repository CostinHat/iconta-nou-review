// activitate_cabinet.js — Ecran D: Activitate cabinet (centralizator + jurnal).
// Centralizator: cifre-cheie pe perioada (create/aprobate/respinse/depuse/in asteptare).
// Jurnal: [AC457] jurnalul unic al acțiunilor (`jurnal_actiuni.js`, sursa `/jurnal-actiuni`), cu filtrele și exportul lui.
// Regula design: fer-larg, antet fix, doar tabelul scrolleaza (un singur scrollbar).

import { api, ultimaCerere, dataIso } from "../api.js?v=c840d2e2af";
import { randeazaJurnalActiuni } from "./jurnal_actiuni.js?v=751930ad7f";   // [AC457] jurnalul cronologic = jurnalul unic al acțiunilor

// perioade selectabile -> [de, pana] ISO (sau null pentru tot)
function interval(cheie) {
  const azi = new Date();
  const iso = (d) => dataIso(d);
  if (cheie === "azi") return [iso(azi), iso(azi)];
  if (cheie === "luna") {
    const p = new Date(azi.getFullYear(), azi.getMonth(), 1);
    return [iso(p), iso(azi)];
  }
  if (cheie === "an") {
    const p = new Date(azi.getFullYear(), 0, 1);
    return [iso(p), iso(azi)];
  }
  return [null, null]; // tot
}

export async function randeazaActivitateCabinet(corp, nav) {
  // lateste fereastra (tabel) — regula design
  const f = corp.closest(".fereastra");
  if (f) f.classList.add("fer-larg");

  let perioada = "luna";
  const cerereNoua = ultimaCerere();   // [C103] perioada schimbată în șir: numai răspunsul ultimei perioade alese ajunge pe ecran

  async function reincarca() {
    const actuala = cerereNoua();
    const [de, pana] = interval(perioada);
    const qs = [];
    if (de) qs.push("de=" + de);
    if (pana) qs.push("pana=" + pana);
    const sfx = qs.length ? "?" + qs.join("&") : "";

    corp.innerHTML = `<p class="ecran-nota">Se încarcă activitatea…</p>`;
    let cen = { totaluri: {}, pe_asistent: [] };
    try {
      cen = await api.get("/asistenti/echipa/centralizator" + sfx);
      if (!actuala()) return;
    } catch {
      if (!actuala()) return;
      corp.innerHTML = `<p class="ecran-nota">Nu s-a putut încărca activitatea.</p>`;
      return;
    }

    const t = cen.totaluri || {};

    const selBtn = (k, et) =>
      `<button class="ac-per ${perioada === k ? "ac-per-on" : ""}" data-per="${k}">${et}</button>`;

    const card = (cifra, descr, cls) =>
      `<div class="ac-card">
         <div class="ac-cifra ${cls || ""}">${cifra}</div>
         <div class="ac-descr">${descr}</div>
       </div>`;

    // [AC457] jurnalul cronologic al echipei = jurnalul unic al acțiunilor (`/jurnal-actiuni`, aceeași sursă ca «Jurnalul acțiunilor», ca
    // vederile pe firmă și document și ca Panou Admin): fiecare acțiune o singură dată, cu codul operatorului, filtrele și exportul PDF.
    // Centralizatorul (cifrele perioadei) rămâne deasupra.
    corp.innerHTML = `
      <div class="ac-perbar">
        ${selBtn("azi", "Azi")}${selBtn("luna", "Luna")}${selBtn("an", "Anul")}${selBtn("tot", "Tot")}
      </div>
      <div class="ac-carduri">
        ${card(t.create || 0, "create")}
        ${card(t.aprobate || 0, "aprobate")}
        ${card(t.respinse || 0, "respinse", t.respinse ? "ac-rosu" : "")}
        ${card(t.depuse || 0, "depuse")}
        ${card(t.in_asteptare || 0, "în așteptare")}
      </div>
      <div id="ac-jurnal"></div>
    `;
    randeazaJurnalActiuni(corp.querySelector("#ac-jurnal"), nav, { nivel: "cabinet" });

    corp.querySelectorAll(".ac-per").forEach((b) =>
      b.addEventListener("click", () => { perioada = b.dataset.per; reincarca(); }));
  }

  await reincarca();
}
