// capacitate.js — Ecran C: Capacitate cabinet (doar patron).
// Trei sectiuni: 1) cabinet (cat e de facut vs ritm), 2) pe asistent
// (incarcare per procesator), 3) timp mediu pe tip de declaratie.
// Regula 4: control/comparatii doar la cabinet, niciodata la asistent.
import { api, semnAjutor, esc, cate } from "../api.js?v=4380f82fc7";
import { randeazaAsistenti } from "./asistenti.js?v=3da3a08c23";
import { tabelDSHtml } from "../ds_piese.js?v=4a0c9a5450";
import { permis } from "../drepturi.js?v=34d0fb0afd";  /* [drepturi_rol 04.10.2026] */

function celulaCifra(valoare, eticheta, accent) {
  const c = accent || "#1a1d21";
  return `<div class="cap-cifra-bloc">
    <div class="cap-cifra" style="color:${c}">${valoare}</div>
    <div class="cap-cifra-desc">${eticheta}</div>
  </div>`;
}

export async function randeazaCapacitate(corp, nav) {
  // [drepturi_rol 04.10.2026] Panoul e al administratorului (cardul stă doar pe desktopul cabinetului); dacă
  // s-ar deschide totuși, spune DE CE nu arată nimic, în loc de un „nu s-a putut încărca” fals.
  if (!permis("GET /capacitate")) { corp.innerHTML = `<p class="ecran-nota">Capacitatea cabinetului o vede doar administratorul cabinetului.</p>`; return; }
  corp.innerHTML = `<p class="ecran-nota">Se încarcă capacitatea…</p>`;
  let d;
  try {
    d = await api.get("/capacitate");
  } catch (e) {
  // [17.5-A4, AC612] motivul serverului, ca text (ca în Control fiscal, C201); textul generic rămâne numai fără motiv
    corp.innerHTML = `<p class="msg-eroare">${esc((e && e.mesaj) || "Nu s-a putut încărca capacitatea.")}</p>`;
    return;
  }

  const cab = d.cabinet || {};
  const asistenti = d.asistenti || [];
  const timp = d.timp || { pe_tip: [], total_mostre: 0 };

  // [17.5-F, 822] „Adaugă asistenți” e acțiunea ferestrei (bara de jos), la orice număr de asistenți
  const butonAsistenti = `<button type="button" class="buton-secundar" id="cap-adauga-asistenti" data-actiune="POST /asistenti">Deschide Asistenți</button>`;
  const deschideAsistenti = () => nav.deschide("Asistenți", (c) => randeazaAsistenti(c, nav), { nivel: "cabinet" });

  // --- PRAG ECHILIBRU: sub 5 actori care poarta munca (patron inclus),
  // semnalul e gol pe echipa mica -> nu afisam cifrele, ci empty state + indrumare.
  // [17.5-Z6, AC927 C6] asistentul AI, cu codul lui, separat de încărcarea oamenilor (nu primește muncă împărțită între oameni)
  const ai = d.asistent_ai;
  const sectAI = ai ? `<p class="ecran-nota" id="cap-asistent-ai">${esc(ai.nume)}${ai.activ ? "" : " (oprit)"} — ciorne pregătite luna aceasta: ${ai.pregatite_luna}; în lucru: ${ai.in_lucru}; lăsate echipei: ${ai.la_om}. Nu intră în încărcarea oamenilor.</p>` : "";
  const PRAG_ECHILIBRU = 5;
  if (asistenti.length < PRAG_ECHILIBRU) {
    // [17.5-M2, AC025] persoanele echipei mici, în tabelul DS (piesa tabelDSHtml): numele cu rolul, firmele atribuite, în lucru; `cap-tabel` rămâne ancora ecranului
    const tabelPersoane = asistenti.length ? tabelDSHtml({
      coloane: [{ titlu: "Persoană", tip: "text" }, { titlu: "Firme", tip: "num" }, { titlu: "În lucru", tip: "num" }],
      randuri: asistenti.map((a) => ({ celule: [
        { html: `${esc(a.nume || "—")} <span class="cap-rol">${a.poate_valida ? "senior" : "junior"}</span>`, text: a.nume || "—" },
        String(a.firme_atribuite ?? 0), String(a.in_lucru ?? 0)] })),
      subsol: cate(asistenti.length, "persoană", "persoane"),
    }).replace('<table class="ds-tabel">', '<table class="ds-tabel cap-tabel cap-tabel-echipa-mica">') : "";
    corp.innerHTML = `
      <div class="cap-ecran">
        <h2 class="pf-titlu">${esc(nav.titluCurent ? nav.titluCurent() : "")} ${semnAjutor("F014")}</h2>
        <div class="stare-goala">
          <p>Verifică firmele atribuite și declarațiile în lucru pentru fiecare coleg. Pentru a schimba repartizarea, deschide Asistenți.</p>
          <p>Semnalul de încărcare se calculează de la 5 persoane care lucrează declarații. Acum sunt ${asistenti.length}.</p>${tabelPersoane}${sectAI}
          <p>${butonAsistenti}</p>
        </div>
      </div>`;
    corp.querySelector("#cap-adauga-asistenti").addEventListener("click", deschideAsistenti);
    return;
  }

  // --- 1) CABINET ---
  // [lotul 10, 421 / 424 — rezumatul fix, DS cap.9 v2.97 pct.5] cifrele cabinetului rămân sus cât derulezi tabelele de dedesubt
  const sectCabinet = `
    <div class="rezumat-fix">
    <div class="cap-cifre">
      ${celulaCifra(cab.in_lucru ?? 0, "în lucru")}
      ${celulaCifra(cab.de_validat ?? 0, "de validat", cab.de_validat ? "var(--galben-text)" : null)}
      ${celulaCifra(cab.depuse_luna ?? 0, "depuse luna asta", (cab.depuse_luna ? "var(--verde)" : null))}
      ${celulaCifra((cab.ritm_pe_zi ?? 0), "ritm / zi lucrătoare")}
    </div>
    <p class="cap-nota">Ritmul e calculat pe ${cate(cab.zile_lucratoare ?? 0, "zi lucrătoare", "zile lucrătoare")} din luna curentă.</p>
    </div>
  `;

  // --- 2) PE ASISTENT ---
  let randuriAsist = "";
  if (!asistenti.length) {
    randuriAsist = `<tr><td colspan="6" class="stare-goala">Niciun procesator cu competențe.</td></tr>`;
  } else {
    asistenti.forEach((a) => {
      const pct = (a.pct_acceptate === null || a.pct_acceptate === undefined)
        ? "—" : a.pct_acceptate + "%";
      const rol = a.poate_valida ? "senior" : "junior";
      randuriAsist += `
        <tr>
          <td>${esc(a.nume || "—")} <span class="cap-rol">${rol}</span></td>
          <td class="cap-num">${a.firme_atribuite ?? 0}</td>
          <td class="cap-num">${a.in_lucru ?? 0}</td>
          <td class="cap-num">${a.pregatite_luna ?? 0}</td>
          <td class="cap-num">${a.depuse_luna ?? 0}</td>
          <td class="cap-num">${pct}</td>
        </tr>`;
    });
  }
  const sectAsist = `
    <h3 class="cap-titlu">Pe asistent<span class="cap-rol">luna curentă</span></h3>
    <div class="cap-tabel-wrap">
      <table class="cap-tabel">
        <thead><tr>
          <th>Asistent</th><th class="cap-num">Firme</th><th class="cap-num">În lucru</th>
          <th class="cap-num">Pregătite</th><th class="cap-num">Depuse</th>
          <th class="cap-num">% acceptate</th>
        </tr></thead>
        <tbody>${randuriAsist}</tbody>
      </table>
    </div>
  `;

  // --- 3) TIMP ---
  let randuriTimp = "";
  if (!timp.pe_tip.length) {
    randuriTimp = `<tr><td colspan="3" class="stare-goala">Încă nu sunt declarații cronometrate.</td></tr>`;
  } else {
    timp.pe_tip.forEach((t) => {
      randuriTimp += `
        <tr>
          <td>${esc(t.eticheta)}</td>
          <td class="cap-num">${t.durata_medie || "—"}</td>
          <td class="cap-num">${t.n}</td>
        </tr>`;
    });
  }
  const sectTimp = `
    <h3 class="cap-titlu">Timp mediu pe tip<span class="cap-rol">istoric complet</span></h3>
    <div class="cap-tabel-wrap">
      <table class="cap-tabel">
        <thead><tr>
          <th>Declarație</th><th class="cap-num">Durată medie</th><th class="cap-num">Mostre</th>
        </tr></thead>
        <tbody>${randuriTimp}</tbody>
      </table>
    </div>
    <p class="cap-nota">Durata = de la deschiderea ecranului până la generare. Pe ${cate(timp.total_mostre, "declarație", "declarații")}; devine mai precisă în timp.</p>
  `;

  corp.innerHTML = `<div class="cap-ecran"><h2 class="pf-titlu">${esc(nav.titluCurent ? nav.titluCurent() : "")} ${semnAjutor("F014")}</h2>${sectCabinet}${sectAsist}${sectAI}${sectTimp}<p>${butonAsistenti}</p></div>`;
  corp.querySelector("#cap-adauga-asistenti").addEventListener("click", deschideAsistenti);
}
