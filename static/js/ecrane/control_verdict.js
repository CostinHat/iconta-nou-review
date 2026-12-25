// control_verdict.js — renderer UNIC al corpului verdictului de control fiscal.
// Sursa unica pentru DETALIU (control.js) si cardul din fisa firmei (firme.js): acelasi payload
// (/control-fiscal/{id}), aceleasi sectiuni, aceleasi chei. Inainte existau trei renderere divergente,
// fiecare cu alt subset hardcodat de chei din verificari_contabile -> constatari BLOCANTE invizibile pe
// unele ecrane (cazul DANTE 24.07: cele 4 rosii pe salarii nu apareau pe cardul din fisa).
// Regula DS cap.20: sectiunile pot diferi intre ecrane, cheile dintr-o sectiune randata NU. Garda
// VERDICT_PARITATE (verificator) impune paritatea prin inventarul declarat VC_RANDATE de mai jos.
import { VERDICT_POZITIV } from "./verdict.js?v=fb322c8d48";  // [P13c] punctul unic de verdict
import { api, semnAjutor, semnAjutorGrup, ultimaCerere, pastreazaCampulActiv, cate, esc, dataRo, confirmaCaseta, arataMesaj, bani, focusFaraSalt, refuzPeRand, atributeInactiv, minusReal, baniSemn, motivLangaControl, numarCuSerie } from "../api.js?v=3a4bdf5ed0";
import { semnalHtml, rezumatHtml, tabelDSHtml, legaSemnale } from "../ds_piese.js?v=7b530358a6";   // [15.1-E3] semnale pe rând, card-rezumat, tabel DS
import { cuLegareaNir, interogareLegare } from "./nir_legare.js?v=200eda21e4";
import { ECRANE as ECRANE_DESTINATIE } from "./ecran_destinatie.js?v=b3d45000bd";   // [D2, 14.3] butonul „de lămurit” spre Date firmă
// [17.5-F8 pct. 12 a, AC221] textele gata formatate de server (constatări, cauze, remedii): suma negativă cu minusul tipografic, apoi scăpate pentru HTML
const escm = (s) => esc(minusReal(s));
import { randeazaStareSpv } from "./spv_stare.js?v=a73d995b01";  /* [deficiența 463] starea SPV a firmei, aceeași ca în fereastra firmei */

// Paleta de semafor UNICA (inlocuieste control.js CULORI + firme.js _CF_CUL — erau doua copii divergente).
export const CULORI = {
  verde:  { dot:"radial-gradient(circle at 65% 30%, #6fc494, var(--verde) 60%)", txt:"la zi",       bg:"var(--verde-fundal)" },
  galben: { dot:"radial-gradient(circle at 65% 30%, #f0cd7a, var(--galben) 60%)", txt:"de urmărit",  bg:"var(--galben-fundal)" },
  rosu:   { dot:"radial-gradient(circle at 65% 30%, #ff8a80, var(--rosu-semafor) 60%)", txt:"restanță", bg:"var(--rosu-fundal)" },
  gri:    { dot:"var(--gri-semafor)", txt:"nu se poate verifica", bg:"var(--gri-fundal-semafor)" },
};

// INVENTAR DECLARAT — paritatea 1 (RANDARE). Fiecare cheie din payload-ul `verificari_contabile` (vc)
// trebuie sa aiba aici o destinatie: o sectiune randata, sau "via d.contabil", sau marcata contor. O cheie
// noua produsa de backend fara intrare aici = EROARE in verificator (VERDICT_PARITATE, sub-regula randare),
// nu omisiune tacuta. Sursa cheilor produse: dict-ul `rezultat` din _verificari_contabile (main.py). Cap.20.
export const VC_RANDATE = {
  tva_incrucisat:        "Declarație vs contabilitate",
  d112_incrucisat:       "Declarație vs contabilitate",
  d390_incrucisat:       "Declarație vs contabilitate",
  cota_tva_conformitate: "Conformitate facturi emise",
  tva:                   "Coerență TVA (balanță)",
  documente_pozate:      "Documente pozate",
  echilibru:             "via d.contabil — Verificări contabile",
  trezorerie:            "via d.contabil — Verificări contabile",
  note:                  "__contor__ (numar de note, nu constatare)",
  note_luna:             "__contor__ (numar de note validate ale lunii, nu constatare)",
};

// [deficiența 226, comanda Costin 12.10.2026, verbatim în DECIZII] „în fereastra Control fiscal, eticheta din dreapta fiecărei firme e una
// din cele 4 stări (restanță, de urmărit, la zi, nu se poate verifica). Acum apar «neconcordanță» și «2 nu se pot verifica». Detaliul
// rămâne pe rândul de dedesubt.” PIVOT pe [08.10 retest pct.7] (eticheta = cauza: „neconcordanță”) și [eticheta_din_fapt 20.08]
// (griul cu numărul): eticheta stării = numele culorii, una din patru; numărul și cauza stau în detaliu (rândul de dedesubt, grupele
// ferestrei firmei). Aceeași funcție pentru rândul listei și pentru antetul detaliului — o singură listă de nume (CULORI.txt).
export function etichetaStare(stare) {
  return (CULORI[stare] || CULORI.gri).txt;
}

// [15.1-E3, 728.1 / 735 / 732] CATALOGUL ACȚIUNILOR unei constatări: textul problemei, „ce e de făcut” și butonul vin din ACEEAȘI intrare, deci nu mai pot spune
// lucruri diferite („Contabilizează statul de plată” cu buton „Contabilizează facturile”). Cheia (`cod`) o dă serverul pe remediu
// (`core/control_incrucisat.py`, `core/audit_preluare.py`); `ecran` = o cheie din ECRANE_DESTINATIE (butonul deschide ecranul), altfel butonul are felul lui.
export const ACTIUNI_REMEDIU = {
  contabilizeaza_stat: { problema: "Statul de plată al lunii nu e contabilizat", deFacut: "Contabilizează statul de plată din Salariați.", eticheta: "Contabilizează statul de plată", ecran: "salarii" },
  contabilizeaza_facturi: { deFacut: "Contabilizează facturile listate.", eticheta: "Contabilizează facturile" },
  regularizeaza_tva: { deFacut: "Regularizează TVA-ul perioadei, în Închidere lună.", eticheta: "Regularizează TVA-ul perioadei" },
  importa_solduri: { deFacut: "Importă soldurile pe parteneri (Import date), apoi reia auditul.", eticheta: "Importă soldurile", ecran: "import_solduri" },
  date_firma: { deFacut: "Completează datele firmei (Date firmă).", eticheta: "Deschide Date firmă", ecran: "date_firma" },
  // [17.5-Q8, FINAL.9 / F183] divergența auditului de preluare are butonul ei spre pasul de import care o repară (`audit_preluare._pas_import`: remediu.pas)
  importa_pas: { deFacut: "Deschide pasul de import numit, încarcă fișierul corectat primit de la contabilul anterior, apoi reia auditul.", eticheta: "Deschide importul" },
};

// codul acțiunii unei constatări: cel dat de server, sau — pentru remediile fără cod — cel care se vede din fel (profil fiscal incomplet -> Date firmă)
function codActiune(r) {
  if (!r) return null;
  if (r.cod && ACTIUNI_REMEDIU[r.cod]) return r.cod;
  if (r.fel === "regularizare_tva") return "regularizeaza_tva";
  if (r.fel === "investigatie" && /profil fiscal incomplet/i.test(r.cauza || "")) return "date_firma";
  return null;
}

// butonul S al unei acțiuni din catalog (lângă semnalul ei); `data-ecran-destinatie` îl leagă `legaVerdict`
function butonActiune(cod, r) {
  const a = ACTIUNI_REMEDIU[cod];
  if (cod === "importa_pas") return `<button type="button" class="buton-secundar buton-s" data-ecran-destinatie="import_pas" data-pas="${esc(r.pas || "")}" data-fara-actiune="deschide pasul de import care repară divergența">Deschide ${esc(r.pas || "importul")}</button>`;
  // [17.5-F8 pct. 4, AC232] remediul cu perioadă (statul de plată al lunii) poartă luna constatării: ecranul se deschide pe ea, nu pe luna de lucru
  const per = r && r.an && r.luna ? ` data-an="${esc(String(r.an))}" data-luna="${esc(String(r.luna))}"` : "";
  if (a.ecran) return `<button type="button" class="buton-secundar buton-s" data-ecran-destinatie="${esc(a.ecran)}"${per} data-fara-actiune="deschide ecranul în care se face acțiunea">${esc(a.eticheta)}</button>`;
  if (cod === "regularizeaza_tva") return `<button type="button" class="buton-secundar buton-s cf-regulariza-tva" data-actiune="POST /tenants/{tenant_id}/inchidere/regularizare-tva" data-an="${esc(String(r.an))}" data-luna="${esc(String(r.luna))}">${esc(a.eticheta)}</button>`;
  const areFacturi = (r.facturi || []).length > 0;   // contabilizeaza_facturi
  return `<button type="button" class="buton-secundar buton-s cf-incr-btn" data-actiune="POST /tenants/{tenant_id}/facturi/{factura_id}/contabilizeaza" data-facturi="${esc((r.facturi || []).join(","))}"${
    areFacturi ? "" : atributeInactiv("Constatarea nu are facturi de contabilizat din aplicație; remediul e cel scris în detalii.")}>${esc(a.eticheta)}</button>`;
}

// [17.5-F154, AC325] refuzul unei declarații care știe unde se repară (remediul cu `ecran` + `camp_ecran`, `control_incrucisat._cu_destinatia_refuzului`):
// butonul stă lângă ACEST refuz și deschide fișa partenerului numit, cu câmpul cerut (județul) în vedere și cu focus, în firma constatării
function butonDestinatieRefuz(r) {
  if (!r || !r.ecran || !ECRANE_DESTINATIE[r.ecran]) return "";
  return `<button type="button" class="buton-secundar buton-s" data-ecran-destinatie="${esc(r.ecran)}"${r.camp_ecran ? ` data-camp="${esc(r.camp_ecran)}"` : ""} data-fara-actiune="deschide fișa partenerului numit în refuz, cu câmpul cerut">${esc(r.eticheta_ecran || "Deschide")}</button>`;
}

