"""
core/vector_fiscal_api.py — vectorul fiscal al unei firme.
Cei 4 atribute din firma_profil (id=1 in schema tenant) care decid ce
declaratii datoreaza firma: regim_fiscal, platitor_tva, tip_decont, operatiuni_ic.

Fara ele, firma e neprocesabila (control fiscal = gri). Acest modul le
citeste si le scrie. Conexiunea vine deja pe schema tenant (search_path setat).

Valori acceptate de motor (control_fiscal_api.declaratii_datorate):
  regim_fiscal: "micro" (-> D100 trimestrial) | "profit" (-> D101 anual)
  tip_decont:   "lunar" | "trimestrial" (doar daca platitor_tva -> D300)
  platitor_tva: bool (-> D300)
  operatiuni_ic: bool (-> D390 lunar)
"""

from core.migrare_api import regim_contabil, tip_firma_nrm  # [regim] fapt UNIC + normalizare tip_firma (default 'srl')
from core import repo_firma_profil as _repo_fp  # [PIVOT 04.10.2026] jurnalul regimului de TVA
from core.common import tip_decont_lung  # [decont_lung] periodicitatea in forma lunga pt UI (seed legacy L/T)

_REGIMURI = ("micro", "profit", "nonprofit")   # [AC863] nonprofit = organizația fără scop patrimonial (CF art.15), D101 anual
_D112_PERIODICITATI = ("lunar", "trimestrial")
_DECONTURI = ("lunar", "trimestrial")


def citeste(conn_schema):
    """Intoarce vectorul curent al firmei (id=1) + flag 'completat'."""
    with conn_schema.cursor() as cur:
        cur.execute(
            "SELECT regim_fiscal, platitor_tva, tip_decont, operatiuni_ic, "
            "       nume, cui, inreg_art317, platitor_tva_anaf_inceput, tip_firma "
            "  FROM firma_profil WHERE id = 1")
        r = cur.fetchone()
    if not r:
        return {"ok": False, "cod": "FARA_PROFIL"}
    regim, tva, decont, ic, nume, cui, art317, tva_inceput, tip_firma = r
    # [regim] partida simpla (PFA/II/PFL) NU are regim micro/profit -> frontendul nu cere regimul acolo
    # (fapt UNIC: regim_contabil, aceeasi sursa ca la salveaza). Vezi DECIZII 23.07.
    partida_simpla = regim_contabil(tip_firma_nrm(tip_firma)) == "simpla"
    completat = bool(regim)  # regim_fiscal e obligatoriu -> daca exista, vectorul e setat
    # [lotul 10, deficiența 428] regimul TVA la încasare (CF art.282 alin.(3)): perioadele, perioada curentă, „se aplică azi”
    from core import regim_tva_incasare as _rti
    with conn_schema.cursor() as cur:
        tvai = _rti.stare(cur)
    # [AC851] data înregistrării art. 317 = începutul perioadei «317» în vigoare din vectorul fiscal; marcajul fără nicio perioadă = istoric
    # incomplet (se cere dovada datei). [AC863] opțiunea D112 (periodicitatea și data de început) din perioada «112».
    from core import vector_fiscal_perioade as _vp
    import datetime as _dtv
    with conn_schema.cursor() as cur:
        p317 = _vp.perioade(cur, None, "317")
        p112 = _vp.perioade(cur, None, "112")
        cur.execute("SELECT baza_contabila, data_infiintare FROM firma_profil WHERE id = 1")
        _bz = cur.fetchone()
        micro = _conditia_micro(cur, _dtv.date.today())
    deschisa = lambda per: next((p for p in reversed(per) if p[2] is None), per[-1] if per else None)   # noqa: E731
    d317, d112 = deschisa(p317), deschisa(p112)
    from core.plan_omfp import e_ong
    return {
        "ok": True,
        "nume": nume, "cui": cui,
        "art317_de_la": d317[1].isoformat() if d317 else None,
        "art317_istoric_incomplet": bool(art317) and not p317,
        "d112_periodicitate": (d112[0] if d112 else None), "d112_de_la": d112[1].isoformat() if d112 else None,
        "ong": e_ong(_bz[0] if _bz else None),
        "data_infiintare": _bz[1].isoformat() if _bz and _bz[1] else None,
        "conditie_micro": micro,
        "regim_fiscal": regim,
        "platitor_tva": bool(tva) if tva is not None else None,
        "tip_decont": tip_decont_lung(decont),  # [decont_lung] UI compara pe forma lunga; seed vechi are L/T
        # None = necompletat (nu False tacit) -> frontendul distinge "nesetat" de "Nu" (fara preselectie). Vezi DECIZII 23.07.
        "operatiuni_ic": bool(ic) if ic is not None else None,
        "inreg_art317": bool(art317) if art317 is not None else None,   # [lotul 07.10 B] None = neales (cerut la D301)
        # [tva_inceput] data inregistrarii in scopuri de TVA (fapt ANAF sau introdusa manual de contabil) ca
        # ISO 'YYYY-MM-DD' -> pre-populeaza formularul; motorul o foloseste ca margine pt D300/D394/D406.
        "tva_data_inceput": tva_inceput.isoformat() if tva_inceput else None,
        "partida_simpla": partida_simpla,
        "completat": completat,
        "tva_incasare": tvai,
    }


