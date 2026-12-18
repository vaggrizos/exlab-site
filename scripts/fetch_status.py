"""Check whether Azure and Microsoft 365 are having problems, and save assets/status.json.

Runs every 15 minutes from .github/workflows/status.yml.

Public sources (no login needed):
  * Azure Status RSS            - incidents happening right now
  * Azure status history page   - recent outages with their post-incident summaries
  * status.cloud.microsoft API  - Microsoft 365 major incidents + consumer services

Optional (Microsoft 365 business services such as Teams, Exchange, SharePoint):
  Microsoft only shows these to a signed-in tenant admin, through Microsoft Graph.
  Set these three environment variables / GitHub secrets to switch it on:
     M365_TENANT_ID, M365_CLIENT_ID, M365_CLIENT_SECRET
  The app registration needs the Microsoft Graph *application* permission
  ServiceHealth.Read.All (with admin consent). Use your own lab / developer tenant.

The file is only rewritten when something actually changed, so the
GitHub Action does not create a commit every 15 minutes.

Run it yourself:  python scripts/fetch_status.py
"""
import html
import json
import os
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "assets" / "status.json"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) exlab-status/1.0"

AZURE_RSS = "https://azure.status.microsoft/en-us/status/feed/"
AZURE_HISTORY = "https://azure.status.microsoft/en-us/status/history/"
AZURE_SUMMARY = "https://status.cloud.microsoft/api/posts/azure"
M365_MAJOR = "https://status.cloud.microsoft/api/posts/mac"
M365_CONSUMER = "https://status.cloud.microsoft/api/posts/m365Consumer"

EUROPE_WORDS = ("europe", "uk ", "uk south", "uk west", "france", "germany", "norway", "sweden",
                "switzerland", "italy", "poland", "spain", "austria", "belgium", "denmark",
                "greece", "finland", "ireland", "netherlands")
FALLBACK_REGIONS = ["West Europe", "North Europe", "UK South", "UK West", "France Central",
                    "Germany West Central", "Italy North", "Sweden Central", "Switzerland North",
                    "Norway East", "Poland Central", "Spain Central", "East US", "East US 2",
                    "West US", "Central US", "Southeast Asia", "East Asia", "Japan East"]


def get(url, data=None, headers=None):
    h = {"User-Agent": UA}
    h.update(headers or {})
    req = urllib.request.Request(url, data=data, headers=h)
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", errors="replace")


def text(s, limit=None):
    s = re.sub(r"<[^>]+>", " ", s or "")
    s = html.unescape(re.sub(r"\s+", " ", s)).replace(" ", " ").strip()
    if limit and len(s) > limit:
        s = s[:limit].rsplit(" ", 1)[0] + "…"
    return s


def iso(dt):
    return dt.astimezone(timezone.utc).isoformat() if dt else None


def rfc_date(value):
    try:
        return iso(parsedate_to_datetime((value or "").replace(" Z", " +0000")))
    except Exception:
        return None


def find_regions(s, regions):
    s_low = " " + (s or "").lower() + " "
    found = [r for r in regions if " " + r.lower() + " " in s_low or " " + r.lower() + "," in s_low
             or " " + r.lower() + "." in s_low or " " + r.lower() + ")" in s_low]
    # keep the longest names only (avoid "East US" inside "East US 2")
    return [r for r in found if not any(r != o and r in o for o in found)]


def is_europe(regions, title):
    blob = (" ".join(regions) + " " + title).lower() + " "
    return any(w in blob for w in EUROPE_WORDS)