const TON_STARE = { verde: "ok", rosu: "eroare", galben: "avertisment", gri: "info" };   // `stareAfisata` coboară roșul la galben: „eroare” nu apare pe o constatare, numai pe restanțe și pe facturile SPV depășite

// [15.1-E3, 731] o constatare = un semnal pe rând de 36 px; temeiul, cauza și „ce e de făcut” stau pliate; acțiunea e butonul S lângă semnal
function semnalConstatare(c) {
  const st = stareAfisata(c.stare);
  const r = c.remediu;
  const cod = codActiune(r);
  const deFacut = c.ciorne?.length && !cod ? "Deschide notele pentru a vedea ce intră în decont și ce diferență rămâne." : cod && ACTIUNI_REMEDIU[cod].deFacut ? ACTIUNI_REMEDIU[cod].deFacut : (r && r.actiune) || "";
  const detalii = (c.temei ? `<p class="cf-incr-temei">${escm(c.temei)}</p>` : "")
    + (r ? `<p class="cf-incr-remediu"><b>${escm(r.cauza || "")}</b>${deFacut ? `<br>Ce e de făcut: ${escm(deFacut)}` : ""}</p>` : "");
  // [17.5-X7, a.10] fără note în ciornă pe cont (câmpul `diferenta_neexplicata` dat de server, nu textul afișat) diferența stă în ACELAȘI rând al constatării, în partea vizibilă
  // (textul scurt al semnalului = prima propoziție, deci punctul final al mesajului se mută după diferență); nu mai există un al doilea rând pentru aceeași diferență
  const semnal = semnalHtml({ propozitieIntreaga: true, rezumat: c.rezumat || "", ton: TON_STARE[st] || "avertisment", text: c.diferenta_neexplicata ? `${String(c.mesaj || "").replace(/\.\s*$/, "")} · ${c.diferenta_neexplicata}.` : (c.mesaj || ""), detaliiHtml: detalii, actiuneHtml: cod ? butonActiune(cod, r) : c.ciorne?.length
    ? `<button type="button" class="buton-secundar buton-s cf-vezi-note" data-fara-actiune="arată notele din comparație">Vezi notele (${c.ciorne.length})</button>` : butonDestinatieRefuz(r) });
  // [17.5-W, AC185] câte note în ciornă ating contul comparat (`explicatie_ciorne`, textul îl face serverul): rând informativ imediat sub constatare, ca să nu
  // schimbe numărul rândurilor non-info; prima propoziție (cifrele) se vede fără deschiderea detaliilor. Cu note în ciornă rândul rămâne separat, neschimbat.
  // [17.5-Q12, F169 / F031] cu notele în ciornă numite: fiecare notă (sensul, suma, documentul, locul față de decont) cu legătura ei spre Registrul jurnal,
  // iar prima propoziție a rândului informativ e reconcilierea până la rest (`reconciliere_ciorne`, serverul), nu numai numărul și suma ciornelor
  const note = (c.ciorne || []);
  const loc = { in_decont: "în decont", raport_z: "raport Z nevalidat — nu e în decont", exclusa: "factură exclusă din decont", fara_document: "fără document de decont" };
  const lista = note.length ? `<ul class="cf-ciorne-lista">${note.map((n) => `<li><button type="button" class="btn-link cf-nota" data-nota="${esc(String(n.nota_id))}" data-an="${esc(String(n.an || ""))}" data-luna="${esc(String(n.luna || ""))}"
      data-fara-actiune="deschide nota în Registrul jurnal">${esc(n.eticheta_nota || "nota")}</button> · ${esc(n.document || n.descriere || "")} · ${esc(n.sens || "")} ${esc(baniSemn(n.suma))} lei · ${esc(loc[n.fel] || "")}</li>`).join("")}</ul>` : "";
  // rândul vizibil rămâne explicația ciornelor (prima propoziție: câte note, ce sumă); reconcilierea și notele, una câte una, stau în detaliile lui
  // [17.5-F154, F169 / F031] rezultatul fără regularizare (`regularizare` de la server): rândul informativ al explicației (componentele, restul efectiv)
  // rămâne și când un rest real e spus ca „diferență neexplicată” pe rândul constatării; constatarea unui cont poartă `data-reconciliere-cont`
  const randuri = semnal + (c.explicatie_ciorne && (!c.diferenta_neexplicata || c.regularizare) ? semnalHtml({ propozitieIntreaga: true, ton: "info", text: c.explicatie_ciorne,
    detaliiHtml: (c.reconciliere_ciorne ? `<p class="cf-incr-temei pe-randuri">${escm(c.reconciliere_ciorne)}</p>` : "") + lista }) : "");
  return c.cont ? `<div class="cf-reconciliere" data-reconciliere-cont="${esc(String(c.cont))}">${randuri}</div>` : randuri;
}

// constatările aceleiași acțiuni repetate (statul de plată necontabilizat, câte una pe contribuție) devin UN SINGUR card-rezumat cu butonul lui;
// restul rămân semnale pe rând
function constatariPeRanduri(items) {
  const cs = items.filter((c) => codActiune(c.remediu) === "contabilizeaza_stat");
  const inCard = cs.length > 1 ? new Set(cs) : new Set();
  let card = "";
  if (cs.length > 1) {
    const a = ACTIUNI_REMEDIU.contabilizeaza_stat;
    const ton = cs.some((c) => stareAfisata(c.stare) !== "verde") ? "avertisment" : "ok";
    card = rezumatHtml({ ton, text: `${a.problema} (${cate(cs.length, "contribuție", "contribuții")})`, detaliiHtml: cs.map((c) => `<p class="cf-incr-temei pe-randuri">${escm(c.mesaj || "")}</p>`).join(""), actiuneHtml: butonActiune("contabilizeaza_stat", cs[0].remediu) });
  }
  return card + items.filter((c) => !inCard.has(c)).map(semnalConstatare).join("");
}

// anatomie constatare (dot + mesaj + temei + remediu) — renderer unic pt «Verificari contabile» si audit.
// [01.09.2026] EXPORTAT: ecranul supervizorului randeaza aceeasi anatomie. A doua randare a ei ar
// diverge, iar TEMEIUL — partea ceruta explicit de Costin — e prima care s-ar pierde.
// [deficiența 220, decizia Costin 10.10.2026: „Roșu înseamnă termen depășit.”] În Control fiscal roșul e al RESTANȚELOR (termen trecut,
// nedepusă). O constatare — neconcordanță, declarație nedepusă înainte de termen, verificare contabilă eșuată, audit divergent — se
// arată cel mult galben. Serverul păstrează severitatea verificatorului (porțile cozii și alertele o folosesc); aici e numai culoarea.
// Gard: regula ROSU_DOAR_RESTANTA din verificator + `core/test_rosu_termen_depasit.py`.
export function stareAfisata(s) { return s === "rosu" ? "galben" : s; }

export function randA(c) {
  return semnalConstatare(c);
}

// [D2, 14.3] o constatare care știe ecranul unde se lămurește („de lămurit”: răspunsul OSS din Date firmă) trimite acolo; una fără ecran nu are ce trimite
function trimiteLaEcran(x) {
  if (!x.ecran) return "";
  return `<button type="button" class="buton-secundar buton-s" data-ecran-destinatie="${esc(x.ecran)}" data-fara-actiune="deschide ecranul în care se lămurește">${esc(x.eticheta_ecran || "Deschide")}</button>`;
}

// constatare cu remediu EXECUTABIL — pt cross-check-uri: același semnal pe rând
function randConst(c) {
  return semnalConstatare(c);
}

