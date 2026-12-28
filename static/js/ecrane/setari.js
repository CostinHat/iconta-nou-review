// setari.js — Ecran Setari cont: meniu cu sectiuni; fiecare se deschide doar la selectie.
import { api, esc, confirmaCaseta, arataMesaj, arataRefuzul, dataRo, semnAjutor, semnAjutorGrup, descarca, refuzPeRand, cate, eroareCamp, aduInVedere, atributeInactiv } from "../api.js?v=4380f82fc7";
import { sesiune } from "../sesiune.js?v=6c87afbac5";
import { cardRezumat } from "../ds_piese.js?v=4a0c9a5450";   // [17.5-Q6, 867] sumarul firmelor fără drept în SPV
import { ecranSuport } from "./suport_ecran.js?v=270d0a187d";   // [17.5-Z25, AC1034]
import { ecranAbonament } from "./abonament_ecran.js?v=a6b281b4e7";   // [17.5-Z25, AC1031]
import { panouIntocmitor } from "./intocmitor_bilant.js?v=5d705395fe";   // [lotul 11, decizia 10.3] întocmitorul bilanțului, sub Date cabinet

export async function randeazaSetari(corp, nav) {
  const u = sesiune.user() || {};
  const eAdmin = u.rol === "admin_firma" || u.rol === "superadmin";

  function randeazaMeniu() {
    nav.setInapoi(undefined);
    // [lotul 17.2] cele opt intrări în trei secțiuni statice; secțiunea fără nicio intrare vizibilă nu se desenează
    const sectiuni = [
      { titlu: "Contul meu", itemi: [
        { cheie: "profil", titlu: "Date profil" },
        { cheie: "parola", titlu: "Schimbă parola" },
        ...(["admin_firma", "angajat", "superadmin"].includes(u.rol)
          ? [{ cheie: "factor", titlu: "Autentificare în doi pași" }] : []),
        { cheie: "notificari", titlu: "Notificări" },   // [17.10.2026, lotul 7 pct.2.2]
      ] },
      { titlu: "Cabinet", itemi: eAdmin ? [
        { cheie: "cabinet", titlu: "Date cabinet" },
        ...(u.rol === "admin_firma" ? [{ cheie: "abonament", titlu: "Abonament" }, { cheie: "suport", titlu: "Acces suport" }] : []),   // [17.5-Z25, AC1031]
        { cheie: "competente", titlu: "Ce pot face" },
        { cheie: "gdpr", titlu: "Datele cabinetului (GDPR)" },
      ] : [] },
      { titlu: "Conexiuni", itemi: eAdmin ? [
        { cheie: "chei", titlu: "Chei API" },
        { cheie: "spv", titlu: "Conectare SPV" },
      ] : [] },
    ].filter((sec) => sec.itemi.length);
    corp.innerHTML = `
      <h2 class="pf-titlu">Setări cont ${semnAjutor("F270")}</h2>
      <p class="mig-intro">Datele contului tău și setările cabinetului.</p>
      ${sectiuni.map(() => `<h3 class="pf-subtitlu ds-grup-titlu"></h3><div class="set-meniu"></div>`).join("")}
    `;
    const titluri = corp.querySelectorAll("h3.ds-grup-titlu");
    const meniuri = corp.querySelectorAll(".set-meniu");
    sectiuni.forEach((sec, i) => {
      titluri[i].textContent = sec.titlu;
      sec.itemi.forEach((it) => {
        const b = document.createElement("button");
        b.className = "acces-card meniu-card";
        b.textContent = it.titlu;
        if (it.cheie === "factor") b.id = "set-factor-card";
        b.addEventListener("click", () => nav.mergi(it.titlu, (c) => { corp = c; deschide(it.cheie); }));  // faza_b2_traseu_v1
        meniuri[i].appendChild(b);
      });
    });
  }

  function deschide(cheie) {
    if (cheie === "cabinet") randeazaCabinet();
    else if (cheie === "abonament") ecranAbonament(corp);
    else if (cheie === "suport") ecranSuport(corp, nav);
    else if (cheie === "competente") randeazaCompetente();
    else if (cheie === "chei") randeazaChei();
    else if (cheie === "spv") randeazaSPV();
    else if (cheie === "gdpr") randeazaGDPR();
    else if (cheie === "profil") randeazaProfil();
    else if (cheie === "parola") randeazaParola();
    else if (cheie === "factor") sectiuneFactor(corp);
    else if (cheie === "notificari") panouNotificari(corp);
  }

  function butonInapoi() { return ""; }
  function legaInapoi() {}

  async function randeazaCabinet() {
    corp.innerHTML = butonInapoi() + '<p class="ecran-nota">Se încarcă...</p>';
    legaInapoi();
    let cab = null;
    try { const r = await api.get("/eu/cabinet"); if (r && r.ok) cab = r.cabinet; } catch {}
    corp.innerHTML = butonInapoi() + `
      <div class="panou">
        <h2 class="pf-titlu">Date cabinet</h2>
        <label class="camp">
          <span class="camp-eticheta">Nume cabinet</span>
          <input id="set-cab-nume" class="camp-input" type="text" value="${esc(cab && cab.nume)}">
        </label>
        <label class="camp">
          <span class="camp-eticheta">CUI</span>
          <input id="set-cab-cui" class="camp-input" type="text" value="${esc(cab && cab.cui)}">
        </label>
        <button class="buton-primar" id="set-salveaza-cabinet" data-actiune="POST /eu/cabinet">Salveaz\u0103 datele cabinetului</button>
        <div class="" id="set-msg-cabinet"></div>
      </div>
      <div class="panou" id="set-intocmitor"></div>`;
    legaInapoi();
    panouIntocmitor(corp.querySelector("#set-intocmitor"));
    corp.querySelector("#set-salveaza-cabinet").addEventListener("click", async () => {
      const msg = corp.querySelector("#set-msg-cabinet");
      const nume = corp.querySelector("#set-cab-nume").value.trim();
      const cui = corp.querySelector("#set-cab-cui").value.trim();
      arataMesaj(msg, "Se salvează...", "info");
      try {
        const r = await api.post("/eu/cabinet", { nume, cui });
        if (r && r.ok && r.cabinet) {
          const us = sesiune.user() || {};
          us.nume_firma = r.cabinet.nume;
          sesiune.intra(sesiune.token(), us);
          arataMesaj(msg, "Date cabinet salvate.", "ok");
        } else { arataMesaj(msg, "Nu s-a putut salva.", "eroare"); }
      } catch (e) {
        // [lotul 10, C73 / U3] refuzul numit al serverului (CUI-ul altui cabinet, 422 cu erori_campuri), lângă câmp și sub buton
        const peCui = ((e && e.erori_campuri) || []).find((x) => x.camp === "cui");
        if (peCui) eroareCamp(corp, "set-cab-cui", peCui.mesaj);
        arataMesaj(msg, (e && e.mesaj) || "Eroare la salvare.", "eroare");
      }
    });
  }

  async function randeazaCompetente() {
    corp.innerHTML = butonInapoi() + '<p class="ecran-nota">Se încarcă...</p>';
    legaInapoi();
    let comp = null;
    try { const rc = await api.get("/eu/competente"); if (rc && rc.ok) comp = rc; } catch {}
    const c = comp || {};
    const b = (k) => c[k] ? "checked" : "";
    corp.innerHTML = butonInapoi() + `
      <div class="panou">
        <h2 class="pf-titlu">Ce pot face</h2>
        <p class="ecran-nota">Alege ce poți face în fluxul de declarații. Le poți lăsa nebifate dacă procesarea o fac asistenții.</p>
        <label class="set-bifa"><input type="checkbox" id="cmp-preg" ${b("poate_pregati")}> <span>Pot pregăti declarații</span></label>
        <label class="set-bifa"><input type="checkbox" id="cmp-val" ${b("poate_valida")}> <span>Pot valida declarații</span></label>
        <label class="set-bifa"><input type="checkbox" id="cmp-dep" ${b("poate_depune")}> <span>Pot depune declarații</span></label>
        <button class="buton-primar" id="set-salveaza-compet" data-actiune="POST /eu/competente">Salveaz\u0103 competen\u021bele</button>
        <div class="" id="set-msg-compet"></div>
      </div>`;
    legaInapoi();
    const btnCmp = corp.querySelector("#set-salveaza-compet");
    btnCmp.addEventListener("click", async () => {
      const msg = corp.querySelector("#set-msg-compet");
      const preg = corp.querySelector("#cmp-preg").checked;
      const val = corp.querySelector("#cmp-val").checked;
      const dep = corp.querySelector("#cmp-dep").checked;
      arataMesaj(msg, "Se salvează...", "info");
      btnCmp.disabled = true;
      try {
        const r = await api.post("/eu/competente", { poate_pregati: preg, poate_valida: val, poate_depune: dep });
        if (r && r.ok) {
          sesiune.actualizeazaUser({ poate_pregati: r.poate_pregati, poate_valida: r.poate_valida, poate_depune: r.poate_depune });
          arataMesaj(msg, "Competențe salvate.", "ok");
        } else { arataMesaj(msg, "Nu s-a putut salva.", "eroare"); }
      } catch (e) { arataMesaj(msg, (e && e.mesaj) || "Eroare la salvare.", "eroare"); }
      btnCmp.disabled = false;
    });
  }

  function randeazaChei() {
    corp.innerHTML = butonInapoi() + `
      <div class="panou">
        <h2 class="pf-titlu">Chei API <span class="semne-ajutor">${semnAjutorGrup(["F005", "F114"], "Chei API")}</span></h2>
        <p class="mig-intro">Pentru conectarea altor aplicații la datele cabinetului. Cheia se afișează o singură dată.</p>
        <div id="set-chei-lista" data-actiune="GET /cabinet/api-chei"><p class="ecran-nota">Se încarcă...</p></div>
      <button type="button" class="buton-secundar ds-selectie" aria-expanded="false" aria-controls="zona-cheie" data-selectie="cheie" data-fara-actiune="arată formularul la cerere">Adaugă cheie API</button>
      <div id="zona-cheie" data-formular-ds hidden>
        <label class="camp-eticheta" for="set-cheie-nume">Nume cheie</label>
        <input id="set-cheie-nume" class="camp-input" type="text" placeholder="ex: integrare CRM">
        <button class="buton-primar" id="set-cheie-noua" data-actiune="POST /cabinet/api-chei">Generează cheie nouă</button>
        <div class="" id="set-msg-chei"></div>
      </div>
      </div>`;
    legaInapoi();
    _initChei(corp);
  }

  async function randeazaSPV() {
    corp.innerHTML = butonInapoi() + '<div id="spv-panou"></div>';
    legaInapoi();
    await panouConectareSPV(corp.querySelector("#spv-panou"));
  }

  async function randeazaGDPR() {
    corp.innerHTML = butonInapoi() + '<p class="ecran-nota">Se încarcă...</p>';
    legaInapoi();
    let cab = null;
    try { const r = await api.get("/eu/cabinet"); if (r && r.ok) cab = r.cabinet; } catch {}
    const numeCab = ((cab && cab.nume) || "").trim();
    corp.innerHTML = butonInapoi() + `
      <div class="panou">
        <div class="cap-titlu">Export date cabinet <span class="semne-ajutor">${semnAjutorGrup(["F199", "F204"], "Export date cabinet")}</span></div>
        <p class="ecran-nota">Descarci o arhivă ZIP cu toate datele cabinetului: firmele, utilizatorii, facturile, documentele contabile, jurnalul de audit și fișierele atașate (poze bonuri, e-Factură). Format: fișiere JSON per tabelă + fișierele originale. Îți exerciți dreptul la portabilitate (GDPR art. 20), oricând, fără intervenția noastră.</p>
        <div class="caseta-atentie"><div class="ca-mesaj">Arhiva conține date personale (ale clienților, salariaților și partenerilor). Păstreaz-o în siguranță și nu o distribui.</div></div>
        <button class="buton-primar" id="gdpr-export" data-actiune="GET /gdpr/export-cabinet">Descarcă arhiva cabinetului</button>
        <div class="" id="gdpr-export-msg"></div>
      </div>

      <button type="button" class="buton-secundar ds-selectie" aria-expanded="false" aria-controls="zona-gdpr" data-selectie="gdpr" data-fara-actiune="arată formularul la cerere">Solicită ștergerea contului</button>
      <div id="zona-gdpr" data-formular-ds hidden>
      <div class="panou" style="margin-top:16px">
        <div class="cap-titlu">Cerere de ștergere cont ${semnAjutor("F205")}</div>
        <div class="caseta-atentie"><div class="ca-mesaj">
          <b>Ștergerea este ireversibilă.</b> Se șterg definitiv toate firmele cabinetului, utilizatorii, facturile, declarațiile, documentele și fișierele — prin distrugerea completă a bazei de date a cabinetului.<br>
          <b>Ce nu se poate șterge imediat:</b> copiile de siguranță (backup) rămân până la 30 de zile, apoi se suprascriu automat. Ștergerea selectivă dintr-un backup nu e posibilă tehnic.<br>
          Nu se șterge nimic acum. Depui o cerere; o executăm noi manual, după verificare.
        </div></div>
        <div class="caseta-info"><span class="ci-mesaj">Îți răspundem în cel mult 5 zile lucrătoare de la depunere. Termenul legal maxim de răspuns este de 30 de zile (GDPR art. 12).</span></div>
        <label class="camp">
          <span class="camp-eticheta">Motivul cererii (opțional)</span>
          <textarea id="gdpr-motiv" class="camp-input" rows="2" placeholder="ex: încetăm activitatea"></textarea>
        </label>
        <label class="camp">
          <span class="camp-eticheta">Pentru confirmare, retastează denumirea exactă a cabinetului: <b>${esc(numeCab)}</b></span>
          <input id="gdpr-confirm" class="camp-input" type="text" autocomplete="off" placeholder="Denumirea cabinetului">
        </label>
        <button class="buton-sters" id="gdpr-cere" data-actiune="POST /gdpr/cerere-stergere" disabled>Trimite cererea de ștergere</button>
        <div class="" id="gdpr-cere-msg"></div>
      </div></div>`;
    legaInapoi();

    const btnEx = corp.querySelector("#gdpr-export");
    btnEx.addEventListener("click", async () => {
      const msg = corp.querySelector("#gdpr-export-msg");
      const txt = btnEx.textContent;
      btnEx.disabled = true; btnEx.textContent = "Se pregătește arhiva…";
      arataMesaj(msg, "Se generează arhiva. Poate dura până la un minut pentru cabinete mari.", "info");
      try {
        await descarca("/gdpr/export-cabinet", "export-cabinet.zip");
        arataMesaj(msg, "Arhivă descărcată. Verifică folderul de descărcări.", "ok");
      } catch (e) { arataMesaj(msg, (e && (e.mesaj || e.message)) || "eroare", "eroare"); }   // [R131]
      btnEx.disabled = false; btnEx.textContent = txt;
    });

    const inp = corp.querySelector("#gdpr-confirm");
    const btnCe = corp.querySelector("#gdpr-cere");
    inp.addEventListener("input", () => { btnCe.disabled = inp.value.trim() !== numeCab || !numeCab; });
    btnCe.addEventListener("click", () => {
      const msg = corp.querySelector("#gdpr-cere-msg");
      confirmaCaseta(btnCe, "Trimiți cererea de ștergere a cabinetului? Datele vor fi șterse definitiv de echipa iConta.eu după verificare.", async () => {
        btnCe.disabled = true;
        arataMesaj(msg, "Se trimite cererea…", "info");
        try {
          const r = await api.post("/gdpr/cerere-stergere", { confirmare_nume: inp.value.trim(), motiv: corp.querySelector("#gdpr-motiv").value.trim() || null });
          if (r && r.ok) {
            arataMesaj(msg, "Cerere înregistrată. Îți răspundem în cel mult 5 zile lucrătoare.", "ok");   // [258] fără id-ul intern
          } else { arataMesaj(msg, "Nu s-a putut înregistra cererea.", "eroare"); btnCe.disabled = false; }
        } catch (e) { arataMesaj(msg, e.mesaj || "Eroare la trimiterea cererii.", "eroare"); btnCe.disabled = false; }
      }, { textOk: "Trimite cererea" });
    });
  }

  function randeazaProfil() {
    corp.innerHTML = butonInapoi() + `
      <div class="panou">
        <h2 class="pf-titlu">Date profil ${semnAjutor("F008")}</h2>
        <p class="camp-ajutor" id="set-cod-operator" hidden></p>
        <label class="camp">
          <span class="camp-eticheta">Nume</span>
          <input id="set-nume" class="camp-input" type="text" value="${esc(u.nume)}">
        </label>
        <label class="camp">
          <span class="camp-eticheta">Prenume</span>
          <input id="set-prenume" class="camp-input" type="text" value="${esc(u.prenume)}">
        </label>
        <button class="buton-primar" id="set-salveaza-profil">Salveaz\u0103 profilul</button>
        <div class="" id="set-msg-profil"></div>
      </div>`;
    legaInapoi();
    // [17.5-L2, AC456] codul permanent al operatorului: numai de citit (nu e parolă, nu dă acces; apare în jurnalul acțiunilor)
    api.get("/cod-operator").then((r) => {
      const z = corp.querySelector("#set-cod-operator");
      if (!z || !r || !r.cod) return;
      z.textContent = `Codul tău de operator: ${r.cod}. Apare în jurnalul acțiunilor în locul numelui; nu e parolă și nu dă acces.`;
      z.hidden = false;
    }).catch(() => {});
    corp.querySelector("#set-salveaza-profil").addEventListener("click", async () => {
      const msg = corp.querySelector("#set-msg-profil");
      const nume = corp.querySelector("#set-nume").value.trim();
      const prenume = corp.querySelector("#set-prenume").value.trim();
      arataMesaj(msg, "Se salvează...", "info");
      try {
        const r = await api.post("/eu/profil", { nume, prenume });
        if (r && r.ok && r.user) {
          sesiune.intra(sesiune.token(), r.user);
          arataMesaj(msg, "Profil salvat.", "ok");
        } else { arataMesaj(msg, "Nu s-a putut salva.", "eroare"); }
      } catch (e) { arataMesaj(msg, (e && e.mesaj) || "Eroare la salvare.", "eroare"); }
    });
  }

  function randeazaParola() {
    corp.innerHTML = butonInapoi() + `
      <div class="panou">
        <h2 class="pf-titlu">Schimbă parola</h2>
        <label class="camp">
          <span class="camp-eticheta">Parola actuala</span>
          <input id="set-pv" class="camp-input" type="password" autocomplete="current-password">
        </label>
        <label class="camp">
          <span class="camp-eticheta">Parola nouă (min 8 caractere)</span>
          <input id="set-pn" class="camp-input" type="password" autocomplete="new-password">
        </label>
        <label class="camp">
          <span class="camp-eticheta">Confirmă parola nouă</span>
          <input id="set-pc" class="camp-input" type="password" autocomplete="new-password">
        </label>
        <button class="buton-primar" id="set-schimba-parola">Schimbă parola</button>
        <div class="" id="set-msg-parola"></div>
      </div>`;
    legaInapoi();
    corp.querySelector("#set-schimba-parola").addEventListener("click", async () => {
      const msg = corp.querySelector("#set-msg-parola");
      const pv = corp.querySelector("#set-pv").value;
      const pn = corp.querySelector("#set-pn").value;
      const pc = corp.querySelector("#set-pc").value;
      if (pn.length < 8) { arataMesaj(msg, "Parola nouă trebuie să aibă minim 8 caractere.", "eroare"); return; }
      if (pn !== pc) { arataMesaj(msg, "Parolele nu coincid.", "eroare"); return; }
      arataMesaj(msg, "Se schimbă parola…", "info");
      try {
        await api.post("/eu/schimba-parola", { parola_veche: pv, parola_noua: pn });
        arataMesaj(msg, "Parolă schimbată cu succes.", "ok");
        corp.querySelector("#set-pv").value = "";
        corp.querySelector("#set-pn").value = "";
        corp.querySelector("#set-pc").value = "";
      } catch (e) { arataMesaj(msg, (e && e.mesaj) || "Parola actuală greșită sau eroare.", "eroare"); }
    });
  }

  randeazaMeniu();
}


