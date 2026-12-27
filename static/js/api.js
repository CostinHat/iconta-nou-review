// api.js — singurul loc prin care frontendul vorbește cu serverul.
// Atașează automat token-ul (Bearer), tratează erorile uniform.
// Origin relativ: FastAPI servește și frontendul, și API-ul.

import { sesiune } from "./sesiune.js?v=6c87afbac5";
import { ceraReautentificare } from "./reautentificare.js?v=222bbf710a";  // [05.10.2026] 401 cu sesiune = parola peste ecran
import { cate as _cate } from "./plural.js?v=6353d42450";   // [8c] titlul confirmării cu mai multe note („3 note generate”)

// [cap1_feedback_async_v1] Design System cap.1: butonul declansator se dezactiveaza
// automat pe durata oricarei actiuni asincrone. Textul devine "Se lucreaza..." si se
// restaureaza la final. Textele specifice ("Se salveaza...") raman posibile local.
let _ultimClick = { btn: null, t: 0 };
document.addEventListener("pointerdown", (e) => {
  const b = e.target.closest("button");
  // [676] butonul unei liste scurte (`.alegere-butoane`) e o alegere, nu declanșatorul unei scrieri: nu se blochează, nu se rescrie
  if (b && !b.closest(".alegere-butoane")) _ultimClick = { btn: b, t: Date.now() };
}, true);
function butonDeclansator() {
  return (_ultimClick.btn && Date.now() - _ultimClick.t < 400 && !_ultimClick.btn.disabled) ? _ultimClick.btn : null;
}
function blocheazaButon(metoda) {
  if (metoda === "GET") return () => {};
  const b = butonDeclansator();
  if (!b) return () => {};
  b.disabled = true;
  // [08.10.2026] Un buton cu ELEMENTE în el (rândul-buton al unei liste, cu „Contează” în el; cardul; iconița) nu se rescrie ca
  // text: `textContent` îl aplatiza, iar la deblocare îl punea la loc ca text simplu — copiii dispăreau, elementul acțiunii
  // rămânea detașat, iar ecranul nu-și mai putea arăta rezultatul (rândul facturii rămânea „Contează” după contare). Se
  // blochează (dezactivat + aria-busy) fără să i se atingă conținutul; „Se lucrează...” rămâne pentru butonul de text simplu.
  b.setAttribute("aria-busy", "true");
  if (b.firstElementChild) return () => { b.disabled = false; b.removeAttribute("aria-busy"); };
  const textOriginal = b.textContent;
  if (!/Se \S+eaz\u0103|Se lucreaz/.test(textOriginal)) b.textContent = "Se lucreaz\u0103...";
  return () => { b.disabled = false; b.removeAttribute("aria-busy"); b.textContent = textOriginal; };
}

async function cere(metoda, cale, corp, optiuni) {
  // [655] un număr scris greșit în fereastra butonului apăsat nu pleacă la server ca valoare goală: se spune lângă câmp
  const gresit = metoda !== "GET" ? _numereGresite(butonDeclansator()) : null;
  if (gresit) throw gresit;
  const deblocheaza = blocheazaButon(metoda);
  const declansator = metoda !== "GET" && _butonScriere && Date.now() - _butonScriereT < FEREASTRA_REFUZ_MS ? _butonScriere : null;
  try {
    // [654] refuzurile de DINAINTE au plecat la apăsare (ascultătorul clicului, `refuzuriVechi`); reușita nu mai șterge nimic: un clic
    // care trimite mai multe scrieri (Date firmă: datele, vectorul, asociații) își păstrează refuzul unei părți și când altă parte reușește
    // după el (valul 5, plasa pe 59896e5c: 526 / 440 — „vezi câmpurile marcate” fără niciun câmp marcat)
    return await _cere(metoda, cale, corp, optiuni);
  } catch (e) {
    // [410] refuzul serverului pentru cererea pornită de butonul apăsat: helperul care îl afișează (în `catch`-ul ecranului) îl pune și în
    // lista „NU s-a salvat” de lângă buton
    if (declansator) { _butonScriere = declansator; _butonScriereT = Date.now(); _aprindeButonul(); }
    if (declansator) setTimeout(() => _campuriAutomat(e, declansator), 0);   // [440] după `catch`-ul ecranului: câmpurile refuzului, marcate
    throw e;
  } finally { deblocheaza(); }
}
// [login_401_v1] mesaj de eroare din raspuns, cu text prietenos pe statusuri fara corp
// (429 rate limit nginx = HTML, fara detail). Zero esec tacit: mereu un motiv lizibil.
// [G10 cap.6 v2.30 rule2/4] erorile per-camp din raspuns: detail.erori_campuri (lista {camp, mesaj}).
function _erisCampuri(date) {
  const d = date && date.detail;
  if (d && typeof d === "object" && Array.isArray(d.erori_campuri)) return d.erori_campuri;
  // [cap.24] contract e-Transport: detail.campuri = [{camp, eticheta}] -> normalizat la {camp, mesaj}
  if (d && typeof d === "object" && Array.isArray(d.campuri)) return d.campuri.map((x) => ({ camp: x.camp, mesaj: x.mesaj || x.eticheta }));
  if (date && Array.isArray(date.erori_campuri)) return date.erori_campuri;
  return null;
}

// [R126, 02.09.2026] DETALIUL STRUCTURAT al unui refuz ajunge la ecran, nu doar fraza lui.
//
// Instanta care a cerut-o: `POST /coada/{id}/depune` raspunde 409 cu un `detail` care poarta codul
// de aplicatie, CONSTATARILE si calea de trecere — *„retrimite cu `confirmari`: [{amprenta,
// motiv}]"*. Stratul asta pastra doar `mesaj`, deci ecranul putea CITI calea, dar n-avea de unde
// s-o ia ca sa i-o ofere omului: un refuz care numeste o iesire pe care ecranul n-o poate deschide.
//
// GENERIC, deliberat: nu stie nimic despre coada sau despre supervizor. Orice ruta care raspunde cu
// un `detail` obiect il gaseste aici. *Un caz special pentru o singura ruta ar fi fost al doilea
// contract de eroare, iar al doilea se invecheste.*
// Ce NU trece: `detail` sir (mesajul e deja in `mesaj`) sau lista (aia e `erori_campuri`).
function _detaliuStructurat(date) {
  const d = date && date.detail;
  return (d && typeof d === "object" && !Array.isArray(d)) ? d : null;
}

//: [17.5-K1, AC519, sesizarea 3577/2: „imaginea PNG de 1,7 MB dă «eroare 413»”] pozele peste LIMITA_TRIMITERE se micșorează în browser înainte de
//: trimitere (`micsoreazaImaginea`); un fișier care tot nu trece primește limita și remediul, nu „eroare 413”
export const LIMITA_TRIMITERE = 900 * 1024;
export const MESAJ_413 = "Fișierul e prea mare pentru trimitere: serverul primește cel mult 0,9 MB pe document (pozele mai mari se micșorează singure). "
  + "Scanează la 150 dpi în JPEG, fotografiază mai de aproape sau trimite PDF-ul pe pagini, apoi încearcă din nou.";
export async function micsoreazaImaginea(f) {
  if (!f || !/^image\//.test(f.type || "") || f.size <= LIMITA_TRIMITERE || typeof createImageBitmap !== "function") return f;
  try {
    const bmp = await createImageBitmap(f);
    let latura = 2000, calitate = 0.85, blob = null;
    for (let i = 0; i < 4; i++) {
      const r = Math.min(1, latura / Math.max(bmp.width, bmp.height));
      const c = document.createElement("canvas");
      c.width = Math.round(bmp.width * r); c.height = Math.round(bmp.height * r);
      const g = c.getContext("2d"); g.fillStyle = "#fff"; g.fillRect(0, 0, c.width, c.height); g.drawImage(bmp, 0, 0, c.width, c.height);
      blob = await new Promise((rez) => c.toBlob(rez, "image/jpeg", calitate));
      if (blob && blob.size <= LIMITA_TRIMITERE) break;
      latura = Math.round(latura * 0.8); calitate = Math.max(0.6, calitate - 0.1);
    }
    if (!blob) return f;
    return new File([blob], (f.name || "poza").replace(/\.[^.]*$/, "") + ".jpg", { type: "image/jpeg" });
  } catch { return f; }
}
// [17.5-Z4, AC612] refuzul fără motiv: o propoziție pe care contabilul o înțelege (ce s-a întâmplat și ce face), nu „eroare 422”
const MESAJ_FARA_MOTIV = "Operația nu s-a putut face: serverul a refuzat cererea fără să spună motivul. Încearcă din nou; dacă se repetă, scrie-ne la Suport.";
function _mesajEroare(status, date) {
  const _d = date && date.detail;
  if (_d && typeof _d === "object") return _d.mesaj || MESAJ_FARA_MOTIV;  // [G10] detail structurat {mesaj, erori_campuri}
  if (date && (date.detail || date.mesaj)) return date.detail || date.mesaj;
  if (status === 429) return "prea multe încercări — așteaptă un minut și reîncearcă";
  // [17.5-K1, AC519] 413 (de la proxy-ul serverului, fără corp JSON): limita și ce poate face omul
  if (status === 413) return MESAJ_413;
  if (status === 502 || status === 503 || status === 504) return "serverul e temporar indisponibil — reîncearcă în câteva momente";
  return MESAJ_FARA_MOTIV;
}
// [comanda Costin 05.10.2026 pct.1a] UN singur drum pentru orice cerere cu sesiune: (1) tokenul trecut de jumătatea duratei se
// reînnoiește înainte (`POST /auth/reinnoieste`, o dată pentru toate cererile simultane); (2) la 401 cu sesiune, parola se cere
// PESTE ecran (`reautentificare.js`) și cererea se reia o dată. Ieșirea din cont — care redesena aplicația și pierdea ecranul — se
// face numai dacă omul alege „Ieși din cont”. Gard: `core/test_sesiune_fara_pierdere.py`.
let _reinnoireInCurs = null;
function _payloadToken(t) {
  try {
    const b = String(t).split(".")[0].replace(/-/g, "+").replace(/_/g, "/");
    return JSON.parse(atob(b + "===".slice((b.length + 3) % 4)));
  } catch { return null; }
}
async function _reinnoiesteDacaTrebuie() {
  const t = sesiune.token();
  if (!t || sesiune.estePreview()) return;
  const p = _payloadToken(t);
  if (!p || !p.exp || !p.iat) return;
  const acum = Date.now() / 1000;
  if (acum < p.iat + (p.exp - p.iat) / 2 || acum >= p.exp) return;   // nu încă / deja expirat (îl prinde 401)
  if (!_reinnoireInCurs) {
    _reinnoireInCurs = fetch("/auth/reinnoieste", { method: "POST", headers: { Authorization: "Bearer " + t } })
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => { if (d && d.token && sesiune.token() === t && !sesiune.iesireInCurs()) sesiune.reinnoieste(d.token, d.user); })
      .catch(() => {})
      .finally(() => { _reinnoireInCurs = null; });
  }
  await _reinnoireInCurs;
}
let rotatieFactor = null;

async function _cuSesiune(trimite, schimbaFactor = false) {   // trimite(token) -> Promise<Response>
  await _reinnoiesteDacaTrebuie();
  const token = sesiune.token();
  if (schimbaFactor && token) {
    // Serverul invalidează generația precedentă înainte să sosească aici noul token.
    const rotatie = { vechi: token, nou: null };
    rotatieFactor = rotatie;
    rotatie.raspuns = (async () => {
      const raspuns = await trimite(token);
      if (raspuns.ok && sesiune.token() === token) {
        const date = await raspuns.clone().json();
        if (date.token && sesiune.token() === token) {
          rotatie.nou = date.token;
          sesiune.reinnoieste(date.token);
        }
      }
      return raspuns;
    })();
    return rotatie.raspuns;
  }
  const r = await trimite(token);
  const rotatie = rotatieFactor;
  if (r.status === 401 && rotatie && token === rotatie.vechi) {
    try { await rotatie.raspuns; } catch { /* se aplică reautentificarea obișnuită */ }
    if (rotatie.nou && sesiune.token() === rotatie.nou) return trimite(rotatie.nou);
  }
  if (r.status !== 401 || !token) return r;
  if (!sesiune.estePreview() && await ceraReautentificare()) return trimite(sesiune.token());
  sesiune.inchideLocal();
  throw { cod: 401, mesaj: "sesiune expirată, autentifică-te din nou" };
}

// [17.5-Z15, C476 / AC378] `{ pastreazaLaPlecare: true }`: scrierea pornită de un buton pleacă la server și dacă omul închide imediat
// fereastra ori pagina (navigarea anula cererea încă netrimisă, iar salvarea se pierdea fără urmă). Numai pentru corpuri mici (cota
// navigatorului pentru cererile păstrate e de 64 KiB în total); ecranul o cere explicit, celelalte cereri rămân neschimbate.
const PASTRATA_MAX_OCTETI = 16384;
async function _cere(metoda, cale, corp, cuOptiuni) {
  const optiuni = {
    method: metoda,
    headers: { "Content-Type": "application/json" },
  };
  if (corp !== undefined) optiuni.body = JSON.stringify(corp);
  if (cuOptiuni && cuOptiuni.pastreazaLaPlecare && metoda !== "GET" && new TextEncoder().encode(optiuni.body || "").length <= PASTRATA_MAX_OCTETI) {
    optiuni.keepalive = true;
  }
  // 401 DOAR cu sesiune (token trimis) e o sesiune expirată: /auth/login întoarce legitim 401 la credențiale greșite, iar
  // acolo mesajul real („email sau parola greșite") trebuie să ajungă la om. [login_401_v1]
  const r = await _cuSesiune((token) => {
    const h = Object.assign({}, optiuni.headers);
    if (token) h["Authorization"] = "Bearer " + token;
    return fetch(cale, Object.assign({}, optiuni, { headers: h }));
  }, cale === "/securitate/factor" && ["activeaza", "dezactiveaza"].includes(corp?.actiune));

  let date = null;
  try { date = await r.json(); } catch { date = null; }

  if (!r.ok) {
    const eroare = { cod: r.status, mesaj: _mesajEroare(r.status, date), erori_campuri: _erisCampuri(date),
                     detaliu: _detaliuStructurat(date) };   // [R126] refuzul structurat, nu doar fraza
    _refuzNevazut(eroare, metoda, cale);   // [refuz_vazut_v1]
    _butonSpreEcran(eroare, cale);   // [lotul 07.10 pct.2]
    throw eroare;
  }
  if (metoda !== "GET") { _refuzDepasit(cale); _anuntaSchimbarea(cale); }   // [654] după reușită, cererea pornită de un buton: mai jos   // [deficiența 190] refuzul de dinainte nu mai e adevărat; [286]
  return _cuLaValidare(r, date);
}

// ── [deficiența 286, clasa 265] O SCRIERE REUȘITĂ SE VEDE PE PAGINA PRINCIPALĂ ────────────────────────────────────────────────
// Contoarele cardurilor („De validat”, „De depus”, notele în ciornă) se citeau o dată, la desenarea paginii: după o validare sau o
// respingere rămâneau vechi până la reîncărcare. Orice scriere reușită prin `api.*` anunță `iconta:schimbare` (o dată, după ce se
// liniștesc scrierile în rafală); pagina principală, cât e afișată, își recitește contoarele (`cabinet.js`).
// [lotul 11, deficiența 422 — clasa 286] „contorul «De validat» și clopoțelul nu se actualizează după acțiuni”: același semnal îl ascultă
// și coaja (`navigator.js`: insigna clopoțelului, lista deschisă), iar evenimentul poartă căile scrise (`detail.cai`), ca un ecran să știe
// CE s-a schimbat (8c: „Regenerează amortizarea” se reactivează numai după o scriere în registrul mijloacelor fixe).
let _tSchimbare = null, _caiSchimbate = [];
function _anuntaSchimbarea(cale) {
  if (cale) _caiSchimbate.push(_ruta(cale));
  clearTimeout(_tSchimbare);
  _tSchimbare = setTimeout(() => {
    const cai = _caiSchimbate; _caiSchimbate = [];
    window.dispatchEvent(new CustomEvent("iconta:schimbare", { detail: { cai } }));
  }, 300);
}

// ── [deficiența 279, clasa] STAREA REALĂ A NOTELOR SALVATE ─────────────────────────────────────────────────────────────────
// Notele scrise de cine n-are drept de validare pleacă singure la validare (middleware-ul `main._autor_si_note_in_coada`), DUPĂ
// ce ruta a răspuns — deci un mesaj compus din răspuns („creată ca ciornă”) mințea. Middleware-ul trimite antetul
// `X-Iconta-La-Validare` (etichetele elementelor din coadă); aici ajunge pe rezultat ca `laValidare`. Mesajele de salvare spun starea
// prin `stareNota` / `pasNota`, nu prin cuvântul „ciornă” scris de mână (gard: `core/test_stare_nota_salvata.py`).
// [deficiența 368, decizia Costin 19.10.2026 „Se validează automat”] La o firmă în partidă simplă (PFA / II / IF) notele cererii se validează
// automat, ca note interne (`uc_coada.note_interne`): antetele `X-Iconta-Note-Interne` (etichetele) și `X-Iconta-Note-Interne-Refuzate`
// ([{eticheta, motiv}] — nota refuzată rămâne ciornă) ajung pe rezultat ca `interne` / `interneRefuzate`.
function _cuLaValidare(r, date) {
  if (!date || typeof date !== "object" || !r.headers) return date;
  for (const [antet, cheie] of [["X-Iconta-La-Validare", "laValidare"], ["X-Iconta-Note-Interne", "interne"],
                                ["X-Iconta-Note-Interne-Refuzate", "interneRefuzate"]]) {
    const v = r.headers.get(antet);
    if (v) { try { date[cheie] = JSON.parse(decodeURIComponent(v)); } catch { date[cheie] = []; } }
  }
  return date;
}
/** [368] Ce e nota internă a unei firme în partidă simplă — o singură definiție a textului. */
export const TEXT_NOTA_INTERNA = "Evidența PFA e registrul de încasări și plăți; notele interne poartă TVA-ul, când firma e plătitoare (D300 / D394).";
function _numar(x) { return (x && x.length) || 0; }
/** [368] Notele interne refuzate ale cererii ([{eticheta, motiv}], din antet — nu din corpul rutei): o singură citire, pentru ecrane. */
export function refuzuriInterne(r) {
  return (r && r.interneRefuzate) || [];
}
/** Starea notei (notelor) după salvare: „notă internă”, „trimisă la validare în cabinet” sau „ciornă”. */
export function stareNota(r, plural = false) {
  if (r && _numar(r.interne) && !_numar(r.interneRefuzate)) return plural ? "note interne" : "notă internă";
  const lv = r && _numar(r.laValidare);
  return lv ? (plural ? "trimise la validare în cabinet" : "trimisă la validare în cabinet") : (plural ? "ciorne" : "ciornă");
}
/** Pasul următor, după starea reală. Refuzul validării interne (R3, casa sub zero, perioada blocată…) se spune, cu motivul. */
export function pasNota(r, plural = false) {
  const rf = refuzuriInterne(r);
  if (r && _numar(r.interne) && !rf.length) return TEXT_NOTA_INTERNA;
  const refuz = rf.map((x) => `Nota ${esc(x.eticheta || "")} nu s-a validat ca notă internă: ${esc(x.motiv || "")}`).join(" ");
  const lv = r && _numar(r.laValidare);
  if (refuz && !lv) return refuz + (rf.length > 1 ? " Până atunci rămân ciorne și nu intră în D300 / D394." : " Până atunci rămâne ciornă și nu intră în D300 / D394.");
  const pas = lv ? (plural ? "Cabinetul le validează; până atunci nu se modifică și nu se șterg." : "Cabinetul o validează; până atunci nu se modifică și nu se șterge.")
    : (plural ? "Le validezi din Registrul jurnal." : "O validezi din Registrul jurnal.");
  return refuz ? refuz + " " + pas : pas;
}

