# stat_plata_api.py - Stat de plata lunar + fluturas PDF.
from core.common import Perioada  # [D1, lotul 07.10] d112.pull/genereaza(conn, schema, perioada)
from datetime import date
from io import BytesIO
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from core.pdf_fonturi import init_fonturi, font
from core import pontaj as _pontaj
from core import perioada as _per
from core import salarizare
from core import scadente as _scad
from core import beneficii_api as _ben
from core import common as _common
from decimal import Decimal as _Dec, ROUND_HALF_UP as _HALF_UP

def stat_plata(conn, schema, an, luna):
    """Calcul salarii pentru toti salariatii activi, la data de referinta (an, luna)."""
    from core import d112 as _d112   # [retest 08.10 pct.2] baza CAM pe salariat = definiția D112 (import local: d112 e mare)
    ref = date(an, luna, 1)
    with conn.cursor() as cur:
        cur.execute(f"""
            SELECT id, nume, prenume, cnp, persoane_intretinere, part_time, ore_zi,
                   tichet_masa_valoare, iban, cor, data_angajare, data_incetare,
                   data_nastere, copii_scolarizati, declaratie_copii, functie_baza,
                   scutit_contrib_minim, de_verificat
            FROM {schema}.salariati
            WHERE (data_incetare IS NULL OR data_incetare >= %s)
              AND (data_angajare IS NULL OR data_angajare < (%s::date + INTERVAL '1 month'))
            ORDER BY nume, prenume
        """, (date(an, luna, 1), date(an, luna, 1)))
        randuri = cur.fetchall()
    # CM-uri pe luna
    with conn.cursor() as cur:
        cur.execute(f"""
            SELECT salariat_id, COALESCE(SUM(zile),0), COALESCE(SUM(net),0), COALESCE(SUM(brut_ang+brut_fnuass),0),
                   COALESCE(SUM(brut_ang),0), COALESCE(SUM(ROUND(COALESCE(brut_ang,0))),0),
                   COALESCE(SUM(cas),0), COALESCE(SUM(cass),0), COALESCE(SUM(impozit),0)
            FROM {schema}.concedii_medicale WHERE an = %s AND luna = %s GROUP BY salariat_id
        """, (an, luna))
        # [482] `brut_ang_leu`: partea angajatorului, la leu PE CERTIFICAT (ROUND pe numeric pozitiv = rotunjire aritmetică), ca în D112
        # (`cm_ang = Σ _d112int(brut_ang)`) — intră în baza CAM a salariatului (CF art.220^4 alin.(1) + art.220^5, vezi `d112`)
        cm = {r[0]: {"zile": int(r[1]), "net": float(r[2]), "brut": float(r[3]), "brut_ang": float(r[4]), "brut_ang_leu": int(r[5]),
                  "cas": float(r[6]), "cass": float(r[7]), "impozit": float(r[8])}
              for r in cur.fetchall()}
    # [482] certificatele lunii, pe salariat (cod + părțile indemnizației): indemnizația impozabilă intră în deducerea personală
    with conn.cursor() as cur:
        cur.execute(f"SELECT salariat_id, cod, brut_ang, brut_fnuass FROM {schema}.concedii_medicale WHERE an = %s AND luna = %s "
                    f"ORDER BY id", (an, luna))
        cm_cert = {}
        for _sid, _cod, _ba, _bf in cur.fetchall():
            cm_cert.setdefault(_sid, []).append({"cod": _cod, "brut_ang": _ba, "brut_fnuass": _bf})
    # [lot 19 pct.4c] suspendările (CFP / suspendare) ale fiecărui salariat — afișate și editate din rândul statului
    with conn.cursor() as cur:
        cur.execute(f"SELECT salariat_id, data_inceput, data_sfarsit, tip, temei FROM {schema}.suspendari_contract "
                    f"ORDER BY salariat_id, data_inceput")
        susp_toate = {}
        for _sid, _a, _b, _tip, _tm in cur.fetchall():
            susp_toate.setdefault(_sid, []).append({"data_inceput": _a.isoformat(), "data_sfarsit": _b.isoformat(),
                                                    "tip": _tip, "temei": _tm or ""})
    # [F133 Faza 2a] tichete de vacanta acordate in luna (one-off, din beneficii_lunare)
    vac_luna = _ben.lista_luna(conn, schema, an, luna, "vacanta")
    cult_luna = _ben.lista_luna(conn, schema, an, luna, "cultural")  # [tichete culturale]
    cresa_luna = _ben.lista_luna(conn, schema, an, luna, "cresa")  # [tichete de cresa]
    plafon_vac_an = 6 * float(_common.cota("salariu_minim", ref)[0])  # 6 salarii minime/an
    # [F133 Faza 2b1] tichete cadou acordate in luna: NEIMPOZABIL (nu atinge calcul_salariu/D112).
    # total/salariat (SUM evenimente) + flag taxabil (>300 sau eveniment nelegal -> semnal, tratare la 2b2).
    cadou_luna = _ben.lista_luna(conn, schema, an, luna, "cadou")
    cadou_det = _ben.cadou_detalii_luna(conn, schema, an, luna)
    # [S1] elementele variabile ale lunii (prime, sporuri, ore suplimentare) — aceeași citire ca D112 (`d112.pull`)
    from core import elemente_salariale as _es
    elem_luna = _es.lista_luna(conn, schema, an, luna)
    # [lotul 13, 670 b] excedentul de diurnă al lunii (venit asimilat salariilor, CF art.76 alin.(2) lit.k) — aceeași citire ca D112
    from core import diurna_salariat as _dsal
    with conn.cursor() as _cdz:
        diurna_luna = _dsal.excedente_luna(_cdz, schema, an, luna)
    # [S1, aceeași clasă — găsită comparând argumentele celor trei apelanți] partea TAXABILĂ a cadoului intră în calcul ca în
    # D112 (`d112.pull`) și în notă: statul n-o trecea, deci fluturașul și declarația difereau la un cadou taxabil
    cadou_tax_luna = _ben.cadou_taxabil_luna(conn, schema, an, luna)
    stat = []
    import calendar as _cal
    from core import salariu_istoric as _si  # salariul contractual DATE-AWARE (sursa unica: salariu_istoric)
    _ultima_luna = date(an, luna, _cal.monthrange(an, luna)[1])
    # [#1/#3] pontajul lunii confirmat? o singura interogare (nu per-salariat).
    _pontaj_confirmat = _per.e_confirmat(conn, schema, an, luna, "pontaj")["confirmat"]
    _cs_sal = conn.cursor()
    for (sid, nume, prenume, cnp, pers, part_time, ore_zi, tichet_val, iban, cor, data_ang, data_inc,
         data_nastere, copii_scolarizati, declaratie_copii, functie_baza, scutit, de_verificat) in randuri:
        brut = _si.salariu_la(_cs_sal, schema, sid, _ultima_luna)  # salariul contractual din istoric
        # [lot 19 pct.4c] prezența în contract în lună: angajare/încetare, CFP/suspendare, schimbare de salariu.
        # Codul muncii art.159 alin.(1) + art.49 alin.(2); brutul cuvenit = Σ salariul zilei / zile lucrătoare.
        _susp = _si.suspendari_luna(_cs_sal, schema, sid, an, luna)
        _za = len(_si.zile_active(an, luna, data_ang, data_inc, _susp))
        _brut_cuv = float(_si.brut_cuvenit(_cs_sal, schema, sid, an, luna, data_ang, data_inc, _susp))
        _zlm, _zll = _si.zile_la_minim(_cs_sal, schema, sid, an, luna, data_ang, data_inc, _susp)
        _fac_prorata = (_zlm / _zll) if _zll else 0.0  # lit.a): zile ACTIVE si LA MINIM
        c_cm = cm.get(sid)
        _tarif = _es.tarif_orar(_cs_sal, schema, sid, an, luna)   # [679] sursa unică a tarifului orar (orele suplimentare)
        # zile lucratoare FARA sarbatori (OUG 158/2005 art.10) - numitorul proratarii CM
        zile_luna = _scad.zile_lucratoare_luna(an, luna)
        cm_zile = c_cm["zile"] if (c_cm and c_cm["zile"] > 0) else 0
        # [D2 02.08] tichete de masa pe zile EFECTIV lucrate (HG 1045/2018 art.10(3)): zile lucratoare
        # - CM (evidenta) - CO/delegatie/absente/invoire (pontaj). Reversarea decuplarii 20.07 (DECIZII 02.08).
        # [D2/cap.23 + #1/#3] tichetele cer pontaj CONFIRMAT. NU mai blocheaza TOT statul (deadlock: statul
        # murea la HTTP 423 -> ecranul cu butonul Pontaj devenea inaccesibil -> pontajul nu se mai putea confirma).
        # Per-salariat: cand pontajul lunii nu e confirmat, randul se calculeaza cu tichete=0 + flag
        # pontaj_neconfirmat (tichetele raman blocate pana la confirmarea pontajului). HG 1045/2018 art.10(3).
        _pontaj_neconf = float(tichet_val or 0) > 0 and not _pontaj_confirmat
        _tichet_val = 0.0 if _pontaj_neconf else float(tichet_val or 0)
        # [lotul 13, 671] zilele lunii din sursa unică (fișa, certificatele, suspendările, pontajul) — aceleași ca D112 și pontajul
        _grila = _pontaj.zilele_lunii(conn, schema, sid, an, luna)
        _fara_tichet = _pontaj.fara_tichet(_grila) if _tichet_val > 0 else 0
        # [lot 19 pct.4c] tichetele pe zilele ACTIVE ale contractului (nu pe toată luna): HG 1045/2018 art.10(3)
        tichet_zile = max(_za - cm_zile - _fara_tichet, 0)
        # CM pe zile din contract: brutul cuvenit (prezența) minus zilele de CM la salariul mediu zilnic al prezenței.
        # Lună întreagă fără schimbare: _brut_cuv = brut și _za = zile_luna -> exact formula de dinainte.
        if cm_zile > 0:
            brut_lucrat = (_brut_cuv * max(_za - cm_zile, 0) / _za) if _za else 0.0
        else:
            brut_lucrat = _brut_cuv
        vac = vac_luna.get(sid, 0)  # [F133 Faza 2a] tichete vacanta acordate in luna
        cult = cult_luna.get(sid, 0)  # [tichete culturale] acordate in luna (lunar + ocazional)
        cresa = cresa_luna.get(sid, 0)  # [tichete de cresa] acordate in luna
        # [D3 02.08] exces vacanta peste plafonul anual (6 sm) -> venit salarial in brut (cumulat an)
        _cum_c3 = float(_ben.total_an(conn, schema, sid, an, "vacanta", pana_luna=luna) or 0)
        _cum_a3 = float(_ben.total_an(conn, schema, sid, an, "vacanta", pana_luna=luna - 1) or 0) if luna > 1 else 0.0
        _exces_v3 = _ben.exces_vacanta_luna(_cum_c3, _cum_a3, plafon_vac_an)
        calc = salarizare.calcul_salariu(brut_lucrat, persoane=pers or 0, la_data=ref,
                                         functie_baza=bool(functie_baza),   # [3c] CF art.77(1): deducere NUMAI la functia de baza
                                         norma_intreaga=not part_time,
                                         venit_brut_total=float(brut or 0),
                                         data_angajare=data_ang,
                                         data_incetare=data_inc,
                                         facilitate_prorata=_fac_prorata,
                                         tichet_valoare=_tichet_val, tichet_zile=tichet_zile,
                                         tichet_vacanta=max(float(vac or 0) - _exces_v3, 0.0),
                                         tichet_vacanta_exces=_exces_v3,
                                         tichet_cultural=float(cult or 0),
                                         tichet_cresa=float(cresa or 0),
                                         sub_26=salarizare.sub_26_la(data_nastere, ref),   # [deducere suplimentara]
                                         copii_scoala=(int(copii_scolarizati or 0) if declaratie_copii else 0),
                                         declaratie_copii=bool(declaratie_copii),
                                         suspendari=_susp,
                                         # [S1] elementele variabile + indemnizația CM (venitul realizat al facilității)
                                         elemente_variabile=_es.total(elem_luna.get(sid)),
                                         cadou_taxabil=float(cadou_tax_luna.get(sid, 0) or 0),
                                         venit_cm=(c_cm["brut"] if c_cm else 0),
                                         # [lotul 11, C99] zilele de CM nu sunt zile active pentru contribuția minimă (Codul muncii
                                         # art.50 lit.b), iar salariatul scutit nu o datorează — aceleași intrări ca `d112.pull`
                                         zile_cm=cm_zile, exceptat_suprataxare=bool(scutit),
                                         # [482] indemnizația CM impozabilă în deducerea personală (CF art.76 alin.(1), art.77)
                                         cm_impozabil=salarizare.cm_impozabil_luna(cm_cert.get(sid) if cm_zile > 0 else None, ref),
                                         # [670 b] excedentul de diurnă: în brut și baze, nu în net (plătit prin decont)
                                         exces_diurna=_dsal.total(diurna_luna.get(sid)))
        # semnal la depasirea plafonului anual de vacanta (6 sal.minime) - cumulat pana la luna curenta
        vac_an = _ben.total_an(conn, schema, sid, an, "vacanta", pana_luna=luna) if vac else 0
        cadou = cadou_luna.get(sid, 0)  # [F133 Faza 2b1] total cadou (neimpozabil in 2b1)
        cadou_taxabil = any(d["taxabil"] for d in cadou_det.get(sid, []))  # >300 sau nelegal
        stat.append({
            "id": sid,
            "nume": f"{nume or ''} {prenume or ''}".strip(),
            # [front_e] campuri de identitate/contract pt corectie din UI (backend le accepta deja via SalariatEdit)
            "nume_ed": nume, "prenume_ed": prenume, "cnp": cnp,
            "tip_norma": ("partiala" if part_time else "intreaga"),
            "data_angajare": data_ang.isoformat() if data_ang else None, "ore_zi": ore_zi,
            "brut": float(calc["brut"]), "cas": float(calc["cas"]),
            # [S1] compoziția brutului: salariul de bază lucrat + fiecare element variabil, distinct (fluturaș, stat)
            "brut_baza_lucrat": round(float(brut_lucrat), 2),  # round-ok: sumă / diferență de valori care au deja bani: curăță zgomotul float, nu întâlnește ,xx5
            # [679] rândurile de ore suplimentare cu tariful orar și sporul afișate (calculul sumei, nu numai suma)
            "elemente": _es.cu_calculul(elem_luna.get(sid, []), _tarif),
            "elemente_variabile": float(calc.get("elemente_variabile", 0)),
            # [lot 19 pct.4c] transparența proratării: salariul din contract și zilele lucrătoare active din lună
            "brut_contractual": float(brut or 0), "zile_active": _za,
            "suspendari": susp_toate.get(sid, []),
            "cass": float(calc["cass"]), "impozit": float(calc["impozit"]),
            "deducere": float(calc["deducere"]["total"]),
            # [deducere_desfacuta 22.08.2026] componentele, ca fluturasul sa poata NUMI
            # fiecare rand. `deducere` ramane TOTALUL: d112 raporteaza totalul, nu se atinge.
            "deducere_baza": float(calc["deducere"]["baza"]),
            "deducere_tineri": float(calc["deducere"]["tineri"]),
            "deducere_copii": float(calc["deducere"]["copii"]),
            "net": float(calc["net"]), "cam": float(calc["cam"]),
            "cas_suprataxa": float(calc.get("cas_suprataxa", 0)),
            "cass_suprataxa": float(calc.get("cass_suprataxa", 0)),
            "tichete_nominal": float(calc.get("tichete_nominal", 0)),
            "tichete_zile": tichet_zile if _tichet_val > 0 else 0,
            "pontaj_neconfirmat": bool(_pontaj_neconf),  # [#1/#3] tichete blocate pana la confirmarea pontajului
            # [decizia Costin 14.10.2026 pct.3–4] câmpurile importate fără valoare, încă neconfirmate: statul arată avertismentul
            # (deducerea personală / contribuția minimă pot fi greșite) până când contabilul le salvează pe salariat
            "de_verificat": list(de_verificat or []),
            "persoane_intretinere": int(pers or 0), "scutit_contrib_minim": bool(scutit),
            # [lotul 13, 675] setările din care se calculează statul, la vedere în fereastra salariatului („Din ce se calculează”)
            "functie_baza": functie_baza if functie_baza is None else bool(functie_baza),
            "data_nastere": data_nastere.isoformat() if data_nastere else None,
            "copii_scolarizati": int(copii_scolarizati or 0),
            "declaratie_copii": declaratie_copii if declaratie_copii is None else bool(declaratie_copii),
            "tichet_masa_valoare": float(tichet_val or 0),  # valoarea configurata (chiar daca blocata luna asta)
            "tichete_vacanta": float(calc.get("tichete_vacanta", 0)),
            "vacanta_peste_plafon": bool(vac and vac_an > plafon_vac_an),
            "cadou": float(cadou or 0),  # [F133 Faza 2b1] neimpozabil, primit pe card
            "tichete_cultural": float(calc.get("tichete_cultural", 0)),  # [tichete culturale] impozit only, pe card
            "tichete_cresa": float(calc.get("tichete_cresa", 0)),  # [tichete de cresa] impozit only, pe card
            "cadou_taxabil": bool(cadou_taxabil),  # semnal: >300 sau eveniment nelegal (2b2)
            "iban": (iban or "").strip(),  # [F134] cont beneficiar pt plata pe card ('' = lipsa -> semnal)
            "cor": (cor or "").strip(),  # [F137] cod ocupatie COR ('' = lipsa -> semnal, necesar REGES)
            "data_incetare": (str(data_inc) if data_inc else ""),  # PASUL 1: data incetarii contractului (gol = activ)
            "cass_tichete": float(calc.get("cass_tichete", 0)),
            "impozit_tichete": float(calc.get("impozit_tichete", 0)),
            # [F133] pt afisaj transparent: impozit salariu (fara tichete), retinerea pe tichete,
            # valoarea totala a tichetelor si totalul disponibil (cash net + tichete pe card separat).
            "impozit_salariu": float(calc["impozit"]) - float(calc.get("impozit_tichete", 0)),
            "retinut_tichete": float(calc.get("cass_tichete", 0)) + float(calc.get("impozit_tichete", 0)),
            "valoare_tichete": float(calc.get("tichete_nominal", 0)) + float(calc.get("tichete_vacanta", 0)) + float(cadou or 0) + float(calc.get("tichete_cultural", 0)) + float(calc.get("tichete_cresa", 0)),
            "cost": float(calc["cost_angajator"]),
            # [deficiența 411] costul angajatorului cuprinde și indemnizația CM suportată de el (primele zile, OUG 158/2005 art.12
            # alin.(1)); partea FNUASS nu e costul lui (se recuperează)
            "cm_brut_ang": c_cm["brut_ang"] if c_cm else 0.0,
            # [411] completate de `_cu_de_plata`, după împărțirea CAM-ului și după reținerile CM declarate (`stat_final`)
            "cost_total": None, "net_de_plata": None, "total_disponibil": None,
            "cm_zile": cm_zile,
            # [lotul 13, 671 / 677] zilele lunii, din aceeași sursă ca pontajul și D112: lucrătoare din lună, lucrate (cele ale
            # contractului, fără concediul medical — numărul de pe certificat, ca proratarea) și semnele lunii
            "zile_lucratoare_luna": zile_luna,
            "zile_lucrate": max(_za - cm_zile, 0),
            "pontaj": {k: int((_grila or {}).get("rezumat", {}).get(k, 0)) for k in
                       ("concediu_odihna", "delegatie", "absent_motivat", "absent_nemotivat", "invoire", "cfp", "suspendare",
                        "cm_fara_certificat")},
            "regula_pontaj": _pontaj.REGULA_PONTAJ,
            # [670 b] excedentul de diurnă al lunii (venit salarial plătit prin decont), cu deconturile din care vine
            "exces_diurna": float(calc.get("exces_diurna", 0)),
            "diurne": [{"suma": float(x["suma"]), "descriere": x["descriere"], "referinta": x["referinta"]}
                       for x in diurna_luna.get(sid, [])],
            "cm_brut": c_cm["brut"] if c_cm else 0,
            # [salariu_edit] baza contractuala (salariu_istoric) lipsa/0 -> statul e incoerent
            # (net 0 dar apare cost din suprataxa sub-minim); se SEMNALEAZA, nu se afiseaza tacit (MEMORY §13).
            "baza_lipsa": float(brut or 0) <= 0,
            "salariu_baza": float(brut or 0),  # [salariu_edit] baza contractuala (istoric), pt pre-completarea editarii
            # [deficiența 413] tariful orar al salariului de bază: salariul / orele normei lunii (zile lucrătoare × ore pe zi) — din el
            # ecranul propune suma orelor suplimentare (Codul muncii art.123 alin.(2): sporul, „din salariul de bază”)
            # [679] din `elemente_salariale.tarif_orar` — același din care serverul calculează suma orelor suplimentare
            "tarif_orar": float(_tarif.quantize(_Dec("0.0001"), rounding=_HALF_UP)) if _tarif is not None else None,
            # [stat_emis 21.08.2026] doua campuri pe care fluturasul si le recalcula singur, cu alte
            # intrari. Acum le ia de aici: statul e sursa unica a cifrelor de pe fluturas.
            "facilitate": float(calc.get("facilitate", 0)),
            "cm_net": float(c_cm["net"]) if c_cm else 0.0,
            # [482, lotul 12: „rețineri din CM neafișate”] reținerile din indemnizația CM, pe fel — ale certificatului (`taxe_cm`), iar după
            # `stat_final`, cele DECLARATE (D112). Indemnizația netă = brută − ele, iar compoziția le arată pe rând.
            "cm_cas": c_cm["cas"] if c_cm else 0.0,
            "cm_cass": c_cm["cass"] if c_cm else 0.0,
            "cm_impozit": c_cm["impozit"] if c_cm else 0.0,
            # baza CAM a salariatului, exact ca D112: bazac = brut realizat + veniturile adăugate - facilitate, fiecare la leu -
            # cheie interna, consumata de `_imparte_cam` mai jos. [retest 08.10 pct.2] Veniturile adăugate vin din definiția
            # UNICĂ a D112 (`d112._venituri_adaugate`: exces de tichete de vacanță, cadou taxabil, elemente variabile); forma
            # veche le aduna de mână și uita elementele variabile (Popescu F5 10/2026: CAM 147 pe 6.545,45, cost 7.192,45, deși
            # nota și D112 aveau CAM-ul pe total cu prima).
            "_bazac": max(int(_leu(brut_lucrat)) + _d112._venituri_adaugate({
                              "exces_vacanta": calc.get("tichete_vacanta_exces", 0), "e83_cadou": calc.get("tichete_cadou", 0),
                              "elemente_variabile": calc.get("elemente_variabile", 0), "exces_diurna": calc.get("exces_diurna", 0)})
                          - int(_leu(calc.get("facilitate", 0))), 0)
                      # [482, lotul 12] + indemnizația CM suportată de angajator (OUG 158/2005 art.12 lit.A): baza CAM din D112 (B4_14)
                      + (c_cm["brut_ang_leu"] if (c_cm and cm_zile > 0) else 0),
        })
    _cs_sal.close()
    _imparte_cam(stat, ref)
    for r in stat:
        _cu_de_plata(r)
        r["semne"] = semnele_lunii(r)
    return stat


