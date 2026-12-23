"""Contracte Z3 exercitate fără apel la furnizori externi."""
import hashlib
import os
import re
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

import pytest
from core import d406_stocuri, uc_comun

RAD = Path(__file__).resolve().parents[1]
PROGRAM = "Răspundem la e-mailuri în zilele lucrătoare."
TERMEN = "Primești primul răspuns în cel mult o zi lucrătoare de la trimiterea sesizării sau a e-mailului de suport."


def continut(nume):
    return (RAD / nume).read_text(encoding="utf-8")


def test_AC664_termenul_urmeaza_programului_in_textul_public():
    from main import _termeni_public_md
    public = _termeni_public_md(continut("TERMENI_SI_CONDITII.md"))
    assert PROGRAM in public
    dupa = public.split(PROGRAM, 1)[1]
    assert dupa.lstrip().startswith(TERMEN), dupa[:180]


def test_AC664_disponibilitatea_ramane_identica():
    text = (RAD / "TERMENI_SI_CONDITII.md").read_bytes()
    sectiune = text[text.index(b"## 10. "):text.index(b"## 11. ")]
    assert hashlib.sha256(sectiune).hexdigest() == "53b214ce93726547922c8214048dc707769ba133336af83998a146f54e9d4db5"


@pytest.mark.parametrize("obiect,ora", [("Canal de suport + SLA", "17:24"), ("preț", "17:20")],
                         ids=["AC664", "AC663"])
def test_deciziile_din_lansare(obiect, ora):
    text = continut("LANSARE.md")
    assert re.search(r"15\.12\.2026[^\n]*" + ora, text)
    if ora == "17:24":
        randuri = [l for l in text.splitlines() if obiect in l]
        assert len(randuri) == 1 and "DESCHIS" not in randuri[0].upper()
        assert "zi lucrătoare" in randuri[0]
    else:
        assert re.search(r"(?:din|începând cu) prima lună", text, re.I)


def test_AC663_marketing_retrage_oferta():
    text = " ".join(continut("MARKETING.md").casefold().split())
    assert not re.search(r"12 luni gratuit|gratuit(?:e)? (?:timp de )?12 luni", text)
    assert re.search(r"(?:din|începând cu) prima lună", text)


def test_AC663_treptele_generale_publicate():
    text = continut("TERMENI_SI_CONDITII.md")
    for rand in ("| primele 20 | 10 lei |", "| de la a 21-a la a 50-a | 8 lei |", "| peste 50 | 6 lei |"):
        assert rand in text
    assert "280 lei pe lună" in text


@pytest.mark.parametrize("trimis,dezabonat,stare", [(False, False, "esuat"), (False, True, "dezabonat"), (True, False, "trimis")])
def test_AC730_rezultatul_pe_adresa(trimis, dezabonat, stare):
    email = "proba.p1@example.invalid"
    with patch.object(uc_comun._obs, "trimite_email_html", return_value=trimis) as transport:
        with patch.object(uc_comun, "_dezabonata", return_value=dezabonat):
            rand, = uc_comun._trimite_recomandari([email], "Mesaj de probă", "Z3")
    assert transport.call_count == 1
    assert (rand["email"], rand["stare"]) == (email, stare)
    if stare == "esuat":
        assert str(rand.get("motiv") or "").strip(), "Refuzul nu explică motivul disponibil contabilului"


def test_AC614_soldurile_intervalului_si_ajustarea_fara_cantitate():
    miscari = [
        dict(data="2026-10-10", tip="intrare", cantitate=10, valoare=100),
        dict(data="2026-10-24", tip="ajustare", cantitate=0, valoare="21.67"),
        dict(data="2026-11-01", tip="iesire", cantitate=4, valoare=40),
    ]
    s = d406_stocuri.solduri(miscari, "2026-10-21", "2026-10-31")
    assert [s[k] for k in ("open_q", "open_v", "close_q", "close_v")] == [10, 100, 10, Decimal("121.67")]


