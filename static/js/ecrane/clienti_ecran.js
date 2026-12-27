// [lotul 10, deficiența 428, decizia Costin 20.10.2026 „Bifă pe client”] Clienții firmei, cu bifa „Persoană afiliată (Cod fiscal art.7
// pct.26)”: „factura către el ia regulile generale (4427) chiar dacă firma e în sistem” — CF art.282 alin.(6) lit.d): sistemul TVA la încasare
// nu se aplică „livrărilor de bunuri/prestărilor de servicii pentru care beneficiarul este o persoană afiliată furnizorului/prestatorului
// potrivit art. 7 pct. 26”. Bifa se îngheață pe factură la emitere (`facturi.beneficiar_afiliat`); o bifă schimbată nu mută facturile vechi.
// [lotul 11, decizia Costin 10.3 pct.4, verbatim în DECIZII „Comanda 10.3”] „Localitatea și județul la PF și la firmele neînregistrate se
// completează în fișa partenerului; refuzul declarației trimite direct acolo.” Același ecran pentru Furnizori (`ecranFurnizori`): fișa are
// numele, localitatea și județul (D406 / D394 le citesc din fișă când factura nu le are); refuzul D406 / D394 deschide ecranul cu câmpul lipsă
// adus în vedere (`opt.camp` = „partener:<cheie>:<camp>”, cheia din `clienti_api.cheie_partener`).
// [lotul 11, deficiența 444, comanda Costin 11.1 pct.20] „când numele de la ANAF diferă de fișa partenerului, se spune și se propune
// actualizarea.” — „Verifică la ANAF” pe rândul cu CUI: diferența o spune serverul (`clienti_api.nume_diferit`, prin `verifica-cui?nume=`),
// butonul o aplică.
// Lista: fișele + partenerii facturilor fără fișă (salvarea le creează fișa).
// DS: fereastra cu tabel (cap.9 v2.96) — rezumatul și zona de mesaj a acțiunilor de pe rânduri lipite sus (`.rezumat-fix`), acțiunea pe rând
// stă în celula ei; cifrele în `.fd-td-num`; rândul adus în vedere de un refuz poartă `.val-evidentiat` (aceeași evidențiere ca nota adusă
// în vedere din „De validat”).
// [lotul 12, deficiența 461, comanda Costin 12.1 pct.8: „461 lista de parteneri” cerută] PARTENERII FIRMEI (`ecranParteneriFirmei`): clienții
// și furnizorii, din fișe și din toate documentele (facturi emise / primite, casă, bancă, note, soldurile de preluare — `clienti_api.
// parteneri_firmei`), cu căutare după nume sau cod fiscal; fișa partenerului (`ecranFisaPartener`): datele (verificarea la ANAF, ruta
// existentă `verifica-cui`, cu propunerea numelui de la ANAF — 444), documentele lui și soldul din contabilitate, cu aceeași regulă ca balanța
// (`clienti_api.sold_partener`: soldul de preluare + notele validate; ciornele separat). Nimic nu se recalculează în ecran.
import { meniuActiuni, tiparesteTabel, urmaresteCompletarea } from "../ds_piese.js?v=4a0c9a5450";
import { api, semnAjutor, arataMesaj, esc, selectDaNu, daNu, eroareCamp, curataEroriCamp, focusFaraSalt, bani, dataRo, cate, confirmaCaseta, cereAlegerile, atributeInactiv, inactiv, activ, numarCuSerie } from "../api.js?v=4380f82fc7";
import { legaDateAnaf } from "./date_anaf.js?v=503d474ed1";   // [lotul 13, 640] datele aduse de la ANAF țin de CUI-ul lor
import { optiuniTara, taraDinCui, nepotrivireTara, motivCodRomanesc } from "./tari_partener.js?v=e18eadcd15";   // [17.5-F155, AC326] aceeași listă și același motiv ca la emitere

const FEL = {
  clienti: {
    titlu: "Clienți", pre: "cl", cheieLista: "clienti", eticheta: "Client", deFacturi: "emise",
    // căile API scrise întregi (garda rutelor fără apelant le caută literal)
    url: (tid) => `/tenants/${tid}/clienti`, urlUna: (tid, id) => `/tenants/${tid}/clienti/${id}`,
    act: "PUT /tenants/{tenant_id}/clienti/{client_id}", actNou: "POST /tenants/{tenant_id}/clienti", actSterge: "DELETE /tenants/{tenant_id}/clienti/{client_id}",
    pereche: "furnizor", nou: "+ Client nou", ajutorNou: "F263",   // [17.5-Z1, AC814] fișa clientului și persoana afiliată
    intro: `Fișele clienților: numele, localitatea și județul — D406 și D394 le iau de aici când factura nu le are (persoanele fizice și
      firmele fără cod de TVA). Bifează clienții care sunt persoane afiliate firmei (Cod fiscal art.7 pct.26): pentru ei, chiar dacă firma
      aplică TVA la încasare, factura ia regulile generale — TVA-ul e exigibil la emitere, pe 4427 (Cod fiscal art.282 alin.(6) lit.d). Bifa
      se aplică facturilor emise de acum înainte; cele emise rămân cum au fost emise.`,
    gol: "Niciun client încă: clienții apar aici din facturile emise.",
  },
  furnizori: {
    titlu: "Furnizori", pre: "fz", cheieLista: "furnizori", eticheta: "Furnizor", deFacturi: "primite",
    url: (tid) => `/tenants/${tid}/furnizori`, urlUna: (tid, id) => `/tenants/${tid}/furnizori/${id}`,
    act: "PUT /tenants/{tenant_id}/furnizori/{furnizor_id}", actNou: "POST /tenants/{tenant_id}/furnizori", actSterge: "DELETE /tenants/{tenant_id}/furnizori/{furnizor_id}",
    pereche: "client", nou: "+ Furnizor nou", ajutorNou: "F018",   // [17.5-Z1, AC786] partenerii firmei, clienți și furnizori
    intro: `Fișele furnizorilor: numele, localitatea și județul — D406 și D394 le iau de aici când factura sau borderoul de achiziție nu le
      are (persoanele fizice și firmele fără cod de TVA).`,
    gol: "Niciun furnizor încă: furnizorii apar aici din facturile primite și din borderourile de achiziție.",
  },
};

export async function ecranClienti(corp, nav, t, opt = {}) {
  return ecranParteneri(corp, nav, t, "clienti", opt);
}

export async function ecranFurnizori(corp, nav, t, opt = {}) {
  return ecranParteneri(corp, nav, t, "furnizori", opt);
}

// [17.5-Q3, 855] butoanele din meniul „Acțiuni” al fișei: cel care nu se aplică rămâne inactiv (`aria-disabled`, motivul în `title`) și are motivul scris
// sub el, în meniu (`tip-desc`, legat prin `aria-describedby`), ca să se citească fără hover sau focus; cel activ își păstrează acțiunea.
function actiuniFisa(P, F, x) {
  const k = esc(x.cheie);
  const cuMotiv = (id, buton, motiv) => motiv
    ? buton.replace("<button ", `<button aria-describedby="${id}-motiv" `).replace(">", atributeInactiv(motiv) + ">") + `<div class="tip-desc ${P}-motiv-inactiv" id="${id}-motiv">${esc(motiv)}</div>`
    : buton;
  const motivAnaf = x.cui ? null : "Partenerul n-are cod fiscal: ANAF n-are ce verifica.";
  const motivSterge = !x.id ? "Partenerul n-are fișă: datele lui vin din facturi, nu e nimic de șters."
    : (x.facturi ? `Are ${cate(x.facturi, "factură", "facturi")}: fișa ține localitatea și județul din D394 / D406, deci nu se șterge.` : null);
  return [
    cuMotiv(`${P}-anaf-${k}`, `<button type="button" class="buton-secundar ${P}-anaf fisa-anaf" id="${P}-anaf-${k}" data-cheie="${k}" data-actiune="GET /tenants/{tenant_id}/verifica-cui/{cui}">Verifică la ANAF</button>`, motivAnaf),
    cuMotiv(`${P}-sterge-${k}`, `<button type="button" class="buton-secundar ${P}-sterge" id="${P}-sterge-${k}" data-cheie="${k}" data-actiune="${F.actSterge}">Șterge</button>`, motivSterge),
  ];
}

