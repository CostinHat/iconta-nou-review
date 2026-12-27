// activitate_cabinet.js — Ecran D: Activitate cabinet (centralizator + jurnal).
// Centralizator: cifre-cheie pe perioada (create/aprobate/respinse/depuse/in asteptare).
// Jurnal: [AC457] jurnalul unic al acțiunilor (`jurnal_actiuni.js`, sursa `/jurnal-actiuni`), cu filtrele și exportul lui.
// Regula design: fer-larg, antet fix, doar tabelul scrolleaza (un singur scrollbar).

import { api, ultimaCerere, dataIso } from "../api.js?v=4380f82fc7";
import { randeazaJurnalActiuni } from "./jurnal_actiuni.js?v=8a2920ada1";   // [AC457] jurnalul cronologic = jurnalul unic al acțiunilor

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
      <div class="ac-carduri" aria-live="polite"></div>
      <div id="ac-jurnal"></div>
    `;
    const jurnal = corp.querySelector("#ac-jurnal");
    randeazaJurnalActiuni(jurnal, nav, { nivel: "cabinet", de, pana, laNumarare(total, clase, dataDe, dataPana) {
      if (!actuala()) return;
      corp.querySelectorAll(".ac-per").forEach((b) => {
        const [inceput, sfarsit] = interval(b.dataset.per);
        b.classList.toggle("ac-per-on", inceput === dataDe && sfarsit === dataPana);
      });
      const zona = corp.querySelector(".ac-carduri");
      zona.innerHTML = card(total, "evenimente în selecție") + card(clase.D || 0, "operațiuni asupra datelor")
        + card(clase.A || 0, "acces și exporturi");
    } });

    corp.querySelectorAll(".ac-per").forEach((b) =>
      b.addEventListener("click", () => { perioada = b.dataset.per; reincarca(); }));
  }

  await reincarca();
}