def _conditia_micro(cur, la_data):
    """[AC847] Condiția salariatului pentru regimul micro (CF art. 47 alin. (1) lit. g), art. 51 alin. (4)), din evidența firmei la `la_data`:
    salariații activi și normele lor (o normă = 8 ore pe zi; două jumătăți de normă fac o normă — echivalarea art. 51 alin. (4) lit. a)),
    plus salariul minim brut la data (pragul remunerației din contractul de mandat, art. 51 alin. (4) lit. b)). Numai citire."""
    from core import common as _c
    from decimal import ROUND_HALF_UP, Decimal as _D
    cur.execute("SELECT to_regclass('salariati')")
    if cur.fetchone()[0] is None:
        return {"salariati": 0, "norme": "0", "norma_intreaga": False}
    cur.execute("SELECT COALESCE(ore_zi, 8) FROM salariati WHERE (data_angajare IS NULL OR data_angajare <= %s) "
                "AND (data_incetare IS NULL OR data_incetare >= %s)", (la_data, la_data))
    ore = [_D(str(r[0] or 0)) for r in cur.fetchall()]
    total_ore = sum(ore, _D("0"))
    exact = total_ore / _D("8")
    norme = exact.quantize(_D("0.01"), rounding=ROUND_HALF_UP)
    if total_ore < 8 and norme >= 1:
        norme = exact   # Cifra afișată trebuie să explice de ce lipsește încă o fracțiune de normă.
    try:
        minim = str(_c.cota("salariu_minim", la_data)[0])
    except Exception:  # noqa: BLE001 — fără salariul minim la dată, ecranul nu afirmă pragul
        minim = None
    return {"salariati": len(ore), "norme": str(norme), "norma_intreaga": total_ore >= 8, "salariu_minim": minim, "la_data": la_data.isoformat()}


def _refuz_adunat(er):
    """[lotul 11, 440] {ok: False, cod / camp: ale primei, mesaj: toate (o singură = textul ei, ca înainte), erori_campuri: fiecare}."""
    from core.erori import ErorileFormularului as _Erori
    f = _Erori("Vectorul fiscal nu s-a salvat")
    for _cod, c, m in er:
        f.camp(c, m)
    d = f.detaliu()
    cod, prima, _m = next(iter(er))
    return {"ok": False, "cod": cod, "camp": prima, "mesaj": d["mesaj"], "erori_campuri": d["erori_campuri"]}


