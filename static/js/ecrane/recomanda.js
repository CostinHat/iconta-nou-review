// recomanda.js — cardul Recomanda: invita un cabinet in iConta.
// Trimite email(uri) de invitatie cu buton "Incearca iConta".
// "Vezi ce trimite" = preview exact al emailului (acelasi HTML ca cel trimis).
import { api, esc, arataMesaj, inchidereDialog, semnAjutor } from "../api.js?v=d724c61db1";

export function randeazaRecomanda(corp, nav) {
  // [17.5-F12, AC238.b] semnul «?» pe titlu (anexa arhitectului, C3 · F271)
  corp.innerHTML = `
    <h2 class="pf-titlu">Recomandă ${semnAjutor("F271")}</h2>
    <p class="mig-intro">Invită un cabinet prieten să încerce iConta.eu. Îi trimitem un email cu o invitație.</p>
    <div class="panou" style="max-width:560px">
      <div class="rec-cap">
        <h3 class="cap-titlu">Adrese de email</h3>
        <button class="buton-secundar rec-vezi" id="rec-vezi">Vezi ce trimitem</button>
      </div>
      <label class="camp">
        <span class="camp-eticheta">Email (poți pune mai multe, separate prin virgulă sau enter)</span>
        <textarea id="rec-emails" class="camp-input" rows="4" placeholder="prieten@exemplu.ro, alt.cabinet@exemplu.ro"></textarea>
      </label>
      <button class="buton-primar" id="rec-trimite">Trimite invitația</button>
      <div id="rec-msg"></div>
    </div>
  `;

  // Vezi ce trimitem -> modal preview cu HTML-ul exact
  corp.querySelector("#rec-vezi").addEventListener("click", async () => {
    let date;
    try { date = await api.get("/recomanda/preview"); } catch { const m = corp.querySelector("#rec-msg"); arataMesaj(m, "Nu s-a putut încărca previzualizarea.", "eroare"); return; }  // portal_ds_audit_a_v1
    if (!date || !date.ok) return;
    const ov = document.createElement("div");
    ov.className = "rec-overlay";
    ov.innerHTML = `
      <div class="rec-modal">
        <div class="rec-modal-cap">
          <div>
            <div class="rec-modal-titlu">Așa arată invitația</div>
            <div class="rec-modal-sub">Subiect: ${esc(date.subiect)}</div>
          </div>
          <button class="rec-modal-x" id="rec-modal-x" aria-label="Închide">✕</button>
        </div>
        <div class="rec-modal-corp">${date.html || ""}</div>
        <div class="rec-modal-bara"><button class="buton-primar" id="rec-modal-ok">Am înțeles</button></div>
      </div>`;
    document.body.appendChild(ov);
    // [dialog_inchidere 04.10.2026] X + Esc prin mecanismul unic (DS cap.9) — previzualizare, fără câmpuri
    const inchide = inchidereDialog(ov, () => ov.remove());
    ov.querySelector("#rec-modal-ok").addEventListener("click", inchide);
    ov.addEventListener("click", (e) => { if (e.target === ov) inchide(); });
  });

  corp.querySelector("#rec-trimite").addEventListener("click", async () => {
    const msg = corp.querySelector("#rec-msg");
    const raw = corp.querySelector("#rec-emails").value || "";
    const emails = raw.split(/[\s,;]+/).map((e) => e.trim()).filter(Boolean);
    if (!emails.length) {
      arataMesaj(msg, "Adaugă cel puțin o adresă de email.", "eroare"); return;
    }
    if (emails.length > 20) {
      arataMesaj(msg, "Maxim 20 de adrese odată.", "eroare"); return;
    }
    arataMesaj(msg, "Se trimite...", "info");
    try {
      const r = await api.post("/recomanda", { emails });
      if (r && r.ok) {
        const esuate = rezultatTrimiteri(msg, r.rezultate || []);
        if (!esuate) corp.querySelector("#rec-emails").value = "";
      } else {
        arataMesaj(msg, "Nu s-a putut trimite.", "eroare");
      }
    } catch (e) {
      // [R158, 05.09.2026] Refuzul serverului numeste ADRESA gresita (R154); mesajul generic
      // de aici il acoperea. Ce ajungea totusi la om venea din pastila globala a lui `api.js`,
      // deci ecranul spunea una si bara alta.
      arataMesaj(msg, (e && e.mesaj) || "Eroare la trimitere.", "eroare");
    }
  });
}

/* [AC730] Rezultatul unei trimiteri de recomandări, pe adresă: un singur rezumat cu trei câmpuri numite (Trimise, Eșuate, Dezabonate — numărul
   adreselor din fiecare stare, inclusiv zero) și, sub el, câte un rând pentru fiecare adresă neexpediată, cu adresa întâi, starea ei și, la
   eșec, motivul întors de serviciu pentru acea adresă (niciodată al altei adrese). Folosit de cabinet (Recomandă) și de portalul clientului.
   Întoarce numărul eșecurilor. */
export function rezultatTrimiteri(zona, rezultate) {
  const n = (stare) => rezultate.filter((x) => x.stare === stare).length;
  const esuate = n("esuat"), dezabonate = n("dezabonat");
  const randuri = rezultate.filter((x) => x.stare !== "trimis").map((x) => x.stare === "dezabonat"
    ? `<li class="rec-adresa">${esc(x.email)} — nu s-a trimis: adresa s-a dezabonat de la recomandări</li>`
    : `<li class="rec-adresa">${esc(x.email)} — eșuat. Motiv: ${esc(x.motiv || "")}</li>`).join("");
  zona.className = zona.className.replace(/\bmsg-(eroare|avert|info|ok)\b/g, "").trim();
  zona.classList.add("msg-" + (esuate ? "eroare" : (dezabonate ? "avert" : "ok")));
  zona.innerHTML = `<div class="rec-rezumat">Trimise: ${n("trimis")}; Eșuate: ${esuate}; Dezabonate: ${dezabonate}</div>`
    + (randuri ? `<ul class="rec-adrese">${randuri}</ul>` : "");
  return esuate;
}

// portal_ds_audit_b_v1
