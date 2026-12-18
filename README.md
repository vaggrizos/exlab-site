# exlab.gr

A bilingual (EN / EL) site for Azure and Microsoft 365. Plain HTML and CSS: no build step, free to host.

## Files

| File | What it is |
|---|---|
| `index.html` | Home: bio, focus areas, blog list, talks, contact |
| `blog/what-is-azure.html` | First beginner guide, and the **template** for every new guide |
| `news.html` | Full Azure news page with filters |
| `assets/news.json` | Saved news headlines (refreshed daily) |
| `scripts/fetch_news.py` | Downloads the latest news from Microsoft's RSS feeds |
| `.github/workflows/news.yml` | Runs the news script every morning |
| `scripts/fetch_status.py` | Checks Azure & Microsoft 365 for outages |
| `.github/workflows/status.yml` | Runs the status check every 15 minutes |
| `assets/status.json` | Saved Azure / Microsoft 365 status |
| `assets/news-latest.json` | The 6 newest items, a small file for the home page |
| `assets/site.js` | Core script on every page: language switch, animations, speed tricks |
| `assets/feeds.js` | Shows the news and the status board |
| `staticwebapp.config.json` | Caching rules when hosted on Azure Static Web Apps |
| `data/linkedin/Positions.csv` | Your jobs, from LinkedIn's data export |
| `scripts/update_profile.py` | Rebuilds the career path and "years in IT" from that file |
| `.github/workflows/profile.yml` | Runs it when you upload a new Positions.csv, and monthly |
| `scripts/update_certs.py` | Updates the certifications list from your Microsoft Learn transcript |
| `.github/workflows/certs.yml` | Runs it every Monday (or by hand after an exam) |
| `scripts/check_links.py` | Finds broken links and links that quietly moved |
| `.github/workflows/links.yml` | Runs the link check monthly and opens a GitHub issue if needed |
| `assets/style.css` | All styling |
| `CNAME` | Tells GitHub Pages the domain is `exlab.gr` (not used on Azure) |
| `.well-known/security.txt`, `SECURITY.md` | How to report a security problem privately |
| `.github/dependabot.yml` | Weekly update PRs for the GitHub Actions used by the workflows |

## Personalise first

Search for these placeholders and replace them:
- Replace `assets/me.jpg` with a larger photo (400×400 or bigger) for a sharper avatar.
- `hello@exlab.gr` (set up this mailbox, or use your own address)
- The numbers in the **stats** block. Update them as you publish.

## Publishing a new post

1. Copy `blog/what-is-azure.html` to `blog/my-new-post.html`.
2. Change `<title>`, the meta description, the headings, the date and the content.
3. Add a card for it at the top of the `#blog` section in `index.html`.

## Writing guides (beginner style)

Every guide follows the same recipe, so a 10-year-old could follow it:
- One idea per section, with a real-life comparison in a 🧒 `eli10` box (toy box, piggy bank, taxi meter…).
- A picture for every idea: inline SVG drawings like the ones in the first guide, or screenshots saved to `assets/img/`.
- Numbered `steps`, with exactly one click or action per step.
- A short glossary and a mini quiz at the end.
- Avoid jargon. If a technical word is needed, explain it the first time you use it.
- End with a **📚 Sources & further reading** box (copy it from the first guide):
  - Base the guide on Microsoft's official docs plus your own experience, **in your own words**. Don't copy whole sections from Microsoft Learn.
  - Write Microsoft Learn links **without** `/en-us/`, e.g. `https://learn.microsoft.com/azure/...`. They are more stable, and Greek readers get Greek docs when they exist.
  - Prefer `aka.ms/...` short links when Microsoft offers them.
  - Update the "Links last checked" date whenever you review the guide.

## Link check

