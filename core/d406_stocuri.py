# -*- coding: utf-8 -*-
"""D406 Stocuri (SAF-T la cerere ANAF, sectiunea PhysicalStock) - generator PUR.
Structura verificata pe saft.xsd oficial: PhysicalStockEntry{WarehouseID,
ProductCode, StockAccountNo?, ProductType, StockAccountCommodityCode, OwnerID,
UOMPhysicalStock, UOMToUOMBaseConversionFactor, UnitPrice,
OpeningStockQuantity, OpeningStockValue, ClosingStockQuantity,
ClosingStockValue, StockCharacteristics{...}}.
Sold = cumul miscari (intrare +, ajustare de valoare +/- cu semnul ei, iesire -) pana la data; pret unitar mediu."""
from decimal import Decimal, ROUND_HALF_UP
from xml.sax.saxutils import escape

B2 = Decimal("0.01")
B3 = Decimal("0.001")

def _d(x, q=B2):
    return Decimal(str(x or 0)).quantize(q, rounding=ROUND_HALF_UP)

def solduri(miscari, data_start, data_end):
    """miscari: [{data, tip intrare|iesire|ajustare, cantitate, valoare}] pt. UN articol.
    Returneaza cantitati/valori la deschidere (< data_start) si inchidere (<= data_end)."""
    oq = ov = cq = cv = Decimal("0")
    for m in miscari:
        # [08.10 §6 pct.2] `ajustare` = diferența de preț a facturii legate de NIR: cantitate 0, valoarea adunată cu semnul ei
        semn = -1 if m["tip"] == "iesire" else 1
        q = Decimal(str(m["cantitate"])) * semn
        v = Decimal(str(m["valoare"])) * semn
        if m["data"] < data_start:
            oq += q; ov += v
        if m["data"] <= data_end:
            cq += q; cv += v
    if cq < 0 or cv < 0:
        raise ValueError("stoc negativ la închidere - verifică mișcările")
    pret = (cv / cq).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP) if cq > 0 else Decimal("0")
    return {"open_q": oq.quantize(B3, rounding=ROUND_HALF_UP), "open_v": ov.quantize(B2, rounding=ROUND_HALF_UP),
            "close_q": cq.quantize(B3, rounding=ROUND_HALF_UP), "close_v": cv.quantize(B2, rounding=ROUND_HALF_UP), "pret": pret}

#: [AC614] MF.PS.18 StockCharacteristic e SAFshorttextType (cel mult 18 caractere): caracteristica definită de utilizator e unitatea de măsură,
#: a cărei valoare (MF.PS.19) e UM-ul articolului — denumirea articolului nu e o caracteristică și depășea lungimea (respinsă de DUK)
CARACTERISTICA_STOC = "Unitate masura"


def owner_id_saft(owner_id):
    """[AC614] MF.PS.9 OwnerID: tipul pe două cifre urmat de codul proprietarului — «00» + CUI (fără RO) la operatorul economic român
    (schema SAF-T RO, d406_schema_anaf.xlsx, MF.PS.9 / MF.O.3); un cod deja în acest format rămâne neschimbat."""
    cifre = "".join(ch for ch in str(owner_id or "") if ch.isdigit())
    return cifre if cifre.startswith("00") else "00" + cifre


def xml_entry(articol, s, owner_id, warehouse="1", pret_fisier=False):
    """[AC614] În fișierul complet (`pret_fisier`) UnitPrice se scrie N(16.2), cum îl cere validatorul oficial („nu respecta modelul: 16.2” la
    4 zecimale; schema SAF-T RO, MF.PS.12: „maxim 2 cifre după punctul zecimal”); fragmentul rutei vechi păstrează contractul consumatorilor lui
    (prețul unitar mediu cu 4 zecimale)."""
    e = escape
    return f"""<nsSAFT:PhysicalStockEntry>
<nsSAFT:WarehouseID>{e(str(warehouse))}</nsSAFT:WarehouseID>
<nsSAFT:ProductCode>{e(str(articol['id']))}</nsSAFT:ProductCode>
<nsSAFT:StockAccountNo>{e(articol.get('cont_stoc') or '371')}</nsSAFT:StockAccountNo>
<nsSAFT:ProductType>{e(articol.get('tip_produs') or 'MARFA')}</nsSAFT:ProductType>
<nsSAFT:StockAccountCommodityCode>{e(articol.get('cont_stoc') or '371')}</nsSAFT:StockAccountCommodityCode>
<nsSAFT:OwnerID>{e(owner_id_saft(owner_id))}</nsSAFT:OwnerID>
<nsSAFT:UOMPhysicalStock>{e(articol.get('um') or 'buc')}</nsSAFT:UOMPhysicalStock>
<nsSAFT:UOMToUOMBaseConversionFactor>1</nsSAFT:UOMToUOMBaseConversionFactor>
<nsSAFT:UnitPrice>{_d(s['pret']) if pret_fisier else s['pret']}</nsSAFT:UnitPrice>
<nsSAFT:OpeningStockQuantity>{s['open_q']}</nsSAFT:OpeningStockQuantity>
<nsSAFT:OpeningStockValue>{s['open_v']}</nsSAFT:OpeningStockValue>
<nsSAFT:ClosingStockQuantity>{s['close_q']}</nsSAFT:ClosingStockQuantity>
<nsSAFT:ClosingStockValue>{s['close_v']}</nsSAFT:ClosingStockValue>
<nsSAFT:StockCharacteristics><nsSAFT:StockCharacteristic>{e(CARACTERISTICA_STOC)}</nsSAFT:StockCharacteristic>
<nsSAFT:StockCharacteristicValue>{e(articol.get('um') or 'buc')}</nsSAFT:StockCharacteristicValue>
</nsSAFT:StockCharacteristics>
</nsSAFT:PhysicalStockEntry>"""