// ---------- CHEI API ----------
async function _incarcaChei(corp) {
  const zona = corp.querySelector("#set-chei-lista");
  if (!zona) return;
  let chei = [];
  try { const r = await api.get("/cabinet/api-chei"); chei = (r && r.chei) || []; } catch { zona.innerHTML = `<p class="ecran-nota">Nu s-au putut încărca cheile API.</p>`; return; }
  if (!chei.length) { zona.innerHTML = `<div class="stare-goala">Nicio cheie generată încă.</div>`; return; }
  // [lotul 13, deficiența 564: „lista nu arată ultima folosire (promisă în descriere)”] fiecare rând spune când a fost creată cheia și
  // când a deschis ultima dată datele (sau că n-a fost folosită încă), cu data în forma aplicației (DS cap.4, `dataRo`), nu ISO.
  // [674, clasă DS: „Orice acțiune e un buton, nu text pe care se dă click”] „Revocă” e buton (`.buton-sters buton-mic`, DS cap.1:
  // „Ștergere/revocare/distructiv”); cheia revocată rămâne în listă, cu starea ei, fără acțiune.
  zona.innerHTML = chei.map((c) => `
    <div class="pf-frand" data-cheie-id="${c.id}">
      <div class="pf-frand-text">
        <div class="pf-frand-nume">${esc(c.nume) || "—"} · <code>${esc(c.prefix)}…</code></div>
        <div class="pf-frand-sub">${c.activ ? "activă" : "revocată"}${c.creat_la ? " · creată " + dataRo(c.creat_la, "cu_ora") : ""} · ${c.ultima_folosire ? "folosită ultima dată " + dataRo(c.ultima_folosire, "cu_ora") : "nefolosită încă"}</div>
      </div>
      <button type="button" class="buton-sters buton-mic set-cheie-revoca" data-actiune="DELETE /cabinet/api-chei/{kid}" data-id="${c.id}"${c.activ ? "" : atributeInactiv("Cheia e deja revocată.")}>Revocă</button>
    </div>`).join("");
  zona.querySelectorAll(".set-cheie-revoca").forEach((b) => b.addEventListener("click", () => {
    confirmaCaseta(b.closest(".pf-frand") || b, "Revoci cheia? Aplicațiile care o folosesc nu vor mai avea acces.", async () => {
      try {
        await api.del(`/cabinet/api-chei/${b.dataset.id}`);
        // [564: „cheia completă rămâne afișată și după revocare”] cheia arătată la creare dispare odată cu revocarea ei
        const msg = corp.querySelector("#set-msg-chei");
        if (msg && msg.dataset.cheieId === String(b.dataset.id)) { msg.innerHTML = ""; msg.className = ""; delete msg.dataset.cheieId; }
        _incarcaChei(corp);
      }
      catch (e) {
        refuzPeRand(b, e.mesaj || "Nu s-a putut revoca cheia.");
      }
    }, { textOk: "Revocă" });
  }));
}

