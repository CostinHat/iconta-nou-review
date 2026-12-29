// asistenti.js — managementul actorilor de cabinet (cardul Asistenți).
// Trei niveluri: listă actori -> editare actor (permisiuni + firme atribuite) -> Vizualizează.
// Doar admin_firma. Stil aliniat la validat.js / control.js (api.js + nav.deschide).
import { tabelDSHtml, meniuActiuni } from "../ds_piese.js?v=1e8710c64e";   /* [17.5-Z6, AC927] secțiunea «Asistent AI» */
import { api, focusFaraSalt, semnAjutor, ultimaCerere, pastreazaCampulActiv, arataMesaj, confirmaCaseta, esc, eroareCamp, curataEroriCamp, dataIso, cate, atributeInactiv, activ, inactiv, bani } from "../api.js?v=4380f82fc7";  /* audit_cab_lot2_v1 */
/* [patch11_semafor_explicit] */
function _semaforEticheta(culoare) {
  // [eticheta_din_fapt 20.08.2026] `gri` lipsea din harta -> M[culoare] || "" randa o bulina
  // colorata CU ETICHETA GOALA. Griul a devenit accesibil in practica pe 20.08 (pastila_firma
  // nu-l mai falsifica in verde), deci golul ar fi ajuns pe ecran.
  const M = { rosu: "probleme", galben: "de urm\u0103rit", verde: "f\u0103r\u0103 probleme",
              gri: "nu se poate verifica" };
  const t = M[culoare] || "";
  // [lotul 11, 458: „text suprapus peste nume”] eticheta purta `asi-sem-txt`, prinsă de selectorul global al bulinei
  // (`span[class*="sem-"]`, STANDARD_SEMAFOR, DS cap.8): cutie de 16px, textul ieșea peste nume. Eticheta = clasa globală de text.
  return `<span class="asi-sem asi-sem-${culoare}"></span><span class="tip-desc">${t}</span>`;
}

const PERM = [
  ["poate_pregati", "Poate pregăti"],
  ["poate_valida", "Poate valida"],
  ["poate_depune", "Poate depune"],
];

// ── NIVEL 2: listă actori ──────────────────────────────────
const confirmariInvitatie = new WeakMap();
export async function randeazaAsistenti(corp, nav) {
  corp.innerHTML = `<p class="ecran-nota">Se încarcă asistenții…</p>`;
  let date;
  try {
    date = await api.get("/asistenti");
  } catch {
    corp.innerHTML = `<p class="ecran-nota">Nu s-au putut încărca asistenții.</p>`;
    return;
  }
  const actori = ((date && date.actori) || []).filter((a) => !a.este_ai);   // [17.5-Z6, AC927] asistentul AI are secțiunea lui, fără controale editabile
  const sumar = (date && date.sumar) || { administratori: 0, asistenti: 0, asistenti_activi: 0 };
  // [comanda Costin 04.10.2026 pct.6] administratorul cabinetului NU e numărat printre asistenți
  const textSumar = `${cate(sumar.administratori, "administrator", "administratori")} · ` +
    `${cate(sumar.asistenti, "asistent", "asistenți")}` +
    (sumar.asistenti ? ` (${cate(sumar.asistenti_activi, "activ", "activi")})` : "");

  corp.innerHTML = `
    <h2 class="pf-titlu">${esc(nav.titluCurent ? nav.titluCurent() : "")} ${semnAjutor("F006")}</h2>
    <p class="mig-intro">Asistenții cabinetului: roluri, permisiuni și firmele pe care le lucrează.
      Tu decizi cine poate pregăti, valida și depune declarații.</p>
    <section id="asi-ai" aria-labelledby="asi-ai-titlu" data-actiune="GET /cabinet/asistent-ai"></section>
    <div class="asi-sumar">${textSumar}</div>
    <div id="asi-confirmare" role="status"></div>
    <div id="asi-banner"></div>
    <button class="buton-primar" id="asi-adauga" data-actiune="POST /asistenti" style="margin:6px 0 14px">Adaug\u0103 asistent</button>
    <div id="asi-lista"></div>
    <div class="mig-eroare" id="asi-eroare"></div>
  `;
  const confirmare = confirmariInvitatie.get(nav);
  if (confirmare) {
    arataMesaj(corp.querySelector("#asi-confirmare"), confirmare.text, confirmare.ton);
    confirmariInvitatie.delete(nav);
  }
  _asiBannerEchipa(corp, nav);
  _asiSectiuneAI(corp.querySelector("#asi-ai"), corp, nav);
  corp.querySelector("#asi-adauga").addEventListener("click", () => {
    nav.deschide("Adaugă asistent", (zona) => formularInvitatie(zona, nav, async (rez, email) => {
      const trimisa = rez.email_trimis !== false;
      confirmariInvitatie.set(nav, { text: trimisa ? "Invitație trimisă pe " + email + "." : rez.mesaj, ton: trimisa ? "ok" : "avert" });
      nav.inapoi();
    }));
  });
  const lista = corp.querySelector("#asi-lista");
  /* [patch8_lista_dez] */
  if (!actori.length) {
    lista.innerHTML = `<div class="stare-goala">Niciun asistent în cabinet.</div>`;
    return;
  }
  const activi = actori.filter((a) => a.activ);
  const inactivi = actori.filter((a) => !a.activ);

  if (!activi.length) {
    lista.innerHTML = `<div class="stare-goala">Niciun asistent activ.</div>`;
  } else {
    activi.forEach((a) => lista.appendChild(randActor(a, corp, nav)));
  }

  if (inactivi.length) {
    const wrap = document.createElement("div");
    wrap.innerHTML = `
      <button class="buton-secundar" id="asi-toggle-dez" style="margin-top:10px">Arată dezactivați (${inactivi.length})</button>
      <div id="asi-lista-dez" style="display:none;"></div>`;
    lista.appendChild(wrap);
    const cont = wrap.querySelector("#asi-lista-dez");
    inactivi.forEach((a) => cont.appendChild(randActor(a, corp, nav)));
    const btn = wrap.querySelector("#asi-toggle-dez");
    btn.onclick = () => {
      const deschis = cont.style.display !== "none";
      cont.style.display = deschis ? "none" : "";
      btn.textContent = (deschis ? "Arată" : "Ascunde") + ` dezactivați (${inactivi.length})`;
    };
  }
}