def semnele_lunii(r):
    """[lotul 13, 677] Semnele lunii pe rândul salariatului (statul de plată, tabelul compact): concediul medical, concediul / suspendarea
    și ce e „de verificat”, fiecare cu motivul (afișat la trecerea cu mouse-ul). Din câmpurile rândului; nu calculează nimic."""
    out = []
    pj = r.get("pontaj") or {}
    if int(r.get("cm_zile") or 0):
        out.append({"cod": "cm", "text": "CM", "titlu": _common.cate(int(r["cm_zile"]), "zi", "zile") + " de concediu medical"})
    if pj.get("concediu_odihna"):
        out.append({"cod": "concediu", "text": "concediu",
                    "titlu": _common.cate(pj["concediu_odihna"], "zi", "zile") + " de concediu de odihnă (pontaj)"})
    if pj.get("cfp") or pj.get("suspendare"):
        out.append({"cod": "suspendare", "text": "suspendare",
                    "titlu": _common.cate(pj.get("cfp", 0) + pj.get("suspendare", 0), "zi", "zile") + " fără plată (Suspendare / CFP)"})
    # [17.5-A4, AC735] normă întreagă cu salariul de bază sub salariul minim: contribuțiile se datorează la baza minimă (CF art.146 alin.(5^6),
    # art.168 alin.(6^1); OUG 89/2025 art.III alin.(5) lit.b)), diferența o plătește angajatorul. Semn propriu, distinct de „de verificat”.
    _sub_minim = float(r.get("cas_suprataxa") or 0) + float(r.get("cass_suprataxa") or 0)
    if r.get("tip_norma") == "intreaga" and _sub_minim > 0:
        from core.pdf_util import bani as _bani
        out.append({"cod": "sub_minim", "text": "sub minim",
                    "titlu": "Normă întreagă cu salariul de bază %s sub salariul minim: CAS și CASS se datorează la baza minimă, diferența de "
                             "%s o plătește angajatorul. Verifică salariul din contract." % (_bani(r.get("salariu_baza") or r.get("brut") or 0, "lei"),
                                                                                           _bani(_sub_minim, "lei"))})
    motive = []
    if r.get("baza_lipsa"):
        motive.append("salariul de bază lipsește")
    if r.get("de_verificat"):
        motive.append("date importate de confirmat")
    if pj.get("cm_fara_certificat"):
        motive.append("zile de concediu medical fără certificat în pontaj")
    if r.get("pontaj_neconfirmat"):
        motive.append("tichetele așteaptă confirmarea pontajului")
    if r.get("vacanta_peste_plafon"):
        motive.append("tichetele de vacanță depășesc plafonul anual")
    if r.get("cadou_taxabil"):
        motive.append("cadoul e taxabil")
    if motive:
        out.append({"cod": "verifica", "text": "de verificat", "titlu": "; ".join(motive)})
    return out