function _initChei(corp) {
  const btn = corp.querySelector("#set-cheie-noua");
  if (!btn) return;
  _incarcaChei(corp);
  btn.addEventListener("click", async () => {
    const msg = corp.querySelector("#set-msg-chei");
    const nume = corp.querySelector("#set-cheie-nume").value.trim() || null;
    try {
      const r = await api.post("/cabinet/api-chei", { nume });
      // [lotul 12, 45] mesajul cu cheia (HTML: cheia se copiază din <code>) e un mesaj de după buton: zonă de mesaj + adus în vedere,
      // ca orice mesaj din `arataMesaj` (o zonă fără clasă, scrisă direct, rămânea sub marginea ecranului)
      msg.className = "msg-ok";
      // [564: „lipsește butonul Copiază”] cheia se copiază cu un buton (clipboard, ca „Copiază tot” din Suport), nu numai prin selecție
      msg.innerHTML = `Cheia ta (copiaz-o acum: nu se mai afișează):<br><code id="set-cheie-text" style="user-select:all;word-break:break-all">${esc(r.cheie)}</code>
        <div><button type="button" class="buton-secundar buton-mic" id="set-cheie-copiaza" data-fara-actiune>Copiază</button></div>`;
      msg.dataset.cheieId = String(r.id);
      const bc = msg.querySelector("#set-cheie-copiaza");
      bc.addEventListener("click", () => {
        navigator.clipboard.writeText(r.cheie).then(() => { bc.textContent = "Copiată"; setTimeout(() => { bc.textContent = "Copiază"; }, 1400); })
          .catch(() => { bc.textContent = "Selectează cheia și copiaz-o"; });
      });
      corp.querySelector("#set-cheie-nume").value = "";
      // [lotul 12, 45] lista cheilor (deasupra mesajului) se reîncarcă ÎNTÂI: altfel rândul cheii noi împingea mesajul sub margine după ce
      // fusese adus în vedere (cu multe chei, cu zeci de pixeli)
      await _incarcaChei(corp);
      aduInVedere(msg);
    } catch (e) {
      arataMesaj(msg, e.mesaj || e.message || "eroare", "eroare");
    }
  });
}