// ── [deficiența 279 + clasa 259] REFUZUL PE RÂND ───────────────────────────────────────────────────────────────────────────
// Refuzul unei acțiuni de pe un rând (Șterge, Stornează, Stabilește cota…) se punea ca `<span>` lângă buton, în coloana butoanelor,
// unde strângea textul rândului. Acum stă sub textul rândului (`.pf-frand-text`), pe lățimea lui; fără rând, sub buton, pe rând propriu.
export function refuzPeRand(buton, mesaj) {
  const rand = buton && buton.closest && buton.closest(".pf-frand");
  const loc = (rand && rand.querySelector(".pf-frand-text")) || null;
  const vechi = (loc || buton.parentElement || document).querySelectorAll(":scope > .msg-refuz-rand");
  vechi.forEach((x) => x.remove());
  const d = document.createElement("div");
  d.className = "msg-eroare msg-refuz-rand";
  d.textContent = mesaj || "Acțiunea a fost refuzată.";
  if (loc) loc.appendChild(d); else buton.insertAdjacentElement("afterend", d);
  aduInVedere(d);
}

// [p36_postform] trimitere multipart (FormData) - pt upload fisiere/imagini
// ── [refuz_vazut_v1, 27.08.2026] Un refuz la o SCRIERE nu poate rămâne nevăzut ──────────
// Costin: „am pierdut o jumătate de oră pe «butonul nu face nimic» […] eroarea e prinsă și nu
// ajunge la om. Consecința nu e neplăcerea, e că nu se poate diagnostica nimic din afară."
// Aceeași clasă cu observația 2 din R71 (ReferenceError înghițit de un `catch`) și cu
// `except Exception: pass` de la R73 — doar mutată în stratul de prezentare.
//
// MĂSURAT ÎNTÂI (`core/scan_refuz_tacut.py`, 27.08.2026): din 243 de `catch`-uri peste un apel
// `api.*`, **227 arată ceva**, iar **16 sunt scrieri care pot refuza fără să spună motivul**.
// Reparația e UNA, aici — nu șaisprezece, formular cu formular.
//
// CUM: după un refuz la o scriere, se așteaptă puțin. Dacă mesajul NU apare nicăieri în pagină,
// îl arată stratul de prezentare. Verificarea e pe DOM-ul randat, nu pe cooperarea apelantului:
// un ecran care afișează prin `insertAdjacentHTML`, prin `arataMesaj` sau altfel e recunoscut
// la fel, fără să fie modificat.
//
// CE NU FACE, declarat:
//   - **nu se aplică la GET.** O citire de fundal care eșuează (un badge, un contor) nu trebuie
//     să întrerupă omul; acelea sunt 70, și rămân tăcute deliberat.
//   - **nu repară mesajul**, doar îl face vizibil. Dacă serverul răspunde prost, banner-ul o
//     arată la fel de prost — și e mai bine să se vadă.
//   - **nu prinde refuzurile care nu trec prin `api.*`.**
const _REFUZ_ASTEPTARE_MS = 700;

function _bannerRefuz(mesaj, cale) {
  const vechi = document.getElementById("refuz-nevazut");
  if (vechi) vechi.remove();
  const d = document.createElement("div");
  d.id = "refuz-nevazut";
  if (cale) d.dataset.ruta = String(cale).split("?")[0];
  d.setAttribute("role", "alert");
  d.setAttribute("aria-live", "assertive");
  d.className = "refuz-nevazut";   // stilul trăiește în `stil.css`, nu aici (DS: raza din token)
  const t = document.createElement("div");
  t.className = "rn-mesaj";
  t.textContent = mesaj;
  const b = document.createElement("button");
  b.type = "button";
  b.textContent = "Am înțeles";
  b.className = "buton-secundar rn-inchide";
  b.addEventListener("click", () => d.remove());
  d.appendChild(t);
  d.appendChild(b);
  document.body.appendChild(d);
  // [lotul 13, deficiența 625; comanda 13.1: „fereastra plutitoare dispare la schimbarea ecranului și mesajul se pierde”] bannerul nu
  // mai pleacă singur după 12 s: rămâne până la „Am înțeles”, până la o scriere reușită pe aceeași rută (`_refuzDepasit`) sau până la
  // următoarea acțiune care scrie (`refuzuriVechi`, 654)
}

// ── [lotul 07.10 pct.2, comanda Costin 06.10.2026] REFUZUL CARE TRIMITE ÎN ALT ECRAN ARE BUTON SPRE EL, ORIUNDE E ARĂTAT ──
// „Orice mesaj care trimite în alt ecran are buton direct spre el și readuce la formular.” Serverul pune ținta în refuz
// (`detail.ecran`, ex. metoda de stoc -> „date_firma”); aici, o singură dată pentru toată aplicația, butonul se adaugă lângă
// mesajul afișat — oricare ar fi ecranul care l-a afișat (prin `arataMesaj`, în rezultatul emiterii, în bannerul de refuz
// nevăzut). Ecranul se deschide PESTE cel curent, deci „←” readuce formularul. Un ecran care pune singur butonul (emiterea)
// nu primește al doilea: butoanele poartă `data-ecran-destinatie`. Gard: `core/test_refuz_spre_ecran.py`.
const _SELECTOR_ZONA_REFUZ = ".msg-eroare, .msg-avert, .em-rezultat, .em-curs-box, .rn-mesaj, .pf-intro";
function _butonSpreEcran(eroare, cale) {
  const det = eroare && eroare.detaliu;
  const m = String((eroare && eroare.mesaj) || "").trim();
  const tid = (String(cale || "").match(/^\/tenants\/(\d+)\//) || [])[1];
  if (!det || !det.ecran || !m || !tid) return;
  const pune = async () => {
    const zone = [...document.querySelectorAll(_SELECTOR_ZONA_REFUZ)].filter((el) => (el.textContent || "").indexOf(m) >= 0);
    if (!zone.length) return false;
    const el = zone[zone.length - 1];
    const cadru = el.closest(".em-curs-box, #refuz-nevazut") || el;
    // [lotul 13, plasa 436 / 284 / 299 — clasa 515] zona ascunsă cât stă caseta „NU s-a salvat.” își ține butoanele imediat după ea
    // (`coada_trimite._actiuniRefuz`): un buton spre ecran pus acolo e „butonul de lângă refuz”, nu se mai adaugă al doilea, ascuns
    const dupa = el.nextElementSibling;
    if (cadru.querySelector("[data-ecran-destinatie]") || (dupa && dupa.querySelector("[data-ecran-destinatie]"))) return true;
    const { butonSpreEcran } = await import("./ecrane/ecran_destinatie.js?v=b3d45000bd");
    const z = document.createElement("span");
    z.className = "ecran-destinatie";
    el.appendChild(z);
    butonSpreEcran(z, det.ecran, window._navGlobal, Number(tid), { clasa: "buton-secundar", camp: det.camp_ecran || null });
    return true;
  };
  // după ce ecranul a afișat refuzul; iar dacă nu l-a afișat, după bannerul de refuz nevăzut
  setTimeout(async () => { if (!(await pune())) setTimeout(pune, _REFUZ_ASTEPTARE_MS + 50); }, 30);
}

// [lotul 12, deficiența 642 — „mesajul de refuz apare de două ori”, formularul de înregistrare] „arătat deja” se citește pe text cu
// spațiile strânse (un refuz pe mai multe rânduri, scris într-o zonă fără `pre-line`, ajunge în pagină pe un rând), iar un refuz cu
// erori de câmp e arătat când FIECARE eroare a lui e în pagină (lângă câmp / în „NU s-a salvat.”), chiar dacă fraza lui întreagă nu
// e — altfel bannerul o repeta. Gard: core/test_lot12_form2_inregistrare.py.
function _faraSpatii(t) { return String(t || "").replace(/\s+/g, " ").trim(); }
function _refuzNevazut(eroare, metoda, cale) {
  if (metoda === "GET") return;
  // [15.1, F-A.1] o ÎNTREBARE a serverului („Pleacă marfa acum?”, `INTREABA_*`) nu e un refuz: ecranul o pune într-o casetă-poartă, deci nu mai apare și în bannerul roșu
  if (eroare && eroare.detaliu && /^INTREABA_/.test(String(eroare.detaliu.cod || ""))) return;
  const m = String((eroare && eroare.mesaj) || "").trim();
  if (!m) return;
  // [17.5-F10, AC203 / C251] eroarea de câmp e scrisă pe ecran cu minusul tipografic (`eroareCamp` -> `minusReal`: „(−1)”), serverul o trimite cu cratimă
  // („(-1)”): comparată pe text brut, un refuz arătat întreg (lângă câmp și în „NU s-a salvat.”) părea nevăzut și deschidea și fereastra „Am înțeles”, peste
  // totaluri. Ambele părți se compară cu minusul pus la fel.
  const _cmp = (t) => _faraSpatii(minusReal(t));
  setTimeout(() => {
    const text = _cmp(document.body ? document.body.innerText : "");
    const campuri = ((eroare && eroare.erori_campuri) || []).map((c) => _cmp(c && c.mesaj)).filter(Boolean);
    if (text.indexOf(_cmp(m)) >= 0 || (campuri.length && campuri.every((c) => text.indexOf(c) >= 0))) return;   // arătat — nu dublăm
    _bannerRefuz(m, cale);
  }, _REFUZ_ASTEPTARE_MS);
}

// [deficiența 190, proba blocului C: „D710 cere cel puțin o obligație corectată.” de la prima generare rămânea pe ecran după „Trimisă
// în coada de validare”] Bannerul de refuz ține minte ruta refuzată (fără parametrii din `?`); o scriere reușită pe aceeași rută îl
// scoate — refuzul a fost depășit, iar un mesaj de eroare lângă confirmarea succesului ar spune două lucruri opuse.
function _ruta(cale) { return String(cale || "").split("?")[0]; }
function _refuzDepasit(cale) {
  const b = document.getElementById("refuz-nevazut");
  if (b && b.dataset.ruta === _ruta(cale)) b.remove();
}

// ── [R131, 04.09.2026] O DESCARCARE care esueaza spune DE CE ────────────────────────────
// Un raspuns binar (PDF, XML, ZIP, imagine) nu poate trece prin `api.get` — deci cele 13 locuri
// care descarca un fisier chemau `fetch` direct, si ocoleau si `_refuzNevazut`. MASURAT
// (`core/scan_descarcare_muta.py`, 04.09.2026): **toate 13** aveau aceeasi forma —
// `if (!r.ok) throw new Error("eroare " + r.status)`. Adica aruncau motivul serverului si puneau
// in locul lui propriul numar. Serverul spunea *„chitanta inexistenta"*; omul citea *„eroare
// 404"*, iar la doua locuri *„Eroare — reincearca"* — un sfat care nu poate reusi niciodata,
// fiindca factura tot nu exista la a doua apasare.
//
// Reparatia e UNA, aici, nu treisprezece — acelasi tipar ca `refuz_vazut_v1`.
//
// DE CE trece prin `_refuzNevazut` desi multe sunt `GET`: o descarcare pe care omul a cerut-o
// APASAND un buton nu e o citire de fundal. Exceptia „GET-urile tac" din `_refuzNevazut` exista
// pentru badge-uri si contoare care se incarca singure; aici omul asteapta un fisier, iar daca
// nu vine, tacerea e chiar defectul. De asta se trimite `"DESCARCARE"`, nu metoda HTTP.
export async function cereBlob(cale, optiuni = {}) {
  const metoda = optiuni.metoda || "GET";
  const antete = {};
  let corp;
  if (optiuni.formData !== undefined) corp = optiuni.formData;   // multipart: boundary automat
  else if (optiuni.corp !== undefined) { antete["Content-Type"] = "application/json"; corp = JSON.stringify(optiuni.corp); }
  const r = await _cuSesiune((token) => {   // același drum ca `_cere`
    const h = Object.assign({}, antete);
    if (token) h["Authorization"] = "Bearer " + token;
    return fetch(cale, { method: metoda, headers: h, body: corp });
  });
  if (!r.ok) {
    let date = null;
    try { date = JSON.parse(await r.text()); } catch { date = null; }   // corpul e JSON chiar cand raspunsul „bun" ar fi fost binar
    const eroare = { cod: r.status, mesaj: _mesajEroare(r.status, date), erori_campuri: _erisCampuri(date),
                     detaliu: _detaliuStructurat(date) };
    _refuzNevazut(eroare, "DESCARCARE");
    throw eroare;
  }
  return r;   // raspunsul intreg: apelantul are nevoie si de `Content-Disposition`, nu doar de blob
}

// `descarca(cale, numeFisier, optiuni)` — cazul obisnuit: ia fisierul si il salveaza pe disc.
// Numele din `Content-Disposition` bate `numeFisier` cand serverul il trimite (el stie seria si
// numarul; ecranul le-ar ghici).
// [17.5-Q9, F045] conținutul fișierului se citește ca octeți (`arrayBuffer`), apoi se face blobul: `r.blob()` golea răspunsul direct în
// depozitul de bloburi al navigatorului, pe lângă jurnalul de rețea, iar răspunsul descărcat nu mai putea fi confruntat cu fișierul salvat
// (proba F045 compară octeții răspunsului cu ai descărcării). Fișierul salvat sau deschis e același.
async function _blobCitit(r) {
  return new Blob([await r.arrayBuffer()], { type: r.headers.get("Content-Type") || "" });
}
export async function descarca(cale, numeFisier, optiuni = {}) {
  const r = await cereBlob(cale, optiuni);
  const cd = r.headers.get("Content-Disposition") || "";
  const m = cd.match(/filename="([^"]+)"/);
  const url = URL.createObjectURL(await _blobCitit(r));
  const a = document.createElement("a");
  a.href = url;
  a.download = m ? m[1] : numeFisier;
  a.click();
  URL.revokeObjectURL(url);
}

// `deschide(cale, optiuni)` — fisierul se arata, nu se salveaza (PDF intr-un tab nou).
export async function deschide(cale, optiuni = {}) {
  const r = await cereBlob(cale, optiuni);
  const url = URL.createObjectURL(await _blobCitit(r));
  window.open(url, "_blank");
  setTimeout(() => URL.revokeObjectURL(url), 60000);
}

async function cereForm(cale, formData) {
  const deblocheaza = blocheazaButon("POST");
  const declansator = _butonScriere && Date.now() - _butonScriereT < FEREASTRA_REFUZ_MS ? _butonScriere : null;
  try {
    return await _cereForm(cale, formData);
  } catch (e) {
    if (declansator) { _butonScriere = declansator; _butonScriereT = Date.now(); _aprindeButonul(); }   // [410] ca la `cere`
    if (declansator) setTimeout(() => _campuriAutomat(e, declansator), 0);   // [440] ca la `cere`
    throw e;
  } finally { deblocheaza(); }
}
async function _cereForm(cale, formData) {
  // NU setam Content-Type (boundary auto); același drum cu sesiune ca `_cere` [login_401_v1]
  const r = await _cuSesiune((token) => fetch(cale, { method: "POST", body: formData,
                                                       headers: token ? { Authorization: "Bearer " + token } : {} }));
  let date = null;
  try { date = await r.json(); } catch { date = null; }
  if (!r.ok) {
    const eroare = { cod: r.status, mesaj: _mesajEroare(r.status, date), erori_campuri: _erisCampuri(date),
                     detaliu: _detaliuStructurat(date) };   // [R126] refuzul structurat, nu doar fraza
    _refuzNevazut(eroare, "POST", cale);   // [refuz_vazut_v1] cereForm e mereu POST
    _butonSpreEcran(eroare, cale);   // [lotul 07.10 pct.2]
    throw eroare;
  }
  _refuzDepasit(cale);   // [deficiența 190]
  _anuntaSchimbarea(cale);   // [286]
  return _cuLaValidare(r, date);
}

// ── [C103] RĂSPUNSUL UNEI CERERI VECHI NU SE SCRIE PESTE CEL NOU ─────────────────────────────────────────────────────────
// Un ecran care cere din nou la fiecare editare (propunerea reevaluării, zilele concediului, lista unei luni) poate avea două cereri
// în zbor; răspunsurile sosesc în orice ordine, iar cel vechi, sosit ultimul, ar pune pe ecran altă cifră decât cea scrisă în câmp.
// UN mecanism: funcția care cere ia un jeton înaintea cererii și, după răspuns (și în `catch`), iese dacă între timp a pornit alta:
//   const cerereNoua = ultimaCerere();                       // o dată, lângă funcție
//   const actuala = cerereNoua();                            // la fiecare cerere
//   const r = await api.get(...); if (!actuala()) return;    // un răspuns depășit nu se scrie
// Un ecran deschis de mai multe ori cu alt `corp` (punctul de intrare al ecranului) ține contorul pe elementul lui:
// `ultimaCerere(corp)` întoarce de fiecare dată aceeași fabrică pentru același element, deci două ferestre nu se anulează între ele.
// Gard: `core/test_cerere_veche.py` (detectorul `scripts/scan_cerere_veche.js`).
const _fabriciPeElement = new WeakMap();
export function ultimaCerere(el) {
  if (el) {
    if (!_fabriciPeElement.has(el)) _fabriciPeElement.set(el, ultimaCerere());
    return _fabriciPeElement.get(el);
  }
  let n = 0;
  return () => { const k = ++n; return () => k === n; };
}

// [C103, a doua fațetă] Răspunsul unei editări re-desenează formularul cât omul scrie deja în câmpul următor: fără asta, câmpul e
// înlocuit, iar ce a tastat și n-a confirmat încă (`change`) dispare — testul ajustării manuale din reevaluare a picat așa, la
// întâmplare. `randeaza` rulează, apoi câmpul activ (după `id`) primește înapoi ce scria omul, cu focusul și cursorul; dacă valoarea
// lui diferă de cea re-desenată, la părăsirea câmpului pleacă `change`, ca editarea să ajungă în model ca de obicei.
export function pastreazaCampulActiv(radacina, randeaza) {
  const a = document.activeElement;
  const id = a && a.id && radacina.contains(a) && /^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName)
    && !["file", "checkbox", "radio", "hidden"].includes(a.type) ? a.id : null;
  const valoare = id ? a.value : null;
  const sel = id && typeof a.selectionStart === "number" ? [a.selectionStart, a.selectionEnd] : null;
  const r = randeaza();
  if (!id) return r;
  const nou = radacina.querySelector("#" + CSS.escape(id));
  if (!nou || nou === a) return r;
  const diferit = nou.value !== valoare;
  if (diferit) nou.value = valoare;
  nou.focus({ preventScroll: true });
  if (sel) { try { nou.setSelectionRange(sel[0], sel[1]); } catch { /* câmpuri fără selecție (number, date) */ } }
  if (diferit) nou.addEventListener("blur", () => nou.dispatchEvent(new Event("change", { bubbles: true })), { once: true });
  return r;
}