// ── [17.5-Z6, AC927] secțiunea «Asistent AI»: actorul distinct de oameni, firmele lui, acordul de prelucrare și plafonul ──
async function _asiSectiuneAI(host, corp, nav) {
  if (!host) return;
  let d;
  try { d = await api.get("/cabinet/asistent-ai"); } catch { host.innerHTML = ""; return; }
  const a = d.actor;
  const titlu = `<h3 class="asi-sectiune-titlu" id="asi-ai-titlu">Asistent AI</h3>`;
  const motiv = d.motiv_fara_versiune ? `<p class="ecran-nota" id="asi-ai-motiv">${esc(d.motiv_fara_versiune)}</p>` : "";
  if (!a) {
    host.innerHTML = `${titlu}<p class="ecran-nota">Asistentul AI pregătește ciorne pe firmele pe care i le aloci. Nu validează, nu depune, nu trimite nimic clientului; deciziile rămân ale echipei.</p>${motiv}
      <button type="button" class="buton-secundar" id="asi-ai-creeaza" data-actiune="POST /cabinet/asistent-ai">Creează asistentul AI</button>
      <div class="mig-eroare" id="asi-ai-eroare"></div>`;
    host.querySelector("#asi-ai-creeaza").onclick = () => _aiActiune(host, corp, nav, () => api.post("/cabinet/asistent-ai", {}));
    return;
  }
  const alocate = (d.firme || []).filter((f) => f.alocata);
  const libere = (d.firme || []).filter((f) => !f.alocata);
  const cal = d.calitate || {};
  const calText = cal.validate ? `Ciorne validate fără schimbări: ${cal.fara_schimbari} din ${cal.validate}` + (cal.fara_schimbari ? ` (${cal.procent}%)` : "") : "Nicio ciornă a asistentului AI validată încă.";
  const stare = a.activ ? "activ" : "oprit";
  const randuri = alocate.map((f) => {
    const vizibil = f.acord
      ? `<button type="button" class="buton-secundar buton-mic" data-ai="plafon" data-firma="${f.id}" data-actiune="PUT /cabinet/asistent-ai/firme/{tenant_id}/plafon">Plafon</button>`
      // [17.5-Z28, P15.2] cât textul acordului nu e aprobat, butonul e inactiv, cu motivul pe el (nu un mesaj care mută tabelul)
      : `<button type="button" class="buton-secundar buton-mic" data-ai="acord" data-firma="${f.id}" data-actiune="POST /cabinet/asistent-ai/firme/{tenant_id}/acord"${d.versiune_acord ? "" : atributeInactiv(d.motiv_fara_versiune || "Textul acordului nu e încă aprobat.")}>Acceptă acordul</button>`;
    const meniu = meniuActiuni([
      f.acord ? `<button type="button" class="btn-link" data-ai="retrage" data-firma="${f.id}" data-actiune="DELETE /cabinet/asistent-ai/firme/{tenant_id}/acord">Retrage acordul</button>` : `<button type="button" class="btn-link" data-ai="plafon" data-firma="${f.id}" data-actiune="PUT /cabinet/asistent-ai/firme/{tenant_id}/plafon">Plafon</button>`,
      `<button type="button" class="btn-link" data-ai="scoate" data-firma="${f.id}" data-actiune="DELETE /cabinet/asistent-ai/firme/{tenant_id}">Scoate firma</button>`,
    ]);
    // [17.5-Z28, P15.5] suma în formatul românesc (virgulă), prin funcția unică de format
    return { celule: [f.nume, f.acord ? "acceptat" : "lipsă", bani(f.plafon_lei) + " lei", `${f.noapte} peste noapte · ${f.imediat} imediat`], actiuniHtml: vizibil + meniu };
  });
  const tabel = alocate.length ? tabelDSHtml({
    coloane: [{ titlu: "Firma" }, { titlu: "Acord" }, { titlu: "Plafon lună" }, { titlu: "Documente lună" }, { titlu: "Acțiuni", tip: "actiuni" }],
    randuri, subsol: cate(alocate.length, "firmă alocată", "firme alocate"),
  }) : `<p class="ecran-nota">Nicio firmă alocată asistentului AI.</p>`;
  const alocare = libere.length ? `<div class="camp"><label for="asi-ai-firma" class="camp-eticheta">Alocă o firmă</label>
      <select class="camp-input" id="asi-ai-firma" data-fara-actiune="alegerea firmei de alocat; alocarea o face butonul «Alocă firma»"><option value="">— alege —</option>${libere.map((f) => `<option value="${f.id}">${esc(f.nume)}</option>`).join("")}</select></div>
      <button type="button" class="buton-secundar buton-mic" id="asi-ai-aloca" data-actiune="POST /cabinet/asistent-ai/firme/{tenant_id}">Alocă firma</button>` : "";
  host.innerHTML = `${titlu}
    <div class="asi-rol" id="asi-ai-actor">${esc(a.nume || "asistent AI")} · ${stare} · ${cate(alocate.length, "firmă", "firme")} · nu validează și nu depune</div>
    ${motiv}<p class="ecran-nota">${esc(calText)}</p>${tabel}${alocare}
    <button type="button" class="buton-secundar buton-mic" id="asi-ai-stare" ${a.activ ? 'data-actiune="POST /cabinet/asistent-ai/opreste"' : 'data-actiune="POST /cabinet/asistent-ai/reactiveaza"'}>${a.activ ? "Oprește asistentul AI" : "Pornește din nou"}</button>
    <div class="mig-eroare" id="asi-ai-eroare"></div>`;
  host.querySelector("#asi-ai-stare").onclick = () => _aiActiune(host, corp, nav,
    () => (a.activ ? api.post("/cabinet/asistent-ai/opreste", {}) : api.post("/cabinet/asistent-ai/reactiveaza", {})));
  const bAloca = host.querySelector("#asi-ai-aloca");
  if (bAloca) bAloca.onclick = () => {
    const tid = host.querySelector("#asi-ai-firma").value;
    if (!tid) { arataMesaj(host.querySelector("#asi-ai-eroare"), "Alege firma pe care o aloci asistentului AI.", "eroare"); return; }
    _aiActiune(host, corp, nav, () => api.post(`/cabinet/asistent-ai/firme/${tid}`, {}));
  };
  host.querySelectorAll("[data-ai]").forEach((b) => {
    const tid = b.dataset.firma;
    b.onclick = () => {
      if (b.dataset.ai === "scoate") return _aiActiune(host, corp, nav, () => api.del(`/cabinet/asistent-ai/firme/${tid}`));
      if (b.dataset.ai === "retrage") return _aiActiune(host, corp, nav, () => api.del(`/cabinet/asistent-ai/firme/${tid}/acord`));
      if (b.dataset.ai === "plafon") return _aiPlafon(host, corp, nav, tid, d.luna);
      if (!d.versiune_acord) { arataMesaj(host.querySelector("#asi-ai-eroare"), d.motiv_fara_versiune, "eroare"); return; }
      confirmaCaseta(host, `<p><b>Acord de prelucrare, versiunea ${esc(d.versiune_acord.versiune)}</b></p><p>${esc(d.versiune_acord.text)}</p>`,
        () => _aiActiune(host, corp, nav, () => api.post(`/cabinet/asistent-ai/firme/${tid}/acord`, { versiune: d.versiune_acord.versiune, text_sha256: d.versiune_acord.sha256 })),
        { textOk: "Accept acordul" });
    };
  });
}

