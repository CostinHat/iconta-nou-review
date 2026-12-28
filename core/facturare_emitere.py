# -*- coding: utf-8 -*-
"""core/facturare_emitere.py — factura de abonament, emisă din firma FISCALOS pe drumul obișnuit. [17.5-Z25, AC1031]

`emite` = o tranzacție pe schema firmei emitente: factura (serie, număr, notă contabilă, eveniment în jurnal) și rândul din `facturi_cabinet`, ori
amândouă, ori niciuna. SPV-ul și emailul pleacă după commit: eșecul lor nu desface factura și se poate relua, fiecare separat.
"""
import base64
import datetime
from decimal import ROUND_HALF_UP, Decimal

from core import abonament as A
from core import facturare_cabinete as F
from core.common import cate, cfg, esc

LUNI = ("ianuarie", "februarie", "martie", "aprilie", "mai", "iunie", "iulie", "august", "septembrie", "octombrie", "noiembrie", "decembrie")
CONT_VENIT = "704"


def _luna(d):
    return "%s %d" % (LUNI[d.month - 1], d.year)


def _firme(n):
    """1 firmă, 19 firme, 20 de firme, 101 firme."""
    return cate(n, "firmă", "firme")


def linii(randuri, cod_plata):
    """Liniile facturii din rândurile păstrate la pregătire. Codul de plată stă pe prima linie: ajunge și în PDF, și în e-Factura."""
    iese = []
    for r in randuri:
        luna, n, suma = datetime.date.fromisoformat(r["luna"]), int(r["cantitate"]), Decimal(r["suma"])
        firme = _firme(n)
        if r["fel"] == "documente peste limită":
            iese.append(_linie("Documente citite peste limita de %s pe firmă, %s" % (cate(A.DOCUMENTE_INCLUSE, "document", "documente"), _luna(luna)), n, A.PRET_DOCUMENT))
            if n * A.PRET_DOCUMENT != suma:
                raise F.Refuz("Rândul documentelor nu se potrivește cu tariful. Recalculează factura.")
        elif r["fel"] == "documente pregătite de AI":   # [17.5-Z6, AC927 C8] un singur rând, cu nivelurile, depășirea și ambele subtotaluri
            from core import asistent_ai_pret as _p
            calc = _p.cabinet({i: (int(n), int(m)) for i, (n, m) in enumerate(r["pe_firma"])}, versiune=r["versiune"])
            if _p.lei(calc["total"]) != suma or str(_p.lei(calc["baza"])) != r["baza"] or str(_p.lei(calc["adaos"])) != r["adaos"]:
                raise F.Refuz("Rândul documentelor pregătite de AI nu se potrivește cu tariful. Recalculează factura.")
            iese.append(_linie("Documente pregătite de AI, %s — peste noapte: %s; imediat: %s; peste limita lunară pe firmă (%s): %s; bază %s lei; "
                               "adaos imediat %s lei" % (_luna(luna), r["noapte"], r["imediat"], cate(_p.INCLUSE, "document inclus", "documente incluse"),
                                                         r["peste"], r["baza"].replace(".", ","), r["adaos"].replace(".", ",")), 1, suma))
        elif r["fel"] == "firme adăugate în anul plătit":
            iese.append(_linie("Abonament iConta.eu, %s: firmele adăugate în anul plătit (%s în total)" % (_luna(luna), firme), 1, suma))
        else:
            iese.append(_linie("Abonament iConta.eu, %s: %s" % (_luna(luna), firme), 1, suma))
    if iese:
        iese[0]["descriere"] += ". Cod de plată: %s" % cod_plata
    return iese


def _linie(descriere, cantitate, pret):
    return {"descriere": descriere, "cantitate": str(cantitate), "um": "buc", "pret_unitar": str(pret), "cota_tva": 0, "cont_venit": CONT_VENIT}


def firma_emitenta(cur):
    """(id, schema) ale firmei FISCALOS din aplicație, după CUI-ul din configurare. Zero sau două potriviri = refuz, nu o alegere."""
    cui = "".join(c for c in cfg("FACTURARE_CUI_EMITENT") if c.isdigit())
    if not cui:
        raise F.Refuz("Firma care emite facturile de abonament nu este setată pe server.")
    cur.execute("SELECT id, schema_name FROM public.tenants WHERE activ AND regexp_replace(coalesce(cui, ''), '\\D', '', 'g') = %s", (cui,))
    r = cur.fetchall()
    if len(r) != 1:
        raise F.Refuz("Firma care emite facturile de abonament are %s în aplicație. Trebuie să existe una singură." % (
            cate(len(r), "fișă activă", "fișe active") if r else "nicio fișă activă"))
    return tuple(r[0].values()) if isinstance(r[0], dict) else tuple(r[0])