def de_plata(r):
    """[deficiența 411, PRIORITAR] Netul care ajunge la salariat în luna asta: salariul net + indemnizația CM netă — aceeași sumă ca
    fișierul de plată (`plata_salarii`, OUG 158/2005 art.36 alin.(3) lit.a): „Plata indemnizațiilor se face lunar de către: a)
    angajator, cel mai târziu odată cu lichidarea drepturilor salariale pe luna respectivă”). Pe două conturi (421 / 423), o singură
    sumă pe fluturaș."""
    from decimal import Decimal as _D
    return _D(str(r.get("net") or 0)) + _D(str(r.get("cm_net") or 0))


def _cu_de_plata(r):
    """Câmpurile afișate din `de_plata`: netul de plată, totalul disponibil (net de plată + tichetele pe card) și costul total al
    angajatorului (cu partea lui din indemnizația CM)."""
    r["net_de_plata"] = float(de_plata(r))
    r["total_disponibil"] = r["net_de_plata"] + float(r.get("valoare_tichete") or 0)
    r["cost_total"] = float(r.get("cost") or 0) + float(r.get("cm_brut_ang") or 0)
    return r


def _leu(x):
    from decimal import Decimal as _D
    from core.numere import leu_aritmetic
    return leu_aritmetic(_D(str(x)))