def test_AC613_constructorul_anual_pastreaza_activul_si_antetul():
    from xml.etree import ElementTree as ET
    from core import db, d406, d406_active
    from core.mediu_test import verifica
    from core.repo_mijloace_fixe import active_pentru_d406
    from core.test_d406_active_duk import _cu_antet
    verifica(os.environ)
    db.init_pool()
    with db.get_conn() as conn, conn.cursor() as cur:
        cur.execute("SELECT schema_name FROM public.tenants WHERE nume=%s", ("F2 Profit Amortizare SRL",))
        schema, = cur.fetchone()
    with db.get_conn(schema) as conn, conn.cursor() as cur:
        profil, *_ = d406.pull(conn, schema, 2026, 12)
        randuri = active_pentru_d406(cur, schema, 2026)
        coloane = [d[0] for d in cur.description]
        active = [dict(zip(coloane, r)) for r in randuri]
    doc = ET.fromstring(d406_active.xml_d406_anual_active(_cu_antet(profil), active, 2026))
    assert doc.tag.endswith("}AuditFile")
    assert doc.findtext(".//{*}HeaderComment") == "A"
    assert "MF-001" in [n.text for n in doc.findall(".//{*}AssetID")]


def test_AC457_doua_commituri_un_eveniment_si_rollback():
    """Două commituri ale cererii, o singură urmă. Tranzacția abandonată nu lasă eveniment."""
    from core import db,jurnal_actiuni as J
    from types import SimpleNamespace
    import psycopg2
    from uuid import uuid4
    from core import mediu_test
    mediu_test.verifica()
    db.init_pool()
    marque=uuid4().hex;route=f"/tenants/{{tenant_id}}/probe-jurnal-{marque}"
    # Administrator sintetic din snapshot și firmă a aceluiași cabinet.
    # Un administrator diferit poate fi indicat explicit în sesiunea de recepție.
    email = os.environ.get("EMAIL_TEST") or "patron@prisma-cont.test"
    with db.get_conn() as cn,cn.cursor() as c:
        c.execute("""SELECT u.id, u.accounting_firm_id, t.id
                     FROM public.users u JOIN public.tenants t
                     ON t.accounting_firm_id = u.accounting_firm_id
                     WHERE u.email=%s AND u.activ AND u.rol='admin_firma'
                     ORDER BY t.id LIMIT 1""", (email,))
        identitate = c.fetchone()
        assert identitate is not None, "Pregătește administratorul sintetic și o firmă a cabinetului său."
        user,cab,tid = identitate
    ctx={"uid":user,"firm":cab,"rol":"admin_firma"}
    def evenimente():
        with db.get_conn() as cn,cn.cursor() as c:
            c.execute("SELECT id,autor,firma_id,cabinet_id,descriere,cod_operator FROM public.jurnal_actiuni WHERE felul=%s",("POST "+route,))
            return c.fetchall()
    for confirma in (False,True):
        tok=J.porneste({"method":"POST","route":SimpleNamespace(path=route),"path_params":{"tenant_id":tid}},ctx)
        try:
            with db.get_conn() as cn,cn.cursor() as c:
                c.execute("CREATE TEMP TABLE proba_"+marque+"(n int) ON COMMIT DROP")
                c.execute("INSERT INTO proba_"+marque+" VALUES (1)")
                if confirma:
                    cn.commit()
                    c.execute("CREATE TEMP TABLE proba_"+marque+"(n int) ON COMMIT DROP")
                    c.execute("INSERT INTO proba_"+marque+" VALUES (2)")
                    cn.commit()
                else:cn.rollback()
        finally:J.opreste(tok)
        ev=evenimente()
        assert len(ev)==int(confirma),ev
    ident,autor,firma,cabinet,desc,cod=ev[0]
    assert (autor,firma,cabinet)==("om",tid,cab) and desc and cod
    # Rolul cu care rulează aplicația în mediul rulării adaugă evenimente, dar nu le poate modifica și nu le poate șterge. Proba se face
    # cu acel rol, fără schimbare de rol: contul de test al serverului nu este membru al rolului de producție, iar SET ROLE ar fi
    # refuzat înaintea probei. Este aceeași probă ca în core/test_jurnal_actiuni_17_5_L2.py.
    with db.get_conn() as cn,cn.cursor() as c:
        for cmd in ("UPDATE public.jurnal_actiuni SET descriere='X' WHERE id=%s","DELETE FROM public.jurnal_actiuni WHERE id=%s"):
            c.execute("SAVEPOINT inainte")
            with pytest.raises(psycopg2.errors.InsufficientPrivilege):c.execute(cmd,(ident,))
            c.execute("ROLLBACK TO SAVEPOINT inainte")
    assert evenimente()==ev




