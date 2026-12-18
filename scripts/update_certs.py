"""Update the certifications list on the home page from your Microsoft Learn transcript.

Microsoft Learn shows every certification the day you pass it, with its real
expiry date, so this is more accurate than LinkedIn.

The transcript share ID (the last part of your "Share link") is read from the
LEARN_SHARE_ID environment variable, so it never has to be written in this public repo:

    GitHub: Settings → Secrets and variables → Actions → LEARN_SHARE_ID
    Locally: $env:LEARN_SHARE_ID = "<id>"; py scripts/update_certs.py

Only the certification names and dates are used. Nothing else from the transcript
(e-mail, exams, modules) is saved anywhere.
Runs weekly from .github/workflows/certs.yml and only rewrites index.html when something changed.
"""
import html
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "index.html"
API = "https://learn.microsoft.com/api/profiles/transcript/share/{}"
UA = "Mozilla/5.0 (compatible; exlab-site-updater)"


def fetch(share_id):
    req = urllib.request.Request(API.format(share_id), headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    certs = (data.get("certificationData") or {}).get("activeCertifications")
    if certs is None:
        raise SystemExit("The transcript has no certification data. Is sharing still turned on in Microsoft Learn?")
    return certs


def short_name(name):
    m = re.match(r"^Microsoft( 365)? Certified:\s*(.+)$", name.strip())
    if not m:
        return name.strip()
    rest = m.group(2).strip()
    # "Microsoft 365 Certified: Administrator Expert" needs the product name to make sense.
    if m.group(1) and not rest.lower().startswith("teams"):
        rest = "Microsoft 365 " + rest
    return rest


def rank(name):
    n = name.lower()
    for i, key in enumerate(("expert", "specialty", "associate")):
        if key in n:
            return i
    return 4 if "fundamentals" in n else 3


def build(certs):
    # Expert → Specialty → Associate → other → Fundamentals; newest first inside each level.
    rows = sorted((c for c in certs if c.get("name")), key=lambda c: c.get("dateEarned") or "", reverse=True)
    rows.sort(key=lambda c: rank(c["name"]))
    out = []
    for c in rows:
        year = (c.get("dateEarned") or "")[:4]
        exp = (c.get("expiration") or "")[:10]
        title = f' title="Valid until {exp}"' if exp else ""
        out.append(f'      <li{title}><b>{html.escape(short_name(c["name"]))}</b><span>{year}</span></li>')
    return "\n".join(out), len(rows)


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    share_id = (sys.argv[1] if len(sys.argv) > 1 else os.environ.get("LEARN_SHARE_ID", "")).strip()
    if not share_id:
        raise SystemExit("Set LEARN_SHARE_ID (the last part of your Microsoft Learn transcript share link).")

    certs_html, count = build(fetch(share_id))
    if count == 0:
        raise SystemExit("No active certifications found; leaving the page unchanged.")

    page = PAGE.read_text(encoding="utf-8")
    block = re.compile(r"(<!-- learn:certs -->\n)(.*?)(\n\s*<!-- /learn:certs -->)", re.S)
    stat = re.compile(r'<b id="stat-certs"[^>]*>[^<]*</b>')
    if not block.search(page) or not stat.search(page):
        raise SystemExit("Markers <!-- learn:certs --> or <b id=\"stat-certs\"> not found in index.html")
    new = block.sub(lambda m: m.group(1) + certs_html + m.group(3), page)
    new = stat.sub(f'<b id="stat-certs" data-count="{count}">{count}</b>', new)

    if new == page:
        print(f"No change: {count} active certifications.")
        return
    PAGE.write_text(new, encoding="utf-8")
    print(f"Updated index.html: {count} active Microsoft certifications.")


if __name__ == "__main__":
    main()
