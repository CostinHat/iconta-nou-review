"""Contract de autorizare, verificat în surse fără cereri HTTP și fără date de firmă."""
import ast
from functools import lru_cache
from pathlib import Path

RAD = Path(__file__).resolve().parents[1]
GARZI = {("auth_api", "schema_tenant"), ("auth_api", "tenantii_userului"),
         ("uc_comun", "_tenant_client"), ("uc_comun", "_schema_sau_404")}


@lru_cache(maxsize=None)
def modul(nume):
    cale = RAD / "main.py" if nume == "main" else RAD / "core" / (nume + ".py")
    noduri = ast.parse(cale.read_text()).body if cale.is_file() else []
    functii = {n.name: n for n in noduri if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
    aliasuri = {a.asname or a.name: a.name for n in noduri if isinstance(n, ast.ImportFrom) and n.module == "core" for a in n.names}
    return noduri, functii, aliasuri


def verifica_delegarea(nume, functie, vazute):
    if (nume, functie) in GARZI:
        return True
    if (nume, functie) in vazute:
        return False
    _, functii, aliasuri = modul(nume)
    if functie not in functii:
        return False
    importuri = dict(aliasuri)
    directe = {}
    for imp in ast.walk(functii[functie]):
        if isinstance(imp, ast.ImportFrom) and imp.module:
            if imp.module == "core":
                importuri.update({a.asname or a.name: a.name for a in imp.names})
            elif imp.module.startswith("core."):
                directe.update({a.asname or a.name: (imp.module.split(".")[-1], a.name) for a in imp.names})
    vizitate = vazute | {(nume, functie)}
    for apel in ast.walk(functii[functie]):
        if not isinstance(apel, ast.Call):
            continue
        if isinstance(apel.func, ast.Name):
            if verifica_delegarea(*directe.get(apel.func.id, (nume, apel.func.id)), vizitate):
                return True
        elif isinstance(apel.func, ast.Attribute) and isinstance(apel.func.value, ast.Name):
            nume_modul = importuri.get(apel.func.value.id)
            if nume_modul and verifica_delegarea(nume_modul, apel.func.attr, vizitate):
                return True
    return False


def test_AC710_firma_din_query_sau_model_este_delegata_politicii_de_acces():
    noduri, functii, _ = modul("main")
    modele = {n.name for n in noduri if isinstance(n, ast.ClassDef)
              and any(isinstance(c, ast.AnnAssign) and ast.unparse(c.target) == "tenant_id" for c in n.body)}
    acoperite = set()
    for nume, f in functii.items():
        decoratori = [d for d in f.decorator_list if isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute)
                      and ast.unparse(d.func.value) == "app" and d.args and isinstance(d.args[0], ast.Constant)]
        if not decoratori or all("{tenant_id}" in d.args[0].value for d in decoratori):
            continue
        din_corp = any(a.annotation and ast.unparse(a.annotation) in modele for a in f.args.args)
        din_query = any(a.arg == "tenant_id" for a in f.args.args)
        if din_query or din_corp:
            assert verifica_delegarea("main", nume, set()), "Verifică delegarea autorizării în " + nume
            acoperite.add("corp" if din_corp else "query")
    assert acoperite == {"corp", "query"}


def test_AC710_decizia_fara_apartenenta_opreste_rezolvarea(monkeypatch):
    from contextlib import nullcontext
    import pytest
    from core import erori, uc_comun as uc

    monkeypatch.setattr(uc.db, "get_conn", lambda: nullcontext(None))
    ctx = {"uid": 1}
    monkeypatch.setattr(uc.auth_api, "schema_tenant", lambda conn, uid, firma: None)
    with pytest.raises(erori.Inexistent):
        uc._schema_sau_404(ctx, 1)
    monkeypatch.setattr(uc.auth_api, "tenantii_userului", lambda conn, uid: [])
    with pytest.raises(erori.Inexistent):
        uc._tenant_client(ctx)

    firma = {"id": 1}
    monkeypatch.setattr(uc.auth_api, "schema_tenant", lambda conn, uid, firma: "schema_autorizata")
    monkeypatch.setattr(uc.auth_api, "tenantii_userului", lambda conn, uid: [firma])
    assert uc._schema_sau_404(ctx, 1) == "schema_autorizata"
    assert uc._tenant_client(ctx, 1) == firma