def _imparte_cam(stat, ref):
    """CAM-ul de pe cartele = CAM-ul DECLARAT, impartit pe salariati (comanda Costin 06.10.2026 pct.11: „CAM 259,77 pe
    cartele vs 260 în notă”; costul angajatorului de pe fluturas iese din aceleasi sume ca D112).

    D112 nu are CAM pe salariat: il declara o data, pe TOTAL (cod 480 = ROUND(Σ bazac x 2,25%), aritmetic). Cartela il
    arata pe salariat, deci il IMPARTE: fiecare primeste partea intreaga din bazac x cota, iar leii ramasi pana la total
    merg, cate unul, la cele mai mari fractiuni (metoda resturilor celor mai mari; egalitate -> ordinea statului).
    INTERPRETARE CU TEMEI (DECIZII 06.10.2026 pct.11): legea nu imparte CAM-ul pe salariat; alternativa respinsa - CAM cu
    bani pe salariat si o linie de rotunjire separata - lasa suma cartelelor diferita de D112 si de nota."""
    from decimal import Decimal as _D
    from core.numere import leu_aritmetic
    cota = _D(str(_common.cota("cam", ref)[0]))
    brute = [_D(r["_bazac"]) * cota for r in stat]
    total = int(leu_aritmetic(sum(brute, _D(0))))
    parti = [int(x) for x in brute]   # partea intreaga (valori >= 0)
    rest = total - sum(parti)
    ordine = sorted(range(len(stat)), key=lambda i: (-(brute[i] - parti[i]), i))
    for i in ordine[:max(rest, 0)]:
        parti[i] += 1
    for r, cam in zip(stat, parti):
        r["cost"] = round(r["cost"] - r["cam"] + cam, 2)  # round-ok: sumă / diferență de valori care au deja bani: curăță zgomotul float, nu întâlnește ,xx5
        r["cam"] = float(cam)
        del r["_bazac"]

def stat_final(conn, schema, an, luna):
    """`_stat_final_cifre` (mai jos) + compoziția netului pe trei coloane, pentru fereastra salariatului (677). Compoziția nu
    calculează nimic: așază câmpurile rândului (`compozitie_coloane`)."""
    stat = _stat_final_cifre(conn, schema, an, luna)
    for r in stat:
        r["compozitie_coloane"] = compozitie_coloane(r)
    return stat


def _stat_final_cifre(conn, schema, an, luna):
    """Statul de plată AȘA CUM SE PLĂTEȘTE ȘI SE TIPĂREȘTE: `stat_plata` + indemnizația de concediu medical cu reținerile
    DECLARATE (comanda Costin 06.10.2026, pct.2: „421 se soldează la ban și în lunile cu concediu medical”).

    D112 reține O DATĂ pe salariat, din salariu și din indemnizație împreună: impozitul se calculează pe baza lunară combinată.
    Certificatul (`concedii_medicale`) ține reținerile indemnizației calculate SEPARAT, iar diferența de rotunjire ajungea pe
    fluturaș (măsurat: 275 lei net pe certificat, 274 lei din sumele declarate). Aici reținerile indemnizației = totalul
    DECLARAT al salariatului (`d112.genereaza` -> `RezultatD112.asigurati`) − reținerile din salariu (rândul statului), iar
    netul indemnizației = brutul ei declarat (pe certificat, la leu ca în D112) − ele. `stat_plata` rămâne neajustat fiindcă
    îl citește chiar `d112.pull` (altfel ar fi circular); `core/d112.py` nu se atinge (condiția D1, decizia Costin 04.10).

    Dacă D112 nu se poate genera (profil incomplet), rândul păstrează valorile certificatului și o spune: `cm_retineri_sursa`."""
    from decimal import Decimal as _D
    from core.numere import leu_aritmetic
    stat = stat_plata(conn, schema, an, luna)
    cu_cm = [r for r in stat if r.get("cm_zile")]
    if not cu_cm:
        return stat
    for r in cu_cm:
        r["cm_retineri_sursa"] = "certificat"
    try:
        from core import d112 as _d112
        _prof, sal = _d112.pull(conn, schema, Perioada(an=an, luna=luna))
        _xml, res = _d112.genereaza(conn, schema, Perioada(an=an, luna=luna))
    except Exception:   # noqa: BLE001 — D112 negenerabil: rămân valorile certificatului, marcate
        return stat
    if len(sal) != len(res.asigurati):
        return stat
    decl = {}
    for s_, a in zip(sal, res.asigurati):
        if ("%s %s" % (s_.get("nume") or "", s_.get("prenume") or "")).strip() == a.nume:
            decl[s_["id"]] = a
    with conn.cursor() as cur:
        cur.execute(f"SELECT salariat_id, brut_ang, brut_fnuass FROM {schema}.concedii_medicale WHERE an=%s AND luna=%s", (an, luna))
        brut_cm = {}
        for sid, ba, bf in cur.fetchall():
            brut_cm[sid] = brut_cm.get(sid, _D(0)) + leu_aritmetic(_D(str(ba or 0))) + leu_aritmetic(_D(str(bf or 0)))
    for r in cu_cm:
        a = decl.get(r["id"])
        if a is None:
            continue
        ret_sal = _D(str(r["cas"])) + _D(str(r["cass"])) + _D(str(r.get("cass_tichete") or 0)) + _D(str(r["impozit"]))
        ret_cm = _D(a.cas + a.cass + a.impozit) - ret_sal
        r["cm_retineri"] = float(ret_cm)
        # [482] aceeași reținere, pe fel: ce a declarat D112 pe salariat minus ce s-a reținut din salariu (sumele dau `ret_cm`)
        r["cm_cas"] = float(_D(a.cas) - _D(str(r["cas"])))
        r["cm_cass"] = float(_D(a.cass) - _D(str(r["cass"])) - _D(str(r.get("cass_tichete") or 0)))
        r["cm_impozit"] = float(_D(a.impozit) - _D(str(r["impozit"])))
        r["cm_brut_declarat"] = float(brut_cm.get(r["id"], 0))
        r["cm_brut"] = r["cm_brut_declarat"]   # [482] brutul declarat (la leu pe certificat): brut − reținerile de mai jos = netul
        r["cm_net"] = float(brut_cm.get(r["id"], _D(0)) - ret_cm)
        r["cm_retineri_sursa"] = "D112"
        _cu_de_plata(r)   # [411] netul de plată cu indemnizația declarată
    return stat


