"""SEC EDGAR public-data adapter. Filings are disclosures, not live institutional flows."""
import os
import httpx

BASE = "https://data.sec.gov"

def _headers():
    agent = os.getenv("SEC_USER_AGENT", "")
    if not agent or "@" not in agent:
        raise RuntimeError("Set SEC_USER_AGENT to a descriptive app name and contact email.")
    return {"User-Agent": agent, "Accept-Encoding": "gzip, deflate"}

def company_submissions(cik: str) -> dict:
    normalized = str(cik).zfill(10)
    response = httpx.get(f"{BASE}/submissions/CIK{normalized}.json", headers=_headers(), timeout=20)
    response.raise_for_status()
    payload = response.json()
    recent = payload.get("filings", {}).get("recent", {})
    rows = []
    forms = recent.get("form", [])
    for index, form in enumerate(forms):
        if form in ("13F-HR", "13F-HR/A", "10-K", "10-Q", "8-K"):
            rows.append({
                "form": form,
                "filing_date": recent.get("filingDate", [])[index],
                "report_date": recent.get("reportDate", [])[index],
                "accession_number": recent.get("accessionNumber", [])[index],
                "source": "SEC EDGAR",
                "classification": "reported_disclosure",
            })
    return {"cik": normalized, "entity": payload.get("name"), "filings": rows}
