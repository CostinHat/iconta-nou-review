# -*- coding: utf-8 -*-
"""REPOSITORY — instructiunile SQL ale lui `main.py`.

[P7 · valul D4, 13.09.2026] Statele in `main.py`, modul care facea DOUA straturi deodata. Textul
canonic (`PLAN_HARDENING.md:842`): *repository-ul e singurul care stie SQL si scheme*. Instructiunile
s-au MUTAT, nu s-au rescris — acelasi text, aceiasi parametri, aceeasi ordine, acelasi
`fetchone`/`fetchall`. Mutarea a fost facuta de `scripts/p7_d4_separa.py`, iar
`core/test_p7_d4.py` confrunta multimea de instructiuni a repo-ului cu cea de dinainte.

FIECARE FUNCTIE PRIMESTE CURSORUL APELANTULUI. Nu deschide conexiuni, nu comite, nu face rollback,
nu construieste `HTTPException`. *Hotarele tranzactiei raman ale apelantului — contractul P4 nu se
redeschide aici.*
"""

def sql(cur):
    cur.execute("SHOW timezone")
    return cur.fetchone()


def select_u(cur, ctx):
    cur.execute("""SELECT af.activ, extract(epoch FROM u.sesiuni_valide_de) FROM public.users u
                LEFT JOIN public.accounting_firms af ON af.id = u.accounting_firm_id
                WHERE u.id = %s""", (ctx["uid"],))
    return cur.fetchone()


def insert_public(cur, uid, tenant_id, actiune, _json_audit, status):
    cur.execute("INSERT INTO public.audit_log (user_id, tenant_id, actiune, detalii) "
                "VALUES (%s, (SELECT id FROM public.tenants WHERE id = %s), %s, %s)", (uid, tenant_id, actiune, _json_audit.dumps({"status": status})))


def select_pg_stat_activity(cur):
    cur.execute("SELECT count(*) FROM pg_stat_activity WHERE datname = current_database()")
    return cur.fetchone()


def select_public(cur):
    cur.execute("""
                    -- [deficiența 317] numai erorile APLICAȚIEI (500: căderea, `EsecIntern`); 502 / 503 sunt refuzuri scrise de noi pentru un
                    -- serviciu extern căzut (ANAF, VIES, emailul) — nu cer o acțiune pe server, le arată panoul „Sănătate server”
                    SELECT count(*) FROM public.audit_log
                    WHERE created_at > now() - interval '10 minutes'
                      AND (detalii->>'status')::int = 500
                """)
    return cur.fetchone()


def select_public_2(cur):
    cur.execute("SELECT email FROM public.users WHERE rol='superadmin' AND activ=true ORDER BY id LIMIT 1")
    return cur.fetchone()


def insert_public_2(cur, m):
    cur.execute("INSERT INTO public.metrici_sanatate "
                "(ram_procent, disc_procent, load1, load15, teste, conexiuni_db, erori_noi) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s)", (m["ram_procent"], m["disc_procent"], m["load1"], m["load15"], m["teste"],
                                                  m["conexiuni_db"], m["erori_noi"]))


def metrici_recente(cur, minute):
    """[(creat_la, load15, teste, ram_procent, conexiuni_db)] din ultimele `minute` minute ale buclei de sănătate (core/alerta_load.py;
    [296] RAM-ul și conexiunile alertează și ele numai ținute)."""
    cur.execute("SELECT creat_la, load15, coalesce(teste, false), ram_procent, conexiuni_db FROM public.metrici_sanatate "
                "WHERE creat_la > now() - make_interval(mins => %s) ORDER BY creat_la", (minute,))
    return cur.fetchall()


def select_public_3(cur, tenant_id):
    cur.execute("SELECT accounting_firm_id FROM public.tenants WHERE id = %s", (tenant_id,))
    return cur.fetchone()


def delete_public(cur):
    # [lotul 13, deficiența 560] un link folosit sau expirat rămâne 30 de zile (numai amprenta lui, `token_hash`), ca al doilea clic să afle
    # „Contul e deja activat — intră cu emailul și parola”, nu „link invalid”; `cont_din_token_activare` cere în continuare NOT folosit
    cur.execute("DELETE FROM public.tokene_activare WHERE expira < now() - interval '30 days'")


def insert_public_3(cur, user_id, interval_sql, _hash_tok, tok):
    cur.execute("INSERT INTO public.tokene_activare (token_hash, user_id, expira) "
                "VALUES (%s, %s, now() + (%s)::interval)", (_hash_tok(tok), user_id, interval_sql))