async function _aiActiune(host, corp, nav, cerere) {
  try {
    await cerere();
  } catch (e) {
    arataMesaj(host.querySelector("#asi-ai-eroare"), (e && e.mesaj) || "Operația nu s-a făcut.", "eroare");
    return;
  }
  _asiSectiuneAI(host, corp, nav);
}

function _aiPlafon(host, corp, nav, tid, luna) {
  nav.deschide("Plafonul suplimentului AI", (zona) => {
    zona.innerHTML = `<p class="ecran-nota">Suma maximă, în lei, pe care o poate costa suplimentul AI al firmei în luna aceasta (fără abonament). La 0 rămân numai cele 30 de documente incluse, peste noapte.</p>
      <div class="camp"><label for="asi-ai-plafon" class="camp-eticheta">Plafon în lei</label><input class="camp-input" id="asi-ai-plafon" inputmode="decimal" autocomplete="off"></div>
      <div class="bara-fixa"><button type="button" class="buton-primar" id="asi-ai-plafon-salveaza" data-actiune-principala data-actiune="PUT /cabinet/asistent-ai/firme/{tenant_id}/plafon">Salvează plafonul</button>
      <div class="mig-eroare" id="asi-ai-plafon-eroare"></div></div>`;   /* [17.5-Z28, P15.4] zona mesajului lângă buton: refuzul se arată o singură dată */
    zona.querySelector("#asi-ai-plafon-salveaza").onclick = async () => {
      // [17.5-Z28, P15.3 / P15.4] câmpul gol: spunem ce lipsește, o singură dată, fără cererea spre server
      curataEroriCamp(zona);
      if (!zona.querySelector("#asi-ai-plafon").value.trim()) {
        eroareCamp(zona, "asi-ai-plafon", "Scrie plafonul în lei (de exemplu 25 sau 25,50); 0 înseamnă numai cele 30 de documente incluse.", { inRezumat: false });
        return;
      }
      try {
        await api.put(`/cabinet/asistent-ai/firme/${tid}/plafon`, { lei: zona.querySelector("#asi-ai-plafon").value, luna });
      } catch (e) { arataMesaj(zona.querySelector("#asi-ai-plafon-eroare"), (e && e.mesaj) || "Plafonul nu s-a salvat.", "eroare"); return; }
      nav.inapoi();
      _asiSectiuneAI(host, corp, nav);
    };
  });
}

function pastilaPerm(activ, text) {
  const cls = activ ? "asi-perm-on" : "asi-perm-off";
  return `<span class="asi-perm ${cls}">${activ ? "✓ " + text : "Nu " + text.charAt(0).toLowerCase() + text.slice(1)}</span>`;
}

