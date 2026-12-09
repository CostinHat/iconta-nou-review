// recomanda.js — cardul Recomanda: invita un cabinet in iConta.
// Trimite email(uri) de invitatie cu buton "Incearca iConta".
// "Vezi ce trimite" = preview exact al emailului (acelasi HTML ca cel trimis).
import { api, esc, arataMesaj, inchidereDialog, cate, semnAjutor } from "../api.js?v=7198fec7fe";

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
        const trimise = (r.rezultate || []).filter((x) => x.stare === "trimis").length;
        const esuate = (r.rezultate || []).filter((x) => x.stare === "esuat").length;
        // [268] adresa dezabonată de la recomandări: refuzul ei, spus pe nume (nu un eșec)
        const dezabonate = (r.rezultate || []).filter((x) => x.stare === "dezabonat").map((x) => x.email);
        const parti = [];
        if (esuate) parti.push(`${cate(trimise, "trimisă", "trimise")}, ${cate(esuate, "eșuată", "eșuate")}.`);
        else if (trimise) parti.push(`Invitație trimisă către ${cate(trimise, "adresă", "adrese")}.`);
        if (dezabonate.length) parti.push(`Nu s-a trimis la ${dezabonate.join(", ")}: ${dezabonate.length === 1 ? "adresa s-a dezabonat" : "adresele s-au dezabonat"} de la recomandări.`);
        arataMesaj(msg, parti.join(" "), esuate ? "eroare" : (dezabonate.length ? "avert" : "ok"));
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

// portal_ds_audit_b_v1