def select_firma_profil(cur):
    cur.execute("SELECT regim_fiscal, platitor_tva, tip_decont, operatiuni_ic, tip_firma, "
                "platitor_tva_anaf_inceput, inreg_art317 FROM firma_profil LIMIT 1")
    return cur.fetchone()


def select(cur):
    cur.execute("SELECT to_regclass('salariati')")


def select_salariati(cur):
    cur.execute("SELECT count(*) FROM salariati WHERE (data_incetare IS NULL OR data_incetare >= CURRENT_DATE) AND (data_angajare IS NULL OR data_angajare <= CURRENT_DATE)")
    return cur.fetchone()


def select_public_4(cur, tid):
    cur.execute("SELECT tip, an, luna FROM public.declaratii_depuse_curente WHERE tenant_id=%s", (tid,))
    return cur.fetchall()


def perioade_depuse_termene(cur, tid):
    """În luna de trimestru o D100 poate acoperi reținerea, profitul sau ambele."""
    from xml.etree import ElementTree as ET
    depuse = {tuple(r) for r in select_public_4(cur, tid) if r[0] != "d100"}
    cur.execute("SELECT an,luna,randuri,xml FROM public.declaratii_depuse WHERE tenant_id=%s AND tip='d100' ORDER BY nr_depunere", (tid,))
    for an, luna, randuri, xml in cur.fetchall():
        pozitii = (randuri or {}).get("obligatii", [])
        if xml:
            try:
                pozitii = ET.fromstring(xml).findall(".//{*}obligatie")
            except (TypeError, ValueError, ET.ParseError):
                pass
        coduri = {str(o.get("cod_oblig")) for o in pozitii} - {"None"}
        if not coduri & {"604", "690", "103", "121"}:
            # Depunerea marcată din afara aplicației ori preluată fără sumă nu are coduri: acoperă toată luna, ca până acum. Cu alte coduri
            # acoperă numai obligația unică a lunii (`termene_api`: la două obligații pe aceeași lună rămân amândouă vizibile).
            depuse.add(("d100", an, luna))
            if not coduri:
                depuse.add(("d100", an, luna, "%02d/%d" % (luna, an)))
                if luna in (3, 6, 9, 12):
                    depuse.add(("d100", an, luna, "T%d/%d" % (luna // 3, an)))
        if coduri & {"604", "690"}:
            depuse.add(("d100", an, luna, "%02d/%d" % (luna, an)))
        if coduri & {"103", "121"} and luna in (3,6,9,12):
            depuse.add(("d100", an, luna, "T%d/%d" % (luna//3, an)))
    return depuse


def select_firma_profil_2(cur):
    cur.execute("SELECT platitor_tva FROM firma_profil LIMIT 1")
    return cur.fetchone()


def select_facturi(cur, factura_id):
    cur.execute("SELECT moneda FROM facturi WHERE id=%s", (factura_id,))
    return cur.fetchone()


def select_public_5(cur, coada_id):
    cur.execute("SELECT tip, perioada, creat_de_id, cabinet_id, fel, payload, tenant_id FROM public.declaratii_coada WHERE id=%s",
                (coada_id,))
    return cur.fetchone()


def select_public_6(cur, tenant_id):
    cur.execute("SELECT u.email FROM public.users u JOIN public.user_tenants ut ON ut.user_id=u.id "
                "WHERE ut.tenant_id=%s AND u.rol='client' AND u.activ=true LIMIT 1", (tenant_id,))
    return cur.fetchone()


def select_public_7(cur, tenant_id):
    cur.execute("SELECT nume FROM public.tenants WHERE id=%s", (tenant_id,))
    return cur.fetchone()


def select_public_8(cur, tenant_id):
    cur.execute("""SELECT u.id FROM public.users u
                JOIN public.user_tenants ut ON ut.user_id = u.id
                WHERE ut.tenant_id = %s AND u.rol = 'client'
                ORDER BY u.id LIMIT 1""", (tenant_id,))
    return cur.fetchone()


def select_public_9(cur, email, exclude_user_id):
    cur.execute("SELECT id FROM public.users WHERE lower(email)=%s AND id<>%s", (email, exclude_user_id))
    return cur.fetchone()


def insert_public_4(cur, tenant_id, actiune, detaliu, autor_id):
    cur.execute("INSERT INTO public.urme_portal (tenant_id, actiune, detaliu, autor_id) "
                "VALUES (%s, %s, %s, %s)", (tenant_id, actiune, detaliu, autor_id))


def select_public_10(cur, tenant_id, tip, perioada):
    cur.execute("SELECT 1 FROM public.declaratii_coada "
                "WHERE tenant_id=%s AND tip=%s AND perioada=%s LIMIT 1", (tenant_id, tip, perioada))
    return cur.fetchone()


def select_public_11(cur, tenant_id, tip, an, luna):
    cur.execute("SELECT 1 FROM public.declaratii_depuse "
                "WHERE tenant_id=%s AND tip=%s AND an=%s AND luna=%s LIMIT 1", (tenant_id, tip, an, luna))
    return cur.fetchone()


def select_inregistrari(cur, schema, nota_id):
    cur.execute(f"SELECT data FROM {schema}.inregistrari WHERE id=%s", (nota_id,))
    return cur.fetchone()


def select_facturi_2(cur, schema, sfarsit, _d, an, luna):
    cur.execute(f"""SELECT count(*) FROM {schema}.facturi
                WHERE status IN ('ciorna','de_recunoscut')
                  AND data_emitere >= %s AND data_emitere < %s""", (_d(an, luna, 1), sfarsit))
    return cur.fetchone()


def select_inregistrari_2(cur, schema, sfarsit, _d, an, luna):
    cur.execute(f"""SELECT count(*) FROM {schema}.inregistrari
                WHERE status='ciorna' AND data >= %s AND data < %s""", (_d(an, luna, 1), sfarsit))
    return cur.fetchone()


def numara_note_validate_luna(cur, schema, an, luna):
    """[17.5-N, AC058] Numărul NOTELOR (rânduri din `inregistrari`, nu linii) validate în luna (an, luna): de la prima zi a lunii până înaintea
    primei zile a lunii următoare. Ciornele nu se numără. Citește, nu scrie."""
    inceput = "%04d-%02d-01" % (an, luna)
    urmatoarea = "%04d-%02d-01" % ((an + 1, 1) if luna == 12 else (an, luna + 1))
    cur.execute(f"""SELECT count(*) FROM {schema}.inregistrari
                WHERE status = 'validata' AND data >= %s AND data < %s""", (inceput, urmatoarea))
    r = cur.fetchone()
    return int(list(r.values())[0] if isinstance(r, dict) else r[0])


def select_2(cur, schema, numar, _SURSE_Z):
    cur.execute("SELECT id, data, sursa FROM %s.inregistrari "
                "WHERE sursa = ANY(%%s) AND numar = %%s LIMIT 1" % schema, (list(_SURSE_Z), numar))
    return cur.fetchone()


def select_bonuri(cur, schema):
    cur.execute(f"""SELECT count(*) FROM {schema}.bonuri
                WHERE status='de_verificat' AND creat_la < now() - interval '3 days'""")
    return cur.fetchone()


def select_casa_operatiuni(cur, schema):
    cur.execute(f"""SELECT count(*) FROM {schema}.casa_operatiuni co
                JOIN {schema}.inregistrari i ON i.id = co.inregistrare_id
                WHERE i.status='ciorna' AND co.creat_la < now() - interval '3 days'""")
    return cur.fetchone()


def select_inregistrari_linii(cur, schema, sfarsit):
    cur.execute(f"""
                    SELECT l.cont_debit, l.cont_credit, l.suma
                    FROM {schema}.inregistrari_linii l
                    JOIN {schema}.inregistrari i ON i.id = l.inregistrare_id
                    WHERE i.data < %s AND i.status = 'validata'
                """, (sfarsit,))   # [AC989] evidența = notele validate, ca balanța; ciornele nu intră în solduri
    return cur.fetchall()


def select_solduri_initiale(cur, schema):
    cur.execute(f"SELECT cont, SUM(sold_debitor) - SUM(sold_creditor) FROM {schema}.solduri_initiale GROUP BY cont")
    return cur.fetchall()


def select_public_12(cur, tenant_id, actx):
    cur.execute("""SELECT schema_name FROM public.tenants
                WHERE id=%s AND accounting_firm_id=%s""", (tenant_id, actx["firm"]))
    return cur.fetchone()


def select_public_13(cur, flag, ctx):
    cur.execute("SELECT %s FROM public.users WHERE id = %%s" % flag, (ctx["uid"],))
    return cur.fetchone()


def insert_public_5(cur, uid, tenant_id, fapt, _json_audit):
    cur.execute("INSERT INTO public.audit_log (user_id, tenant_id, actiune, detalii) "
                "VALUES (%s, (SELECT id FROM public.tenants WHERE id = %s), %s, %s)", (uid, tenant_id, "DEZLEGARE nota-factura", _json_audit.dumps(fapt)))


def select_facturi_3(cur, schema, f):
    """Aceeași factură = același număr, același terț, aceeași dată ȘI aceeași direcție. [16.10.2026, lotul 6 pct.1b, clasa 277] Fără
    direcție, o factură PRIMITĂ de la clientul X, cu numărul și data uneia EMISE către X, ieșea „duplicat” și nu se mai importa.
    [lotul 11, decizia 10.3 pct.4 — CUI-ul se păstrează fără „RO”] terțul se compară în FORMA PĂSTRATĂ (`cui_forma`), pe ambele părți:
    triggerul `trg_cui_fara_ro` scrie „14399840”, XML-ul aduce „RO14399840”, iar documentele de dinainte au rămas cu „RO” — comparat
    brut, al doilea import nu-și găsea factura și cădea în cheia unică a numărului (500 / refuz fals)."""
    from core import cui_forma as _cf
    # [lotul 12, 477] și aceeași SERIE: factura introdusă de mână o poartă separat (două facturi ale aceluiași furnizor, din aceeași zi, cu
    # același număr în serii diferite sunt două facturi); cea din XML n-o are (numărul BT-1 o cuprinde) — gol pe ambele părți
    cur.execute(f"""SELECT id FROM {schema}.facturi
                WHERE numar=%s AND {_cf.SQL.format(c="tert_cui")}=%s AND data_emitere=%s AND directie=%s
                  AND COALESCE(serie, '') = %s""",
                (f["numar"], _cf.stocare(f["tert_cui"]) or "", f["data_emitere"], f["directie"], f.get("serie") or ""))
    return cur.fetchone()


def factura_emisa_cu_numarul(cur, schema, numar):
    """[lotul 10, C73 / U2] Factura emisă fără serie care poartă deja `numar` (cheia `facturi_numar_emisa_uniq`, pe care o lovește
    importul): (data_emitere, tert_nume), sau None."""
    # [lotul 12, 252] aceeași mulțime ca cheia: fără facturile deschise preluate (numerele programului vechi)
    from core import nomenclator_status_factura as _nsf
    cur.execute(f"""SELECT data_emitere, tert_nume FROM {schema}.facturi
                WHERE directie='emisa' AND COALESCE(serie,'')='' AND numar=%s AND {_nsf.clauza_fara_sold_preluat(None)} LIMIT 1""",
                (numar,))
    return cur.fetchone()


def insert_facturi(cur, schema, _stare, f):
    # [lotul 12, 477] `serie`: factura primită introdusă de mână are seria separat (cea din XML n-o are: None)
    cur.execute(f"""INSERT INTO {schema}.facturi
                (numar, data_emitere, data_scadenta, total, tva, moneda, directie, status,
                 xml, tert_nume, tert_cui, serie, tert_adresa, tert_oras, tert_judet, tert_tara)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id""", (f["numar"], f["data_emitere"], f["data_scadenta"], f["total"], f["tva"],
                 f["moneda"], f["directie"], _stare, f["xml"], (f["tert_nume"] or "")[:255],
                 (f["tert_cui"] or "")[:30], f.get("serie") or None,
                 # [AC965] adresa furnizorului din XML (D406 și fișa lui o cer)
                 f.get("tert_adresa") or None, f.get("tert_oras") or None, f.get("tert_judet") or None, f.get("tert_tara") or "RO"))
    return cur.fetchone()


def insert_factura_linii(cur, schema, fid, ln):
    # [lotul 12, C104] unitatea de măsură a liniei (BT-130 din XML, `efactura_send.um_din_unece`; la factura de mână, cea scrisă); lipsă ->
    # implicitul coloanei. Înainte nu se scria: 50 m de cablu și 12,5 kg de detergent intrau în „buc”
    cur.execute(f"""INSERT INTO {schema}.factura_linii
                (factura_id, descriere, cantitate, pret_unitar, cota_tva, valoare_neta, nivel_document, um)
                VALUES (%s,%s,%s,%s,%s,%s,%s,COALESCE(%s, 'buc'))""", (fid, ln["descriere"][:255], ln["cantitate"], ln["pret_unitar"], ln["cota_tva"],
                                                   # [lotul 11, C82] BT-131 din XML, exact (`tva_calcul.net_linie`)
                                                   ln.get("valoare_neta"),
                                                   # [lotul 11, C80] reducerea / taxa la nivelul facturii (BG-20 / BG-21), nu un articol
                                                   bool(ln.get("nivel_document")), ln.get("um") or None))
