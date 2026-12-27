"""Contraprobă de achiziție pentru AC1007. Test local pe aceeași aplicație, întreaga tranzacție PostgreSQL este reversibilă."""
from core import coada_api
from core.test_fluxuri_17_5_K56 import SCH, caz, firma, linie, manual, ok, req, rows  # noqa: F401


def test_AC1007_factura_de_achizitie_respinsa_reface_exact_intrarea(caz):
    uid, cab = rows(caz, "SELECT id,accounting_firm_id FROM public.users WHERE email='zt_a1@invalid'")[0]
    rows(caz, "SELECT set_config('iconta.utilizator',%s,true)", (str(uid),))
    p = manual("ACH-7", [linie("Marfă pentru magazie", 55, 10)], ["371"], zi="2026-11-07")
    fid = ok(req(caz, "POST", "facturi-primite/manual", p))["factura_id"]

    def miscari():
        return rows(caz, "SELECT cantitate,valoare,(anuleaza_id IS NOT NULL) FROM miscari_stoc WHERE factura_id=%s ORDER BY id", (fid,))

    assert miscari() == [(10, 550, False)]
    c = coada_api.pune_notele_in_coada(caz["conn"], cab, caz["tid"], uid)
    if not c:
        c = [{"coada_id": n} for n, in rows(caz, "SELECT id FROM public.declaratii_coada WHERE tenant_id=%s AND fel='nota' ORDER BY id LIMIT 1", (caz["tid"],))]
    assert coada_api.respinge(caz["conn"], c[0]["coada_id"], "Verificator", "Corectați factura",
                              cabinet_id_apelant=cab, schema_nota=SCH)["ok"]
    assert miscari() == [(10, 550, False), (-10, -550, True)]
    r = ok(req(caz, "POST", f"facturi/{fid}/contabilizeaza", params=dict(confirma=True)))
    assert r["stoc"]["stare"] == "intrat"
    dupa = [(10, 550, False), (-10, -550, True), (10, 550, False)]
    assert miscari() == dupa
    req(caz, "POST", f"facturi/{fid}/contabilizeaza", params=dict(confirma=True))
    assert miscari() == dupa
