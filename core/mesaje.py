# -*- coding: utf-8 -*-
"""core/mesaje.py — strat central de mesaje user-facing (C-5 conformitate cap.6).

G1: cod de business -> propoziție umană (nu codul-mașină brut la utilizator). cap.6: spune CE e greșit
și, unde remediul nu e evident, CE trebuie făcut. `cod`-ul rămâne pe canalul intern (r["cod"]); aici se
traduce DOAR ce se afișează.

(G2 va extinde acest modul cu constantele de mesaje repetate — familia email, cabinet, CUI etc.)
"""

_FALLBACK = "A apărut o eroare. Reîncearcă; dacă persistă, contactează cabinetul."

MESAJ_COD = {
    # Asistenți
    "ADMIN_TOATE_DREPTURILE": "Administratorul cabinetului are toate drepturile — bifele lui nu se schimbă.",
    # AI / servicii externe
    "AI_EROARE": "Serviciul AI a întâmpinat o eroare. Reîncearcă sau completează manual.",
    "AI_INDISPONIBIL": "Serviciul AI e temporar indisponibil. Reîncearcă mai târziu sau completează manual.",
    "CURS_INDISPONIBIL": "Cursul BNR nu e disponibil pentru data cerută. Reîncearcă sau introdu cursul manual.",
    "EMAIL_ESUAT": "Trimiterea emailului a eșuat. Reîncearcă; dacă persistă, verifică adresa.",
    # blocaje de stare / dependențe
    "ARE_FACTURI": "Nu se poate șterge: există facturi legate. Șterge sau reatribuie întâi facturile.",
    "ARE_LUNI_DECLARATE": "Nu se poate modifica: există luni deja declarate. Retrage întâi declarațiile afectate.",
    "DEJA_IN_COADA": "Declarația e deja în coadă. Verifică lista de validare.",
    "NEAPROBATA": "Declarația nu e aprobată. Trebuie aprobată înainte de depunere.",
    "STARE_GRESITA": "Acțiunea nu e permisă în starea curentă a declarației.",
    "STARE_INVALIDA": "Stare invalidă pentru această acțiune.",
    "NIMIC": "Nu e nimic de procesat.",
    "NIMIC_DE_SCHIMBAT": "Nu e nimic de schimbat.",
    # câmpuri obligatorii goale
    "CONTINUT_GOL": "Conținutul e obligatoriu. Completează-l înainte de a salva.",
    "DESCRIERE_GOALA": "Descrierea e obligatorie. Completeaz-o înainte de a salva.",
    "MOTIV_LIPSA": "Motivul respingerii e obligatoriu. Scrie-l înainte de a respinge.",
    "NUME_GOL": "Numele e obligatoriu. Completează-l.",
    "TEXT_GOL": "Textul e obligatoriu. Completează-l înainte de a trimite.",
    "GOL": "Câmpul e obligatoriu. Completează-l.",
    "FARA_EMAIL": "Adresa de email lipsește. Completeaz-o.",
    "APLICATIE_LIPSA": "Scrie aplicația din care migrezi.",   # [270d] cererea de import din altă aplicație
    "FARA_DESTINATAR": "Alege întâi destinatarii.",
    "FARA_IDENTITATE": "Firma nu are datele de identificare completate. Completează Profilul firmei.",
    "FARA_PROFIL": "Profilul firmei lipsește. Completează-l întâi.",
    # valori invalide / nedeterminate
    "DECONT_INVALID": "Periodicitatea decontului TVA e invalidă. Alege lunar sau trimestrial.",
    "DIRECTIE_INVALIDA": "Direcția aleasă e invalidă. Alege o valoare validă.",
    "MARCAJ_INVALID": "Marcaj de contract invalid. Alege unul din lista disponibilă.",
    "REGIM_INVALID": "Regimul fiscal ales e invalid. Alege micro sau profit.",
    "REGIM_LA_PARTIDA_SIMPLA": "La partidă simplă regimul fiscal se lasă gol.",
    "TIP_INVALID": "Tipul ales e invalid. Alege o valoare validă.",
    "ROL_INVALID": "Rol invalid pentru această acțiune.",
    "IC_LIPSA": "Specifică dacă firma are operațiuni intracomunitare.",
    "NEDETERMINAT": "Valoarea nu a putut fi determinată automat. Completeaz-o manual.",
    # existență / duplicat
    "EMAIL_EXISTA": "Există deja un cont cu acest email. Folosește alt email sau autentifică-te.",
    "NUME_EXISTA": "Există deja o intrare cu acest nume. Alege alt nume.",
    "INEXISTENT": "Elementul cerut nu există sau a fost șters.",
    "MESAJ_INEXISTENT": "Mesajul cerut nu există sau a fost șters.",
    "USER_INEXISTENT": "Utilizatorul cerut nu există.",
    # acces / control
    "CABINET_SUSPENDAT": "Cabinetul este suspendat.",   # [lotul 13, 645] motivul îl adaugă `uc_admin.text_suspendare`; fără linie de contact
    "AUTH_ESEC": "Autentificare eșuată. Verifică emailul și parola.",
    "PATRU_OCHI": ("Nu poți aproba o declarație pe care ai pregătit-o tu însuți "
                   "(control intern: pregătirea și validarea se fac de persoane diferite)."),
}


