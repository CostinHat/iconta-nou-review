import { insereazaFragmentUnic } from "../ds_piese.js?v=1e8710c64e";
// raporteaza.js — cardul Raporteaza (perspectiva utilizatorului care proceseaza).
// Trimite o observatie catre Admin iConta; vede firul cu raspunsuri; bec rosu = raspunsuri necitite.
// Strat 2 (text + fir). Imagini: strat 3.
// [270d, comanda Costin 15.10.2026] A doua optiune langa „Sesizare noua”: „Cerere import din alta aplicatie” — aplicatia, capturi si
// exporturi (CSV, XLS/XLSX, ZIP). [C36] Fisierele firului stau in depozitul privat: se arata si se descarca numai prin ruta
// autentificata `/raportari/fisiere/{id}` (echipa iConta si autorul), iar autorul le poate sterge.

import { api, semnAjutor, ultimaCerere, dataRo, arataMesaj, esc, eroareCamp, curataEroriCamp, cate } from "../api.js?v=4380f82fc7";
import { deschideFir, STARI } from "./fir_chat.js?v=ea1eaa9bbf";

function dataScurta(iso) {
  return dataRo(iso, "cu_ora");
}

const MARIME_MAXIMA = 8 * 1024 * 1024;   // aceeași ca `core/fisiere_private.MARIME_MAXIMA`

// titlul discuției: subiectul scris, altfel începutul primului mesaj al autorului
function titluMeu(f) {
  const primul = f.tip === "cerere_import" ? `Cerere import din ${f.aplicatie || ""}`
    : ((f.subiect || "").trim() || ((f.mesaje || []).find((m) => m.rol_autor === "utilizator") || (f.mesaje || [])[0] || {}).text || "(sesizare)");
  return primul.length > 120 ? primul.slice(0, 120).replace(/\s+\S*$/, "") + "…" : primul;
}