export const api = {
  get: (cale) => cere("GET", cale),
  post: (cale, corp, optiuni) => cere("POST", cale, corp, optiuni),
  put: (cale, corp, optiuni) => cere("PUT", cale, corp, optiuni),
  del: (cale) => cere("DELETE", cale),
  postForm: (cale, formData) => cereForm(cale, formData),
};
// ── [lotul 07.10 pct.3, comanda Costin 06.10.2026] MESAJUL DE DUPĂ UN BUTON SE ADUCE ÎN VEDERE ─────────────────────────
// „Mesajele apărute după apăsarea unui buton (refuzuri, întrebări) cad sub zona vizibilă și trec neobservate. Ecranul aduce
// mesajul în vedere – în toată aplicația, nu doar la factură.” UN mecanism, aici, nu câte unul pe ecran:
//   - `aduInVedere(el)`: în FEREASTRA_ACTIUNE_MS de la o apăsare a omului, mesajul se derulează în zona vizibilă; dacă apar
//     mai multe deodată (erori pe trei câmpuri), se aduce cel mai de sus — primul câmp vinovat;
//   - îl cheamă helperii comuni (`arataMesaj`, `eroareCamp`, `confirmaCaseta`) — iar orice refuz din `catch` trece prin ei
//     (garda refuzului din catch) —, deci refuzurile din toată aplicația sunt acoperite fără să fie atinse;
//   - casetele scrise DIRECT de un ecran după un buton (întrebarea „Pleacă marfa acum?”, refuzurile structurate ale emiterii)
//     le prinde observatorul de mai jos după clasa lor (`SELECTOR_MESAJ`), când elementul ADĂUGAT e chiar caseta — nu când
//     se redesenează un ecran întreg care conține casete statice (acelea nu sunt „după un buton”).
// Fără apăsare recentă (un ecran care se deschide singur, un contor care se reîncarcă) nu se derulează nimic.
// Gard: `core/test_mesaj_in_vedere.py`.
export const FEREASTRA_ACTIUNE_MS = 3000;
export const SELECTOR_MESAJ = ".msg-eroare, .msg-avert, .msg-info, .msg-ok, #caseta-atentie-activa, .caseta-poarta, .em-curs-box, .em-rau, .em-bun, [role=alert]";
let _ultimaActiuneOm = 0;
document.addEventListener("pointerdown", () => { _ultimaActiuneOm = Date.now(); }, true);
document.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") _ultimaActiuneOm = Date.now(); }, true);
let _deAdus = [];
export function aduInVedere(el, dinRefuz = false) {
  if (!el || !el.isConnected) return;
  // [lotul 12, 171 redeschisă la e2e 25.10.2026] o linie de STARE a ecranului (citită la deschidere și la fiecare redesenare, ex. starea
  // SPV a firmei) nu e rezultatul butonului apăsat: în cele 3 s de după clic ea trăgea fereastra după ea (Control fiscal sărea la
  // „Salvează”). Zona ei poartă `data-stare-ecran`. DS cap.6.
  if (el.closest("[data-stare-ecran]")) return;
  // [17.5-Q12, F045] caseta „NU s-a salvat.” e răspunsul la apăsarea omului oricât ar întârzia serverul: se aduce în vedere și după cele 3 s
  if (!dinRefuz && Date.now() - _ultimaActiuneOm > FEREASTRA_ACTIUNE_MS) return;
  _deAdus.push(el);
  if (_deAdus.length > 1) return;   // același cadru: se alege cel mai de sus, o singură derulare
  requestAnimationFrame(() => {
    const vii = _deAdus.filter((e) => e.isConnected && e.getClientRects().length);
    _deAdus = [];
    if (!vii.length) return;
    vii.sort((a, b) => a.getBoundingClientRect().top - b.getBoundingClientRect().top);
    // [17.5-Q12, F045] la un refuz de salvare, caseta lui de lângă buton („NU s-a salvat.”, cu fiecare câmp ca trimitere) e mesajul de adus în vedere,
    // nu eroarea cea mai de sus de lângă un câmp: la 603×590 caseta rămânea sub vedere cât eroarea câmpului CUI era deja la vedere sus
    const t = vii.find((e) => e.matches(".refuz-salvare")) || vii[0];
    // [17.5-Q12, F045] așezarea casetei de refuz se poate schimba după ce apare (bara lipită care o ține trece în corp, `.bara-fixa-libera`, iar caseta
    // coboară la capătul lui, sub bara de jos): se reverifică o dată, după ce cadrul s-a stabilizat, și se aduce din nou în vedere
    if (t.matches(".refuz-salvare")) setTimeout(() => { if (t.isConnected && t.getClientRects().length && !_inVedere(t)) _aduDeasupraBarei(t); }, 700);
    if (_inVedere(t)) return;   // deja în vedere: nu se mișcă nimic
    t.scrollIntoView({ block: "nearest", behavior: "smooth" });
  });
}
// derularea până la element, apoi încă atât cât îl acoperă bara de jos a ferestrei (lipită peste capătul corpului), fără să-i scoată începutul din vedere
function _aduDeasupraBarei(t) {
  t.scrollIntoView({ block: "nearest" });
  const c = t.closest(".fereastra-corp"), fer = t.closest(".fereastra");
  const bara = fer ? [...fer.querySelectorAll(".fereastra-jos")].find((b) => !b.contains(t) && getComputedStyle(b).position !== "static") : null;
  if (!c || !bara) return;
  const r = t.getBoundingClientRect(), bt = bara.getBoundingClientRect().top, sus = c.getBoundingClientRect().top;
  if (r.bottom > bt) c.scrollTop += Math.max(0, Math.min(r.bottom - bt + 8, r.top - sus));
}
// elementul e întreg între marginea de sus a corpului ferestrei și marginea de jos a vederii: corpul, ecranul și bara de jos a ferestrei
// (`.fereastra-jos`, lipită peste corp) — un rezultat acoperit de bara de jos nu e „în vedere”
function _inVedere(t) {
  const r = t.getBoundingClientRect();
  const c = t.closest(".fereastra-corp");
  const vh = window.innerHeight || document.documentElement.clientHeight;
  const sus = Math.max(0, c ? c.getBoundingClientRect().top : 0);
  let jos = Math.min(vh, c ? c.getBoundingClientRect().bottom : vh);
  const fer = t.closest(".fereastra");
  const bara = fer ? [...fer.querySelectorAll(".fereastra-jos")].find((b) => !b.contains(t) && getComputedStyle(b).position !== "static") : null;
  if (bara) { const bt = bara.getBoundingClientRect().top; if (bt > sus) jos = Math.min(jos, bt); }
  return r.top >= sus && r.bottom <= jos;
}
// [lotul 12, deficiența 45 — clasa „mesajul scris direct”] o zonă de mesaj care EXISTĂ deja și primește textul după buton
// (`rez.textContent = …; rez.className = "em-rezultat em-rau"`, `eroare.textContent = …`) nu e un nod adăugat: observatorul vede acum și
// textul schimbat (`characterData`, `childList` pe zonă) și clasa pusă după (`attributes: class`), cât timp zona are clasa unui mesaj.
if (typeof MutationObserver !== "undefined") {
  new MutationObserver((lista) => {
    if (Date.now() - _ultimaActiuneOm > FEREASTRA_ACTIUNE_MS) return;
    for (const m of lista) {
      if (m.type === "childList") for (const n of m.addedNodes) if (n.nodeType === 1 && n.matches(SELECTOR_MESAJ)) aduInVedere(n);
      const t = m.target && (m.target.nodeType === 1 ? m.target : m.target.parentElement);
      if (t && t.matches(SELECTOR_MESAJ) && (t.textContent || "").trim()) aduInVedere(t);
    }
  }).observe(document.documentElement, { childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ["class"] });
}

// [msg_conventie_v1] helper global mesaje: tip = "eroare" | "avert" | "info"
export function arataMesaj(el, txt, tip = "info") {
  if (!el) return;
  // [08.10.2026, găsit de proba „depusă în afara iConta”] Un container care ține CÂMPURI de formular nu e o zonă de mesaj: `textContent`
  // le-ar șterge (formularul dispărea la „Salvează” fără dată). Mesajul merge într-un copil propriu, pus la capătul containerului;
  // câmpurile rămân. Zonele de mesaj (fără câmpuri) se rescriu ca înainte. DS cap.6 v2.82; gard `core/test_mesaj_in_formular.py`.
  if (el.querySelector("input, select, textarea")) {
    let z = el.querySelector(":scope > .msg-in-formular");
    if (!z) { z = document.createElement("div"); z.className = "msg-in-formular"; el.appendChild(z); }
    el = z;
  }
  if (el.hasAttribute("data-in-refuz")) { el.hidden = false; el.removeAttribute("data-in-refuz"); }   // [515] mesajul nou se vede
  el.textContent = txt || "";
  el.className = el.className.replace(/\bmsg-(eroare|avert|info|ok)\b/g, "").trim();
  el.classList.add("msg-" + tip);
  if (txt) aduInVedere(el);   // [lotul 07.10 pct.3]
  if (txt && tip === "eroare") refuzSalvare({ mesaj: el });   // [410] refuzul formularului: „NU s-a salvat” lângă butonul apăsat
}

// [G10 cap.6 v2.30] eroare de camp: <span class="msg-eroare" data-camp> imediat dupa inputul #idCamp.
// Intoarce false daca #idCamp nu exista -> apelantul cade la B (zona generica). Fallback OBLIGATORIU.
export function eroareCamp(root, idCamp, txt, { inRezumat = true } = {}) {
  // un nume de câmp din refuzul serverului poate fi oricum (`linii[0].cantitate`, de la validarea corpului): selectorul se scapă, iar un
  // nume fără câmp pe ecran cade la zona generică, nu aruncă
  const inp = idCamp ? (root || document).querySelector("#" + CSS.escape(String(idCamp))) : null;
  if (!inp) return false;
  // [lotul 13, 655] un număr scris greșit („1.5o0”): orice ar spune ecranul despre valoare („Suma trebuie să fie mai mare ca 0.”) presupune
  // un număr citit; cauza e scrierea, iar omul află cum se scrie (plasa lotului 13: Casă spunea „Suma trebuie …” peste „Scrie numărul …”)
  if (numarScrisGresit(inp)) txt = MESAJ_NUMAR_RO;
  txt = minusReal(txt);   // [17.5-Q12, F015] suma negativă din refuzul lângă câmp are minusul ca în tabele („−96.951,54”), nu cratima
  // [fieldmark 18.08.2026] marcaj VIZUAL pe campul vinovat (contur rosu + aria-invalid), nu doar mesaj
  // ancorat: la un formular lung, mesajul rosu nu spune singur CARE input e problema. Regula 14 pct.4.
  inp.classList.add("camp-invalid");
  inp.setAttribute("aria-invalid", "true");
  // [441] câmpul de dată golibil stă cu butonul lui într-un `.data-golibila`: eroarea vine după cutie, sub câmp, nu lângă „×”
  const ancora = _ancoraCamp(inp);
  let sp = ancora.parentElement && ancora.parentElement.querySelector('.msg-eroare[data-camp="' + idCamp + '"]');
  if (!sp) {
    sp = document.createElement("span");
    sp.className = "msg-eroare";
    sp.setAttribute("data-camp", idCamp);
    ancora.insertAdjacentElement("afterend", sp);
  }
  sp.textContent = txt;
  // [lotul 11, 440] eroarea e legată de câmp și pentru cititorul de ecran: `aria-describedby` numește textul ei (pe lângă descrierile
  // pe care câmpul le avea deja); `_dezleagaEroarea` o scoate când câmpul e corectat
  if (!sp.id) sp.id = "eroare-" + String(inp.id || idCamp).replace(/[^\w-]/g, "_");
  const descr = (inp.getAttribute("aria-describedby") || "").split(/\s+/).filter(Boolean);
  if (!descr.includes(sp.id)) inp.setAttribute("aria-describedby", descr.concat(sp.id).join(" "));
  aduInVedere(inp);   // [lotul 07.10 pct.3] câmpul vinovat (cel mai de sus, dacă sunt mai multe) intră în vedere
  // [410] și în lista „NU s-a salvat” de lângă butonul apăsat; [17.5-Z1, AC424] `inRezumat: false` = refuzul stă o singură dată, la câmpul care îl
  // corectează (formularele care spun separat, lângă buton, că nu s-a salvat — Operațiuni speciale)
  if (inRezumat) refuzSalvare({ camp: inp, txt });
  return true;
}

// [lotul 12, 642] la fel câmpul cu un buton pe rândul lui (`.camp-cu-buton`: CUI + „Verifică la ANAF”): eroarea vine sub rând, nu între
// câmp și buton
function _ancoraCamp(inp) {
  const p = inp.parentElement;
  return (p && (p.classList.contains("data-golibila") || p.classList.contains("camp-cu-buton"))) ? p : inp;
}

// [deficiența 410, retestul Costin 19.10.2026, PRIORITAR — clasă, TOATE formularele] „La orice Salvează refuzat: «NU s-a salvat» lângă
// buton + lista tuturor câmpurilor lipsă cu trimitere; nu se pierde ce s-a scris.” Instanța: Date firmă, câmpurile marcate erau în afara
// vederii (sau într-un bloc ascuns), iar lângă „Salvează” nu apărea nimic. UN mecanism, aici, nu câte unul pe ecran:
//   - butonul apăsat care SCRIE (`data-actiune` cu POST / PUT / PATCH / DELETE, sau fără declarație) e ținut minte la clic (captură);
//   - orice refuz de câmp (`eroareCamp`, deci și erorile de câmp întoarse de server) și orice refuz de formular (`arataMesaj(…,
//     "eroare")`) de după acel clic se adună în `.refuz-salvare` (role=alert), pus imediat după rândul butonului: „NU s-a salvat.”, apoi
//     câmpurile, fiecare cu eticheta lui și cu trimitere (clic = câmpul în vedere, cu focus), iar un refuz fără câmp cu textul lui întreg
//     (lotul 11, 440 — mai jos; înainte, o trimitere fără text);
//   - câmpul corectat iese din listă; lista goală dispare; un clic nou pe buton o golește. Nimic nu redesenează formularul, deci ce s-a
//     scris rămâne. Gard: verificator REFUZ_SALVARE + e2e `test_def_410_*`.
//   Refuzul se leagă de buton numai dacă vine din clicul lui: în partea sincronă a handlerului (validarea din ecran) sau din cererea
//   pornită de el (`cere`) — nu un mesaj apărut mai târziu (previzualizarea de după tastare, un buton care doar deschide formularul).
const _METODA_SCRIERE = /(^|\|)\s*(POST|PUT|PATCH|DELETE)\s/;
const FEREASTRA_REFUZ_MS = 300;
let _butonScriere = null, _butonScriereT = 0, _butonViu = false;
// „viu” = partea sincronă a handlerului clicului (validarea din ecran) sau `catch`-ul de după o cerere pornită de el; se stinge la
// următorul ciclu al buclei de evenimente
function _aprindeButonul() { _butonViu = true; setTimeout(() => { _butonViu = false; }, 0); }
document.addEventListener("click", (e) => {
  const b = e.target instanceof Element ? e.target.closest("button") : null;
  if (b && b.closest(".refuz-salvare")) return;   // trimiterile din listă nu schimbă butonul
  // butonul care poate SCRIE: cu acțiune de scriere declarată, sau fără nicio declarație (formularele generice, ex. Operațiuni — o
  // acțiune pe rută variabilă); nu cel declarat numai de citire (GET) și nici cel marcat „fără acțiune” (Verifică, + rând)
  const _da = b && b.getAttribute("data-actiune");
  _butonScriere = b && !b.hasAttribute("data-fara-actiune") && (_da == null || _METODA_SCRIERE.test(_da + " ")) ? b : null;
  _butonScriereT = Date.now();
  _aprindeButonul();
  if (_butonScriere && _butonScriere._refuz) { _scoateCaseta(_butonScriere._refuz); _butonScriere._refuz = null; }
  if (_butonScriere) { refuzuriVechi(_butonScriere); _marcajeVechi(_butonScriere); }   // [654] refuzurile de dinainte nu mai sunt adevărate
}, true);
// ── [lotul 13, deficiența 654 — clasa; comanda 13.1, verbatim: „Mesajele de eroare vechi («NU s-a salvat», «nu are ce genera») rămân pe
// ecran după acțiunea următoare, când eroarea e alta sau a dispărut.”] La apăsarea unui buton care scrie, refuzurile de dinainte din
// fereastra lui (casetele „NU s-a salvat.” ale oricărui buton, zonele de refuz ale formularului, bannerul refuzului nevăzut) pleacă:
// acțiunea nouă își spune singură refuzul, dacă are unul. Tot la apăsare pleacă și marcajele câmpurilor din fereastra butonului
// (`_marcajeVechi`), înainte ca handlerul să-și pună validarea: ce marchează clicul de acum (validarea lui, refuzul oricărei scrieri
// pornite de el) rămâne, oricare ar fi ordinea răspunsurilor. Refuzul de pe un rând (`refuzPeRand`) ține de rând și rămâne (DS cap.6).
// Gard: `core/test_lot13_ds_mesaje.py`, `core/test_lot13_portal_refuz_concurent.py`.
export function refuzuriVechi(buton) {
  const scop = buton && buton.closest(".fereastra, form, .acces-modal, .pacm");
  if (!scop) return;
  scop.querySelectorAll(".refuz-salvare").forEach(_scoateCaseta);
  // numai zonele în care s-a scris REFUZUL unei acțiuni (marcate de `refuzSalvare`), nu o stare a ecranului („nu s-a putut încărca”)
  scop.querySelectorAll("[data-refuz-actiune]").forEach((m) => {
    m.removeAttribute("data-refuz-actiune");
    if (m.hasAttribute("data-in-refuz")) { m.hidden = false; m.removeAttribute("data-in-refuz"); }
    m.textContent = "";
    if (m.classList.contains("login-eroare")) m.hidden = true;
  });
  const ban = document.getElementById("refuz-nevazut");
  if (ban) ban.remove();
}
function _marcajeVechi(buton) {
  const scop = buton && buton.isConnected && buton.closest(".fereastra, form, .acces-modal, .pacm");
  if (scop) curataEroriCamp(scop);
}
// [515] o casetă „NU s-a salvat.” care pleacă își dă înapoi zonele al căror text îl purta (le ascunsese ca textul să stea o dată)
function _scoateCaseta(box) {
  if (!box) return;
  box.querySelectorAll(".refuz-salvare-lista > li").forEach(_scoateRand);
  box.remove();
}
function _scoateRand(li) {
  const z = li._zona;
  if (z && z.hasAttribute("data-in-refuz")) { z.hidden = false; z.removeAttribute("data-in-refuz"); }
  li.remove();
}
function _etichetaCamp(inp) {
  const l = inp.closest("label") || (inp.id && document.querySelector('label[for="' + CSS.escape(inp.id) + '"]'));
  const t = l && (l.querySelector(".camp-eticheta") || l);
  const txt = ((t && t.textContent) || inp.getAttribute("aria-label") || inp.getAttribute("placeholder") || inp.id || "câmp")
    .replace(/[*]/g, "").replace(/\s+/g, " ").trim();
  return txt.length > 60 ? txt.slice(0, 57) + "…" : txt;
}
// [lotul 11, deficiența 440, comanda Costin 11.1 pct.16, verbatim: „toate erorile apar deodată, fiecare cu textul ei, în casetă și lângă
// câmp. Fără «motivul e mai sus». Pe toată aplicația.”] Caseta „NU s-a salvat.” spune FIECARE eroare cu textul ei: câmpul cu eticheta și
// motivul (motivul stă și lângă câmp, `eroareCamp`), refuzul de formular cu textul lui întreg — nu o trimitere „motivul e mai sus / mai
// jos” (DS cap.6 v2.89 înlocuit în v2.99). Excepția, ca același text să nu stea de două ori lipit: refuzul de formular a cărui zonă e chiar
// lângă buton (în rândul lui sau în vecinul imediat al rândului, `_langaButon`) nu se mai copiază — se citește acolo. O eroare de câmp fără câmp pe ecran
// (`{txt}`) intră cu textul ei. Gard: verificator ERORI_TOATE (fără „motivul e mai”) + e2e `test_def_440_*`.
// [lotul 13, plasa 410] butonul pus DIRECT în bara fixă (`.bara-fixa`, jos în fereastră) își ține caseta în bara însăși: rândul lui e butonul, nu bara
// (altfel caseta ajungea după bară, la capătul conținutului, la sute de pixeli de buton, în afara ferestrei vizibile)
// [15.1-E2] butonul principal stă în bara de jos a ferestrei (`.fereastra-jos`, cadru.js): caseta lui stă DEASUPRA barei, în zona de mesaje (`.bara-fixa`), nu în bară
function _randButon(b) { return b.closest(".fereastra-jos") || (b.parentElement && !b.parentElement.matches(".fereastra-corp, .bara-fixa, body") ? b.parentElement : b); }
function _puneLangaButon(rand, box) {
  if (!rand.matches(".fereastra-jos")) { rand.insertAdjacentElement("afterend", box); return; }
  let zona = rand.previousElementSibling;
  if (!zona || !zona.matches(".bara-fixa")) { zona = document.createElement("div"); zona.className = "bara-fixa"; rand.before(zona); }
  zona.appendChild(box);
}
function _langaButon(zona, b) {
  const rand = _randButon(b);
  if (rand.contains(zona)) return true;
  // [17.5-Z1, AC424] zona de mesaje a barei fixe a formularului din care cadrul a mutat butonul în bara de jos (urma lui, `__origine`) e tot a
  // butonului: refuzul stă o singură dată, în caseta de lângă el (Operațiuni speciale: «Generează nota» și `#op-mesaj`)
  const urma = b.__origine, fixa = urma && urma.isConnected && urma.parentElement && urma.parentElement.closest(".bara-fixa");
  if (fixa && fixa.contains(zona)) return true;
  if (rand.matches(".fereastra-jos")) { const z = rand.previousElementSibling; return !!z && z.matches(".bara-fixa") && z.contains(zona); }   // [15.1-E2] zona de mesaje de deasupra barei
  // vecinul imediat al rândului butonului (sus sau jos; caseta însăși și elementele goale nu se numără) ține zona
  const vecin = (el, dir) => {
    let x = el[dir];
    while (x && (x.classList.contains("refuz-salvare") || (!x.textContent.trim() && !x.contains(zona)))) x = x[dir];
    return x;
  };
  return [vecin(rand, "nextElementSibling"), vecin(rand, "previousElementSibling")].some((x) => x && x.contains(zona)
    && !x.querySelector("input, select, textarea"));
}
// [15.1, 712.1 / „același mesaj o singură dată pe ecran”] când caseta „NU s-a salvat” spune un text, aceleași cuvinte puse deja lângă un câmp
// (linia de stare a CUI-ului, eroarea câmpului) se ascund cât stă caseta: omul citește motivul o dată, nu de două ori
function _ascundeDuplicatele(box, text) {
  const t = String(text || "").replace(/\s+/g, " ").trim();
  if (t.length < 20) return;   // numai fraze: un cuvânt („obligatoriu”) poate fi corect de două ori
  const rad = box.closest(".fereastra") || document;
  rad.querySelectorAll(".em-cui-stare").forEach((e) => {   // numai linia de stare: eroarea de câmp stă lângă câmp ȘI în rezumat (625)
    if (box.contains(e) || e.hidden) return;
    if (String(e.textContent || "").replace(/\s+/g, " ").trim() === t) { e.hidden = true; e.setAttribute("data-in-refuz", ""); }
  });
}
export function refuzSalvare({ camp = null, txt = "", mesaj = null } = {}) {
  const b = _butonScriere;
  if (!b || !b.isConnected || !_butonViu) return;
  let box = b._refuz;
  if (!box || !box.isConnected) {
    box = document.createElement("div");
    box.className = "refuz-salvare";
    box.setAttribute("role", "alert");
    // [17.5-Q7, DS.5] refuzul nu mai începe cu „NU s-a salvat.”: caseta spune direct ce trebuie corectat, câte un rând pe motiv
    box.innerHTML = '<ul class="refuz-salvare-lista"></ul>';
    _puneLangaButon(_randButon(b), box);
    b._refuz = box;
  }
  const lista = box.querySelector(".refuz-salvare-lista");
  const li = document.createElement("li");
  if (!camp && !mesaj) {   // [440] eroare de câmp fără câmp pe ecran: textul ei, fără trimitere
    const t = String(txt || "").trim();
    if (!t || [...lista.children].some((x) => x._text === t)) return;
    li.textContent = t;
    li._text = t;
    lista.appendChild(li);
    _ascundeDuplicatele(box, t);
    aduInVedere(box, true);
    _aduRefuzul(box);
    return;
  }
  const a = document.createElement("button");
  a.type = "button";
  a.className = "btn-link";
  const tinta = camp || mesaj;
  if (camp) {
    if ([...lista.children].some((x) => x._tinta === camp)) return;   // un câmp, o dată
    a.textContent = _etichetaCamp(camp);
    li.append(a, document.createTextNode(" — " + txt));
  } else {
    if ([...lista.children].some((x) => x._tinta === mesaj)) return;
    mesaj.setAttribute("data-refuz-actiune", "");   // [654] refuzul unei acțiuni: pleacă la acțiunea următoare (`refuzuriVechi`)
    // [440] textul refuzului, întreg (cu rândurile lui); trimiterea e textul însuși (clic = zona lui în vedere)
    a.className = "btn-link refuz-salvare-text";
    a.textContent = (mesaj.textContent || "").trim();
    li.append(a);
    // [lotul 13, deficiența 515; comanda 13.1, redat: caseta roșie trimitea la motivul de dedesubt, iar textul lui era tehnic — „O singură
    // propoziție clară în casetă, pe limba contabilului.”] Zona refuzului e chiar lângă buton: caseta spune motivul (nu doar „NU s-a salvat.”, cu motivul
    // dedesubt), iar zona se ascunde cât stă caseta — același text, o singură dată. Zona revine la prima scriere nouă în ea (`arataMesaj`)
    // sau când pleacă caseta (`_scoateCaseta`).
    // [17.5-F8 pct. 8, AC227; DS v2.104] și zona de stare a rezumatului fix (`.rezumat-fix`, sus în fereastră): refuzul stă o singură dată, în caseta de
    // lângă buton, iar rezumatul se ascunde cât stă caseta (revine la caseta închisă sau la primul mesaj nou scris în el)
    if (_langaButon(mesaj, b) || mesaj.closest(".rezumat-fix")) {
      mesaj.hidden = true;
      mesaj.setAttribute("data-in-refuz", "");
      li._zona = mesaj;
      const motiv = document.createElement("span");   // motivul însuși, nu o trimitere spre el
      motiv.className = "refuz-salvare-motiv";
      motiv.textContent = a.textContent;
      a.replaceWith(motiv);
    }
  }
  li._tinta = tinta;
  _ascundeDuplicatele(box, camp ? txt : (mesaj.textContent || ""));
  a.addEventListener("click", () => {
    // un bloc închis care ține câmpul se deschide întâi (detalii pliate)
    for (let d = tinta.closest("details"); d; d = d.parentElement && d.parentElement.closest("details")) d.open = true;
    tinta.scrollIntoView({ block: "center" });
    if (camp) focusFaraSalt(camp);
  });
  lista.appendChild(li);
  aduInVedere(box, true);
  _aduRefuzul(box);
}
// [17.5-Q12, F045] caseta refuzului, după ce cadrul s-a așezat (și după ce bara care o ține a trecut în corp): întreagă în vedere, deasupra barei de jos
function _aduRefuzul(box) {
  const f = () => { if (box.isConnected && box.getClientRects().length && !_inVedere(box)) _aduDeasupraBarei(box); };
  requestAnimationFrame(() => requestAnimationFrame(f));
  setTimeout(f, 700);
}
function _scoateDinRefuz(camp) {
  // după ce zona de refuz a formularului s-a golit (`stergeEroriDupaCorectare`): iese câmpul corectat și orice mesaj rămas gol
  queueMicrotask(() => document.querySelectorAll(".refuz-salvare").forEach((box) => {
    [...box.querySelectorAll(".refuz-salvare-lista > li")].forEach((li) => {
      // [440] eroarea fără câmp pe ecran (`_text`) e verdictul serverului pe formularul de dinainte: pleacă la prima corectare, ca zona
      // de refuz a formularului (`stergeEroriDupaCorectare`)
      if (!li._tinta) { _scoateRand(li); return; }
      if (li._tinta === camp || !li._tinta.isConnected || (!li._tinta.matches("input, select, textarea") && !li._tinta.textContent.trim())) _scoateRand(li);
    });
    if (!box.querySelector(".refuz-salvare-lista > li")) _scoateCaseta(box);
  }));
}

