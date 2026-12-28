# -*- coding: utf-8 -*-
"""core/pagina_principala.py — [17.5-Z6, AC1054] blocul static al paginii principale, în HTML-ul servit fără JavaScript (`GET /`): ce este iConta
(program de contabilitate pentru cabinete), ce face (numai funcții publicate), prețul conform Termenilor (§11.1, §11.3, din `core/abonament.py`,
sursa unică a facturii) și titlul «Ghiduri contabile», cu legăturile spre /ghid și spre temele din cuprins care au ghiduri (aceleași ca /ghid).
Aplicația (JavaScript) înlocuiește blocul la pornire: el e pentru cine citește pagina fără scripturi (motoare de căutare, cititoare, telefonul
cu scripturile oprite)."""
import html

from core import abonament as A
from core.common import cate

TITLU = "iConta.eu — program de contabilitate cloud pentru cabinete de contabilitate"
FUNCTII = ("contabilitatea firmelor clientelor: facturi, bancă, casă, stocuri, salarii și închiderea lunii",
           "declarațiile fiscale (D300, D394, D112, D100, D406 și celelalte) generate din evidență",
           "e-Factura și e-Transport prin SPV",
           "controlul fiscal permanent al fiecărei firme",
           "portalul clientului, din care firma trimite documentele")


def _lei(x):
    return ("%s" % x).replace(".", ",")


def pret():
    """Propozițiile prețului, din grila în vigoare (aceleași numere ca factura)."""
    trepte = A.GRILE[-1].trepte
    parti, de = [], 1
    for pana, lei in trepte:
        parti.append(("%s lei pe firmă pentru firmele %d–%d" % (_lei(lei), de, pana)) if pana else ("%s lei pe firmă de la a %d-a" % (_lei(lei), de)))
        de = (pana or 0) + 1
    return ["Abonament lunar pe firmă administrată, în trepte progresive: %s." % "; ".join(parti),
            "Toate funcțiile sunt incluse; citirea documentelor fotografiate are incluse %s pe firmă și lună, apoi %s lei documentul." % (
                cate(A.DOCUMENTE_INCLUSE, "document", "documente"), _lei(A.PRET_DOCUMENT))]


def bloc(teme):
    """`teme` = [(slug, titlu)] — temele din cuprins care au ghiduri publicate. -> HTML-ul blocului."""
    e = html.escape
    leg = "".join('<li><a href="/ghid/tema/%s">%s</a></li>' % (e(s), e(t)) for s, t in teme)
    return ('<main id="despre-iconta"><h1>iConta.eu — program de contabilitate pentru cabinete</h1>'
            '<p>iConta.eu este un program de contabilitate în cloud pentru cabinetele care țin evidența mai multor firme.</p>'
            '<h2>Ce face</h2><ul>%s</ul>'
            '<h2>Preț</h2><p>%s</p><p>Detaliile sunt în <a href="/public/termeni">Termeni și condiții</a>.</p>'
            '<h2>Ghiduri contabile</h2><p><a href="/ghid">Toate ghidurile contabile</a></p><ul>%s</ul></main>'
            % ("".join("<li>%s</li>" % e(f) for f in FUNCTII), " ".join(e(p) for p in pret()), leg))


def pagina(index_html, teme):
    """Pagina principală servită: titlul cu «program de contabilitate» și blocul în locul de pornire al aplicației (`#app`)."""
    import re
    h = re.sub(r"<title>.*?</title>", "<title>%s</title>" % html.escape(TITLU), index_html, count=1, flags=re.S)
    return h.replace('<div id="app"></div>', '<div id="app">%s</div>' % bloc(teme), 1)
