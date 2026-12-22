#!/usr/bin/env python3
"""Generator UNIC pentru GRUPE_FUNC din pagina Functionalitati (static/js/ecrane/login.js).
SURSA DE ADEVAR: FUNCTIONALITATI.csv (doar Stare=LIVE). Contine EXPLICIT regulile de
repartizare + excludere -> reproductibil, versionat.
Rulare:  python3 genereaza_grupe_functii.py           (dry-run: afiseaza totalurile)
         python3 genereaza_grupe_functii.py --scrie   (rescrie GRUPE_FUNC in login.js)
verificator_conformitate.py importa repartizeaza() ca sursa unica (nu duplica regulile)."""
import csv, re, json, os

_DIR = os.path.dirname(os.path.abspath(__file__))
CSV_DEFAULT = os.path.join(_DIR, "FUNCTIONALITATI.csv")
LOGIN_DEFAULT = os.path.join(_DIR, "static", "js", "ecrane", "login.js")

GRUPE = ["Contabilitate", "Fiscalitate", "Control fiscal", "Facturare și e-Factura",
         "Salarizare", "Stocuri, bancă și casă", "Cabinet și portal client"]
ICON = {"Contabilitate": "brief", "Fiscalitate": "declaratii", "Control fiscal": "shield",
        "Facturare și e-Factura": "facturi", "Salarizare": "users",
        "Stocuri, bancă și casă": "building", "Cabinet și portal client": "documente"}
COMASAT = ("Import la preluarea firmei", "Cabinet și portal client")

# --- REGULI DE REPARTIZARE (explicite, versionate) ---
# override manual de grupa (peste keyword), decis cu fondatorul
# [17.5-F12, AC238.b] rândurile noi ale anexei (F269–F286) fără cuvânt-cheie în nume / acces / sursă: Operațiunile speciale (notele), Registrele art. 321 (TVA), Datele firmei (vectorul fiscal, ca regula cuvântului-cheie)
EXPLICIT = {"F292": "Contabilitate",   # [17.5-Z14, AC378] auditul statutar al firmei (fereastra firmei, «Termene» › «Audit»)
    "F278": "Contabilitate", "F283": "Fiscalitate", "F286": "Control fiscal", "F061": "Contabilitate", "F016": "Cabinet și portal client", "F143": "Contabilitate", "F164": "Control fiscal", "F108": "Cabinet și portal client", "F002": "Contabilitate",
    "F023": "Fiscalitate", "F025": "Fiscalitate", "F048": "Facturare și e-Factura",
    "F044": "Facturare și e-Factura", "F049": "Fiscalitate", "F057": "Contabilitate",
    "F062": "Cabinet și portal client", "F071": "Contabilitate", "F077": "Contabilitate",
    "F093": "Cabinet și portal client", "F102": "Facturare și e-Factura", "F114": "Cabinet și portal client",
    "F115": "Cabinet și portal client", "F144": "Contabilitate", "F145": "Contabilitate",
    "F147": "Cabinet și portal client", "F152": "Cabinet și portal client", "F028": "Fiscalitate",
    "F081": "Control fiscal", "F009": "Contabilitate", "F182": "Facturare și e-Factura",
    "F187": "Facturare și e-Factura",
    "F188": "Cabinet și portal client",  # onboarding/setup firma; override 10.08 (Lot 0) ca fixul
                                          # de descriere (scos "cont gratuit") sa nu-i mute grupa vizibila
    "F204": "Cabinet și portal client", "F205": "Cabinet și portal client",
    # [modal_la_zi 11.08] functii LIVE vizibile in UI, mutate din EXCLUDE in lista publica:
    "F083": "Cabinet și portal client",   # sinteza zilnica pe email (card + email)
    "F113": "Cabinet și portal client",   # PWA (aplicatie instalabila pe mobil)
    "F199": "Cabinet și portal client",
    "F253": "Fiscalitate",  # [curatenie lot18] achizitie de la neinregistrat (D394 op. N, regim TVA special)
    # [lotul 10, 428] compensarea creantelor si datoriilor: o nota contabila 401 = 4111 pe ordinul de compensare (HG 685/1999); numele
    # („Compensari”) nu atinge niciun cuvant-cheie, iar grupa e a notelor, ca reevaluarea si decontarile (F264, F266)
    "F262": "Contabilitate",
    # [lotul 10] cuvintele-cheie le puneau dupa SURSA, nu dupa ce face: regimul TVA la incasare cadea in „Facturare” (sursa numeste
    # `contare_facturi`), balanta de deschidere in „Fiscalitate” (sursa numeste `d101`)
    "F265": "Fiscalitate", "F267": "Contabilitate",
    "F268": "Cabinet și portal client"}   # [lotul 13, 681] căutarea funcțiilor (Ctrl+K)
