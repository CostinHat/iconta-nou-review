// control.js — ecranul Control fiscal (semafor conformare portofoliu + drill-down).
// Nivel 1: lista firmelor cu pastila colorata (verde/galben/rosu).
// Nivel 2: click pe firma -> corpul verdictului, randat de control_verdict.js (renderer UNIC, DS cap.20).

import { tabelDS } from "../ds_piese.js?v=a658b0564a";   // [15.1-D] lista firmelor pe tabelul DS
import { VERDICT_POZITIV } from "./verdict.js?v=fb322c8d48";  // [P13c] punctul unic de verdict
import { api, esc, cate, semnAjutor } from "../api.js?v=d70216bf9f";  /* esc_nc27 */
import { semaforPatruLumini, publicaSumarControl } from "./semafor.js?v=60f4db5322";  // [125 + 224] aceleași patru lumini ca ale cardului
import { CULORI, etichetaStare, randeazaCorpVerdict, legaVerdict } from "./control_verdict.js?v=18faec4b0c";  // renderer unic al verdictului (DS cap.20)


export async function randeazaControl(corp, nav, tidAuto) {
  corp.innerHTML = `<p class="ecran-nota">Se evaluează portofoliul…</p>`;
  let date = { firme: [], sumar: {} };
  try {
    date = await api.get("/control-fiscal");
  } catch (e) {
    corp.innerHTML = `<p class="msg-eroare">${esc((e && e.mesaj) || "Nu s-a putut încărca controlul fiscal.")}</p>`;   // [C201] mesajul serverului, ca în detaliu
    return;
  }
  const firme = date.firme || [];
  publicaSumarControl(date.sumar);   // [125 + 224] cardul care a deschis fereastra arată aceeași citire

  // [17.5-F11, AC238, DS v2.138 (2)] titlul ferestrei cu semnul «?» al funcției (F022, același semn ca «Control fiscal» din fereastra firmei)
  corp.innerHTML = `
    <h2 class="pf-titlu">Control fiscal ${semnAjutor("F022")}</h2>
    <p class="mig-intro">Starea fiscală a fiecărei firme: declarațiile datorate vs depuse (cu termenele ANAF) și coerența lor cu contabilitatea — TVA, salarii, operațiuni intracomunitare, cota facturilor emise, echilibru și trezorerie.</p>
    <div class="cf-sumar">
      <!-- [125 + 224, decizia Costin 11.10.2026] aceleași patru stări, cu aceleași numere, ca pe cardul care deschide fereastra:
           aceeași funcție (semaforPatruLumini) peste același câmp (sumar din /control-fiscal) — fiecare firmă într-o singură stare -->
      ${semaforPatruLumini(date.sumar)}
    </div>
    <p class="ecran-nota">Din ${cate(firme.length, "firmă", "firme")}; fiecare firmă e numărată o singură dată, în starea de pe rândul ei.</p>
    <div class="mig-lista" id="cf-lista"></div>
  `;

  const lista = corp.querySelector("#cf-lista");
  if (firme.length === 0) {
    lista.innerHTML = `<div class="stare-goala">Nicio firmă în portofoliu încă.</div>`;
    return;
  }
  // sortare: rosu intai, apoi galben, apoi verde
  const ord = { rosu: 0, galben: 1, verde: 2, gri: 3 };
  firme.sort((a, b) => (ord[a.stare] ?? 9) - (ord[b.stare] ?? 9));

  const TON = { rosu: "eroare", galben: "avertisment", verde: "ok", gri: "info" };
  const randuri = firme.map((f) => {
    // [08.10.2026, retest pct.7] detaliul numără faptele (restanțe, de urmărit, neverificabile), nu repetă culoarea
    // [deficiențele 156/173, retestul Costin 09.10] „nu se poate verifica” vine de la server (același predicat ca contorul de sus), iar verificările
    // contabile gri sunt spuse acolo — aici rămân numai cele cu constatare (roșu / galben)
    const fapte = [(f.lipsa || 0) ? cate(f.lipsa, "restanță", "restanțe") : "",
      (f.urmarit || 0) ? `${f.urmarit} de urmărit` : "",
      f.neverificabil || ""].filter(Boolean);
    let detaliu = fapte.length ? fapte.join(" · ") : (f.stare === "verde" ? VERDICT_POZITIV.control_firma : "");
    const cuConstatare = (f.contabil || []).filter((c) => !(c && c.stare === "gri"));
    if (cuConstatare.length) detaliu += (detaliu ? " · " : "") + cuConstatare.map((c) => (c && c.eticheta) || c).join(" · ");
    const deschide = () => deschideDetaliu(nav, f);   // [p122_nav_stiva] [396]
    return { celule: { firma: f.nume, constatari: detaliu }, stare: { text: etichetaStare(f.stare), ton: TON[f.stare] || "info" },
             actiuni: [{ eticheta: "Deschide", laClic: deschide }], laClic: deschide };
  });
  tabelDS(lista, { coloane: [{ cheie: "firma", titlu: "Firma" }, { cheie: "constatari", titlu: "Constatări" }, { tip: "stare", titlu: "Stare" }, { tip: "actiuni", titlu: "" }], randuri });

  // [F164_routing] deschis din notificarea de control fiscal (link control-fiscal:{tid}) -> auto-drill in
  // detaliul FIRMEI, reutilizand exact click-ul de rand (acelasi obiect firma: nume+contabil, aceeasi stiva
  // portofoliu->detaliu). Firma negasita (fara acces / tid gresit) -> ramai pe portofoliu, nu crapa.
  if (tidAuto != null) {
    const f = firme.find((x) => x.tenant_id === tidAuto);
    if (f) deschideDetaliu(nav, f);
    else console.warn("[control] firma", tidAuto, "negasita in portofoliu (fara acces sau tid gresit)");
  }
}