async function ecranParteneri(corp, nav, t, fel, opt) {
  const F = FEL[fel];
  const P = F.pre;
  const actiune = (x) => (x.id ? F.act : F.actNou);
  let mesajDupa = null;
  let campTinta = opt.camp || null;
  const deseneaza = async () => {
    corp.innerHTML = `<p class="ecran-nota">Se încarcă…</p>`;
    let r;
    try {
      r = await api.get(F.url(t.id));
    } catch (e) {
      corp.innerHTML = `<h2 class="pf-titlu">${F.titlu}</h2><div id="${P}-mesaj"></div>`;
      arataMesaj(corp.querySelector(`#${P}-mesaj`), `${F.titlu} nu s-au putut citi` + (e && e.mesaj ? ": " + e.mesaj : "") + ".", "eroare");
      return;
    }
    const judete = r.judete || [];
    const randuri = [
      // [lotul 13, 632 a] fișa păstrează numărul facturilor (era gol după salvare); [640] localitatea / județul goale vin din fișa pereche
      // (același CUI, celălalt rol), ca propunere de salvat — nu se completează de două ori
      ...(r[F.cheieLista] || []).map((c) => ({ cheie: "c" + c.id, id: c.id, nume: c.nume, cui: c.cui, oras: c.oras || c.oras_pereche || "",
        judet: c.judet || c.judet_pereche || "", afiliat: !!c.afiliat, facturi: c.facturi ?? 0, partener: c.cheie, tara: c.tara || null,
        dinPereche: (!c.oras && !!c.oras_pereche) || (!c.judet && !!c.judet_pereche), orasScris: c.oras || "", judetScris: c.judet || "" })),
      ...(r.parteneri_fara_fisa || []).map((p, i) => ({ cheie: p.cui ? "p" + p.cui : "n" + i, id: null, nume: p.nume, cui: p.cui,
        adresa: p.adresa || "", oras: p.oras || "", judet: p.judet || "", afiliat: false, facturi: p.facturi, partener: p.cheie, tara: p.tara || null })),
    ];
    // [17.5-F155, AC326] țara pe rând: cea declarată în fișă; nedeclarată (fișele vechi, ca după migrare) = opțiunea goală, care spune țara
    // codului fiscal (`taraDinCui`) fără s-o scrie în fișă; numai o alegere schimbată se trimite (goală = nedeclarată)
    randuri.forEach((x) => { x.taraAfisata = x.tara || ""; x.taraCod = taraDinCui(x.cui); });
    // [lotul 13, 632 b] partenerul din alt stat (codul începe cu prefixul altei țări) n-are județ românesc: nu i se cere
    const strain = (x) => x.tara ? x.tara !== "RO" : /^[A-Z]{2}/.test(String(x.cui || "").toUpperCase()) && !/^RO/.test(String(x.cui || "").toUpperCase());
    const optJud = (sel) => `<option value="">— alege —</option>` + judete.map(([c, n]) =>
      `<option value="${esc(c)}"${c === sel ? " selected" : ""}>${esc(n)}</option>`).join("");
    const rand = (x) => `<tr data-cheie="${esc(x.cheie)}" data-partener="${esc(x.partener || "")}" data-cauta="${esc(cautare(x))}">
        <td><input class="camp-input" id="${P}-nume-${esc(x.cheie)}" value="${esc(x.nume || "")}" aria-label="Numele partenerului">
          ${x.id ? "" : `<div class="tip-desc">fără fișă — din facturile ${F.deFacturi}</div>${x.adresa ? `<div class="tip-desc">${esc(x.adresa)}</div>` : ""}`}
          ${x.dinPereche ? `<div class="tip-desc ${P}-din-pereche">localitatea din fișa de ${F.pereche} (același partener) — „Salvează” o trece și aici</div>` : ""}
          ${!x.cui && !x.oras ? `<div class="tip-desc ${P}-pf-fara-localitate" style="color:var(--rosu)">persoană fizică fără localitate: D394 o cere — completeaz-o</div>` : ""}</td>
        <td>${esc(x.cui || "—")}</td>
        <td><input class="camp-input" id="${P}-oras-${esc(x.cheie)}" value="${esc(x.oras)}" aria-label="Localitatea: ${esc(x.nume || x.cui || "")}"></td>
        <td>${strain(x) ? `<span class="tip-desc" id="${P}-judet-${esc(x.cheie)}" data-strain="1">— (partener din alt stat)</span>`
          : `<select class="camp-input" id="${P}-judet-${esc(x.cheie)}" aria-label="Județul: ${esc(x.nume || x.cui || "")}">${optJud(x.judet)}</select>`}</td>
        <td class="fd-td-num">${x.facturi === null ? "" : x.facturi}</td>
        ${fel === "clienti" ? `<td><select class="camp-input cl-tara" id="cl-tara-${esc(x.cheie)}" data-cheie="${esc(x.cheie)}"
            aria-label="Țara: ${esc(x.nume || x.cui || "")}" aria-describedby="cl-tara-avert-${esc(x.cheie)}"><option value="">— după codul fiscal${x.taraCod ? ` (${esc(x.taraCod)})` : ""} —</option>${optiuniTara().replace(" selected", "")}</select>
          <div class="tip-desc em-cui-rau pe-randuri cl-tara-avert" id="cl-tara-avert-${esc(x.cheie)}" hidden></div></td>` : ""}
        ${fel === "clienti" ? `<td>${selectDaNu(`class="cl-afiliat" id="cl-afiliat-${esc(x.cheie)}" data-cheie="${esc(x.cheie)}"`, x.afiliat,
          `Persoană afiliată (Cod fiscal art.7 pct.26): ${x.nume || x.cui || ""}`)}</td>` : ""}
        <td><button class="buton-secundar ${P}-salveaza"
            id="${P}-salveaza-${esc(x.cheie)}" data-cheie="${esc(x.cheie)}" aria-describedby="${P}-salveaza-${esc(x.cheie)}-motiv" data-actiune="${actiune(x)}">Salvează</button>
          <div class="tip-desc ${P}-motiv-inactiv" id="${P}-salveaza-${esc(x.cheie)}-motiv" hidden></div>
          <!-- [lotul 13, 675 — DS cap.1 v2.104] fiecare rând are aceleași acțiuni, în aceeași ordine; cea care nu se aplică stă inactivă, cu
               motivul. Trei butoane pe rând -> „Salvează” (al formularului rândului) rămâne la vedere, celelalte în meniul „Acțiuni” (DS cap.9 v2.83) -->
          ${meniuActiuni([...actiuniFisa(P, F, x)], { clasa: `${P}-actiuni` })}
          <div id="${P}-anaf-stare-${esc(x.cheie)}"></div></td>
      </tr>`;
    // [lotul 13, 640] căutarea după nume sau cod fiscal (fără diacritice)
    const norm = (v) => String(v || "").normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
    const cautare = (x) => norm([x.nume, x.cui, x.oras].join(" "));
    corp.innerHTML = `
      <div class="rezumat-fix" id="${P}-rezumat">
        <h2 class="pf-titlu">${F.titlu} ${semnAjutor("F263")}</h2>
        <p class="pf-intro">${F.intro}</p>
        <p><button type="button" class="buton-primar" id="${P}-nou" data-actiune="${F.actNou}">${F.nou}</button>
          ${randuri.length ? `<input id="${P}-cauta" class="camp-input" style="max-width:360px;margin-left:8px" placeholder="Caută după nume, cod fiscal sau localitate"
            aria-label="Caută partenerul" autocomplete="off">` : ""}</p>
        <div id="${P}-mesaj"></div>
      </div>
      ${randuri.length ? `<table class="fd-tabel" id="${P}-tabel"><thead><tr><th>${F.eticheta}</th><th>CUI</th><th>Localitatea</th><th>Județul</th>
        <th class="fd-td-num">Facturi ${F.deFacturi}</th>${fel === "clienti" ? "<th>Țara</th><th>Persoană afiliată (Cod fiscal art.7 pct.26)</th>" : ""}
        <th>Acțiune</th></tr></thead><tbody>${randuri.map(rand).join("")}</tbody></table>`
        : `<div class="stare-goala" id="${P}-gol">${F.gol}</div>`}`;
    const zonaM = corp.querySelector(`#${P}-mesaj`);
    if (mesajDupa) {
      arataMesaj(zonaM, mesajDupa, "ok");
      // deschis dintr-un refuz (declarația): drumul înapoi, la ecranul de plecare, cu datele lui intacte (ca Date firmă, `inapoiLa`)
      if (opt.inapoiLa && nav && nav.inapoi) {
        const bi = document.createElement("button");
        bi.type = "button"; bi.className = "buton-primar"; bi.id = `${P}-inapoi-la`; bi.style.marginLeft = "10px";
        bi.textContent = "← Înapoi la " + opt.inapoiLa;
        bi.addEventListener("click", () => nav.inapoi());
        zonaM.appendChild(bi);
      }
    }
    const dupaCheie = Object.fromEntries(randuri.map((x) => [x.cheie, x]));
    const el = (camp, x) => corp.querySelector(`#${P}-${camp}-${CSS.escape(x.cheie)}`);
    // ce s-a schimbat pe rând, față de ce e înregistrat (numai acelea se trimit)
    const schimbari = (x) => {
      const ch = {};
      const nume = el("nume", x).value.trim(), oras = el("oras", x).value.trim();
      const judet = el("judet", x).dataset.strain ? (x.judetScris ?? x.judet) : el("judet", x).value;
      if (nume !== (x.nume || "")) ch.nume = nume;
      // [lotul 13, 640] localitatea / județul propuse din fișa pereche se scriu și pe fișa asta (comparația e cu ce e scris pe ea)
      if (oras !== ((x.dinPereche ? x.orasScris : x.oras) || "")) ch.oras = oras;
      if (judet !== ((x.dinPereche ? x.judetScris : x.judet) || "")) ch.judet = judet;
      if (fel === "clienti") {
        const af = daNu(corp.querySelector(`#cl-afiliat-${CSS.escape(x.cheie)}`));
        if (af !== null && af !== !!x.afiliat) ch.afiliat = af;
        const tara = el("tara", x).value;
        if (tara !== x.taraAfisata) ch.tara = tara;
      }
      return ch;
    };
    // rândul fără fișă se salvează (fișa nouă) și cu localitatea / județul propuse de pe factură, neschimbate
    // [17.5-Q10, F018] „Salvează” inactiv are motivul scris sub el și legat de buton (aria-describedby), ca orice acțiune inactivă (DS cap.1)
    const MOTIV_NIMIC = fel === "clienti" ? "Nimic de salvat: schimbă numele, localitatea, județul sau țara pe rând."
      : "Nimic de salvat: schimbă numele, localitatea sau județul pe rând.";
    const actualizeazaButon = (x) => {
      const b = el("salveaza", x), m = corp.querySelector(`#${CSS.escape(b.id)}-motiv`);
      const nimic = !Object.keys(schimbari(x)).length && !(x.id === null && (x.oras || x.judet));
      if (nimic) inactiv(b, MOTIV_NIMIC); else activ(b);
      if (m) { m.textContent = nimic ? MOTIV_NIMIC : ""; m.hidden = !nimic; }
    };
    // [17.5-F155, AC326] țara aleasă față de codul fiscal: motivul apare chiar la alegere (același text ca la emitere, `nepotrivireTara`);
    // „Salvează” rămâne acțiunea, iar serverul refuză identitatea contradictorie (`clienti_api.nepotrivire_identitate`), lângă țară
    const arataTara = (x) => {
      const av = el("tara-avert", x);
      if (!av) return;
      const tara = el("tara", x).value, motiv = tara ? nepotrivireTara(x.cui, tara) : null;
      av.textContent = motiv || ""; av.hidden = !motiv;
    };
    randuri.forEach((x) => {
      if (fel === "clienti") {
        el("tara", x).value = x.taraAfisata;
        el("tara", x).addEventListener("change", () => { arataTara(x); actualizeazaButon(x); });
      }
      ["nume", "oras", "judet"].forEach((c) => el(c, x).addEventListener(c === "judet" ? "change" : "input", () => actualizeazaButon(x)));
      actualizeazaButon(x);
      // DS §2. Citire până la selecție. Rămâne un singur set de câmpuri, inclusiv pentru refuzuri.
      const salveazaRand = el("salveaza", x);
      const tr = salveazaRand.closest("tr");
      const modifica = document.createElement("button");
      modifica.type = "button";
      modifica.className = "buton-secundar";
      modifica.dataset.editeazaRand = P;
      modifica.dataset.faraActiune = "arată câmpurile acestui partener";
      modifica.textContent = "Modifică";
      salveazaRand.before(modifica);
      const editoare = [];
      for (const camp of tr.querySelectorAll("input,select")) {
        const valoare = document.createElement("span");
        valoare.textContent = camp.tagName === "SELECT" ? camp.selectedOptions[0]?.textContent || "—" : camp.value || "—";
        const zona = document.createElement("span");
        zona.hidden = true;
        zona.dataset.formularDs = "";
        camp.before(valoare, zona);
        zona.append(camp);
        editoare.push([zona, valoare]);
      }
      salveazaRand.hidden = true;
      modifica.addEventListener("click", () => {
        for (const [zona, valoare] of editoare) { zona.hidden = false; valoare.hidden = true; }
        salveazaRand.hidden = false;
        modifica.hidden = true;
        focusFaraSalt(el("nume", x));
      });
    });
    const cautaEl = corp.querySelector(`#${P}-cauta`);
    if (cautaEl) cautaEl.addEventListener("input", () => {
      const q = norm(cautaEl.value.trim());
      corp.querySelectorAll(`#${P}-tabel tbody tr`).forEach((tr) => { tr.hidden = !!q && !tr.dataset.cauta.includes(q); });
    });
    // [lotul 13, 640] fișa nouă, într-o fereastră nouă (DS 673), cu CUI-ul verificat la ANAF (aceeași rută ca factura și NIR-ul)
    corp.querySelector(`#${P}-nou`).addEventListener("click", () => nav.deschide(F.nou.replace("+ ", ""), (c2) => fisaNoua(c2, nav, t, fel, judete, async (msg) => {
      mesajDupa = msg; nav.inapoi(); await deseneaza();
    })));
    corp.querySelectorAll(`.${P}-sterge`).forEach((b) => b.addEventListener("click", () => {
      const x = dupaCheie[b.dataset.cheie];
      confirmaCaseta(zonaM, `Ștergi fișa ${esc(x.nume || x.cui || "")}? Partenerul nu are documente; fișa (cu localitatea și județul) dispare din listă.`, async () => {
        try {
          await api.del(F.urlUna(t.id, x.id));
          mesajDupa = `Fișa ${x.nume || x.cui} a fost ștearsă.`;
          await deseneaza();
        } catch (e) { arataMesaj(zonaM, (e && e.mesaj) || "Fișa nu s-a șters.", "eroare"); }
      }, { textOk: "Șterge fișa" });
    }));
    corp.querySelectorAll(".cl-afiliat").forEach((cb) => cb.addEventListener("change", () => actualizeazaButon(dupaCheie[cb.dataset.cheie])));
    const salveaza = async (x, ch) => {
      curataEroriCamp(corp.querySelector(`tr[data-cheie="${CSS.escape(x.cheie)}"]`));
      try {
        if (x.id) await api.put(F.urlUna(t.id, x.id), ch);
        else await api.post(F.url(t.id), { nume: (ch.nume ?? x.nume) || x.cui, cui: x.cui,
          adresa: x.adresa || null, oras: ch.oras ?? (x.oras || null), judet: ch.judet ?? (x.judet || null), ...(fel === "clienti" ? { afiliat: !!ch.afiliat, tara: (ch.tara ?? x.tara) || null } : {}) });
        const ce = [];
        if ("afiliat" in ch) ce.push(ch.afiliat ? "bifat ca persoană afiliată — facturile emise de acum înainte către el iau regulile "
          + "generale (TVA exigibil la emitere)" : "nu mai e persoană afiliată — facturile de acum înainte urmează regimul firmei");
        if ("nume" in ch) ce.push(`numele din fișă e acum „${ch.nume}”`);
        if ("oras" in ch || "judet" in ch || !x.id) ce.push("localitatea și județul sunt în fișă — D406 și D394 le iau de aici");
        if ("tara" in ch) ce.push(ch.tara ? `țara din fișă e acum ${ch.tara}` : "țara nu mai e declarată în fișă: urmează codul fiscal");
        mesajDupa = `${(ch.nume ?? x.nume) || x.cui}: ${ce.join("; ")}.`;
        campTinta = null;
        await deseneaza();
      } catch (e) {
        // [440] fiecare refuz cu textul lui, lângă câmp și în casetă
        const ec = (e && e.erori_campuri) || [];
        ec.forEach((c) => eroareCamp(corp, `${P}-${c.camp}-${x.cheie}`, c.mesaj));
        arataMesaj(zonaM, `${x.nume || x.cui}: fișa NU s-a salvat — ` + (ec.length ? ec.map((c) => c.mesaj).join(" ") : ((e && e.mesaj) || "eroare.")), "eroare");
      }
    };
    corp.querySelectorAll(`.${P}-salveaza`).forEach((b) => b.addEventListener("click", () => {
      const x = dupaCheie[b.dataset.cheie];
      const ch = schimbari(x);
      if (!Object.keys(ch).length && x.id) return;
      salveaza(x, ch);
    }));
    // [444] numele de la ANAF față de fișă: serverul spune dacă diferă (`nume` = numele din rând), butonul propune actualizarea
    corp.querySelectorAll(".fisa-anaf").forEach((b) => b.addEventListener("click", async () => {   // clasa fixă: legătura buton–handler se dovedește static (scan_drepturi_ui)
      const x = dupaCheie[b.dataset.cheie];
      const st = el("anaf-stare", x);
      if (b.disabled) return;
      const textB = b.textContent;
      b.disabled = true; b.setAttribute("aria-busy", "true"); b.textContent = "Se verifică…";
      try {
        const r2 = await api.get(`/tenants/${t.id}/verifica-cui/${encodeURIComponent(x.cui)}?nume=${encodeURIComponent(el("nume", x).value.trim())}`);
        if (!(r2 && r2.gasit)) { st.textContent = "CUI negăsit la ANAF."; return; }
        // localitatea și județul de la ANAF (domiciliul fiscal) intră în câmpurile goale — se salvează cu „Salvează”
        if (!el("oras", x).value.trim() && r2.localitate) el("oras", x).value = r2.localitate;
        if (!el("judet", x).value && r2.judet && [...el("judet", x).options].some((o) => o.value === r2.judet)) el("judet", x).value = r2.judet;
        actualizeazaButon(x);
        if (r2.nume_dat_diferit) {
          st.innerHTML = `<span class="em-cui-info">Numele de la ANAF diferă: „${esc(r2.denumire)}” (în fișă: „${esc(el("nume", x).value.trim())}”).</span>
            <button type="button" class="buton-primar" id="${P}-anaf-aplica-${esc(x.cheie)}" data-actiune="${actiune(x)}">Actualizează fișa cu numele de la ANAF</button>`;
          st.querySelector("button").addEventListener("click", () => {
            el("nume", x).value = r2.denumire;
            salveaza(x, schimbari(x));
          });
        } else {
          st.innerHTML = `<span class="em-cui-info">La ANAF: „${esc(r2.denumire)}” · ${r2.platitor_tva ? "plătitor TVA" : "neplătitor TVA"} — numele din fișă e același.</span>`;
        }
      } catch (e) {
        st.innerHTML = `<span class="pe-randuri">${esc((e && e.mesaj) || "Verificarea nu s-a putut face — reîncearcă.")}</span>`;
      } finally { b.disabled = false; b.removeAttribute("aria-busy"); b.textContent = textB; }
    }));
    // deschis dintr-un refuz (D406 / D394): rândul partenerului, cu câmpul lipsă în vedere
    if (campTinta && campTinta.startsWith("partener:")) {
      const [, cheieP, campP] = campTinta.split(":");
      const x = randuri.find((y) => y.partener === cheieP);
      if (x) {
        const tinta = el(campP || "oras", x);
        corp.querySelector(`tr[data-cheie="${CSS.escape(x.cheie)}"]`).classList.add("val-evidentiat");
        tinta.closest("tr").querySelector("[data-editeaza-rand]")?.click();
        tinta.scrollIntoView({ block: "center" });
        focusFaraSalt(tinta);
      } else {
        arataMesaj(zonaM, "Partenerul din refuz nu e în listă (n-are facturi și nici fișă): localitatea și județul lui se scriu pe documentul pe care apare.", "avert");
      }
    }
  };
  await deseneaza();
}