# cross-check-urile fiscale -> Control fiscal (NU Fiscalitate, desi numele incepe cu declaratia)
CROSS = {"F162", "F163", "F169", "F180", "F184"}
# [lotul 13, deficiența 578 — „Pagina Funcționalități promite public funcții găsite stricate (sinteza zilnică, triaj AI); listează funcții de
# admin (Suspendare cabinet, Înregistrarea cabinetului) și dubluri (3× API, 3× notificări, 2× export).”] Ies din listă, cu motivul:
# cele găsite stricate la testare revin după ce retestul lui Costin le confirmă (o linie scoasă de aici); din fiecare dublură rămâne una.
NEPUBLICE = {
    "F083": "stricată la testare (565: sinteza zilnică n-a ajuns la administrator) — revine după retest",
    "F152": "stricată la testare (572 / 573: triajul AI al sesizărilor) — revine după retest",
    "F120": "stricată la testare (576: analiza AI a tiparelor inventa) — revine după retest",
    "F108": "funcție a administratorului platformei (înregistrarea cabinetelor), nu a cabinetului",
    "F289": "funcție a administratorului platformei (Analytics public)",
    "F291": "funcție a administratorului platformei (înregistrarea în Panou Admin)",
    "F109": "funcție a administratorului platformei (suspendarea cabinetelor), nu a cabinetului",
    "F068": "dublură a lui F005 (API): API-ul se folosește cu cheia creată în Setări cont",
    "F114": "dublură a lui F005 (API)",
    "F062": "dublură a lui F115 (notificările)",
    "F261": "dublură a lui F115 (notificările)",
    "F199": "dublură a lui F204 (exportul datelor cabinetului)",
}
# EXCLUSE: infrastructura invizibila utilizatorului + variante superadmin + pagina insasi + cont gratuit inchis
EXCLUDE = {
    # infra invizibila
    "F060", "F092", "F104", "F106", "F110", "F111", "F112", "F116", "F119",
    "F165", "F170", "F177", "F178", "F179", "F189", "F201", "F202",
    # [17.5-G1, AC892] serviciul automat de livrare a emailurilor de sistem (Brevo, rezervă Resend): infrastructură, nu opțiune publică
    "F258",
    # meta / superadmin / pagina insasi
    "F001", "F008", "F105", "F117", "F124", "F186", "F200", "F203",
    # mecanism intern de coliziune (nu capabilitate)
    "F185",
    # cont gratuit: palnie publica INCHISA (DECIZII 25.07) -> nu afisam functii inaccesibile
    "F153", "F160"} | set(NEPUBLICE)
# variantele "in contul gratuit" (se subinteleg; oricum palnia e inchisa)
GRATUIT = {"F154", "F155", "F156", "F157", "F158", "F159"}
# importuri de migrare -> comasate intr-o singura intrare (COMASAT)
MIGR_EXPLICIT = {"F191"}

def _e_migrare(idc, nume):
    return idc in MIGR_EXPLICIT or bool(re.search(r"import.*(migrare|preluar)|(migrare|preluar).*import|la migrare", nume.lower()))