function randActor(a, corp, nav) {
  const div = document.createElement("div");
  div.className = "val-card" + (a.activ ? "" : " asi-inactiv");
  const nume = [a.prenume, a.nume].filter(Boolean).join(" ") || a.email;
  const rolText = a.rol === "admin_firma" ? "administrator" : (a.functie || "asistent");
  // [comanda Costin 05.10.2026 pct.4] administratorul are toate drepturile (B3): cele trei apar active, indiferent de bife
  const perms = PERM.map(([k, t]) => pastilaPerm(a.rol === "admin_firma" || a[k], t)).join(" ");
  const inactivBadge = a.activ ? "" : `<span class="asi-badge-inactiv">dezactivat</span>`;
  div.innerHTML = `
    <div class="asi-rand-sus">
      <div>
        <div class="asi-nume"><button type="button" class="btn-link" data-act="vezi" data-fara-actiune="deschide fișa asistentului">${esc(nume)}</button> ${inactivBadge}</div>
        <div class="asi-rol">${rolText} · ${cate(a.nr_firme, "firmă", "firme")}${a.cod_operator ? ` · <span class="asi-cod" title="Codul permanent al operatorului: apare în jurnalul acțiunilor; nu e parolă și nu dă acces">cod ${esc(a.cod_operator)}</span>` : ""}</div>
      </div>
      <div class="asi-actiuni-rand">
        <button class="buton-secundar buton-mic mig-buton-mic" data-act="edit">Editează</button>
      </div>
    </div>
    <div class="asi-perms">${perms}</div>
  `;
  div.querySelector('[data-act="edit"]').onclick = () =>
    deschideEditare(a.id, corp, nav);
  // [lotul 17.2] numele deschide fișa (în locul butonului „Vizualizează”); un clic oriunde pe rând, în afara lui „Editează”, la fel
  div.querySelector('[data-act="vezi"]').onclick = (ev) => {
    ev.stopPropagation();
    deschideVizualizare(a.id, nav);
  };
  div.addEventListener("click", (ev) => {
    if (!ev.target.closest('[data-act="edit"]')) deschideVizualizare(a.id, nav);
  });
  return div;
}