// [15.1-E3, 731] declarațiile cu termen (Restanțe / De urmărit / La zi / Înainte de preluare) = tabelul DS: Declarație · Perioadă · Termen · Stare · acțiuni XS
// (cel mult 2 pe rând). `stare` = pastila coloanei „Stare”; marcarea „în afara iConta.eu” e butonul XS al rândului, nu text apăsabil.
function randDecl(arr, stare, marcabil = false) {
  // [08.10, decizia Costin U2] „O declarație anterioară se poate marca «depusă în afara iConta», cu recipisă opțională.”
  // [retest 08.10 pct.10] o MARCARE („în afara iConta.eu” / „de contabilul anterior”) se poate modifica sau anula
  const atr = (x) => `data-tip="${esc(x.tip)}" data-an="${x.an}" data-luna="${x.luna}" data-perioada="${esc(x.perioada || "")}"`;
  const marcare = (x) => x.extern ? `
      <button type="button" class="buton-secundar buton-xs buton-fara-rupere cf-extern-btn" data-actiune="POST /control-fiscal/{tenant_id}/depusa-extern" aria-label="Modifică marcarea" title="Modifică marcarea" ${atr(x)}>Modifică</button>
      <button type="button" class="buton-secundar buton-xs buton-fara-rupere cf-extern-anuleaza" data-actiune="POST /control-fiscal/{tenant_id}/depusa-extern/anuleaza" aria-label="Anulează marcarea" title="Anulează marcarea" ${atr(x)}>Anulează</button>`
    : (!marcabil || !x.luna) ? "" : `
      <button type="button" class="buton-secundar buton-xs cf-extern-btn" data-actiune="POST /control-fiscal/{tenant_id}/depusa-extern" ${atr(x)}>Marchează depusă în afara iConta.eu</button>`;
  return tabelDSHtml({
    coloane: [{ titlu: "Declarație", latime: "12ch", cls: "mig-sold-cont" }, { titlu: "Perioadă", latime: "14ch", cls: "cf-perioada" }, { titlu: "Termen", latime: "20ch", cls: "cf-termen" },
      { titlu: "Stare", tip: "stare", latime: "auto" }, { titlu: "", tip: "actiuni", latime: "400px" }],
    randuri: arr.map((x) => ({ atribute: { "data-cheie": `${x.tip || ""}-${x.an || ""}-${x.luna || ""}` },
      celule: [(x.tip || "").toUpperCase(), x.perioada || "", "termen " + dataRo(x.termen)],
      stare: Object.assign({ titlu: x.motiv || "" }, typeof stare === "function" ? stare(x) : stare), actiuniHtml: marcare(x) })),
    subsol: cate(arr.length, "declarație", "declarații"), randCls: "cf-rand-decl",
  });
}
// rand de declaratie fara termen (Nu se poate verifica / Nu se datoreaza) — doar tip + motiv.
// [R6 21.08.2026] Un motiv poate primi un SEMNAL: o depunere care îl pune la îndoială. Varianta (b),
// decisă de Costin: fiecare semnal stă lângă afirmația pe care o contrazice, nu într-un grup propriu —
// contradicția (defect al NOSTRU) și opinia (informație) cer lucruri diferite de la contabil.
// Semnalele care nu-și găsesc perechea NU dispar: se randează la coada grupului. Un semnal pierdut
// tăcut ar fi exact clasa de defect pe care mecanismul ăsta o vânează.
// [P3 21.08.2026] Domeniul unei afirmații, în limba contabilului. Felul NU se tipărește — contabilul
// n-are ce face cu „absenta_observatie" — dar își face treaba: decide CE se poate scrie ca perioadă.
// Oglinda lui `core/afirmatii.domeniu_text`; dacă afirmația n-are domeniu prin natura ei (`statut`),
// nu se inventează unul. Efectul care a cerut-o: D300 apărea și în «De urmărit · iul», și în «Nu pot
// verifica» fără nicio perioadă, deci cele două păreau să se contrazică deși vorbeau de luni diferite.
// „2025-12" -> „12.2025": acelasi registru ca restul ecranului (termene, blocaje), nu ISO. Vazut
// privind captura: „din 2025-12" statea langa „iul" in aceeasi lista, doua formate pentru acelasi fel
// de lucru.
// [Retest 2, pct.14] „perioade în trei formate («iun», «T3», «03.2026», «04/2026»)” — DS cap.4 v2.85: luna „LL/AAAA”, trimestrul
// „T3/2026”, anul „2026”. Perioada faptului vine gata de la server (`perioada`); domeniul unei necunoașteri se scrie la fel.
const _luniAn = (s) => (/^\d{4}-\d{2}$/.test(s || "") ? `${s.slice(5)}/${s.slice(0, 4)}` : (s || ""));

function domeniuAfirmatie(x) {
  if (x.fel === "fapt") return x.perioada || (x.luna ? dataRo(new Date(x.an, x.luna - 1, 1), "luna_an_numeric") : String(x.an || ""));
  if (x.fel === "necunoastere") {
    const dd = x.domeniu_de || "", dp = x.domeniu_pana || "";
    if (/^\d{4}-01$/.test(dd) && dp === `${dd.slice(0, 4)}-12`) return dd.slice(0, 4);   // un an întreg
    const de = _luniAn(dd), pana = _luniAn(dp);
    if (de && pana) return de === pana ? de : `${de} – ${pana}`;
    return de ? `din ${de}` : "";
  }
  return "";
}

// [17.5-S, 749] eticheta declarației stă o singură dată: motivul care o repetă la început («D205 — nu se poate verifica: …») pierde prefixul «<tip> — »; domeniul rămâne în șablon
// [17.5-Q, 749.1] la fel prefixul fără liniuță («D301 nu se datorează — …» → «nu se datorează — …»): eticheta o pune șablonul; codul citat mai departe în motiv rămâne
export function motivFaraEticheta(x) {
  const motiv = String(x.motiv || ""), tip = (x.tip || "").toUpperCase();
  if (!tip) return motiv;
  for (const prefix of [`${tip} — `, `${tip} `]) if (motiv.toUpperCase().startsWith(prefix) && motiv.length > prefix.length) return motiv.slice(prefix.length);
  return motiv;
}

function randMotiv(arr, semnale = [], felCls = "") {
  const folosite = new Set();
  const potrivite = (x) => semnale.filter((s, i) => {
    const acelasiTip = s.tip === x.tip;
    const acelasiInterval = x.an == null || (s.an === x.an && s.luna === x.luna);
    if (acelasiTip && acelasiInterval) { folosite.add(i); return true; }
    return false;
  });
  const randSemnal = (s) => semnalHtml({ propozitieIntreaga: true, ton: "avertisment", text: s.mesaj || "" });
  // [15.1-E3, 731] fiecare declarație „de lămurit” / „nu se datorează” = un semnal pe rând (informativ); motivul întreg și temeiul stau pliate
  const corp = arr.map((x) => semnalHtml({ propozitieIntreaga: true, ton: "info",
    text: `${(x.tip || "").toUpperCase()}${domeniuAfirmatie(x) ? " " + domeniuAfirmatie(x) : ""} — ${motivFaraEticheta(x)}`,
    detaliiHtml: (x.surse_consultate ? `<p class="cf-incr-temei">Căutat în: ${esc(x.surse_consultate)}</p>` : "")
      + (x.temei_completitudine ? `<p class="cf-incr-temei">Pe ce se sprijină: ${esc(x.temei_completitudine)}</p>` : ""),
    actiuneHtml: trimiteLaEcran(x) }) + potrivite(x).map(randSemnal).join("")).join("");
  const orfane = semnale.filter((_, i) => !folosite.has(i));
  return corp + (orfane.length
    ? orfane.map(randSemnal).join("") : "");
}
// verificare booleana (echilibru/tva/documente) — dot verde/rosu dupa .ok.
function randVerif(eticheta, ok, detaliu) {
  return `<div class="cf-verif">
    <span class="cf-verif-dot" style="background:${ok ? "var(--verde)" : "var(--galben)"}"></span>
    <span class="cf-verif-txt">${eticheta}${detaliu ? ` <span class="tip-micut">${detaliu}</span>` : ""}</span>
  </div>`;
}

const RANG = { rosu: 3, galben: 2, gri: 1, verde: 0 };
// [15.1-E3, 733] un grup al verdictului: titlu de grup DS (14 px, majuscule, gri) într-un chenar de 1 px cu colțuri de 12 px; culoarea stării stă în pastilă / banda semnalului, nu în titlu
const grup = (titlu, corp, { id = "", cls = "", stare = "", ajutor = "" } = {}) => `<section class="ds-grup cf-grup ${cls}"${id ? ` id="${id}"` : ""}><h3 class="ds-grup-titlu cf-grup-titlu ${stare} ${cls}">${titlu}${ajutor ? ` <span class="semne-ajutor">${ajutor}</span>` : ""}</h3>${corp}</section>`;   // [17.5-R, R4] `ajutor`: semnele «?» ale grupului, alăturate pe titlu   // `stare` rămâne pe titlu ca marcaj (clasa de stare a grupului); culoarea o dă pastila, titlul de grup e gri
// etichetele constatarilor incrucisate care apar deja in «Declaratie vs contabilitate» -> filtrate din
// «Verificari contabile» ca sa nu se dubleze (sumarul lor e in contabil, constatarea intreaga e in incrucisat).
// [08.10, decizia Costin U2] și variantele „nedeclarat” (nimic depus pe perioadă) — oglinda lui uc_comun.ETICHETE_INCRUCISAT
// [deficiența 463] constatările e-Factura stau în secțiunea lor («e-Factura — transmiterea în SPV»); oglinda lui uc_comun.ETICHETA_SPV_*
const DEJA_IN_EFACTURA = ["Facturi netransmise în SPV după termen", "SPV fără drept pe firmă"];
const DEJA_IN_INCRUCISAT = ["TVA declarat diferă de contabilitate", "Salarii declarate diferă de contabilitate",
  "Operațiuni intracomunitare declarate diferă de evidență", "Facturi emise cu cotă TVA greșită pentru perioadă",
  "TVA nedeclarat", "Salarii nedeclarate", "Operațiuni intracomunitare nedeclarate"];

// RENDERER UNIC al corpului. Primeste payload-ul d de la /control-fiscal/{id}. Sectiunile difera de la ecran
// la ecran doar prin ce anteta/pastila pune APELANTUL deasupra; corpul (constatarile) e IDENTIC. opt.mod e
// rezervat pentru diferente cosmetice viitoare, NU pentru a ascunde constatari.
function corpAudit() {
  const info = (text, detaliiHtml) => semnalHtml({ propozitieIntreaga: true, ton: "info", text, detaliiHtml });
  return `<div class="cf-decl" id="cf-audit-zona">
      ${info("Coerența internă a pachetului preluat de la contabilul anterior.", `<p class="cf-incr-temei">Balanță, solduri parteneri, mijloace fixe, istoric declarații, registru PFA. Raport datat, repetabil pe măsură ce apar documentele; primul audit rămâne păstrat.</p>`)}
      <div id="cf-audit-istoric"></div>
      <button class="buton-primar" id="cf-audit-run" data-actiune-principala data-actiune="POST /control-fiscal/{tenant_id}/audit-preluare">Rulează auditul de preluare</button>
    </div>`;
}

export function ecranAuditPreluare(corp, nav, firma) {
  corp.innerHTML = `<h2 class="pf-titlu">Audit de preluare ${semnAjutor("F183")}</h2>` + corpAudit();
  legaVerdict(corp, nav, firma);
}