def mesaj_din_cod(cod, fallback=None):
    """Propoziția umană pentru un cod de business. Cod necunoscut/None -> fallback (implicit generic)."""
    if cod and cod in MESAJ_COD:
        return MESAJ_COD[cod]
    return fallback or _FALLBACK


# --- G2/G4: mesaje repetate consolidate (un singur șir canonic, referit din toate siturile) ---
FARA_CABINET = "Nu ești asociat niciunui cabinet. Contactează administratorul cabinetului pentru acces."
EMAIL_INVALID = "Adresă de email invalidă. Verifică formatul (exemplu: nume@exemplu.ro)."
EMAIL_EXISTA = "Există deja un cont cu acest email. Autentifică-te sau folosește alt email."
# [drepturi_rol 04.10.2026, comanda Costin pct.3] Când CINEVA INVITĂ o adresă care are deja cont, „autentifică-te”
# e scris pentru altcineva (pentru proprietarul adresei, la înscriere). Refuzul numește situația, pentru cel care
# invită: adresa e luată, de ce fel de cont, și ce are de făcut. Rolul exact al celuilalt cont NU se spune.
EMAIL_ALT_ROL = ("Adresa %s aparține deja unui cont cu alt rol în iConta.eu. Un cont are un singur rol, "
                 "deci pentru %s folosește altă adresă.")
EMAIL_CLIENT_ACTIV = "Adresa %s are deja un cont de client activ. Folosește altă adresă pentru %s."
EMAIL_ASISTENT_EXISTA = "Adresa %s are deja un cont de asistent în iConta.eu. Folosește altă adresă."
EMAIL_OCUPAT = "Adresa %s e folosită deja de alt cont. Alege altă adresă."
EMAIL_NICIUNUL_VALID = "Niciunul dintre emailuri nu e valid. Verifică lista de adrese."
# [R154, 05.09.2026] „Nu e o adresă” și „n-am putut trimite” sunt două lucruri, iar
# `_trimite_recomandari` le spunea pe amândouă cu al doilea: `«»@#$%` primea `stare: esuat`.
EMAIL_INVALID_LISTA = ("Nu e adresă de email: %s. Corectează lista — nu s-a trimis nimic, "
                       "nici către adresele bune.")