// ── NIVEL 3a: editare actor (permisiuni + firme) ───────────
// [patch6_editare_completa]
async function deschideEditare(uid, corp, nav) {
  let d;
  try { d = await api.get(`/asistenti/${uid}`); }
  catch { nav.deschide("Asistent", (c2) => { c2.innerHTML = '<p class="msg-eroare">Nu s-a putut încărca asistentul.</p>'; }); return; }
  if (!d.ok) return;
  const a = d.actor;
  const firme = d.firme || [];
  const nume = [a.prenume, a.nume].filter(Boolean).join(" ") || a.email;
  // [drepturi_rol 04.10.2026] fără nicio competență NU e „Nivel 1”: asistentul nu poate face nimic pe firme
  const nivelText = (preg, val, dep) => dep ? "Nivel 3" : (val ? "Nivel 2" : (preg ? "Nivel 1" : "fără competențe"));
  const esteAdmin = a.rol === "admin_firma";
  const calcNivel = () => esteAdmin ? "toate drepturile" : nivelText(a.poate_pregati, a.poate_valida, a.poate_depune);

  nav.deschide(`Editează \u2014 ${nume}`, (box) => {
    const sectiuneFirme = a.atribuire_relevanta
      ? `
        <div class="asi-sectiune-titlu">Selectează firme</div>
        <p class="asi-mic">Asistentul vede doar firmele bifate. Bifarea = stare finală.</p>
        <label class="camp-eticheta" for="asi-cauta-firme">Caut\u0103 firma</label>
        <input id="asi-cauta-firme" class="camp-input" placeholder="Caută firma (nume sau CUI)..." style="width:100%;margin-bottom:8px;">
        <div id="asi-firme">${firme.map((f) => `
          <label class="asi-firma-rand">
            <input type="checkbox" data-tid="${f.id}" ${f.atribuit ? "checked" : ""}>
            <span>${esc(f.nume)}${f.cui ? ` \u00b7 ${esc(f.cui)}` : ""}</span>
          </label>`).join("")}</div>`
      : `<p class="asi-mic">Administratorul vede automat tot portofoliul (nu se atribuie firme individual).</p>`;

    box.innerHTML = `
      <div style="display:flex;align-items:center;gap:10px;margin-bottom:12px;">
        <span class="asi-nivel-badge" id="asi-nivel-badge">${calcNivel()}</span>
        <span class="tip-desc">${a.rol === "admin_firma" ? "administrator" : (a.functie || "asistent")}</span>
      </div>
      <div class="asi-sectiune-titlu">${esteAdmin ? "Competențe" : "Alege competențe"}</div>
      <div id="asi-perm-edit">
        ${esteAdmin
          ? `<p class="asi-mic">Administratorul cabinetului are toate drepturile: ${PERM.map(([, t]) => t).join(", ")}. Nu se bifează.</p>
             <div class="asi-perms">${PERM.map(([, t]) => pastilaPerm(true, t)).join(" ")}</div>`
          : PERM.map(([k, t]) => `
          <label class="asi-firma-rand">
            <input type="checkbox" data-perm="${k}" ${a[k] ? "checked" : ""}>
            <span>${t}</span>
          </label>`).join("")}
      </div>
      <div class="asi-info-patru">\u2139 \u201ePoate valida\u201d permite aprobarea, dar niciodată a ceea ce a pregătit el însuși (patru ochi).</div>
      ${sectiuneFirme}
      <div class="asi-editbtns">
        <button class="buton-primar" id="asi-salveaza" data-actiune="POST /asistenti/{uid}/permisiuni|POST /asistenti/{uid}/firme/{tid}|DELETE /asistenti/{uid}/firme/{tid}|POST /asistenti/{uid}/finalizeaza-firme">Salveaz\u0103</button>
        <button class="buton-secundar mig-buton-sec" id="asi-dezactiveaza" data-actiune="POST /asistenti/{uid}/dezactiveaza"${a.rol === "admin_firma"
          ? atributeInactiv("Administratorul cabinetului nu se dezactivează.") : !a.activ ? atributeInactiv("Asistentul e deja dezactivat.") : ""}>Dezactivează asistentul</button>
        <button class="buton-secundar mig-buton-sec" id="asi-reactiveaza" data-actiune="POST /asistenti/{uid}/reactiveaza"${a.activ
          ? atributeInactiv("Asistentul e activ; se reactivează numai după dezactivare.") : ""}>Reactivează</button>
      </div>
      <div class="mig-eroare" id="asi-edit-eroare"></div>
    `;

    const err = box.querySelector("#asi-edit-eroare");

    box.querySelectorAll("[data-perm]").forEach((cb) => {
      cb.addEventListener("change", () => {
        const preg = box.querySelector('[data-perm="poate_pregati"]')?.checked;
        const val = box.querySelector('[data-perm="poate_valida"]')?.checked;
        const dep = box.querySelector('[data-perm="poate_depune"]')?.checked;
        const bd = box.querySelector("#asi-nivel-badge");
        if (bd) bd.textContent = nivelText(preg, val, dep);
      });
    });

    const cauta = box.querySelector("#asi-cauta-firme");
    if (cauta)
      cauta.oninput = () => {
        const q = cauta.value.toLowerCase();
        box.querySelectorAll("#asi-firme .asi-firma-rand").forEach((r) => {
          r.style.display = r.textContent.toLowerCase().includes(q) ? "" : "none";
        });
      };

    const _salveazaEfectiv = async () => {  // audit_cab_lot2_v1
      try {
        const permVals = {};
        box.querySelectorAll("[data-perm]").forEach((cb) => { permVals[cb.dataset.perm] = cb.checked; });
        // administratorul n-are bife de trimis (serverul le refuză: ADMIN_TOATE_DREPTURILE)
        const _rp = esteAdmin ? null : await api.post(`/asistenti/${uid}/permisiuni`, permVals);
        if (a.atribuire_relevanta) {
          const initiale = {};
          firme.forEach((f) => (initiale[f.id] = f.atribuit));
          const tasks = [];
          box.querySelectorAll("[data-tid]").forEach((cb) => {
            const tid = Number(cb.dataset.tid);
            if (cb.checked && !initiale[tid]) tasks.push(api.post(`/asistenti/${uid}/firme/${tid}`));
            if (!cb.checked && initiale[tid]) tasks.push(api.del(`/asistenti/${uid}/firme/${tid}`));
          });
          await Promise.all(tasks);
          await api.post(`/asistenti/${uid}/finalizeaza-firme`);
        }
        nav.inapoi();
        await randeazaAsistenti(corp, nav);
        // [po_efectiv_v1] PUNCT DE ACTIUNE: acordarea dreptului de validare e chiar momentul in care
        // patru-ochi poate reintra in vigoare. Indicatorul din subbara (crom persistent) arata STAREA
        // la fiecare deschidere; aici se marcheaza MOMENTUL, ca patronul care reangajeaza sa nu afle
        // dintr-un buton disparut. Trecerea granitei nu e tacuta - DECIZII 20.08.2026.
        if (_rp && _rp.patru_ochi_intra_in_vigoare)
          arataMesaj(corp, "Validarea \u00een doi intr\u0103 acum \u00een vigoare: de aici \u00eenainte, cine preg\u0103te\u0219te o declara\u021bie nu o mai poate aproba singur. Declara\u021biile deja \u00een coad\u0103 trec la al doilea validator.", "ok");
      } catch { err.textContent = "Nu s-a putut salva. Încearcă din nou."; }
    };
    box.querySelector("#asi-salveaza").onclick = () => {
      err.textContent = "";
      const btnS = box.querySelector("#asi-salveaza");
      const valNou = box.querySelector('[data-perm="poate_valida"]')?.checked && !a.poate_valida;
      let intrebari = [];
      if (valNou) intrebari.push(`Acorzi dreptul de validare lui ${esc(nume)} (Nivel 2)? Asigură-te că acoperă tipurile pe care le va valida.`);
      if (a.atribuire_relevanta) {
        const bifate = [...box.querySelectorAll("[data-tid]")].filter((cb) => cb.checked).length;
        if (bifate === 0) {
          intrebari.push(a.rol === "angajat"
            ? `${esc(nume)} rămâne fără nicio firmă. Competențele se șterg și contul se dezactivează (rămâne în istoric).`
            : `${esc(nume)} rămâne fără nicio firmă. Competențele se șterg și iese din lista de procesatori (contul de administrator rămâne).`);
        }
      }
      if (!intrebari.length) { _salveazaEfectiv(); return; }
      confirmaCaseta(btnS.parentElement || btnS, intrebari.join(" ") + " Continui?", _salveazaEfectiv, { textOk: "Da, salvează" });
    };

    // [lotul 13, 675 — DS cap.1] aceleași două butoane la fiecare asistent; cel care nu se aplică stă inactiv, cu motivul (`atributeInactiv`)
    const bDez = box.querySelector("#asi-dezactiveaza");
    if (bDez) bDez.onclick = () => {
      confirmaCaseta(bDez.parentElement || bDez, `Dezactivezi ${esc(nume)}? Rămâne în istoric, dar nu mai are acces.`, async () => {
        try { await api.post(`/asistenti/${uid}/dezactiveaza`); nav.inapoi(); randeazaAsistenti(corp, nav); }
        catch { err.textContent = "Nu s-a putut dezactiva."; }
      }, { textOk: "Dezactivează" });
    };
    const bReact = box.querySelector("#asi-reactiveaza");
    if (bReact) bReact.onclick = async () => {
      try { await api.post(`/asistenti/${uid}/reactiveaza`); nav.inapoi(); randeazaAsistenti(corp, nav); }
      catch { err.textContent = "Nu s-a putut reactiva."; }
    };
  });
}

