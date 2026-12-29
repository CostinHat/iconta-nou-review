# -*- coding: utf-8 -*-
"""core/d710.py — D710 (Declaratie rectificativa).

Corecteaza obligatiile de plata la bugetul de stat declarate initial prin D100
(autoimpunere / retinere la sursa). MOTOR PROPRIU: namespace si structura XML
proprii (declaratie710, mfp:anaf:dgti:d710:declaratie:v2), NU o extensie a d100.py.
Reutilizeaza din d100 DOAR ce e identic la sursa (verificat 20.07.2026): nomenclatorul
COD_BUGETAR (cod bugetar per cod_oblig) si utilitarele _nr_evid / _scadenta_zile
(structura nr_evid 23 caractere e comuna D100/D710).

STRUCTURA + REGULI extrase din D710Validator.jar (parameters v10, versiuni.xml D710_56),
constant pool + mesajele de validare, 20.07.2026:
  declaratie710 (namespace mfp:anaf:dgti:d710:declaratie:v2):
    - d_anulare/d_succ/d_dizolv/d_bonif/d_nInf/d_energie: flag-uri 0/1 (ca D100)
    - d_recN: flag rectificare ("diferit de null incepand cu perioada 12.2025")
    - "daca d_succ!=0 atunci cifS trebuie completat"
  obligatie (repetabil): FIECARE suma are pereche Initial (_I) / Corectat (_C) —
    esenta rectificarii ("am declarat X initial, corect e Y"):
    - cod_oblig, cod_bugetar, luna, scadenta, nr_evid, cota (doar cod_oblig 121)
    - suma_dat_I/_C, suma_ded_I/_C, suma_plata_I/_C, suma_rest_I/_C
    - regula model 6#/7#: suma_plata = Maximum(suma_dat - suma_ded, 0);
      suma_rest = Maximum(suma_ded - suma_dat, 0); una dintre ele e 0 (nu se completeaza)
    - nr_evid 23 caractere, poz 3-5 = cod_oblig (identic D100)
    - cod bugetar determinat de cod_oblig (nomenclator, nu liber)
    - cota se completeaza DACA SI NUMAI DACA cod_oblig=121
    - luna raportare 3/6/9/12 (trimestrial, ca D100 pe care il corecteaza)

DEDUCEREA (suma_ded), extins 09.08.2026 (J1/T7 - inchidere gol RECONCILIERE): motorul
acopera rectificarea sumei DATORATE (suma_dat_I -> suma_dat_C) SI deducerea (suma_ded_I/_C)
pt codurile al caror model o prevede. Regulile, extrase din sursa (Zona 710, poz.11a +
Modele de completare) si dovedite pe DUK:
  - cod 121 (micro, model 9#): suma_plata = Maximum(suma_dat - suma_ded, 0); suma_rest nu se
    completeaza. Deducerea E parte din model -> IMPLEMENTATA (suma_ded_I/_C emise, suma_plata
    reconciliata, totalPlata_A include suma_ded - DUK regula R11b).
  - cod 103 (profit, model 8#=identic 1#): suma_plata = suma_dat - suma_redu iar suma_ded
    "nu se completeaza" (DUK regula R14-21). Deducerea NU e parte din model -> BLOCATA cu
    ValueError daca e furnizata (nu se emite o declaratie respinsa/gresita, nu se pierde tacit).
Inainte de aceasta extindere, suma_ded_I/_C era LISTATA ca input acceptat dar niciodata
citita: o rectificare cu deducere producea o declaratie DUK-valida dar ARITMETIC GRESITA
(deducerea disparea tacit, suma_plata=suma_dat). LIMITA ramasa: suma_redu/suma_spons/suma_AMEF
(celelalte reduceri din model 9#) - se adauga la primul caz real, extras iterativ pe validator.
"""
from __future__ import annotations

#: [07.09.2026] denumirea OFICIALA (cu diacritice) - se afiseaza pe ecranul public,
#: derivata de scripts/genereaza_declaratii_lista.py. Corectura ORTOGRAFICA peste
#: denumirea deja consemnata in modul; NU o re-verificare la ANAF.
DENUMIRE_OFICIALA = 'Declarație rectificativă'