// audit_cab_lot1_v1

// faza_b2_traseu_v1

// [deficiența 289a/b] Panoul „Conectare SPV” — din Setări cont și din orice refuz / stare care trimite aici (`ecran_destinatie.ECRANE`).
// Certificatul se arată prin emitentul lui (claim-ul `issuer` din tokenul ANAF), nu prin seria hexazecimală; titularul nu e în token
// (ANAF nu-l trimite) — se spune. Conectarea o face administratorul cabinetului; ceilalți văd starea și cui să-i ceară.
// [17.10.2026, lotul 7 pct.2.2, comanda Costin verbatim în DECIZII] „în Setări cont, fiecare utilizator își pune numărul și alege
// WhatsApp sau email (implicit email). WhatsApp se activează numai după confirmarea numărului printr-un cod trimis pe WhatsApp și bifa
// de acord pentru mesaje.” Ordinea pe ecran = ordinea serverului (`core/uc_cont_notificari.py`): numărul, acordul + codul, confirmarea,
// canalul. Opțiunea WhatsApp e inactivă până la confirmare și acord, cu motivul lângă ea. Superadminul îl deschide din cardul lui.
// [comanda Costin 17.10.2026 7.2 pct.2] „titlul din Notificări rămâne o singură dată, în corpul ferestrei, ca la celelalte ecrane”: fiecare
// ecran din Setări cont își scrie titlul ca <h2 class="pf-titlu"> în corp (navigatorul nu-l mai adaugă a doua oară); era și titlul pus
// de navigator, și „cap-titlu” în panou. Aceeași clasă pe toate cele șapte ecrane ale meniului.
export async function panouNotificari(zona, opt = {}) {
  zona.innerHTML = '<p class="ecran-nota">Se încarcă...</p>';
  let st = null;
  try { st = await api.get("/eu/notificari"); } catch (e) { zona.innerHTML = ""; arataMesaj(zona, e.mesaj || "Setările notificărilor nu s-au putut citi.", "eroare"); return; }
  const deschis = (st) => st.whatsapp_disponibil && st.telefon && st.confirmat && st.acord;
  // [deficiențele 335 + 336, 18.10.2026] de ce WhatsApp nu e ales: întâi pentru că nu trimite încă (atunci nici codul nu se oferă), apoi
  // numărul / confirmarea / acordul. Același motiv sub listă și în mesajul de după salvare.
  const motivWa = (s) => (deschis(s) ? "" : !s.whatsapp_disponibil ? (s.whatsapp_motiv || "")
    : !s.telefon ? "WhatsApp: salvează întâi numărul, apoi confirmă-l din WhatsApp."
    : !s.confirmat ? "WhatsApp: numărul nu e confirmat încă — apasă «Confirmă din WhatsApp»."
    : "WhatsApp: bifează acordul pentru mesaje.");
  zona.innerHTML = `
    <div class="panou" data-zona-derulare>
      <h2 class="pf-titlu">Notificări</h2><div class="semne-ajutor">${semnAjutorGrup(["F257", "F261"], "Notificări")}</div>
      <p class="ecran-nota">${st.doar_email ? "Notificările selectate din clopoțel îți vin și pe email." : "Notificările din clopoțel îți vin și pe canalul ales aici. Pe WhatsApp primești un mesaj scurt, fără date fiscale, cu linkul spre aplicație. Confirmarea contului, resetarea parolei și linkul de logare vin mereu pe email."}</p>
      <label class="camp">
        <span class="camp-eticheta">Telefon</span>
        <span class="camp-ajutor">Cu prefixul țării (+40 7xx xxx xxx) sau ca număr românesc (07xx xxx xxx).</span>
        <input id="not-telefon" class="camp-input" type="tel" autocomplete="tel" value="${esc(st.telefon || "")}">
      </label>
      <div><button class="buton-secundar" id="not-salveaza-telefon">Salvează numărul</button></div>
      <div id="not-msg-telefon"></div>
      <div id="not-stare-telefon" class="ecran-nota"></div>
      <div id="not-avert-telefon" class="caseta-atentie" hidden><div class="ca-mesaj"></div></div>
      <div id="not-confirmare">
        <label class="set-bifa"><input type="checkbox" id="not-acord"${st.acord ? " checked" : ""}> <span>Sunt de acord să primesc mesaje de la iConta.eu pe WhatsApp (${esc(st.numar_iconta)}), la numărul de mai sus.</span></label>
        <button type="button" class="buton-secundar" id="not-cere-cod" data-actiune="POST /eu/telefon/cod">Confirmă din WhatsApp</button>
        <p class="ecran-nota" id="not-pas" role="status"></p>
      </div>
      <label class="camp">
        <span class="camp-eticheta">Primește notificările pe</span>
        <select id="not-canal" class="camp-input" data-butoane="">
          <option value="email">Email</option>
          <option value="whatsapp">WhatsApp</option>
        </select>
      </label>
      <div id="not-motiv-canal" class="ecran-nota"></div>
      <div id="not-tipuri"></div>
      <button class="buton-primar" id="not-salveaza-canal" data-actiune-principala>Salvează</button>
      <div id="not-msg"></div>
    </div>`;
  // [deficiența 320, comanda Costin 17.10.2026 7.2] toate tipurile care te privesc, grupate, cu un rând despre ce face aplicația la
  // fiecare; termenele și validările vin bifate din oficiu; emailurile contului nu sunt în listă și pleacă mereu (nota de sub listă)
  const zTip = zona.querySelector("#not-tipuri");
  zTip.innerHTML = (st.grupuri || []).length ? `<fieldset class="camp not-tipuri" style="border:0;padding:0;margin:12px 0 8px">
      <legend class="camp-eticheta">Ce primești pe canalul ales</legend>
      ${st.grupuri.map((g) => `<div class="not-grup"><div class="cf-grup-titlu">${esc(g.grup)}</div>
        ${g.tipuri.map((t) => `<label class="set-bifa not-tip"><input type="checkbox" data-tip="${esc(t.cheie)}"${t.bifat ? " checked" : ""}>
          <span><b>${esc(t.eticheta.charAt(0).toUpperCase() + t.eticheta.slice(1))}</b><br><span class="ecran-nota">${esc(t.rand)}</span></span></label>`).join("")}</div>`).join("")}
      <p class="ecran-nota">${esc(st.nota_emailuri_cont || "")}</p>
      ${st.nota_sinteza ? `<p class="ecran-nota" id="not-nota-sinteza">${esc(st.nota_sinteza)}</p>` : ""}</fieldset>` : "";
  const $ = (s) => zona.querySelector(s);
  const msg = $("#not-msg");
  function arata(s) {
    st = s;
    $("#not-stare-telefon").textContent = !s.telefon ? "Niciun număr salvat."
      : s.confirmat ? `Numărul ${s.telefon} e confirmat.` : `Numărul ${s.telefon} nu e confirmat încă.`;
    $("#not-confirmare").hidden = !s.whatsapp_disponibil || !s.telefon || s.confirmat;   // [335] fără WhatsApp activ, nici cod
    const av = $("#not-avert-telefon");   // [338] același număr la alt cont
    av.hidden = !s.avertisment_telefon;
    av.querySelector(".ca-mesaj").textContent = s.avertisment_telefon || "";
    $("#not-acord").checked = !!s.acord;
    $("#not-canal").value = s.canal;
    const wa = $("#not-canal").querySelector('option[value="whatsapp"]');
    wa.disabled = !deschis(s);
    wa.hidden = !!s.doar_email;
    $("#not-canal").closest("label").hidden = !!s.doar_email;
    $("#not-motiv-canal").textContent = motivWa(s);
  }
  arata(st);
  $("#not-salveaza-telefon").addEventListener("click", async () => {
    // [596, lotul 12] mesajul salvării numărului stă lângă butonul lui (înainte cădea sub tot panoul); refuzul, lângă câmp
    const zm = $("#not-msg-telefon");
    try { arata(await api.put("/eu/telefon", { telefon: $("#not-telefon").value.trim() })); arataMesaj(zm, st.telefon ? `Numărul ${st.telefon} a fost salvat.` : "Numărul a fost șters.", "ok"); }
    catch (e) { arataRefuzul(zona, e, zm); }
  });
  // [17.5-Z25, AC1061] omul trimite codul din WhatsApp-ul lui; fereastra se deschide pe clic (altfel browserul o oprește), iar panoul așteaptă confirmarea
  let urmarire = 0;
  $("#not-cere-cod").addEventListener("click", async () => {
    const pas = $("#not-pas"), fila = window.open("", "_blank"), a_mea = ++urmarire;
    pas.textContent = "";
    let r;
    try { r = await api.post("/eu/telefon/cod", { acord: $("#not-acord").checked }); }
    catch (e) {
      if (fila) fila.close();
      // [647] WhatsApp indisponibil nu e refuzul unei salvări: numărul și acordul sunt salvate
      if ((e.detaliu || {}).cod === "WHATSAPP_INDISPONIBIL") arataMesaj(msg, e.mesaj, "avert"); else arataRefuzul(zona, e, msg);
      return;
    }
    if (fila) { fila.opener = null; fila.location.href = r.link; }
    pas.innerHTML = `În WhatsApp apasă «Trimite». Mesajul e gata scris și e valabil ${cate(r.minute, "minut", "minute")}. Dacă WhatsApp e pe telefon, trimite de acolo la ${esc(r.numar_iconta)} textul: <b>${esc(r.text)}</b>. <a href="${esc(r.link)}" target="_blank" rel="noopener">Deschide WhatsApp</a>`;
    const pana = Date.now() + r.minute * 60000;
    while (a_mea === urmarire && zona.isConnected && pas.isConnected && Date.now() < pana) {
      await new Promise((ok) => setTimeout(ok, 3000));
      let s = null;
      try { s = await api.get("/eu/notificari"); } catch { /* se încearcă din nou */ }
      if (a_mea !== urmarire || !pas.isConnected) return;
      if (s && s.confirmat) { pas.textContent = ""; arata(s); arataMesaj(msg, "Numărul e confirmat. Poți alege WhatsApp.", "ok"); return; }
    }
    if (a_mea === urmarire && pas.isConnected) pas.textContent = "Mesajul n-a ajuns în timpul dat. Apasă din nou «Confirmă din WhatsApp».";
  });
  $("#not-salveaza-canal").addEventListener("click", async () => {
    try {
      const tipuri = {};
      zona.querySelectorAll("#not-tipuri [data-tip]").forEach((c) => { tipuri[c.dataset.tip] = c.checked; });
      arata(await api.put("/eu/notificari", { canal: $("#not-canal").value, acord: $("#not-acord").checked, tipuri }));
      // [336] pe email fiindcă WhatsApp nu se poate încă: motivul, nu doar „vin pe email”
      const motiv = st.canal !== "whatsapp" && (st.acord || !st.whatsapp_disponibil) ? motivWa(st) : "";
      arataMesaj(msg, (st.canal === "whatsapp" ? "Notificările vin pe WhatsApp." : "Notificările vin pe email." + (motiv ? " " + motiv : ""))
        + " Alegerile tale sunt salvate.", "ok");
      if (opt.dupaSalvare) opt.dupaSalvare(st);   // [320] prima intrare: „Continuă” se deblochează
    } catch (e) {
      (e.erori_campuri || []).forEach((c) => eroareCamp(zona, c.camp, c.mesaj));
      arataMesaj(msg, e.mesaj || "Canalul nu s-a putut salva.", "eroare");
    }
  });
}