// [lotul 13, deficiența 640 — „Clienți și Furnizori nu au adăugare, ștergere și căutare; listele arată doar partenerii din documente.
// [...] Corect: «Verifică la ANAF» aduce localitatea și județul, salvarea ține”] Fișa nouă: codul fiscal verificat la ANAF (denumirea,
// localitatea, județul, propuse; ce scrie omul rămâne — `legaDateAnaf`), sau persoana fizică / partenerul fără cod (numele, localitatea);
// la client și bifa persoanei afiliate (Da / Nu, aleasă). Salvarea trece și pe fișa pereche a aceluiași CUI (`clienti_api.sincronizeaza_pereche`).
function fisaNoua(corp, nav, t, fel, judete, dupa) {
  const F = FEL[fel], P = F.pre + "n";
  const optJud = `<option value="">— alege —</option>` + judete.map(([c, n]) => `<option value="${esc(c)}">${esc(n)}</option>`).join("");
  corp.innerHTML = `
    <h2 class="pf-titlu">${esc(F.nou.replace("+ ", ""))} ${semnAjutor(F.ajutorNou)}</h2>
    <div class="grila-doc" style="grid-template-columns:1fr auto">
      <label class="camp"><span class="camp-eticheta">Cod fiscal (gol la persoana fizică fără cod)</span>
        <input class="camp-input" id="${P}-cui" autocomplete="off"></label>
      <button type="button" class="buton-secundar" id="${P}-anaf" data-actiune="GET /tenants/{tenant_id}/verifica-cui/{cui}" style="align-self:end">Verifică la ANAF</button>
    </div>
    <div id="${P}-anaf-stare"></div>
    <div class="grila-doc" style="grid-template-columns:2fr 1fr 1fr">
      <label class="camp"><span class="camp-eticheta">Denumirea / numele<span class="oblig">*</span></span><input class="camp-input" id="${P}-nume" autocomplete="off"></label>
      <label class="camp"><span class="camp-eticheta">Localitatea</span><input class="camp-input" id="${P}-oras" autocomplete="off"></label>
      <label class="camp"><span class="camp-eticheta">Județul<span class="oblig">*</span></span><select class="camp-input" id="${P}-judet">${optJud}</select></label>
    </div>
    ${fel === "clienti" ? `<label class="camp"><span class="camp-eticheta">Persoană afiliată (Cod fiscal art.7 pct.26)<span class="oblig">*</span></span>
      ${selectDaNu(`id="${P}-afiliat"`, null, "Persoană afiliată")}</label>` : ""}
    <p><button type="button" class="buton-primar" id="${P}-salveaza" data-actiune-principala data-actiune="${F.actNou}">Salvează fișa</button></p>
    <div id="${P}-mesaj"></div>`;
  const q = (id) => corp.querySelector(`#${P}-${id}`);
  // [17.5-Z1, AC578 / AC579] «Salvează fișa» e acțiunea principală a fișei noi (o singură dată pe ecran; «Verifică la ANAF» rămâne acțiunea
  // secundară, care nu salvează) și e inactivă cât lipsește ce cere fișa, cu motivul în bara de jos, înaintea oricărui clic: denumirea, județul
  // (la partenerul românesc: D406 și D394 îl iau de aici; la codul altui stat nu se cere), alegerea «Persoană afiliată» la client și un cod
  // fiscal românesc corect, dacă e scris (cifra de control a CUI-ului sau a CNP-ului, regula serverului `core/identitate.motiv_cod_romanesc`).
  // Codul greșit își spune motivul o singură dată, lângă câmp, la ieșirea din el; corectat, motivul pleacă. Serverul rămâne autoritar.
  const motivCod = () => motivCodRomanesc(q("cui").value);
  const strain = () => { const tara = taraDinCui(q("cui").value); return !!tara && tara !== "RO"; };
  urmaresteCompletarea(corp, q("salveaza"), () => {
    const l = [];
    if (!q("nume").value.trim()) l.push("Denumirea / numele");
    if (motivCod()) l.push("un cod fiscal corect");
    if (!q("judet").value && !strain()) l.push("Județul");
    if (fel === "clienti" && daNu(q("afiliat")) === null) l.push("Persoană afiliată");
    return l;
  });
  q("cui").addEventListener("change", () => {
    curataEroriCamp(q("cui").closest("label"));
    const m = motivCod();
    if (m) eroareCamp(corp, `${P}-cui`, m);
  });
  const anaf = legaDateAnaf(q("cui"), [q("nume"), q("oras"), q("judet")], q("anaf-stare"));
  q("anaf").addEventListener("click", async () => {
    const cui = q("cui").value.trim();
    if (!cui) { eroareCamp(corp, `${P}-cui`, "Scrie codul fiscal ca să-l verifici la ANAF."); return; }
    try {
      const r = await api.get(`/tenants/${t.id}/verifica-cui/${encodeURIComponent(cui)}`);
      if (!(r && r.gasit)) { q("anaf-stare").textContent = "CUI negăsit la ANAF."; return; }
      anaf.pune([r.denumire, r.localitate, r.judet], { suprascrie: true });
      q("anaf-stare").innerHTML = `<span class="em-cui-info">La ANAF: „${esc(r.denumire)}” · ${r.platitor_tva ? "plătitor TVA" : "neplătitor TVA"}.</span>`;
    } catch (e) { q("anaf-stare").textContent = (e && e.mesaj) || "Verificarea nu s-a putut face — reîncearcă."; }
  });
  q("salveaza").addEventListener("click", async () => {
    curataEroriCamp(corp);
    const nume = q("nume").value.trim();
    let lipsa = false;
    if (!nume) lipsa = eroareCamp(corp, `${P}-nume`, "Scrie denumirea sau numele partenerului.") || true;
    const af = fel === "clienti" ? daNu(q("afiliat")) : false;
    if (fel === "clienti" && cereAlegerile(corp, [`#${P}-afiliat`])) lipsa = true;   // [FAPT_FISCAL_NECERUT] Da / Nu, ales de om
    if (lipsa) return;
    const corpC = { nume, cui: q("cui").value.trim() || null, oras: q("oras").value.trim() || null, judet: q("judet").value || null,
      ...(fel === "clienti" ? { afiliat: af } : {}) };
    try {
      await api.post(F.url(t.id), corpC);
      await dupa(`${nume}: fișa a fost creată${corpC.oras ? ", cu localitatea și județul" : ""}.`);
    } catch (e) {
      const ec = (e && e.erori_campuri) || [];
      const puse = ec.filter((c) => eroareCamp(corp, `${P}-${c.camp}`, c.mesaj));
      // [17.5-Z1, AC424] refuzul pus lângă câmpul lui nu se mai scrie a doua oară în caseta ferestrei
      arataMesaj(q("mesaj"), puse.length && puse.length === ec.length ? "Fișa nu s-a salvat: corectează câmpul marcat." : (e && e.mesaj) || "Fișa nu s-a salvat.", "eroare");
    }
  });
}