def _keyword(s):
    if re.search(r"control|semafor|verdict|incrucis|paritate|tipare|vector fiscal|verificatoare de coeren|prag.*intrastat|audit.*preluar", s): return "Control fiscal"
    if re.search(r"salar|reges|concedi|fluturas|pontaj|tichet|cadou|beneficii|drepturi de autor|\bcda\b|zilieri|cenzori|adeverint|\bcor\b", s): return "Salarizare"
    if re.search(r"stoc|gestiun|inventar|barcode|cod.*bare|reteta|articol|\bnir\b|banca|extras|reconcil|\bcasa\b|amef|raport z|bon fisc|numerar|credite banc", s): return "Stocuri, bancă și casă"
    if re.search(r"factur|proform|aviz|emitere|e-?factur|efactur|\bspv\b|model factura|link de plata|serie doc|chitant|e-transport|etransport|comodat|intracomunitar", s): return "Facturare și e-Factura"
    if re.search(r"declarati|d100|d101|d112|d205|d212|d300|d301|d390|d394|d406|d710|saf-?t|cota|cotelor|\btva\b|curs valutar|\bbnr\b|impozit|intrastat|taxare inversa|regim special", s): return "Fiscalitate"
    if re.search(r"nota|note contab|monografi|plan.*cont|inregistr|solduri|balanta|jurnal|bilant|motor contab|carte mare|inchidere|leasing|decont|diurna|sponsoriz|subventi|provizion|reevaluar|perisabil|productie|\bsgr\b|\bong\b|amortiz|mijloace fixe|bacsis|obiecte de inventar|lichidar", s): return "Contabilitate"
    if re.search(r"portal|povest|asistent|cabinet|recomand|pachete|capacitate|suspend|documente|solicitar|magic|kpi client|forecast|scadent|api public|chei api", s): return "Cabinet și portal client"
    return None

def repartizeaza(csv_path=CSV_DEFAULT):
    """Intoarce lista celor 7 grupe [{titlu, icon, functii:[nume sortate]}]. Ridica daca ceva ramane neclasificat."""
    rows = list(csv.reader(open(csv_path, encoding="utf-8")))[1:]
    NAME, ID, ST, UI, SRC = 0, 2, 7, 4, 5
    g = {gr: [] for gr in GRUPE}
    nec = []
    for r in rows:
        if len(r) < 8 or not r[ST].strip().upper().startswith("LIVE"):
            continue
        idc = r[ID].strip()
        if idc in GRATUIT or idc in EXCLUDE:
            continue
        if _e_migrare(idc, r[NAME]):
            continue
        if idc in EXPLICIT:
            g[EXPLICIT[idc]].append(r[NAME].strip()); continue
        if idc in CROSS:
            g["Control fiscal"].append(r[NAME].strip()); continue
        gr = _keyword((r[SRC] + " " + r[NAME] + " " + r[UI]).lower())
        if gr is None:
            nec.append(idc)
        else:
            g[gr].append(r[NAME].strip())
    g[COMASAT[1]].append(COMASAT[0])
    if nec:
        raise ValueError("pozitii LIVE neclasificate (adauga in EXPLICIT/EXCLUDE/keyword): %s" % nec)
    return [{"titlu": gr, "icon": ICON[gr], "functii": sorted(g[gr])} for gr in GRUPE]

def as_json(csv_path=CSV_DEFAULT):
    return json.dumps(repartizeaza(csv_path), ensure_ascii=False)

def scrie_login(login_path=LOGIN_DEFAULT, csv_path=CSV_DEFAULT):
    # [preturi_v1] scrie DOAR intre ancorele GRUPE_FUNC_AUTO -> continutul scris de mana (ex. cardul Preturi) e neatins
    s = open(login_path, encoding="utf-8").read()
    bloc = "const GRUPE_FUNC = " + as_json(csv_path) + ";"
    s2, n = re.subn(r"(// <GRUPE_FUNC_AUTO>[^\n]*\n).*?(// </GRUPE_FUNC_AUTO>)",
                    lambda m: m.group(1) + bloc + "\n" + m.group(2), s, count=1, flags=re.S)
    assert n == 1, "ancore GRUPE_FUNC_AUTO gasite de %d ori" % n
    open(login_path, "w", encoding="utf-8").write(s2)

if __name__ == "__main__":
    import sys
    grupe = repartizeaza()
    print("TOTALURI:", {gr["titlu"]: len(gr["functii"]) for gr in grupe},
          "| total:", sum(len(gr["functii"]) for gr in grupe))
    if "--scrie" in sys.argv:
        scrie_login(); print("login.js: GRUPE_FUNC rescris")
