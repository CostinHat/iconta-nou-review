// [17.5-Z28, P8, AC1057, decizia arhitectului E] Acordul de prelucrare a datelor (DPA), încheiat în aplicație. Înainte de a lucra cu datele
// firmelor, șeful cabinetului citește modelul completat cu datele cabinetului (docs/lansare/DPA_CABINET.md, versiunea 1.0), declară că are
// dreptul să îl încheie și îl acceptă; serverul păstrează PDF-ul, cu versiunea, data, persoana și amprenta. Exportul, Termenii și suportul
// rămân accesibile; la un cabinet existent ceilalți oameni lucrează mai departe, la unul nou așteaptă acceptarea (garda e a serverului,
// `main.py::_garda_dpa`). Fereastra o deschide aplicația, nu un clic (`data-deschidere="aplicatie"`, core/test_325_deschideri.py).
import { api, esc, arataMesaj, descarca, dataRo, atributeInactiv } from "../api.js?v=4380f82fc7";
import { sesiune } from "../sesiune.js?v=6c87afbac5";

export async function acordDeAcceptat() {
  if (sesiune.rol() === "client" || sesiune.rol() === "superadmin") return null;
  try {
    const s = await api.get("/cabinet/dpa");
    // la un cabinet existent numai șeful e oprit; la unul nou, toată echipa (decizia E.3)
    return s && s.cerut && !s.acceptat && (s.poate_accepta || s.regim === "nou") ? s : null;
  } catch { return null; }
}

function _paragrafe(text) {
  return text.split("\n").filter((l) => l.trim() && !l.startsWith("|---")).map((l) => {
    const t = esc(l.replace(/^#+\s*/, "").replace(/^- /, "• ").replace(/^\|/, "").replace(/\|$/, "").replace(/\|/g, " · ")).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>");
    return l.startsWith("## ") ? `<h3 class="pf-subtitlu">${t}</h3>` : `<p class="dpa-rand">${t}</p>`;
  }).join("");
}

export function ecranAcordDpa(radacina, s, gata) {
  const sef = !!s.poate_accepta;
  const p = s.de_acceptat;
  radacina.innerHTML = `<div class="fereastra-overlay" data-deschidere="aplicatie">
      <div class="fereastra" id="dpa-acord" role="dialog" aria-modal="true" aria-labelledby="dpa-titlu">
        <div class="fereastra-antet"><span class="fereastra-titlu" id="dpa-titlu" role="heading" aria-level="1">Acord de prelucrare a datelor</span></div>
        <div class="fereastra-corp" tabindex="0">
          ${sef && p ? `<p class="pf-intro">Înainte de a lucra cu datele firmelor, citește acordul de prelucrare a datelor (versiunea ${esc(p.versiune)}), completat cu datele cabinetului, și acceptă-l. Exemplarul acceptat se păstrează și îl poți descărca oricând.</p>
          <div class="dpa-text" id="dpa-text">${_paragrafe(p.text)}</div>
          <label class="camp"><span class="camp-eticheta">Funcția ta în cabinet</span><input class="camp-input" id="dpa-functie" type="text" maxlength="80" placeholder="de exemplu administrator"></label>
          <label class="set-bifa"><input type="checkbox" id="dpa-declar"> <span>${esc(p.declaratie)} Reprezentantul cabinetului: ${esc(p.persoana)}.</span></label>`
          : `<p class="pf-intro">Șeful cabinetului nu a acceptat încă acordul de prelucrare a datelor. Până atunci nu se lucrează cu datele firmelor; cere-i să intre în aplicație și să îl accepte.</p>`}
          <p class="ecran-nota">Până la acceptare poți descărca exportul cabinetului, citi <a href="/public/termeni" target="_blank" rel="noopener">Termenii și condițiile</a> și scrie la suport, la contact@iconta.eu.</p>
          <div class="bara-fixa">
            <div id="dpa-mesaj" role="status"></div>
            <div class="dec-bara">
              <button class="buton-primar" id="dpa-accepta" data-actiune-principala data-actiune="POST /cabinet/dpa/accepta"${sef && p ? "" : atributeInactiv("Acordul îl acceptă șeful cabinetului.")}>Acceptă acordul</button>
              <button class="buton-secundar" id="dpa-export" data-actiune="GET /gdpr/export-cabinet"${sef ? "" : atributeInactiv("Exportul cabinetului îl descarcă șeful cabinetului.")}>Descarcă exportul</button>
              <button class="buton-secundar" id="dpa-iesire" data-fara-actiune="ieșire din cont: nu scrie nimic">Ieși din cont</button>
            </div>
          </div>
        </div>
      </div>
    </div>`;
  const msg = radacina.querySelector("#dpa-mesaj");
  radacina.querySelector("#dpa-iesire").addEventListener("click", () => sesiune.iesi());
  const exp = radacina.querySelector("#dpa-export");
  if (sef) exp.addEventListener("click", async () => {
    try { await descarca("/gdpr/export-cabinet", "export_cabinet.zip"); }
    catch (e) { arataMesaj(msg, (e && e.mesaj) || "Exportul nu s-a putut descărca.", "eroare"); }
  });
  const btn = radacina.querySelector("#dpa-accepta");
  if (!sef || !p) return;
  let trimis = false;
  btn.addEventListener("click", async () => {
    if (trimis) return;
    const functie = radacina.querySelector("#dpa-functie").value.trim();
    const declar = radacina.querySelector("#dpa-declar").checked;
    if (!functie) { arataMesaj(msg, "Scrie funcția ta în cabinet (de exemplu administrator).", "eroare"); return; }
    if (!declar) { arataMesaj(msg, "Bifează declarația că ai dreptul să închei acordul în numele cabinetului.", "eroare"); return; }
    trimis = true; btn.disabled = true;
    try {
      const r = await api.post("/cabinet/dpa/accepta", { versiune: p.versiune, model_sha256: p.model_sha256, functie, declar });
      radacina.querySelector(".fereastra-corp").innerHTML = `<p class="pf-intro">Acordul de prelucrare a datelor (versiunea ${esc(r.versiune)}) a fost acceptat la ${esc(dataRo(r.acceptat_la))} de ${esc(r.persoana)} (${esc(r.functie)}). Îl poți descărca oricând din Setări cont › Abonament.</p>
        <div class="bara-fixa"><div class="dec-bara"><button class="buton-primar" id="dpa-continua" data-fara-actiune="intră în aplicație: nu scrie nimic">Continuă în aplicație</button>
        <button class="buton-secundar" id="dpa-pdf" data-actiune="GET /cabinet/dpa/pdf">Descarcă acordul (PDF)</button></div><div id="dpa-mesaj2" role="status"></div></div>`;
      radacina.querySelector("#dpa-continua").addEventListener("click", () => gata());
      radacina.querySelector("#dpa-pdf").addEventListener("click", async () => {
        try { await descarca("/cabinet/dpa/pdf", "acord_prelucrare.pdf"); }
        catch (e) { arataMesaj(radacina.querySelector("#dpa-mesaj2"), (e && e.mesaj) || "Acordul nu s-a putut descărca.", "eroare"); }
      });
    } catch (e) {
      trimis = false; btn.disabled = false;
      arataMesaj(msg, (e && e.mesaj) || "Acordul nu s-a putut accepta. Încearcă din nou.", "eroare");
    }
  });
}