export function randeazaCorpVerdict(d, opt = {}) {
  const vc = d.verificari_contabile || {};
  // [C4, decizie 23.07] restantele: lista plata (fara grupare pe tip), sortata pe vechimea depasirii
  // termenului (cel mai vechi intai; ISO -> sort lexical). Acelasi criteriu pe ambele ecrane, prin renderer.
  const lipsa = (d.lipsa || []).slice().sort((a, b) => (a.termen || "").localeCompare(b.termen || ""));
  const urmarit = (d.urmarit || []).slice().sort((a, b) => (a.termen || "").localeCompare(b.termen || ""));
  const confirmate = d.confirmate || [];
  // [DESIGN_SYSTEM cap.8 — semafor: ordine roșu→galben→verde + tokeni de culoare] «La zi» (verde) =
  // depus LA termen. O depunere DUPĂ termen nu e verde, dar nici restanță (roșu) -> categorie proprie
  // (chihlimbar/galben), informativă. NU urcă pastila firmei (control_fiscal_api._stare neatins).
  const cu_intarziere = d.cu_intarziere || [];
  const inainte = (d.inainte_de_preluare || []).slice().sort((a, b) => (a.termen || "").localeCompare(b.termen || ""));
  const neclar = d.neclar || [];
  const neaplicabile = d.neaplicabile || [];
  // [R6] depuneri fara obligatie pereche: „contrazice" langa «Nu se datoreaza», „opinie" langa
  // «Nu se poate verifica». NU urca pastila (control_fiscal_api._stare neatins): rosul pastilei inseamna
  // „ai restante"; o incoerenta de verdict e un defect al nostru, nu o datorie a firmei.
  const semnale = d.depuneri_fara_obligatie || [];
  const contraziceri = semnale.filter((x) => x.fel === "contrazice");
  const opinii = semnale.filter((x) => x.fel === "opinie");

  const ST_RESTANTA = { text: "restanță", ton: "eroare" }, ST_URMARIT = { text: "de urmărit", ton: "avertisment" }, ST_INTARZIERE = { text: "depusă cu întârziere", ton: "avertisment" },
    ST_LA_ZI = { text: "la zi", ton: "ok" }, ST_INAINTE = { text: "înainte de preluare", ton: "info" };
  const declaratii = `
    ${lipsa.length ? grup(`Restanțe (${lipsa.length})`, `<div class="cf-decl">${randDecl(lipsa, ST_RESTANTA, true)}</div>`, { stare: "cf-rosu" }) : ""}
    ${urmarit.length ? grup(`De urmărit (${urmarit.length})`, `<div class="cf-decl">${randDecl(urmarit, ST_URMARIT)}</div>`, { stare: "cf-galben" }) : ""}
    ${neclar.length || opinii.length ? grup(`Nu se poate verifica (${neclar.length})`, `<div class="cf-decl">${randMotiv(neclar, opinii, "cf-semnal-opinie")}</div>`) : ""}
    ${neaplicabile.length || contraziceri.length ? grup(`Nu se datorează (${neaplicabile.length})`, `<div class="cf-decl">${randMotiv(neaplicabile, contraziceri, "cf-semnal-contra")}</div>`) : ""}
    ${cu_intarziere.length ? grup(`Depuse cu întârziere (${cu_intarziere.length})`, `<div class="cf-decl">${randDecl(cu_intarziere, ST_INTARZIERE)}</div>`, { stare: "cf-galben" }) : ""}
    ${confirmate.length ? grup(`La zi (${confirmate.length})`, `<div class="cf-decl">${randDecl(confirmate, ST_LA_ZI)}</div>`, { stare: "cf-verde" }) : ""}
    ${inainte.length ? grup(`Înainte de preluare în iConta.eu — până la ${esc(d.luna_inainte_de_preluare || "")} (${inainte.length}, nu se numără la restanțe)`,
      semnalHtml({ propozitieIntreaga: true, ton: "info", text: `Dinainte de preluare: ${cate(inainte.length, "declarație", "declarații")} — nu se numără la restanțe`,
        actiuneHtml: `<button type="button" class="buton-secundar buton-s cf-inainte-btn" data-fara-actiune="deschide declarațiile de dinainte de preluare, în fereastra lor">Vezi declarațiile</button>` })
      + `<template class="cf-inainte-sablon"><div class="cf-inainte">
        <p class="cf-incr-temei">Luna preluării în iConta.eu e ${esc(d.luna_preluare || "")}${d.luna_preluare_din ? ` (${esc(d.luna_preluare_din)})` : ""}: declarațiile pe ${esc(d.luna_preluare || "")} și după se numără la restanțe, cele până la ${esc(d.luna_inainte_de_preluare || "")} nu se numără la restanțe. O declarație depusă în afara iConta.eu sau de contabilul anterior se marchează pe rândul ei.</p>
        <div class="dec-bara"><button class="buton-secundar buton-s cf-anterior-toate" data-actiune="POST /control-fiscal/{tenant_id}/depuse-anterior"
          data-perioade='${esc(JSON.stringify(inainte.filter((x) => x.luna && !x.extern).map((x) => ({ tip: x.tip, an: x.an, luna: x.luna }))))}'${
          /* [lotul 13, 675 — DS cap.1] butonul stă și când nu mai e nimic de marcat: inactiv, cu motivul */
          inainte.some((x) => x.luna && !x.extern) ? "" : atributeInactiv("Toate declarațiile de dinainte de preluare sunt marcate.")}>Marchează toate ca depuse de contabilul anterior</button></div>
        <div class="cf-decl">${randDecl(inainte, ST_INAINTE, true)}</div></div></template>`, { cls: "cf-inainte-titlu" }) : ""}`;

  // «Declaratie vs contabilitate» — vc.tva_incrucisat/d112_incrucisat/d390_incrucisat (aceeasi anatomie) + d.reconciliere_surse.
  // [deficiența 484, lotul 12: „Control încrucișat: confruntarea declarații–contabilitate nu rulează”] (1) confruntarea rula pe luna în
  // curs, unde nu e nimic de comparat („coincid” pe 0 cu 0), iar luna care chiar se declară nu apărea nicăieri — acum serverul confruntă
  // luna încheiată (`control_fiscal_api.luna_confruntata`) și ecranul o SPUNE; (2) reconcilierea fiecărei declarații datorate cu
  // documentele perioadei (D300, D394, D390, D301, D112, D406, D100, D101, D205: `reconciliere_surse`) se calcula și nu se arăta
  // deloc — acum are rândurile ei, fiecare cu numele declarației.
  // [15.1-E3, 731] fiecare constatare e un semnal pe rând (36 px) cu „ce e de făcut” pliat; textele explicative lungi stau pliate sub un semnal informativ.
  const info = (text, detaliiHtml = "", rezumat = "") => semnalHtml({ propozitieIntreaga: true, ton: "info", text, detaliiHtml, rezumat });
  const recon = d.reconciliere_surse || null;
  const sectIncrucisat = (() => {
    const verificatori = [vc.tva_incrucisat, vc.d112_incrucisat, vc.d390_incrucisat].filter(Boolean);
    const cuFinding = verificatori.filter((v) => (v.constatari || []).length);
    // [Retest 2, pct.9] ce nu se aplică firmei (D390 față de D300 la un neplătitor) se spune explicit, nu se tace
    const neaplic = verificatori.flatMap((v) => v.nu_se_aplica || []);
    // [17.5-X, 484] cât D300 diferă de contabilitate, rândul «Recalculul din documentele perioadei confirmă cifrele declarației generate» al D300 nu se mai spune
    // (confirmarea ar contrazice diferența de deasupra): un singur mesaj despre aceeași diferență
    const difera = ((vc.tva_incrucisat || {}).constatari || []).some((c) => c.stare && c.stare !== "verde");
    const reconRand = ((recon && recon.constatari) || []).filter((c) => !(difera && c.declaratie === "d300" && c.stare === "verde"));
    // [17.5-X, 484] selectorul lunii comparate: eticheta «Luna comparată», opțiunile «LL/AAAA» (de la cea mai veche lună cu note până la ultima lună încheiată)
    const luniComp = d.luni_comparabile || [], aleasa = d.luna_comparata || {};
    const selectorLuna = luniComp.length ? `<div class="camp camp-mic cf-luna-comp"><label class="camp-eticheta" for="cf-luna-comparata">Luna comparată</label>
      <select id="cf-luna-comparata" class="camp-input cf-luna-comparata"><option value="" data-alege disabled hidden>— alege luna —</option>${luniComp.map((x) => `<option value="${x.an}-${x.luna}"${x.an === aleasa.an && x.luna === aleasa.luna ? " selected" : ""}>${esc(x.eticheta)}</option>`).join("")}</select></div>` : "";
    if (!selectorLuna && !cuFinding.length && !neaplic.length && !reconRand.length) return "";
    // [lotul 14, 694] fiecare comparație își arată perioada (D300 / D390 pe perioada fiscală completă, D112 pe lună), nu „luna în curs”
    const perioade = [["D300", vc.tva_incrucisat], ["D112", vc.d112_incrucisat], ["D390", vc.d390_incrucisat]].filter(([, v]) => v && v.perioada);
    const antet = selectorLuna + (perioade.length ? `<div id="cf-perioade">${info(`Perioada comparată: ${perioade.map(([n, v]) => `${n} ${v.perioada}`).join(" · ")}`, `<p class="cf-incr-temei">Ultima perioadă încheiată, a cărei declarație se depune.</p>`)}</div>` : "");
    // fiecare rând al reconcilierii poartă numele declarației: „D300 (decont TVA): Recalculul … confirmă cifrele declarației.”
    const cuNume = (c) => (c.eticheta && !String(c.mesaj || "").startsWith(c.eticheta)
      ? Object.assign({}, c, { mesaj: `${c.eticheta}: ${c.mesaj || ""}` }) : c);
    const limite = cuFinding.map((v) => v.limita).concat(recon && recon.limita ? [recon.limita] : []).filter(Boolean);
    // [17.5-F8 pct. 4, AC232] remediul unei constatări poartă luna comparației (verificatorul o știe: `an`, `luna`), ca ecranul remediului să se deschidă pe ea
    const cuLuna = (v) => (c) => (c.remediu && v.an && v.luna && !c.remediu.an ? Object.assign({}, c, { remediu: Object.assign({}, c.remediu, { an: v.an, luna: v.luna }) }) : c);
    const dinConstatari = cuFinding.flatMap((v) => (v.constatari || []).map(cuLuna(v)));
    return grup("Declarație vs contabilitate", `<div class="cf-decl" id="cf-incrucisat">${antet}${constatariPeRanduri(dinConstatari)}${
      reconRand.length ? info("Declarațiile recalculate din documente") + constatariPeRanduri(reconRand.map(cuNume)) : ""}${
      neaplic.map((t) => info(t)).join("")}${limite.map((t) => info(t, "", t === vc.d390_incrucisat?.limita && t.startsWith("Verificat: D390 bunuri IC")
        ? "Verificat: bunurile declarate în D390 față de contabilitatea validată și față de ultimul D300 depus." : "")).join("")}</div>`, { ajutor: semnAjutorGrup(["F169", "F163", "F162"], "Declarație vs contabilitate") });
  })();

  // «Conformitate facturi emise» — vc.cota_tva_conformitate.
  const sectCota = (() => {
    const cf = vc.cota_tva_conformitate;
    if (!cf || !(cf.constatari || []).length) return "";
    return grup("Conformitate facturi emise", `<div class="cf-decl">${constatariPeRanduri(cf.constatari || [])}${cf.limita ? info(cf.limita) : ""}</div>`, { ajutor: semnAjutor("F184") });
  })();

  // «Coerenta TVA (balanta)» — vc.tva (coerenta bruta 4427/4426; distincta de tva_incrucisat = D300 vs contab).
  const sectTva = (() => {
    const t = vc.tva;
    if (!t) return "";
    // [deficiența 211] neplătitorul de TVA: verificarea nu are subiect — se spune, gri, fără bulină verde
    if (t.nu_se_aplica) return grup("Coerență TVA (balanță)", `<div class="cf-decl">${info(t.nu_se_aplica)}</div>`);
    // [694.1 c, 14.3] fiecare cifră își spune perioada, iar o neconcordanță cu decontul nu e verde
    const np = t.nepotrivire;
    const ok = (t.suma === 0 || !!t.rezultat) && !np;
    const la = t.la_data ? ` la ${dataRo(t.la_data)}` : "";
    const fel = (r) => (r === "de_plata" ? "de plată" : (r === "de_recuperat" ? "de recuperat" : ""));
    // [17.5-Q12, F022] cele două cifre ale TVA de plată se spun ÎMPREUNĂ, cu perioada, baza de comparație și proveniența fiecăreia — nu două verdicte
    // care se contrazic. Balanța: notele validate până la data ei, cumulat (4427 credit − 4426 debit: `nota.suma` = cea mai mică, `suma` = diferența);
    // decontul: documentele perioadei lui (D300 depus sau generat azi). Din balanță se desparte rulajul perioadei decontului (rândurile 4427 / 4426
    // din «Declarație vs contabilitate») de soldul rămas din perioadele dinainte, nereglat (fără nota de regularizare a TVA, 4423 / 4424 rămân 0).
    const incr = (vc.tva_incrucisat && vc.tva_incrucisat.constatari) || [];
    const pe = (cont) => incr.find((c) => c.cont === cont);
    const c27 = pe("4427"), c26 = pe("4426");
    const min = t.nota && t.nota.suma != null ? Number(t.nota.suma) : null;
    const col = min == null ? null : (t.rezultat === "de_plata" ? min + Number(t.suma || 0) : min);
    const ded = min == null ? null : (t.rezultat === "de_plata" ? min : min + Number(t.suma || 0));
    const per = (vc.tva_incrucisat && vc.tva_incrucisat.perioada) || (np && np.perioada) || "";
    const sursa = c27 && c27.sursa_declarat === "depus" ? "depus (rândurile salvate la depunere)" : "generat azi din documentele perioadei";
    const rand = (x) => `<p class="cf-incr-temei pe-randuri">${x}</p>`;
    const detalii = np && col != null && c27 && c26 ? [
      rand(`Balanța${la} (note validate, cumulat): 4427 credit ${esc(baniSemn(col))} lei − 4426 debit ${esc(baniSemn(ded))} lei = ${fel(t.rezultat)} ${esc(baniSemn(t.suma || 0))} lei.`),
      rand(`D300 ${esc(per)} (${esc(sursa)}): colectată ${esc(baniSemn(c27.declarat))} lei (rd.19), deductibilă ${esc(baniSemn(c26.declarat))} lei (rd.30), rezultat ${fel(np.rezultat)} ${esc(baniSemn(np.declarat))} lei.`),
      rand(`În balanță, perioada ${esc(per)}: 4427 ${esc(baniSemn(c27.contabil))} lei, 4426 ${esc(baniSemn(c26.contabil))} lei; din perioadele dinainte, nereglat prin nota de regularizare a TVA: 4427 ${esc(baniSemn(col - Number(c27.contabil)))} lei, 4426 ${esc(baniSemn(ded - Number(c26.contabil)))} lei. Contul 4423 / 4424 primește rezultatul abia la închiderea lunii.`),
      rand(`Diferența pe perioadă (decont față de notele validate) se închide cu notele în ciornă numite la rândurile 4427 și 4426 din «Declarație vs contabilitate».`),
    ].join("") : "";
    const det = `${fel(t.rezultat)} ${baniSemn(t.suma || 0)} lei`
      + (np ? ` — decontul D300 ${np.perioada ? np.perioada + " " : ""}declară ${fel(np.rezultat)} ${baniSemn(np.declarat)} lei; cifrele, cu perioada și proveniența fiecăreia, în detalii` : "");
    return grup("Coerență TVA (balanță)", `<div class="cf-decl">${semnalHtml({ propozitieIntreaga: true, ton: ok ? "ok" : "avertisment", text: `TVA vs sold balanță${la}: ${det}`.replace(/\s+/g, " ").trim(), detaliiHtml: detalii })}</div>`);
  })();

  // «Documente pozate» — vc.documente_pozate (bonuri/note de casa confirmate de client, necontate).
  const sectDocumente = (() => {
    const dp = vc.documente_pozate;
    if (!dp) return "";
    const det = dp.ok ? "" : (dp.bonuri_neverificate ? cate(dp.bonuri_neverificate, "bon neverificat", "bonuri neverificate") : "");
    return grup("Documente pozate", `<div class="cf-decl">${semnalHtml({ propozitieIntreaga: true, ton: dp.ok ? "ok" : "avertisment", text: `Documente confirmate de client, contate${det ? " — " + det : ""}` })}</div>`);
  })();

  // «Verificari contabile» — d.contabil (echilibru, trezorerie, stocuri, Intrastat, regim TVA + sumar incrucisat).
  const sectContabil = (() => {
    const items = (d.contabil || []).filter((c) => c && typeof c === "object" && !DEJA_IN_INCRUCISAT.includes(c.eticheta)
      && !DEJA_IN_EFACTURA.includes(c.eticheta));
    if (!items.length) return "";
    return grup(`Verificări contabile (${items.length})`, `<div class="cf-decl">${constatariPeRanduri(items)}</div>`, { ajutor: semnAjutorGrup(["F051", "F101"], "Verificări contabile") });
  })();

  // «e-Factura — transmiterea în SPV» — d.efactura_spv. [deficiența 463, lotul 12: „Termene SPV absente din Control fiscal; lipsa
  // dreptului aflată târziu”] facturile emise de la luna preluării care trebuie transmise și nu sunt, fiecare cu termenul de 5 zile
  // lucrătoare (`facturi_api.termen_spv`), plus starea dreptului SPV al firmei (aceeași ca în fereastra firmei, `spv_stare.js`) —
  // aflată aici, înainte de prima trimitere refuzată
  const sectEfactura = (() => {
    const e = d.efactura_spv;
    if (!e) return "";
    const fs = e.facturi || [];
    const rand = (f) => semnalHtml({ propozitieIntreaga: true, ton: f.depasit ? "eroare" : "avertisment",
      text: `${f.numar || ""} · din ${dataRo(f.data_emitere)} · ${f.client || ""} · termen ${dataRo(f.termen)}${f.depasit ? " (depășit)" : ""}`,
      detaliiHtml: f.stare === "respinsa" ? `<p class="cf-incr-temei">Respinsă de ANAF${f.eroare ? `: ${esc(f.eroare)}` : ""} — se corectează și se transmite din nou.</p>` : "" });
    const lista = fs.length ? fs.map(rand).join("")
      : info(`Nicio factură emisă${e.de_la ? ` din ${e.de_la}` : ""} nu așteaptă transmiterea în SPV.`);
    return grup(`e-Factura — transmiterea în SPV${fs.length ? ` (${fs.length})` : ""}`,
      `<div class="cf-decl" id="cf-efactura"><div id="cf-spv-stare"></div>${e.eroare ? info(e.eroare) : ""}${lista}${
        info("Termenul: 5 zile lucrătoare de la emitere (OUG 120/2021 art.10 alin.(7)).", `<p class="cf-incr-temei">Facturile dinaintea lunii preluării${e.de_la ? ` (${esc(e.de_la)})` : ""} nu se urmăresc aici.</p>`)}</div>`);
  })();

  const gata = d.stare === "verde" ? `
    <div class="mig-gata" style="padding:30px 0">
      <svg viewBox="0 0 24 24" width="42" height="42" fill="none" stroke="#1d9e75" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M8 12l3 3 5-6"/></svg>
      <div class="mig-gata-titlu">${VERDICT_POZITIV.control_depus}</div>
    </div>` : "";

  // [15.1-E3, 732] „Rerulează auditul” e acțiunea principală a ferestrei: stă în bara de jos (`data-actiune-principala`), nu în mijlocul textului
  const audit = grup("Audit de preluare", corpAudit(), { ajutor: semnAjutor("F183") });

  // [P4, DS cap.25.4] „Ce nu poate spune verificarea asta" — despre CAPACITATE, nu despre date.
  // PERMANENTĂ: dacă ar apărea doar câteodată, prezența ei ar deveni semnal și absența ei ar minți.
  // Necolorată (nu e o problemă de rezolvat), jos (nu e alarmă), compactă cu detaliul la extindere
  // (nu într-un „?", care dispare exact pentru cine ar avea nevoie).
  const sectLimite = (() => {
    const lim = d.limite || [];
    if (!lim.length) return "";
    // Rezumatul e o ETICHETĂ, nu o limită: dacă ar consuma un rând din sursă, numărul randat n-ar mai
    // fi egal cu numărul din payload — și un rând pierdut la randare e chiar clasa pe care harta o
    // păzește. Prinsă de `test_randurile_randate_egal_cu_randurile_din_sursa`.
    return grup("Ce nu poate spune verificarea asta", `<div class="cf-decl"><details class="cf-limite">
        <summary class="cf-incr-temei">Ce am privit, ce nu compar, și ce ar întări verdictul
          <span class="tip-micut">(${lim.length})</span></summary>
        ${lim.map((x) => `<div class="cf-decl-item"><div class="cf-incr-temei">${esc(x.text)}</div></div>`).join("")}
      </details></div>`);
  })();

  // [lotul 14, 687] verdictul stă într-o zonă proprie de derulare (titlul și starea firmei rămân sus): fereastra nu derulează
  const reclas = (d.reclasificari_eroare ? `<p class="ecran-nota">${esc(d.reclasificari_eroare)}</p>` : "") + (d.reclasificari_facturi || []).map(x =>
    `<div class="caseta-atentie">Factura ${esc(numarCuSerie(x.serie, x.numar))}, ${esc(x.tert_nume)} · nota ${esc(x.nota_eticheta || dataRo(x.data))}.
     ${x.linii.map(([d,c,s]) => esc(d) + " = " + esc(c) + " " + baniSemn(s) + " lei").join(", ")}
     <label class="camp"><span class="camp-eticheta">Data corecției<span class="oblig">*</span></span><input type="date" class="camp-input cf-data-corectie"></label>
     <button class="buton-secundar cf-reclasifica" data-actiune="POST /control-fiscal/{tenant_id}/reclasificari/{nota_id}" data-nota="${esc(x.nota)}">Generează ciorna de corecție</button>
     <span role="status"></span></div>`).join("");
  return `<div class="cf-corp" data-zona-derulare>` + reclas + declaratii + sectIncrucisat + sectCota + sectTva + sectDocumente + sectContabil + sectEfactura + gata
       + sectLimite + audit + `</div>`;
}