// [deficiența 290, comanda Costin 16.10.2026, verbatim în DECIZII — clasă, toate formularele] „Mesajele de eroare din formulare nu dispar
// după ce utilizatorul corectează câmpul […] Regula se aplică tuturor formularelor.” Un singur loc, pentru toate: când un câmp se schimbă
// (tastare, alegere, fișier atașat), dispare (1) eroarea LUI (`eroareCamp`, cu marcajul roșu) și (2) refuzul de formular din aceeași zonă
// (`arataMesaj(…, "eroare")` în `form` / fereastra de lucru): formularul nu mai e cel refuzat. Ascultarea e în faza de captură, deci
// înaintea handlerului ecranului: o eroare nouă pusă de handler (fișierul prea mare) rămâne. Refuzul de pe un rând (`refuzPeRand`) nu
// ține de formular: rămâne. Gard: e2e `test_def_290_*` + verificator ERORI_DUPA_CORECTARE.
export const ZONE_EROARE_FORMULAR = ".msg-eroare:not([data-camp]):not(.msg-refuz-rand), .mig-eroare, .dlg-eroare, .login-eroare";
// [410, găsit de e2e: primul clic pe „Adaugă” se pierdea] `change` vine și la PĂRĂSIREA câmpului, adică la apăsarea butonului: dacă o
// eroare de deasupra butonului dispare atunci, rândurile urcă între apăsare și eliberare, iar clicul cade pe alt element — butonul „nu
// face nimic”. Cât e apăsat un buton, `change` nu mai șterge nimic: tastarea (`input`) a șters deja, iar handlerul butonului
// revalidează oricum.
let _apasat = false;
document.addEventListener("pointerdown", () => { _apasat = true; }, true);
document.addEventListener("pointerup", () => { _apasat = false; }, true);
document.addEventListener("pointercancel", () => { _apasat = false; }, true);
export function stergeEroriDupaCorectare(ev) {
  const c = ev && ev.target;
  if (!(c instanceof Element) || !c.matches("input, select, textarea")) return;
  if (ev.type === "change" && _apasat && c.matches("input:not([type=checkbox]):not([type=radio]):not([type=file]), textarea")) return;
  if (c.id) {
    const a = _ancoraCamp(c);
    const sp = a.parentElement && a.parentElement.querySelector('.msg-eroare[data-camp="' + c.id + '"]');
    if (sp) sp.remove();
  }
  c.classList.remove("camp-invalid");
  c.removeAttribute("aria-invalid");
  _dezleagaEroarea(c);   // [440]
  _scoateDinRefuz(c);   // [410] câmpul corectat iese din lista „NU s-a salvat”
  const zona = c.closest("form, .fereastra-corp");
  if (!zona) return;
  // numai textul: unele zone poartă clasa din șablon și primesc apoi textul direct (`#bc-msg`, `#d-msg` …) — clasa rămâne a lor. Toate
  // dialectele zonei de eroare a unui formular (`msg-`, `mig-`, `dlg-`, `login-eroare`); `dec-eroare` e rezultatul generării, nu al câmpurilor.
  zona.querySelectorAll(ZONE_EROARE_FORMULAR).forEach((m) => {
    m.textContent = "";
    if (m.classList.contains("login-eroare")) m.hidden = true;   // caseta cu fundal: goală, nu se arată
  });
}
document.addEventListener("input", stergeEroriDupaCorectare, true);
document.addEventListener("change", stergeEroriDupaCorectare, true);

export function curataEroriCamp(root) {
  const r = root || document;
  r.querySelectorAll(".msg-eroare[data-camp]").forEach((e) => e.remove());
  // [fieldmark] scoate marcajul de pe inputurile marcate anterior (altfel raman rosii dupa corectare)
  r.querySelectorAll(".camp-invalid").forEach((e) => { e.classList.remove("camp-invalid"); e.removeAttribute("aria-invalid"); _dezleagaEroarea(e); });
}
// [440] `aria-describedby` al câmpului pierde trimiterea la eroarea scoasă (descrierile proprii ale câmpului rămân)
function _dezleagaEroarea(inp) {
  const d = (inp.getAttribute("aria-describedby") || "").split(/\s+/).filter((x) => x && !x.startsWith("eroare-"));
  if (d.length) inp.setAttribute("aria-describedby", d.join(" ")); else inp.removeAttribute("aria-describedby");
}

// ── [lotul 11, deficiența 440 — clasa, toată aplicația] REFUZUL SERVERULUI: TOATE ERORILE DEODATĂ, FIECARE CU TEXTUL EI ─────────────
// Instanța: ecranele care, la un refuz cu `erori_campuri`, arătau numai `e.mesaj` (o frază) sau numai prima eroare; 25 de ecrane își
// scriseseră fiecare propria buclă. UN drum:
//   - `arataRefuzul(root, e, zona, {campuri})`: fiecare eroare de câmp lângă câmpul ei (`eroareCamp`; `campuri` traduce numele din server
//     în id-ul de pe ecran, ex. {cui: "df-cui"}), iar textul refuzului în zona formularului (`arataMesaj(…, "eroare")`) când are o parte
//     fără câmp sau o eroare de câmp care nu și-a găsit câmpul (DS cap.6 v2.30 pct.6: doar erori de câmp -> doar lângă câmpuri). Toate
//     intră în caseta „NU s-a salvat.” de lângă butonul apăsat, cu textul lor. Întoarce câte s-au pus lângă câmp.
//   - automat, pentru ecranele care n-o cheamă: după `catch`-ul ecranului, orice eroare de câmp a refuzului pornit de un buton al cărei
//     câmp (`#camp`) e în fereastra butonului și nu e marcat se pune lângă el (`_campuriAutomat`) — un ecran care arată numai `e.mesaj`
//     primește și marcajul câmpurilor. Gard: verificator ERORI_TOATE + `core/test_lot11_u0_erori.py` (în browser).
export function arataRefuzul(root, e, zona, opt = {}) {
  const r = root || document;
  const harta = opt.campuri || {};
  let puse = 0;
  const nepuse = [];
  for (const c of (e && e.erori_campuri) || []) {
    const id = harta[c.camp] || c.camp;
    if (eroareCamp(r, id, c.mesaj)) puse++;
    else nepuse.push(c);
  }
  const doarCampuri = !!(e && (e.erori_campuri || []).length) && !nepuse.length;
  if (zona && !doarCampuri) {
    const m = (e && (e.mesaj || e.message)) || "Nu s-a putut salva.";
    const rest = nepuse.filter((c) => c.mesaj && m.indexOf(c.mesaj) < 0).map((c) => c.mesaj);   // textul erorii, fără numele tehnic
    arataMesaj(zona, [m].concat(rest).join("\n"), "eroare");
  }
  return puse;
}
function _campuriAutomat(e, buton) {
  const eris = (e && e.erori_campuri) || [];
  if (!eris.length || !buton || !buton.isConnected) return;
  const scop = buton.closest(".fereastra, form, .acces-modal") || document;
  _butonScriere = buton; _butonScriereT = Date.now(); _aprindeButonul();
  for (const c of eris) {
    const inp = c.camp ? scop.querySelector("#" + CSS.escape(String(c.camp))) : null;
    if (inp) { if (inp.getAttribute("aria-invalid") !== "true") eroareCamp(scop, c.camp, c.mesaj); }
    // fără câmp pe ecran și nescrisă nicăieri de ecran: textul ei intră în caseta „NU s-a salvat.” (nu se pierde)
    else if (c.mesaj && (document.body.innerText || "").indexOf(c.mesaj) < 0) refuzSalvare({ txt: c.mesaj });
  }
  // [lotul 13, deficiența 625; comanda 13.1, verbatim: „Aceeași eroare de trei ori […] Lângă câmp + rezumat, persistente”] un ecran care a
  // scris textul refuzului (`e.mesaj`) în zona formularului, când refuzul e făcut NUMAI din erori de câmp, toate cu câmpul pe ecran: textul
  // stă acum lângă fiecare câmp și în caseta „NU s-a salvat.” — a treia oară, în zonă, nu mai stă (DS cap.6 v2.30 pct.6: „doar erori de
  // câmp → doar A”). Un refuz cu o parte fără câmp rămâne în zonă.
  const campuri = eris.map((c) => _faraSpatii(c.mesaj)).filter(Boolean);
  const randuriMesaj = String((e && e.mesaj) || "").split(/\n+/).map(_faraSpatii).filter(Boolean);
  if (campuri.length && randuriMesaj.length && randuriMesaj.every((l) => campuri.includes(l))
      && eris.every((c) => c.camp && scop.querySelector("#" + CSS.escape(String(c.camp))))) {
    scop.querySelectorAll(ZONE_EROARE_FORMULAR + ", .msg-in-formular").forEach((z) => {
      if (_faraSpatii(z.textContent) !== _faraSpatii(e.mesaj)) return;
      document.querySelectorAll(".refuz-salvare-lista > li").forEach((li) => { if (li._tinta === z) _scoateRand(li); });
      if (z.hasAttribute("data-in-refuz")) { z.hidden = false; z.removeAttribute("data-in-refuz"); }
      z.removeAttribute("data-refuz-actiune");
      z.textContent = "";
    });
  }
}

// ── [FAPT_FISCAL_NECERUT, DS cap.17 v2.78 — comanda Costin 07.10.2026: „Extinde regula la ecranele scrise de mână”] ──────────
// Un fapt fiscal ales dintr-o listă nu vine ales de ecran. Lista pornește cu „— alege —” (selectată, neselectabilă după alegere —
// `disabled hidden`), iar trimiterea fără alegere se refuză LÂNGĂ câmp. Merge și unde "" e o valoare legitimă (marcajul e
// `data-alege`, nu valoarea goală). Clasificarea fiecărui select: `scripts/scan_selecturi_ecrane.py`.
export const ALEGE = '<option value="" data-alege selected disabled hidden>— alege —</option>';

// „— alege —” numai când nu există o valoare salvată (o valoare salvată se ARATĂ, nu se cere din nou)
export function alegeDacaLipseste(salvat) {
  return salvat === undefined || salvat === null || salvat === "" ? ALEGE : "";
}

// [lotul 07.10 B, DS cap.17] Un DA/NU SITUAȚIONAL (spitalizare, funcția de bază, TVA la încasare la furnizor …) nu e o căsuță:
// o căsuță nebifată răspunde „Nu” în locul omului. E un select Da/Nu cu „— alege —” când nu există valoare salvată; `daNu` îl
// citește: true / false / null (neales). `atribute` = restul atributelor (`id="…"`, `aria-label` …); clasa `camp-input` și `aria-label` (din `eticheta`) le pune helperul.
export function selectDaNu(atribute, salvat, eticheta) {
  const v = salvat === true || salvat === 1 || salvat === "true" ? "true" : (salvat === false || salvat === 0 || salvat === "false" ? "false" : "");
  // [lotul 10, C72] clasa apelantului se UNEȘTE cu `camp-input`: un al doilea atribut `class` pe același element e ignorat de browser
  // (Clienți: `class="cl-afiliat"` pierdut -> ascultătorul nelegat -> „Salvează” inactiv pentru totdeauna)
  const m = /\bclass="([^"]*)"/.exec(atribute || "");
  const rest = m ? atribute.replace(m[0], "") : (atribute || "");
  // [lotul 13, 676] două opțiuni: butoane alăturate (`data-butoane`, `alegereButoane`), nu o listă derulantă
  return `<select class="camp-input${m ? " " + m[1] : ""}" aria-label="${esc(eticheta || "Da sau Nu")}" ${rest} data-butoane="">${v ? "" : ALEGE}<option value="true"${v === "true" ? " selected" : ""}>Da</option><option value="false"${v === "false" ? " selected" : ""}>Nu</option></select>`;
}
export function daNu(el) {
  return !el || el.value === "" ? null : el.value === "true";
}

// Fiecare select vizibil din `selectori` rămas pe „— alege —” primește refuzul lângă el; întoarce true dacă lipsește o alegere.
export function cereAlegerile(root, selectori) {
  // [deficiența 410] TOATE alegerile lipsă se marchează (și intră în lista „NU s-a salvat”), nu numai prima
  const r = root || document;
  let lipsa = false;
  for (const s of selectori) {
    const el = r.querySelector(s);
    if (!el || el.offsetParent === null || el.disabled) continue;      // ascuns / inactiv: nu se cere
    const o = el.options[el.selectedIndex];
    if (!o || o.hasAttribute("data-alege")) {
      if (el.id) eroareCamp(r, el.id, "Alege o valoare — aplicația nu alege în locul tău.");
      else { el.classList.add("camp-invalid"); el.setAttribute("aria-invalid", "true"); aduInVedere(el); }
      lipsa = true;
    }
  }
  return lipsa;
}