const ROL = { client: "client", furnizor: "furnizor", "client și furnizor": "client și furnizor" };

export async function ecranParteneriFirmei(corp, nav, t) {
  corp.innerHTML = `<p class="ecran-nota">Se încarcă…</p>`;
  let r;
  try {
    r = await api.get(`/tenants/${t.id}/parteneri-firma`);   // [461] lista; `/parteneri` e rezumatul soldurilor din migrare
  } catch (e) {
    corp.innerHTML = `<h2 class="pf-titlu">Parteneri</h2><div id="pt-mesaj"></div>`;
    arataMesaj(corp.querySelector("#pt-mesaj"), "Partenerii nu s-au putut citi" + (e && e.mesaj ? ": " + e.mesaj : "") + ".", "eroare");
    return;
  }
  const lista = (r && r.parteneri) || [];
  const rand = (p) => `<tr data-cheie="${esc(p.cheie)}">
      <td>${esc(p.nume || "—")}</td>
      <td>${esc(p.cui || "—")}</td>
      <td>${esc(ROL[p.rol] || "—")}</td>
      <td class="fd-td-num">${p.documente}</td>
      <td>${p.fisa ? "da" : "—"}</td>
      <td><button type="button" class="buton-secundar pt-deschide" id="pt-fisa-${esc(p.cheie)}" data-cheie="${esc(p.cheie)}"
        data-actiune="GET /tenants/{tenant_id}/parteneri-firma/fisa">Fișa partenerului</button></td>
    </tr>`;
  corp.innerHTML = `
    <div class="rezumat-fix" id="pt-rezumat">
      <h2 class="pf-titlu">Parteneri ${semnAjutor("F018")}</h2>
      <p class="pf-intro">Clienții și furnizorii firmei, din fișe și din toate documentele: facturi emise și primite, casă, bancă, note
        contabile, soldurile de preluare. Deschide fișa unui partener ca să-i vezi datele, documentele și soldul din contabilitate și să-i editezi datele.</p>
      <!-- [17.5-Q12, F018, decizia lui Costin r2] adăugarea e acțiunea principală unică a registrului (bara de jos), ca în Clienți și Furnizori;
           „Descarcă PDF” (tipărirea listei, „Salvează ca PDF”) rămâne acțiune secundară, vizibilă și utilizabilă -->
      <p><button type="button" class="buton-primar" id="pt-nou" data-actiune-principala data-actiune="POST /tenants/{tenant_id}/clienti">+ Fișă de partener</button>
        <button type="button" class="buton-secundar" id="pt-pdf" data-fara-actiune="export al listei de parteneri (tipărire), fără cerere la server"${lista.length ? "" : atributeInactiv("Nu există parteneri de exportat.")}>Descarcă PDF</button></p>
      ${lista.length ? `<input id="pt-cauta" class="camp-input" style="max-width:420px" placeholder="Caută după nume sau cod fiscal"
        aria-label="Caută partenerul după nume sau cod fiscal" autocomplete="off">
      <span class="tip-desc" id="pt-numar" style="margin-left:8px">${esc(cate(lista.length, "partener", "parteneri"))}</span>` : ""}
      <div id="pt-mesaj"></div>
    </div>
    ${lista.length ? `<table class="fd-tabel" id="pt-tabel"><thead><tr><th>Partener</th><th>Cod fiscal</th><th>Rol</th>
      <th class="fd-td-num">Documente</th><th>Are fișă</th><th>Acțiune</th></tr></thead><tbody>${lista.map(rand).join("")}</tbody></table>`
      : `<div class="stare-goala" id="pt-gol">Niciun partener încă: partenerii apar aici din fișele de clienți și furnizori și din documentele
        firmei (facturi, casă, bancă, note).</div>`}`;
  const norm = (x) => String(x || "").normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  const cauta = corp.querySelector("#pt-cauta");
  if (cauta) cauta.addEventListener("input", () => {
    const q = norm(cauta.value.trim());
    let vazute = 0;
    lista.forEach((p) => {
      const tr = corp.querySelector(`tr[data-cheie="${CSS.escape(p.cheie)}"]`);
      const da = !q || norm(p.nume).includes(q) || norm(p.cui).includes(q);
      tr.hidden = !da;
      vazute += da ? 1 : 0;
    });
    corp.querySelector("#pt-numar").textContent = q ? `${vazute} din ${cate(lista.length, "partener", "parteneri")}` : cate(lista.length, "partener", "parteneri");
    const zm = corp.querySelector("#pt-mesaj");
    if (!vazute) arataMesaj(zm, "Niciun partener cu acest nume sau cod fiscal.", "info"); else zm.innerHTML = "";
  });
  corp.querySelectorAll(".pt-deschide").forEach((b) => b.addEventListener("click", () => {
    const p = lista.find((x) => x.cheie === b.dataset.cheie);
    nav.deschide("Fișa partenerului", (c2) => ecranFisaPartener(c2, nav, t, p.cheie), { lat: "tabel" });
  }));
  const pdf = corp.querySelector("#pt-pdf");
  if (pdf) pdf.addEventListener("click", () => tiparesteTabel(corp));
  // [17.5-Q8, FINAL.4 / F018] adăugarea în registrul unic: alegerea rolului (client sau furnizor), apoi aceeași fișă nouă ca în Clienți / Furnizori
  // [17.5-Q12, F018] marcată `data-actiune-principala`: cadrul o mută în bara de jos ca acțiunea principală (harta barei de jos, rândul Parteneri, decizia r2)
  corp.querySelector("#pt-nou").addEventListener("click", () => nav.deschide("Fișă de partener", (c2) => {
    c2.innerHTML = `<h2 class="pf-titlu">Fișă de partener ${semnAjutor("F018")}</h2><p class="pf-intro">Ce fel de partener adaugi? Fișa se poate completa apoi și cu celălalt rol.</p>
      <p><button type="button" class="buton-secundar" id="ptn-client" data-actiune="POST /tenants/{tenant_id}/clienti">Client</button>
        <button type="button" class="buton-secundar" id="ptn-furnizor" data-actiune="POST /tenants/{tenant_id}/furnizori">Furnizor</button></p>`;
    const alege = (fel) => async () => {
      let judete = [];
      try { judete = ((await api.get(FEL[fel].url(t.id))) || {}).judete || []; } catch { judete = []; }
      fisaNoua(c2, nav, t, fel, judete, async () => { nav.inapoi(); await ecranParteneriFirmei(corp, nav, t); });
    };
    c2.querySelector("#ptn-client").addEventListener("click", alege("clienti"));
    c2.querySelector("#ptn-furnizor").addEventListener("click", alege("furnizori"));
  }));
}

