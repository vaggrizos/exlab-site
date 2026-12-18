"""Check every link on the site and report the ones that are broken or have quietly moved.

  * BROKEN - the page answers with an error (404, 410, 500…) or cannot be reached.
  * MOVED  - the page still loads, but Microsoft redirects it to a DIFFERENT page
             (adding /en-us/ or a trailing slash does not count as moved).
  * MISSING FILE - a link to a page or image inside the site that does not exist.

Runs monthly from .github/workflows/links.yml, which opens a GitHub issue with
the report when something needs fixing. Run it yourself:

    python scripts/check_links.py            (prints the report)
    python scripts/check_links.py --md out.md  (also saves it as Markdown)

Exit code 1 means something needs fixing.
"""
import re
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit, urljoin

ROOT = Path(__file__).resolve().parent.parent
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) exlab-linkcheck/1.0"

# Links we never test: placeholders, sites that block robots, mail links.
SKIP = (
    "linkedin.com", "x.com/", "twitter.com", "github.com/your-github", "your-learn-profile",
    "localhost", "127.0.0.1", "mailto:", "tel:", "javascript:", "portal.azure.com",
)
LOCALE = re.compile(r"^/[a-z]{2}-[a-z]{2}(?=/|$)", re.I)


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.found = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        for key in ("href", "src"):
            if a.get(key) and tag in ("a", "img", "link", "script"):
                self.found.append(a[key])


def site_pages():
    for p in sorted(ROOT.rglob("*.html")):
        if ".git" not in p.parts:
            yield p


def norm_path(url):
    """Path without locale and trailing slash, lower-case: used to spot real moves."""
    parts = urlsplit(url)
    path = LOCALE.sub("", parts.path).rstrip("/").lower()
    return parts.netloc.lower().replace("www.", ""), path


def check(url):
    last_err = None
    for attempt in range(3):
        for method in ("HEAD", "GET"):
            try:
                req = urllib.request.Request(url, method=method, headers={"User-Agent": UA, "Accept": "text/html,*/*"})
                with urllib.request.urlopen(req, timeout=25) as r:
                    final = r.geturl()
                    if norm_path(final) != norm_path(url):
                        return ("MOVED", final)
                    return ("OK", final)
            except urllib.error.HTTPError as e:
                if method == "HEAD" and e.code in (403, 405, 400, 404, 429, 501):
                    continue  # some servers refuse HEAD: retry with GET
                if e.code == 429:
                    last_err = "429 too many requests"
                    break
                return ("BROKEN", f"HTTP {e.code}")
            except Exception as e:  # timeouts, DNS, SSL…
                last_err = str(getattr(e, "reason", e))
                break
        time.sleep(2 * (attempt + 1))
    return ("BROKEN", last_err or "no answer")


def main():
    try:  # Windows consoles cannot always print emoji
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    md_out = sys.argv[sys.argv.index("--md") + 1] if "--md" in sys.argv else None
    external = {}       # url -> set of pages
    missing = []        # (page, link)

    for page in site_pages():
        parser = Links()
        parser.feed(page.read_text(encoding="utf-8"))
        rel_page = page.relative_to(ROOT).as_posix()
        for link in parser.found:
            if any(s in link for s in SKIP) or link.startswith("#") or link.startswith("data:"):
                continue
            if link.startswith(("http://", "https://")):
                external.setdefault(link.split("#")[0], set()).add(rel_page)
            else:
                target = (page.parent / link.split("#")[0].split("?")[0]).resolve()
                if link.split("#")[0] and not target.exists():
                    missing.append((rel_page, link))

    print(f"Checking {len(external)} external links…")
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = dict(zip(external, pool.map(check, external)))

    broken = [(u, r[1]) for u, r in results.items() if r[0] == "BROKEN"]
    moved = [(u, r[1]) for u, r in results.items() if r[0] == "MOVED"]
    ok = len(results) - len(broken) - len(moved)

    lines = ["# Link check report", "",
             f"Checked **{len(results)}** external links and the internal ones: "
             f"✅ {ok} OK · ❌ {len(broken)} broken · ↪️ {len(moved)} moved · 📄 {len(missing)} missing files", ""]
    if broken:
        lines += ["## ❌ Broken links", "Replace or remove these.", "", "| Link | Problem | Used on |", "|---|---|---|"]
        lines += [f"| {u} | {why} | {', '.join(sorted(external[u]))} |" for u, why in sorted(broken)]
        lines.append("")
    if moved:
        lines += ["## ↪️ Links that now go to a different page",
                  "They still load, but Microsoft sends readers somewhere else. Open each one and check it is still the right page, "
                  "then update the link (remove `/en-us/` from the new address).", "",
                  "| Link in the site | Now goes to | Used on |", "|---|---|---|"]
        lines += [f"| {u} | {final} | {', '.join(sorted(external[u]))} |" for u, final in sorted(moved)]
        lines.append("")
    if missing:
        lines += ["## 📄 Missing files inside the site", "", "| Page | Link |", "|---|---|"]
        lines += [f"| {p} | {l} |" for p, l in missing]
        lines.append("")
    if not (broken or moved or missing):
        lines.append("Everything works. 🎉")

    report = "\n".join(lines)
    print(report)
    if md_out:
        Path(md_out).write_text(report, encoding="utf-8")
    sys.exit(1 if (broken or moved or missing) else 0)


if __name__ == "__main__":
    main()