// [lotul 11, deficiența 440] Câmpurile obligatorii goale ale unui formular, TOATE deodată (DS cap.6 v2.30 pct.4: „fail-fast e INTERZIS pe
// formularele multi-câmp”): `campuri` = [id] sau [{id, mesaj}]; fiecare câmp vizibil și activ rămas gol primește eroarea lui lângă el
// (implicit „Completează «<eticheta>».”) și intră în caseta „NU s-a salvat.”. Întoarce true dacă lipsește ceva — apelantul face
// `if (cereCompletate(...) | cereAlegerile(...)) return;` (operatorul `|`, ca să ruleze amândouă), nu un `return` după primul câmp.
export function cereCompletate(root, campuri) {
  const r = root || document;
  let lipsa = false;
  for (const c of campuri || []) {
    const id = typeof c === "string" ? c : c.id;
    const el = id ? r.querySelector("#" + CSS.escape(id)) : null;
    if (!el || el.offsetParent === null || el.disabled || el.readOnly) continue;
    const gol = el.type === "checkbox" ? !el.checked : !String(el.value || "").trim();
    if (!gol) continue;
    // [655] un număr scris greșit nu e un câmp gol: `.value` e gol, dar omul a scris ceva — i se spune cum se scrie
    if (numarScrisGresit(el)) { eroareCamp(r, id, MESAJ_NUMAR_RO); lipsa = true; continue; }
    eroareCamp(r, id, (typeof c === "object" && c.mesaj) || `Completează „${_etichetaCamp(el)}”.`);
    lipsa = true;
  }
  return lipsa;
}

// ── [lotul 13, deficiența 655 — clasa, toată aplicația; comanda 13.1, grupa 1] NUMERELE SCRISE DE OM, ÎN FORMAT ROMÂNESC ─────────────
// Instanțele (producție, 24–25.10.2026): D207, „1.000” scris la „Bază” a fost înregistrat „bază 1,00 lei”; Casă (F7, dispoziție nouă),
// „1.500” scris la „Suma” a fost citit 1,50 lei („1,50 lei depășesc facturile deschise ale clientului”). Cauza, aceeași peste tot: câmpul
// `<input type="number">` al browserului citește punctul ca zecimală („1.000” = 1) și golește „1.000,50”, iar ecranele citeau `.value`
// cu `parseFloat` / `Number`. UN mecanism, aici, pentru toate ecranele (DS cap.6, „Numerele scrise de om”):
//   - `numarRo(text)` e regula unică (oglinda Python: `core/numere.numar_ro`, aceleași exemple în `core/test_lot13_ds_sume_ro.py`):
//     „1.000” = o mie, „1.500,50”, „1500,5”, „-1.234,56”: punctul urmat de grupuri de câte trei cifre desparte miile, virgula e zecimala;
//     un punct urmat de 1–2 sau de 4+ cifre („1234.56”, „4.9750”, „0.500”) nu poate fi separator de mii, deci e zecimală (copiat din alt
//     program); „1,234.56” (amândouă, punctul ultimul) e scrierea englezească și se citește ca atare; orice altceva („1.23.4”, „12a”,
//     „1,2,3”) e refuzat, cu `MESAJ_NUMAR_RO`;
//   - orice câmp numeric (`input[type=number]`, `input[inputmode=decimal]`), oricând e desenat, devine câmp de text cu tastatura numerică
//     (`inputmode="decimal"`, `data-numar="ro"`): omul scrie ca în contabilitate, iar `.value` întoarce numărul în forma canonică (punct
//     zecimal, fără mii: „1000.5”) — codul ecranelor (`parseFloat(x.value)`, `Number(…)`, trimiterea la server) primește numărul corect;
//     o valoare pusă din cod (`x.value = 4.975`, atributul `value` din șablon, un `bani(…)`) se arată românește („4,975”) și se citește la fel;
//   - un text care nu e număr nu devine un număr ghicit: `.value` e gol, câmpul se marchează la părăsire cu motivul, iar o scriere pornită
//     dintr-o fereastră cu un astfel de câmp se oprește înainte de server, cu câmpul în caseta „NU s-a salvat.” (`_numereGresite`).
// Gard: verificator SUMA_CITITA_BRUT (niciun `parseFloat` / `Number` pe `.value` al unui câmp de text care nu e numeric) + browserul:
// `core/test_lot13_ds_sume_ro.py`; e2e `frontend_test/e2e/e2e_lot13_ds.py::test_def_655_*`.
export const MESAJ_NUMAR_RO = "Scrie numărul ca în contabilitate: 1.234,56 (punct la mii, virgulă la zecimale).";
const _RE_MII = /^[1-9]\d{0,2}(\.\d{3})+(,\d*)?$/;       // 1.000 · 1.234.567,89 · 1.000,
const _RE_VIRGULA = /^(\d+(,\d*)?|,\d+)$/;                // 1500 · 1500,5 · 1500, · ,5
const _RE_ENGLEZ = /^[1-9]\d{0,2}(,\d{3})+\.\d+$/;        // 1,234.56
const _RE_PUNCT_ZECIMAL = /^\d+\.\d+$/;                    // 1234.56 · 4.9750 · 0.500 (după ce nu s-a potrivit cu miile)
export function numarRo(text) {
  let t = String(text == null ? "" : text).replace(/[\s  ]/g, "");
  if (!t) return { gol: true, valoare: null, canonic: "", eroare: null };
  let minus = false;
  if (/^[-+−]/.test(t)) { minus = t[0] !== "+"; t = t.slice(1); }
  let c = null;
  if (_RE_MII.test(t)) c = t.replace(/\./g, "").replace(",", ".");
  else if (_RE_VIRGULA.test(t)) c = t.replace(",", ".");
  else if (_RE_ENGLEZ.test(t)) c = t.replace(/,/g, "");
  else if (_RE_PUNCT_ZECIMAL.test(t)) c = t;
  if (c === null) return { gol: false, valoare: null, canonic: "", eroare: MESAJ_NUMAR_RO };
  if (c.startsWith(".")) c = "0" + c;
  if (c.endsWith(".")) c = c.slice(0, -1);
  const canonic = (minus ? "-" : "") + c;
  return { gol: false, valoare: Number(canonic), canonic, eroare: null };
}
// forma canonică a unei valori puse din COD (un număr JS, o coloană NUMERIC din server „10.000”, un `bani(…)`): punctul singur e zecimala
function _canonicDinCod(v) {
  if (v === null || v === undefined) return "";
  if (typeof v === "number") {
    if (!isFinite(v)) return "";
    const s = String(v);
    return /e/i.test(s) ? v.toFixed(10).replace(/\.?0+$/, "") : s;
  }
  const s = String(v).trim();
  if (/^[-+]?\d+(\.\d+)?$/.test(s)) return s.replace(/^\+/, "");
  const r = numarRo(s);
  return r.eroare ? null : r.canonic;
}
const _afisareRo = (canonic) => String(canonic).replace(".", ",");
// [15.1, 184.2, regula 3a] separatorii unei sume se pun singuri: contabilul tastează cifrele; punctele la mii și virgula apar pe măsură ce scrie
// (1000000 -> 1.000.000), „1000.50” și „1000,5” se înțeleg și se corectează, iar la ieșirea din câmp suma are două zecimale (1.000,50). Nimic nu se
// refuză pentru un separator lipsă sau greșit. Se aplică câmpurilor de sumă (`step="0.01"` sau `data-suma`), nu cantităților.
export function formateazaSumaLive(text) {
  if (/[^\d.,\-\s]/.test(String(text == null ? "" : text))) return String(text);   // litere: textul rămâne cum l-a scris omul, ca „nu e număr” (655) să-l refuze
  let t = String(text == null ? "" : text).replace(/[^\d.,\-]/g, "");
  const minus = t.startsWith("-"); t = t.replace(/-/g, "");
  let zec = null, intreg = t;
  const v = t.lastIndexOf(","), p = t.lastIndexOf(".");
  if (v >= 0) { intreg = t.slice(0, v); zec = t.slice(v + 1); }
  else if (p >= 0) {
    const dupa = t.length - p - 1, inainte = t.indexOf(".");
    // punct zecimal scris de om (1000.5, 12.50, 1000.) sau punct de mii pus de formatare (1.000, 1.0000 pe când se mai scriu cifre)
    if (inainte > 3 || dupa <= 2) { intreg = t.slice(0, p); zec = t.slice(p + 1); }
  }
  intreg = intreg.replace(/[.,]/g, "").replace(/^0+(?=\d)/, "");
  const grupat = intreg.replace(/\B(?=(\d{3})+(?!\d))/g, ".");
  return (minus ? "-" : "") + grupat + (zec !== null ? "," + zec.replace(/[.,]/g, "") : "");
}
export function sumaCuDouaZecimale(text) {
  const f = formateazaSumaLive(text);
  if (!f || f === "-") return f;
  const [i, z = ""] = f.split(",");
  return (i || "0") + "," + (z.length >= 2 ? z : (z + "00").slice(0, 2));
}
const _VALOARE = typeof HTMLInputElement !== "undefined" ? Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value") : null;
const _SELECTOR_NUMERIC = 'input[type="number"], input[inputmode="decimal"]';
let _nrCampNumeric = 0;
// textul scris de om în câmpul numeric (nu valoarea canonică)
export function textCamp(inp) { return inp && inp.__numarRo ? _VALOARE.get.call(inp) : (inp ? inp.value : ""); }
export function numarScrisGresit(inp) { return !!(inp && inp.__numarRo && numarRo(_VALOARE.get.call(inp)).eroare); }
export function campNumericRo(inp) {
  if (!_VALOARE || !inp || inp.__numarRo || inp.tagName !== "INPUT") return;
  // valoarea de până acum vine din cod (șablonul, `x.value = …`): numărul canonic; textul unui câmp deja românesc (o copie) se citește ca text
  const brut = _VALOARE.get.call(inp);
  const eraRo = inp.getAttribute("data-numar") === "ro";
  const canonic = eraRo ? numarRo(brut).canonic : _canonicDinCod(brut);
  inp.__numarRo = true;
  if (inp.getAttribute("step") === "0.01") inp.setAttribute("data-suma", "");   // [15.1, 184.2] câmp de sumă: separatori automați, și la valorile puse din cod
  if (inp.type !== "text") inp.type = "text";
  inp.setAttribute("inputmode", "decimal");
  inp.setAttribute("data-numar", "ro");
  inp.setAttribute("autocomplete", "off");
  Object.defineProperty(inp, "value", {
    configurable: true,
    get() { const r = numarRo(_VALOARE.get.call(this)); return r.eroare ? "" : r.canonic; },
    // [15.1, 3a] o sumă pusă din cod (ciorna refăcută, propunerea aplicației) arată ca una tastată: puncte la mii, două zecimale
    set(v) { const c = _canonicDinCod(v); _VALOARE.set.call(this, c === null ? String(v) : (c !== "" && this.hasAttribute("data-suma") ? sumaCuDouaZecimale(_afisareRo(c)) : _afisareRo(c))); },
  });
  // [17.5-Q8, DS.5 / F023, F043] valoarea venită din șablon (atributul `value`, ex. prețul preluat din articol „100.00”) se arată românește de la
  // desenare („100,00”), ca orice valoare pusă din cod: înainte rămânea cu punct până la prima modificare
  if (!eraRo && canonic) inp.value = canonic;
  if (inp.getAttribute("step") === "0.01" || inp.hasAttribute("data-suma")) {   // [15.1, 184.2] câmp de sumă: separatori automați
    inp.setAttribute("data-suma", "");
    inp.addEventListener("input", () => {
      const brut = _VALOARE.get.call(inp), f = formateazaSumaLive(brut);
      if (f === brut) return;
      const dinSfarsit = brut.length - (inp.selectionStart == null ? brut.length : inp.selectionStart);
      _VALOARE.set.call(inp, f);
      const poz = Math.max(0, f.length - dinSfarsit);
      try { inp.setSelectionRange(poz, poz); } catch { /* tip fără selecție */ }
    });
    inp.addEventListener("change", () => {
      const brut = _VALOARE.get.call(inp);
      if (!brut.trim() || numarRo(brut).eroare) return;
      const f = sumaCuDouaZecimale(brut);
      if (f !== brut) _VALOARE.set.call(inp, f);
    });
  }
  if (canonic !== null && brut !== "") {
    _VALOARE.set.call(inp, _afisareRo(canonic));
    if (inp.hasAttribute("value")) inp.setAttribute("value", _afisareRo(canonic));
  }
}
function _campuriNumericeIn(rad) {
  if (!rad || rad.nodeType !== 1) return;
  if (rad.matches(_SELECTOR_NUMERIC)) campNumericRo(rad);
  rad.querySelectorAll(_SELECTOR_NUMERIC).forEach(campNumericRo);
}
if (typeof MutationObserver !== "undefined" && typeof document !== "undefined") {
  new MutationObserver((lista) => {
    for (const m of lista) for (const n of m.addedNodes) _campuriNumericeIn(n);
  }).observe(document.documentElement, { childList: true, subtree: true });
  _campuriNumericeIn(document.documentElement);
  // la părăsirea câmpului: textul care nu e număr se spune lângă el (nu devine tăcut zero)
  document.addEventListener("change", (ev) => {
    const inp = ev.target;
    if (!(inp instanceof HTMLInputElement) || !inp.__numarRo) return;
    if (!numarRo(_VALOARE.get.call(inp)).eroare) return;
    if (!inp.id) inp.id = "camp-numar-" + (++_nrCampNumeric);
    const marcheaza = () => { if (inp.isConnected && numarScrisGresit(inp)) eroareCamp(inp.closest(".fereastra-corp, form") || document, inp.id, MESAJ_NUMAR_RO); };
    // părăsit apăsând un buton: marcajul vine după clic (un rând apărut între apăsare și eliberare ar muta butonul de sub mouse, ca la 410)
    if (_apasat) document.addEventListener("pointerup", () => setTimeout(marcheaza, 0), { once: true, capture: true });
    else marcheaza();
  });
}
// ── [lotul 13, deficiența 676 — clasa, DS cap.2a „Acțiunile din ferestre”; comanda 13.1, verbatim: „Listele scurte (până la 6 opțiuni) nu
// sunt liste derulante | opțiunile apar ca butoane alăturate, toate vizibile, cea aleasă marcată (ex. Fel decont, Sursa Casa/Banca). Listele
// lungi (firme, conturi, țări, salariați) rămân câmp cu căutare. Nimic nu se deschide singur.”] UN mecanism: lista scurtă rămâne în pagină
// (lista cu atributul `data-butoane` — valoarea, `change`, `cereAlegerile`, `select_option` din teste merg ca înainte), iar omul vede în locul ei
// butoanele alăturate (`.alegere-butoane`, câte unul pe opțiune; cel ales `.buton-activ`, `aria-checked`). „— alege —” nu e buton: la
// deschidere nu e nimic ales. Lista care crește peste 6 opțiuni redevine listă. O valoare pusă din cod (`sel.value = …`) se vede pe buton.
// Clicul pe eticheta lângă butoane nu alege nimic (o etichetă ar apăsa primul buton). Gard: verificator LISTA_SCURTA + browserul
// `core/test_lot13_ds_ferestre.py`.
export const MAX_BUTOANE = 6;
const _VALOARE_SELECT = typeof HTMLSelectElement !== "undefined" ? Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, "value") : null;
const _INDEX_SELECT = typeof HTMLSelectElement !== "undefined" ? Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, "selectedIndex") : null;
// [15.1-E5] „— alege —” (cu `data-alege` sau cu valoare goală) nu e variantă: nu devine buton, iar cu el selectat nu e nimic ales
export const esteAlege = (o) => o.hasAttribute("data-alege") || (o.value === "" && (!o.textContent.trim() || /^[—–-]+\s*alege/i.test(o.textContent.trim())));
const _optiuniReale = (sel) => [...sel.options].filter((o) => !esteAlege(o) && !o.hidden);
/** [15.1-E5, pct.2] Comutatorul XS (28 px, două stări) pentru alegerea cu DOUĂ variante dintr-un rând de tabel: butonul arată varianta aleasă, apăsat o trece pe cealaltă.
 *  Lista rămâne în pagină, nevăzută (aceeași sursă a valorii ca la `alegereButoane`). */
export function alegereComutator(sel) {
  if (!sel || sel.__butoane || sel.multiple || sel.tagName !== "SELECT") return null;
  const reale = _optiuniReale(sel);
  if (reale.length !== 2) return null;
  sel.__butoane = true;
  sel.classList.add("alegere-sursa");
  sel.setAttribute("tabindex", "-1"); sel.setAttribute("aria-hidden", "true");
  const b = document.createElement("button");
  b.type = "button";
  b.className = "alegere-comutator";
  b.setAttribute("role", "switch");
  b.dataset.faraActiune = "alegere în rând; salvarea rândului poartă acțiunea";
  const arata = () => {
    const o = sel.options[sel.selectedIndex];
    b.textContent = (o.dataset.buton || o.textContent).trim();
    b.setAttribute("aria-checked", String(o === reale[1]));
    b.disabled = sel.disabled;
  };
  b.addEventListener("click", () => {
    const acum = sel.options[sel.selectedIndex];
    sel.value = (acum === reale[0] ? reale[1] : reale[0]).value;
    arata();
    sel.dispatchEvent(new Event("input", { bubbles: true }));
    sel.dispatchEvent(new Event("change", { bubbles: true }));
  });
  sel.insertAdjacentElement("beforebegin", b);
  sel.addEventListener("change", arata);
  new MutationObserver(arata).observe(sel, { attributes: true, attributeFilter: ["disabled"] });
  arata();
  return b;
}

/** [15.1-E5, pct.2] Alegerea cu o singură variantă e text, fără control (valoarea rămâne în lista nevăzută). */
export function alegereText(sel) {
  if (!sel || sel.__butoane || sel.multiple || sel.tagName !== "SELECT") return null;
  const reale = _optiuniReale(sel);
  if (reale.length !== 1) return null;
  sel.__butoane = true;
  sel.classList.add("alegere-sursa");
  sel.setAttribute("tabindex", "-1"); sel.setAttribute("aria-hidden", "true");
  if (!sel.value) {
    sel.value = reale[0].value;
    // [17.5-E, 820] ecranul află alegerea ca la omul care alege: `change` (urcă), după ce ecranul și-a legat ascultătorii (task amânat), o singură dată; lista care avea deja valoarea nu trimite nimic
    const pusa = sel.value;
    setTimeout(() => { if (sel.isConnected && sel.value === pusa) sel.dispatchEvent(new Event("change", { bubbles: true })); }, 0);
  }
  const t = document.createElement("span");
  t.className = "alegere-text";
  t.textContent = (reale[0].dataset.buton || reale[0].textContent).trim();
  sel.insertAdjacentElement("beforebegin", t);
  return t;
}

