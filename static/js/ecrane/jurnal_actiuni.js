// jurnal_actiuni.js — [17.5-L2, J1 pct.4] consultarea jurnalului acțiunilor: pe cabinet, pe firmă și pe document, cu drepturile contului
// (serverul le aplică: `core/uc_jurnal_actiuni.py`). Filtrele (perioada, operatorul, felul acțiunii, firma — în limitele contextului) se
// combină; lista vine pe pagini („Arată mai multe”), iar PDF-ul descarcă aceeași selecție. Operatorul apare prin codul permanent
// (OP-000001), cu numele valabil la data evenimentului; „sistem” pentru lucrările programate.
import { api, esc, dataRo, descarca, arataMesaj, cate } from "../api.js?v=4380f82fc7";
import { tabelDS } from "../ds_piese.js?v=1e8710c64e";

const autor = (r) => r.autor === "sistem" ? "sistem"
  : (r.autor === "asistent_ai" ? "asistent AI, în numele " : "") + (r.operator || "—") + (r.nume_operator ? ` (${r.nume_operator})` : "");

// opțiunea „fără filtru” a unei liste completate din date (operatorii și firmele din selecția permisă)
const optiuneToate = (text) => `<option value="">${text}</option>`;

// `ctx`: {nivel: "cabinet" | "firma" | "document", tenantId?, documentTip?, documentRef?, titlu?}
export async function randeazaJurnalActiuni(corp, nav, ctx = { nivel: "cabinet" }) {
  const baza = ctx.nivel === "cabinet" ? "/jurnal-actiuni" : `/tenants/${ctx.tenantId}/jurnal-actiuni`;
  const subtitlu = ctx.nivel === "document" ? `Istoricul documentului ${esc(ctx.documentTip || "")} nr. ${esc(String(ctx.documentRef || ""))}`
    : ctx.nivel === "firma" ? "Activitatea firmei" : "Firmele și evenimentele cabinetului, după drepturile tale";
  corp.innerHTML = `
    <h2 class="pf-titlu">Jurnalul acțiunilor</h2>
    <p class="mig-intro">${subtitlu}. Fiecare acțiune apare o singură dată, cu codul operatorului.</p>
    <div class="ja-filtre" role="group" aria-label="Filtre">
      <label class="camp"><span class="camp-eticheta">De la</span><input type="date" class="camp-input" id="ja-de-la"></label>
      <label class="camp"><span class="camp-eticheta">Până la</span><input type="date" class="camp-input" id="ja-pana-la"></label>
      <label class="camp"><span class="camp-eticheta">Operator</span><select class="camp-input" id="ja-operator">${optiuneToate("toți")}</select></label>
      <label class="camp" id="ja-cabinet-camp" hidden><span class="camp-eticheta">Cabinetul</span><select class="camp-input" id="ja-cabinet">${optiuneToate("toate")}</select></label>
      ${ctx.nivel === "cabinet" ? `<label class="camp"><span class="camp-eticheta">Firma</span><select class="camp-input" id="ja-firma">${optiuneToate("toate")}</select></label>` : ""}
      <label class="camp"><span class="camp-eticheta">Felul acțiunii</span><input type="search" class="camp-input" id="ja-fel" placeholder="ex. validat, facturi"></label>
    </div>
    <p class="tip-desc" id="ja-numar" role="status"></p>
    <div id="ja-lista"></div>
    <p><button type="button" class="buton-secundar" id="ja-mai-mult" hidden data-fara-actiune="încarcă pagina următoare a aceleiași selecții">Arată mai multe</button></p>
    <div class="bara-fixa"><p class="ja-bara"><button type="button" class="buton-primar" id="ja-pdf" data-actiune="GET ${ctx.nivel === "cabinet" ? "/jurnal-actiuni/pdf" : "/tenants/{tenant_id}/jurnal-actiuni/pdf"}">Descarcă PDF</button></p>
    <div id="ja-mesaj"></div></div>`;
  const $ = (s) => corp.querySelector(s);
  if (ctx.de) $("#ja-de-la").value = ctx.de;
  if (ctx.pana) $("#ja-pana-la").value = ctx.pana;
  let randuri = [], urmatorul = null, cerere = 0, optiuniPuse = false, platforma = false;   // [AC1049] platforma: administratorul iConta.eu, cu coloana cabinetului
  const filtre = () => {
    const q = new URLSearchParams();
    const v = (s) => (($(s) || {}).value || "").trim();
    if (v("#ja-de-la")) q.set("de_la", v("#ja-de-la"));
    if (v("#ja-pana-la")) q.set("pana_la", v("#ja-pana-la"));
    if (v("#ja-operator")) q.set("operator", v("#ja-operator"));
    if (v("#ja-fel")) q.set("fel", v("#ja-fel"));
    if (ctx.cabinetId) q.set("cabinet_id", String(ctx.cabinetId));
    else if (v("#ja-cabinet")) q.set("cabinet_id", v("#ja-cabinet"));
    if (ctx.nivel === "cabinet" && v("#ja-firma")) q.set("tenant_id", v("#ja-firma"));
    if (ctx.nivel === "document") { q.set("document_tip", ctx.documentTip); q.set("document_ref", String(ctx.documentRef)); }
    return q;
  };
  const deseneaza = (total) => {
    $("#ja-numar").textContent = total ? `${cate(total, "eveniment", "evenimente")} în selecție` + (randuri.length < total ? ` · arătate ${randuri.length}` : "") : "";
    tabelDS($("#ja-lista"), {
      coloane: [{ cheie: "moment", titlu: "Momentul" }, { cheie: "operator", titlu: "Operator" }, { cheie: "rol", titlu: "Rol" },
                ...(platforma && !ctx.cabinetId ? [{ cheie: "cabinet", titlu: "Cabinetul" }] : []),
                ...(ctx.nivel === "cabinet" ? [{ cheie: "firma", titlu: "Firma" }] : []), { cheie: "actiune", titlu: "Acțiunea" }],
      randuri: randuri.map((r) => ({ celule: { moment: `${dataRo(r.moment.slice(0, 10))} ${r.moment.slice(11, 16)}`, operator: autor(r),
                                                rol: r.rol || "", cabinet: r.cabinet || "", firma: r.firma || (r.nivel === "cabinet" ? "cabinetul" : ""), actiune: r.descriere } })),
      gol: "Niciun eveniment în selecția aleasă.",
      subsol: cate(randuri.length, "rând", "rânduri"),
    });
    $("#ja-mai-mult").hidden = !urmatorul;
  };
  const incarca = async (continuare = false) => {
    const nr = ++cerere;
    const q = filtre();
    if (continuare && urmatorul) q.set("dupa", String(urmatorul));
    let d;
    try { d = await api.get(`${baza}?${q.toString()}`); } catch (e) { if (nr === cerere) arataMesaj($("#ja-mesaj"), (e && e.mesaj) || "Jurnalul nu s-a putut încărca.", "eroare"); return; }
    if (nr !== cerere) return;
    randuri = continuare ? randuri.concat(d.randuri || []) : (d.randuri || []);
    urmatorul = d.urmatorul || null;
    if (!optiuniPuse) {
      optiuniPuse = true;
      platforma = (d.cabinete || []).length > 0;
      if (platforma && !ctx.cabinetId) {
        $("#ja-cabinet").insertAdjacentHTML("beforeend", d.cabinete.map((c) => `<option value="${c.id}">${esc(c.nume)}</option>`).join(""));
        $("#ja-cabinet-camp").hidden = false;
      }
      $("#ja-operator").insertAdjacentHTML("beforeend", (d.coduri || []).map((c) => `<option value="${esc(c)}">${esc(c)}</option>`).join(""));
      if ($("#ja-firma")) $("#ja-firma").insertAdjacentHTML("beforeend", (d.firme || []).map((f) => `<option value="${f.id}">${esc(f.nume)}</option>`).join(""));
    }
    deseneaza(d.total || 0);
    if (ctx.laNumarare) ctx.laNumarare(d.total || 0, d.pe_clasa || {}, q.get("de_la"), q.get("pana_la"));
  };
  ["#ja-de-la", "#ja-pana-la", "#ja-operator", "#ja-cabinet", "#ja-firma"].forEach((s) => { const el = $(s); if (el) el.addEventListener("change", () => incarca()); });
  $("#ja-fel").addEventListener("input", () => incarca());
  $("#ja-mai-mult").addEventListener("click", () => incarca(true));
  $("#ja-pdf").addEventListener("click", async () => {
    try { await descarca(`${baza}/pdf?${filtre().toString()}`, "jurnal_actiuni.pdf"); }
    catch (e) { arataMesaj($("#ja-mesaj"), (e && e.mesaj) || "PDF-ul nu s-a putut descărca.", "eroare"); }
  });
  await incarca();
}
