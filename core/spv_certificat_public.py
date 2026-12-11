"""Reține numai data X.509 a certificatului public confirmat de operator pentru conexiunea SPV."""
import argparse
from datetime import date
import hashlib
import os
import re
from pathlib import Path
from tempfile import NamedTemporaryFile

def _cale(tip, principal_id, serial):
    if tip not in {"firm", "tenant"}:
        raise ValueError("Tip de conexiune SPV necunoscut.")
    serie = str(serial).replace(":", "").strip().upper()
    if not re.fullmatch(r"[0-9A-F]+", serie):
        raise ValueError("Serie de certificat necunoscută.")
    cheie = hashlib.sha256(serie.lstrip("0").encode()).hexdigest()
    return Path.home() / ".iconta" / "valabilitate_spv" / f"{tip}-{int(principal_id)}-{cheie}"

def expirare(tip, principal_id, serial):
    try:
        return date.fromisoformat(_cale(tip, principal_id, serial).read_text().strip()).isoformat()
    except (OSError, ValueError):
        return None

def inregistreaza(tip, principal_id, serial, fisier):
    from cryptography import x509
    data = Path(fisier).read_bytes()
    cert = (x509.load_pem_x509_certificate(data) if data.lstrip().startswith(b"-----BEGIN CERTIFICATE-----")
            else x509.load_der_x509_certificate(data))
    candidat = str(serial).replace(":", "").strip().upper()
    if not re.fullmatch(r"[0-9A-F]+", candidat) or int(candidat, 16) != cert.serial_number:
        raise ValueError("Seria certificatului public diferă de seria conexiunii SPV.")
    loc = _cale(tip, principal_id, serial)
    loc.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", dir=loc.parent, delete=False) as f:
        f.write(cert.not_valid_after_utc.date().isoformat() + "\n")
    os.replace(f.name, loc)
    return expirare(tip, principal_id, serial)

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("tip",choices=("firm","tenant"))
    p.add_argument("principal_id",type=int)
    p.add_argument("serial",help="seria conexiunii SPV din aplicație")
    p.add_argument("certificat",help="certificat public X.509 al titularului, DER sau PEM")
    a=p.parse_args()
    print(inregistreaza(a.tip,a.principal_id,a.serial,a.certificat))