# [AC730] Transportul a spus numai „n-a plecat”, fără motiv: ecranul spune exact atât, fără să inventeze o cauză.
EMAIL_ESEC_FARA_MOTIV = "furnizorul de e-mail nu a confirmat trimiterea și nu a comunicat motivul"
CUI_FIRMA_LIPSA = "CUI-ul firmei lipsește din Profilul firmei. Completează-l înainte de a genera declarația."
PERIOADA_INCHISA = ("Perioada e blocată (luna închisă). Cere-i administratorului cabinetului să o "
                    "redeschidă sau înregistrează în luna curentă.")

# [R61, 26.08.2026] Refuzul NUMEȘTE ce s-a găsit și spune ce se face cu el — nu „duplicat".
# [deficiența 258] nota numită cum o vede contabilul („nr. crt. 5 din 12.03.2026”, `core/eticheta_nota.py`), nu prin id-ul intern.
MESAJ_Z_DUPLICAT = ("Raportul Z %(numar)s e deja înregistrat pe %(data)s (nota %(nota)s, "
                    "%(cum)s). Un raport Z e unic pe casă de marcat și pe zi. Dacă e o "
                    "corecție, stornează nota existentă; dacă e alt aparat, folosește NUI-ul lui.")
# [R62, 26.08.2026] Portalul clientului: izolarea între cabinete, și confirmarea adresei.
MESAJ_CLIENT_ALT_CABINET = ("Adresa asta aparține unui cont dezactivat al altui cabinet. Nu poate fi reactivat de aici — datele unui cabinet nu trec la altul. Folosește altă adresă, sau cere-i cabinetului care deține contul să-l elibereze.")
# [R62 (b), 26.08.2026] Titularul = PRIMUL cont de client al firmei. Refuzul spune REGULA,
# nu doar ca nu ai voie: altfel omul nu poate sti pe cine sa intrebe.
# [R66, 26.08.2026] Un document care se produce cu un gol e interdictia 20 in forma ei de zi cu
# zi. Refuzul numeste DOCUMENTUL si UNDE se completeaza — altfel muta munca fara s-o indrume.
# UNDE se completează, ca valoare cu nume — nu ca bucată de frază. Gardul asertează pe
# STRUCTURĂ: că mesajul e COMPUS din constanta asta, nu că fraza conține un anumit șir
# (clichetul 50 / METODA §23). Același tipar ca `cont_valid.UNDE_SE_CREEAZA`.
UNDE_ADMINISTRATOR = "Date firmă › Nume administrator"
# [R46, 26.08.2026] Un câmp care decide CE SE DATOREAZĂ nu se schimbă peste o perioadă închisă:
# ar rescrie trecutul pentru luni în care declarațiile s-au depus deja. Refuzul spune ce s-a
# oprit, de ce, și pe ce cale se face totuși — trei acte consemnate în loc de unul tăcut.
UNDE_PERIOADE = "Perioade blocate"
# [R73 (c), 26.08.2026] Nu se afirmă ce nu se știe. Vechiul text spunea „ai primit linkul de
# logare" — o afirmație despre o trimitere care poate să fi eșuat, iar eșecul era înghițit.
# Costin: *„nu e o schimbare de formulare — e diferența dintre a afirma și a presupune."*
# Ce spune acum: cererea a fost primită, iar linkul vine DACĂ adresa e în sistem.
MESAJ_LINK_LOGARE_CERUT = ("Cererea a fost primită. Dacă adresa e în sistem, linkul de logare "
                           "ajunge în câteva minute — verifică și în Spam.")
MESAJ_PESTE_PERIOADA_INCHISA = (
    "%(ce)s nu se poate schimba: firma are perioade închise (prima: %(an)s-%(luna)02d). "
    "Câmpul ăsta decide ce se datorează, iar pentru lunile închise declarațiile s-au depus "
    "deja — o schimbare peste ele ar rescrie trecutul. Dacă e nevoie: redeschide perioada din "
    + UNDE_PERIOADE + ", cu motiv, schimbă, apoi închide la loc.")