def net_de_plata(conn, schema, an, luna):
    """Σ netul care se plateste pe luna: al fluturasului fiecarui salariat (exemplarul emis, daca luna e emisa pentru el;
    altfel randul statului de acum - aceeasi regula ca `rand_fluturas`). Contrapartida contului 421 dupa nota statului."""
    from core import stat_plata_emis as _spe
    from decimal import Decimal as _D
    emise = _spe.citeste(conn, schema, an, luna)
    total = _D(0)
    for r in stat_final(conn, schema, an, luna):
        ex = _spe.ultimul(emise, int(r["id"]))
        total += _D(str((ex["date"] if ex else r).get("net") or 0))
    return total


def net_cm_de_plata(conn, schema, an, luna):
    """Σ netul indemnizatiilor de concediu medical de pe fluturasi (exemplarul emis, altfel statul de acum) — contrapartida
    contului 423 dupa nota statului (comanda Costin 06.10.2026, pct.2)."""
    from core import stat_plata_emis as _spe
    from decimal import Decimal as _D
    emise = _spe.citeste(conn, schema, an, luna)
    total = _D(0)
    for r in stat_final(conn, schema, an, luna):
        ex = _spe.ultimul(emise, int(r["id"]))
        total += _D(str((ex["date"] if ex else r).get("cm_net") or 0))
    return total


def exemplar_curent(conn, schema, salariat_id, an, luna):
    """Exemplarul EMIS cel mai recent al salariatului, sau None daca luna nu e emisa. Separat de
    `rand_fluturas` fiindca fluturasul are nevoie si de METADATELE actului (al catelea exemplar, pe
    care il inlocuieste), nu doar de cifre."""
    from core import stat_plata_emis as _spe
    ex = _spe.citeste(conn, schema, an, luna, salariat_id=salariat_id)
    return max(ex, key=lambda x: x["exemplar"]) if ex else None


def rand_fluturas(conn, schema, salariat_id, an, luna):
    """Rândul din care se TIPĂREȘTE fluturașul — sursa unică a cifrelor lui.

    Dacă luna e EMISĂ, întoarce exemplarul înghețat (documentul care a ajuns la om); altfel, rândul
    statului de acum. Fluturașul nu mai calculează nimic: până la 21.08.2026 își refăcea singur tot
    calculul, cu alte intrări, și ieșea DIFERIT pe 14 din 192 de perechi reale — dădea pe hârtie
    tichete pe care statul le blocase (pontaj neconfirmat, HG 1045/2018 art.10(3)) și ignora plafonul
    anual de vacanță. Două calcule ale aceluiași lucru nu rămân egale."""
    # Fara masca pe coloane lipsa: prima forma inghitea eroarea si cadea pe recalcul, dar lasa
    # tranzactia OTRAVITA (InFailedSqlTransaction la urmatoarea interogare) si ascundea o migrare
    # neaplicata. Un tenant nemigrat e o eroare de instalare, nu o stare de functionare.
    _ex = exemplar_curent(conn, schema, salariat_id, an, luna)
    if _ex:
        return _ex["date"]
    return next((r for r in stat_final(conn, schema, an, luna)
                 if int(r.get("id") or 0) == salariat_id), None)



def randuri_deducere(r):
    """Randurile de deducere de pe fluturas, fiecare sub NUMELE lui. [deducere_desfacuta 22.08.2026]

    Pana la 22.08.2026 exista un singur rand, ("Deducere personala", total) — iar totalul include si
    deducerile SUPLIMENTARE: tineri sub 26 de ani si copii scolarizati. Pe un tanar la salariul minim
    din iulie 2026 randul arata 1.513,75 lei sub numele unei deduceri care e 865,00. Nu e o lipsa, e o
    ETICHETA FALSA pe o hartie care ajunge la salariat — masurat: 3 din 5 cazuri obisnuite si 2 din 24
    de salariati reali activi la 01.07.2026.

    TEMEI: CF art.77 alin.(2) deducerea personala de baza; alin.(4^1) suplimentara pentru tineri sub
    26 de ani; alin.(4^2) suplimentara pentru copii scolarizati. Trei deduceri distincte in lege, deci
    trei randuri distincte pe hartie.

    Suplimentarele apar doar cand sunt ACORDATE. Absenta lor, aratata cu motiv, e interdictia 64 —
    masurata separat, alt prag; aici se repara strict eticheta care minte.

    Exemplarele inghetate scrise inainte de data asta n-au componentele: atunci randul isi spune pe
    nume ('...si suplimentare'), nu pretinde ca e doar cea personala.
    """
    def _ded_lei(k):
        return float(r.get(k) or 0)

    total = _ded_lei("deducere")
    if not any(k in r for k in ("deducere_baza", "deducere_tineri", "deducere_copii")):
        return [("Deducere personală și suplimentare (total)", total)]
    randuri = [("Deducere personală", _ded_lei("deducere_baza"))]
    if _ded_lei("deducere_tineri"):
        randuri.append(("Deducere suplimentară, tineri sub 26 de ani", _ded_lei("deducere_tineri")))
    if _ded_lei("deducere_copii"):
        randuri.append(("Deducere suplimentară, copii școlarizați", _ded_lei("deducere_copii")))
    return randuri

# Randurile compozitiei se disting prin FEL, nu prin eticheta. Un gard care ar intreba
# `eticheta == "SALARIU NET"` ar pazi un sir AFISABIL - se poate rescrie fara ca nimic sa cada
# (METODA §23). `fel` decide ingrosarea, si pe hartie, si pe ecran.
FEL_LINIE = "linie"          # rand obisnuit, cu suma
FEL_TOTAL = "total"          # rand ingrosat: SALARIU NET, TOTAL DISPONIBIL
FEL_MENTIUNE = "mentiune"    # rand in tabel FARA suma (zilele de CM)
FEL_NOTA = "nota"            # nota de sub tabel: ce plateste ANGAJATORUL, nu salariatul
FEL_DETALIU = "detaliu"      # [S1] defalcarea randului de deasupra (brutul), cu suma ei — NU se aduna la net

# Campurile statului pe care compozitia le DUCE la om - pe hartie si pe ecran. Nu e o lista de
# bunavointa: `core/test_compozitie_fluturas.py` pune in fiecare o valoare-martor unica si cere
# s-o REGASEASCA in iesire. Un camp scos din compozitie si uitat aici pica testul.
CAMPURI_COMPUSE = ("brut", "facilitate", "cas", "cass", "deducere_baza", "deducere_tineri",
                   "deducere_copii", "impozit_salariu", "net", "cm_zile", "cm_net", "cm_brut", "cm_cas", "cm_cass", "cm_impozit",
                   "cass_tichete", "impozit_tichete", "tichete_nominal", "tichete_vacanta",
                   "cadou", "tichete_cultural", "tichete_cresa", "valoare_tichete",
                   "total_disponibil", "cost_total", "cam", "cas_suprataxa", "cass_suprataxa", "net_de_plata",
                   "brut_baza_lucrat", "elemente_variabile",   # [S1] compoziția brutului
                   "exces_diurna")   # [lotul 13, 670 b] excedentul de diurnă, venit salarial plătit prin decont