export function alegereButoane(sel) {
  if (!_VALOARE_SELECT || !sel || sel.__butoane || sel.multiple || sel.tagName !== "SELECT") return null;
  sel.__butoane = true;
  const grup = document.createElement("span");
  grup.className = "alegere-butoane";
  grup.setAttribute("role", "radiogroup");
  const l = sel.closest("label");
  const et = (l && l.querySelector(".camp-eticheta")) || null;
  grup.setAttribute("aria-label", ((et && et.textContent) || sel.getAttribute("aria-label") || "Alegere").replace(/[*]/g, "").trim());
  sel.insertAdjacentElement("beforebegin", grup);
  if (l) l.addEventListener("click", (e) => { if (!(e.target instanceof Element) || !e.target.closest("button, select")) e.preventDefault(); });
  const marcheaza = () => {
    const o = sel.options[_INDEX_SELECT.get.call(sel)];
    const v = o && !esteAlege(o) ? _VALOARE_SELECT.get.call(sel) : null;
    grup.querySelectorAll("button").forEach((b) => {
      const ales = v !== null && b.dataset.valoare === v;
      b.classList.toggle("buton-activ", ales);
      b.setAttribute("aria-checked", ales ? "true" : "false");
      b.disabled = sel.disabled || b.__optiune.disabled;
    });
  };
  const deseneaza = () => {
    const reale = _optiuniReale(sel);
    const butoane = reale.length > 0 && reale.length <= (Number(sel.getAttribute("data-butoane")) || MAX_BUTOANE);   // [15.1-E3, F-A.3] `data-butoane="7"`: o listă scurtă de 7 (categoriile fără TVA) rămâne grup de butoane
    sel.classList.toggle("alegere-sursa", butoane);
    if (butoane) { sel.setAttribute("tabindex", "-1"); sel.setAttribute("aria-hidden", "true"); }
    else { sel.removeAttribute("tabindex"); sel.removeAttribute("aria-hidden"); }
    grup.hidden = !butoane || sel.hidden;   // [15.1-E3] grupul urmează lista-sursă: ascunsă (categoria cotei 0% cât cota nu e 0) -> grupul nu se vede
    grup.innerHTML = "";
    if (!butoane) return;
    for (const o of reale) {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "buton-secundar";
      b.setAttribute("role", "radio");
      b.dataset.valoare = o.value;
      b.dataset.faraActiune = "alegere în formular; salvarea formularului poartă acțiunea";
      b.textContent = (o.dataset.buton || o.textContent).trim();   // [15.1] eticheta scurtă a butonului (`data-buton`); textul întreg rămâne în `title`
      if (o.dataset.buton) b.title = o.textContent.trim();
      if (o.dataset.k1) b.dataset.k1 = o.dataset.k1;   // [17.5-K1] reperul opțiunii (oracolul lotului) trece pe butonul care o arată
      b.__optiune = o;
      b.addEventListener("click", () => {
        if (b.disabled || (_VALOARE_SELECT.get.call(sel) === o.value && !esteAlege(sel.options[_INDEX_SELECT.get.call(sel)]))) return;
        _VALOARE_SELECT.set.call(sel, o.value);
        marcheaza();
        sel.dispatchEvent(new Event("input", { bubbles: true }));
        sel.dispatchEvent(new Event("change", { bubbles: true }));
      });
      grup.appendChild(b);
    }
    marcheaza();
  };
  Object.defineProperty(sel, "value", { configurable: true, get() { return _VALOARE_SELECT.get.call(this); },
                                         set(v) { _VALOARE_SELECT.set.call(this, v); marcheaza(); } });
  Object.defineProperty(sel, "selectedIndex", { configurable: true, get() { return _INDEX_SELECT.get.call(this); },
                                                 set(v) { _INDEX_SELECT.set.call(this, v); marcheaza(); } });
  sel.addEventListener("change", marcheaza);
  new MutationObserver(deseneaza).observe(sel, { childList: true, subtree: true, attributes: true, attributeFilter: ["disabled", "hidden"] });
  deseneaza();
  return grup;
}

// ── [lotul 13, deficiența 675 — clasa, DS cap.1 „Comenzile se văd mereu”; comanda 13.1, verbatim: „entitățile de același tip (salariați,
// facturi, note…) au același set de butoane, în aceeași ordine; ce nu se aplică stă inactiv, cu motivul la trecerea cu mouse-ul.”] UN
// mecanism pentru butonul care nu se aplică: `inactiv(buton, motiv)` (sau, în șablon, `${atributeInactiv(motiv)}`) — butonul rămâne în
// rând, arată inactiv (aceeași regulă ca `:disabled`, cap.1), `aria-disabled="true"` (rămâne focusabil: motivul se citește și din
// tastatură), motivul în `title` (trecerea cu mouse-ul) și pentru cititorul de ecran; clicul nu face nimic (oprit aici, în captură, înaintea
// ascultătorului ecranului). `activ(buton)` îl readuce. Gard: verificator BUTON_ASCUNS_IN_LOC_DE_INACTIV + `core/test_lot13_ds_ferestre.py`.
// ── [17.5-Z2, AC784] PREVIZUALIZAREA PORTALULUI E NUMAI CITIRE. Banda spune că orice câmp e dezactivat: câmpurile de scris (text, număr, dată,
// zone de text) devin `readOnly` cu `aria-readonly`, listele, bifele și fișierele `disabled`, cât fereastra e în previzualizare — inclusiv cele
// desenate ulterior (Emite factură); tastatura, lipirea și tragerea nu ajung în ele, deci nu pleacă nicio scriere. Navigarea (butoane, legături)
// și închiderea rămân; câmpurile de căutare ale listelor (`type=search`, `role=searchbox`) rămân de scris (doar filtrează ce se vede).
const _PREVIEW_MOTIV = "Previzualizare: doar vizualizare.";
function _campDeScris(el) {
  if (!(el instanceof Element) || !el.matches("input, textarea, select")) return false;
  if (el.matches('[type=search], [role=searchbox], [type=button], [type=submit], [type=reset], [type=hidden], [type=image]')) return false;
  return true;
}
function _numaiCitire(el) {
  if (!_campDeScris(el)) return;
  if (el.matches("select, [type=checkbox], [type=radio], [type=file], [type=color], [type=range]")) el.disabled = true;
  else el.readOnly = true;
  el.setAttribute("aria-readonly", "true");
  if (!el.title) el.title = _PREVIEW_MOTIV;
}
let _observatorPreview = null;
function _pornestePreview() {
  if (typeof document === "undefined" || _observatorPreview || !sesiune.estePreview()) return;
  const marcheaza = (rad) => { if (rad && rad.nodeType === 1) { _numaiCitire(rad); rad.querySelectorAll("input, textarea, select").forEach(_numaiCitire); } };
  _observatorPreview = new MutationObserver((lista) => { for (const m of lista) for (const n of m.addedNodes) marcheaza(n); });
  _observatorPreview.observe(document.documentElement, { childList: true, subtree: true });
  marcheaza(document.documentElement);
}
if (typeof document !== "undefined") {
  sesiune.laSchimbare(_pornestePreview);
  _pornestePreview();
  for (const ev of ["beforeinput", "paste", "drop", "cut"]) {
    document.addEventListener(ev, (e) => {
      if (!sesiune.estePreview() || !_campDeScris(e.target)) return;
      e.preventDefault();
      e.stopImmediatePropagation();
    }, true);
  }
  document.addEventListener("focusin", (e) => { if (sesiune.estePreview()) { _pornestePreview(); _numaiCitire(e.target); } }, true);
}

export function atributeInactiv(motiv) {
  const m = esc(String(motiv || "").trim());
  return ` aria-disabled="true" data-motiv-inactiv="${m}" title="${m}"`;
}
export function inactiv(buton, motiv) {
  if (!buton) return;
  const m = String(motiv || "").trim();
  buton.setAttribute("aria-disabled", "true");
  buton.setAttribute("data-motiv-inactiv", m);
  buton.title = m;
}
export function activ(buton) {
  if (!buton) return;
  buton.removeAttribute("aria-disabled");
  buton.removeAttribute("data-motiv-inactiv");
  buton.removeAttribute("title");
}
if (typeof document !== "undefined") {
  document.addEventListener("click", (e) => {
    const b = e.target instanceof Element ? e.target.closest('[aria-disabled="true"]') : null;
    if (!b || !b.matches("button, a, [role=button], [role=radio]")) return;
    e.preventDefault();
    e.stopImmediatePropagation();
  }, true);
  if (typeof MutationObserver !== "undefined") {
    const _listeScurte = (rad) => {
      if (!rad || rad.nodeType !== 1) return;
      if (rad.matches("select[data-butoane]")) alegereButoane(rad);
      rad.querySelectorAll("select[data-butoane]").forEach(alegereButoane);
    };
    new MutationObserver((lista) => { for (const m of lista) for (const n of m.addedNodes) _listeScurte(n); })
      .observe(document.documentElement, { childList: true, subtree: true });
    _listeScurte(document.documentElement);
  }
}

// o scriere pornită de un buton: câmpurile numerice scrise greșit din fereastra lui o opresc înainte de server (altfel ar pleca goale)
function _numereGresite(buton) {
  if (!buton || !buton.isConnected) return null;
  const scop = buton.closest(".fereastra, form, .acces-modal") || document;
  const rele = [...scop.querySelectorAll('input[data-numar="ro"]')].filter((i) => !i.disabled && numarScrisGresit(i));
  if (!rele.length) return null;
  _butonScriere = buton; _butonScriereT = Date.now(); _aprindeButonul();
  const erori = rele.map((i) => {
    if (!i.id) i.id = "camp-numar-" + (++_nrCampNumeric);
    eroareCamp(scop, i.id, MESAJ_NUMAR_RO);
    return { camp: i.id, mesaj: MESAJ_NUMAR_RO, eticheta: _etichetaCamp(i) };
  });
  return { cod: 0, mesaj: "Nu s-a trimis nimic. " + erori.map((x) => `„${x.eticheta}”: ${x.mesaj}`).join("\n"), erori_campuri: erori,
           detaliu: null };
}

// ── [lotul 11, deficiența 441, comanda Costin 11.1 pct.17, verbatim: „orice câmp de dată opțional se poate goli.”] ─────────────────
// Câmpul de dată al browserului nu are un „golește” la vedere (în Chromium, ștergerea unei părți lasă „--.10.2026” pe ecran și valoarea
// goală dedesubt). UN mecanism, aici, pentru toate ecranele: orice `input[type=date]` OPȚIONAL primește lângă el butonul „×” („Golește
// data”), la vedere numai cât câmpul are o valoare; clicul golește câmpul și trimite `input` + `change`, ca ecranul să afle (ecranele
// citesc `value || null`, iar serverul scrie NULL — inventarul lotului 11). Tastele Delete / Backspace golesc tot câmpul, nu o parte.
// Opțional = fără `required` / `aria-required`, fără `data-obligatoriu`, nu `readonly` / `disabled`, iar eticheta lui nu poartă
// asteriscul câmpului obligatoriu (`.oblig`, DS cap.6 v2.0). Câmpul și butonul stau într-un `.data-golibila` (un rând, fără înălțime în
// plus). Gard: verificator DATA_GOLIBILA + `core/test_lot11_u0_data.py` (în browser) + e2e `test_def_441_*`.
const _SELECTOR_DATA = 'input[type="date"]:not([required]):not([aria-required="true"]):not([data-obligatoriu]):not([data-fara-golire])';
function _dataObligatorie(inp) {
  const l = inp.closest("label") || (inp.id && document.querySelector('label[for="' + CSS.escape(inp.id) + '"]'));
  return !!(l && (l.querySelector(".oblig") || /\*/.test(l.textContent || "")));
}
export function dataGolibila(inp) {
  if (!inp || inp.__golibila || !inp.parentElement || inp.readOnly || inp.disabled || _dataObligatorie(inp)) return null;
  inp.__golibila = true;
  const cutie = document.createElement("span");
  cutie.className = "data-golibila";
  inp.insertAdjacentElement("beforebegin", cutie);
  cutie.appendChild(inp);
  const b = document.createElement("button");
  b.type = "button";
  b.className = "data-goleste";
  b.setAttribute("aria-label", "Golește data");
  b.title = "Golește data";
  b.dataset.faraActiune = "golește câmpul de dată; salvarea formularului poartă acțiunea";
  b.innerHTML = '<span aria-hidden="true">×</span>';
  cutie.appendChild(b);
  const arata = () => { b.hidden = !inp.value || inp.readOnly || inp.disabled; };
  const goleste = () => {
    inp.value = "";
    inp.dispatchEvent(new Event("input", { bubbles: true }));
    inp.dispatchEvent(new Event("change", { bubbles: true }));
    arata();
  };
  b.addEventListener("click", (e) => { e.preventDefault(); goleste(); focusFaraSalt(inp); });
  inp.addEventListener("keydown", (e) => { if ((e.key === "Delete" || e.key === "Backspace") && inp.value) { e.preventDefault(); goleste(); } });
  inp.addEventListener("input", arata);
  inp.addEventListener("change", arata);
  arata();
  // valoarea pusă din cod (`inp.value = …`, fără eveniment) se vede la următoarea trecere a observatorului
  return b;
}
function _dateGolibileIn(rad) {
  if (!rad || rad.nodeType !== 1) return;
  if (rad.matches(_SELECTOR_DATA)) dataGolibila(rad);
  rad.querySelectorAll(_SELECTOR_DATA).forEach(dataGolibila);
  rad.querySelectorAll(".data-golibila > .data-goleste").forEach((b) => { const i = b.previousElementSibling; if (i) b.hidden = !i.value || i.readOnly || i.disabled; });
}
if (typeof MutationObserver !== "undefined") {
  new MutationObserver((lista) => {
    for (const m of lista) for (const n of m.addedNodes) if (n.nodeType === 1 && !n.classList.contains("data-golibila")) _dateGolibileIn(n);
  }).observe(document.documentElement, { childList: true, subtree: true });
}

// [STANDARD_ATENTIONARE] confirmare in caseta standard, inlocuieste confirm() nativ.
// Foloseste: confirmaCaseta(elementZona, "Mesaj...", () => { actiunea });
// Injecteaza caseta + butoane sub/inaintea zonei date; Renunta o inchide.
// ── [dialog_inchidere 04.10.2026] FERESTRELE INFORMATIVE se închid din X ȘI cu Esc (DS cap.9) ──────────────
// Comanda Costin (testarea ca asistent, pct.4): bun-venitul se închidea doar de la butonul de la capătul listei.
// Clasa: orice fereastră suprapusă din afara navigatorului. UN mecanism, nu câte unul pe ecran:
//   - `antet`: dacă fereastra n-are deja un buton X (`[aria-label="Închide"]`), i se pune unul acolo;
//   - Esc închide NUMAI fereastra de deasupra (o stivă) — un Esc nu închide două straturi deodată;
//   - închiderea trece prin `inchide` al apelantului, deci X / Esc fac EXACT ce face butonul de la capăt
//     (bun-venitul se marchează văzut, anunțul se confirmă), nu o a doua cale care uită pasul.
// Ferestrele de LUCRU (navigator.js) NU trec pe aici: rămân doar cu X — un Esc din reflex nu aruncă un formular
// completat (DECIZII 04.10.2026). Gard: `verificator_conformitate.py` (DIALOG_FARA_INCHIDERE).
const _stivaDialog = [];

// AC375. Căutăm dialogul din față la fiecare Tab. Un formular poate fi
// redesenat sau acoperit de altul între două apăsări ale tastei.
function dialogPentruTab() {
  const vizibil = el => el && !el.closest("[inert], [hidden], .fundal") &&
    el.getClientRects().length && getComputedStyle(el).visibility === "visible";
  const ferestre = document.querySelectorAll(
    '.fereastra-overlay:not(.fundal), .acces-overlay, .lupa-overlay, [aria-modal="true"]');
  const ultimul = Array.from(ferestre).reverse().find(vizibil);
  const info = _stivaDialog.slice().reverse().find(d => vizibil(d.ov));
  if (info && (!ultimul || info.ov.contains(ultimul) || ultimul.contains(info.ov) ||
      (ultimul.compareDocumentPosition(info.ov) & Node.DOCUMENT_POSITION_FOLLOWING))) return info.ov;
  return ultimul;
}

document.addEventListener("keydown", (ev) => {
  if (ev.key !== "Tab" || ev.defaultPrevented || ev.altKey || ev.ctrlKey || ev.metaKey) return;
  const dialog = dialogPentruTab();
  if (!dialog) return;
  const toate = Array.from(dialog.querySelectorAll(
    'a[href], area[href], button, input, select, textarea, summary, [tabindex], [contenteditable="true"], iframe, audio[controls], video[controls]'
  )).filter(el => el.tabIndex >= 0 && !el.matches(":disabled") && !el.closest("[inert], [hidden]") &&
    el.getClientRects().length && getComputedStyle(el).visibility === "visible");
  // Un grup radio are o singură oprire la Tab. Ordinea pozitivilor precedă ordinea DOM.
  const opriri = toate.filter(el => {
    if (el.type !== "radio" || !el.name) return true;
    const grup = toate.filter(x => x.type === "radio" && x.name === el.name && x.form === el.form);
    return el === (grup.find(x => x.checked) || (ev.shiftKey ? grup.at(-1) : grup[0]));
  }).sort((a, b) => (a.tabIndex || Infinity) - (b.tabIndex || Infinity));
  const activ = document.activeElement;
  const margine = ev.shiftKey ? opriri[0] : opriri.at(-1);
  if (activ !== margine && dialog.contains(activ) && opriri.includes(activ)) return;
  ev.preventDefault();
  const tinta = ev.shiftKey ? opriri.at(-1) : opriri[0];
  if (tinta) {
    tinta.focus({ preventScroll: true });
    tinta.scrollIntoView({ block: "nearest", inline: "nearest" });
  } else {
    if (!dialog.hasAttribute("tabindex")) dialog.tabIndex = -1;
    dialog.focus({ preventScroll: true });
  }
});
document.addEventListener("keydown", (e) => {
  if (e.key !== "Escape") return;
  // o fereastră închisă pe altă cale (scoasă din pagină) nu mai are ce închide: se curăță, iar Esc merge la
  // următoarea încă vie — altfel primul Esc după ea ar fi „mâncat”
  while (_stivaDialog.length && (!_stivaDialog[_stivaDialog.length - 1].ov.isConnected || _stivaDialog[_stivaDialog.length - 1].ov.hidden)) _stivaDialog.pop();
  if (!_stivaDialog.length) return;
  e.preventDefault();
  _stivaDialog[_stivaDialog.length - 1].inchide();
});
// [deficiența 159, retestul Costin 09.10.2026 — „după «Salvează» … ecranul tot sare: rândul atins urcă”] `el.focus()` derulează
// elementul în CENTRUL zonei când nu se vede întreg: un formular deschis sub un rând de jos al listei mută lista cu sute de pixeli
// (măsurat: 475 px la „Marchează depusă”). Focusul se mută FĂRĂ derulare, iar zona se mișcă doar cât să se vadă elementul
// (`nearest`: zero dacă se vede deja). Gard `core/test_focus_fara_salt.py`: niciun `.focus(` fără `preventScroll` în static/js.
// Măsurat în proba lui 159: la câmpul de dată (input de tip „date”) Chromium IGNORĂ `preventScroll` (focusul trece în sub-câmpul intern, care
// derulează) — deci derularea strămoșilor se ține minte înainte și se reface după, iar abia apoi `nearest`.
export function focusFaraSalt(el) {
  if (!el) return;
  // [deficiența 325, comanda Costin 8.1 pct.2: „nicio listă […] nu se deschide fără clicul utilizatorului”] o listă nu primește focus din cod
  // (pe unele browsere / pe telefon focusul o deschide): se aduce în vedere, marcată de cine a chemat-o (`eroareCamp`), și o deschide omul
  if (el.tagName === "SELECT") { if (el.scrollIntoView) el.scrollIntoView({ block: "nearest", inline: "nearest" }); return; }
  const pozitii = [];
  for (let p = el.parentElement; p; p = p.parentElement) pozitii.push([p, p.scrollTop, p.scrollLeft]);
  const doc = document.scrollingElement;
  const docPoz = doc ? [doc.scrollTop, doc.scrollLeft] : null;
  el.focus({ preventScroll: true });
  for (const [p, sus, st] of pozitii) { if (p.scrollTop !== sus) p.scrollTop = sus; if (p.scrollLeft !== st) p.scrollLeft = st; }
  if (doc && docPoz && (doc.scrollTop !== docPoz[0] || doc.scrollLeft !== docPoz[1])) { doc.scrollTop = docPoz[0]; doc.scrollLeft = docPoz[1]; }
  if (el.scrollIntoView) el.scrollIntoView({ block: "nearest", inline: "nearest" });
}