MESAJ_FARA_ADMINISTRATOR = ("%s nu se poate emite: lipsește numele administratorului. "
                            "Completează-l în " + UNDE_ADMINISTRATOR + ".")
MESAJ_DOAR_TITULARUL = ("Doar titularul contului firmei poate face asta — titularul e primul cont de client al firmei. Cere-i lui, sau contabilului tău.")
MESAJ_EMAIL_ACELASI = "Adresa nouă e aceeași cu cea curentă. Nu e nimic de schimbat."
MESAJ_EMAIL_TOKEN_INVALID = ("Linkul de confirmare e expirat sau a fost deja folosit. Cere din nou schimbarea adresei din Acces cont.")
MESAJ_EMAIL_DE_CONFIRMAT = ("Un link de confirmare a fost trimis pe adresa nouă. Adresa se schimbă abia după ce îl deschizi — până atunci intri tot cu cea veche.")
MESAJ_Z_FARA_CHEIE = ("NUI-ul casei de marcat și numărul raportului Z sunt obligatorii — ele fac "
                      "raportul unic. Le găsești pe bonul de raport Z tipărit, în antet.")
# [D394 op2 Î1, decizia B 02.10.2026] D394 lit.G cere numărul de bonuri fiscale emise în lună (OPANAF 2194/2025 pct.14)
MESAJ_Z_FARA_BONURI = ("Numărul de bonuri fiscale e obligatoriu — e tipărit pe raportul Z și intră în D394 "
                       "(încasările prin casa de marcat, pe lună). Trece numărul de bonuri de pe raport.")
# [decizia A 02.10.2026] factura emisă pe baza bonului fiscal: marfa a ieșit cu bonul (raportul Z), nu se descarcă a doua oară
MESAJ_FACTURA_BON_STOC = ("Factura emisă pe baza bonului fiscal nu mai descarcă gestiunea: marfa a ieșit deja cu bonul. "
                          "Alege «NU — doar fiscal».")
# [decizia Costin 07.10, pct.5] seria chitanțelor: cerută la prima folosire (OMFP 2634/2015 anexa 1 pct.24: „stabilit(ă) de entitate”)
COD_SERIE_CHITANTA_LIPSA = "SERIE_CHITANTA_LIPSA"
MESAJ_SERIE_CHITANTA_LIPSA = ("Chitanța nu s-a emis: firma n-are serie pentru chitanțe. Seria o stabilește firma (OMFP 2634/2015 "
                              "anexa 1 pct.24) — scrie-o în Date firmă, la «Chitanțe», o singură dată; numerotarea continuă pe ea.")
# [lotul 10, deficiența 430b] nota de dividende fără asociați la data hotărârii / cu cote care nu însumează 100%: se repară în
# Date firmă → Asociați (Legea 31/1990 art.67 alin.(2): „Dividendele se distribuie asociaților proporțional cu cota de participare”)
COD_ASOCIATI_DE_COMPLETAT = "ASOCIATI_DE_COMPLETAT"
# [retest 08.10, completarea pct.2, comanda Costin] „Butonul «Deschide Date firmă» din refuzul chitanței deschide pagina de sus;
# trebuie să ducă direct la secțiunea «Chitanțe», cu câmpul seriei în focus.” CLASA: orice refuz cu țintă de ecran duce la câmpul
# pe care îl cere. Câmpul = id-ul DOM din ecranul-țintă (contractul DS cap.6: serverul numește câmpul prin id), sub cheia
# `camp_ecran` (nu `camp`, care e eroarea per-câmp a formularului curent). O SINGURĂ tabelă, pe codul refuzului.
# Gard: `core/test_refuz_spre_ecran.py` (fiecare cod emis cu `ecran` are câmp aici, iar câmpul există în ecranul-țintă).
CAMP_ECRAN_PE_COD = {
    COD_SERIE_CHITANTA_LIPSA: "df-serie_chitanta",
    "METODA_STOC_NEDECLARATA": "df-metoda_stoc", "METODA_STOC_NESUPORTATA": "df-metoda_stoc", "METODA_STOC_ALTA": "df-metoda_stoc",
    "AMEF_EXCEPTARE_NEDECLARATA": "df-activitate_exceptata_amef",
    COD_ASOCIATI_DE_COMPLETAT: "as-adauga",   # butonul „+ Asociat”, ca refuzul D205 fără asociați (`d205`, lotul 10, 431)
}


