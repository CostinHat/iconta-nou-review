// spv_stare.js — [lotul 6: 273a, 275c, 289b] Starea SPV a FIRMEI, spusă la fel peste tot (fereastra firmei, facturile primite, factura
// emisă): conexiunea cabinetului, ultima citire a CUI-ului firmei și răspunsul ANAF (`GET /tenants/{id}/spv/stare`,
// `spv_conector.stare_firma`). Când lipsește ceva ce se repară în Setări cont → Conectare SPV, mesajul are butonul spre acolo
// (`ecran_destinatie.butonSpreEcran`). O singură sursă a textului — nu câte o frază pe ecran.
import { api, arataMesaj, cate, dataRo } from "../api.js?v=eba84d58c0";
import { cardRezumat } from "../ds_piese.js?v=f5e2a31cdf";   // [15.1, 687.1-SPV]
import { butonSpreEcran } from "./ecran_destinatie.js?v=a4d4a558c3";

const _ora = (iso) => { const d = new Date(iso); return `${dataRo(iso)}, ${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`; };

/** {text, tip, spreConectare}: ce se spune despre SPV pentru firmă.
 * [lotul 13, deficiența 661, comanda 13.1: „La F7 (CUI inventat) scrie «SPV: conectat»; conexiunea e a cabinetului, iar certificatul nu
 * acoperă acest CUI. Trebuie spus dacă certificatul acoperă CUI-ul firmei (clasa 289).”] „Conectat” e starea CABINETULUI; despre firmă se
 * spune dacă certificatul are drept pe CUI-ul ei — `st.acoperire`, clasificat de server (`spv_conector.acoperire_cui`, din ultima citire
 * a CUI-ului cu tokenul activ). Niciun text de mai jos nu mai spune „SPV: conectat” despre o firmă al cărei CUI nu e confirmat. */
function valabilitateCertificat(st) {
  if (!st?.conectat) return "";
  return st.certificat_expira ? "Certificatul este valabil până la " + dataRo(st.certificat_expira) + "."
    : "Data expirării certificatului nu este disponibilă.";
}
export function textStareSpv(st) {
  const rez = stareDreptSpv(st);
  const expirare = valabilitateCertificat(st);
  if (expirare) rez.text += " " + expirare;
  return rez;
}

function stareDreptSpv(st) {
  const ac = (st && st.acoperire) || (st && st.conectat ? "neverificat" : "neconectat");
  const cui = st && st.cui ? ` (${st.cui})` : "";
  if (ac === "neconectat") {
    return { tip: "avert", spreConectare: true,
      text: "SPV: cabinetul nu e conectat. Facturile nu pleacă în SPV, iar cele de la furnizori nu vin automat." };
  }
  if (ac === "neacoperit") {
    // [17.10.2026, decizia Costin pct.2] conexiunea cabinetului fără drept pe CUI-ul firmei NU e „conectat” pentru firmă: textul vine de
    // la server (`spv_conector.MESAJ_FARA_DREPT`), același cu refuzul de la „Trimite în SPV”
    return { tip: "avert", spreConectare: true, text: "SPV: fără drept pentru această firmă. " + (st.mesaj || `ANAF: „${st.eroare || "fără drept"}”.`) };
  }
  if (ac === "neverificat") {
    return { tip: "avert", spreConectare: false,
      text: `SPV: încă nu se știe dacă certificatul cabinetului are drept pe CUI-ul acestei firme${cui} — CUI-ul n-a fost verificat în SPV. Citirea automată îl verifică de două ori pe oră (la :17 și :47).` };
  }
  if (ac === "neconfirmat") {
    // [598, lotul 12] numai răspunsul ANAF se citează; motivul aplicației (ANAF n-a răspuns, accesul expirat) se spune ca atare
    return { tip: "avert", spreConectare: false, text: `SPV: dreptul certificatului cabinetului pe CUI-ul acestei firme${cui} nu e confirmat — `
      + (st.eroare_de_la_anaf === false ? `ultima verificare (${_ora(st.verificat_la)}) nu s-a încheiat. ${st.eroare || ""}`.trim()
        : `ultima verificare (${_ora(st.verificat_la)}) a primit de la ANAF: „${st.eroare || "fără răspuns"}”.`) };
  }
  // [17.5-Q8, FINAL.8 / F176, 289] fereastra firmei numește și emitentul certificatului (claim-ul `issuer` al tokenului ANAF, `spv_conector.stare_conexiune`)
  const emitent = st.emitent_certificat ? `, emis de ${st.emitent_certificat},` : "";
  return { tip: "ok", spreConectare: false,
    text: `SPV: certificatul cabinetului${emitent} are drept pe CUI-ul acestei firme${cui} · verificat ultima dată ${_ora(st.verificat_la)}${st.mesaje != null ? ` · ${cate(st.mesaje, "factură primită", "facturi primite")} la ultima citire` : ""}.` };
}

/** Citește starea și o scrie în `zona` (mesajul + butonul spre Conectare SPV, când e cazul); întoarce starea (sau null). */
export async function randeazaStareSpv(zona, nav, tenantId) {
  if (!zona) return null;
  zona.dataset.stareEcran = "1";   // linie de stare, nu rezultatul unui buton: nu se aduce în vedere (`api.aduInVedere`, DS cap.6)
  let st = null;
  try { st = await api.get(`/tenants/${tenantId}/spv/stare`); } catch (e) {
    zona.innerHTML = '<div class="spv-stare-text"></div>';
    arataMesaj(zona.querySelector(".spv-stare-text"), `Starea SPV a firmei nu s-a putut citi (${e.mesaj || "eroare"}).`, "avert");
    return null;
  }
  const t = stareDreptSpv(st);
  // [15.1, 687.1-SPV] starea SPV e un card-rezumat de un rând („SPV: fără drept pentru această firmă” + „Deschide Conectare SPV”); explicația și ce e de făcut,
  // pliate sub „▾ detalii”
  // [17.5-Q4, 866] prima propoziție (starea, cu momentul ultimei verificări) se arată întreagă pe rândul cardului, fără „…”; restul explicației, sub „▾ detalii”
  const [scurt, ...rest] = t.text.split(/(?<=\.)\s+/);
  const detalii = rest.join(" ");
  zona.innerHTML = "";
  const card = cardRezumat({ text: [scurt.replace(/\.$/, ""), valabilitateCertificat(st)].filter(Boolean).join(" · "), ton: t.tip === "ok" ? "ok" : "avertisment", detalii, intreg: true });
  card.classList.add("spv-stare-text");
  zona.appendChild(card);
  if (t.spreConectare) butonSpreEcran(card.querySelector(".ds-rezumat"), "conectare_spv", nav, tenantId, { clasa: "buton-secundar" });
  return st;
}