/** [17.5-Q8, FINAL.4 / F018] Formularul explicit al partenerului (deschis cu «Editează»): denumirea, localitatea, județul și, la client, bifa persoanei afiliate.
 *  `opt.camp` aduce câmpul cerut în vedere. */
async function editeazaPartener(corp, nav, t, cheie, f, opt = {}) {
  const zona = corp.querySelector("#pp-editare");
  if (!zona) return;
  const toate = f.fise || [];
  const roluriDistincte = fiseDeAfisat(toate).length > 1;
  const rol = opt.rolFisa || (toate.some((x) => x.fel === "clienti") ? "clienti" : "furnizori");
  const fise = roluriDistincte ? toate.filter((x) => x.fel === rol) : toate;
  const cl = fise.find((x) => x.fel === "clienti"), fz = fise.find((x) => x.fel === "furnizori");
  const baza = cl || fz || f.propunere || {};
  // fără fișă: rolul din documente hotărăște fișa nouă (furnizor dacă partenerul e și furnizor, altfel client)
  const felNou = fise.length ? null : (/furnizor/.test(f.rol || "") ? "furnizori" : "clienti");
  const cuAfiliat = !!cl || felNou === "clienti";
  let judete = [];
  try { judete = ((await api.get(FEL[felNou || (cl ? "clienti" : "furnizori")].url(t.id))) || {}).judete || []; } catch { judete = []; }
  const optJud = `<option value="">— alege —</option>` + judete.map(([c, n]) => `<option value="${esc(c)}"${c === (baza.judet || "") ? " selected" : ""}>${esc(n)}</option>`).join("");
  zona.innerHTML = `<div class="pf-form" id="pp-formular">
      ${roluriDistincte ? `<label class="camp" for="pp-e-rol"><span class="camp-eticheta">Fișa de editat</span>
        <select id="pp-e-rol" class="camp-input" data-butoane=""><option value="clienti"${rol === "clienti" ? " selected" : ""}>Client</option>
          <option value="furnizori"${rol === "furnizori" ? " selected" : ""}>Furnizor</option></select></label>` : ""}
      <div class="grila-doc" style="grid-template-columns:2fr 1fr 1fr">
        <label class="camp"><span class="camp-eticheta">Denumirea / numele<span class="oblig">*</span></span><input class="camp-input" id="pp-e-nume" value="${esc(baza.nume || f.nume || "")}" autocomplete="off"></label>
        <label class="camp"><span class="camp-eticheta">Localitatea</span><input class="camp-input" id="pp-e-oras" value="${esc(baza.oras || "")}" autocomplete="off"></label>
        <label class="camp"><span class="camp-eticheta">Județul</span><select class="camp-input" id="pp-e-judet">${optJud}</select></label>
      </div>
      <label class="camp"><span class="camp-eticheta">Adresa</span><input class="camp-input" id="pp-e-adresa" value="${esc(baza.adresa || "")}" autocomplete="off"></label>
      ${cuAfiliat ? `<label class="camp"><span class="camp-eticheta">Persoană afiliată (Cod fiscal art.7 pct.26)<span class="oblig">*</span></span>
        ${selectDaNu(`id="pp-e-afiliat"`, cl ? !!cl.afiliat : null, "Persoană afiliată")}</label>` : ""}
      <p><button type="button" class="buton-primar" id="pp-e-salveaza" data-actiune="${fise.length ? "PUT /tenants/{tenant_id}/furnizori/{furnizor_id}" : "POST /tenants/{tenant_id}/furnizori"}">Salvează</button>
        <button type="button" class="buton-secundar" id="pp-e-renunta">Renunță</button></p>
      <div id="pp-e-mesaj"></div></div>`;
  const q = (id) => zona.querySelector("#pp-e-" + id);
  if (roluriDistincte) q("rol").addEventListener("change", (ev) => {
    ev.target.disabled = true;
    editeazaPartener(corp, nav, t, cheie, f, { ...opt, rolFisa: ev.target.value });
  });
  q("renunta").addEventListener("click", () => { zona.innerHTML = ""; });
  const tinta = opt.camp ? q(opt.camp === "judet" ? "judet" : "oras") : q("nume");
  if (tinta) { tinta.scrollIntoView({ block: "center" }); focusFaraSalt(tinta); }
  q("salveaza").addEventListener("click", async () => {
    curataEroriCamp(zona);
    const nume = q("nume").value.trim();
    let lipsa = false;
    if (!nume) lipsa = eroareCamp(zona, "pp-e-nume", "Scrie denumirea sau numele partenerului.") || true;
    if (cuAfiliat && cereAlegerile(zona, ["#pp-e-afiliat"])) lipsa = true;   // [FAPT_FISCAL_NECERUT] Da / Nu, ales de om
    if (lipsa) return;
    const date = { nume, adresa: q("adresa").value.trim(), oras: q("oras").value.trim() || null, judet: q("judet").value || null };
    const af = cuAfiliat ? daNu(q("afiliat")) : null;
    try {
      if (fise.length) {
        for (const x of fise) {
          const schimbari = {};
          for (const [k, v] of Object.entries(date)) {
            if ((v || "") !== (x[k] || "")) schimbari[k] = v || "";
          }
          if (x.fel === "clienti" && af !== null && af !== !!x.afiliat) schimbari.afiliat = af;
          if (Object.keys(schimbari).length) await api.put(FEL[x.fel].urlUna(t.id, x.id), schimbari);
        }
      } else {
        await api.post(FEL[felNou].url(t.id), { ...date, cui: f.cui || null, adresa: date.adresa || null,
          ...(felNou === "clienti" ? { afiliat: !!af, tara: baza.tara || null } : {}) });
      }
      await ecranFisaPartener(corp, nav, t, cheie);
      arataMesaj(corp.querySelector("#pp-mesaj"), `${nume}: datele sunt în fișă — D406 și D394 iau de aici localitatea și județul.`, "ok");
    } catch (e) {
      const ec = (e && e.erori_campuri) || [];
      ec.forEach((c) => eroareCamp(zona, `pp-e-${c.camp}`, c.mesaj));
      arataMesaj(q("mesaj"), (e && e.mesaj) || "Fișa nu s-a salvat.", "eroare");
    }
  });
}