// Nivel 2 — corpul verdictului per firma. Randarea traieste in control_verdict.js (renderer UNIC, partajat
// cu cardul din fisa firmei): acelasi payload, aceleasi sectiuni, aceleasi chei. Aici doar anteta (nume +
// stare) + delegarea. reincarca = re-drill dupa o contabilizare reusita (constatarea trece pe verde).
// [396, retestul 19.10.2026: „Bara «În lucru» rămâne pe F1 când Control fiscal arată auditul F5”] firma al cărei control se deschide
// devine firma în lucru — ÎNAINTE de deschiderea ferestrei, ca la `deschideFirma` (bara se redesenează cu tot desktopul; chemată din
// randarea ferestrei, ar redesena-o la nesfârșit)
// [17.5-F11, AC240, DS v2.136 (1)] prin `nav.deschideLaFirma`: antetul «Detaliu firmă» poartă firma și CUI-ul ei și când firma era deja în lucru (până acum
// fereastra se deschidea atunci fără firmă și antetul spunea cabinetul); firma se pune în lucru numai dacă e alta, deci bara nu se redesenează la nesfârșit [396]
function deschideDetaliu(nav, f) {
  nav.deschideLaFirma({ id: f.tenant_id, nume: f.nume || "", cui: f.cui || "" }, "Detaliu firmă", (cc, nn) => detaliuFirma(cc, nn, f));
}

async function detaliuFirma(corp, nav, firma) {
  corp.innerHTML = `<p class="ecran-nota">Se încarcă…</p>`;
  let d = { lipsa: [], urmarit: [] };
  try {
    d = await api.get(`/control-fiscal/${firma.tenant_id}`);
  } catch (e) {
    // [C201, lotul 13] mesajul serverului (ex. „Datele firmei sunt ocupate chiar acum…” când o operație de structură ține firma), ca în
    // fereastra firmei (`firme.js` ecranControlFirma) — situații identice, soluții identice; textul generic rămâne numai fără mesaj
    corp.innerHTML = `<p class="msg-eroare">${esc((e && e.mesaj) || "Nu s-a putut încărca controlul fiscal. Reîncearcă.")}</p>`;
    return;
  }
  const col = CULORI[d.stare] || CULORI.gri;
  corp.innerHTML =   // [17.5-F11, AC238.a] titlul cu semnul «?» al funcției: detaliul pe firmă al semaforului de conformare (F022)
    `<h2 class="pf-titlu">Detaliu firmă ${semnAjutor("F022")}</h2><p class="mig-intro"><b>${esc(firma.nume)}</b> · <span style="color:${col.dot}">${etichetaStare(d.stare)}</span></p>`
    + randeazaCorpVerdict(d, { mod: "detaliu" });
  legaVerdict(corp, nav, { tenant_id: firma.tenant_id, nume: firma.nume, cui: firma.cui, reincarca: () => detaliuFirma(corp, nav, firma) });
}