def _emitent(tenant_id, azi, tert_platitor):
    def lucru(conn, f, ab, scadenta):
        from core import facturi_api, jurnal_actiuni, uc_comun
        if uc_comun._platitor_tva_firma(conn):
            # Prețurile publicate sunt finale (Termeni §11): la plătitor, TVA-ul se scoate din preț, nu se adaugă.
            raise F.Refuz("Firma emitentă e plătitoare de TVA. Prețurile publicate includ TVA, iar factura de abonament e scrisă pentru neplătitor.")
        try:
            r = facturi_api.emite_factura(
                conn, linii(f["randuri"], ab["cod_plata"]), tert_nume=ab["denumire"], tert_cui=ab["cui"], tert_adresa=ab["adresa"], tert_oras=ab["oras"],
                tert_judet=ab["judet"], data_emitere=azi.isoformat(), data_scadenta=scadenta.isoformat(), platitor_tva=False,
                tert_platitor_tva=tert_platitor, cere_adresa=True, raspunsuri_ai={})
        except ValueError as e:      # refuzurile obișnuite ale emiterii (firma emitentă fără serie, dată sub ultima factură): motivul ajunge în Admin
            raise F.Refuz(str(e)) from e
        if not r.get("factura_id"):
            raise F.Refuz(r.get("mesaj") or "Factura nu s-a emis.")
        if Decimal(str(r["total"])).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) != f["total"]:
            raise F.Refuz("Totalul emis (%s lei) diferă de cel pregătit (%s lei)." % (r["total"], f["total"]))
        jurnal_actiuni.actiune(f["cabinet_id"], "a emis factura de abonament nr. %s" % r["numar"])   # evenimentul cererii, scris la commit
        return {"tenant_id": tenant_id, "factura_id": r["factura_id"], "serie": r.get("serie"), "numar": r["numar"]}
    return lucru


def emite(fid, uid, azi):
    """Emite și trimite. Întoarce {numar, spv, email}; `spv` și `email` spun fiecare dacă a plecat."""
    from core import db, uc_comun, uc_coada
    with db.get_conn() as conn, conn.cursor() as cur:
        tenant_id, schema = firma_emitenta(cur)
        cur.execute("SELECT a.cui, a.cabinet_id, a.email_facturi FROM public.facturi_cabinet f JOIN public.abonament_cabinet a USING (cabinet_id) WHERE f.id = %s", (fid,))
        c = cur.fetchone()
        rele, buna = adrese_respinse(cur, c[1], c[2]) if c else ([], True)
        if rele and not buna:       # [AC1031 B.8] factura nu pleacă spre o adresă care respinge
            raise F.Refuz("Emailul către %s a fost respins. Factura se emite după ce cabinetul are o adresă bună." % ", ".join(rele))
    tert_platitor = uc_comun._platitor_tva_tert(c[0] if c else None)     # apel ANAF, înaintea tranzacției
    de_la = uc_coada.inceputul_scrierii()
    with db.get_conn(schema) as conn:
        r = F.emite(conn, fid, uid, _emitent(tenant_id, azi, tert_platitor), azi)
        from core import facturare_job
        from core.pdf_util import serie_nr
        with conn.cursor() as cur:
            cur.execute("SELECT cabinet_id FROM public.facturi_cabinet WHERE id = %s", (fid,))
            cab = cur.fetchone()[0]
        facturare_job.anunta(conn, cab, "factura_abonament_noua", "Factura de abonament %s este emisă. O găsești în Setări cont › Abonament."
                             % serie_nr(r.get("serie"), r["numar"]))
        conn.commit()
    from core import observare
    try:
        uc_coada.note_interne_schema(schema, None, de_la)
    except Exception as e:  # noqa: BLE001 — factura e emisă; nota rămâne ciornă, iar eșecul ajunge la operator
        observare.esec_secundar("nota facturii de abonament %s" % fid, e)
    return {"numar": r["numar"], "spv": trimite_spv(fid), "email": trimite_email(fid)}