# Ce trimite ruta si compozitia NU arata, cu motivul scris. Fara randul asta, absenta ar arata
# identic cu o scapare - iar conditia de inchidere a lui R97 cere ori reparatie, ori motiv scris.
CAMPURI_NEAFISATE_MOTIVATE = {
    "tarif_orar": ("intrare a propunerii sumei orelor suplimentare (ecranul «Prime, sporuri, ore supl.», 413), nu o cifră a netului: "
                   "pe fluturaș stă suma orelor, cu orele ei."),
    "cost": ("costul salariului fără indemnizația CM suportată de angajator; pe fluturaș stă `cost_total`, care îl cuprinde (411) — "
             "două rânduri de cost ar arăta două cifre pentru același lucru."),
    "cm_brut_ang": ("partea angajatorului din indemnizația CM, cuprinsă în `cost_total` (afișat, cu eticheta care o numește); "
                    "indemnizația brută întreagă stă pe rândul ei (`cm_brut`)."),
    "retinut_tichete": ("suma exacta a doua randuri deja aratate - CASS tichete + impozit tichete. "
                        "Un subtotal asezat langa chiar componentele lui nu adauga nimic pe un "
                        "fluturas; ce lipsea era compozitia, nu inca o suma."),
}


def randuri_brut(r):
    """[retest 07.10 seara, S1] „Apar distinct în fluturaș și în compoziția netului”: brutul defalcat — salariul de bază lucrat și
    fiecare element variabil (primă, spor, ore suplimentare), cu denumirea scrisă de contabil. Rânduri `FEL_DETALIU`: compun
    „Salariu brut”, nu se adună încă o dată la net. Exemplarul înghețat fără lista elementelor cade pe totalul lor (nu pe 0)."""
    var = float(r.get("elemente_variabile") or 0)
    diurna = float(r.get("exces_diurna") or 0)
    if var <= 0 and diurna <= 0:
        return []
    out = [("  din care salariul de bază (zilele lucrate)", float(r.get("brut_baza_lucrat") or 0), FEL_DETALIU)]
    if diurna > 0:   # [lotul 13, 670 b] CF art.76 alin.(2) lit.k: partea diurnei peste plafonul neimpozabil
        out.append(("  din care excedentul de diurnă (plătit prin decont, impozabil)", diurna, FEL_DETALIU))
    if var <= 0:
        return out
    elemente = r.get("elemente") if isinstance(r.get("elemente"), list) else []
    if not elemente:
        return out + [("  din care elemente variabile (prime, sporuri, ore suplimentare)", var, FEL_DETALIU)]
    for e in elemente:
        et = "%s — %s" % (e.get("eticheta_tip") or e.get("tip"), e.get("denumire") or "")
        if e.get("ore"):
            _ore = float(e["ore"])
            et += " (%s)" % (_common.cate(_ore, "oră", "ore") if _ore == int(_ore) else "%g ore" % _ore)
        out.append(("  din care " + et, float(e.get("suma") or 0), FEL_DETALIU))
    return out


def compozitie_fluturas(r):
    """Compozitia netului, ca lista de randuri - O SINGURA sursa pentru hartie SI pentru ecran.

    DE CE EXISTA (30.08.2026, lista 5 a verdictului 1d). Componentele netului se compuneau inauntrul
    lui `fluturas_pdf`, deci se vedeau numai daca omul descarca PDF-ul; pe ecran statul arata cifra
    fara compozitie - 12 campuri trimise de ruta si nerandate de nimeni (clasa R97). Reparatia se
    putea face a doua oara in JS, si atunci ar fi existat DOUA liste ale aceluiasi lucru: exact
    clasa pe care `rand_fluturas` o descrie in docstring - *doua calcule ale aceluiasi lucru nu
    raman egale*.

    O DIVERGENTA GASITA LA SCRIERE, si reparata aici prin constructie: `fluturas_pdf` calcula
    `val_tichete = nominal + vacanta + cadou`, iar ruta trimitea `total_disponibil` cu inca doi
    termeni - tichetele CULTURALE si cele de CRESA. Deci hartia si ecranul aratau totaluri
    DIFERITE pentru acelasi salariat, ori de cate ori avea tichete culturale sau de cresa. Mai
    mult, gardul `if are_masa or are_vac or are_cadou` sarea intreaga sectiune de tichete pentru
    un salariat care are NUMAI tichete culturale sau de cresa. Acum totalul se ia din campul
    statului, nu se recalculeaza.

    EXEMPLARELE INGHETATE de dinaintea unui camp nu-l au. Ca la `randuri_deducere`: cand campul
    lipseste din rand, se cade pe suma componentelor - un exemplar vechi nu are voie sa arate 0
    acolo unde arata o suma inainte.

    Intoarce [{"eticheta", "valoare", "fel"}]; `valoare` e None pe randurile fara suma.
    """
    def _n(k):
        return float(r.get(k) or 0)

    linii = [
        ("Salariu brut", _n("brut"), FEL_LINIE),
        *randuri_brut(r),
        # [deficiența 206, retestul Costin 09.10: „rândul «Facilitate salariu minim … 0,00» apare și când nu se aplică”] numai când se aplică
        *([("Facilitate salariu minim (netaxabilă)", _n("facilitate"), FEL_LINIE)] if _n("facilitate") else []),
        ("CAS (25%)", -_n("cas"), FEL_LINIE),
        ("CASS (10%)", -_n("cass"), FEL_LINIE),
        ("Impozit pe venit", -_n("impozit_salariu"), FEL_LINIE),
        # [deficiența 411] deducerea personală nu e o reținere: scade baza impozitului; stă sub impozit, ca defalcare a calculului lui
        # (CF art.77 alin.(2): „Deducerea personală se acordă pentru fiecare lună a perioadei impozabile numai pentru veniturile din
        # salarii la locul unde se află funcția de bază”; art.78 alin.(2) lit.a: baza = venitul net minus deducerea personală)
        *[("  în calculul impozitului, scade baza (nu se reține): " + e[:1].lower() + e[1:], v, FEL_DETALIU)
          for e, v in randuri_deducere(r)],
        ("Salariu net", _n("net"), FEL_TOTAL),   # [Retest 2 pct.2] rândul îngroșat se vede din `FEL_TOTAL`, nu din majuscule
    ]
    cm_zile = int(_n("cm_zile"))
    if cm_zile:
        # [deficiența 411, PRIORITAR] netul care ajunge la salariat = salariul net + indemnizația CM netă (`de_plata`, aceeași sumă ca
        # fișierul de plată); „Salariu net” rămâne subtotalul salariului (contul 421), indemnizația are contul ei (423)
        linii.insert(1, ("Zile de concediu medical: %d" % cm_zile, None, FEL_MENTIUNE))
        linii[-1] = ("Salariu net", _n("net"), FEL_LINIE)
        linii.append(("Indemnizație CM (netă)", _n("cm_net"), FEL_LINIE))
        # [482, lotul 12: „rețineri din CM neafișate”] din ce se compune netul indemnizației: brutul ei și reținerile din ea, pe fel
        # (CF art.76 alin.(1): indemnizația e venit din salarii — CAS, CASS la codurile 01/07/10 și impozit, ca la salariu; `taxe_cm`).
        # Un exemplar înghețat de dinaintea câmpurilor nu le are: rândurile lipsesc, nu arată reținere 0.
        if all(k in r for k in ("cm_cas", "cm_cass", "cm_impozit")):
            linii.extend([
                ("  din indemnizația CM brută", _n("cm_brut"), FEL_DETALIU),
                ("  reținut din indemnizație: CAS (25%)", -_n("cm_cas"), FEL_DETALIU),
                ("  reținut din indemnizație: CASS (10%)", -_n("cm_cass"), FEL_DETALIU),
                ("  reținut din indemnizație: impozit pe venit", -_n("cm_impozit"), FEL_DETALIU)])
        linii.append(("Net de plată (salariu + indemnizație CM)",
                      float(r["net_de_plata"]) if r.get("net_de_plata") is not None else float(de_plata(r)), FEL_TOTAL))
    # [F133] tichete: doar TAXA (CASS+impozit) se retine din salariul CASH -> reduce NET-ul, deci
    # ramane INAINTE de SALARIU NET (coloana reconciliaza la net). Valoarea tichetelor se primeste
    # PE CARD SEPARAT (nu cash) -> se arata DUPA net, plus totalul disponibil.
    are_masa, are_vac, are_cadou = _n("tichete_nominal") > 0, _n("tichete_vacanta") > 0, _n("cadou") > 0
    are_cult, are_cresa = _n("tichete_cultural") > 0, _n("tichete_cresa") > 0
    if are_masa or are_vac or are_cadou or are_cult or are_cresa:
        # retinerea (CASS+impozit) apare DOAR pt masa/vacanta (taxabile); cadoul e neimpozabil (2b1),
        # iar culturalele si cresa poarta doar impozit, deja inclus in `impozit_tichete`.
        if are_masa or are_vac:
            i = len(linii) - 1  # inaintea SALARIU NET
            linii.insert(i, ("  CASS tichete (10%) — reținut din salariu", -_n("cass_tichete"), FEL_LINIE)); i += 1
            linii.insert(i, ("  Impozit tichete (10%) — reținut din salariu", -_n("impozit_tichete"), FEL_LINIE))
        if are_masa:
            linii.append(("Tichete de masă (%s × %g lei, pe card)"
                          % (_common.cate(int(_n("tichete_zile")), "zi", "zile"), _n("tichet_masa_valoare")),
                          _n("tichete_nominal"), FEL_LINIE))
        if are_vac:
            linii.append(("Tichete de vacanță (pe card separat)", _n("tichete_vacanta"), FEL_LINIE))
        if are_cadou:
            linii.append(("Tichete cadou (neimpozabile, pe card separat)", _n("cadou"), FEL_LINIE))
        if are_cult:
            linii.append(("Tichete culturale (pe card separat)", _n("tichete_cultural"), FEL_LINIE))
        if are_cresa:
            linii.append(("Tichete de creșă (pe card separat)", _n("tichete_cresa"), FEL_LINIE))
        # Campul statului, nu o recalculare - vezi divergenta din docstring. Exemplarele inghetate
        # de dinaintea campului cad pe suma componentelor, ca sa nu arate 0.
        val_tichete = (float(r["valoare_tichete"]) if r.get("valoare_tichete") is not None
                       else _n("tichete_nominal") + _n("tichete_vacanta") + _n("cadou")
                       + _n("tichete_cultural") + _n("tichete_cresa"))
        total_disp = (float(r["total_disponibil"]) if r.get("total_disponibil") is not None
                      else float(de_plata(r)) + val_tichete)
        linii.append(("Total tichete (pe card)", val_tichete, FEL_LINIE))
        linii.append(("Total disponibil (net + tichete)", total_disp, FEL_TOTAL))

    # Ce plateste ANGAJATORUL. Sub tabel pe hartie, sub compozitie pe ecran - nu se scade din net,
    # si de-aia nu sta in coloana care reconciliaza la net.
    linii.append(("CAM — contribuția asiguratorie pentru muncă (2,25%), plătită de angajator",
                  _n("cam"), FEL_NOTA))
    _supra = _n("cas_suprataxa") + _n("cass_suprataxa")
    if _supra > 0:
        linii.append(("Contribuții până la baza minimă (CAS + CASS pe diferența față de salariul minim), plătite de angajator",
                      _supra, FEL_NOTA))
    if _n("cm_brut"):
        linii.append(("Indemnizație de concediu medical, brută (suportată de angajator și de FNUASS)",
                      _n("cm_brut"), FEL_NOTA))
    # [411] costul cu indemnizația suportată de angajator; exemplarele înghețate de dinainte n-au câmpul: costul lor, cum a fost tipărit
    linii.append(("Cost total angajator (cu indemnizația CM suportată de angajator)" if _n("cm_brut_ang") else "Cost total angajator",
                  float(r["cost_total"]) if r.get("cost_total") is not None else _n("cost"), FEL_NOTA))

    return [{"eticheta": e, "valoare": v, "fel": f} for e, v, f in linii]