from core.common import text_anaf as _t, LIMITE_TEXT_ANAF as _LIM  # limite text per-camp (03.08.2026)
from core.common import cheie_manual, alege_varianta as _av, Temei as _Tm
from datetime import date as _date_v


# d_recN e o regula de STRUCTURA versionata pe perioada (PAS 2): atributul se pune de la perioada de
# raportare 12.2025 (regula validator "d_recN diferit de null incepand cu 12.2025"), altfel se omite.
# Peticul "if an*100+luna >= 202512" convertit in variante datate.
_VARIANTE_D_RECN = [
    ("2000-01-01", lambda: "", _Tm(text="d_recN absent înainte de perioada 12.2025", nivel_sursa="REDARE", de_cine="Code/Costin", verificat_la="2026-07-31")),
    ("2025-12-01", lambda: ' d_recN="1"', _Tm(text="DUK: d_recN de la perioada de raportare 12.2025", nivel_sursa="REDARE", de_cine="Code/Costin", verificat_la="2026-07-31")),
]


def _d_recN(an, luna):
    """Atributul d_recN (rectificativa), DISPECER pe perioada."""
    fn, _ = _av(_VARIANTE_D_RECN, _date_v(an, luna, 1))
    return fn()
from dataclasses import dataclass, field
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation
from core.d100 import COD_BUGETAR, _nr_evid, _scadenta_zile, mesaj_termen_121
from core.identitate import valideaza_cui   # T1: checksum CUI comun, sursa canonica (import read-only)

NS = "mfp:anaf:dgti:d710:declaratie:v2"

# Ratele micro valide pt cod_oblig 121 (impozit microintreprinderi): 1% si 3% (art.51 Cod fiscal /
# nomenclator D100-D710). Validatorul respinge orice alta valoare cu "eroare atribut: cota:
# valoarea '5' nu se incadreaza in intervalul cerut" - re-probat 14.09.2026 pe D710Validator, cota=3
# trece, cota=5 pica. [Corectie de temei] Pana atunci era citat codul R17: citatul de mesaj era exact, dar
# respingerea vine din DOMENIUL atributului, nu din DUK regula R17 (D710) (aceea spune "Cota impozitare eronata
# ... pt cod obligatie = 121"). Lista inchisa a ratelor legale, NU un default inline.
COTE_MICRO = ("1", "3")


def _esc(v):
    from xml.sax.saxutils import quoteattr
    return quoteattr(str(v if v is not None else ""))