def _emisa(cur, fid):
    cur.execute("""SELECT f.id, f.cabinet_id, f.tenant_id, f.factura_id, f.total, f.scadenta, a.cod_plata, a.email_facturi, t.schema_name
                   FROM public.facturi_cabinet f JOIN public.abonament_cabinet a USING (cabinet_id) JOIN public.tenants t ON t.id = f.tenant_id
                   WHERE f.id = %s AND f.stare = 'emisa'""", (fid,))
    r = cur.fetchone()
    if not r:
        raise F.Refuz("Factura nu este emisă.")
    return dict(zip(("id", "cabinet_id", "tenant_id", "factura_id", "total", "scadenta", "cod_plata", "email_facturi", "schema"), r))


def trimite_spv(fid):
    """Același drum ca «Trimite în SPV»; o factură deja trimisă nu pleacă a doua oară."""
    from core import db, efactura_trimitere, observare, spv_conector
    from core.facturi_recurente import STARI_SPV_PLECATA
    with db.get_conn() as conn, conn.cursor() as cur:
        f = _emisa(cur, fid)
    try:
        with db.get_conn(f["schema"]) as conn:
            principal = spv_conector.principal_pentru_schema(conn, f["schema"])
        r = efactura_trimitere.trimite(f["schema"], f["factura_id"], principal, mediu=cfg("EFACTURA_MEDIU", "prod"))
    except Exception as e:  # noqa: BLE001 — factura rămâne emisă; motivul se vede în Admin
        observare.esec_secundar("trimiterea în SPV a facturii de abonament %s" % fid, e)
        return {"plecat": False, "motiv": str(e) if isinstance(e, ValueError) else "Trimiterea în SPV nu a reușit."}
    plecat = r.get("stare") in STARI_SPV_PLECATA
    return {"plecat": plecat, "motiv": None if plecat else r.get("mesaj") or "; ".join(r.get("erori") or []) or r.get("stare")}


def destinatari(cur, cabinet_id, email_facturi=None):
    """Șeful de cabinet (adresa confirmată la înscriere) și, dacă a adăugat-o, adresa pentru facturi."""
    cur.execute("SELECT email FROM public.users WHERE accounting_firm_id = %s AND rol = 'admin_firma' AND activ ORDER BY id LIMIT 1", (cabinet_id,))
    r = cur.fetchone()
    return list(dict.fromkeys(x.strip().lower() for x in ((r[0] if r else None), email_facturi) if x and x.strip()))


def stari_email(cur, cabinet_id, adrese):
    """{adresa: (stare, momentul)}: ultimul mesaj de facturare trimis fiecărei adrese (cel cu datele de verificat ori o factură)."""
    iese = {}
    for adresa in adrese:
        cur.execute("""SELECT l.stare, l.creat_la FROM public.livrari_tranzactionale l WHERE split_part(l.cerere, ':', 3) = %s AND (
                         (l.cerere LIKE 'verificare_date:%%' AND split_part(l.cerere, ':', 2) = %s) OR (l.cerere LIKE 'abonament:%%' AND split_part(l.cerere, ':', 2)
                          IN (SELECT id::text FROM public.facturi_cabinet WHERE cabinet_id = %s))) ORDER BY l.id DESC LIMIT 1""", (adresa, str(cabinet_id), cabinet_id))
        r = cur.fetchone()
        if r:
            iese[adresa] = (r["stare"], r["creat_la"]) if isinstance(r, dict) else tuple(r)
    return iese


def adrese_respinse(cur, cabinet_id, email_facturi=None):
    """(adresele respinse de destinatar, mai rămâne vreuna bună). Neconfirmat ori fără răspuns nu înseamnă respins."""
    toate = destinatari(cur, cabinet_id, email_facturi)
    rele = [a for a, (stare, _m) in stari_email(cur, cabinet_id, toate).items() if stare == "refuz_destinatar"]
    return rele, len(rele) < len(toate)


def text_verificare(cabinet, date):
    from core import notificari
    randuri = "".join("<li>%s: <strong>%s</strong></li>" % (esc(et), esc(date.get(k) or "lipsește")) for k, et in (
        ("denumire", "Denumirea"), ("cui", "CUI"), ("adresa", "Adresa"), ("oras", "Localitatea"), ("judet", "Județul"), ("email_facturi", "A doua adresă de email pentru facturi")))
    return ("<div style='font-family:Arial,sans-serif;font-size:14px;color:#222'>Bună ziua,<br><br>Urmează prima factură de abonament iConta.eu pentru %s. "
            "Vă rugăm să verificați datele pe care o emitem:<ul>%s</ul><a href='%s/deschide/abonament'>Verifică și confirmă datele</a><br><br>"
            "Le găsiți și în aplicație, la Setări cont › Abonament.<br><br>Echipa iConta.eu</div>" % (esc(cabinet), randuri, esc(notificari._baza())))