def xml_physical_stock(articole_cu_miscari, data_start, data_end, owner_id, pret_fisier=False):
    """articole_cu_miscari: [(articol_dict, [miscari])]. Sare articolele fara miscari."""
    parti = []
    for art, mis in articole_cu_miscari:
        if not mis:
            continue
        s = solduri(mis, data_start, data_end)
        parti.append(xml_entry(art, s, owner_id, pret_fisier=pret_fisier))
    if not parti:
        raise ValueError("niciun articol cu mișcări în perioada")
    return "<nsSAFT:PhysicalStock>\n" + "\n".join(parti) + "\n</nsSAFT:PhysicalStock>"


def xml_d406_stocuri_cerere(prof, articole_cu_miscari, data_start, data_end, owner_id, data_creata=None):
    """[AC614] D406 STOCURI la cererea ANAF (HeaderComment «C»), FIȘIER COMPLET, pe o perioadă: antetul firmei (`d406.antet_firma`, aceeași
    sursă ca D406 lunar și anual), perioada declarată exact — intervalul fișierului, prin SelectionStartDate / SelectionEndDate (și lunile
    lui) —, secțiunea PhysicalStock cu stocul de deschidere (dinaintea primei zile) și de închidere (sfârșitul ultimei zile) pe fiecare
    articol cu mișcări până la sfârșitul perioadei; restul secțiunilor prezente și goale, ca la profilul anual (OPANAF 1783/2021, anexa 4
    pct. 9–10). `ValueError` dacă niciun articol nu are mișcări sau solduri în perioadă."""
    from datetime import date
    from core.d406 import antet_firma
    e = escape
    fragment = xml_physical_stock(articole_cu_miscari, data_start, data_end, owner_id, pret_fisier=True).replace("nsSAFT:", "")
    companie = "\n".join(antet_firma(prof))
    tab = (prof.get("baza_contabila") or "A").upper()
    dc = data_creata or date.today().isoformat()
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<AuditFile xmlns="mfp:anaf:dgti:d406:declaratie:v1">
  <Header>
    <AuditFileVersion>2.4.9</AuditFileVersion>
    <AuditFileCountry>RO</AuditFileCountry>
    <AuditFileDateCreated>{dc}</AuditFileDateCreated>
    <SoftwareCompanyName>iConta</SoftwareCompanyName>
    <SoftwareID>iConta SaaS</SoftwareID>
    <SoftwareVersion>1.0</SoftwareVersion>
{companie}
    <DefaultCurrencyCode>RON</DefaultCurrencyCode>
    <SelectionCriteria>
      <SelectionStartDate>{data_start.isoformat()}</SelectionStartDate>
      <SelectionEndDate>{data_end.isoformat()}</SelectionEndDate>
    </SelectionCriteria>
    <HeaderComment>C</HeaderComment>
    <SegmentIndex>1</SegmentIndex>
    <TotalSegmentsInsequence>1</TotalSegmentsInsequence>
    <TaxAccountingBasis>{e(tab)}</TaxAccountingBasis>
  </Header>
  <MasterFiles>
    <GeneralLedgerAccounts/>
    <Customers/>
    <Suppliers/>
    <TaxTable/>
    <UOMTable/>
    <AnalysisTypeTable/>
    <MovementTypeTable/>
    <Products/>
    {fragment}
    <Owners/>
    <Assets/>
  </MasterFiles>
  <GeneralLedgerEntries/>
  <SourceDocuments>
    <SalesInvoices/>
    <PurchaseInvoices/>
    <Payments/>
    <MovementOfGoods/>
  </SourceDocuments>
</AuditFile>
"""