/** [17.5-S, 640.1] Fișele partenerului de afișat, ca perechi [fișă, comună]: clientul și furnizorul cu aceleași date (nume, adresă, oraș, județ, email, telefon) sunt o singură
 *  casetă (a clientului, cu bifa de afiliere); la date diferite rămân cele două, ca înainte. */
export function fiseDeAfisat(fise) {
  const cl = fise.find((x) => x.fel === "clienti"), fz = fise.find((x) => x.fel === "furnizori");
  const laFel = cl && fz && ["nume", "adresa", "oras", "judet", "email", "telefon"].every((k) => (cl[k] || "") === (fz[k] || ""));
  return laFel ? [[cl, true], ...fise.filter((x) => x !== cl && x !== fz).map((x) => [x, false])] : fise.map((x) => [x, false]);
}

export async function ecranFisaPartener(corp, nav, t, cheie, opt = {}) {
  corp.innerHTML = `<p class="ecran-nota">Se încarcă…</p>`;
  let f;
  try {
    f = await api.get(`/tenants/${t.id}/parteneri-firma/fisa?cheie=${encodeURIComponent(cheie)}`);
  } catch (e) {
    corp.innerHTML = `<h2 class="pf-titlu">Fișa partenerului ${semnAjutor("F018")}</h2><div id="pp-mesaj"></div>`;
    arataMesaj(corp.querySelector("#pp-mesaj"), "Fișa nu s-a putut citi" + (e && e.mesaj ? ": " + e.mesaj : "") + ".", "eroare");
    return;
  }
  const s = f.sold || { conturi: [] };
  const fisaText = (x, comun) => {
    const parti = [x.adresa, x.oras, x.judet].filter(Boolean).map(esc).join(", ");
    return `<div class="pf-frand" id="pp-fisa-${esc(comun ? "clienti-furnizori" : x.fel)}-${x.id}"><div class="pf-frand-text">
      <div class="pf-frand-nume">Fișa de ${comun ? "client și de furnizor" : x.fel === "clienti" ? "client" : "furnizor"}: ${esc(x.nume || "")}</div>
      <div class="pf-frand-sub">${parti || "adresa necompletată"}${x.email ? " · " + esc(x.email) : ""}${x.telefon ? " · " + esc(x.telefon) : ""}${
        x.fel === "clienti" ? " · persoană afiliată (Cod fiscal art.7 pct.26): " + (x.afiliat ? "da" : "nu") : ""}</div></div></div>`;
  };
  const randSold = (c) => `<tr><td>${esc(c.cont)}</td><td>${esc(c.denumire || "")}</td>
      <td class="fd-td-num">${c.debitor ? bani(c.debitor) : ""}</td><td class="fd-td-num">${c.creditor ? bani(c.creditor) : ""}</td></tr>`;
  // [17.5-Z1, AC781] numărul facturii se scrie o singură dată cu seria, ca în Scadențar și Casă („F1A nr. 17”, `numarCuSerie`): serverul dă
  // „seria numărul”, iar numărul unei facturi emise poartă deja seria („F1A F1A17”); celelalte documente (casă, bancă, note) rămân cum sunt
  const numarDoc = (d) => {
    const m = /^(Factur|Proform|Borderou|Aviz)/i.test(d.fel || "") && /^(\S+) (\S+)$/.exec(d.document || "");
    return m ? numarCuSerie(m[1], m[2]) : d.document;
  };
  const randDoc = (d) => `<tr><td>${dataRo(d.data)}</td><td>${esc(d.fel)}</td><td>${esc(numarDoc(d) || "—")}</td>
      <td class="fd-td-num">${bani(d.suma)} ${d.moneda === "RON" ? "lei" : esc(d.moneda)}${d.suma_valuta != null ? ` <div class="tip-desc">${bani(d.suma_valuta)} ${esc(d.moneda)}</div>` : ""}</td>
      <td>${esc(d.stare || "")}</td></tr>`;
  corp.innerHTML = `
    <div class="rezumat-fix" id="pp-rezumat">
      <h2 class="pf-titlu">Fișa partenerului ${semnAjutor("F018")}</h2>
      <p class="pf-intro" id="pp-antet"><b id="pp-nume">${esc(f.nume || "Partener")}</b> · Cod fiscal: ${esc(f.cui || "fără cod (persoană fizică sau firmă neînregistrată)")}${f.rol ? " · " + esc(f.rol) : ""}
        <button type="button" class="buton-secundar" id="pp-anaf" style="margin-left:10px"
          data-actiune="GET /tenants/{tenant_id}/verifica-cui/{cui}"${f.cui ? "" : atributeInactiv("Partenerul n-are cod fiscal: ANAF n-are ce verifica.")}>Verifică la ANAF</button>
        ${(f.fise || []).length ? `<button type="button" class="buton-secundar" id="pp-sterge" data-context-q7="stare-document" data-actiune="DELETE /tenants/{tenant_id}/furnizori/{furnizor_id}"${(f.documente || []).length ? atributeInactiv("Partenerul are documente: fișa ține localitatea și județul din D394 / D406, deci nu se șterge.") : ""}>Șterge fișa</button>` : ""}
        <button type="button" class="buton-secundar" id="pp-editeaza" data-actiune="${(f.fise || []).length ? "PUT /tenants/{tenant_id}/furnizori/{furnizor_id}" : "POST /tenants/{tenant_id}/furnizori"}">Editează</button></p>
      <div id="pp-anaf-stare"></div>
      <div id="pp-mesaj"></div>
    </div>
    <div id="pp-editare"></div>
    <h3 class="pf-subtitlu">Datele partenerului</h3>
    ${(f.fise || []).length ? `<div class="pf-lista">${fiseDeAfisat(f.fise).map(([x, comun]) => fisaText(x, comun)).join("")}</div>`
      : `<p class="pf-intro" id="pp-fara-fisa">Partenerul n-are fișă: datele lui vin din documente. Pentru a crea fișa aici, apasă „Editează”. O poți crea și din lista Parteneri cu „+ Fișă de partener”.</p>`}
    ${t.regim_contabil === "simpla" ? `<p class="pf-intro" id="pp-sold-simpla">Firma ține contabilitatea în partidă simplă: nu are conturi de
      clienți și furnizori, deci nici sold pe partener.</p>` : `
    <h3 class="pf-subtitlu">Soldul din contabilitate la ${dataRo(s.la)}</h3>
    <p class="pf-intro" id="pp-sold-sursa">Ca în balanța de verificare: ${s.preluare ? `soldul de preluare de la ${dataRo(s.preluare)}, pe parteneri, și
      notele validate de după el` : "notele validate (evidența firmei e întreagă în aplicație)"}, pe conturile de clienți și furnizori.</p>
    ${(s.nedefalcat || []).length ? `<div id="pp-nedefalcat"></div>` : ""}
    ${s.conturi.length ? `<table class="fd-tabel" id="pp-sold"><thead><tr><th>Cont</th><th>Denumire</th><th class="fd-td-num">Sold debitor</th>
      <th class="fd-td-num">Sold creditor</th></tr></thead><tbody>${s.conturi.map(randSold).join("")}</tbody></table>`
      : `<div class="stare-goala" id="pp-sold-gol">Niciun sold pe conturile de clienți și furnizori ale partenerului.</div>`}
    ${s.ciorne ? `<p class="tip-desc" id="pp-ciorne">${esc(cate(s.ciorne, "notă", "note"))} în ciornă ${s.ciorne === 1 ? "atinge" : "ating"} partenerul: nu intră în sold până la validare.</p>` : ""}
    ${s.note_fara_partener ? `<p class="tip-desc" id="pp-fara-partener">Pe conturile de clienți și furnizori ale firmei sunt și note validate fără
      partener (${esc(cate(s.note_fara_partener, "notă", "note"))}): ele nu intră în soldul niciunui partener (în balanță sunt).</p>` : ""}`}
    <h3 class="pf-subtitlu">Documentele partenerului</h3>
    ${(f.documente || []).length ? `<table class="fd-tabel" id="pp-documente"><thead><tr><th>Data</th><th>Document</th><th>Număr</th>
      <th class="fd-td-num">Sumă</th><th>Stare</th></tr></thead><tbody>${f.documente.map(randDoc).join("")}</tbody></table>`
      : `<div class="stare-goala" id="pp-documente-gol">Niciun document cu acest partener.</div>`}`;
  if ((s.nedefalcat || []).length) {
    arataMesaj(corp.querySelector("#pp-nedefalcat"), `Soldul de preluare al ${s.nedefalcat.length === 1 ? "contului" : "conturilor"} `
      + `${s.nedefalcat.join(", ")} nu e defalcat pe parteneri: partea partenerului din soldul de la ${dataRo(s.preluare)} nu se cunoaște, `
      + "deci soldul de mai jos cuprinde numai notele de după preluare. Importă soldurile pe parteneri (Import date).", "avert");
  }
  // [17.5-Q8, FINAL.4 / F018] registrul unic: datele partenerului (numele, localitatea, județul) se editează și aici, la cerere («Editează»). Salvarea scrie
  // fișele existente ale partenerului (client și / sau furnizor, `PUT`) sau, fără fișă, îi face fișa după rolul lui din documente (`POST`) — aceleași rute
  const bS = corp.querySelector("#pp-sterge");
  if (bS && !(f.documente || []).length) bS.addEventListener("click", () => {
    confirmaCaseta(corp.querySelector("#pp-mesaj"), `Ștergi fișa ${esc(f.nume || f.cui || "")}? Partenerul nu are documente; fișa (cu localitatea și județul) dispare din registru.`, async () => {
      try {
        for (const x of f.fise) await api.del(FEL[x.fel].urlUna(t.id, x.id));
        corp.innerHTML = `<h2 class="pf-titlu">Fișa partenerului ${semnAjutor("F018")}</h2><div id="pp-mesaj"></div>`;
        arataMesaj(corp.querySelector("#pp-mesaj"), `Fișa ${f.nume || f.cui} a fost ștearsă.`, "ok");
      } catch (e) { arataMesaj(corp.querySelector("#pp-mesaj"), (e && e.mesaj) || "Fișa nu s-a șters.", "eroare"); }
    }, { textOk: "Șterge fișa" });
  });
  const bE = corp.querySelector("#pp-editeaza");
  if (bE) bE.addEventListener("click", () => editeazaPartener(corp, nav, t, cheie, f, opt));
  if (opt.editeaza) editeazaPartener(corp, nav, t, cheie, f, opt);
  // [444] verificarea la ANAF, pe ruta existentă: numele de la ANAF față de fișă — dacă diferă, se spune și se propune actualizarea
  const bA = corp.querySelector("#pp-anaf");
  if (bA) bA.addEventListener("click", async () => {
    const st = corp.querySelector("#pp-anaf-stare");
    if (bA.disabled) return;
    const textB = bA.textContent;
    bA.disabled = true; bA.setAttribute("aria-busy", "true"); bA.textContent = "Se verifică…";
    try {
      const r2 = await api.get(`/tenants/${t.id}/verifica-cui/${encodeURIComponent(f.cui)}?nume=${encodeURIComponent(f.nume || "")}`);
      if (!(r2 && r2.gasit)) { st.innerHTML = `<span class="em-cui-info">CUI-ul ${esc(f.cui)} nu e găsit la ANAF.</span>`; return; }
      const dif = (r2.fise || []).filter((x) => x.diferit);
      st.innerHTML = `<span class="em-cui-info">La ANAF: „${esc(r2.denumire)}” · ${r2.platitor_tva ? "plătitor de TVA" : "neplătitor de TVA"}${
        dif.length ? "" : (f.fise || []).length ? " — numele din fișă e același." : ""}</span>${dif.length ? `
        <div class="em-cui-info pe-randuri">${esc(r2.mesaj_nume || "")}</div>
        <button type="button" class="buton-primar" id="pp-anaf-aplica" data-actiune="PUT /tenants/{tenant_id}/clienti/{client_id}">Actualizează fișa cu numele de la ANAF</button>` : ""}`;
      const ba = st.querySelector("#pp-anaf-aplica");
      if (ba) ba.addEventListener("click", async () => {
        try {
          for (const x of dif) {
            await api.put(x.fel === "clienti" ? `/tenants/${t.id}/clienti/${x.id}` : `/tenants/${t.id}/furnizori/${x.id}`, { nume: r2.denumire });
          }
          await ecranFisaPartener(corp, nav, t, cheie, opt);
          arataMesaj(corp.querySelector("#pp-mesaj"), `Fișa are acum numele de la ANAF: „${r2.denumire}”.`, "ok");
        } catch (e) {
          arataMesaj(corp.querySelector("#pp-mesaj"), "Fișa NU s-a actualizat — " + ((e && e.mesaj) || "eroare."), "eroare");
        }
      });
    } catch (e) {
      st.innerHTML = `<span class="pe-randuri">${esc((e && e.mesaj) || "Verificarea nu s-a putut face — reîncearcă.")}</span>`;
    } finally { bA.disabled = false; bA.removeAttribute("aria-busy"); bA.textContent = textB; }
  });
}
