import { api } from "../api.js?v=3a4bdf5ed0";

export function completarePartener(corp, tenantId, rol, cuiId, sursaId, campuri, dupa) {
  const sursePartener = new Map();
  for (const [, id] of campuri) {
    const el = corp.querySelector("#" + id);
    el?.addEventListener("input", () => sursePartener.delete(el));
  }
  let generatiePartener = 0;
  return async function completeazaPartener(scris) {
    const generatie = ++generatiePartener;
    const cui = scris.trim();
    const sursa = corp.querySelector(sursaId);
    sursa.textContent = "";
    for (const [el, val] of sursePartener) {
      if (el.value === val) { el.value = ""; el.dispatchEvent(new Event("change", { bubbles: true })); }
    }
    sursePartener.clear();
    if (!cui) return;
    let fisa;
    try {
      fisa = await api.get(`/tenants/${tenantId}/partener-din-evidenta?rol=${rol}&cui=${encodeURIComponent(cui)}`);
    } catch { return; }
    if (!fisa?.surse || generatie !== generatiePartener || corp.querySelector(cuiId).value.trim() !== cui) return;
    const folosite = [];
    for (const [camp, id, eticheta] of campuri) {
      const el = corp.querySelector("#" + id), val = fisa[camp];
      if (!el || !val) continue;
      if (!el.value.trim()) {
        el.value = val;
        el.dispatchEvent(new Event("change", { bubbles: true }));
        sursePartener.set(el, el.value);
        folosite.push(eticheta + " din " + fisa.surse[camp]);
      } else if (el.value.trim() !== val) {
        folosite.push(eticheta + " păstrată. În " + fisa.surse[camp] + ": " + val);
      }
    }
    sursa.textContent = folosite.join(" · ");
    dupa?.();
  };
}