// Leaga evenimentele corpului dupa inserare (butoane remediu executabil + audit de preluare on-demand).
// firma: { tenant_id, nume, reincarca? } — reincarca() e apelat dupa contabilizarea reusita, ca sa se
// re-evalueze verdictul (constatarea trece pe verde). Fiecare apelant isi da propriul reincarca.
// [retest 08.10 pct.10] după o marcare fereastra NU sare sus: reîncărcarea păstrează poziția de derulare
// [Retest 2, 09.10.2026, pct.1] „după «Salvează» și după «Anulează marcarea», grupul «Înainte de preluare» se pliază singur și ecranul
// sare departe de rând. […] Grupul rămâne cum l-a lăsat utilizatorul, iar ecranul rămâne pe rândul atins.” Reîncărcarea redesenează tot:
// se țin minte grupurile deschise (clasă + indice) și locul RÂNDULUI atins pe ecran (cheia tip-an-lună), apoi se refac pe rândul regăsit
// — nu pe un număr de pixeli, fiindcă rândurile de deasupra își pot schimba înălțimea.
async function reincarcaPePozitie(corp, firma, atins) {
  const c = corp.closest(".fereastra-corp") || document.scrollingElement;
  const cheieGrup = (d) => `${d.className}#${[...corp.querySelectorAll("details")].filter((x) => x.className === d.className).indexOf(d)}`;
  const deschise = new Set([...corp.querySelectorAll("details")].filter((d) => d.open).map(cheieGrup));
  const rand = atins && atins.closest("[data-cheie]");
  const cheie = rand ? rand.dataset.cheie : null, y0 = rand ? rand.getBoundingClientRect().top : null, sus = c ? c.scrollTop : 0;
  if (typeof firma.reincarca === "function") await firma.reincarca();
  corp.querySelectorAll("details").forEach((d) => { if (deschise.has(cheieGrup(d))) d.open = true; });
  const nou = cheie && [...corp.querySelectorAll("[data-cheie]")].find((e) => e.dataset.cheie === cheie);
  if (c && nou) c.scrollTop += nou.getBoundingClientRect().top - y0;
  else if (c) c.scrollTop = sus;
}