// ── NIVEL 3b: Vizualizează (read-only, activitate + patru ochi) ──
// [patch5_fereastra_completa]
async function deschideVizualizare(uid, nav) {
  const qp = (de, pana) => {
    const p = [];
    if (de) p.push("de=" + de);
    if (pana) p.push("pana=" + pana);
    return p.length ? "?" + p.join("&") : "";
  };
  const iso = (x) => dataIso(x);

  let d0;
  try { d0 = await api.get(`/asistenti/${uid}/activitate`); }
  catch { nav.deschide("Fișa asistentului", (c2) => { c2.innerHTML = '<p class="msg-eroare">Nu s-a putut încărca fișa.</p>'; }); return; }
  if (!d0.ok) return;
  const nume = [d0.actor.prenume, d0.actor.nume].filter(Boolean).join(" ") || d0.actor.email || "asistent fără nume";   // [258] nu id-ul intern

  nav.deschide(`Asistent \u2014 ${nume}`, (box) => {
    const cerereNoua = ultimaCerere();   // [C103] perioada schimbată în șir: numai calitatea ultimei perioade alese ajunge pe ecran
    async function reincarca(de, pana) {
      const actuala = cerereNoua();
      let c;
      try { c = await api.get(`/asistenti/${uid}/calitate` + qp(de, pana)); if (!actuala()) return; }
      catch { if (!actuala()) return; c = null; }
      pastreazaCampulActiv(box, () => { box.innerHTML = _asiRandeazaFereastra(d0, c); });   // [C103] data scrisă cât sosește calitatea rămâne
    }
    box.addEventListener("change", (e) => {
      const t = e.target;
      if (!(t && t.classList && (t.matches && t.matches("select[data-per]")))) return;
      const azi = new Date();
      let de = null, pana = null;
      if (t.value === "azi") { de = iso(azi); pana = iso(azi); }
      else if (t.value === "luna") { de = iso(new Date(azi.getFullYear(), azi.getMonth(), 1)); pana = iso(azi); }
      else if (t.value === "an") { de = iso(new Date(azi.getFullYear(), 0, 1)); pana = iso(azi); }
      reincarca(de, pana);
    });
    reincarca(null, null);
  });
}

// [C87.1] rolul omului, în cuvintele aplicației (nu codul din bază)
const ROL_OM = { admin_firma: "administratorul cabinetului", angajat: "asistent" };

function _asiRandeazaFereastra(d, c) {
  const cal = c && c.ok ? c : null;
  const nivel = cal ? cal.nivel : 1;
  let sem = "verde";
  if (cal && (cal.tipare || []).some((t) => t.tip === "sistematic")) sem = "rosu";
  else if (cal && (cal.tipare || []).some((t) => t.nou)) sem = "galben";

  const header = `
    <div style="display:flex;align-items:center;gap:10px;margin-bottom:14px;">
      <span class="asi-nivel-badge">Nivel ${nivel}</span>
      ${_semaforEticheta(sem)}
      <span class="tip-desc">${esc(ROL_OM[d.actor.rol] || "")}</span>
    </div>`;

  const perioada = `
    <div style="display:flex;align-items:center;gap:8px;margin-bottom:16px;">
      <span class="tip-desc">Perioada:</span>
      <select class="camp-input" data-per data-butoane="" aria-label="Perioada" style="width:auto;">
        <option value="tot">Tot</option>
        <option value="azi">Azi</option>
        <option value="luna">Luna curentă</option>
        <option value="an">Anul curent</option>
      </select>
    </div>`;

  const calitate = cal ? `
    <div class="asi-sectiune-titlu">Calitate</div>
    <div style="display:flex;gap:10px;margin:8px 0 12px;">
      <div class="asi-cal-card" style="flex:1;"><div class="asi-cal-eticheta">Pregătite</div><div class="asi-cal-cifra">${cal.pregatite}</div></div>
      <div class="asi-cal-card" style="flex:1;"><div class="asi-cal-eticheta">Aprobate</div><div class="asi-cal-cifra asi-cal-verde">${cal.aprobate}</div></div>
      <div class="asi-cal-card" style="flex:1;"><div class="asi-cal-eticheta">Respinse</div><div class="asi-cal-cifra asi-cal-rosu">${cal.respinse} \u00b7 ${cal.rata_respins}%</div></div>
    </div>
    <div class="asi-cal-rand2">
      <span>Timp mediu pregătit\u2192aprobat: <b>${cal.zile_mediu != null ? cate(cal.zile_mediu, "zi", "zile") : "\u2014"}</b></span>
      <span>Acoperire: <b>${(cal.tipuri || []).join(", ") || "\u2014"}</b></span>
    </div>` : `<p class="ecran-nota">Calitatea nu a putut fi incarcata.</p>`;

  let tipare = "";
  if (cal) {
    const lst = cal.tipare || [];
    const rows = lst.length ? lst.map((t) => {
      const bt = t.tip === "sistematic"
        ? `<span class="asi-badge asi-badge-rosu">sistematic</span>`
        : `<span class="asi-badge asi-badge-gri">accident</span>`;
      const bn = t.nou ? `<span class="asi-badge asi-badge-galben">nou</span>` : "";
      return `<div class="asi-cal-motiv"><span>${esc(t.motiv)}</span><span>${bt} ${bn} <b>${t.nr}\u00d7</b></span></div>`;
    }).join("") : `<div class="stare-goala">Nicio respingere înregistrată.</div>`;
    tipare = `<div class="asi-sectiune-titlu">Tipare sistematice și greșeli noi</div>${rows}`;
  }

  const acte = d.activitate || [];
  const alerta = d.nr_self_approval > 0
    ? `<div class="asi-alerta-rosu">\u26a0 ${cate(d.nr_self_approval, "declarație aprobată", "declarații aprobate")} de propriul preg\u0103titor (patru ochi).</div>`
    : `<div class="asi-alerta-verde">\u2713 Nicio declara\u021bie aprobat\u0103 de propriul preg\u0103titor.</div>`;
  // [lotul 13, C87.1 — „«Declarații lucrate» există, dar rândurile spun «nota · nota-143» (numărul intern), «stare: la_senior», «Acoperire:
  // nota»; titlul spune declarații, lista are note”] numele elementului și starea vin de la server în cuvintele aplicației
  const randuri = acte.length ? acte.map((c2) => {
    const roluri = [];
    if (c2.a_pregatit) roluri.push("a pregătit");
    if (c2.a_aprobat) roluri.push("a validat");
    if (c2.a_respins) roluri.push("a respins");
    const flag = c2.self_approval ? `<span class="asi-flag-rosu">și-a validat singur lucrarea</span>` : "";
    return `<div class="asi-act-rand ${c2.self_approval ? "asi-act-rosu" : ""}"><div class="asi-act-tip">${esc(c2.eticheta || "")}</div><div class="asi-act-meta">${esc(c2.firma || "o firmă care nu mai există")} \u00b7 ${roluri.join(", ")} \u00b7 ${esc(c2.stare_text || "")} ${flag}</div></div>`;
  }).join("") : `<div class="stare-goala">Nicio activitate \u00eenregistrat\u0103.</div>`;

  return `${header}${perioada}${calitate}${tipare}${alerta}<div class="asi-sectiune-titlu">Declarații și note lucrate (ultimele 200)</div><div id="asi-activitate">${randuri}</div>`;
}