# ---------------------------------------------------------------- Azure
def azure_history():
    page = get(AZURE_HISTORY)
    sel = re.search(r'<select[^>]*id="wa-dropdown-(?:history-)?region"[^>]*>(.*?)</select>', page, re.S)
    regions = [html.unescape(n).strip() for n in re.findall(r'<option value="[^"]+">([^<]+)</option>', sel.group(1))] if sel else []
    regions = [r for r in regions if r.lower() not in ("all regions", "all", "global")] or FALLBACK_REGIONS

    items = []
    for m in re.finditer(r'<span class="hide-text">([^<]+)</span>\s*<div[^>]*incident-history-title">\s*(.*?)\s*</div>\s*'
                         r'<div[^>]*incident-history-tracking-id">\s*Tracking ID:\s*([A-Z0-9-]+)', page, re.S):
        date_s, title, tid = m.group(1).strip(), text(m.group(2)), m.group(3)
        body_m = re.search(r'id="incident-history-collapse-' + re.escape(tid) + r'"(.*?)(?:incident-history-item|$)', page[m.end():m.end() + 60000], re.S)
        body = body_m.group(1) if body_m else ""
        # first real paragraph after "What happened?"
        paras = [text(p) for p in re.findall(r"<p>(.*?)</p>", body, re.S)]
        paras = [p for p in paras if p and not p.endswith("?") and len(p) > 40 and not p.lower().startswith(("watch our", "this is our", "join either"))]
        summary = text(paras[0], 260) if paras else ""
        try:
            d = datetime.strptime(date_s, "%m/%d/%Y").replace(tzinfo=timezone.utc)
        except ValueError:
            d = None
        state = title.split(" - ", 1)[0] if " - " in title[:20] else ""
        clean_title = title.split(" - ", 1)[1] if state else title
        pir = re.match(r"Post Incident Review \(PIR\)\s*[–—-]\s*", clean_title)
        if pir:
            state, clean_title = "PIR", clean_title[pir.end():]
        # look for region names in the title and the first paragraphs of the report
        regs = find_regions(clean_title + " " + " ".join(paras[:4]), regions)
        items.append({
            "date": iso(d), "title": clean_title, "state": state, "trackingId": tid,
            "summary": summary, "regions": regs, "europe": is_europe(regs, clean_title),
            "link": AZURE_HISTORY,
        })
    return items, regions


def azure_active(regions):
    root = ET.fromstring(get(AZURE_RSS).encode("utf-8"))
    out = []
    for it in root.iter("item"):
        title = text(it.findtext("title"))
        desc = text(it.findtext("description"), 300)
        regs = find_regions(title + " " + desc, regions)
        out.append({
            "title": title, "summary": desc, "date": rfc_date(it.findtext("pubDate")),
            "regions": regs, "europe": is_europe(regs, title),
            "link": (it.findtext("link") or "https://azure.status.microsoft/").strip(),
        })
    return out


def azure_summary():
    d = json.loads(get(AZURE_SUMMARY))
    return {"status": d.get("Status") or "", "message": text(d.get("Message"), 300)}


# ---------------------------------------------------------------- Microsoft 365 (public)
def m365_major():
    d = json.loads(get(M365_MAJOR))
    title = text(d.get("Title"))
    msg = text(d.get("Message"), 400)
    status = d.get("Status") or ""
    # When everything is fine Microsoft shows a generic "this site is updated when…" note.
    active = bool(title) or status.lower() not in ("available", "operational", "")
    return {"status": status, "active": active, "title": title,
            "message": msg if active else "", "updated": d.get("LastUpdatedTime")}


def m365_consumer():
    rows = json.loads(get(M365_CONSUMER))
    return [{"service": r.get("ServiceDisplayName"), "status": r.get("Status"),
             "title": text(r.get("Title")), "message": text(r.get("Message"), 240)} for r in rows]