def _ore_supl_text(e):
    """„10 ore × 28,41 lei × 175%” — calculul sumei orelor suplimentare (679), din rândul elementului (`cu_calculul`)."""
    from core.pdf_util import bani as _b
    ore = float(e.get("ore") or 0)
    txt = _common.cate(ore, "oră", "ore")
    if e.get("tarif_orar") and e.get("spor_procent") is not None:
        sp = float(e["spor_procent"])
        txt += " × %s lei × %s%%" % (_b(float(e["tarif_orar"])), ("%g" % (100 + sp)).replace(".", ","))
    return txt


def compozitie_coloane(r):
    """[lotul 13, 677] Compoziția netului pe TREI coloane, pentru fereastra salariatului: venituri / rețineri / rezultat. Comanda Costin
    13.1: „venituri (salariu pe zile, «19 zile lucrate din 22», ore suplimentare, indemnizație CM brută) / rețineri (CAS, CASS, impozit,
    cu deducerea ca explicație la impozit) / rezultat (net de plată, apoi costul angajatorului cu CAM). Indemnizația CM apare o singură
    dată, cu brut și net pe același rând; dispare rândul «Zile de concediu medical: 3» fără sumă. Cifrele de azi sunt corecte — se
    schimbă doar organizarea.”

    Nu calculează: așază câmpurile rândului, cu ACELEAȘI etichete ca fluturașul (`compozitie_fluturas`) acolo unde rândul e același
    (reținerile, deducerea, reținerile din indemnizație, CAM, suprataxa). Coloanele se închid: veniturile în bani − totalul reținerilor =
    netul de plată (`core/test_lot13_sal_salarizare.py`). Fiecare rând: {eticheta, valoare, detaliu, net?, fel}; `fel` = linie |
    subtotal | total | info (o explicație cu suma ei, care nu se adună)."""
    def _n(k):
        return float(r.get(k) or 0)

    def rand(eticheta, valoare, fel="linie", detaliu="", **extra):
        return {"eticheta": eticheta, "valoare": valoare, "fel": fel, "detaliu": detaliu, **extra}

    venituri = []
    zl, zll = r.get("zile_lucrate"), r.get("zile_lucratoare_luna")
    zile_txt = ("%s din %d" % (_common.cate(int(zl), "zi lucrată", "zile lucrate"), int(zll))) if zl is not None and zll else ""
    venituri.append(rand("Salariu pe zile lucrate", _n("brut_baza_lucrat") if r.get("brut_baza_lucrat") is not None else _n("brut"),
                         detaliu=zile_txt))
    elemente = r.get("elemente") if isinstance(r.get("elemente"), list) else None
    for e in elemente or ():
        venituri.append(rand("%s — %s" % (e.get("eticheta_tip") or e.get("tip"), e.get("denumire") or ""), float(e.get("suma") or 0),
                             detaliu=_ore_supl_text(e) if e.get("tip") == "ore_suplimentare" else ""))
    if elemente is None and _n("elemente_variabile"):
        venituri.append(rand("Prime, sporuri, ore suplimentare", _n("elemente_variabile")))
    cm_zile = int(_n("cm_zile"))
    if cm_zile:
        venituri.append(rand("Indemnizație concediu medical", _n("cm_brut"), detaliu=_common.cate(cm_zile, "zi", "zile"), net=_n("cm_net")))
    venituri.append(rand("Venituri în bani", sum(x["valoare"] for x in venituri), "subtotal"))
    if _n("tichete_nominal"):
        venituri.append(rand("Tichete de masă", _n("tichete_nominal"), "info",
                             "%s × %s lei, pe card" % (_common.cate(int(_n("tichete_zile")), "zi", "zile"),
                                                       ("%g" % _n("tichet_masa_valoare")).replace(".", ","))))
    for cheie, et in (("tichete_vacanta", "Tichete de vacanță"), ("cadou", "Tichete cadou"), ("tichete_cultural", "Tichete culturale"),
                      ("tichete_cresa", "Tichete de creșă")):
        if _n(cheie):
            venituri.append(rand(et, _n(cheie), "info", "pe card"))
    if _n("exces_diurna"):
        venituri.append(rand("Excedent de diurnă", _n("exces_diurna"), "info", "plătit prin decont, impozabil"))

    retineri = [rand("CAS (25%)", _n("cas")), rand("CASS (10%)", _n("cass"))]
    if _n("tichete_nominal") or _n("tichete_vacanta"):
        retineri.append(rand("CASS tichete (10%) — reținut din salariu", _n("cass_tichete")))
    retineri.append(rand("Impozit pe venit", _n("impozit_salariu")))
    if _n("tichete_nominal") or _n("tichete_vacanta"):
        retineri.append(rand("Impozit tichete (10%) — reținut din salariu", _n("impozit_tichete")))
    # [411] deducerea nu e o reținere: explicația impozitului, cu eticheta fluturașului
    for e, v in randuri_deducere(r):
        if v:
            retineri.append(rand("în calculul impozitului, scade baza (nu se reține): " + e[:1].lower() + e[1:], v, "info"))
    if cm_zile and all(k in r for k in ("cm_cas", "cm_cass", "cm_impozit")):
        retineri += [rand("reținut din indemnizație: CAS (25%)", _n("cm_cas")), rand("reținut din indemnizație: CASS (10%)", _n("cm_cass")),
                     rand("reținut din indemnizație: impozit pe venit", _n("cm_impozit"))]
    if _n("facilitate"):
        retineri.append(rand("Facilitate salariu minim (netaxabilă)", _n("facilitate"), "info",
                             "scăzută din baza contribuțiilor și a impozitului"))
    retineri.append(rand("Total rețineri", sum(x["valoare"] for x in retineri if x["fel"] == "linie"), "subtotal"))

    net_plata = float(r["net_de_plata"]) if r.get("net_de_plata") is not None else float(de_plata(r))
    rezultat = [rand("Net de plată", net_plata, "total", "salariu + indemnizație CM" if cm_zile else "")]
    are_tichete = any(_n(k) for k in ("tichete_nominal", "tichete_vacanta", "cadou", "tichete_cultural", "tichete_cresa"))
    if are_tichete:
        val_t = (float(r["valoare_tichete"]) if r.get("valoare_tichete") is not None else
                 _n("tichete_nominal") + _n("tichete_vacanta") + _n("cadou") + _n("tichete_cultural") + _n("tichete_cresa"))
        rezultat.append(rand("Tichete pe card", val_t))
        rezultat.append(rand("Total disponibil", float(r["total_disponibil"]) if r.get("total_disponibil") is not None
                             else net_plata + val_t, "total", "net + tichete"))
    rezultat.append(rand("Cost total angajator (cu indemnizația CM suportată de angajator)" if _n("cm_brut_ang") else "Cost total angajator",
                         float(r["cost_total"]) if r.get("cost_total") is not None else _n("cost")))
    rezultat.append(rand("CAM — contribuția asiguratorie pentru muncă (2,25%), plătită de angajator", _n("cam"), "info"))
    _supra = _n("cas_suprataxa") + _n("cass_suprataxa")
    if _supra > 0:
        rezultat.append(rand("Contribuții până la baza minimă (CAS + CASS pe diferența față de salariul minim), plătite de angajator", _supra, "info"))
    return {"venituri": venituri, "retineri": retineri, "rezultat": rezultat}


