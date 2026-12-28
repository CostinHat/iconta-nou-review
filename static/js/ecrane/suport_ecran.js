// suport_ecran.js — [17.5-Z25, AC1034 pct.6] Setări cont › Acces suport: șeful de cabinet acceptă, refuză sau oprește vederea de suport a
// administratorului iConta.eu. Vederea e numai în citire și ține 24 de ore de la acord.
import { api, esc, cate, dataRo, arataMesaj, confirmaCaseta } from "../api.js?v=4380f82fc7";
import { tabelDS } from "../ds_piese.js?v=4a0c9a5450";

export async function ecranSuport(corp, nav, mesajOk) {
  corp.innerHTML = `<p class="ecran-nota">Se încarcă...</p>`;
  let d;
  try { d = await api.get("/cabinet/suport"); }
  catch (e) { corp.innerHTML = `<p class="ecran-nota">${esc((e && e.mesaj) || "Accesul de suport nu s-a putut citi. Încearcă din nou.")}</p>`; return; }
  const c = d.curent;
  const stare = !c ? `<p>Nicio cerere în curs.</p>`
    : c.stare === "asteapta" ? `<p><b>iConta.eu cere să vadă aplicația cabinetului.</b></p><p>Motivul: ${esc(c.motiv)}</p><p>Cerut: ${dataRo(c.cerut_la, "cu_ora")}</p>`
      : `<p><b>Vederea de suport este deschisă până la ${dataRo(c.expira_la, "cu_ora")}.</b></p><p>Motivul: ${esc(c.motiv)}</p>`;
  corp.innerHTML = `<h2 class="pf-titlu">Acces suport</h2>
    <p class="pf-intro">Cu acordul tău, echipa iConta.eu vede ce vezi și tu, inclusiv datele firmelor, dar nu poate modifica nimic. Acordul ține ${cate(d.ore, "oră", "ore")}, îl poți opri oricând, iar fiecare deschidere rămâne în jurnal.</p>
    ${stare}<div class="fa-actiuni" id="su-act"></div><div id="su-msg"></div><h3 class="pf-subtitlu">Istoric</h3><div id="su-ist" data-actiune="GET /cabinet/suport"></div>`;
  const msg = corp.querySelector("#su-msg"), act = corp.querySelector("#su-act");
  if (mesajOk) arataMesaj(msg, mesajOk, "ok");
  const buton = (text, cls, acord, intrebare, dupa) => {
    const b = document.createElement("button");
    b.type = "button"; b.className = cls; b.textContent = text; b.dataset.actiune = "POST /cabinet/suport/{aid}";
    b.addEventListener("click", () => confirmaCaseta(act, intrebare, async () => {
      try { await api.post(`/cabinet/suport/${c.id}`, { acord }); await ecranSuport(corp, nav, dupa); }
      catch (e) { arataMesaj(msg, (e && e.mesaj) || "Răspunsul nu s-a salvat.", "eroare"); }
    }, { textOk: text }));
    act.appendChild(b);
  };
  if (c && c.stare === "asteapta") {
    buton("Sunt de acord", "buton-primar", true, `Lași echipa iConta.eu să vadă aplicația cabinetului ${cate(d.ore, "oră", "ore")}, numai în citire?`, "Acordul este dat.");
    buton("Refuz", "buton-secundar", false, "Refuzi cererea?", "Cererea este refuzată.");
  } else if (c) buton("Oprește accesul", "buton-sters", false, "Oprești vederea de suport? Se închide pe loc.", "Accesul este oprit.");
  const ce = (r) => (!r.aprobat_la ? (r.inchis_la ? "refuzată sau retrasă" : "așteaptă răspuns") : r.inchis_la ? `oprită ${dataRo(r.inchis_la, "cu_ora")}` : `până la ${dataRo(r.expira_la, "cu_ora")}`);
  tabelDS(corp.querySelector("#su-ist"), { gol: "Nicio cerere până acum.", coloane: [{ cheie: "data", titlu: "Cerut" }, { cheie: "motiv", titlu: "Motivul" }, { cheie: "stare", titlu: "Starea" }],
    randuri: d.istoric.map((r) => ({ celule: { data: dataRo(r.cerut_la, "cu_ora"), motiv: r.motiv, stare: ce(r) } })) });
}
