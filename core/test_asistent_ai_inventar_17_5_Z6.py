# -*- coding: utf-8 -*-
"""[17.5-Z6, AC927 C1] Inventarul interogărilor pe `public.users` din tot arborele aplicației (core/ și main.py, fără teste și migrări): fiecare fișier
are clasa lui față de asistentul AI. Un fișier nou care citește conturile pică până e clasificat; un fișier de ACCES ori un LOC UMAN care nu mai
filtrează contul AI (`este_ai`) pică și el. Clasele:
  acces      — autentificare, sesiune, link magic, resetare, activare, schimbarea adresei: contul AI e refuzat (filtru `este_ai` în fișier);
  uman       — invitații, limite de personal, validatori, prezență, distribuția muncii, destinatarii mesajelor, indicatorii oamenilor: AI exclus
               (filtru `este_ai` în fișier);
  gestionare — lista de gestionare și evidența asistentului: AI păstrat explicit (`este_ai` în fișier);
  autor      — numele autorului unei urme (jurnal, istoric, rapoarte): AI apare cu numele lui «asistent AI (OP-…)», nimic de filtrat;
  rol        — interogarea cere un rol pe care contul AI nu-l poate avea (admin_firma, superadmin, client) ori contul propriu al sesiunii (pe care AI
               nu o are): exclus prin construcție (`users_ai_drepturi`, `auth_api`);
  date       — export / ștergere GDPR a cabinetului ori text descriptiv: contul AI e o dată a cabinetului, ca oricare."""
import glob
import os
import re

RAD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INVENTAR = {
    "core/auth_api.py": "acces", "core/repo_utilizatori.py": "acces", "core/reset_parola.py": "acces", "core/uc_public.py": "acces",
    "core/asistenti_api.py": "gestionare", "core/asistent_ai.py": "gestionare", "core/asistent_ai_job.py": "gestionare",
    "core/capacitate_api.py": "uman", "core/coada_api.py": "uman", "core/repo_admin.py": "uman", "core/uc_fisa_cabinet.py": "uman",
    "core/repo_inceput.py": "uman", "core/repo_notificari_termene.py": "uman", "core/tenant_stergere.py": "uman", "core/notificari_api.py": "uman",
    "core/artefacte.py": "autor", "core/jurnal_actiuni.py": "autor", "core/jurnal_api.py": "autor", "core/pachete_api.py": "autor",
    "core/repo_declaratii.py": "autor", "core/salariati_api.py": "autor", "core/setari_platforma.py": "autor", "core/stocuri_lant.py": "autor",
    "core/rapoarte_comerciale_api.py": "autor", "core/rapoarte_firma.py": "autor", "core/raportari_api.py": "autor", "core/repo_firma_profil.py": "autor",
    "core/rip_api.py": "autor", "core/uc_tenants.py": "autor", "core/alerta_acces.py": "autor",
    "core/acces_suport.py": "rol", "core/drepturi.py": "rol", "core/factor_cabinet.py": "rol", "core/facturare_emitere.py": "rol",
    "core/facturare_job.py": "rol", "core/firma_rezumat.py": "rol", "core/repo_notificari_livrare.py": "rol", "core/repo_sinteza_zilnica.py": "rol",
    "core/repo_cont_notificari.py": "rol", "core/repo_main.py": "rol", "core/uc_abonament.py": "rol", "core/uc_facturare_admin.py": "rol",
    "core/uc_comun.py": "rol",
    # [17.5-T] actualizat la decizia arhitectului E din 28.12.2026 (comanda 17.5-Z28, P8, core/dpa.py): acordul de prelucrare citește contul propriu
    # al sesiunii (șeful care acceptă), pe care contul AI nu-l are
    "core/dpa.py": "rol",
    "core/gdpr_export.py": "date", "core/gdpr_sterge.py": "date", "core/p4_clasificare.py": "date", "core/migrari_registru.py": "date",
}
CLASE_CU_FILTRU = ("acces", "uman", "gestionare")
_RE = re.compile(r"public\.users\b|JOIN users |FROM users ")


def _fisiere():
    toate = sorted(glob.glob(os.path.join(RAD, "core", "*.py"))) + [os.path.join(RAD, "main.py")]
    for p in toate:
        rel = os.path.relpath(p, RAD)
        if os.path.basename(p).startswith(("test_", "migrare_")) or os.path.basename(p) == "conftest.py":
            continue
        with open(p, encoding="utf-8") as f:
            if _RE.search(f.read()):
                yield rel


def test_fiecare_fisier_care_citeste_conturile_e_clasificat_fata_de_asistentul_ai():
    gasite = set(_fisiere())
    assert len(gasite) >= 40, "inventarul nu vede arborele (%d fișiere)" % len(gasite)
    neclasificate = sorted(gasite - set(INVENTAR))
    assert not neclasificate, "fișiere care citesc public.users fără clasă față de asistentul AI: %s" % neclasificate
    disparute = sorted(set(INVENTAR) - gasite)
    assert not disparute, "clase pentru fișiere care nu mai citesc public.users (scoate-le din inventar): %s" % disparute


def test_accesul_si_locurile_umane_filtreaza_contul_ai():
    lipsa = []
    for rel, clasa in INVENTAR.items():
        if clasa in CLASE_CU_FILTRU:
            with open(os.path.join(RAD, rel), encoding="utf-8") as f:
                if "este_ai" not in f.read():
                    lipsa.append(rel)
    assert not lipsa, "fișiere de acces / locuri umane fără filtrul contului AI: %s" % lipsa