# ---------------------------------------------------------------- Microsoft 365 (tenant, optional)
def m365_tenant():
    tid, cid, sec = (os.environ.get(k) for k in ("M365_TENANT_ID", "M365_CLIENT_ID", "M365_CLIENT_SECRET"))
    if not (tid and cid and sec):
        return None
    tok = json.loads(get(
        f"https://login.microsoftonline.com/{tid}/oauth2/v2.0/token",
        data=urllib.parse.urlencode({"client_id": cid, "client_secret": sec, "grant_type": "client_credentials",
                                     "scope": "https://graph.microsoft.com/.default"}).encode(),
        headers={"Content-Type": "application/x-www-form-urlencoded"}))["access_token"]
    auth = {"Authorization": "Bearer " + tok}
    overview = json.loads(get("https://graph.microsoft.com/v1.0/admin/serviceAnnouncement/healthOverviews", headers=auth))
    since = (datetime.now(timezone.utc) - timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ")
    issues = json.loads(get(
        "https://graph.microsoft.com/v1.0/admin/serviceAnnouncement/issues?$top=50&$filter="
        + urllib.parse.quote(f"lastModifiedDateTime ge {since}"), headers=auth))
    keep = ("Exchange Online", "Microsoft Teams", "SharePoint Online", "OneDrive for Business",
            "Microsoft Entra", "Microsoft Intune", "Microsoft 365 suite", "Microsoft 365 apps",
            "Microsoft Copilot (Microsoft 365)", "Microsoft Defender XDR", "Power Platform")
    services = [{"service": s["service"], "status": s["status"]} for s in overview.get("value", [])
                if any(s["service"].startswith(k) for k in keep)]
    out = []
    for i in issues.get("value", []):
        if i.get("classification") != "incident":
            continue  # advisories are minor; only show real incidents
        out.append({
            "id": i.get("id"), "service": i.get("service"), "title": text(i.get("title")),
            "impact": text(i.get("impactDescription"), 260), "status": i.get("status"),
            "resolved": bool(i.get("isResolved")), "start": i.get("startDateTime"),
            "end": i.get("endDateTime"), "europe": "europe" in (i.get("impactDescription") or "").lower(),
        })
    out.sort(key=lambda x: (x["resolved"], -(datetime.fromisoformat(x["start"].replace("Z", "+00:00")).timestamp() if x["start"] else 0)))
    return {"services": services, "issues": out[:15]}


# ---------------------------------------------------------------- main
def safe(name, fn, *a):
    try:
        return fn(*a)
    except Exception as e:
        print(f"WARNING {name}: {e}")
        return None


def main():
    hist = safe("Azure history", azure_history)
    history, regions = hist if hist else ([], FALLBACK_REGIONS)
    active = safe("Azure active", azure_active, regions)
    summary = safe("Azure summary", azure_summary)
    major = safe("M365 major", m365_major)
    consumer = safe("M365 consumer", m365_consumer)
    tenant = safe("M365 tenant", m365_tenant)

    if active is None and summary is None and major is None:
        raise SystemExit("All status sources failed; keeping the previous status.json")

    azure_level = "ok"
    if active:
        azure_level = "major" if len(active) > 1 else "issue"
    m365_level = "ok"
    if (major and major["active"]) or any((c["status"] or "").lower() not in ("operational", "available") for c in consumer or []):
        m365_level = "issue"
    if tenant and any(not i["resolved"] for i in tenant["issues"]):
        m365_level = "issue"

    data = {
        "azure": {"level": azure_level, "summary": summary, "active": active or [], "history": history},
        "m365": {"level": m365_level, "major": major, "consumer": consumer or [], "tenant": tenant},
        "links": {"azure": "https://azure.status.microsoft/", "m365": "https://status.cloud.microsoft/",
                  "m365x": "https://x.com/MSFT365Status"},
    }
    # strip volatile timestamps before comparing so we only rewrite on real changes
    def stable(d):
        d = json.loads(json.dumps(d))
        if d["m365"].get("major"):
            d["m365"]["major"].pop("updated", None)
        return d

    old = None
    if OUT.exists():
        try:
            old = json.loads(OUT.read_text(encoding="utf-8"))
        except Exception:
            pass
    now = datetime.now(timezone.utc).isoformat()
    if old and stable({k: old.get(k) for k in data}) == stable(data):
        print("No change in status; file left as is.")
        return
    data["changed"] = now
    OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"Saved status: Azure={azure_level} ({len(active or [])} active, {len(history)} recent), M365={m365_level}"
          + (f", tenant issues={len(tenant['issues'])}" if tenant else ", tenant=off"))


if __name__ == "__main__":
    main()