/* [patch10_banner_erori] */
async function _asiBannerEchipa(corp, nav) {
  let s;
  try { s = await api.get("/asistenti/echipa/semafor"); } catch { return; }
  if (!s || !s.ok) return;
  const host = corp.querySelector("#asi-banner");
  if (!host) return;
  const cnt = s.counts || {};
  const detalii = [];
  // [pct.6, generalizat] semaforul numără TOȚI cei care lucrează declarații, inclusiv administratorul — deci
  // „persoane din echipă”, nu „asistenți” (aceeași clasă cu contorul de sus)
  if (cnt.rosu) detalii.push(`${cate(cnt.rosu, "persoană", "persoane")} din echipă cu gre\u0219eli repetate`);
  if (cnt.galben) detalii.push(`${cnt.galben} de urm\u0103rit`);
  if (cnt.verde) detalii.push(`${cnt.verde} f\u0103r\u0103 probleme`);
  const text = detalii.length ? detalii.join(" \u00b7 ") : "nicio declara\u021bie lucrat\u0103 \u00een aceast\u0103 perioad\u0103"; /* semafor_text_explicit_v1 */
  const areErori = (cnt.rosu || 0) + (cnt.galben || 0) > 0;
  // [17.5-Z6, AC927 C6] asistentul AI, separat de oameni: numărătorul și numitorul, fără procent la zero
  const ai = s.asistent_ai;
  const textAI = ai ? ` · ${esc(ai.nume)}: ${ai.validate ? `fără schimbări ${ai.fara_schimbari} din ${cate(ai.validate, "ciornă validată", "ciorne validate")}` + (ai.fara_schimbari ? ` (${ai.procent}%)` : "") : "nicio ciornă validată"}` : "";
  host.innerHTML = `
    <div class="asi-echipa-banner">
      <span class="asi-sem asi-sem-${s.culoare}"></span>
      <span class="asi-echipa-text">Calitatea echipei (${cate(s.zile, "zi", "zile")}): ${text}${textAI}</span>
      <button class="buton-secundar buton-mic" id="asi-vezi-erori"${areErori ? "" : atributeInactiv("Nicio eroare a echipei în această perioadă.")}>Vezi erorile</button>
    </div>`;
  const b = host.querySelector("#asi-vezi-erori");
  if (b) b.onclick = () => deschideEchipaErori(nav);
}

async function deschideEchipaErori(nav) {
  let d;
  try { d = await api.get("/asistenti/echipa/erori"); }
  catch { nav.deschide("Erori echipă", (c2) => { c2.innerHTML = '<p class="msg-eroare">Nu s-au putut încărca erorile.</p>'; }); return; }
  if (!d.ok) return;
  nav.deschide("Erori — echipa", (box) => {
    const lst = d.asistenti || [];
    if (!lst.length) {
      box.innerHTML = `<div class="asi-alerta-verde">✓ Nicio respingere \u00een ${d.zile === 1 ? "ultima zi" : "ultimele " + cate(d.zile, "zi", "zile")}.</div>`;
      return;
    }
    const carduri = lst.map((a) => {
      const tipare = (a.tipare || []).map((t) => {
        const bt = t.tip === "sistematic"
          ? `<span class="asi-badge asi-badge-rosu">sistematic</span>`
          : `<span class="asi-badge asi-badge-gri">accident</span>`;
        const bn = t.nou ? `<span class="asi-badge asi-badge-galben">nou</span>` : "";
        return `<div class="asi-cal-motiv"><span>${esc(t.motiv)}</span><span>${bt} ${bn} <b>${t.nr}×</b></span></div>`;
      }).join("");
      return `
        <div class="val-card" style="display:block;">
          <div style="display:flex;align-items:center;gap:10px;margin-bottom:8px;">
            ${_semaforEticheta(a.culoare)}
            <b>${esc(a.nume)}</b>
            <span class="tip-desc">${cate(a.respinse, "respinsă", "respinse")} · ${a.rata}%</span>
          </div>
          ${tipare}
        </div>`;
    }).join("");
    box.innerHTML = `<p class="mig-intro">Cine a produs respingeri în ${d.zile === 1 ? "ultima zi" : "ultimele " + cate(d.zile, "zi", "zile")}, sortat după volum.</p>${carduri}`;
  });
}