def _i(x):
    return int(Decimal(str(x)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _suma(val, camp, cod, idx):
    """Suma dintr-o obligatie MANUALA -> int, cu ValueError CLAR (camp + valoare) in loc de exceptie
    bruta. Acopera T9 (nenumeric -> decimal.InvalidOperation) si B4 (negativ -> DUK 'nu se incadreaza in
    intervalul cerut'). Gol/None = 0 (latura necompletata a rectificarii)."""
    if val is None or val == "":
        return 0
    try:
        n = _i(val)
    except (InvalidOperation, ValueError, TypeError, ArithmeticError):
        raise ValueError("D710: obligația nr. %d (codul obligației %s): câmpul %s are o valoare nenumerică (%r); "
                         "se așteaptă o sumă întreagă." % (idx, cod, camp, val))
    if n < 0:
        raise ValueError("D710: obligația nr. %d (codul obligației %s): câmpul %s nu poate fi negativ (%r)."
                         % (idx, cod, camp, val))
    return n


@dataclass
class ObligatieRect:
    """O obligatie corectata: suma initiala (asa cum a fost declarata gresit in D100)
    si suma corectata (valoarea corecta pt perioada). suma de plata = suma datorata MINUS
    deducerea (suma_ded), pe fiecare latura, clamp la 0 (model 9# micro, cod 121). Fara
    deducere (suma_ded=0, cazul dominant) suma_plata = suma_dat - IDENTIC cu comportamentul
    anterior. Deducerea e ACCEPTATA doar pentru codurile al caror model o prevede (121);
    pentru celelalte (103, model 8#) e blocata in calcul_d710 (vezi J1/T7)."""
    cod_oblig: str
    suma_dat_i: int
    suma_dat_c: int
    cod_bugetar: str = ""
    scadenta: str = ""
    nr_evid: str = ""
    cota: str = ""
    suma_ded_i: int = 0
    suma_ded_c: int = 0

    @property
    def suma_plata_i(self):
        # Model 9# (micro 121): suma_plata = Maximum(suma_dat - suma_ded, 0). suma_ded=0 -> = suma_dat.
        return max(self.suma_dat_i - self.suma_ded_i, 0)

    @property
    def suma_plata_c(self):
        return max(self.suma_dat_c - self.suma_ded_c, 0)


@dataclass
class RezultatD710:
    an: int
    luna: int
    prof: dict = field(default_factory=dict)
    obligatii: list = field(default_factory=list)
    total_plata_a: int = 0
    avertismente: list = field(default_factory=list)   # [17.5-Z28, P16] termenul legal al impozitului micro pe trimestrul IV


def _scadenta_d710(cod, an, luna):
    """(zi, luna, an) scadentei per cod_oblig. Standard = 25 a lunii urmatoare
    (_scadenta_zile). EXCEPTIE cod 121 (impozit micro) trim4 (luna 12): XML-ul poartă 25.06 an urmator, fiindcă
    validatorul D710 (DUK regula R15) nu acceptă altă dată. [17.5-Z28, P16] Nu e termenul legal: de la impozitul pe 2026,
    trimestrul IV se depune și se plătește până la 25.01 an+1 (CF art. 56 alin. (1)); ecranul îl spune (`d100.mesaj_termen_121`)."""
    if cod == "121" and luna == 12:
        return 25, 6, an + 1
    return _scadenta_zile(an, luna)


def calcul_d710(prof, perioada, date, manual=None):
    """`luna` = 3/6/9/12 (trimestrial, ca D100). `obligatii` = lista de dict-uri
    {cod_oblig, suma_dat_i, suma_dat_c, cod_bugetar?, cota?, suma_ded_i?, suma_ded_c?}.
    suma_ded_i/_c (deducere) SUNT acum citite si aplicate (suma_plata = suma_dat - suma_ded)
    pt codurile al caror model o prevede (121, model 9#); pt celelalte (103, model 8#) o
    suma_ded furnizata ridica ValueError - vezi DEDUCEREA in docstring-ul modulului (J1/T7)."""
    an = perioada.an
    luna = perioada.luna if perioada.luna is not None else (perioada.trim * 3 if perioada.trim else None)
    obligatii = (manual or {}).get("obligatii") or []
    if luna not in (3, 6, 9, 12):
        raise ValueError("D710 (corecție D100 trimestrial): luna trebuie 3/6/9/12 (primit %r)." % luna)
    obl = []
    total = 0
    for idx, o in enumerate(obligatii or [], 1):
        # T9: obligatia MANUALA (contabil) e parsata cu ValueError CLAR (camp + valoare) in loc de
        # exceptie bruta (KeyError la cod_oblig lipsa / decimal.InvalidOperation la suma nenumerica) -
        # mesajul ajunge la utilizator PRE-DUK, nu un stacktrace criptic.
        cod_raw = o.get("cod_oblig")
        if cod_raw is None or str(cod_raw).strip() == "":
            raise ValueError("D710: obligația nr. %d nu are codul obligației (câmp obligatoriu)." % idx)
        cod = str(cod_raw).strip()
        # C5: cod_oblig 131/132 cer Data_I (data incheierii exercitiului financiar) pe care aplicatia NU o
        # furnizeaza; fara ea validatorul CRAPA ('F: eroare fatala de parsare', dupa DUK regula R_cod131_132).
        # Blocam explicit cu motivul, nu emitem un XML care crapa validatorul.
        if cod in ("131", "132"):
            raise ValueError("D710: obligația cu codul %s cere data încheierii exercițiului financiar, câmp "
                             "neacceptat încă de aplicație (DUK regula R_cod131_132)." % cod)
        # C2/C3: cod_oblig acceptat NUMAI din nomenclatorul suportat (sursa unica COD_BUGETAR din d100).
        # Un cod necunoscut era emis raw -> DUK 'cod_oblig ... nu se afla in lista'. Il prindem aici, PRE-DUK.
        if cod not in COD_BUGETAR:
            raise ValueError("D710: codul de obligație %r nu e în nomenclatorul acceptat de aplicație (%s); "
                             "validatorul ANAF îl respinge, fiindcă nu e în lista lui."
                             % (cod, "/".join(sorted(COD_BUGETAR))))
        di = _suma(o.get("suma_dat_i", 0), "suma_dat_i", cod, idx)
        dc = _suma(o.get("suma_dat_c", 0), "suma_dat_c", cod, idx)
        if di <= 0 and dc <= 0:
            continue
        zi_s, luna_s, an_s = _scadenta_d710(cod, an, luna)
        # scadenta manuala (override): nr_evid EMBEDA scadenta (poz.12-17) si DUK regula R16 o verifica fata
        # de atributul scadenta - deci nr_evid TREBUIE derivat din ACEEASI data, nu din cea calculata. Fara
        # asta, o scadenta alternativa valida (ex. cod 103 trim4 accepta 25.12 SAU 25.01) primea nr_evid pe
        # data calculata -> respins de DUK regula R16 (dovedit 04.08.2026).
        scad_manual = o.get("scadenta")
        if scad_manual:
            parti = str(scad_manual).strip().split(".")
            if (len(parti) != 3 or not all(x.isdigit() for x in parti)
                    or len(parti[0]) != 2 or len(parti[1]) != 2 or len(parti[2]) != 4):
                raise ValueError("D710: scadență manuală %r nu e în formatul ZZ.LL.AAAA." % scad_manual)
            zi_s, luna_s, an_s = int(parti[0]), int(parti[1]), int(parti[2])
            # Nu doar FORMA ZZ.LL.AAAA, ci data calendaristica REALA (31.02 / luna 13 -> DUK
            # 'data calendaristica eronata'). O prindem aici cu motiv, nu o trimitem la validator.
            try:
                _date_v(an_s, luna_s, zi_s)
            except ValueError:
                raise ValueError("D710: scadență manuală %r nu e o data calendaristică valida." % scad_manual)
        scad = "%02d.%02d.%04d" % (zi_s, luna_s, an_s)
        # Gard anti-drop (ca la d100): cod_bugetar per cod_oblig din nomenclatorul COD_BUGETAR (sursa
        # unica d100). Un cod fara cont bugetar (nemapat SI fara valoare manuala) ar emite un XML fara
        # atributul cod_bugetar -> respins de validator (R14a "cod bugetar trebuie sa fie = X"). Ridicam
        # in loc sa emitem tacit incomplet: eroarea e clara in aplicatie, nu un mesaj criptic de la DUK.
        cod_bug = o.get("cod_bugetar") or COD_BUGETAR.get(cod, "")
        if not cod_bug:
            raise ValueError("D710: obligația cu codul %r nu are cont bugetar în nomenclatorul aplicației (același "
                             "cu cel din D100). Codurile acceptate (121, 103) au cont bugetar; alt cod cere "
                             "contul bugetar completat explicit." % cod)
        # D4: un cod_bugetar MANUAL trebuie sa coincida cu nomenclatorul pt acel cod_oblig; altfel DUK
        # DUK regula R14a ('cod bugetar ... trebuie sa fie = X') il respinge. Il prindem cu motivul exact.
        nomen_bug = COD_BUGETAR.get(cod, "")
        if o.get("cod_bugetar") and nomen_bug and str(o["cod_bugetar"]).strip() != nomen_bug:
            raise ValueError("D710: contul bugetar %r nu corespunde nomenclatorului pentru obligația cu codul %s "
                             "(așteptat %s); DUK regula R14a l-ar respinge." % (o["cod_bugetar"], cod, nomen_bug))
        # E: cota (rata micro) pentru cod 121 trebuie sa fie o rata valida (COTE_MICRO); altfel DUK regula
        # Domeniul atributului 'cota' ('valoarea ... nu se incadreaza in intervalul cerut',
        # re-probat 14.09.2026 - nu DUK regula R17 (D710)). Prezenta/absenta o pazeste build_xml.
        cota_val = str(o.get("cota") or "").strip()
        if cod == "121" and cota_val and cota_val not in COTE_MICRO:
            raise ValueError("D710, impozitul microîntreprinderilor (codul 121): cota %r nu e o cotă de microîntreprindere "
                             "valabilă (%s); validatorul ANAF o respinge."
                             % (cota_val, "/".join(COTE_MICRO)))
        # J1/T7: DEDUCEREA (suma_ded_i/_c). Era LISTATA in docstring ca input acceptat dar NICIODATA
        # citita: ObligatieRect emitea suma_plata=suma_dat indiferent -> o rectificare cu deducere
        # producea o declaratie DUK-VALIDA dar ARITMETIC GRESITA (deducerea disparea tacit). Rezolvat per
        # sursa (Zona 710) + dovedit pe DUK (09.08.2026):
        #  - cod 121 (micro, model 9#): suma_plata = Maximum(suma_dat - suma_ded, 0), suma_rest nu se
        #    completeaza. Deducerea E parte din model -> se IMPLEMENTEAZA (plata reconciliata, suma_ded_I/_C
        #    emise, totalPlata_A include suma_ded - DUK regula R11b).
        #  - cod 103 (profit, model 8#): suma_plata = suma_dat - suma_redu iar suma_ded "nu se completeaza"
        #    (DUK regula R14-21 respinge un 103 cu suma_ded). Deducerea NU e parte din model -> se BLOCHEAZA
        #    cu motiv, ca deducerea sa nu poata fi NICIODATA emisa gresit / pierduta tacit.
        ded_i = _suma(o.get("suma_ded_i", 0), "suma_ded_i", cod, idx)
        ded_c = _suma(o.get("suma_ded_c", 0), "suma_ded_c", cod, idx)
        if (ded_i or ded_c) and cod != "121":
            raise ValueError("D710: obligația cu codul %s: deducerea nu face parte din modelul de completare "
                             "al acestui cod (suma de plată = suma datorată; DUK regula R14-21: suma dedusă "
                             "nu se completează); numai codul 121 (microîntreprinderi) acceptă deducere. Nu se "
                             "generează o declarație pe care validatorul o respinge și nici nu se renunță la "
                             "deducere fără să se spună." % cod)
        if ded_i > di or ded_c > dc:
            raise ValueError("D710, impozitul microîntreprinderilor (codul 121): suma dedusă nu poate depăși suma "
                             "datorată pe aceeași coloană (inițial: dedusă %d, datorată %d; corectat: dedusă %d, "
                             "datorată %d). La microîntreprinderi excedentul nu se restituie, deci o deducere în "
                             "plus s-ar pierde fără să se vadă." % (ded_i, di, ded_c, dc))
        r = ObligatieRect(
            cod_oblig=cod, suma_dat_i=di, suma_dat_c=dc,
            cod_bugetar=cod_bug,
            scadenta=scad, nr_evid=_nr_evid(cod, luna, an, zi_s, luna_s, an_s),
            cota=str(o.get("cota") or ""),
            suma_ded_i=ded_i, suma_ded_c=ded_c)
        obl.append(r)
        # totalPlata_A = suma de control ceruta de validator (DUK regula R11b). Pt D710 sursa (Zona 710,
        # poz.11a) o defineste ca Σ pe fiecare latura a (suma_dat + suma_ded + suma_plata + ...). Fara
        # deducere: dat + 0 + (dat) = 2*dat pe latura (identic cu formula veche dat + plata). Cu deducere:
        # dat + ded + (dat-ded) = 2*dat -> valoarea NU se schimba, DAR suma_ded TREBUIE inclusa explicit
        # (dovedit pe DUK: total fara suma_ded -> R11b respins). Sursa unica: proprietatile ObligatieRect.
        total += (r.suma_dat_i + r.suma_ded_i + r.suma_plata_i
                  + r.suma_dat_c + r.suma_ded_c + r.suma_plata_c)
    _rez = RezultatD710(an=an, luna=luna, prof=prof, obligatii=obl, total_plata_a=total)
    _termen = mesaj_termen_121(an, luna, obl)
    if _termen:
        _rez.avertismente.append(_termen)
    return _rez


def erori_generare(prof):
    erori = []
    cui = (prof.get("cui") or "").strip()
    if not cui:
        erori.append("Lipsă CUI (obligatoriu).")
    else:
        # T1: checksum CUI validat PRE-DUK (sursa canonica core.identitate). Un CUI cu cifra de control
        # gresita / lungime / non-numeric era emis tacit -> DUK 'cui: CUI invalid'. Il prindem cu motiv exact.
        ok, motiv = valideaza_cui(cui)
        if not ok:
            erori.append("CUI invalid (%s): %s." % (cui, motiv))
    if not (prof.get("nume") or "").strip():
        erori.append("Lipsă denumire firmă (obligatorie).")
    if not (prof.get("adresa") or "").strip():
        erori.append("Lipsă adresă domiciliu fiscal (obligatorie).")
    # [lotul 10, deficiența C69 — „valoare inventată pe documentul ANAF în loc de blocaj”] Structura ANAF D100-D710
    # (anaf_surse/structura_D100-D710_0126_140926.txt), pentru <declaratie710>: „nume_declar Nume declarant C(75) DA … ERR - Nume
    # declarant necompletat”, „prenume_declar Prenume declarant C(75) DA … ERR - Prenume declarant necompletat”, „functie_declar
    # Functie declarant C(50) DA … ERR - functie_declar necompletat”. `build_xml` le „completa” cu „ADMINISTRATOR” / „-”; acum lipsa
    # oprește D710, prin aceeași verificare ca la celelalte opt declarații (sursa unică, R101).
    from core.firma_profil_api import erori_declarant as _ed
    erori += _ed(prof)
    return erori


def build_xml(res):
    prof = res.prof
    H = ['<?xml version="1.0" encoding="UTF-8"?>']
    # d_recN: atribut introdus de la perioada de raportare 12.2025 (regula validator
    # "d_recN diferit de null incepand cu perioada 12.2025"). Pentru perioade anterioare
    # NU se pune (validatorul il respinge). Se completeaza "1" (declaratie rectificativa).
    d_recn = _d_recN(res.an, res.luna)
    hdr = ('<declaratie710 xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
           'xmlns="%s" xsi:schemaLocation="%s D710.xsd" '
           'luna="%d" an="%d" d_anulare="0" d_succ="0" d_dizolv="0" '
           'd_bonif="0" d_nInf="0" d_energie="0"%s '
           'nume_declar=%s prenume_declar=%s functie_declar=%s '
           'cui=%s den=%s adresa=%s'
           % (NS, NS, res.luna, res.an, d_recn,
              _esc(_t(prof.get("declarant_nume"), _LIM["d710"]["nume_declar"])),
              _esc(_t(prof.get("declarant_prenume"), _LIM["d710"]["prenume_declar"])),
              _esc(_t(prof.get("declarant_functie"), _LIM["d710"]["functie_declar"])),
              _esc(prof.get("cui")), _esc(_t(prof.get("nume"), _LIM["d710"]["den"])), _esc(_t(prof.get("adresa"), _LIM["d710"]["adresa"]))))
    tel = (prof.get("telefon") or "").strip()
    if tel:
        hdr += ' telefon=%s' % _esc(tel)
    hdr += ' totalPlata_A="%d">' % res.total_plata_a
    H.append(hdr)
    for o in res.obligatii:
        linie = ('  <obligatie cod_oblig="%s" scadenta="%s" nr_evid="%s" '
                 'suma_dat_I="%d" suma_dat_C="%d"'
                 % (o.cod_oblig, o.scadenta, o.nr_evid, o.suma_dat_i, o.suma_dat_c))
        # suma_ded_I/_C: emise DOAR cand exista deducere (o latura>0); altfel "nu se completeaza" (model
        # 8#/1#, cazul dominant) - pastreaza baseline-ul fara-deducere IDENTIC. Perechea I/_C se emite
        # impreuna (0 pe latura fara deducere e acceptat de DUK, dovedit 09.08.2026).
        if o.suma_ded_i or o.suma_ded_c:
            linie += ' suma_ded_I="%d" suma_ded_C="%d"' % (o.suma_ded_i, o.suma_ded_c)
        linie += ' suma_plata_I="%d" suma_plata_C="%d"' % (o.suma_plata_i, o.suma_plata_c)
        if o.cod_bugetar:
            linie += ' cod_bugetar=%s' % _esc(o.cod_bugetar)
        # cota: OBLIGATORIU si NUMAI pentru cod_oblig 121 (micro). Gard bidirectional (ca la d100) -
        # face imposibil un XML respins de validator. Dovedit pe DUK (04.08.2026): cod 121 FARA cota ->
        # "R17: cota (lipsa) - Cota impozitare eronata"; cota pe cod != 121 -> "cota nu se completeaza".
        # Valoarea e RATA micro (period-aware: DUK accepta 1 si 3, respinge 16 "in afara intervalului");
        # range-check-ul valorii ramane la validator, aici pazim regula STRUCTURALA (prezenta/absenta).
        if str(o.cod_oblig) == "121":
            if not str(o.cota).strip():
                raise ValueError("D710: la impozitul microîntreprinderilor (codul 121) se completează cota; validatorul ANAF o respinge fără ea (DUK regula R17).")
            linie += ' cota=%s' % _esc(o.cota)
        elif o.cota:
            raise ValueError("D710: cota se completează numai la impozitul microîntreprinderilor (codul 121); obligația cu codul %r are cota %r." % (o.cod_oblig, o.cota))
        linie += "/>"
        H.append(linie)
    H.append("</declaratie710>")
    return "\n".join(H)


def pull(conn, schema, perioada):
    """D710: profilul din DB. Obligatiile vin de la contabil (manual), NU din baza."""
    import psycopg2.extras as _E
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        cur.execute("SELECT nume, cui, adresa, oras, judet, "
                    "declarant_nume, declarant_prenume, declarant_functie "
                    f"FROM {schema}.firma_profil WHERE id = 1")
        prof = cur.fetchone() or {}
        if prof.get("oras"):
            prof["adresa"] = " ".join(x for x in
                (prof.get("adresa"), prof.get("oras"), prof.get("judet")) if x)
    return prof, {}


def obligatii_initiale(depuneri):
    """[17.5-K59, AC447] {cod_oblig: suma_dat} declarate în D100 depusă pe trimestru (ultima depunere care declară codul câștigă; XML-ul
    depunerii când e păstrat, altfel rândurile înregistrate la depunerea din afara iConta.eu). None = nicio D100 depusă; o depunere fără
    XML și fără rânduri = conținut necunoscut (cheia None în rezultat)."""
    from core.d100 import coduri_declarate
    if not depuneri:
        return None
    decl = {}
    for _nr, _sursa, xml, randuri in depuneri:
        if xml:
            decl.update(coduri_declarate([xml]))
        elif randuri and (randuri.get("obligatii") if isinstance(randuri, dict) else None):
            for o in randuri["obligatii"]:
                decl[str(o.get("cod_oblig"))] = _i(o.get("suma_dat") or 0)
        else:
            decl[None] = None
    return decl


def poarta_initiala(conn, schema, perioada, manual):
    """[17.5-K59, AC447] D710 corectează obligații declarate în D100 depusă (OPANAF 587/2016, anexa 5: D710 corectează impozitele
    „declarate în formularul 100”). Cererea omului se judecă față de D100 depusă pe trimestru: fără ea, refuz; un cod nedeclarat acolo,
    refuz (o obligație omisă se declară prin D100); suma inițială se ia din depunere (una diferită, refuz). Întoarce {cod: suma_initiala}."""
    from core import repo_declaratii as _rd
    from core.pdf_util import bani as _bani
    luna = perioada.luna if perioada.luna is not None else (perioada.trim * 3 if perioada.trim else None)
    per = "T%d/%d" % (luna // 3, perioada.an) if luna else str(perioada.an)
    with conn.cursor() as cur:
        initiale = obligatii_initiale(_rd.d100_depuse_trimestru(cur, schema, perioada.an, luna))
    if initiale is None:
        # [17.5-Z2, AC447] fără D100 depusă pe aceeași firmă și același trimestru (din iConta.eu sau din afara lui, înregistrată în Istoric
        # declarații), D710 nu are ce rectifica: refuz motivat, fără XML și fără coadă (o D100 numai generată sau pusă în coadă nu contează)
        raise ValueError("D710 nu se poate genera: pe %s nu există o D100 depusă pentru această firmă. D710 rectifică numai obligații "
                         "declarate într-o D100 depusă (OPANAF 587/2016, anexa 5). Dacă D100 a fost depusă în afara iConta.eu, înregistreaz-o "
                         "în Istoric declarații cu recipisa și obligațiile ei, apoi generează rectificarea." % per)
    if None in initiale:
        raise ValueError("D710 nu se poate genera: D100 depusă pe %s nu are conținutul păstrat în iConta.eu, deci suma inițială nu se "
                         "poate citi. Încarcă declarația depusă în Istoric declarații, apoi corectează." % per)
    for idx, o in enumerate((manual or {}).get("obligatii") or [], 1):
        cod = str(o.get("cod_oblig") or "").strip()
        if cod not in initiale:
            raise ValueError("D710: obligația nr. %d (codul %s) nu e declarată în D100 depusă pe %s (codurile declarate: %s). D710 corectează "
                             "numai obligații declarate; o obligație omisă se declară prin D100." % (idx, cod or "lipsă", per,
                                                                                                      ", ".join(sorted(initiale))))
        if o.get("suma_dat_i") not in (None, "") and _i(o["suma_dat_i"]) != initiale[cod]:
            raise ValueError("D710: obligația cu codul %s are suma inițială %s, dar D100 depusă pe %s a declarat %s. Suma inițială se ia din "
                             "declarația depusă." % (cod, _bani(_i(o["suma_dat_i"]), "lei"), per, _bani(initiale[cod], "lei")))
    return initiale


def genereaza(conn, schema, perioada, manual=None):
    manual = cheie_manual(manual, "obligatii")
    prof, _date = pull(conn, schema, perioada)
    erori = erori_generare(prof)
    if erori:
        raise ValueError("D710 nu se poate genera: " + " ".join(erori))
    res = calcul_d710(prof, perioada, _date, manual)
    # [formular_manual_d710 18.08.2026] Refuz pe GOL: un D710 fara nicio obligatie corectata (lista goala sau
    # toate cu ambele sume 0 -> filtrate in calcul) e structural invalid la DUK (sectiunea <obligatie> e
    # obligatoria). Il oprim cu mesaj de contabil PRE-DUK, ca formularul gol sa nu produca declaratie (nici
    # XML respins). Acelasi tipar ca d100/d390/d205 "nu se depune pe zero".
    if not res.obligatii:
        raise ValueError(
            "D710 nu se poate genera: nu ai introdus nicio obligație corectată. Adaugă în tabelul de mai jos "
            "cel puțin o obligație — codul obligației (impozit micro sau impozit pe profit), suma declarată "
            "greșit inițial și suma corectă. O declarație rectificativă fără nicio corecție nu are ce depune.")
    return build_xml(res), res