`scripts/check_links.py` tests every link on the site:
- **Broken:** the page is gone (404) or doesn't answer.
- **Moved:** the page still loads, but Microsoft redirects it to a *different* page (a real example: an old "What is Azure" link now lands on "What is Azure Resource Manager?").
- **Missing file:** a link to a page or image inside the site that doesn't exist.

`.github/workflows/links.yml` runs it on the 1st of every month and opens a **GitHub issue** with a table of what to fix. Run it yourself with `py scripts/check_links.py`.

## Azure News

- `scripts/fetch_news.py` reads Azure Updates, the Azure Blog and the Microsoft 365 Blog, and saves `assets/news.json`.
- On GitHub, `.github/workflows/news.yml` runs it every day at 08:00 Greek time and commits the new file. Run it by hand from the **Actions** tab with **Run workflow**.
- To refresh it on your PC, run `py scripts/fetch_news.py`.
- To add more feeds (e.g. the Microsoft Security blog), add a line to `FEEDS` in the script.

## Outages & service status

The status board (home page and `news.html#status`) shows:
- **Azure right now:** active incidents from the Azure Status feed, with region tags and a "Europe affected" badge.
- **Recent Azure outages:** from Azure's status history page, with Microsoft's own summary and tracking ID.
- **Microsoft 365:** major incidents from status.cloud.microsoft, plus consumer services (Outlook.com, OneDrive, Teams Free…).
- A red **⚠️ Outage** alert appears in the menu automatically whenever something is down.

`status.yml` checks every 15 minutes (GitHub sometimes starts scheduled runs a few minutes late) and only commits when something changed.

### Optional: Teams, Exchange, SharePoint status (Microsoft 365 business services)

Microsoft only shows these to tenant admins, so the site needs read-only access to a tenant:
1. Use your **own lab / developer tenant**, not your employer's. Whatever the tenant reports is published on your site.
2. In Entra ID → **App registrations** → **New registration**, name it `exlab-status`.
3. **API permissions** → Microsoft Graph → **Application** → `ServiceHealth.Read.All` → **Grant admin consent**.
4. **Certificates & secrets** → new client secret.
5. In the GitHub repo → **Settings → Secrets and variables → Actions**, add `M365_TENANT_ID`, `M365_CLIENT_ID` and `M365_CLIENT_SECRET`.

The next run then adds service tiles and incidents (e.g. "Users in Europe can't join Teams meetings") to the news page. Without these secrets, that part simply stays hidden.

## Certifications: automatic from Microsoft Learn

`scripts/update_certs.py` reads your **Microsoft Learn transcript** (shared via a link) and rebuilds the certifications list and the certifications count. Learn shows a new certification the day you pass, and knows the real expiry dates (hover a certification on the site to see "Valid until").

- `certs.yml` runs every Monday. After passing an exam, run **Actions → Update certifications from Microsoft Learn → Run workflow** to show it at once.
- It needs the repository secret `LEARN_SHARE_ID`: the last part of your transcript share link (Learn → Profile → Transcript → Share link). It's a secret so the link isn't published in this public repo, because the transcript also contains your e-mail address.
- If you stop sharing the transcript, the workflow fails and the site keeps the last list.
- Locally: `$env:LEARN_SHARE_ID = "<id>"; py scripts/update_certs.py`

## Updating your career from LinkedIn

LinkedIn doesn't let websites read your jobs, and copying profile pages automatically breaks its rules. So the site uses LinkedIn's official data export:

1. LinkedIn → **Settings → Data privacy → Get a copy of your data**. Choose the smaller option with **Positions** and click **Request archive**.
2. LinkedIn emails you a link (usually within minutes). Download the ZIP.
3. Then either:
   - on your PC: `py scripts/update_profile.py "C:\Users\you\Downloads\Basic_LinkedInDataExport_....zip"`, or
   - on GitHub: open `data/linkedin/`, choose **Add file → Upload files**, and upload **only** `Positions.csv`. The workflow rebuilds the page automatically.

⚠️ **Never upload the whole ZIP.** It can contain your messages and contacts. `.gitignore` blocks ZIP files as a safety net.