export function inchidereDialog(ov, inchide, antet) {
  const scoate = () => { const i = _stivaDialog.indexOf(intrare); if (i >= 0) _stivaDialog.splice(i, 1); };
  // Intrarea iese din stivă abia când fereastra chiar a plecat (scoasă SAU ascunsă): o închidere care eșuează
  // (anunțul care nu s-a putut confirma rămâne deschis, cu motivul) trebuie să poată fi reîncercată tot cu Esc.
  const intrare = { ov, inchide: () => Promise.resolve(inchide()).then(() => { if (!ov.isConnected || ov.hidden) scoate(); }) };
  let x = ov.querySelector('[aria-label="\u00cenchide"]');
  if (!x && antet) {
    x = document.createElement("button");
    x.type = "button";
    x.className = "nav-x dialog-x";
    x.setAttribute("aria-label", "\u00cenchide");
    x.title = "\u00cenchide";
    x.innerHTML = '<span aria-hidden="true">\u2715</span>';
    antet.appendChild(x);
  }
  if (x) x.addEventListener("click", (e) => { e.stopPropagation(); intrare.inchide(); });
  _stivaDialog.push(intrare);
  return intrare.inchide;
}

// [deficiența 331, 18.10.2026] text lung scurtat pentru un rând: tăiat la ultimul cuvânt întreg, cu „…”, fără separatorul rămas la capăt.
// `.slice(0, 90)` tăia în mijlocul cuvântului și lăsa „octombrie - ” lipit de „ · motiv” („octombrie - · …”, la Bancă).
export function textScurt(t, n) {
  let s = String(t == null ? "" : t).replace(/\s+/g, " ").trim();
  if (s.length > n) {
    const taiat = s.slice(0, n);
    const sp = taiat.lastIndexOf(" ");
    s = (sp > n / 2 ? taiat.slice(0, sp) : taiat).replace(/[\s\-–—,;:·/]+$/, "") + "…";
  }
  return s.replace(/[\s\-–—,;:·/]+$/, "");
}

// [deficiența 330, 18.10.2026] `optiuni.textNu`: refuzul își poate spune numele. Confirmarea unei RENUNȚĂRI („Renunță la factură”) lângă
// refuzul implicit „Renunță” punea două „Renunță” alăturate, cu sensuri opuse; garda `core/test_330_confirmari.py` cere `textNu` oricând
// `textOk` începe cu „Renunț”.
// [lotul 12, deficiența 446.1 — comanda Costin 12.2 pct.3: „tabelul se strânge la un rând tăiat, iar întrebarea stă într-o casetă
// roșie”] CLASA: toate apelurile `confirmaCaseta(` din static/js. Întrebarea nu e o eroare: stă într-o casetă NEUTRĂ (`.caseta-intrebare`,
// DS cap.5), nu în roșul refuzului (`.caseta-atentie`); ireversibilitatea o spune textul întrebării. Întrebarea și cele două butoane stau
// într-o singură casetă, pe un rând (se rup pe ecran îngust): pusă în locul butonului principal (previzualizările importurilor,
// `migrare._confirmaInLoculButonului`), bara de jos crește cu câțiva pixeli, nu cu o casetă plus un rând de butoane, deci tabelul de
// deasupra își păstrează locul. Id-urile (`#caseta-atentie-activa`, `#ca-ok`, `#ca-nu`, `.ca-mesaj`) rămân. Gard:
// core/test_lot12_form2_confirmare.py.
export function confirmaCaseta(zona, mesajHtml, laConfirm, optiuni = {}) {
  // [15.1, 446.1] fereastra de confirmare a DS: 480 px, centrată pe fundal întunecat, întrebarea e titlul, „Renunță” M și un singur buton principal M.
  // `zona` rămâne în semnătură (apelanții o dau), dar întrebarea nu mai stă lipită de un buton, ca o casetă în mijlocul paginii.
  const vechi = document.getElementById("caseta-atentie-activa");
  if (vechi) vechi.remove();
  const div = document.createElement("div");
  div.id = "caseta-atentie-activa";
  div.className = "ds-confirmare-fundal";
  div.setAttribute("role", "dialog");
  div.setAttribute("aria-modal", "true");
  div.innerHTML = `
    <div class="ds-confirmare caseta-intrebare"><div class="ca-mesaj ds-confirmare-titlu">${mesajHtml}</div>
      <div class="ca-actiuni">
        <button class="buton-secundar" id="ca-nu">${optiuni.textNu || "Renun\u021b\u0103"}</button>
        <button class="buton-primar" id="ca-ok">${optiuni.textOk || "Confirm"}</button>
      </div>
    </div>`;
  document.body.appendChild(div);
  const inchide = () => { div.remove(); document.removeEventListener("keydown", laTasta, true); };
  const laTasta = (ev) => { if (ev.key === "Escape") { ev.stopPropagation(); div.querySelector("#ca-nu").dispatchEvent(new MouseEvent("click", { bubbles: true })); } };   // ca „Renunță” apăsat: ascultătorii lui (butonul ecranului revine) rulează
  document.addEventListener("keydown", laTasta, true);
  div.querySelector("#ca-nu").addEventListener("click", inchide);
  div.querySelector("#ca-ok").addEventListener("click", () => { inchide(); laConfirm(); });
  aduInVedere(div);   // același mecanism ca restul mesajelor de după un buton
  div.querySelector("#ca-ok").focus({ preventScroll: true });
}

// ── [8c, decizia Costin 10.3: „8c: reparația centrală, cu DS cap. 6 actualizat.”] DUPĂ GENERAREA UNEI NOTE ─────────────────────────
// Raportul Z (comanda 10.2 pct.8c): „După generare, titlul «Notă generată» e roșu, conturile notei nu se văd, iar «Generează notă» rămâne
// activ.” Clasa: orice ecran care GENEREAZĂ o notă dintr-un calcul (Z, amortizare, inventar, descărcarea gestiunii, reevaluare, compensare,
// operațiunile — borderou, TVA la încasare —, salarii). Un singur drum, aici (DS cap.6 v2.98, gard verificator DUPA_GENERARE):
//   - confirmarea are stilul de SUCCES (`.caseta-ok`, verde), niciodată culoarea refuzului de dinainte: zona pierde clasele `msg-*`;
//   - arată CONTURILE și SUMELE notei generate (rând cu rând: „debit = credit · sumă lei”), cu eticheta notei și starea ei;
//   - butonul de generare devine INACTIV, cu motivul lângă el („Nota e generată — o vezi în Registru jurnal.”), până când omul schimbă
//     datele din care s-ar genera altă notă (`reactiveazaLa`: câmpurile formularului) — un al doilea clic ar cere aceeași notă.
export const MOTIV_NOTA_GENERATA = "Nota e generată — o vezi în Registru jurnal.";
/** Butonul unei generări deja făcute: inactiv, cu motivul scris lângă el (și legat prin `aria-describedby`). */
export function butonGenerat(buton, motiv = MOTIV_NOTA_GENERATA) {
  if (!buton) return null;
  buton.disabled = true;
  // un singur motiv lângă buton (DS cap.6 v2.89, „un mesaj, o singură dată”): cel pe care ecranul i l-a dat deja (`aria-describedby`)
  // primește textul nou — și și-l recapătă pe cel vechi la reactivare —; altfel se scrie unul, imediat după buton
  const dat = buton.getAttribute("aria-describedby");
  let m = dat ? document.getElementById(dat) : null;
  if (m && !m.hasAttribute("data-motiv-generat")) {
    if (m.dataset.textVechi === undefined) m.dataset.textVechi = m.textContent;
  } else if (!m) {
    m = document.createElement("span");
    m.id = (buton.id || "gen") + "-motiv-generat";
    m.className = "tip-micut motiv-generat";
    m.setAttribute("data-motiv-generat", "");
    buton.insertAdjacentElement("afterend", m);
  }
  m.textContent = motiv;
  buton.setAttribute("aria-describedby", m.id);
  return m;
}
/** [17.5-F15, A1 / A3] Controlul din corp (nu principalul din bară, al cărui motiv îl scrie cadrul): cu motiv, e inactiv și motivul stă scris imediat după el,
 *  lizibil fără hover și legat prin `aria-describedby` (DS v2.128 (2)); fără motiv, redevine activ și motivul dispare. Un singur motiv pe control. */
export function motivLangaControl(control, motiv) {
  if (!control) return;
  const id = (control.id || "control") + "-motiv";
  const text = String(motiv || "").trim();
  let m = document.getElementById(id);
  const legate = (control.getAttribute("aria-describedby") || "").split(/\s+/).filter((x) => x && x !== id);
  if (!text) {
    control.disabled = false;
    if (m) m.remove();
    if (legate.length) control.setAttribute("aria-describedby", legate.join(" ")); else control.removeAttribute("aria-describedby");
    return;
  }
  control.disabled = true;
  if (!m) {
    m = document.createElement("span");
    m.id = id;
    m.className = "tip-micut motiv-control";
    control.insertAdjacentElement("afterend", m);
  }
  m.textContent = text;
  control.setAttribute("aria-describedby", legate.concat(id).join(" "));
}
/** Butonul redevine activ (datele s-au schimbat): motivul scris de `butonGenerat` dispare, cel al ecranului revine. */
export function butonDeGenerat(buton) {
  if (!buton) return;
  buton.disabled = false;
  const dat = buton.getAttribute("aria-describedby");
  const m = dat ? document.getElementById(dat) : null;
  if (!m) return;
  if (m.hasAttribute("data-motiv-generat")) { m.remove(); buton.removeAttribute("aria-describedby"); }
  else if (m.dataset.textVechi !== undefined) { m.textContent = m.dataset.textVechi; delete m.dataset.textVechi; }
}
/** Rândurile unei note: [{debit, credit, suma}] -> HTML „debit = credit · 1.234,56 lei”, un rând pe linie. */
export function liniiNotaHtml(linii) {
  // [17.5-F8 pct. 12 a, AC221] suma negativă a rândului (nota storno) cu minusul tipografic, prin formatul comun cu semn (`baniSemn`)
  return (linii || []).map((l) => `${esc(l.debit)} = ${esc(l.credit)} · ${baniSemn(l.suma)} lei`).join("<br>");
}
/**
 * Confirmarea unei note generate. `zona` primește caseta (conținutul ei se înlocuiește); `buton` = butonul de generare (sau null, când
 * ecranul se redesenează fără el). opt: {titlu, eticheta, linii | note: [{eticheta, linii}], detalii: [text], pas: HTML deja escapat,
 * motiv, reactiveazaLa: [elemente], reactiveazaLaScriere: (căile scrise) => bool, idLinii: id-ul rândurilor primei note}. Întoarce caseta.
 */
export function dupaGenerare(zona, buton, opt = {}) {
  if (!zona) return null;
  if (zona.querySelector("input, select, textarea")) {   // ca `arataMesaj` (DS cap.6 v2.82): confirmarea nu șterge câmpurile formularului
    let z = zona.querySelector(":scope > .msg-in-formular");
    if (!z) { z = document.createElement("div"); z.className = "msg-in-formular"; zona.appendChild(z); }
    zona = z;
  }
  zona.className = zona.className.replace(/\bmsg-(eroare|avert|info|ok)\b/g, "").trim();   // nu moștenește culoarea refuzului
  const note = opt.note || [{ eticheta: opt.eticheta || "", linii: opt.linii || [] }];
  const titlu = opt.titlu || (note.length > 1 ? _cate(note.length, "notă generată", "note generate") : "Notă generată");
  zona.innerHTML = `<div class="caseta-ok" role="status" data-dupa-generare>
      <div class="cok-titlu">${esc(titlu)}</div>
      ${note.map((n, i) => `<div class="cok-nota">${n.eticheta ? `<div class="cok-eticheta">${esc(n.eticheta)}</div>` : ""}<div class="cok-linii"${
        i === 0 && opt.idLinii ? ` id="${esc(opt.idLinii)}"` : ""}>${liniiNotaHtml(n.linii)}</div></div>`).join("")}
      ${(opt.detalii || []).filter(Boolean).map((d) => `<div class="cok-detaliu">${esc(d)}</div>`).join("")}
      ${opt.pas ? `<div class="cok-detaliu">${opt.pas}</div>` : ""}
    </div>`;
  const caseta = zona.firstElementChild;
  if (buton) {
    // [17.5-Z2, AC417.1] o operație fără notă (`note: []`, de exemplu comodatul pe 8038, în afara bilanțului) nu trimite în Registrul jurnal:
    // motivul butonului spune efectul real, cu titlul confirmării
    const faraNota = Array.isArray(opt.note) && !opt.note.length && !opt.note.necitite;
    butonGenerat(buton, opt.motiv || (faraNota ? `${titlu}: operația e înregistrată, fără notă contabilă.` : MOTIV_NOTA_GENERATA));
    for (const el of opt.reactiveazaLa || []) {
      if (el) el.addEventListener("input", () => butonDeGenerat(buton), { once: true });
    }
    // datele din care se generează se schimbă în ALT ecran (registrul mijloacelor fixe pentru amortizare): `reactiveazaLaScriere(cai)`
    // primește căile scrise (semnalul `iconta:schimbare`, 422) și spune dacă generarea are din nou obiect
    if (typeof opt.reactiveazaLaScriere === "function") {
      const asculta = (ev) => {
        if (!buton.isConnected) { window.removeEventListener("iconta:schimbare", asculta); return; }
        if (opt.reactiveazaLaScriere((ev.detail && ev.detail.cai) || [])) {
          butonDeGenerat(buton);
          window.removeEventListener("iconta:schimbare", asculta);
        }
      };
      window.addEventListener("iconta:schimbare", asculta);
    }
  }
  aduInVedere(caseta);
  return caseta;
}
/** [8c] Conturile notelor generate, citite din Registrul jurnal (ruta de citire a lunii), pentru generările al căror răspuns dă numai
 * id-urile notelor (descărcarea gestiunii, inventarul). [{eticheta, linii}]; o citire eșuată dă [] (confirmarea rămâne, fără rânduri). */
export async function noteGenerate(tenantId, ids, dataNotei) {
  const vrute = new Set((ids || []).map(Number));
  // [17.5-Z2, AC417.1] notele scrise dar necitite rămân note (`necitite`): `dupaGenerare` deosebește lista goală a unei operații fără notă de
  // citirea eșuată a unor note care există
  const necitite = () => Object.assign([], { necitite: true });
  if (!vrute.size) return [];
  if (!dataNotei) return necitite();
  const [an, luna] = String(dataNotei).slice(0, 7).split("-").map(Number);
  try {
    const j = await api.get(`/tenants/${tenantId}/jurnal?an=${an}&luna=${luna}`);
    const dupaId = new Map((j.note || []).filter((n) => vrute.has(Number(n.id))).map((n) => [Number(n.id), n]));
    const citite = [...vrute].filter((i) => dupaId.has(i)).map((i) => dupaId.get(i))   // în ordinea id-urilor primite (eticheta i ↔ nota i)
      .map((n) => ({ eticheta: [n.numar, n.descriere].filter(Boolean).join(" · "), linii: n.linii || [] }));
    return citite.length ? citite : necitite();
  } catch { return necitite(); }
}


// [lupa] vizualizare poza cu zoom (rotita / dublu-click) si tragere — element comun  // generalizare_zi_v1
export function deschideLupa(u, rotInit) {  // bon_flux_e9_v1
  const ov = document.createElement("div");
  ov.className = "lupa-overlay";
  const img = document.createElement("img");
  img.src = u; img.className = "lupa-mare"; img.draggable = false;
  let scara = 1, tx = 0, ty = 0, drag = null;
  let rot = Number(rotInit) || 0;  // bon_flux_e9b_v1
  const aplica = () => { img.style.transform = `translate(${tx}px,${ty}px) scale(${scara}) rotate(${rot}deg)`; };
  aplica();
  ov.addEventListener("wheel", (e) => {
    e.preventDefault();
    if (e.shiftKey) {
      rot = (rot + (e.deltaY < 0 ? -2 : 2) + 360) % 360;
    } else {
      scara = Math.min(8, Math.max(1, scara * (e.deltaY < 0 ? 1.25 : 0.8)));
      if (scara === 1) { tx = 0; ty = 0; }
    }
    aplica();
  }, { passive: false });
  ov.addEventListener("contextmenu", (e) => { e.preventDefault(); rot = (rot + 90) % 360; aplica(); });
  img.addEventListener("dblclick", () => { scara = scara > 1 ? 1 : 3; if (scara === 1) { tx = 0; ty = 0; } aplica(); });
  img.addEventListener("mousedown", (e) => { e.preventDefault(); drag = { x: e.clientX - tx, y: e.clientY - ty }; });
  const misca = (e) => { if (drag) { tx = e.clientX - drag.x; ty = e.clientY - drag.y; aplica(); } };
  const lasa = () => { drag = null; };
  window.addEventListener("mousemove", misca);
  window.addEventListener("mouseup", lasa);
  img.addEventListener("click", (e) => e.stopPropagation());
  const inchide = () => {  // bon_flux_e9c_v1
    window.removeEventListener("mousemove", misca);
    window.removeEventListener("mouseup", lasa);
    ov.remove();
  };
  const bX = document.createElement("button");
  bX.className = "lupa-x"; bX.setAttribute("aria-label", "\u00cenchide"); bX.textContent = "\u2715";
  ov.appendChild(bX);
  // [dialog_inchidere 04.10.2026] X + Esc prin mecanismul unic (era un `keydown` propriu, al doilea mecanism)
  const inchideD = inchidereDialog(ov, inchide);
  ov.addEventListener("click", inchideD);
  ov.appendChild(img);
  document.body.appendChild(ov);
}

// bon_flux_e9_v1

// bon_flux_e9b_v1

// bon_flux_e9c_v1

/* bani_v1 — formator monetar canonic (Design System v1.1): 1.234,56 */
/* [17.5-F12, AC241] O SINGURĂ REGULĂ PENTRU MINUSUL AFIȘAT: orice sumă, cantitate sau procent negativ afișat ca valoare se citește cu exact un U+2212
   în poziția semnului. `bani` formatează moneda pentru afișare (cu minusul tipografic), iar `baniSemn` îi păstrează rezultatul (același, pentru toți
   apelanții); `baniCamp` e reprezentarea TEHNICĂ a unei sume pusă dintr-un ecran într-un câmp editabil (forma de până la 17.5-F12, cratima lui
   `toLocaleString`): câmpul păstrează textul, valoarea canonică și validarea de dinainte. Se schimbă numai caracterul semnului: precizia, gruparea,
   zero, -0 (ca `baniSemn` până acum), valorile nefinite și șirurile primite rămân. */