def cere_date(cabinet_id):
    """[AC1031 B.7] Mesajul dinaintea primei facturi: probează adresa și cere confirmarea datelor. Pleacă numai la cererea administratorului."""
    import uuid
    from core import db, facturare_job, observare
    with db.get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT nume FROM public.accounting_firms WHERE id = %s AND NOT de_test", (cabinet_id,))
            c = cur.fetchone()
            if not c:
                raise F.Refuz("Cabinetul nu există sau este de test. Cabinetele de test nu se facturează.")
            F.asigura_abonament(cur, cabinet_id)
            camp = ("denumire", "cui", "adresa", "oras", "judet", "email_facturi")
            cur.execute("SELECT %s FROM public.abonament_cabinet WHERE cabinet_id = %%s" % ", ".join(camp), (cabinet_id,))
            date = dict(zip(camp, cur.fetchone()))
            catre = destinatari(cur, cabinet_id, date["email_facturi"])
        if not catre:
            raise F.Refuz("Cabinetul nu are un șef activ cu adresă de email.")
        facturare_job.anunta(conn, cabinet_id, "date_facturare", "Verifică datele de facturare: urmează prima factură de abonament. Le confirmi în Setări cont › Abonament.")
        conn.commit()
    corp = text_verificare(c[0], date)
    picate = [a for a in catre if not observare.trimite_email_html(a, "Verifică datele de facturare iConta.eu", corp, cerere="verificare_date:%d:%s:%s" % (cabinet_id, a, uuid.uuid4().hex))]
    return {"plecat": not picate, "motiv": "Nu a plecat către: %s." % ", ".join(picate) if picate else None}


def text_email(numar, total, scadenta, cod):
    from core.pdf_util import bani, data_ro
    return ("<div style='font-family:Arial,sans-serif;font-size:14px;color:#222'>Bună ziua,<br><br>Atașat găsiți factura de abonament iConta.eu %s, în valoare "
            "de %s, cu scadența la %s.<br><br>Plata se face prin transfer bancar, în contul de pe factură. La detaliile plății scrieți codul "
            "<strong>%s</strong>, ca să o recunoaștem.<br><br>Factura se vede și în aplicație, la Setări › Abonament.<br><br>Echipa iConta.eu</div>"
            % (esc(numar), esc(bani(total, "lei")), esc(data_ro(scadenta.isoformat())), esc(cod)))


def trimite_email(fid, din_nou=False):
    """O dată pe adresă: cererea poartă factura și adresa, deci reluarea nu trimite dublu. `din_nou` = «Retrimite»."""
    import uuid
    from core import db, facturi_api, factura_pdf, firma_profil_api, observare
    from core.pdf_util import serie_nr
    with db.get_conn() as conn, conn.cursor() as cur:
        f = _emisa(cur, fid)
        catre = destinatari(cur, f["cabinet_id"], f["email_facturi"])
    if not catre:
        return {"plecat": False, "motiv": "Cabinetul nu are un șef activ cu adresă de email."}
    with db.get_conn(f["schema"]) as conn:
        doc, profil = facturi_api.detalii_factura(conn, f["factura_id"]), firma_profil_api.citeste_profil(conn)
    numar = serie_nr(doc.get("serie"), doc.get("numar"))
    pdf = {"content": base64.b64encode(factura_pdf.genereaza_pdf(profil, doc)).decode(), "name": "factura_iconta_%s.pdf" % f["factura_id"]}
    corp, picate = text_email(numar, f["total"], f["scadenta"], f["cod_plata"]), []
    for adresa in catre:
        cerere = "abonament:%d:%s%s" % (fid, adresa, ":" + uuid.uuid4().hex if din_nou else "")
        if not observare.trimite_email_html(adresa, "Factura iConta.eu %s" % numar, corp, attachments=[pdf], cerere=cerere):
            picate.append(adresa)
    return {"plecat": not picate, "motiv": "Nu a plecat către: %s." % ", ".join(picate) if picate else None}