// [deficiența 213, retestul Costin 09.10: „confirmarea anulării marcării scrie «D406 03/2026» pentru T1/2026”] perioada rândului, așa cum
// o scrie rândul („T1/2026”, „2025”, „08/2026” — DS v2.85 cap.4), nu luna de ancoră a declarației
function perioadaButonului(b) {
  return b.dataset.perioada || dataRo(new Date(+b.dataset.an, +b.dataset.luna - 1, 1), "luna_an_numeric");
}

export function legaVerdict(corp, nav, firma) {
  for (const b of corp.querySelectorAll(".cf-reclasifica")) b.addEventListener("click", async () => {
    const data = b.parentElement.querySelector("input").value, stare = b.parentElement.querySelector('[role="status"]');
    if (!data) { stare.textContent = "Alege data corecției."; return; }
    b.disabled = true;
    try {
      const r = await api.post(`/control-fiscal/${firma.tenant_id}/reclasificari/${b.dataset.nota}?data=${data}`, {});
      stare.textContent = "Ciorna corecției (" + (r.nota_eticheta || dataRo(data)) + ") e în Registrul jurnal, de validat.";
    } catch (e) { stare.textContent = e.mesaj || "Corecția nu s-a putut scrie."; b.disabled = false; }
  });
  legaSemnale(corp);   // [15.1-E3] pliarea semnalelor și a card-rezumatelor din corp
  // [17.5-X, 484] «Luna comparată»: se cere verdictul pe luna aleasă (`GET /control-fiscal/{id}?an=&luna=`) și se redesenează corpul lui; același renderer, aceleași legări
  // [17.5-X2, C103] cereri în zbor: numai răspunsul ultimei luni alese ajunge pe ecran (`ultimaCerere`, api.js), iar la redesenare câmpul activ își păstrează valoarea
  const cerereNoua = ultimaCerere(corp.closest(".fereastra") || corp);
  corp.querySelectorAll("select.cf-luna-comparata").forEach((sel) => sel.addEventListener("change", async () => {
    if (!sel.value) return;   // nu se alege niciodată «— alege luna —» (ascuns): luna rămâne cea de dinainte
    const [a, l] = sel.value.split("-").map(Number);
    const actuala = cerereNoua();
    // [17.5-F154, AC333] la alegere, conținutul care ține de luna comparată (constatările, cifrele și remediile comparației) se ascunde imediat: cât
    // se așteaptă răspunsul nu rămân pe ecran cifrele lunii părăsite; selectorul și focusul lui rămân, iar un rând de stare numește luna cerută.
    // Răspunsul unei cereri vechi nu se mai desenează (C103); eroarea ultimei cereri se spune lângă selector, fără să reafișeze cifrele vechi.
    const zonaComp = sel.closest("#cf-incrucisat") || sel.closest(".cf-decl");
    const blocSel = sel.closest(".cf-luna-comp");
    if (zonaComp) {
      [...zonaComp.children].forEach((x) => { if (x !== blocSel && !x.classList.contains("cf-luna-incarcare")) x.hidden = true; });
      let st = zonaComp.querySelector(":scope > .cf-luna-incarcare");
      if (!st) { st = document.createElement("p"); st.className = "ecran-nota cf-luna-incarcare"; st.setAttribute("role", "status"); if (blocSel) blocSel.after(st); else zonaComp.prepend(st); }
      st.textContent = `Se încarcă comparația pe ${dataRo(new Date(a, l - 1, 1), "luna_an_numeric")}…`;
    }
    let d;
    try { d = await api.get(`/control-fiscal/${firma.tenant_id}?an=${a}&luna=${l}`); } catch (e) {
      if (!actuala()) return;
      const st = zonaComp && zonaComp.querySelector(":scope > .cf-luna-incarcare");
      if (st) st.remove();
      arataMesaj(blocSel, (e && e.mesaj) || "Luna aleasă nu s-a putut încărca.", "eroare");
      return;
    }
    if (!actuala()) return;
    const vechi = sel.closest(".cf-corp");
    if (!vechi) return;
    const gol = document.createElement("div");
    let nou = null;
    pastreazaCampulActiv(vechi.parentElement || vechi, () => { gol.innerHTML = randeazaCorpVerdict(d); nou = gol.firstElementChild; vechi.replaceWith(nou); });
    legaVerdict(nou, nav, firma);
  }));
  // [lotul 13, 674 — DS cap.2a „Orice acțiune e un buton”; comanda Costin 13.1 supersedează forma „pliat implicit” din 158 (DECIZII)] grupul
  // „Înainte de preluare” nu mai e un grup pliat pe care se dă clic: butonul lui deschide o fereastră nouă (673) cu declarațiile, marcările
  // pe rând și „Marchează toate”. Ce cerea 158 rămâne: grupul nu stă desfăcut din oficiu. Fereastra se desenează din șablonul randat al
  // ecranului de dedesubt; după o marcare se reîncarcă ecranul de dedesubt (`firma.reincarca`) și se redesenează fereastra din șablonul nou.
  // [lotul 13, e2e 122] o declarație marcată „depusă în afara iConta.eu” CU DATA nu mai e „înainte de preluare”: serverul o mută la „La zi”
  // / „Depuse cu întârziere” (`control_fiscal_api`: grupul cuprinde numai obligațiile NEDEPUSE dinaintea preluării). Rândul atins nu se
  // mai găsește în fereastra grupului, deci fereastra se închide și contabilul îl vede în Control fiscal, în grupul în care a ajuns.
  // [D2, 14.3] o necunoaștere cu `ecran` (D398 „de lămurit”) are buton direct spre ecranul unde se lămurește (aceeași tabelă ca refuzurile)
  // [694.1 b, 14.3] „Regularizează TVA-ul perioadei”: Închidere lună, pe luna de sfârșit a perioadei fiscale
  corp.querySelectorAll("button.cf-regulariza-tva").forEach((b) => b.addEventListener("click", async () => {
    const { deschideInchidereLuna } = await import("./firme.js?v=f9014c2d83");
    deschideInchidereLuna(nav, firma.tenant_id, Number(b.dataset.an), Number(b.dataset.luna));
  }));
  // [17.5-Q12, F183] ascultarea e delegată pe corp: secțiunea „Audit de preluare” își desenează divergențele (cu butoanele lor spre import) DUPĂ
  // legare, la încărcarea istoricului sau la o rulare nouă — butoanele ei nu primeau ascultătorul și nu făceau nimic. Un clic se tratează o
  // singură dată, de cel mai apropiat corp legat (`__destinatie` pe eveniment), iar un corp nu se leagă de două ori.
  if (!corp.__destinatieLegata) corp.addEventListener("click", (ev) => {
    const b = ev.target instanceof Element ? ev.target.closest("button[data-ecran-destinatie]") : null;
    if (!b || !corp.contains(b) || ev.__destinatie) return;
    ev.__destinatie = true;
    const e = ECRANE_DESTINATIE[b.dataset.ecranDestinatie];
    if (b.dataset.ecranDestinatie === "import_pas") {   // [17.5-Q8, FINAL.9 / F183] meniul Import date al firmei, deschis direct pe pasul care repară divergența
      // [17.5-Q12, F183] pasul se deschide direct o singură dată: la «←» fereastra își reia desenarea, iar meniul importului (și de acolo auditul)
      // nu mai redeschide același pas — altfel contabilul nu se putea întoarce la auditul de preluare ca să-l ruleze din nou
      let pasCerut = b.dataset.pas || null;
      nav.deschide("Import date", async (c2) => {
        const { meniuMigrarePerFirma } = await import("./migrare.js?v=0a8db57ea2");
        const t = ((await api.get("/tenants")).tenants || []).find((x) => x.id === firma.tenant_id);
        if (!t) { c2.innerHTML = `<p class="ecran-nota">Firma nu a fost găsită sau nu mai ai acces la ea.</p>`; return; }
        const pas = pasCerut;
        pasCerut = null;
        return meniuMigrarePerFirma(c2, nav, { tenant_id: t.id, nume: t.nume, tip_firma: t.tip_firma, deschide_pas: pas });
      });
      return;
    }
    // [17.5-F8 pct. 4, AC232] remediul deschide fereastra FIRMEI constatării: firma devine firma în lucru (antetul: numele și CUI-ul ei), iar luna
    // constatării, dacă remediul o poartă, e luna ecranului deschis; deschiderea nu face nimic singură (contabilul apasă acțiunea acolo)
    if (e && firma.nume && nav.setFirmaInLucru && (!nav.firmaInLucruId || nav.firmaInLucruId() !== firma.tenant_id)) nav.setFirmaInLucru(firma.nume, firma.tenant_id, firma.cui || "");
    const per = b.dataset.an && b.dataset.luna ? { an: Number(b.dataset.an), luna: Number(b.dataset.luna) } : null;
    if (e) e.deschide(nav, firma.tenant_id, null, b.dataset.camp || null, null, per);   // [17.5-F154, AC325] câmpul numit de refuz (fișa partenerului)
  });
  corp.__destinatieLegata = true;
  // [17.5-Q12, F169] nota în ciornă numită sub constatare: Registrul jurnal al firmei, pe luna notei, cu nota evidențiată
  corp.querySelectorAll(".cf-vezi-note").forEach((b) => b.addEventListener("click", () => {
    const lista = b.closest(".cf-reconciliere").querySelector(".cf-ciorne-lista");
    if (!lista) return;
    const det = lista.closest(".ds-semnal-detalii");
    if (det?.hidden) det.parentElement.querySelector("button[aria-expanded=false]")?.click();
    focusFaraSalt(lista.querySelector("button"));
  }));
  corp.querySelectorAll("button.cf-nota").forEach((b) => b.addEventListener("click", async () => {
    const { ecranJurnal } = await import("./firme.js?v=f9014c2d83");
    const an = Number(b.dataset.an) || undefined, luna = Number(b.dataset.luna) || undefined;
    nav.deschide("Registru jurnal", (c2) => ecranJurnal(c2, nav, { id: firma.tenant_id }, { an, luna, evidentiaza: Number(b.dataset.nota) }), { lat: "tabel" });
  }));
  corp.querySelectorAll(".cf-inainte-btn").forEach((b) => b.addEventListener("click", () => {
    nav.deschide("Înainte de preluare în iConta.eu", (cc, nn) => {
      let atins = null;
      cc.addEventListener("click", (e) => { const r = e.target instanceof Element && e.target.closest("[data-cheie]"); if (r) atins = r.dataset.cheie; }, true);
      const deseneaza = () => {
        const s = corp.querySelector("template.cf-inainte-sablon");
        cc.innerHTML = s ? s.innerHTML : `<p class="ecran-nota">Nu mai e nicio declarație de dinainte de preluare de arătat; închide fereastra.</p>`;
        legaVerdict(cc, nn, Object.assign({}, firma, {
          reincarca: async () => {
            if (typeof firma.reincarca === "function") await firma.reincarca();
            const s2 = corp.querySelector("template.cf-inainte-sablon");
            if (atins && !(s2 && s2.content.querySelector(`[data-cheie="${CSS.escape(atins)}"]`))) { nn.inapoi(); return; }
            deseneaza();
          } }));
      };
      deseneaza();
    });
  }));
  // [08.10, decizia Costin U2] „depusă în afara iConta”: data depunerii (de pe recipisă) obligatorie, numărul recipisei opțional
  corp.querySelectorAll(".cf-extern-btn").forEach((b) => b.addEventListener("click", () => {
    const item = b.closest(".cf-decl-item");   // rândul tabelului; formularul stă într-un rând propriu, sub el
    if (item.querySelector(".cf-extern-form")) return;
    const per = perioadaButonului(b);
    // [17.5-Z1, AC601] fiecare rând are câmpuri cu identificatori stabili (declarația și perioada în id: aceiași la redeschidere) și nume accesibile
    // care spun declarația și perioada; «Salvează» al rândului cere data depunerii; numărul recipisei este opțional (decizia U2, CPF art. 103
    // alin. (1)) înainte de clic: inactiv, cu motivul lângă el, iar formularul altui rând își ține starea lui
    const cheie = `cf-extern-${String(b.dataset.tip).replace(/[^\w-]/g, "")}-${Number(b.dataset.an)}-${Number(b.dataset.luna)}`;
    const f = document.createElement("div");
    f.className = "cf-extern-form";
    f.innerHTML = `
      <input type="date" class="camp-input cf-extern-data" id="${cheie}-data" aria-label="Data depunerii ${esc(b.dataset.tip.toUpperCase())} ${per}" required>
      <input type="text" class="camp-input cf-extern-recipisa" id="${cheie}-recipisa" maxlength="100" placeholder="nr. recipisă (opțional)" aria-label="Număr recipisă (opțional) ${esc(b.dataset.tip.toUpperCase())} ${per}">
      <button class="buton-primar cf-extern-salveaza" id="${cheie}-salveaza" data-actiune="POST /control-fiscal/{tenant_id}/depusa-extern">Salvează</button>
      <button class="buton-secundar cf-extern-renunta" type="button">Renunță</button>`;
    item.cells[item.cells.length - 1].appendChild(f);   // formularul stă în celula de acțiuni a rândului (rândul crește cât e deschis)
    const data = f.querySelector("input[type=date]"), rec = f.querySelector("input[type=text]");
    const ok = f.querySelector(".cf-extern-salveaza"), nu = f.querySelector(".cf-extern-renunta");
    const stare = () => {
      const l = data.value ? [] : ["data depunerii"];
      motivLangaControl(ok, l.length ? "Completează: " + l.join(", ") + "." : "");
    };
    data.addEventListener("input", stare); data.addEventListener("change", stare); rec.addEventListener("input", stare);
    stare();
    focusFaraSalt(data);
    nu.addEventListener("click", () => f.remove());
    // [retest 08.10 pct.10] mesajul „Scrie data” dispare odată ce data e scrisă (rămânea după completare)
    data.addEventListener("input", () => { const m = f.querySelector(".msg-in-formular"); if (m && data.value) m.remove(); });
    ok.addEventListener("click", async () => {
      if (!data.value) { stare(); focusFaraSalt(data); return; }
      try {
        await api.post(`/control-fiscal/${firma.tenant_id}/depusa-extern`,
          { tip: b.dataset.tip, an: Number(b.dataset.an), luna: Number(b.dataset.luna), data_depunere: data.value, recipisa: rec.value.trim() || null });
        await reincarcaPePozitie(corp, firma, b);
      } catch (e) { arataMesaj(f, e.mesaj || "Nu s-a putut marca declarația.", "eroare"); }
    });
  }));
  corp.querySelectorAll(".cf-extern-anuleaza").forEach((b) => b.addEventListener("click", () => {
    confirmaCaseta(b.parentElement, `Anulezi marcarea ${b.dataset.tip.toUpperCase()} ${perioadaButonului(b)}? Declarația redevine nedepusă.`, async () => {
      try {
        await api.post(`/control-fiscal/${firma.tenant_id}/depusa-extern/anuleaza`, { tip: b.dataset.tip, an: Number(b.dataset.an), luna: Number(b.dataset.luna) });
        await reincarcaPePozitie(corp, firma, b);
      } catch (e) { refuzPeRand(b, e.mesaj || "Nu s-a putut anula marcarea."); }   // [lotul 12, C188] nu rescrie tot rândul
    });
  }));
  corp.querySelectorAll(".cf-anterior-toate").forEach((b) => b.addEventListener("click", () => {
    const perioade = JSON.parse(b.dataset.perioade || "[]");
    confirmaCaseta(b.parentElement, `Marchezi ${cate(perioade.length, "declarație", "declarații")} ca depuse de contabilul anterior? Data depunerii nu se cunoaște; o poți completa apoi pe fiecare.`, async () => {
      try {
        await api.post(`/control-fiscal/${firma.tenant_id}/depuse-anterior`, { perioade });
        await reincarcaPePozitie(corp, firma, b);
      } catch (e) { refuzPeRand(b, e.mesaj || "Nu s-au putut marca declarațiile."); }
    });
  }));

  corp.querySelectorAll(".cf-incr-btn").forEach((b) => b.addEventListener("click", () => {
    const ids = (b.dataset.facturi || "").split(",").filter(Boolean);
    if (!ids.length) return;
    confirmaCaseta(b.parentElement, `Se creează ${cate(ids.length, "notă contabilă ciornă", "note contabile ciornă")}. Continui?`, async () => {
      b.disabled = true;
      b.textContent = "Se contabilizează…";
      let ok = 0;
      const err = [];
      for (const id of ids) {
        // [decizia 08.10 pct.2] o factură de marfă cu NIR „fără factură” nelegat: alegerea se cere pe rând, aici
        const _zl = document.createElement("div");
        b.parentElement.appendChild(_zl);
        try {
          const r = await cuLegareaNir(_zl, "POST /tenants/{tenant_id}/facturi/{factura_id}/contabilizeaza", (alegere) => {
            const q = interogareLegare(alegere);
            return api.post(`/tenants/${firma.tenant_id}/facturi/${id}/contabilizeaza` + (q ? "?" + q : ""), {});
          });
          // [S3] refacerea identică cu nota respinsă nu se face în masă: cere confirmarea pe factură
          if (r && r.cod === "NESCHIMBATA") err.push(`${id}: ${r.mesaj}`); else ok++;
        }
        catch (e) { err.push(`${id}: ${e.mesaj || e.message}`); }
        finally { _zl.remove(); }
      }
      if (err.length) {
        b.disabled = false;
        b.textContent = "Contabilizează facturile";
        { const z = document.createElement("div"); b.after(z); arataMesaj(z, `${cate(ok, "factură contabilizată", "facturi contabilizate")}. Erori: ${err.join("; ")}`, "avert"); }
      } else if (typeof firma.reincarca === "function") {
        firma.reincarca();
      } else {   // [327, clasa] fără reîncărcare ecranul rămâne: butonul nu rămâne „Se contabilizează…”
        b.textContent = "Contabilizate ✓";
      }
    }, { textOk: "Contabilizează" });
  }));

  // [deficiența 370, comanda Costin 8.2] un audit randat (verdictul păstrat sau cel tocmai rulat) — aceeași formă pentru primul și ultimul
  const htmlAudit = (a, eticheta) => {
    // [lotul 13, deficiența 623, comanda Costin 13.1: „Audit de preluare: același paragraf repetat la fiecare rând”] constatările aceleiași
    // verificări (aceeași etichetă, același temei) stau împreună: fiecare mesaj pe rândul lui, temeiul și remediile o singură dată — și pe
    // auditurile păstrate dinainte (gruparea se face la afișare)
    const grupAudit = (titlu, stare) => {
      const arr = (a.constatari || []).filter((c) => c.stare === stare);
      if (!arr.length) return "";
      const pe = new Map();
      arr.forEach((c) => { const k = (c.eticheta || "") + "\u0000" + (c.temei || ""); if (!pe.has(k)) pe.set(k, []); pe.get(k).push(c); });
      // [15.1-E3, 731] fiecare constatare = un semnal pe rând (36 px); temeiul și remediile aceleiași verificări stau pliate, o singură dată
      return `<div class="ds-sectiune-titlu cf-audit-titlu">${titlu} (${arr.length})</div>` + [...pe.values()].map((cs) => {
        if (cs.length === 1) return randA(Object.assign({}, cs[0], { stare: stareAfisata(cs[0].stare) }));
        const rem = [...new Map(cs.filter((c) => c.remediu).map((c) => [(c.remediu.cauza || "") + "|" + (c.remediu.actiune || ""), c.remediu])).values()];
        const detalii = `<p class="cf-incr-temei">${escm(cs[0].temei || "")}</p>${rem.map((r) => `<p class="cf-incr-remediu"><b>${escm(r.cauza || "")}</b><br>${escm(r.actiune || "")}</p>`).join("")}`;
        // [17.5-Q8, FINAL.9 / F183] fiecare divergență are acțiunea ei (butonul spre importul care o repară), nu numai prima
        return cs.map((c, i) => semnalHtml({ propozitieIntreaga: true, ton: TON_STARE[stareAfisata(stare)] || "avertisment", text: c.mesaj || "", detaliiHtml: i === 0 ? detalii : "",
          actiuneHtml: codActiune(c.remediu) ? butonActiune(codActiune(c.remediu), c.remediu) : "" })).join("");
      }).join("");
    };
    // [deficiența 220] auditul nu e o restanță: „divergent” e galben și se spune pe nume (eticheta paletei ar fi zis „restanță”)
    const col = CULORI[stareAfisata(a.stare)] || CULORI.gri;
    const txtAudit = a.stare === "rosu" ? "divergent" : col.txt;
    return `<div class="cf-incr-temei">${eticheta}${a.in_iconta_din ? ` · firmă în iConta.eu din ${dataRo(a.in_iconta_din)}` : ""} · rulat ${dataRo(a.data, "cu_ora")} · <span class="ds-pastila ds-pastila-${TON_STARE[stareAfisata(a.stare)] || "info"}">${txtAudit}</span> · ${a.coerent} coerent · ${a.divergent} divergent · ${a.neverificat} neverificat</div>
      ${grupAudit("Coerent", "verde")}
      ${grupAudit("Divergent", "rosu")}
      ${grupAudit("Neverificat", "gri")}
      ${a.limita ? semnalHtml({ propozitieIntreaga: true, ton: "info", text: a.limita,
        rezumat: a.limita.startsWith("Verificat (partidă dublă") ? "Verificat (partidă dublă): coerența pachetului preluat." : "" }) : ""}`;
  };
  // primul audit (dovada a ce s-a primit de la contabilul anterior) stă lângă ultimul; o rulare nouă nu-l înlocuiește
  const cerereIstoric = ultimaCerere(corp);   // [17.5-X2, C103] numai ultimul răspuns al istoricului ajunge pe ecran
  async function arataIstoricAudit() {
    const zona = corp.querySelector("#cf-audit-istoric");
    if (!zona) return;
    const actuala = cerereIstoric();
    let ist;
    try { ist = await api.get(`/control-fiscal/${firma.tenant_id}/audit-preluare/istoric`); } catch { if (!actuala()) return; zona.innerHTML = ""; return; }   // o eroare întârziată nu acoperă răspunsul mai nou
    if (!actuala()) return;
    if (!ist || !ist.primul || !ist.primul.audit) { zona.innerHTML = ""; return; }
    const cine = (x) => x.rulat_de ? ` de ${esc(x.rulat_de)}` : "";
    const titluPrimul = `<b>Primul audit după preluare</b>${cine(ist.primul)} — păstrat: ce s-a primit de la contabilul anterior`;
    zona.innerHTML = ist.ultimul && ist.ultimul.audit
      ? `<div class="cf-audit-ultimul">${htmlAudit(ist.ultimul.audit, `<b>Ultimul audit</b>${cine(ist.ultimul)} (${cate(ist.rulari, "rulare", "rulări")})`)}</div>
         <details class="cf-audit-primul"><summary>${titluPrimul}, ${dataRo(ist.primul.rulat_la, "cu_ora")}</summary>${htmlAudit(ist.primul.audit, "Primul audit")}</details>`
      : `<div class="cf-audit-primul">${htmlAudit(ist.primul.audit, titluPrimul)}</div>`;
    const btn = corp.querySelector("#cf-audit-run");
    if (btn) btn.textContent = "Rerulează auditul";
  }
  async function ruleazaAudit() {
    const btn = corp.querySelector("#cf-audit-run");
    if (btn) { btn.disabled = true; btn.textContent = "Se rulează…"; }
    try {
      // [R45] POST: auditul e un act (butonul de deasupra), iar verdictul lui se pastreaza.
      await api.post(`/control-fiscal/${firma.tenant_id}/audit-preluare`, {});
    } catch (e) {
      if (btn) { btn.disabled = false; btn.textContent = "Rulează auditul de preluare"; }
      arataMesaj(corp.querySelector("#cf-audit-istoric"), `Nu s-a putut rula auditul: ${e.mesaj || e.message}`, "eroare");
      return;
    }
    if (btn) btn.disabled = false;
    await arataIstoricAudit();
    // [17.5-Q, AC093] raportul se desenează sub celelalte grupuri: începutul lui se aduce în zona vizibilă a ferestrei, oricât a durat cererea
    // (nu aduInVedere din api.js, care refuză după FEREASTRA_ACTIUNE_MS de la clic); calea de eroare rămâne cum e (mesajul stă deja în zonă)
    const zona = corp.querySelector("#cf-audit-istoric");
    if (zona && zona.isConnected && zona.textContent.trim()) zona.scrollIntoView({ block: "start" });
  }
  arataIstoricAudit();
  const zonaSpv = corp.querySelector("#cf-spv-stare");   // [deficiența 463] dreptul SPV, cu drumul spre Conectare SPV când lipsește
  if (zonaSpv) randeazaStareSpv(zonaSpv, nav, firma.tenant_id);
  const auditBtn = corp.querySelector("#cf-audit-run");
  if (auditBtn) auditBtn.addEventListener("click", ruleazaAudit);
}