export async function randeazaRaporteaza(corp, nav) {
  corp.innerHTML = `
    <h2 class="pf-titlu">${esc(nav.titluCurent ? nav.titluCurent() : "")} ${semnAjutor("F072")}</h2>
    <p class="mig-intro">Ai observat ceva care nu merge, nu e corect sau nu se înțelege? Trimite-ne o sesizare. Îți răspundem aici.</p>

    <div class="rap-nou panou" style="max-width:640px">
      <div class="rap-tabs" role="tablist" aria-label="Ce trimiți">
        <button type="button" class="rap-tab rap-tab-activ" role="tab" aria-selected="true" aria-controls="rap-zona-sesizare" data-tab="sesizare" data-fara-actiune="alegerea formularului — orice cont">Sesizare nouă</button>
        <button type="button" class="rap-tab" role="tab" aria-selected="false" aria-controls="rap-zona-import" data-tab="import" data-fara-actiune="alegerea formularului — orice cont">Cerere import din altă aplicație</button>
      </div>
      <div id="rap-zona-sesizare" role="tabpanel">
      <label class="camp">
        <span class="camp-eticheta">Ce ai observat? <span class="oblig">*</span></span>
        <textarea id="rap-text" required class="camp-input rap-autogrow" rows="6" style="min-height:130px;overflow:hidden;resize:none" placeholder="Descrie ce ai observat, ce nu merge sau ce nu se înțelege... (poți lipi o captură de ecran cu Ctrl+V)"></textarea>
      </label>
      <p class="ecran-nota" id="rap-termen-raspuns" style="margin:0 0 8px">Primești primul răspuns în cel mult o zi lucrătoare de la trimiterea sesizării sau a e-mailului de suport.</p>
      <div class="rap-poze" id="rap-poze-noi"></div>
      <p class="ecran-nota" style="margin:0 0 8px">Opțional: atașează capturi de ecran — cu butonul de mai jos sau lipite direct cu Ctrl+V.</p>
      <div class="rap-actiuni" style="display:flex;gap:10px;align-items:center;flex-wrap:wrap">
        <button class="buton-primar" id="rap-trimite" aria-describedby="rap-motiv" disabled>Trimite sesizarea</button>
        <button class="buton-secundar" id="rap-add-poza" data-fara-actiune="captură într-o sesizare către iConta.eu — orice cont" type="button">Adaugă captură</button>
        <input type="file" id="rap-file" accept="image/png,image/jpeg,image/webp" multiple style="display:none">
      </div>
      <p class="tip-micut" id="rap-motiv">Completează: Ce ai observat?</p>
      <div id="rap-msg"></div>
      </div>
      <div id="rap-zona-import" role="tabpanel" hidden>
        <p class="ecran-nota" style="margin:8px 0">Trimite-ne o captură cu meniul de export din aplicația ta și exportul unei singure firme (balanța de verificare, partenerii cu soldurile lor, salariații, mijloacele fixe). Analizăm exportul și îți răspundem aici dacă și când îl putem prelua automat.</p>
        <label class="camp"><span class="camp-eticheta">Aplicația din care migrezi <span class="oblig">*</span></span>
          <input type="text" id="imp-aplicatie" class="camp-input" maxlength="80" aria-required="true" placeholder="de exemplu WinMentor, Ciel, SmartBill"></label>
        <div class="camp"><span class="camp-eticheta">Capturi și fișiere de export <span class="oblig">*</span></span>
          <div id="imp-fisiere-noi"></div>
          <span class="camp-ajutor">Capturi PNG, JPG sau WEBP și exporturi CSV, XLS, XLSX sau ZIP, până la 8 MB fiecare. Fișierele le vede doar echipa iConta.eu, se folosesc numai pentru import și le poți șterge oricând.</span></div>
        <div class="rap-actiuni" style="display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-top:8px">
          <button class="buton-primar" id="imp-trimite" data-fara-actiune="cerere de import către iConta.eu — orice cont">Trimite cererea</button>
          <button class="buton-secundar" id="imp-adauga" data-fara-actiune="fișier într-o cerere de import către iConta.eu — orice cont" type="button">Adaugă fișiere</button>
          <input type="file" id="imp-file" accept=".png,.jpg,.jpeg,.webp,.csv,.xls,.xlsx,.zip" multiple style="display:none">
        </div>
        <div id="imp-msg"></div>
      </div>
    </div>

    <div class="rap-titlu-lista">Sesizările mele</div>
    <div id="rap-lista" class="rap-lista rap-lista-lata"><div class="rap-gol">Se încarcă...</div></div>
  `;

  const lista = corp.querySelector("#rap-lista");

  // [270d] cele două opțiuni: sesizarea și cererea de import din altă aplicație
  corp.querySelectorAll(".rap-tab[data-tab]").forEach((b) => b.addEventListener("click", () => {
    corp.querySelectorAll(".rap-tab[data-tab]").forEach((x) => {
      const ales = x === b;
      x.classList.toggle("rap-tab-activ", ales);
      x.setAttribute("aria-selected", String(ales));
    });
    corp.querySelector("#rap-zona-sesizare").hidden = b.dataset.tab !== "sesizare";
    corp.querySelector("#rap-zona-import").hidden = b.dataset.tab !== "import";
  }));

  // caseta creste automat cu textul, fara limita
  function autoGrow(ta) {
    const ajusteaza = () => { ta.style.height = "auto"; ta.style.height = ta.scrollHeight + "px"; };
    ta.addEventListener("input", ajusteaza);
    ajusteaza();
  }
  autoGrow(corp.querySelector("#rap-text"));

  // --- imagini de atasat la sesizarea noua (in memorie pana la trimitere) ---
  let pozeNoi = [];  // {file, url}
  const zonaPoze = corp.querySelector("#rap-poze-noi");
  const inputFile = corp.querySelector("#rap-file");
  const taText = corp.querySelector("#rap-text");
  const trimite = corp.querySelector("#rap-trimite");
  const motiv = corp.querySelector("#rap-motiv");
  const sincronizeazaTrimiterea = () => {
    const gol = !taText.value.trim();
    trimite.disabled = gol || inTrimitere;
    motiv.hidden = !gol;
    if (gol) trimite.setAttribute("aria-describedby", motiv.id);
    else trimite.removeAttribute("aria-describedby");
  };
  let inTrimitere = false;
  taText.addEventListener("input", sincronizeazaTrimiterea);
  sincronizeazaTrimiterea();

  function randeazaPozeNoi() {
    zonaPoze.innerHTML = pozeNoi.map((p, i) =>
      `<div class="rap-thumb"><img src="${p.url}" alt=""><button class="buton-sters rap-thumb-x" data-i="${i}" type="button">×</button></div>`
    ).join("");
    zonaPoze.querySelectorAll(".rap-thumb-x").forEach((b) => {
      b.addEventListener("click", () => {
        const i = +b.dataset.i;
        URL.revokeObjectURL(pozeNoi[i].url);
        pozeNoi.splice(i, 1);
        randeazaPozeNoi();
      });
    });
  }
  function adaugaPoze(files) {
    for (const f of files) {
      if (!/^image\/(png|jpe?g|webp)$/i.test(f.type)) continue;
      if (f.size > 8 * 1024 * 1024) continue;
      pozeNoi.push({ file: f, url: URL.createObjectURL(f) });
    }
    randeazaPozeNoi();
  }
  corp.querySelector("#rap-add-poza").addEventListener("click", () => inputFile.click());
  inputFile.addEventListener("change", () => { adaugaPoze(inputFile.files); inputFile.value = ""; });
  // paste captura direct in caseta
  taText.addEventListener("paste", (e) => {
    const items = (e.clipboardData || {}).items || [];
    const imgs = [];
    for (const it of items) {
      if (it.type && it.type.indexOf("image") === 0) {
        const f = it.getAsFile();
        if (f) imgs.push(f);
      }
    }
    if (imgs.length) { e.preventDefault(); adaugaPoze(imgs); }
  });

  async function urcaPoze(mesajId, files) {
    let esuate = 0;
    for (const f of files) {
      const fd = new FormData();
      fd.append("fisier", f);
      try { await api.postForm(`/raportari/mesaj/${mesajId}/imagine`, fd); }
      catch { esuate++; }   /* [B14] nu inghiti: numara esecurile; apelantul semnaleaza pierderea */
    }
    return esuate;
  }

  const cerereNoua = ultimaCerere();   // [C103] „Arată și închisele” / trimiteri / pollingul AI în șir: numai lista ultimei cereri ajunge pe ecran
  async function incarcaFire() {
    const actuala = cerereNoua();
    try {
      const r = await api.get("/raportari/eu");
      if (!actuala()) return;
      const fire = (r && r.raportari) || [];
      window._rapFire = fire;  // [triaj_ai] pollingul verifica reactia AI pe firul cel mai nou
      if (!fire.length) {
        lista.innerHTML = `<div class="rap-gol">Nu ai trimis nicio sesizare încă.</div>`;
        return;
      }
      const inchise = fire.filter((f) => f.stare === "inchisa").length;
      const activeF = fire.filter((f) => window._rapCuInchise || f.stare !== "inchisa");
      lista.innerHTML = activeF.map(renderFir).join("");
      if (inchise) insereazaFragmentUnic(lista, "beforeend",
        `<button class="btn-link" id="rap-istoric">${window._rapCuInchise ? "Ascunde \u00eenchisele" : `Arat\u0103 \u0219i \u00eenchisele (${inchise})`}</button>`);
      const bi = lista.querySelector("#rap-istoric");
      if (bi) bi.addEventListener("click", () => { window._rapCuInchise = !window._rapCuInchise; incarcaFire(); });
      // legaturi pe fiecare fir: deschidere/raspuns/citire
      fire.forEach((f) => legaFir(f));
    } catch {
      if (!actuala()) return;
      lista.innerHTML = `<div class="rap-gol">Nu s-au putut încărca sesizările.</div>`;
    }
  }

  // [17.5-Z25, AC1050] rândul deschide discuția în fereastra ei (DS cap.2a); lista arată subiectul, starea și data
  function renderFir(f) {
    // [deficiența 291] bulina = o veste de la iConta necitită (răspuns sau stare schimbată), nu cererea mea în așteptare
    const badge = f.necitite > 0 ? `<span class="rap-badge-pct rap-badge-verde" title="răspuns sau stare nouă de la iConta.eu, necitită"></span>` : "";
    return `
      <div class="rap-fir" data-id="${f.id}">
        <button type="button" class="btn-link rap-fir-cap" data-rol="cap" data-fara-actiune="deschide discuția sesizării">
          <span class="rap-fir-subiect">${esc(titluMeu(f))}</span>
          ${badge}
          <span class="rap-fir-stare rap-stare-${f.stare}">${STARI[f.stare] || f.stare}</span>
          <span class="rap-fir-data">${dataScurta(f.ultim_mesaj_la)}</span>
        </button>
      </div>`;
  }

  function legaFir(f) {
    const el = lista.querySelector(`.rap-fir[data-id="${f.id}"]`);
    if (!el) return;
    el.querySelector(".rap-fir-cap").addEventListener("click", () => deschideFir(nav, f.id, {
      parte: "autor", titlu: "Sesizare",
      cap: (r) => `<div class="rap-fir-subiect">${esc(titluMeu(r))}</div><span class="rap-fir-stare rap-stare-${r.stare}">${STARI[r.stare] || r.stare}</span>`,
      laSchimbare: incarcaFire,
      laCitit: async () => { await incarcaFire(); document.dispatchEvent(new CustomEvent("raportari:schimbat")); },
    }));
  }

  // trimitere sesizare noua
  corp.querySelector("#rap-trimite").addEventListener("click", async () => {
    const msg = corp.querySelector("#rap-msg");
    const text = corp.querySelector("#rap-text").value.trim();
    if (!text) { arataMesaj(msg, "Scrie ce ai observat.", "eroare"); return; }
    if (inTrimitere) return;
    inTrimitere = true;
    sincronizeazaTrimiterea();
    arataMesaj(msg, "Se trimite...", "info");
    try {
      const r = await api.post("/raportari", { text });
      // urc pozele la primul mesaj al raportarii
      let _pozeEsuate = 0;
      if (pozeNoi.length && r && r.mesaj_id) {
        arataMesaj(msg, "Se încarcă imaginile...", "info");
        _pozeEsuate = await urcaPoze(r.mesaj_id, pozeNoi.map((p) => p.file));
      }
      if (_pozeEsuate) { arataMesaj(msg, "Sesizarea a fost trimisă, dar " + cate(_pozeEsuate, "imagine", "imagini") + (_pozeEsuate === 1 ? " nu s-a încărcat" : " nu s-au încărcat") + ". Deschide firul și reîncarcă-le.", "avert"); }
      else arataMesaj(msg, "Sesizare trimisă.", "ok");
      corp.querySelector("#rap-text").value = "";
      pozeNoi.forEach((p) => URL.revokeObjectURL(p.url));
      pozeNoi = [];
      randeazaPozeNoi();
      await incarcaFire();
      // [triaj_ai] polling suplu: la 3s pana apare reactia AI (max 10 incercari)
      let ramase = 10;
      const asteaptaAI = async () => {
        if (ramase-- <= 0) return;
        await incarcaFire();
        const f0 = (window._rapFire || [])[0];
        if (!f0 || !(f0.mesaje || []).some((m) => m.rol_autor === "ai")) setTimeout(asteaptaAI, 3000);
        else document.dispatchEvent(new CustomEvent("raportari:schimbat"));  // cifra cardului se actualizeaza la sosirea raspunsului
      };
      setTimeout(asteaptaAI, 3000);
    } catch { arataMesaj(msg, "Nu s-a putut trimite.", "eroare"); }
    finally { inTrimitere = false; sincronizeazaTrimiterea(); }
  });

  // --- [270d] cererea de import din altă aplicație ---
  let fisiereNoi = [];   // File
  const zonaFis = corp.querySelector("#imp-fisiere-noi");
  const inputImp = corp.querySelector("#imp-file");
  function randeazaFisiereNoi() {
    zonaFis.innerHTML = fisiereNoi.map((f, i) =>
      `<div class="rap-img-nume">${esc(f.name)} <button type="button" class="btn-link" data-scoate="${i}" data-fara-actiune="scoaterea unui fișier încă netrimis" aria-label="Scoate ${esc(f.name)}">Scoate</button></div>`).join("");
    zonaFis.querySelectorAll("[data-scoate]").forEach((b) => b.addEventListener("click", () => {
      fisiereNoi.splice(+b.dataset.scoate, 1); randeazaFisiereNoi();
    }));
  }
  corp.querySelector("#imp-adauga").addEventListener("click", () => inputImp.click());
  inputImp.addEventListener("change", () => {
    const msg = corp.querySelector("#imp-msg");
    const mari = [...inputImp.files].filter((f) => f.size > MARIME_MAXIMA).map((f) => f.name);
    fisiereNoi.push(...[...inputImp.files].filter((f) => f.size <= MARIME_MAXIMA));
    inputImp.value = "";
    randeazaFisiereNoi();
    if (mari.length) arataMesaj(msg, `Peste 8 MB, nu se trimit: ${mari.join(", ")}.`, "avert");
  });
  corp.querySelector("#imp-trimite").addEventListener("click", async () => {
    const msg = corp.querySelector("#imp-msg");
    curataEroriCamp(corp.querySelector("#rap-zona-import"));
    msg.textContent = "";
    const aplicatie = corp.querySelector("#imp-aplicatie").value.trim();
    let lipsa = false;
    if (!aplicatie) { eroareCamp(corp, "imp-aplicatie", "Scrie aplicația din care migrezi."); lipsa = true; }
    if (!fisiereNoi.length) { arataMesaj(msg, "Adaugă cel puțin o captură sau un fișier de export.", "eroare"); lipsa = true; }
    if (lipsa) return;
    arataMesaj(msg, "Se trimite...", "info");
    try {
      const r = await api.post("/raportari", { tip: "cerere_import", aplicatie });
      const esuate = [];
      for (const f of fisiereNoi) {
        const fd = new FormData();
        fd.append("fisier", f);
        try { await api.postForm(`/raportari/mesaj/${r.mesaj_id}/fisier`, fd); }
        catch (e) {
          esuate.push(`${f.name} (${(e && e.mesaj) || "nu s-a încărcat"})`);
          arataMesaj(msg, `Nu s-a încărcat: ${esuate.join("; ")}.`, "avert");   // se vede pe loc; rezumatul vine la capăt
        }
      }
      if (esuate.length) arataMesaj(msg, `Cererea a fost trimisă, dar ${esuate.length === 1 ? "un fișier nu s-a încărcat" : cate(esuate.length, "fișier", "fișiere") + " nu s-au încărcat"}: ${esuate.join("; ")}.`, "avert");
      else arataMesaj(msg, "Cererea de import a fost trimisă. Îți răspundem aici.", "ok");
      corp.querySelector("#imp-aplicatie").value = "";
      fisiereNoi = [];
      randeazaFisiereNoi();
      await incarcaFire();
      document.dispatchEvent(new CustomEvent("raportari:schimbat"));
    } catch (e) { arataMesaj(msg, (e && e.mesaj) || "Cererea nu s-a putut trimite.", "eroare"); }
  });

  await incarcaFire();
}

// audit_cab_lot1_v1
