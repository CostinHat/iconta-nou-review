"""AC411 înlocuiește selecția Postmark. Se păstrează garda de furnizor unic pe apel."""
import pytest
import ast
import io
import json
import os
import urllib.error


RAD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOKEN = "pm-token-de-proba-0123456789"
POSTMARK = "https://api.postmarkapp.com/email"
BREVO = "https://api.brevo.com/v3/smtp/email"


class _Raspuns:
    def __init__(self, corp, status=200):
        self.status, self._corp = status, corp

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def read(self):
        return json.dumps(self._corp).encode()


@pytest.mark.parametrize("http,rezerva", [(429,True),(402,True),(400,False),(503,True),(401,True)])
def test_brevo_si_rezerva(monkeypatch,http,rezerva):
    from core import observare as o, livrare_email as m
    cereri,semnale,stari=[],[],[]
    def apel(req,timeout):
        cereri.append(req)
        if len(cereri)==1:
            raise urllib.error.HTTPError(req.full_url,http,"refuz",{},io.BytesIO(b"{}"))
        return _Raspuns({"id":"rez"},201)
    monkeypatch.setattr("urllib.request.urlopen",apel)
    monkeypatch.setattr(m,"inscrie",lambda *a: 1)
    monkeypatch.setattr(m,"noteaza",lambda *a:stari.append(a))
    monkeypatch.setattr(m,"semnal",semnale.append)
    monkeypatch.delenv("ICONTA_EMAIL_CUTIE",raising=False)
    monkeypatch.setenv("POSTMARK_SERVER_TOKEN",TOKEN)
    monkeypatch.setenv("BREVO_API_KEY","primar")
    monkeypatch.setenv("RESEND_API_KEY","rezerva")
    assert o.trimite_email_html("a@b.ro","Factură","<p>Document</p>",attachments=[{"name":"a.pdf","content":"YQ=="}],reply_to="b@b.ro") is rezerva
    assert cereri[0].full_url==BREVO and cereri[0].headers["Api-key"]=="primar"
    assert len(cereri)==1+int(rezerva)
    if rezerva:
        assert cereri[1].full_url=="https://api.resend.com/emails"
        assert cereri[1].headers["Authorization"]=="Bearer rezerva"
        assert cereri[1].headers["Idempotency-key"].startswith("iconta-")
        date=json.loads(cereri[1].data)
        assert date["attachments"]==[{"filename":"a.pdf","content":"YQ=="}]
        assert date["reply_to"]=="b@b.ro" and date["html"]=="<p>Document</p>"
    assert json.loads(cereri[0].data)["replyTo"]["email"]=="b@b.ro"
    assert len(semnale)==1 and TOKEN not in str(semnale)
    assert stari[0][2]==("acceptat" if rezerva else "refuz")


def _apeluri():
    out = []
    surse = [os.path.join(RAD, "main.py")] + [os.path.join(RAD, "core", f) for f in sorted(os.listdir(os.path.join(RAD, "core")))
                                              if f.endswith(".py") and not f.startswith("test_")]
    for cale in surse:
        arb = ast.parse(io.open(cale, encoding="utf-8").read())
        for n in ast.walk(arb):
            if isinstance(n, ast.Call) and getattr(n.func, "attr", getattr(n.func, "id", "")) in (
                    "trimite_email_html", "trimite_email_html_sau_semnaleaza"):
                out.append((os.path.relpath(cale, RAD), n.lineno, sorted(k.arg for k in n.keywords if k.arg)))
    return out


def test_niciun_apel_nu_alege_furnizorul_si_emailurile_contului_exista():
    import inspect
    from core import observare as O
    apeluri = _apeluri()
    assert len(apeluri) >= 20, len(apeluri)
    folosite = {k for a in apeluri for k in a[2]}
    assert folosite <= {"alerta", "informativ", "attachments", "reply_to", "expeditor_nume", "intern", "cerere", "fara_urmarire"}, sorted(folosite)
    assert list(inspect.signature(O.trimite_email_html).parameters) == [
        "catre", "subiect", "html", "attachments", "reply_to", "expeditor_nume", "informativ", "intern", "cerere", "fara_urmarire"]