export function baniCamp(v) {
  const n = Number(v);
  if (v === null || v === undefined || v === "" || !isFinite(n)) return v ?? "";
  return n.toLocaleString("ro-RO", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}
export function bani(v) {
  return _cuMinus(baniCamp(v));
}
// semnul de la începutul unui număr formatat de `toLocaleString` (cratima) devine minusul tipografic; un text fără semn rămâne neatins
function _cuMinus(t) {
  return typeof t === "string" ? t.replace(/^-/, "\u2212") : t;
}
/* [17.5-Q12, F015, decizia lui Costin] MINUSUL AFIȘAT: o singură reprezentare a semnului „minus” în textul pe care îl citește contabilul, semnul
   tipografic U+2212 („−6.000,00”), nu cratima pe care o pune `toLocaleString` („-6.000,00”). `baniSemn` = `bani` cu minusul real (zero și valorile
   pozitive rămân ca la `bani`); `minusReal` aduce la aceeași formă o sumă negativă dintr-un text gata scris (refuzul serverului: „casa ar ajunge
   la -96.951,54 lei”): numai cratima lipită de cifre, la început de text sau după spațiu / paranteză / ghilimea (nu datele „2026-11-26”, nu „1 - 2”). */
export const MINUS = "\u2212";
export function baniSemn(v) {
  return bani(v);   // [17.5-F12, AC241] același rezultat ca `bani` (care poartă acum minusul tipografic); numele rămâne pentru apelanții lui
}
export function minusReal(text) {
  return String(text == null ? "" : text).replace(/(^|[\s(«„"])-(?=\d)/g, "$1" + MINUS);
}
/* baniRotund — cifre de ansamblu rotunjite la leu (cockpit cabinet, cifrele firmei client). 1.234 (fara zecimale) */
export function baniRotund(v) {
  const n = Number(v);
  if (v === null || v === undefined || v === "" || !isFinite(n)) return v ?? "";
  return _cuMinus(n.toLocaleString("ro-RO", { maximumFractionDigits: 0 }));   // [17.5-F12, AC241] minusul tipografic
}

/* CULORI_CARD — paleta canonica de carduri de meniu (Design System cap.12). 7 culori-concept.
   Fiecare card foloseste o cheie de aici, NU hex ad-hoc. bg = fundal pastel, fg = titlu/icon saturat. */
export const CULORI_CARD = {
  albastru:  { bg: "#e9f0fe", fg: "#1d4ed8" },
  verde:     { bg: "#e6f6ec", fg: "#117f39" },  /* a11y: 4.55:1 (era #16a34a=2.94) */
  teal:      { bg: "#dff4f2", fg: "#097a76" },  /* a11y: 4.53:1 (era #0a807b=4.18) */
  violet:    { bg: "#efebfe", fg: "#6d28d9" },
  piersica:  { bg: "#faece7", fg: "#993c1d" },
  chihlimbar:{ bg: "#fbeedd", fg: "#92500a" },
  ardezie:   { bg: "#eaeef6", fg: "#45597f" },
};

/* ICOANE — dictionar canonic unic de iconite SVG (path-uri interne, viewBox 24x24, stroke). Design System cap.13.
   O iconita sugestiva per concept. NU se duplica dictionarul in ecrane; toate importa de aici. */
export const ICOANE = {
  building: '<path d="M3 21h18"/><path d="M5 21V5a2 2 0 0 1 2-2h6a2 2 0 0 1 2 2v16"/><path d="M19 21V11a2 2 0 0 0-2-2h-2"/><path d="M9 7h2M9 11h2M9 15h2"/>',
  shield: '<path d="M12 3l8 3v5c0 5-3.5 8-8 10-4.5-2-8-5-8-10V6l8-3z"/><path d="M9 12l2 2 4-4"/>',
  calendar: '<rect x="4" y="5" width="16" height="16" rx="2"/><path d="M4 9h16M8 3v4M16 3v4"/>',
  clipboard: '<rect x="8" y="3" width="8" height="4" rx="1"/><path d="M8 5H6a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7a2 2 0 0 0-2-2h-2"/><path d="M9 14l2 2 4-4"/>',
  users: '<circle cx="9" cy="8" r="3"/><path d="M3 20c0-3 3-5 6-5s6 2 6 5"/><path d="M16 6a3 3 0 0 1 0 6M21 20c0-2-1-3.5-3-4.5"/>',
  mail: '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 7l9 6 9-6"/>',
  gift: '<rect x="3" y="11" width="18" height="10" rx="1"/><path d="M3 11V9a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v2M12 7v14"/>',
  brief: '<path d="M4 5h16M4 10h16M4 15h10M4 20h6"/><circle cx="18" cy="18" r="3"/><path d="M18 16.5v1.5l1 1"/>',
  trend: '<path d="M3 17l6-6 4 4 8-8"/><path d="M17 7h4v4"/>',
  gauge: '<path d="M12 13a4 4 0 0 1 4-4"/><path d="M3 18a9 9 0 0 1 18 0"/><path d="M12 13l4-2"/>',
  settings: '<circle cx="12" cy="12" r="3"/><path d="M12 3v2M12 19v2M5 12H3M21 12h-2M6 6l1.5 1.5M18 18l-1.5-1.5M6 18l1.5-1.5M18 6l-1.5 1.5"/>',
  facturi: '<rect x="5" y="3" width="14" height="18" rx="2"/><path d="M9 7h6M9 11h6M9 15h4"/>',
  declaratii: '<path d="M14 3v5h5"/><path d="M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M8 13h8M8 17h5"/>',
  documente: '<path d="M14 3v5h5"/><path d="M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>',
  solicitari: '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>',
  povestea: '<path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/>',
  recomanda: '<path d="M12 2l2.4 7.4H22l-6 4.6 2.3 7.4L12 17l-6.3 4.4L8 14 2 9.4h7.6z"/>',
  anunturi: '<path d="M3 11v2a1 1 0 0 0 1 1h2l5 4V6L6 10H4a1 1 0 0 0-1 1z"/><path d="M15 9a3 3 0 0 1 0 6M18 6a7 7 0 0 1 0 12"/>',
  server: '<rect x="3" y="4" width="18" height="7" rx="2"/><rect x="3" y="13" width="18" height="7" rx="2"/><path d="M7 7.5v.01M7 16.5v.01"/>',
  suport: '<circle cx="12" cy="12" r="9"/><path d="M9.5 9a2.5 2.5 0 0 1 4.5 1.5c0 1.5-2 2-2 3M12 17v.01"/>',
  consolidare: '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
  activitate: '<path d="M3 12h4l2 6 4-14 2 8h6"/>',
};


// [esc_canonic_v1] Escapare HTML unica pentru date user randate in innerHTML (NC-27).
// dataRo — SINGURA functie de formatare data in aplicatie (Design System cap.4).
// Accepta: string ISO (yyyy-mm-dd), obiect Date, sau null/gol -> "".
// stil "scurt" (implicit): zz.ll.aaaa (numeric, aliniabil in tabele).
// stil "lung": "11 iulie 2026" (pentru titluri). "luna_an": "iulie 2026" (perioade lunare, fara zi).
// "zi_luna_text": "11 iul". "zi_luna": "11.07". "cu_ora": "11.07.2026 14:30".
const _LUNI_RO = ["ianuarie","februarie","martie","aprilie","mai","iunie","iulie","august","septembrie","octombrie","noiembrie","decembrie"];
const _LUNI_SCURT = ["ian","feb","mar","apr","mai","iun","iul","aug","sep","oct","noi","dec"];
export function dataRo(d, stil) {
  if (!d) return "";
  let dt;
  if (d instanceof Date) dt = d;
  else {
    const full = String(d);
    const mDoar = full.slice(0, 10).match(/^(\d{4})-(\d{2})-(\d{2})$/);
    // daca string-ul are si ora (ISO cu T sau spatiu), pastreaza timestamp-ul intreg
    if (mDoar && full.length > 10) { dt = new Date(full); if (isNaN(dt)) dt = new Date(+mDoar[1], +mDoar[2] - 1, +mDoar[3]); }
    else if (mDoar) dt = new Date(+mDoar[1], +mDoar[2] - 1, +mDoar[3]);
    else { dt = new Date(full); if (isNaN(dt)) return String(d); }
  }
  if (isNaN(dt)) return String(d);
  const zz = String(dt.getDate()).padStart(2, "0");
  const ll = String(dt.getMonth() + 1).padStart(2, "0");
  const aa = dt.getFullYear();
  if (stil === "lung") return `${dt.getDate()} ${_LUNI_RO[dt.getMonth()]} ${aa}`;
  if (stil === "cu_ora") {
    const hh = String(dt.getHours()).padStart(2, "0");
    const mi = String(dt.getMinutes()).padStart(2, "0");
    return `${zz}.${ll}.${aa} ${hh}:${mi}`;
  }
  if (stil === "zi_luna_text") return `${dt.getDate()} ${_LUNI_SCURT[dt.getMonth()]}`;
  if (stil === "luna_an") return `${_LUNI_RO[dt.getMonth()]} ${aa}`;   // "iulie 2026" — titluri/texte narative
  if (stil === "luna_an_numeric") return `${String(dt.getMonth() + 1).padStart(2, "0")}/${aa}`;  // "07/2026" — antete de ecran (DS v2.21)
  if (stil === "zi_luna") return `${zz}.${ll}`;
  return `${zz}.${ll}.${aa}`;
}

// dataIso — SINGURA producere a unei date calendaristice ISO (aaaa-ll-zz) în interfață: valoarea unui câmp de dată, „azi”, un
// termen calculat. În ora LOCALĂ: `toISOString()` convertește în UTC, deci între 00:00 și 03:00 „azi” devenea ieri, iar o dată
// construită la miezul nopții local (`new Date(an, luna, 1)`) ieșea cu o zi mai devreme (DS cap.4 v2.68, gard DATA_UTC).
// Fără argument: azi.
export function dataIso(d) {
  const x = d instanceof Date ? d : new Date();
  return `${x.getFullYear()}-${String(x.getMonth() + 1).padStart(2, "0")}-${String(x.getDate()).padStart(2, "0")}`;
}

// numarCuSerie — seria și numărul unui document AFIȘATE SEPARAT: „F6 nr. 1” (oglinda `pdf_util.serie_nr`). Numărul unei facturi emise
// conține deja seria („F1A3” în seria „F1A”): se taie, o singură dată; compus „serie + număr” ieșea „FCTFCT12”.
// [lotul 11, deficiența 443, comanda Costin 11.1 pct.19: „seria și numărul se afișează separat peste tot (F6 nr. 1, nu F61)”] forma
// veche lipea seria de număr („F6” + „1” = „F61”). Fără serie, numărul rămâne cum e. Singurul loc din ecrane care pune seria lângă număr
// (gard verificator SERIE_LIPITA: niciun `${…serie}${…numar}` / `serie + numar` în static/js).
const _SEPARATORI_SERIE = /[\s\-/._]+$/;
export function numarCuSerie(serie, numar) {
  let nr = numar == null ? "" : String(numar).trim();
  const s0 = serie == null ? "" : String(serie).trim();
  if (!s0 || s0 === "-") return nr;
  if (nr.toUpperCase().startsWith(s0.toUpperCase())) {
    const rest = nr.slice(s0.length).replace(/^[\s\-/._]+/, "");
    if (rest) nr = rest;
  }
  const s = s0.replace(_SEPARATORI_SERIE, "") || s0;
  return nr ? `${s} nr. ${nr}` : s;
}

// cantitate(v, um) — SINGURUL formator de cantitate (stoc, mișcare, linie): „2 buc”, „1,5 kg”, fără zecimalele de prisos ale
// coloanei NUMERIC(12,3) („stoc 110.000”, „x2.000”). pretUnitar(v) — prețul/costul unitar (CMP, preț de intrare): 2–4 zecimale
// („CMP 50.0000” -> „50,00”). Comanda Costin 05.10.2026 pct.9; gard CANTITATE_BRUTA (DS cap.4 v2.69).
// [17.5-F8 pct. 12 c, AC233] SCADENȚA RELATIVĂ, o singură funcție pentru locurile care o afișează: `zile` = data scadenței − ziua aplicației
// (serverul o calculează, `core/scadentar.py`). 0 → „scade azi”, 1 → „scade mâine”, −1 → „a fost scadentă ieri”, mai multe → „scade în 5 zile” /
// „12 zile de întârziere”; fără scadență (null) → „fără scadență în sistem”. Nu mai apare „scade în 0 zile”.
export function scadentaRelativa(zile) {
  if (zile === null || zile === undefined || zile === "" || !Number.isFinite(Number(zile))) return "fără scadență în sistem";
  const z = Math.trunc(Number(zile));
  if (z === 0) return "scade azi";
  if (z === 1) return "scade mâine";
  if (z === -1) return "a fost scadentă ieri";
  return z > 0 ? `scade în ${_cate(z, "zi", "zile")}` : _cate(-z, "zi de întârziere", "zile de întârziere");
}
export function stocLaAlegere(a) {
  if (a.stoc_validat == null) return "stoc cu ciornele " + cantitate(a.stoc, a.um);
  const alteMiscari = Number(a.stoc) !== Number(a.stoc_validat);
  return "stoc validat " + cantitate(a.stoc_validat, a.um)
    + (alteMiscari ? " · cu ciornele " + cantitate(a.stoc, a.um) : "");
}

export function cantitate(v, um) {
  const n = Number(v);
  if (v === null || v === undefined || v === "" || !isFinite(n)) return v ?? "";
  const opt = { maximumFractionDigits: 3 };
  return um ? `${_cuMinus(n.toLocaleString("ro-RO", opt))} ${um}` : _cuMinus(n.toLocaleString("ro-RO", opt));   // [17.5-F12, AC241] minusul tipografic
}
export function pretUnitar(v) {
  const n = Number(v);
  if (v === null || v === undefined || v === "" || !isFinite(n)) return v ?? "";
  return _cuMinus(n.toLocaleString("ro-RO", { minimumFractionDigits: 2, maximumFractionDigits: 4 }));   // [17.5-F12, AC241] minusul tipografic
}

// cursValutar(v) — SINGURUL formator al cursului valutar: cum îl dă BNR, pe unitate (valoarea / multiplicatorul), 4–6 zecimale —
// „5,2409”, HUF „0,014719”, IDR „0,000256”. C88 (lotul 11): cu 4 zecimale fixe, HUF 0,014719 se afișa 0,0147.
export function cursValutar(v) {
  const n = Number(v);
  if (v === null || v === undefined || v === "" || !isFinite(n)) return "\u2014";
  return n.toLocaleString("ro-RO", { minimumFractionDigits: 4, maximumFractionDigits: 6 });
}

// pct(v) — singurul formator de procent: numar intreg + "%" (12%), o zecimala cand exista (12,5%)
export function pct(v) {
  const n = Number(v) || 0;
  const t = Number.isInteger(n) ? String(n) : n.toFixed(1).replace(".", ",");
  return _cuMinus(t) + "%";   // [17.5-F12, AC241] minusul tipografic
}

export function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  }[c]));
}

// cate(n, "notă", "note") — numeralul acordat („1 notă”, „20 de note”); dupaNumar — fără număr. Definite în plural.js (fără
// dependențe, rulat de test cu node)
export { cate, dupaNumar } from "./plural.js?v=6353d42450";


// ============================================================
// [ajutor_contextual] Semnul "?" pe ecrane -> textul de FOLOSIRE (coloana `ajutor` din registru).
// semnAjutor(fid) da HTML-ul butonului; se pune DOAR unde exista ceva de spus dincolo de eticheta
// (reguli fiscale, preconditii, consecinte). Handler global delegat: fetch /ajutor/{fid} -> modal DS.
// ============================================================
export function semnAjutor(fid) {
  return `<button type="button" class="ajutor-btn" data-ajutor="${esc(fid)}" title="Ce face și cum se folosește" aria-label="Ajutor">?</button>`;
}

// [17.5-F5, AC202] Un titlu (sau o zonă fără titlu propriu) cu mai multe funcționalități are UN singur semn: `data-ajutor` cu ID-urile în
// ordinea operațiilor contabilului („F012,F011,F073”), title = aria-label = „Ajutor: <numele ecranului sau al zonei>”. Clicul deschide o
// singură fereastră de ajutor cu câte o secțiune pe ID (titlul = numele funcționalității, corpul = coloana ajutor a registrului, pe ID).
// Un singur ID = semnul obișnuit (`semnAjutor`), neschimbat.
export function semnAjutorGrup(ids, zona) {
  const lista = [].concat(ids).map((x) => String(x).trim()).filter(Boolean);
  if (lista.length < 2) return semnAjutor(lista[0] || "");
  const et = "Ajutor: " + zona;
  return `<button type="button" class="ajutor-btn" data-ajutor="${esc(lista.join(","))}" title="${esc(et)}" aria-label="${esc(et)}">?</button>`;
}

function _liniiAjutor(text) {
  return (text || "").split("\n").map((l) => {
    l = l.replace(/\s+$/, "");
    if (l.startsWith("## ")) return `<h4 class="aj-sec">${esc(l.slice(3))}</h4>`;
    if (!l.trim()) return "";
    return `<p class="aj-p">${esc(l)}</p>`;
  }).join("");
}

function _randeazaAjutor(a) {
  const corp = _liniiAjutor(a.ajutor);
  return `<div class="aj-continut" data-fara-piesa>${corp || '<p class="aj-p">Fără text de ajutor.</p>'}</div>`;
}

// [17.5-F5, AC202] fereastra unui semn de grup: o secțiune pe ID, în ordinea din `data-ajutor`; un răspuns eșuat rămâne secțiune
// marcată incompletă (`data-ajutor-incomplet`), nu text de înlocuire tăcut
function _randeazaAjutorGrup(sectiuni) {
  return `<div class="aj-continut" data-fara-piesa>${sectiuni.map(({ fid, a }) => `<section class="aj-sectiune" data-ajutor-sectiune="${esc(fid)}"${a ? "" : " data-ajutor-incomplet"}>
    <h3 class="aj-sectiune-titlu" data-ajutor-sectiune-titlu>${esc(a ? a.titlu || fid : fid)}</h3>
    ${a ? _liniiAjutor(a.ajutor) : '<p class="aj-p">Textul de ajutor al acestei funcționalități nu s-a putut încărca.</p>'}</section>`).join("")}</div>`;
}

// [ajutor_prelogin_v1] Pe ecranele pre-autentificare (landing/login/inregistrare) shell-ul
// autentificat (_navGlobal) NU e montat. Semnul "?" nu trebuie sa taca acolo -> overlay autonom,
// construit din clasele DS existente (.acces-overlay/.acces-modal/.acces-x), fara stiluri inline.
function _ajutorOverlayLiber(titlu, corpHTML) {
  const o = document.createElement("div");
  o.className = "acces-overlay ajutor-overlay-liber";
  o.setAttribute("role", "dialog");
  o.setAttribute("aria-modal", "true");
  o.innerHTML = `
    <div class="acces-modal">
      <button type="button" class="acces-x" aria-label="Închide">✕</button>
      <h3 class="aj-titlu">${esc(titlu)}</h3>
      ${corpHTML}
    </div>`;
  document.body.appendChild(o);
  // [dialog_inchidere 04.10.2026] X + Esc prin mecanismul unic (era un `keydown` propriu)
  const inchide = inchidereDialog(o, () => o.remove());
  o.addEventListener("click", (ev) => { if (ev.target === o) inchide(); });
}

// [17.5-F5, AC202 / D6] fereastra de ajutor e INFORMATIVĂ (nu de lucru): Esc o închide, prin mecanismul unic al ferestrelor informative
// (`_stivaDialog`), și revine în fereastra din care s-a deschis; intrarea e legată de corpul ajutorului (ieșit din pagină = nimic de închis)
function _escAjutor(corp) {
  _stivaDialog.push({ ov: corp, inchide: () => { if (corp.isConnected && window._navGlobal) window._navGlobal.inapoi(); } });
}

document.addEventListener("click", async (e) => {
  const b = e.target && e.target.closest && e.target.closest("[data-ajutor]");
  if (!b) return;
  e.preventDefault(); e.stopPropagation();
  const fid = b.dataset.ajutor;
  if (fid.includes(",")) {   // [17.5-F5, AC202] semnul de grup: o singură fereastră, o secțiune pe ID
    const ids = fid.split(",").map((x) => x.trim()).filter(Boolean);
    const sectiuni = await Promise.all(ids.map(async (id) => {
      try { return { fid: id, a: await api.get(`/ajutor/${id}`) }; } catch { return { fid: id, a: null }; }
    }));
    const titluG = "Ajutor · " + String(b.getAttribute("aria-label") || "").replace(/^Ajutor:\s*/, "");
    if (window._navGlobal) { window._navGlobal.deschide(titluG, (c) => { c.innerHTML = _randeazaAjutorGrup(sectiuni); _escAjutor(c); }, { intoarcere: true, sageataSimpla: true }); return; }
    _ajutorOverlayLiber(titluG, _randeazaAjutorGrup(sectiuni));   // pre-login: aceeași fereastră, fără shell
    return;
  }
  let a;
  try { a = await api.get(`/ajutor/${fid}`); }
  catch { a = { titlu: "Ajutor", ajutor: "Nu există încă text de ajutor pentru această funcționalitate." }; }
  const titlu = "Ajutor · " + (a.titlu || "");
  if (window._navGlobal) { window._navGlobal.deschide(titlu, (c) => { c.innerHTML = _randeazaAjutor(a); _escAjutor(c); }, { intoarcere: true, sageataSimpla: true }); return; }   // [17.5-F5] „✕” și Esc revin în fereastra de dedesubt
  _ajutorOverlayLiber(titlu, _randeazaAjutor(a));  // pre-login: shell-ul autentificat lipseste
});