export async function panouConectareSPV(zona) {
  const u = sesiune.user() || {};
  const eAdmin = u.rol === "admin_firma" || u.rol === "superadmin";
  zona.innerHTML = '<p class="ecran-nota">Se încarcă...</p>';
  let st = { conectat: false };
  try { const r = await api.get("/spv/stare"); if (r) st = r; } catch {}
  zona.innerHTML = `
    <div class="panou">
      <h2 class="pf-titlu">Conectare SPV ${semnAjutor("F176")}</h2>
      <p class="ecran-nota">Autorizezi iConta.eu să lucreze cu SPV/ANAF (e-Factura, e-Transport) folosind certificatul tău. Autorizarea se face o singură dată pentru tot cabinetul și acoperă firmele pentru care certificatul are împuternicire la ANAF.</p>
      <div class="caseta-info"><span class="ci-mesaj">După înrolarea certificatului în SPV, așteaptă 24 de ore înainte de prima conectare. Altfel ANAF răspunde cu eroare, deși totul e configurat corect.</span></div>
      <div id="spv-stare" style="margin:10px 0"></div>
      ${eAdmin ? `<button class="buton-primar" id="spv-conecteaza" data-actiune-principala>Conectează SPV</button>
      <span class="camp-ajutor">Certificatul cloud (vToken instalat local) e acceptat, la fel ca cel pe token USB.</span>`
        : `<p class="ecran-nota">Conectarea o face administratorul cabinetului, din Setări cont → Conectare SPV.</p>`}
    </div>`;
  const msg = zona.querySelector("#spv-stare");
  const btn = zona.querySelector("#spv-conecteaza");
  if (st.conectat) {
    const pana = st.access_expira ? dataRo(st.access_expira) : "—";
    const cert = `Certificat ${st.emitent_certificat ? "emis de " + st.emitent_certificat : "(emitent necunoscut)"}; titularul nu e transmis de ANAF.`;
    if (st.expira_curand) arataMesaj(msg, `Conectat, dar accesul expiră curând (${pana}). Reconectează pentru siguranță. ${cert}`, "avert");
    else arataMesaj(msg, `Conectat. ${cert} Acces valabil până la ${pana}.`, "ok");
    // [289 + 17.10.2026, decizia Costin pct.2] CUI-urile verificate de citirea automată: cu drept / fără drept (cu ce faci)
    const cuiuri = st.cuiuri || [];
    if (cuiuri.length) {
      const z = document.createElement("div");
      z.id = "spv-cuiuri";
      // [deficiența 315, comanda Costin 17.10.2026 7.2] explicația (OMFP 660/2017) o dată, deasupra; pe fiecare firmă un rând:
      // „<firmă> · fără drept în SPV · verificat <data, ora>”
      // [17.5-Q6, 867] fiecare firmă fără drept își are motivul ANAF întreg pe rândul ei; de la două firme fără drept în sus, rândurile stau sub un
      // singur sumar («N firme fără drept în SPV», card-rezumat DS), deschis și închis la clic pe «▾ detalii»
      const respinse = cuiuri.filter((c) => c.are_drept === false).length;
      z.innerHTML = `<div class="cap-titlu" style="margin-top:12px">Firme verificate în SPV cu acest certificat</div>`
        + (st.explicatie_fara_drept && respinse < 2 ? `<div class="caseta-atentie" id="spv-explicatie"><span class="ca-mesaj">${esc(st.explicatie_fara_drept)}</span></div>` : "");
      const ul = document.createElement("ul");
      ul.className = "spv-cuiuri-lista";
      ul.innerHTML = cuiuri.map((c) =>
        `<li class="spv-cui${c.are_drept === false ? " spv-cui-fara" : ""}" data-cui="${esc(c.cui)}">`
        + `<b>${esc(c.nume || "CUI " + c.cui)}</b> · ${c.are_drept === false ? "fără drept în SPV" : (c.are_drept ? "cu drept în SPV" : "nedeterminat: " + esc(c.eroare || ""))}`
        + `${c.verificat_la ? " · verificat " + esc(dataRo(c.verificat_la, "cu_ora")) : ""}`
        + `${c.are_drept === false && c.eroare ? ` — ANAF: „${esc(c.eroare)}”` : ""}</li>`).join("");
      if (respinse >= 2) {   // sumarul unic poartă și explicația (o dată), iar rândurile firmelor, cu motivul fiecăreia, stau în detaliile lui
        // [17.5-Q8, DS.6 / F176] sumarul e un semnal scurt («N firme fără drept în SPV cu acest certificat.»); explicația cu temeiul (o dată) și rândurile
        // firmelor, cu motivul ANAF al fiecăreia, stau în detaliile lui, deschise dintr-un clic
        if (st.explicatie_fara_drept) { const li = document.createElement("li"); li.className = "spv-explicatie"; li.textContent = st.explicatie_fara_drept; ul.prepend(li); }
        const card = cardRezumat({ text: `${cate(respinse, "firmă fără drept în SPV", "firme fără drept în SPV")} cu acest certificat.`, ton: "avertisment", detalii: ul, intreg: true });
        card.id = "spv-cuiuri-sumar";
        z.appendChild(card);
      } else z.appendChild(ul);
      msg.after(z);
    }
    if (btn) { btn.textContent = "Reconectează SPV"; btn.className = "buton-secundar"; }
  } else {
    arataMesaj(msg, "Neconectat: facturile nu pleacă în SPV, iar cele de la furnizori nu vin automat.", "info");
  }
  if (btn) btn.addEventListener("click", async () => {
    const text = btn.textContent;
    btn.disabled = true; btn.textContent = "Se conectează…";
    try {
      const r = await api.get("/spv/autorizare");
      if (r && r.url) {
        window.open(r.url, "_blank");
        arataMesaj(msg, "S-a deschis autorizarea ANAF în altă filă. După ce alegi certificatul și confirmi, revino în această filă: dacă ai venit dintr-un formular, „← Înapoi” te duce la el.", "info");
        asteaptaIntoarcerea(zona, st);
      } else { arataMesaj(msg, "Nu s-a putut porni autorizarea.", "eroare"); }
    } catch (e) { arataMesaj(msg, (e && e.mesaj) || "Eroare la pornirea autorizării.", "eroare"); }
    btn.disabled = false; btn.textContent = text;
  });
}

