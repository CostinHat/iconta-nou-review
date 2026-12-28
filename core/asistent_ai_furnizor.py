# -*- coding: utf-8 -*-
"""core/asistent_ai_furnizor.py — [17.5-Z6, AC927 C3, C7] adaptorul furnizorului de AI pentru asistentul cabinetului.

Numai adaptorul SIMULAT funcționează în acest lot (comanda 17.5-Z6 pct. 5: niciun apel real). El e admis exclusiv pe un mediu de test dovedit
(`core.ai_client._director_simulat`, care refuză cheia `ICONTA_AI_SIMULAT` pe orice mediu care nu se dovedește de test). Fără el,
`adaptor()` întoarce adaptorul real, care REFUZĂ orice cerere: versiunea reală a acordului e nedefinită până la aprobarea juristului, deci
nimic nu are voie să plece spre furnizor.

Furnizorul întoarce DATE DE PROPUNERE, fără autoritate de execuție: niciun câmp din răspuns nu numește autorul, firma ori lucrarea — acestea
vin din lucrarea persistată (C2). Cererea poartă numai ce trebuie pregătirii (`cerere_minima` în `asistent_ai`); metadatele sunt opace.

Limitele furnizorului pentru loturi (Message Batches API, documentația Anthropic citită 28.12.2026, citată în raportul lotului): un lot are cel
mult 100.000 de cereri sau 256 MB; se termină de regulă în mai puțin de o oră, dar poate dura până la 24 de ore, după care cererile neterminate
expiră; rezultatele rămân disponibile 29 de zile; prețul e 50% din cel standard. De aceea calea rapidă de la 05:00 rămâne plasa lucrărilor
cu termen."""
import hashlib
import itertools
import json
import os
import threading

MODEL_SIMULAT = "claude-haiku-4-5-20251001"
_ID = itertools.count(1)
_LACAT = threading.Lock()


class Indisponibil(RuntimeError):
    """Furnizorul nu a răspuns (cădere, termen depășit, indisponibilitate la termen)."""


class Utilizare:
    def __init__(self, input_tokens, output_tokens, service_tier="standard"):
        self.input_tokens, self.output_tokens, self.service_tier = input_tokens, output_tokens, service_tier
        self.cache_read_input_tokens, self.cache_creation_input_tokens, self.cache_creation = 0, 0, None


class Raspuns:
    """Forma unui răspuns Messages (id, model, usage), cu propunerea citită din text."""
    def __init__(self, id_, model, usage, propunere):
        self.id, self.model, self.usage, self.propunere = id_, model, usage, propunere


class AdaptorReal:
    """Calea reală: nimic nu pleacă până la acordul aprobat de jurist și la confirmarea lui Costin (comanda 17.5-Z6 pct. 5)."""
    simulat = False

    def apeleaza(self, cerere):
        raise Indisponibil("Furnizorul real de AI nu e configurat pentru asistentul cabinetului.")

    def creeaza_lot(self, cereri):
        raise Indisponibil("Furnizorul real de AI nu e configurat pentru asistentul cabinetului.")

    def rezultate_lot(self, lot_id):
        raise Indisponibil("Furnizorul real de AI nu e configurat pentru asistentul cabinetului.")


class AdaptorSimulat:
    """Răspunsuri deterministe, fără rețea. `apeluri` = fiecare cerere primită (de citit în teste: zero apeluri în cazurile refuzate).
    `comportament(cerere)` (opțional) poate întoarce o propunere, poate ridica `Indisponibil` ori poate întoarce `None` (răspuns invalid)."""
    simulat = True

    def __init__(self, comportament=None, model=MODEL_SIMULAT, tier="standard", director=None):
        self.apeluri, self.loturi, self.comportament, self.model, self.tier = [], {}, comportament, model, tier
        self.director = director

    def _scrie(self, cerere):
        if self.director:
            with open(os.path.join(self.director, "asistent_ai_cereri.jsonl"), "a", encoding="utf-8") as f:
                f.write(json.dumps(cerere, ensure_ascii=False, sort_keys=True) + "\n")

    def _raspuns(self, cerere, tier=None):
        propunere = self.comportament(cerere) if self.comportament else {"accepta": True, "conturi": cerere.get("conturi_propuse") or []}
        with _LACAT:
            n = next(_ID)
        rid = "msg_sim_%s_%d" % (hashlib.sha256(json.dumps(cerere, sort_keys=True).encode()).hexdigest()[:12], n)
        return Raspuns(rid, self.model, Utilizare(120, 40, tier or self.tier), propunere)

    def apeleaza(self, cerere):
        with _LACAT:
            self.apeluri.append(("rapid", cerere))
        self._scrie(cerere)
        return self._raspuns(cerere)

    def creeaza_lot(self, cereri):
        with _LACAT:
            lot_id = "lot_sim_%d" % next(_ID)
            for c in cereri:
                self.apeluri.append(("lot", c))
            self.loturi[lot_id] = list(cereri)
        for c in cereri:
            self._scrie(c)
        return lot_id

    def rezultate_lot(self, lot_id):
        """{id_cerere: Raspuns | None (eroare / expirat)} — un lot parțial întoarce numai ce s-a terminat."""
        return {c["id_cerere"]: self._raspuns(c, "batch") for c in self.loturi.get(lot_id, [])}


_IMPLICIT = None


def adaptor():
    """Adaptorul procesului: cel simulat numai pe un mediu de test dovedit, cu `ICONTA_AI_SIMULAT` setat; altfel cel real, care refuză."""
    global _IMPLICIT
    from core import ai_client
    d = ai_client._director_simulat()      # ridică pe un mediu care nu e de test
    if d:
        if _IMPLICIT is None or not getattr(_IMPLICIT, "simulat", False):
            _IMPLICIT = AdaptorSimulat(director=d)
        return _IMPLICIT
    return AdaptorReal()
