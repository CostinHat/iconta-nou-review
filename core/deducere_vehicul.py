# -*- coding: utf-8 -*-
"""core/deducere_vehicul.py — [17.5-K1, AC504 / AC522 / AC523] limitarea la 50% a deducerii TVA pentru vehiculele rutiere motorizate și
combustibilul lor (Codul fiscal, art. 298 alin. (1): „se limitează la 50% dreptul de deducere a taxei aferente achiziţiei, … vehiculelor
rutiere motorizate și … a combustibilului destinat utilizării pentru vehiculele rutiere motorizate deţinute sau utilizate de persoana
impozabilă, în cazul în care vehiculele nu sunt utilizate exclusiv în scopul activităţii economice”; alin. (2): excepțiile, unde deducerea e
integrală; norme, pct. 68). Sesizarea 3576/5, 3577/4–6.

Regula de produs: limitarea se alege EXPLICIT pe linia facturii primite («Deducere 50% – vehicul», destinația `vehicul_50`), distinctă de
pro-rata; utilizarea exclusiv economică dovedită sau o excepție legală = «Taxabilă» (deducere integrală). Regimul nu se deduce din
denumirea produsului: denumirea de carburant aduce numai avertizarea (`avertizare`).

Contare (OMFP 1802/2014): cheltuiala = 401 cu baza, 4426 = 401 cu TVA-ul deductibil (50%), iar TVA-ul nedeductibil (50%) intră în
cheltuială (ex. 6022 = 401). Baza 400, TVA 84 -> 4426 42, 6022 442, 401 484. Rotunjirea: Decimal, ROUND_HALF_UP.
D300 (OPANAF 174/2026, instrucțiunile rândului 31: „Nu se preia în acest rând taxa pentru care nu se permite exercitarea dreptului de deducere
conform art. 298”): achizițiile rămân pe rândurile lor cu baza și TVA-ul facturii, iar subtotalul taxei deduse scade cu partea nedeductibilă;
corecția unei perioade deja declarate intră, în decontul perioadei curente, la «Regularizări taxă dedusă» (rândul 33 al formularului), fără
rescrierea declarației depuse."""
from decimal import Decimal, ROUND_HALF_UP

from core import chei_unice
from core import erori as _erori_dv

from core.migrare_destinatie_tva import DESTINATII as _DESTINATII_ART300

VEHICUL = "vehicul_50"
#: destinațiile TVA ale liniei de factură primită: cele din art. 300 (taxabil / scutit / mixt) și limitarea art. 298
DESTINATII = tuple(_DESTINATII_ART300) + (VEHICUL,)
ETICHETA = "Deducere 50% – vehicul"
CUVINTE_CARBURANT = ("carburant", "combustibil", "benzina", "benzină", "motorina", "motorină", "diesel", "gpl auto", "gpl", "adblue")


def _text_bon():
    from core import bon_tva_deductibil as _b
    return _b.nota_cont("6022")


#: [AC522] aceeași avertizare ca la bon (textul bonului, `bon_tva_deductibil`), cu calea spre alegerea regimului pe factură
CALE_FACTURA = ("La factură, alege «Deducere 50% – vehicul» la linia de carburant; cu utilizare exclusiv economică dovedită sau o excepție legală "
                "lasă «Taxabilă». Regimul nu se schimbă singur.")
B = Decimal("0.01")


def nedeductibil(tva):
    """Jumătatea nedeductibilă a TVA-ului (art. 298 alin. (1)), la ban, ROUND_HALF_UP: 84 -> 42; 43,75 -> 21,88."""
    return (Decimal(str(tva)) / 2).quantize(B, rounding=ROUND_HALF_UP)


def e_carburant(descriere):
    """PURĂ. Denumirea liniei pomenește carburantul (numai pentru avertizare, niciodată pentru regim)."""
    d = " %s " % str(descriere or "").lower()
    return any((" %s" % c) in d for c in CUVINTE_CARBURANT)


def avertizare(linii):
    """[AC522] Avertizarea, aceeași la bon și la factura primită (textul bonului + calea spre alegerea regimului), dacă o linie e de
    carburant; altfel None."""
    return ("%s %s" % (_text_bon(), CALE_FACTURA)) if any(e_carburant(l.get("descriere")) for l in linii or []) else None


