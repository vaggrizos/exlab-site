"""Rebuild the career path and "years in IT" on the home page from your LinkedIn data export.
(Certifications come from Microsoft Learn instead: see scripts/update_certs.py.)

Why an export? LinkedIn does not let websites read your jobs (its API only shares
name, photo and email), and copying profile pages automatically is against
LinkedIn's rules. The official export is the safe way.

HOW TO UPDATE (after you change a job on LinkedIn):
  1. LinkedIn → Settings → Data privacy → "Get a copy of your data"
     → pick "Positions" (the small, fast option) → Request archive.
  2. When LinkedIn emails you, download the ZIP.
  3. Either
       a) run:  py scripts/update_profile.py "C:/Users/you/Downloads/Basic_LinkedInDataExport.zip"
          (it copies ONLY Positions.csv out of the ZIP), or
       b) upload just Positions.csv to data/linkedin/ on GitHub. The
          "Update profile from LinkedIn" workflow then rebuilds the page by itself.
  ⚠ Never upload the whole ZIP: it can contain your messages and contacts.

Run without arguments to rebuild from the file already in data/linkedin/.
"""
import csv
import html
import io
import re
import sys
import zipfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "linkedin"
PAGE = ROOT / "index.html"
WANTED = ("Positions.csv",)

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
MONTHS_EL = ["Ιαν", "Φεβ", "Μαρ", "Απρ", "Μαΐ", "Ιουν", "Ιουλ", "Αυγ", "Σεπ", "Οκτ", "Νοε", "Δεκ"]


# ---------------------------------------------------------------- reading
def import_zip(zip_path):
    """Copy only the file we need out of LinkedIn's export ZIP."""
    DATA.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path) as z:
        for name in z.namelist():
            base = name.split("/")[-1]
            if base in WANTED:
                (DATA / base).write_bytes(z.read(name))
                print(f"Copied {base} from the export")
    missing = [w for w in WANTED if not (DATA / w).exists()]
    if missing:
        raise SystemExit(f"The ZIP did not contain {', '.join(missing)}. Did you include Positions in the export?")


def read_csv(name):
    path = DATA / name
    if not path.exists():
        return []
    text = path.read_text(encoding="utf-8-sig")
    # Some LinkedIn files start with a few "Notes:" lines before the real header row
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if line.startswith(("Company Name,", "Name,")):
            text = "\n".join(lines[i:])
            break
    return [{k.strip(): (v or "").strip() for k, v in row.items() if k} for row in csv.DictReader(io.StringIO(text))]


def parse_month(s):
    """'Feb 2024' -> (2024, 2); '2024' -> (2024, 1); '' -> None"""
    s = (s or "").strip()
    m = re.match(r"([A-Za-z]{3})[a-z]*\.?\s+(\d{4})", s)
    if m and m.group(1).title() in MONTHS:
        return int(m.group(2)), MONTHS.index(m.group(1).title()) + 1
    m = re.match(r"(\d{4})-(\d{1,2})", s) or re.match(r"(\d{1,2})/\d{1,2}/(\d{4})", s)
    if m:
        a, b = int(m.group(1)), int(m.group(2))
        return (a, b) if a > 31 else (b, a)
    m = re.match(r"(\d{4})$", s)
    return (int(m.group(1)), 1) if m else None


# ---------------------------------------------------------------- formatting
esc = html.escape


def bi(en, el):
    return f'<span lang="en">{en}</span><span lang="el">{el}</span>'


def fmt_month(ym):
    y, m = ym
    return bi(f"{MONTHS[m-1]} {y}", f"{MONTHS_EL[m-1]} {y}")


def duration(start, end):
    months = (end[0] - start[0]) * 12 + (end[1] - start[1]) + 1  # LinkedIn counts both months
    y, m = divmod(months, 12)
    en = " ".join(p for p in [f"{y} yr{'s' if y != 1 else ''}" if y else "", f"{m} mo{'s' if m != 1 else ''}" if m else ""] if p)
    el = " ".join(p for p in [f"{y} {'έτος' if y == 1 else 'έτη'}" if y else "", f"{m} {'μήνας' if m == 1 else 'μήνες'}" if m else ""] if p)
    return bi(en, el)


# ---------------------------------------------------------------- building
def build_career(positions, today):
    rows = []
    for p in positions:
        start = parse_month(p.get("Started On"))
        if not start:
            continue
        end = parse_month(p.get("Finished On"))
        rows.append((start, end, p))
    rows.sort(key=lambda r: (r[1] or (9999, 12), r[0]), reverse=True)

    out = []
    for start, end, p in rows:
        to = fmt_month(end) if end else bi("today", "σήμερα")
        dur = duration(start, end or today)
        current = ' current' if not end else ''
        out.append(
            f'      <div class="item reveal{current}"><div class="date">{fmt_month(start)} – {to} · {dur}</div>'
            f'<h3>{esc(p.get("Title", ""))}</h3><p>{esc(p.get("Company Name", ""))}</p></div>')
    first = min((r[0] for r in rows), default=None)
    return "\n".join(out), first


def replace_block(page, tag, content):
    pattern = re.compile(rf"(<!-- linkedin:{tag} -->\n)(.*?)(\n\s*<!-- /linkedin:{tag} -->)", re.S)
    if not pattern.search(page):
        raise SystemExit(f"Marker <!-- linkedin:{tag} --> not found in index.html")
    return pattern.sub(lambda m: m.group(1) + content + m.group(3), page)


def set_stat(page, stat_id, value, suffix=""):
    pattern = re.compile(rf'<b id="{stat_id}"[^>]*>[^<]*</b>')
    new = f'<b id="{stat_id}" data-count="{value}"' + (f' data-suffix="{suffix}"' if suffix else "") + f">{value}{suffix}</b>"
    if not pattern.search(page):
        raise SystemExit(f'Stat <b id="{stat_id}"> not found in index.html')
    return pattern.sub(new, page)


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    if len(sys.argv) > 1:
        import_zip(sys.argv[1])

    positions = read_csv("Positions.csv")
    if not positions:
        raise SystemExit("No positions found in data/linkedin/Positions.csv")

    today = (date.today().year, date.today().month)
    career_html, first = build_career(positions, today)
    years_it = (today[0] - first[0]) - (1 if today[1] < first[1] else 0)

    page = PAGE.read_text(encoding="utf-8")
    page = replace_block(page, "career", career_html)
    # Certifications now come from Microsoft Learn (scripts/update_certs.py), not LinkedIn.
    page = set_stat(page, "stat-it", years_it, "+")
    PAGE.write_text(page, encoding="utf-8")
    print(f"Updated index.html: {len(positions)} positions, "
          f"{years_it}+ years in IT (since {MONTHS[first[1]-1]} {first[0]}).")


if __name__ == "__main__":
    main()