// [deficiența 600, lotul 12] „la orice eșec contabilul se întoarce în iConta cu un mesaj clar”: când ANAF nu-l trimite înapoi (fila ANAF
// rămâne pe „sesiune invalidă” sau pe pagina de ieșire, iar pagina de retur a aplicației nu se deschide deloc), fila iConta.eu află singură,
// la întoarcerea în ea, că nu s-a conectat nimic și spune ce face. Conexiunea nouă = alt acces decât cel de la apăsarea butonului.
export const MESAJ_SPV_NEINCHEIAT = "Conectarea la SPV nu s-a încheiat: ANAF nu a trimis încă înapoi autorizarea. Dacă pagina deschisă de ANAF a rămas pe o eroare (de exemplu „sesiune invalidă”) sau pe pagina de ieșire ANAF, închide-o și apasă din nou „Conectează SPV”. Dacă se repetă, închide toate ferestrele browserului (browserul ține minte certificatul ales) și încearcă din nou.";
export const MESAJ_SPV_INCHEIAT = "Gata: iConta.eu e conectat la SPV pentru cabinetul tău.";

function asteaptaIntoarcerea(zona, inainte) {
  let verific = false;
  const opreste = () => { document.removeEventListener("visibilitychange", laIntoarcere); window.removeEventListener("focus", laIntoarcere); };
  async function laIntoarcere() {
    if (!zona.isConnected) { opreste(); return; }
    if (document.visibilityState === "hidden" || verific) return;
    verific = true;
    try {
      const s = await api.get("/spv/stare");
      if (!zona.isConnected) { opreste(); return; }
      const nou = s && s.conectat && (!inainte.conectat || s.access_expira !== inainte.access_expira);
      if (nou) {
        opreste();
        await panouConectareSPV(zona);
        const m = zona.querySelector("#spv-stare");
        if (m) { const z = document.createElement("div"); z.id = "spv-intors"; m.before(z); arataMesaj(z, MESAJ_SPV_INCHEIAT, "ok"); }
      } else {
        arataMesaj(zona.querySelector("#spv-stare"), MESAJ_SPV_NEINCHEIAT, "info");
      }
    } catch { /* starea nu s-a putut citi: rămâne mesajul de dinainte, următoarea întoarcere o citește din nou */ }
    verific = false;
  }
  document.addEventListener("visibilitychange", laIntoarcere);
  window.addEventListener("focus", laIntoarcere);
}