# ---------- [AC523] corecția TVA a unei facturi primite deja validate ----------
def _perioada_depusa(conn, schema, data):
    """(depus, eticheta): decontul D300 al perioadei fiscale care cuprinde `data` e depus? (perioada după `tip_decont` al firmei)."""
    from core.common import Perioada, fereastra_tva, perioada_tva_tip
    from core import control_incrucisat as _ci
    import datetime as _dt
    with conn.cursor() as cur:
        cur.execute("SELECT tip_decont FROM %s.firma_profil WHERE id = 1" % _s(schema))
        r = cur.fetchone()
    try:
        _inc, sf = fereastra_tva(Perioada(data.year, luna=data.month), perioada_tva_tip({"tip_decont": r[0] if r else None}))
        ultima = sf - _dt.timedelta(days=1)
    except ValueError:
        ultima = data
    gasit, _r = _ci._d300_depus_randuri(conn, schema, ultima.year, ultima.month)
    return bool(gasit)


def _s(schema):
    from core import db
    if not db.schema_valida(schema):
        raise ValueError("schema invalidă: %r" % schema)
    return '"%s"' % schema


@chei_unice.operatiune_atomica
def corecteaza(conn, schema, tenant_id, factura_id, user_id, nota_id=None, azi=None, nota_noua=False):
    """[17.5-K1, AC523, sesizările 3575 13:32 și 3577 13:46] Limitarea la 50% (art. 298) pe o factură primită DEJA VALIDATĂ cu TVA dedus integral:
    factura rămâne validată; corecția (TVA nedeductibil = jumătate din TVA-ul facturii) se leagă de ea și de o singură notă — nota manuală
    existentă (`nota_id` ales, sau singura notă «cheltuială = 4426» de exact suma, care numește factura) sau, fără ea, o notă nouă
    «cheltuială = 4426», ciornă, cu factura ca document. Perioada decontului: a facturii, cât D300-ul ei nu e depus; altfel perioada curentă,
    ca regularizare (rd. 33), fără rescrierea declarației depuse. O a doua corecție pe aceeași factură se refuză (nicio dublare); o notă
    ambiguă nu se leagă singură: se întorc candidatele, alegerea e a contabilului. -> dict."""
    import datetime as _dt
    import json as _json
    from psycopg2.extras import RealDictCursor
    from core import pdf_util as _pu
    s = _s(schema)
    azi = azi or _dt.date.today()
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(f"SELECT id, directie, status, numar, serie, data_emitere, COALESCE(tva_lei, tva) AS tva, storno_din_id "
                    f"FROM {s}.facturi WHERE id = %s FOR UPDATE", (factura_id,))
        f = cur.fetchone()
        if not f or f["directie"] != "primita":
            return {"eroare": "Corecția TVA se face pe o factură primită."}
        if f["status"] in ("anulata", "storno") or f["storno_din_id"]:
            return {"eroare": "Factura e stornată sau anulată: nu se mai corectează TVA-ul ei."}
        cur.execute(f"SELECT 1 FROM {s}.corectii_tva WHERE factura_id = %s", (factura_id,))
        if cur.fetchone():
            raise _erori_dv.Conflict("Factura are deja corecția TVA: o a doua ar dubla limitarea.")
        cur.execute(f"SELECT count(*) AS n FROM {s}.factura_linii WHERE factura_id = %s AND destinatie_tva = %s", (factura_id, VEHICUL))
        if cur.fetchone()["n"]:
            return {"eroare": "Factura are deja deducerea limitată la 50% din validare (linia «Deducere 50% – vehicul»)."}
        tva = Decimal(str(f["tva"] or 0))
        if tva <= 0:
            return {"eroare": "Factura n-are TVA dedus: nu e nimic de limitat."}
        nd = nedeductibil(tva)
        # contul de cheltuială al facturii: din nota ei de contare (debitul rândului pe 401 care nu e TVA)
        cur.execute(f"""SELECT l.cont_debit, sum(l.suma) AS s FROM {s}.inregistrari i JOIN {s}.inregistrari_linii l ON l.inregistrare_id = i.id
                        WHERE i.factura_id = %s AND l.cont_credit = '401' AND l.cont_debit NOT LIKE '442%%'
                        GROUP BY l.cont_debit ORDER BY s DESC LIMIT 1""", (factura_id,))
        r = cur.fetchone()
        cont = r["cont_debit"] if r else "6022"
        et = _pu.serie_nr(f["serie"], f["numar"])
        candidate = []
        if nota_id is None:
            cur.execute(f"""SELECT DISTINCT i.id, i.status, i.descriere, i.document_ref, i.data FROM {s}.inregistrari i
                            JOIN {s}.inregistrari_linii l ON l.inregistrare_id = i.id
                            WHERE l.cont_credit = '4426' AND l.cont_debit LIKE '6%%' AND l.suma = %s
                              AND NOT EXISTS (SELECT 1 FROM {s}.corectii_tva c WHERE c.nota_id = i.id) ORDER BY i.id""", (nd,))
            toate = cur.fetchall()
            numar = str(f["numar"] or "").replace(" ", "").upper()
            candidate = [x for x in toate if numar and numar in ("%s %s" % (x["descriere"] or "", x["document_ref"] or "")).replace(" ", "").upper()]
            if len(candidate) > 1 or (not candidate and toate and not nota_noua):
                ambigue = candidate if len(candidate) > 1 else toate
                return {"cere_alegere": [{"nota_id": x["id"], "data": str(x["data"]), "descriere": x["descriere"]} for x in ambigue],
                        "mesaj": ("Mai multe note manuale pot fi corecția acestei facturi" if len(candidate) > 1 else
                                  "Există note manuale «cheltuială = 4426» de aceeași sumă care nu numesc factura") +
                                 ": alege nota de legat sau cere o notă nouă (o notă ambiguă nu se leagă singură)."}
            if len(candidate) == 1:
                nota_id = candidate[0]["id"]
        preluata = nota_id is not None
        if preluata:
            cur.execute(f"""SELECT i.id, i.data FROM {s}.inregistrari i JOIN {s}.inregistrari_linii l ON l.inregistrare_id = i.id
                            WHERE i.id = %s AND l.cont_credit = '4426' AND l.cont_debit LIKE '6%%' AND l.suma = %s""", (nota_id, nd))
            n = cur.fetchone()
            if not n:
                return {"eroare": "Nota aleasă nu e o corecție «cheltuială = 4426» de %s lei: nu se leagă." % _pu.bani(nd)}
            cur.execute(f"SELECT 1 FROM {s}.corectii_tva WHERE nota_id = %s", (nota_id,))
            if cur.fetchone():
                raise _erori_dv.Conflict("Nota aleasă e deja legată de corecția altei facturi.")
        depus = _perioada_depusa(conn, schema, f["data_emitere"])
        decl = azi if depus else f["data_emitere"]
        if not preluata:
            cur.execute(f"""INSERT INTO {s}.inregistrari (data, factura_id, descriere, sursa, status, document_ref)
                            VALUES (%s, %s, %s, 'corectie_tva', 'ciorna', %s) RETURNING id""",
                        (decl, factura_id, ("TVA nedeductibil 50%% vehicul / combustibil, factura %s (art. 298 alin. (1) Cod fiscal)" % et)[:200],
                         ("Factura %s din %s" % (et, _pu.data_ro(f["data_emitere"])))[:255]))
            nota_id = cur.fetchone()["id"]
            cur.execute(f"INSERT INTO {s}.inregistrari_linii (inregistrare_id, cont_debit, cont_credit, suma) VALUES (%s, %s, '4426', %s)",
                        (nota_id, cont, nd))
        from core import chei_unice as _chei
        with _chei.refuza_dublura(cur, ("corectii_tva_factura_unic", "corectii_tva_nota_unic"), lambda cur, e: _erori_dv.Conflict(
                "Factura %s are deja corecția TVA-ului: altă salvare a înregistrat-o între timp. Reîncarcă factura." % et)):   # [AC980]
            cur.execute(f"""INSERT INTO {s}.corectii_tva (factura_id, nota_id, nota_preluata, regim, tva_initial, tva_nedeductibil, an_declarare,
                            luna_declarare, regularizare, creat_de_id) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id""",
                        (factura_id, nota_id, preluata, VEHICUL, tva, nd, decl.year, decl.month, depus, user_id))
        cur.execute("INSERT INTO public.audit_log (user_id, tenant_id, actiune, entitate, entitate_id, detalii) VALUES (%s,%s,%s,%s,%s,%s)",
                    (user_id, tenant_id, "corectie_tva_vehicul", "factura", factura_id, _json.dumps(dict(
                        nota=nota_id, preluata=preluata, tva_initial=str(tva), tva_nedeductibil=str(nd), cont=cont,
                        perioada="%02d/%d" % (decl.month, decl.year), regularizare=depus), ensure_ascii=False)))
        cur.execute(f"SELECT {s}.eticheta_nota(%s) AS e", (nota_id,))
        eticheta = cur.fetchone()["e"]
    return {"nota_id": nota_id, "nota_eticheta": eticheta, "preluata": preluata, "tva_nedeductibil": str(nd), "cont": cont,
            "regularizare": depus, "perioada": "%02d/%d" % (decl.month, decl.year),
            "mesaj": ("Corecția TVA a facturii %s: %s lei nedeductibili (50%%), %s nota %s (%s = 4426). %s" % (
                et, _pu.bani(nd), "legată de" if preluata else "în", eticheta, cont,
                ("Decontul perioadei facturii e depus: corecția intră ca regularizare în D300 %02d/%d, fără rescrierea celui depus."
                 % (decl.month, decl.year)) if depus else "Intră în D300 al perioadei facturii, nedepus încă."))}
