"""AC411. Mesajele de alertă nu conțin dezabonare. Ele folosesc plafonul global de alerte."""
import ast
import io
import json
import os

RAD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class _Raspuns:
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def read(self):
        return json.dumps({"messageId": "x"}).encode()


def _cereri(monkeypatch, token):
    cereri = []
    monkeypatch.setattr("urllib.request.urlopen", lambda req, timeout=0: cereri.append(req) or _Raspuns())
    monkeypatch.delenv("ICONTA_EMAIL_CUTIE", raising=False)
    monkeypatch.setenv("BREVO_API_KEY", "bv")
    monkeypatch.setenv("ICONTA_ALERTA_EMAIL", "alerta@exemplu.ro")
    monkeypatch.setattr("core.canal_intern.rezerva",lambda tip:("loc",None,set()))
    monkeypatch.delenv("ALERTA_WA_CATRE",raising=False)
    if token:
        monkeypatch.setenv("POSTMARK_SERVER_TOKEN", token)
    else:
        monkeypatch.delenv("POSTMARK_SERVER_TOKEN", raising=False)
    return cereri


def test_def_268_1_alertele_au_cota_separata(monkeypatch):
    from core import observare as O
    import main
    monkeypatch.setattr(main, "_email_superadmin", lambda: "admin@exemplu.ro")
    for vechi in ("pm",None):
        cereri = _cereri(monkeypatch, vechi)
        assert O._trimite_brevo("Disc plin","Mesaj") is True
        assert main.admin_sanatate_test_alerta(ctx={"rol":"superadmin"})["rezultat"] == "True"
        assert len(cereri)==2
        for r in cereri:
            assert r.full_url=="https://api.brevo.com/v3/smtp/email" and r.headers["Api-key"]=="bv"
            assert "dezabonare" not in r.data.decode().lower() and "headers" not in json.loads(r.data)
        assert json.loads(cereri[0].data)["textContent"]=="Mesaj"
        assert json.loads(cereri[1].data)["subject"]=="TEST Alertă iConta.eu — sănătate server"


def _apeluri_alerta_sanatate():
    """Apelurile `trimite_email_html*` din main.py al căror subiect (constantă) e alerta de sănătate server."""
    arb = ast.parse(io.open(os.path.join(RAD, "main.py"), encoding="utf-8").read())
    out = []
    for n in ast.walk(arb):
        if not (isinstance(n, ast.Call) and getattr(n.func, "attr", getattr(n.func, "id", "")).startswith("trimite_email_html")):
            continue
        subiecte = [a.value for arg in n.args for a in ast.walk(arg) if isinstance(a, ast.Constant) and isinstance(a.value, str) and a.value.endswith("sănătate server")]
        if subiecte:
            assert any(k.arg=="intern" and getattr(k.value,"value",None) is True for k in n.keywords)
            out.append((n.lineno, subiecte[0], any(k.arg == "informativ" and getattr(k.value, "value", None) is True for k in n.keywords)))
    return out


def test_def_268_1_ambele_alerte_de_sanatate_cer_drumul_fara_dezabonare():
    apeluri = _apeluri_alerta_sanatate()
    assert sorted(s for _l, s, _p in apeluri) == ["Alertă iConta.eu — sănătate server", "TEST Alertă iConta.eu — sănătate server"], apeluri
    assert [a for a in apeluri if a[2]] == [], apeluri
