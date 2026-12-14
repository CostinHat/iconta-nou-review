# 17.5-U756 — componentele instalate în afara depozitului (pentru operator, după publicare)

Sursele sunt în depozit (checkoutul publicat `~/iconta_nou`). Nimic de mai jos nu se instalează înainte de publicarea U756. Pozițiile NEÎNCEPUTE (AC709, AC710) nu au componentă de instalat.

## AC708 — controlul nocturn (debit = credit și orfani, pe firmă și perioadă)
- Surse: `scripts/audit_nocturn_contabil.py`, `config/iconta-audit-nocturn.service`, `config/iconta-audit-nocturn.timer` (amprentele la instalare: `sha256sum` pe cele trei, comparate cu cele din checkoutul publicat).
- Înainte: `systemctl status iconta-audit-nocturn.timer iconta-audit-nocturn.service` (de obicei «absent»); dacă există, `cp -a` al ambelor unități în `~/backup_unitati_<data>/` și `systemctl is-enabled / is-active` consemnate.
- Instalare (sudo): `install -m 0644 config/iconta-audit-nocturn.service config/iconta-audit-nocturn.timer /etc/systemd/system/` · `mkdir -p /home/costin/audit_nocturn` · `systemctl daemon-reload` · `systemctl enable --now iconta-audit-nocturn.timer`.
- Programarea: zilnic la 03:40 Europe/Bucharest (după backupul de la 03:00), `Persistent=true`. Serviciul rulează ca `costin`, din `~/iconta_nou`, cu sesiune numai-citire (`SET TRANSACTION READ ONLY` prin `set_session(readonly=True)`), cu profilul `~/.iconta/db.env`; scrie numai în `~/audit_nocturn/audit_<data>.json`.
- Proba: `systemctl show iconta-audit-nocturn.timer -p FragmentPath -p NextElapseUSecRealtime -p LastTriggerUSec`; după prima execuție `journalctl -u iconta-audit-nocturn.service` (un rând pe firmă și perioadă: OK / ABATERE / EROARE_CITIRE, cu debit, credit, diferență, orfani) și raportul JSON. Ieșirea serviciului: 0 = toate «ok», 1 = abateri, 2 = eroare de citire (serviciul apare «failed», vizibil).
- Revenire: `systemctl disable --now iconta-audit-nocturn.timer` · `systemctl stop iconta-audit-nocturn.service` · `rm /etc/systemd/system/iconta-audit-nocturn.{service,timer}` (sau restaurarea din backup) · `systemctl daemon-reload` · `systemctl status` (absent). Rapoartele din `~/audit_nocturn/` rămân.
- Datele: pe producție controlul citește datele tuturor firmelor (inclusiv ale cabinetului real) numai pentru sume și numărători; instalarea o decide Costin (CLAUDE.md §7).

## AC707 — controlul cod–schemă
- `~/ghid_incoming/audit_cod_schema.py` NU există pe server (verificat la 14.12.2026, `ls`): nu e nimic de păstrat sau de înlocuit. Sursa: `scripts/audit_cod_schema.py`.
- Instalare (opțională, ca punct de intrare al operatorului): un lansator `~/ghid_incoming/audit_cod_schema.py` cu conținutul
  `import os, runpy, sys; sys.argv[0] = "/home/costin/iconta_nou/scripts/audit_cod_schema.py"; runpy.run_path(sys.argv[0], run_name="__main__")`
  sau direct `~/iconta_nou/venv/bin/python ~/iconta_nou/scripts/audit_cod_schema.py --profil ~/.iconta/test.env` (din orice director).
- Proba: pe profilul copiei de test, traseele declarate (GARZI cat.2) + `--traseu nume=cale[:interzis]` pentru o probă; ieșirea 0 / 1 (refuzuri cu traseu, fișier, linie) / 2 (eroare de citire).
- Revenire: `rm ~/ghid_incoming/audit_cod_schema.py` (lansatorul nou; nu exista înainte).
- Atenție: pe traseele declarate controlul e ROȘU azi (13 `SELECT *`, C367), până la lotul de produs care le face explicite.

## AC810 — calificarea copiei de test cu registrul incomplet
- Sursa: `scripts/califica_snapshot_test.py` (rulat din `~/iconta_nou`, cu profilul copiei). Pașii pentru lotul următor cu migrare:
  `./venv/bin/python scripts/califica_snapshot_test.py califica --profil ~/.iconta/test.env --sursa <snapshot aprobat> --sha256 <amprenta lui> --destinatie <director nou de generație>`
  apoi `… recipisa --recipisa <destinatie>/calificare.json --commit <SHA complet>` și, pentru planul declarat, `… pauza --profil … --lot <lot> --candidat <C> --e <E> --baza <B>` (75 = așteaptă migrarea).
- Calea și amprenta generației calificate se trec în fișa lotului cu migrare. Sursa aprobată rămâne neschimbată (amprenta ei înainte și după, în recipisă).
- Revenire: profilul de test rămâne pe ținta lui inițială (utilitarul nu o mută); generația calificată e un director nou, separat.

## AC756 — salvarea snapshotului de test
- `scripts/baza_test.sh salveaza --destinatie <director nou>`: nimic de instalat. Snapshoturile aprobate se citesc din fișele `~/ghid_incoming/pornire_*.txt` (și `oprite/`), din profilurile `~/.iconta/test*.env` și, opțional, din `~/.iconta/snapshoturi_aprobate.txt` (o cale pe rând, opțional urmată de sha256).

## AC759 / AC753 — publicatorul și poarta
- Nimic de instalat (în depozit). Activarea în lanțul oficial e ulterioară publicării U756: prima folosire reală (semnalul arhivat la 75; `sh scripts/poarta_lot.sh --reluare-punctuala`) o consemnează arhitectul la lotul următor.