// audit_cab_lot1_v1

// audit_cab_lot2_v1

function formularInvitatie(corp, nav, confirma) {
  corp.innerHTML = `<h2 class="pf-titlu">Adaugă asistent ${semnAjutor("F006")}</h2>
    <div id="asi-adauga-form" style="margin-bottom:14px">
      <div class="camp" style="margin-bottom:10px"><label for="asi-email" class="camp-eticheta">Email asistent<span class="oblig">*</span></label>
        <input class="camp-input" id="asi-email" type="email" required placeholder="asistent@cabinet.ro" autocomplete="off" data-bwignore="true"></div>
      <div class="camp" style="margin-bottom:10px"><label for="asi-nume" class="camp-eticheta">Nume (op\u021bional)</label>
        <input class="camp-input" id="asi-nume" autocomplete="off"></div>
      <label class="set-bifa" style="margin-bottom:6px"><input type="checkbox" id="asi-pregati" checked> <span>Poate pregăti (munca curentă pe firmele alocate)</span></label>
      <label class="set-bifa" style="margin-bottom:6px"><input type="checkbox" id="asi-valida"> <span>Poate valida (Nivel 2)</span></label>
      <label class="set-bifa" style="margin-bottom:10px"><input type="checkbox" id="asi-depune"> <span>Poate depune (trimite declarațiile la ANAF)</span></label>
      <fieldset class="camp" id="asi-firme-noi" style="border:0;padding:0;margin:0 0 10px"><legend class="camp-eticheta">Firmele pe care le lucrează (colegul vede numai firmele bifate)</legend>
        <div id="asi-firme-noi-lista"><span class="ecran-nota">Se încarcă firmele…</span></div></fieldset>
      <button class="buton-primar" id="asi-trimite" data-actiune-principala data-actiune="POST /asistenti">Trimite invita\u021bia</button>
      <p id="asi-adauga-msg" style="margin:8px 0 0"></p>
    </div>
`;
  // [deficiența 319] firmele cabinetului, de bifat din invitație (aceeași listă ca la „Selectează firme” pe ecranul colegului)
  async function firmeNoi() {
    const z = corp.querySelector("#asi-firme-noi-lista");
    if (z.dataset.incarcat) return;
    try {
      const t = ((await api.get("/tenants")).tenants || []);
      z.innerHTML = t.length ? t.map((x) => `<label class="set-bifa" style="display:block"><input type="checkbox" class="asi-firma-noua" value="${x.id}"> <span>${esc(x.nume || "Firma " + x.id)}</span></label>`).join("")
        : `<span class="ecran-nota">Cabinetul n-are încă firme: adaugă întâi firma (Firme → Adaugă firmă), apoi invită colegul și bifează-i firmele.</span>`;   // [487] fără firme nu se invită
      z.dataset.incarcat = "1";
    } catch (e) { z.innerHTML = `<span class="ecran-nota pe-randuri">${esc((e && e.mesaj) || "Firmele nu s-au putut încărca: le aloci după invitație, din ecranul colegului.")}</span>`; }
  }
  const campEmail = corp.querySelector("#asi-email");
  const trimite = corp.querySelector("#asi-trimite");
  const actualizeaza = () => {
    if (campEmail.validity.valid) activ(trimite);
    else inactiv(trimite, "Completează o adresă de email validă.");
  };
  campEmail.addEventListener("input", actualizeaza);
  actualizeaza();
  firmeNoi();
  corp.querySelector("#asi-trimite").addEventListener("click", async () => {
    const msg = corp.querySelector("#asi-adauga-msg");
    const email = corp.querySelector("#asi-email").value.trim();
    curataEroriCamp(corp);
    if (!campEmail.validity.valid) { focusFaraSalt(campEmail); return; }
    try {
      // [drepturi_rol 04.10.2026] „Poate pregăti” e trimis explicit: până azi invitația nu-l dădea niciodată, iar
      // asistentul nou ieșea fără niciun drept (ecranul îi spunea totuși „Nivel 1”)
      const r = await api.post("/asistenti", { email, nume: corp.querySelector("#asi-nume").value.trim(),
        poate_pregati: corp.querySelector("#asi-pregati").checked,
        poate_valida: corp.querySelector("#asi-valida").checked,
        poate_depune: corp.querySelector("#asi-depune").checked,
        firme: [...corp.querySelectorAll(".asi-firma-noua:checked")].map((c) => Number(c.value)) });
      // [418c / 410, DS cap.27] lista se reface ACUM, iar confirmarea stă deasupra ei (înainte se redesena după 0,9 s și o ștergea)
      await confirma(r || {}, email);
    } catch (e) {
      // [comanda Costin 04.10.2026 pct.3] adresa cu alt rol: refuzul numit stă pe câmpul de email
      let peCamp = false;
      // [487] invitația fără firme: refuzul stă sub lista firmelor (`camp` = `firme`)
      const CAMPURI = { email: "asi-email", firme: "asi-firme-noi" };
      (e.erori_campuri || []).forEach((c) => { if (CAMPURI[c.camp] && eroareCamp(corp, CAMPURI[c.camp], c.mesaj)) peCamp = true; });
      // motivul o singură dată: pe câmp; aici doar ce s-a întâmplat
      if (!peCamp) arataMesaj(msg, e.mesaj || e.message, "eroare");
    }
  });
}
