"""Make Fortis's offline copy of CISA's Known Exploited Vulnerabilities (KEV) list.

Fortis never goes online to look up CVEs (analysts' documents stay on their machine),
so this is done by hand when an update is wanted:
  1. Download the JSON version of the KEV catalog from cisa.gov
     (search "Known Exploited Vulnerabilities Catalog"). If the browser shows it as
     text, save the page as a .json file.
  2. Run from the repo folder:
       .venv\\Scripts\\python.exe scripts\\update_kev.py <path-to-downloaded.json>
It checks the file looks like CISA's catalog, keeps only the fields Fortis shows, and
writes core/cve/cisa_kev.json with the catalog version, so every reference check can say
which version it used. The downloaded file is only read as JSON data, never run.
"""
import json
import os
import sys

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "core", "cve", "cisa_kev.json")
KEEP = ["cveID", "vendorProject", "product", "vulnerabilityName", "dateAdded",
        "knownRansomwareCampaignUse", "cwes"]


def main(path: str) -> None:
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    vulns = data.get("vulnerabilities")
    if not (isinstance(vulns, list) and "catalogVersion" in data and vulns and "cveID" in vulns[0]):
        sys.exit("This doesn't look like CISA's KEV catalog (no catalogVersion / vulnerabilities / cveID).")
    out = {
        "source": "CISA Known Exploited Vulnerabilities Catalog (https://www.cisa.gov/known-exploited-vulnerabilities-catalog)",
        "catalogVersion": data["catalogVersion"],
        "dateReleased": data.get("dateReleased", ""),
        "count": len(vulns),
        "vulnerabilities": [{k: v.get(k) for k in KEEP} for v in vulns],
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    print(f"Wrote {out['count']} CVEs (catalog version {out['catalogVersion']}) to {OUT}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])