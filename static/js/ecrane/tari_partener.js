// tari_partener.js — [lotul 12, C160] Țara partenerului unei facturi emise, spusă la fel pe ecranele care o cer („Emite factură”, șablonul
// facturii recurente): lista țărilor (grupul UE OGLINDEȘTE core/d390.TARI_UE, ca încadrarea să coincidă cu backendul; codurile sunt cele
// de TVA / VIES — Grecia = EL) și deducerea țării din codul fiscal (DS cap.17: dedusă, vizibilă și modificabilă). O singură sursă.
import { esc } from "../api.js?v=3a4bdf5ed0";

export const TARI_UE_JS = { AT:"Austria", BE:"Belgia", BG:"Bulgaria", CY:"Cipru", CZ:"Cehia",
  DE:"Germania", DK:"Danemarca", EE:"Estonia", EL:"Grecia", ES:"Spania", FI:"Finlanda",
  FR:"Franța", HR:"Croația", HU:"Ungaria", IE:"Irlanda", IT:"Italia", LT:"Lituania",
  LU:"Luxemburg", LV:"Letonia", MT:"Malta", NL:"Țările de Jos", PL:"Polonia", PT:"Portugalia",
  SE:"Suedia", SI:"Slovenia", SK:"Slovacia", GB:"Regatul Unit", XI:"Irlanda de Nord" };
export const TARI_NONUE_JS = { US:"Statele Unite", CH:"Elveția", TR:"Turcia", CN:"China",
  MD:"Republica Moldova", NO:"Norvegia", RS:"Serbia", UA:"Ucraina" };

/** Opțiunile listei de țări: România întâi (selectată), apoi Uniunea Europeană și țările din afara ei. */
export function optiuniTara() {
  return `<option value="RO" selected>România (RO)</option>`
    + `<optgroup label="Uniunea Europeană">`
    + Object.keys(TARI_UE_JS).sort().map((c) => `<option value="${c}">${esc(TARI_UE_JS[c])} (${c})</option>`).join("")
    + `</optgroup><optgroup label="În afara UE (export)">`
    + Object.keys(TARI_NONUE_JS).sort().map((c) => `<option value="${c}">${esc(TARI_NONUE_JS[c])} (${c})</option>`).join("")
    + `</optgroup>`;
}

/** Țara dedusă din codul fiscal: prefixul unui stat din listă (DE…, EL…, XI…) -> acel stat; cod numeric sau „RO…” -> România; altfel
 *  null (rămâne ce era — omul o schimbă din listă). */
export function taraDinCui(cui) {
  const c = (cui || "").replace(/\s+/g, "").toUpperCase();
  if (/^(RO)?\d{2,10}$/.test(c)) return "RO";
  const pfx = c.slice(0, 2);
  return /^[A-Z]{2}/.test(c) && (TARI_UE_JS[pfx] || TARI_NONUE_JS[pfx]) ? pfx : null;
}

/** [712.1] CUI românesc numeric valid (2-10 cifre, cifra de control; oglinda `core/identitate.valideaza_cui`). */
function cuiNumericValid(c) {
  if (!/^\d{2,10}$/.test(c)) return false;
  const corp = c.slice(0, -1).padStart(9, "0"), cheie = [7, 5, 3, 2, 1, 7, 5, 3, 2];
  let s = 0;
  for (let i = 0; i < 9; i++) s += Number(corp[i]) * cheie[i];
  return ((s * 10) % 11) % 10 === Number(c.slice(-1));
}

/** [17.5-Z1, AC579 / AC424] CNP: 13 cifre și cifra de control (a 13-a; restul 10 -> 1), oglinda `core/identitate.valideaza_cnp`. O singură
 *  definiție pentru fișa partenerului și pentru salariat (`firme.js::cnpValid` o folosește). */
export function cnpCorect(c) {
  if (!/^\d{13}$/.test(c)) return false;
  const ponderi = [2, 7, 9, 1, 4, 6, 3, 5, 8, 2, 7, 9];
  let suma = 0;
  for (let i = 0; i < ponderi.length; i++) suma += Number(c[i]) * ponderi[i];
  const rest = suma % 11;
  return (rest === ponderi.length - 2 ? 1 : rest) === Number(c[12]);
}

/** [17.5-Z1, AC579 / AC424] Refuzul unui cod fiscal ROMÂNESC scris în fișa partenerului, înainte de salvare, cu textul serverului
 *  (`core/identitate.motiv_cod_romanesc`, sursa unică): CUI cu sau fără „RO” (cifra de control, ultima), CNP (13 cifre, a 13-a). Golul
 *  (persoana fizică fără cod) și codul cu prefixul altui stat nu se judecă aici. null = bun. */
export function motivCodRomanesc(cod) {
  const c = String(cod || "").replace(/\s+/g, "").toUpperCase();
  if (!c) return null;
  let cifre = c;
  if (c.startsWith("RO")) {
    cifre = c.slice(2);
    if (!/^\d+$/.test(cifre)) return `Codul fiscal ${c} nu e un CUI românesc: după „RO” urmează numai cifre.`;
  } else if (/^\d+$/.test(c)) {
    if (c.length === 13 && c[0] !== "0") {
      return cnpCorect(c) ? null : `CNP-ul ${c} nu e valid: cifra de control (a 13-a) nu se potrivește cu celelalte cifre. Verifică CNP-ul în actul de identitate.`;
    }
  } else return null;
  if (cuiNumericValid(cifre)) return null;
  if (/^\d{2,10}$/.test(cifre)) return `CUI-ul ${c} nu e valid: cifra de control (ultima cifră) nu se potrivește cu celelalte cifre. Verifică CUI-ul în certificatul de înregistrare al firmei.`;
  return `CUI-ul ${c} nu e valid: un CUI are 2–10 cifre (are ${cifre.length}).`;
}

/** [712, 14.2] Motivul când țara aleasă nu e a codului fiscal (același verdict ca `core/tara_cod_fiscal.py`, care oprește emiterea):
 *  prefixul „RO” sau al unui stat al Uniunii; [712.1] un cod numai din cifre, cu cifra de control de CUI, e al României. */
export function nepotrivireTara(cui, tara) {
  const c = (cui || "").replace(/\s+/g, "").toUpperCase();
  const m = /^([A-Z]{2})[0-9A-Z+*.\-]{2,}$/.exec(c);
  const dinCod = m && (m[1] === "RO" || TARI_UE_JS[m[1]]) ? m[1] : (cuiNumericValid(c) ? "RO" : null);
  const aleasa = (tara || "RO").toUpperCase();
  return dinCod && dinCod !== aleasa
    ? `Țara partenerului (${aleasa}) nu se potrivește cu codul fiscal ${c}, care e al țării ${dinCod}. Alege țara ${dinCod} sau corectează codul fiscal.`
    : null;
}