def salveaza(conn_schema, regim_fiscal, platitor_tva, tip_decont, operatiuni_ic,
             nume=None, cui=None, inreg_art317=None, tva_data_inceput=None, user_id=None,
             art317_de_la=None, d112_periodicitate=None, d112_de_la=None):  # [p83_upsert] UPSERT
    """Scrie vectorul. Valideaza valorile. Daca nu e platitor TVA, decontul devine NULL.
    Daca randul firma_profil (id=1) nu exista, il creeaza (nume+cui obligatorii la insert).
    [PIVOT DECIZII 04.10.2026] Schimbarea regimului de TVA (platitor_tva, tip_decont, inreg_art317) se jurnalizeaza cu
    `user_id`, in aceeasi tranzactie (`repo_firma_profil.jurnalizeaza_regim_tva`); fara utilizator nu se scrie."""
    regim_in = (regim_fiscal or "").strip().lower()

    # platitor_tva OBLIGATORIU (ca operatiuni_ic) - decide obligatia D300/D394. Fara default tacit:
    # None (necompletat) -> eroare, nu False. Altfel selectul fara optiune-placeholder din Date firma
    # trimitea "Nu" pe firma cu platitor_tva=NULL si se persista o alegere pe care contabilul n-a facut-o
    # (Regula 4). Vezi DECIZII 23.07 + DESIGN_SYSTEM cap.17; simetric cu operatiuni_ic de mai jos.
    # [lotul 11, deficiența 440, comanda Costin 11.1 pct.16: „toate erorile apar deodată, fiecare cu textul ei”] fiecare valoare se
    # verifică și se ADAUGĂ (cod, câmp, mesaj); refuzul pleacă o dată, cu toate (`_refuz_adunat`). Perioada închisă (starea evidenței)
    # și identitatea lipsă rămân refuzuri unice.
    er = []
    if platitor_tva is None:
        er.append(("TVA_LIPSA", "platitor_tva", "Înregistrată în scopuri de TVA: alege Da sau Nu (obligatoriu)."))
    tva = bool(platitor_tva)
    # Doar ONG-ul cu regim nonprofit și fără înregistrare TVA poate lăsa IC necompletat.
    # Norma contabilă vine din profilul de pe server, ca în citirea vectorului.
    if operatiuni_ic is None:
        ong_scutit = False
        if regim_in == "nonprofit" and platitor_tva is False and not inreg_art317 and not art317_de_la:
            from core.plan_omfp import e_ong
            with conn_schema.cursor() as cur:
                cur.execute("SELECT baza_contabila FROM firma_profil WHERE id = 1")
                profil = cur.fetchone()
            ong_scutit = bool(profil and e_ong(profil[0]))
        if not ong_scutit:
            er.append(("IC_LIPSA", "operatiuni_ic", "Operațiuni intracomunitare: alege Da sau Nu (obligatoriu)."))
    ic = bool(operatiuni_ic) if operatiuni_ic is not None else None
    # [art.317] inregistrare speciala scopuri TVA (art. 317 CF). [lotul 07.10 B] None = neales: rămâne nul și se cere la prima
    # folosire (D301 pers_inreg) — nu devine „Nu” la salvarea vectorului
    art317 = bool(inreg_art317) if inreg_art317 is not None else None

    # [tva_inceput] data inregistrarii in scopuri de TVA (de pe certificatul ANAF). Are sens DOAR la platitor
    # (la neplatitor -> NULL, nu se stocheaza). Accepta ISO 'YYYY-MM-DD' sau None; format invalid -> eroare
    # explicita (nu stocam gunoi si nu ghicim).
    tva_inceput = None
    if tva:
        _di = tva_data_inceput.strip() if isinstance(tva_data_inceput, str) else tva_data_inceput
        if _di:
            import datetime as _dt
            try:
                tva_inceput = _dt.date.fromisoformat(_di).isoformat()
            except (ValueError, TypeError):
                er.append(("TVA_INCEPUT_INVALID", "tva_data_inceput",
                           "Data înregistrării în scopuri de TVA trebuie în formatul AAAA-LL-ZZ (ex. 2020-01-15)."))

    decont = (tip_decont or "").strip().lower()
    if tva:
        if decont not in _DECONTURI:
            er.append(("DECONT_INVALID", "tip_decont",
                       "Periodicitate decont TVA: alege Lunar sau Trimestrial (obligatoriu la plătitor de TVA)."))
    else:
        decont = None

    with conn_schema.cursor() as cur:
        # tip_firma se citeste SERVER-SIDE din firma_profil (NU vine din client). Rand absent -> INSERT
        # cu default 'srl' (partida dubla).
        cur.execute("SELECT tip_firma FROM firma_profil WHERE id = 1")
        _r = cur.fetchone()
        exista = _r is not None
        tip_firma = tip_firma_nrm(_r[0] if exista else None)   # default 'srl' -> primitiva, nu literal inline
        # regim CIT dupa MODUL de contabilitate (partida simpla/dubla), nu dupa ce trimite clientul:
        if regim_contabil(tip_firma) == "simpla":
            # PFA/II/PFL n-are regim CIT (impozit pe venit prin D212). Gol -> NULL valid; valoare ne-goala
            # -> eroare explicita (nu stocam micro/profit inexistent la partida simpla). Vezi DECIZII 23.07.
            if regim_in:
                er.append(("REGIM_LA_PARTIDA_SIMPLA", "regim_fiscal",
                           "Firmă în partidă simplă (PFA/II/PFL) — nu are regim micro/profit; lasă regimul gol."))
            regim = None
        else:
            if regim_in not in _REGIMURI:
                er.append(("REGIM_INVALID", "regim_fiscal", "Regim fiscal: alege microîntreprindere, impozit pe profit sau organizație nonprofit (obligatoriu)."))
            regim = regim_in
        # [AC863] opțiunea D112 se salvează cu data ei de început (amândouă sau niciuna)
        _p112 = (d112_periodicitate or "").strip().lower() or None
        if _p112 is not None and _p112 not in _D112_PERIODICITATI:
            er.append(("D112_PERIODICITATE", "d112_periodicitate", "Periodicitatea D112: alege lunar sau trimestrial."))
        if bool(_p112) != bool(str(d112_de_la or "").strip()):
            er.append(("D112_DE_LA", "d112_de_la" if _p112 else "d112_periodicitate",
                       "Opțiunea D112 se salvează cu periodicitatea și cu data de la care se aplică (amândouă)."))
        if er:
            return _refuz_adunat(er)
        if exista:
            # [R46, 26.08.2026] Vectorul DECIDE ce declaratii se datoreaza. Peste o perioada
            # inchisa nu se schimba: ar rescrie ce s-a datorat pentru luni deja depuse. Calea
            # ramane deschisa — redeschide perioada, schimba, inchide la loc.
            # [05.10.2026] Poarta e pentru o SCHIMBARE: o salvare cu aceleași valori (Date firmă trimite vectorul la fiecare
            # salvare) nu rescrie nimic și nu se refuză.
            cur.execute("SELECT regim_fiscal, platitor_tva, tip_decont, operatiuni_ic, inreg_art317, "
                        "platitor_tva_anaf_inceput FROM firma_profil WHERE id = 1")
            _a = cur.fetchone()
            _norm = lambda r: (r[0] or None, bool(r[1]), tip_decont_lung(r[2]) or (r[2] or None), bool(r[3]), bool(r[4]),
                               str(r[5])[:10] if r[5] else None)
            if _norm(_a) != _norm((regim, tva, decont, ic, art317, tva_inceput)):
                from core import firma_profil_api as _fpa
                try:
                    _fpa.cere_perioade_deschise(conn_schema, "Vectorul fiscal")
                except ValueError as _e:
                    return {"ok": False, "cod": "PESTE_PERIOADA_INCHISA", "mesaj": str(_e)}
            vechi = _repo_fp.regim_tva_pentru_schimbare(cur)
            cur.execute(
                "UPDATE firma_profil "
                "   SET regim_fiscal = %s, platitor_tva = %s, "
                "       tip_decont = %s, operatiuni_ic = %s, inreg_art317 = %s, "
                "       platitor_tva_anaf_inceput = %s "
                " WHERE id = 1",
                (regim, tva, decont, ic, art317, tva_inceput))
            _repo_fp.jurnalizeaza_regim_tva(cur, vechi, {"platitor_tva": tva, "tip_decont": decont,
                                                         "inreg_art317": art317}, user_id)
        else:
            from core import cui_forma as _cf
            if not nume or not cui:
                return {"ok": False, "cod": "FARA_IDENTITATE",
                        "mesaj": "Firma nu are încă datele de identificare (denumire și CUI) — completează-le înainte de a salva vectorul fiscal."}
            cur.execute(
                "INSERT INTO firma_profil (id, nume, cui, regim_fiscal, platitor_tva, tip_decont, operatiuni_ic, inreg_art317, platitor_tva_anaf_inceput) "
                "VALUES (1, %s, %s, %s, %s, %s, %s, %s, %s)",
                (nume, _cf.stocare(cui), regim, tva, decont, ic, art317, tva_inceput))   # [lotul 11, decizia 10.3] fără „RO” / spații
            # prima salvare a vectorului pe o firmă fără profil: jurnalizată cu vechiul gol (consecința 1 a pivotului)
            _repo_fp.jurnalizeaza_regim_tva(cur, None, {"platitor_tva": tva, "tip_decont": decont,
                                                        "inreg_art317": art317}, user_id)
        # [AC851] data înregistrării art. 317 (de pe documentul ANAF): perioada «317» a vectorului, citită de D301 și D390 la data operației
        # [AC863] opțiunea D112: perioada «112» cu periodicitatea aleasă (art. 147 alin. (4)–(5), (8))
        from core import vector_fiscal_perioade as _vp
        if art317 and str(art317_de_la or "").strip():
            _vp.seteaza_inceput(cur, None, "317", None, art317_de_la, user_id)
        if _p112:
            _vp.seteaza_inceput(cur, None, "112", _p112, d112_de_la, user_id)
    return {"ok": True, "regim_fiscal": regim, "platitor_tva": tva,
            "tip_decont": decont, "operatiuni_ic": ic, "inreg_art317": art317,
            "tva_data_inceput": tva_inceput}