def fluturas_pdf(conn, schema, salariat_id, an, luna, nume_firma="", exemplar_id=None):
    """Design System cap.7: reportlab Table, nu drawString manual. Sume in format romanesc.

    RANDOR, nu calculator: toate cifrele vin din `rand_fluturas`. Vezi acolo de ce."""
    from reportlab.lib.pagesizes import A4 as _A4
    from reportlab.lib.units import mm as _mm
    from reportlab.lib import colors as _colors
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from reportlab.lib.enums import TA_RIGHT
    from core.pdf_util import bani as _bani

    if exemplar_id is None:
        _ex = exemplar_curent(conn, schema, salariat_id, an, luna)
        r = _ex["date"] if _ex else rand_fluturas(conn, schema, salariat_id, an, luna)
    else:
        from core import stat_plata_emis
        exemple = stat_plata_emis.citeste(conn, schema, an, luna, salariat_id=salariat_id)
        _ex = next((e for e in exemple if e["id"] == exemplar_id), None)
        r = _ex["date"] if _ex else None
    if not r:
        return None

    with conn.cursor() as _cur:
        _cur.execute(f"SELECT culoare_factura, font_factura FROM {schema}.firma_profil WHERE id = 1")
        _prof = _cur.fetchone()
    _cul_profil, _font_profil = (_prof if _prof else (None, None))
    init_fonturi()
    fr, fb = font(_font_profil or "sans")
    try:
        ac = _colors.HexColor(_cul_profil or "#1d4ed8")
    except Exception:
        ac = _colors.HexColor("#1d4ed8")

    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=_A4,
        leftMargin=18 * _mm, rightMargin=18 * _mm,
        topMargin=16 * _mm, bottomMargin=16 * _mm,
        title="Fluturaș %02d/%d%s" % (luna, an, (" — " + nume_firma) if nume_firma else ""), author="iConta",   # [05.10.2026]
    )
    stil = getSampleStyleSheet()
    st_titlu = ParagraphStyle("titlu", parent=stil["Normal"], fontName=fb, fontSize=14, textColor=ac, leading=17)
    st_meta = ParagraphStyle("meta", parent=stil["Normal"], fontName=fr, fontSize=10, textColor=_colors.HexColor("#555555"))
    st_lbl = ParagraphStyle("lbl", parent=stil["Normal"], fontName=fr, fontSize=10)
    st_val = ParagraphStyle("val", parent=stil["Normal"], fontName=fr, fontSize=10, alignment=TA_RIGHT)
    st_lbl_b = ParagraphStyle("lblb", parent=st_lbl, fontName=fb, fontSize=11)
    st_val_b = ParagraphStyle("valb", parent=st_val, fontName=fb, fontSize=11)

    el = [
        Paragraph(f"Fluturaș de salariu — {luna:02d}/{an}", st_titlu),
        Paragraph(nume_firma, st_meta),
        Paragraph(f"Salariat: {r.get('nume') or ''}", st_meta),
    ]
    # Un al doilea exemplar care arata IDENTIC cu primul nu e o corectie, e un al doilea original.
    # Omul are deja un fluturas acasa; hartia trebuie sa-i spuna care dintre cele doua tine.
    if _ex and int(_ex.get("exemplar") or 1) > 1:
        from core.pdf_util import data_ro as _data_ro  # sursa canonica (DS cap.4), nu strftime local
        _cand = _data_ro(_ex.get("emis_la"))
        _cand = (" din " + _cand) if _cand else ""
        el.append(Paragraph(
            "<b>Corecție</b> — exemplarul %d, care înlocuiește exemplarul %d%s. Suma corectă e cea de mai jos."
            % (int(_ex["exemplar"]), int(_ex["exemplar"]) - 1, _cand),
            ParagraphStyle("cor", parent=st_meta, fontName=fb,
                           textColor=_colors.HexColor("#b91c1c"))))
    el.append(Spacer(1, 10))

    # [lista 5, 30.08.2026] Randurile NU se mai compun aici: vin din `compozitie_fluturas`, aceeasi
    # sursa pe care o trimite ruta catre ecran. Vezi acolo de ce.
    comp = compozitie_fluturas(r)
    rows = []
    for c in comp:
        if c["fel"] == FEL_NOTA:
            continue  # notele angajatorului se tiparesc SUB tabel, ca pana acum
        bold = c["fel"] == FEL_TOTAL
        lbl_st = st_lbl_b if bold else st_lbl
        val_st = st_val_b if bold else st_val
        val_txt = _bani(c["valoare"], "lei") if c["valoare"] is not None else ""
        rows.append([Paragraph(c["eticheta"], lbl_st), Paragraph(val_txt, val_st)])

    tabel = Table(rows, colWidths=[100 * _mm, 40 * _mm])
    n_last = len(rows) - 1
    tabel.setStyle(TableStyle([
        ("LINEABOVE", (0, n_last), (-1, n_last), 1, ac),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    el.append(tabel)
    el.append(Spacer(1, 8))
    _st_nota = ParagraphStyle("cost", parent=stil["Normal"], fontName=fr, fontSize=9,
                              textColor=_colors.HexColor("#555555"))
    for c in comp:
        if c["fel"] != FEL_NOTA:
            continue
        el.append(Paragraph("%s: %s" % (c["eticheta"], _bani(c["valoare"], "lei")), _st_nota))
    doc.build(el)
    return buf.getvalue()