def camp_ecran(cod):
    """Câmpul din ecranul-țintă pe care îl cere refuzul cu codul dat, sau None."""
    return CAMP_ECRAN_PE_COD.get(cod)


MESAJ_AMEF_FARA_BONURI = ("fișierul AMEF nu poartă numărul de bonuri fiscale (atributul nrB al raportului Z) — fără el "
                          "raportul nu poate intra în D394; verifică exportul casei de marcat")


# --- G3: garduri de rol/acces (403) — explicit: ce drept lipsește + cine îl acordă ---
ROL_INSUFICIENT = "Nu ai rolul necesar pentru această acțiune. Cere-i administratorului cabinetului dreptul potrivit."
DOAR_ADMIN_ICONTA = "Acțiune rezervată administratorului iConta (furnizorul aplicației)."
DOAR_ADMIN_CABINET = "Acțiune rezervată administratorului cabinetului. Cere-i lui să o facă."
DOAR_PATRON = "Acțiune rezervată patronului cabinetului. Cere-i lui să o facă."
FARA_DREPT_VALIDARE = "Nu ai dreptul de a valida declarații. Cere-i administratorului cabinetului să ți-l acorde."
FARA_DREPT_DEPUNERE = "Nu ai dreptul de a depune declarații. Cere-i administratorului cabinetului să ți-l acorde."
FARA_DREPT_PREGATIRE = "Nu ai dreptul de a pregăti declarații. Cere-i administratorului cabinetului să ți-l acorde."  # [B4]
# [probare invalid, 03.09.2026] Forma dinainte — „Nu ai acces la această firmă. Cere-i
# administratorului cabinetului să ți-o atribuie." — AFIRMA o cauză pe care ruta nu o poate
# ști: pe un `tenant_id` inexistent (999999) spunea că firma există și că e o chestiune de
# drepturi, și trimitea omul să ceară o atribuire imposibilă. `POST /coada` răspundea deja
# corect, cu „inexistent sau fără acces" — două mesaje pentru aceeași stare, unul fals.
FARA_ACCES_TENANT = ("Firma nu există în portofoliu sau nu ți-e atribuită. Dacă există și "
                     "ar trebui să lucrezi pe ea, cere-i administratorului cabinetului să ți-o atribuie.")
# [decizia 1, Costin 03.09.2026] CODUL STA LANGA MESAJ, nu pe rută. Patru rute foloseau mesajul
# ăsta, trei cu `403` și una cu `404`, pentru exact aceeași stare — iar `POST /coada`, care are
# mesajul lui, răspundea `404` de la început. Costin: *„404 pe amândouă. Mesajul «nu există în
# portofoliu sau nu ți-e atribuită» e același în ambele cazuri, deci nu divulgă nimic — 404 nu
# pierde protecția lui 403, dar scapă de refuzul care spune «n-ai drepturi» când firma nu e
# acolo."* Fiindcă mesajul nu deosebește „nu există" de „nu ți-e atribuită", `404` nu spune mai
# mult decât `403`: cine întreabă află același lucru din amândouă. Constanta există ca alegerea
# să nu se mai poată face per-rută: o a doua rută care ar vrea alt cod ar trebui s-o scrie ea, la
# vedere.
COD_FARA_ACCES_TENANT = 404
FARA_ACCES_RAPORTARE = "Nu ai acces la această raportare."
FARA_ACCES = "Nu ai acces la această resursă."