export async function sectiuneFactor(corp) {
  // [17.5-L23, AC767] titlul ferestrei «Autentificare în doi pași» (Setări cont și Panou Admin) are semnul de ajutor al autentificării
  corp.innerHTML = `<h2 class="pf-titlu">Autentificare în doi pași ${semnAjutor("F008")}</h2><div id="set-factor" class="panou" aria-live="polite">Se verifică setarea…</div>`;
  const zona = corp.querySelector("#set-factor");
  let activ;
  try {
    ({ activ } = await api.post("/securitate/factor", { actiune: "stare" }));
  } catch (e) {
    arataMesaj(zona, e.mesaj || "Setarea nu poate fi citită acum.", "eroare");
    return;
  }
  zona.removeAttribute("aria-live");
  zona.innerHTML = `<form>
    <p class="ecran-nota">${activ ? "Verificarea este activă. Pentru dezactivare, confirmă parola și codul." : "Pentru activare ai nevoie de parola actuală și de aplicația de autentificare."}</p>
    <label class="camp"><span class="camp-eticheta">Parola actuală</span>
      <input class="camp-input" type="password" autocomplete="off" data-bwignore="true" required></label>
    <div hidden data-configurare>
      <p class="ecran-nota">Scanează codul QR sau introdu cheia în aplicația de autentificare. Confirmă codul de 6 cifre în 5 minute.</p>
      <img alt="Cod QR pentru aplicația de autentificare"><p>Cheie pentru introducere manuală<br><code></code></p>
    </div>
    <label class="camp" ${activ ? "" : "hidden"}><span class="camp-eticheta">${activ ? "Cod din aplicație sau cod de recuperare" : "Cod din aplicație"}</span>
      <input class="camp-input" autocomplete="one-time-code" maxlength="24"></label>
    <p role="alert"></p>
    <button class="buton-primar" type="submit">${activ ? "Dezactivează verificarea" : "Începe configurarea"}</button>
  </form>`;
  const [parola, cod] = zona.querySelectorAll("input");
  const formular = zona.querySelector("form");
  formular.id = "formular-factor-" + crypto.randomUUID();
  const confirma = zona.querySelector("button");
  // Bara de jos mută acțiunea principală în afara formularului.
  confirma.setAttribute("form", formular.id);
  const mesaj = zona.querySelector("[role=alert]");
  let activare = "";
  cod.required = activ;
  formular.onsubmit = async (e) => {
    e.preventDefault();
    if (confirma.disabled) return;
    confirma.disabled = true;
    mesaj.textContent = "";
    try {
      const actiune = activ ? "dezactiveaza" : (activare ? "activeaza" : "incepe");
      const r = await api.post("/securitate/factor", { actiune, parola: parola.value, cod: cod.value.trim(), activare });
      if (actiune === "incepe") {
        if (!zona.isConnected) return;
        activare = r.activare;
        zona.querySelector("code").textContent = r.cheie;
        zona.querySelector("img").src = r.qr;
        zona.querySelector("[data-configurare]").hidden = cod.parentElement.hidden = false;
        cod.required = true;
        confirma.textContent = "Activează verificarea";
        cod.focus({ preventScroll: true });
        return;
      }
      if (sesiune.token() !== r.token) return;
      zona.innerHTML = '<p role="status"></p>';
      zona.firstChild.textContent = r.activ ? "Verificare activată. Salvează codurile de recuperare. Se afișează o singură dată. Fiecare cod este valabil o singură dată." : "Verificare dezactivată.";
      if (r.activ) {
        const lista = document.createElement("pre");
        lista.textContent = r.rezerve.join("\n");
        const copiaza = document.createElement("button");
        copiaza.type = "button";
        copiaza.className = "buton-secundar";
        copiaza.textContent = "Copiază codurile";
        const stare = document.createElement("p");
        stare.setAttribute("role", "status");
        copiaza.onclick = async () => {
          try {
            await navigator.clipboard.writeText(lista.textContent);
            stare.textContent = "Codurile au fost copiate.";
          } catch {
            stare.textContent = "Selectează codurile și copiază-le manual.";
          }
        };
        zona.append(lista, copiaza, stare);
      }
    } catch (err) {
      mesaj.textContent = err.mesaj || "Setarea nu a putut fi salvată.";
    } finally { confirma.disabled = false; }
  };
}