Don't edit the career path or certifications in `index.html` by hand: anything between the `<!-- linkedin:... -->` and `<!-- learn:... -->` markers is overwritten. On the 1st of every month the workflow also refreshes "years in IT" and the job durations.

## Speed rules (keep the site fast)

- Only **2 scripts**: `site.js` (every page) and `feeds.js` (pages with news or status). Don't add new script files; add the code to one of these.
- The data files are **preloaded** in `<head>`, so they download at the same time as the page.
- Looping animations use only `transform` and `opacity` (cheap for the GPU) and **pause when off screen**. Avoid animating `box-shadow`, `background-position`, `width` or `filter`.
- Give every image a `width` and `height`. Save photos as JPG at most 2× their display size.
- The favicon is built into each page, so there's no extra request.

## Hosting: Azure Static Web Apps (Free plan)

The domain stays at Cloudflare; only DNS records point to Azure.

1. **GitHub:** create a repo (e.g. `exlab-site`) and push everything in this folder to the `main` branch.
2. **Azure portal → Create → Static Web App:**
   - Plan: **Free**. Region: West Europe.
   - Deployment source: **Other** (not GitHub). This repo already has its own deploy workflow,
     so Azure must not add a second one.
3. **Deployment token:** open the new Static Web App → **Overview → Manage deployment token** → copy it.
   In GitHub: **Settings → Secrets and variables → Actions → New repository secret**,
   name `AZURE_STATIC_WEB_APPS_API_TOKEN`, paste the token.
4. **First deploy:** GitHub → **Actions → Deploy to Azure Static Web Apps → Run workflow**.
   Check the site on its `*.azurestaticapps.net` address (shown on the Overview page).
5. **Custom domain** (Azure: Static Web App → **Custom domains → Add**; DNS is at Cloudflare):
   - Cloudflare → `exlab.gr` → **DNS → Records**. Delete any old `A`/`AAAA`/`CNAME` records for `@` and `www` first.
   - `www.exlab.gr`: add `CNAME`, name `www`, target = your `*.azurestaticapps.net` address,
     proxy status **DNS only** (grey cloud). Then validate it in Azure.
   - `exlab.gr` (apex): in Azure choose **TXT** validation and add the `TXT` record exactly as the
     portal shows it. When Azure says *Validated*, add `CNAME`, name `@`, target = your
     `*.azurestaticapps.net` address, **DNS only**. (Cloudflare "flattens" a CNAME on the apex, so this works.)
   - Keep both records **DNS only**: with the orange cloud, Azure can't validate the domain or issue
     its certificate. HTTPS from Azure is free and automatic. DNS usually updates within minutes.
   - Optional, free: **Cloudflare Email Routing** can forward `hello@exlab.gr` to your personal mailbox.
6. **Turn on the automations:** GitHub → **Actions** → enable workflows if asked.

How deploys work:
- `deploy.yml` publishes on every push to `main` (except README/scripts/data-only changes).
- `news.yml`, `status.yml` and `profile.yml` call `deploy.yml` themselves, but only when they
  committed new data. (Commits made by GitHub's own token never start a push-triggered run.)
- `deploy.yml` uploads only the website files; `scripts/`, `data/` and `README.md` stay in GitHub and never reach Azure.
- The `CNAME` file is only for GitHub Pages; Azure ignores it.

Then write a blog post about how you did it. That's your second piece of content.

## MVP routine

- Post on the blog every 2 weeks, cross-post to LinkedIn, and keep code samples on GitHub.
- Answer questions on Microsoft Q&A and Stack Overflow weekly.
- Give at least one talk per quarter (local user groups, online meetups) and add it to the timeline.
- Log every contribution with its date, link and reach (views, attendees). You'll need this list for the nomination.
- Get to know existing Greek MVPs. Nominations usually come through an MVP or a Microsoft employee.