@pytest.mark.parametrize("firme,luna,asteptat",[(3,1,30),(4,1,40),(3,13,30),(30,1,280)])
def test_AC663_audit3_tariful_citit_din_documente(firme,luna,asteptat):
    text=continut("TERMENI_SI_CONDITII.md")
    tarife=[]
    for treapta in ("primele 20","de la a 21-a la a 50-a","peste 50"):
        m=re.search(r"\|\s*"+treapta+r"\s*\|\s*(\d+) lei\s*\|",text)
        assert m,treapta
        tarife.append(int(m[1]))
    total=min(20,firme)*tarife[0]+min(30,max(0,firme-20))*tarife[1]+max(0,firme-50)*tarife[2]
    assert total==asteptat,(luna,firme,tarife,total)
    for nume in ("LANSARE.md","MARKETING.md"):
        assert re.search(r"(?:din|începând cu) prima lună",continut(nume),re.I),(nume,luna,total)


def test_AC457_audit3_cabinetul_vede_doar_evenimentul_propriu():
    """Două cabinete sintetice, același text, evenimente distincte. Drepturile sunt cele ale serviciului."""
    from uuid import uuid4
    from core import db,jurnal_actiuni as J,uc_jurnal_actiuni as uc
    db.init_pool()
    marque=uuid4().hex
    with db.get_conn() as cn,cn.cursor() as c:
        c.execute("SELECT DISTINCT ON (accounting_firm_id) id,accounting_firm_id FROM public.users WHERE rol='admin_firma' AND email LIKE '%.test' AND accounting_firm_id IS NOT NULL ORDER BY accounting_firm_id,id LIMIT 2")
        cabins=c.fetchall()
        if len(cabins)!=2:raise RuntimeError("Profilul cere două cabinete sintetice cu administrator.")
        ctxs=[dict(uid=uid,firm=cab,rol="admin_firma") for uid,cab in cabins]
        try:
            ids=[J.inregistreaza(c,felul=marque,descriere="Verificare "+marque,cabinet_id=p["firm"],uid=p["uid"],rol=p["rol"]) for p in ctxs]
            for p,ident in zip(ctxs,ids):
                rezultate=J.lista(c,uc._perimetru_cabinet(cn,p),{"fel":marque})
                assert rezultate["total"]==1 and [r["id"] for r in rezultate["randuri"]]==[ident],rezultate
        finally:cn.rollback()


@pytest.mark.parametrize("document",["MARKETING.md","LANSARE.md"])
@pytest.mark.parametrize("regula",[
    r"12\s+luni.{0,12}gratuit|gratuit.{0,24}12\s+luni",
    r"(?:maxim\w*|limit\w*)?\s*(?:3|trei)\s+firme\s*(?:/|pe|per)\s*cabinet",
    r"model de preț post.fondator[^\n]*deschis"
],ids=["oferta_12_luni","plafon_3_firme","pret_deschis"])
def test_AC663_promisiunile_active_din_ambele_documente(document,regula):
    text=continut(document).casefold()
    assert not re.search(regula,text), (document,regula)
