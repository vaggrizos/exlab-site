var FEEDS_BASE = (document.currentScript && document.currentScript.getAttribute("src") || "assets/feeds.js").replace("feeds.js", "");
// exlab data widgets: Azure news + Azure / Microsoft 365 status (deferred, only on pages that show them)
// Data files are preloaded in <head>; the home page uses the small news-latest.json.

// Renders assets/news.json (refreshed daily by a GitHub Action) into any element with data-news.
//   <div data-news data-limit="6"></div>              -> latest 6 items
//   <div data-news data-filters="true"></div>          -> everything, with filter buttons
(function () {
  var STATUS = {
    GA:         { en: "Generally available", el: "Διαθέσιμο", cls: "s-ga" },
    Preview:    { en: "Preview",             el: "Preview",    cls: "s-preview" },
    Retirement: { en: "Retiring",            el: "Αποσύρεται", cls: "s-retire" },
    Coming:     { en: "In development",      el: "Σε ανάπτυξη", cls: "s-coming" }
  };
  var SOURCE_ICON = { update: "⚡", blog: "📰", m365: "🧩" };

  function esc(s) {
    return String(s || "").replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function fmtDate(iso, lang) {
    var d = new Date(iso);
    return d.toLocaleDateString(lang === "el" ? "el-GR" : "en-GB", { day: "numeric", month: "short", year: "numeric" });
  }
  function card(it, i) {
    var st = STATUS[it.status];
    var badge = st
      ? '<span class="nbadge ' + st.cls + '"><span lang="en">' + st.en + '</span><span lang="el">' + st.el + "</span></span>"
      : "";
    return (
      '<a class="card news-card reveal" style="--d:' + (i % 6) * 70 + 'ms" href="' + esc(it.link) + '" target="_blank" rel="noopener">' +
        '<div class="news-top"><span class="nsrc">' + (SOURCE_ICON[it.kind] || "•") + " " + esc(it.source) + "</span>" + badge + "</div>" +
        "<h3>" + esc(it.title) + "</h3>" +
        (it.summary ? "<p>" + esc(it.summary) + "</p>" : "") +
        '<div class="meta"><span lang="en">' + fmtDate(it.date, "en") + '</span><span lang="el">' + fmtDate(it.date, "el") + "</span> · " +
          '<span lang="en">Read on Microsoft ↗</span><span lang="el">Διάβασε στη Microsoft ↗</span></div>' +
      "</a>"
    );
  }

  function render(el, data) {
    var limit = parseInt(el.getAttribute("data-limit") || "0", 10);
    var withFilters = el.getAttribute("data-filters") === "true";
    var items = data.items || [];
    var current = "all";

    var bar = null;
    if (withFilters) {
      bar = document.createElement("div");
      bar.className = "filters";
      var opts = [
        ["all", "All", "Όλα"], ["update", "Azure Updates", "Azure Updates"],
        ["blog", "Azure Blog", "Azure Blog"], ["m365", "Microsoft 365", "Microsoft 365"],
        ["GA", "Generally available", "Διαθέσιμα"], ["Preview", "Preview", "Preview"], ["Retirement", "Retiring", "Αποσύρονται"]
      ];
      bar.innerHTML = opts.map(function (o) {
        return '<button data-f="' + o[0] + '" class="' + (o[0] === "all" ? "on" : "") + '"><span lang="en">' + o[1] + '</span><span lang="el">' + o[2] + "</span></button>";
      }).join("");
      el.parentNode.insertBefore(bar, el);
      bar.addEventListener("click", function (e) {
        var b = e.target.closest("button");
        if (!b) return;
        current = b.getAttribute("data-f");
        [].forEach.call(bar.children, function (x) { x.classList.toggle("on", x === b); });
        draw();
      });
    }

    function draw() {
      var list = items.filter(function (it) {
        return current === "all" || it.kind === current || it.status === current;
      });
      if (limit) list = list.slice(0, limit);
      el.innerHTML = list.length
        ? list.map(card).join("")
        : '<p class="muted"><span lang="en">Nothing here right now.</span><span lang="el">Δεν υπάρχει κάτι αυτή τη στιγμή.</span></p>';
      if (window.exlabReveal) window.exlabReveal(el);
    }
    draw();

    var stamp = document.querySelector("[data-news-updated]");
    if (stamp && data.updated) {
      stamp.innerHTML = '<span lang="en">Updated ' + fmtDate(data.updated, "en") + '</span><span lang="el">Ενημερώθηκε ' + fmtDate(data.updated, "el") + "</span>";
    }
  }

  document.addEventListener("DOMContentLoaded", function () {
    var els = document.querySelectorAll("[data-news]");
    if (!els.length) return;
    var base = FEEDS_BASE;
    fetch(FEEDS_BASE + (document.querySelector("[data-news-src]") ? document.querySelector("[data-news-src]").getAttribute("data-news-src") : "news.json"))
      .then(function (r) { return r.json(); })
      .then(function (data) { [].forEach.call(els, function (el) { render(el, data); }); })
      .catch(function () {
        [].forEach.call(els, function (el) {
          el.innerHTML = '<p class="muted"><span lang="en">News could not be loaded. Visit </span><span lang="el">Δεν φορτώθηκαν τα νέα. Δες το </span><a href="https://azure.microsoft.com/updates/" target="_blank" rel="noopener">Azure Updates ↗</a></p>';
        });
      });
  });
})();

// Azure & Microsoft 365 status board. Reads assets/status.json (checked every 15 minutes).
//   <div data-status="compact"></div>   -> two status tiles + last 3 outages (home page)
//   <div data-status="full"></div>      -> everything (news page)
(function () {
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function bi(en, el) { return '<span lang="en">' + en + '</span><span lang="el">' + el + "</span>"; }
  function fmt(iso, lang, withTime) {
    if (!iso) return "";
    var o = { day: "numeric", month: "short", year: "numeric" };
    if (withTime) { o.hour = "2-digit"; o.minute = "2-digit"; }
    return new Date(iso).toLocaleString(lang === "el" ? "el-GR" : "en-GB", o);
  }
  function dates(iso, t) { return bi(fmt(iso, "en", t), fmt(iso, "el", t)); }
  function ago(iso) {
    var h = (Date.now() - new Date(iso)) / 36e5;
    if (h < 1) return bi("less than an hour ago", "πριν από λιγότερο από μία ώρα");
    if (h < 48) return bi(Math.round(h) + " hours ago", "πριν από " + Math.round(h) + " ώρες");
    return bi(Math.round(h / 24) + " days ago", "πριν από " + Math.round(h / 24) + " ημέρες");
  }

  var LEVEL = {
    ok:    { cls: "lv-ok",    en: "All systems working",  el: "Όλα λειτουργούν",     icon: "✅" },
    issue: { cls: "lv-issue", en: "Problems right now",   el: "Προβλήματα τώρα",      icon: "⚠️" },
    major: { cls: "lv-major", en: "Major outage",         el: "Μεγάλη διακοπή",       icon: "🔴" }
  };

  function chips(regs, max) {
    if (!regs || !regs.length) return "";
    max = max || 6;
    var shown = regs.slice(0, max).map(function (r) {
      var eu = /europe|uk |uk$|france|germany|norway|sweden|switzerland|italy|poland|spain|austria|belgium|denmark|greece|finland|ireland|netherlands/i.test(r + " ");
      return '<span class="rchip' + (eu ? " eu" : "") + '">📍 ' + esc(r) + "</span>";
    }).join("");
    if (regs.length > max) shown += '<span class="rchip more">+' + (regs.length - max) + "</span>";
    return '<div class="rchips">' + shown + "</div>";
  }
  function euBadge(x) { return x.europe ? '<span class="eu-badge">🌍 ' + bi("Europe affected", "Επηρεάζεται η Ευρώπη") + "</span>" : ""; }

  function tile(name, icon, levelKey, message, link, extra) {
    var L = LEVEL[levelKey] || LEVEL.ok;
    return (
      '<div class="card status-tile reveal ' + L.cls + '">' +
        '<div class="st-head"><span class="st-name">' + icon + " " + name + '</span><span class="st-dot"></span></div>' +
        '<div class="st-level">' + L.icon + " " + bi(L.en, L.el) + "</div>" +
        (message ? '<p class="st-msg">' + message + "</p>" : "") +
        (extra || "") +
        '<a class="st-link" href="' + link + '" target="_blank" rel="noopener">' + bi("Official status page ↗", "Επίσημη σελίδα κατάστασης ↗") + "</a>" +
      "</div>"
    );
  }

  function incidentCard(x, kind) {
    var stateCls = /mitigated|resolved/i.test(x.state || "") ? "s-ga" : x.state === "PIR" ? "s-coming" : "s-retire";
    var state = x.state ? '<span class="nbadge ' + stateCls + '">' + esc(x.state === "PIR" ? "Post-incident review" : x.state) + "</span>" : "";
    return (
      '<a class="card incident reveal' + (kind === "active" ? " active" : "") + '" href="' + esc(x.link) + '" target="_blank" rel="noopener">' +
        '<div class="news-top"><span class="nsrc">' + (kind === "active" ? "🔴 " + bi("Happening now", "Συμβαίνει τώρα") : "🕑 " + dates(x.date)) + "</span>" + state + "</div>" +
        "<h3>" + esc(x.title) + "</h3>" +
        euBadge(x) + chips(x.regions) +
        (x.summary ? "<p>" + esc(x.summary) + "</p>" : "") +
        (x.trackingId ? '<div class="meta">Tracking ID: ' + esc(x.trackingId) + "</div>" : "") +
      "</a>"
    );
  }

  function svcDot(status) {
    var s = (status || "").toLowerCase();
    var cls = /operational|available|serviceoperational/.test(s) ? "ok" : /restored|recovery|resolved/.test(s) ? "warn" : "bad";
    return '<span class="svc-dot ' + cls + '"></span>';
  }
  function prettyStatus(s) { return esc((s || "").replace(/([a-z])([A-Z])/g, "$1 $2").replace(/^service /i, "")); }

  function render(el, d) {
    var full = el.getAttribute("data-status") === "full";
    var az = d.azure || {}, m = d.m365 || {};
    var html = "";

    // --- Tiles
    var azMsg = az.active && az.active.length
      ? bi(az.active.length + " active incident(s).", az.active.length + " ενεργά περιστατικά.")
      : bi("No Azure issues detected right now.", "Δεν υπάρχουν προβλήματα στο Azure αυτή τη στιγμή.");
    var euNow = (az.active || []).some(function (x) { return x.europe; });
    var azExtra = '<div class="eu-line">🌍 ' + (euNow ? bi("Europe: <b>affected</b>", "Ευρώπη: <b>επηρεάζεται</b>") : bi("Europe: no active issues", "Ευρώπη: κανένα ενεργό πρόβλημα")) + "</div>";

    var mMsg;
    if (m.major && m.major.active) mMsg = "<b>" + esc(m.major.title) + "</b> " + esc(m.major.message);
    else if (m.level === "issue") mMsg = bi("Some services have problems. See below.", "Κάποιες υπηρεσίες έχουν προβλήματα. Δες παρακάτω.");
    else mMsg = bi("No major Microsoft 365 incidents reported.", "Δεν έχουν αναφερθεί μεγάλα προβλήματα στο Microsoft 365.");

    html += '<div class="status-tiles">' +
      tile("Azure", "☁️", az.level, azMsg, (d.links || {}).azure || "https://azure.status.microsoft/", azExtra) +
      tile("Microsoft 365", "🧩", m.level, mMsg, (d.links || {}).m365 || "https://status.cloud.microsoft/") +
    "</div>";

    // --- Active Azure incidents
    if (az.active && az.active.length) {
      html += '<h3 class="mini-h">' + bi("🔴 Happening right now", "🔴 Συμβαίνει αυτή τη στιγμή") + "</h3>" +
        '<div class="news-grid">' + az.active.map(function (x) { return incidentCard(x, "active"); }).join("") + "</div>";
    }

    // --- Microsoft 365 business services (only if the tenant connection is on)
    var t = m.tenant;
    if (full && t) {
      html += '<h3 class="mini-h">' + bi("Microsoft 365 services (Teams, Exchange, SharePoint…)", "Υπηρεσίες Microsoft 365 (Teams, Exchange, SharePoint…)") + "</h3>" +
        '<div class="svc-grid">' + t.services.map(function (s) {
          return '<div class="svc reveal">' + svcDot(s.status) + "<b>" + esc(s.service) + "</b><span>" + prettyStatus(s.status) + "</span></div>";
        }).join("") + "</div>";
      if (t.issues && t.issues.length) {
        html += '<div class="news-grid" style="margin-top:16px">' + t.issues.map(function (i) {
          return '<div class="card incident reveal' + (i.resolved ? "" : " active") + '">' +
            '<div class="news-top"><span class="nsrc">' + (i.resolved ? "✅ " + bi("Resolved", "Επιλύθηκε") : "🔴 " + bi("Ongoing", "Σε εξέλιξη")) + " · " + esc(i.service) + "</span>" +
            '<span class="nbadge s-coming">' + esc(i.id) + "</span></div>" +
            "<h3>" + esc(i.title) + "</h3>" + euBadge(i) +
            (i.impact ? "<p>" + esc(i.impact) + "</p>" : "") +
            '<div class="meta">' + dates(i.start, true) + "</div></div>";
        }).join("") + "</div>";
      }
    }

    // --- Consumer services
    if (full && m.consumer && m.consumer.length) {
      html += '<h3 class="mini-h">' + bi("Consumer services (Outlook.com, OneDrive, Teams Free…)", "Υπηρεσίες για καταναλωτές (Outlook.com, OneDrive, Teams Free…)") + "</h3>" +
        '<div class="svc-grid">' + m.consumer.map(function (s) {
          return '<div class="svc reveal">' + svcDot(s.status) + "<b>" + esc(s.service) + "</b><span>" + prettyStatus(s.status) + "</span></div>";
        }).join("") + "</div>";
    }

    // --- Recent Azure outages
    var hist = az.history || [];
    if (hist.length) {
      var list = full ? hist : hist.slice(0, 3);
      html += '<h3 class="mini-h">' + bi("Recent Azure outages", "Πρόσφατες διακοπές του Azure") + "</h3>" +
        '<div class="news-grid">' + list.map(function (x) { return incidentCard(x, "history"); }).join("") + "</div>";
    }

    html += '<p class="status-note">⏱️ ' + bi(
      "Checked automatically every 15 minutes" + (d.changed ? " · last change " : ""),
      "Έλεγχος αυτόματα κάθε 15 λεπτά" + (d.changed ? " · τελευταία αλλαγή " : "")) +
      (d.changed ? ago(d.changed) : "") + ". " +
      bi("For up-to-the-minute info use the official pages: ", "Για ενημέρωση κάθε λεπτό δες τις επίσημες σελίδες: ") +
      '<a href="https://azure.status.microsoft/" target="_blank" rel="noopener">Azure status</a> · ' +
      '<a href="https://status.cloud.microsoft/" target="_blank" rel="noopener">Microsoft 365 status</a> · ' +
      '<a href="https://x.com/MSFT365Status" target="_blank" rel="noopener">@MSFT365Status</a></p>';

    el.innerHTML = html;
    if (window.exlabReveal) window.exlabReveal(el);

    // little banner in the header if something is wrong right now
    if ((az.level && az.level !== "ok") || (m.level && m.level !== "ok")) {
      var nav = document.querySelector("header.site nav");
      if (nav && !document.querySelector(".hdr-alert")) {
        var a = document.createElement("a");
        a.className = "hdr-alert";
        a.href = (location.pathname.indexOf("news.html") > -1 ? "" : "news.html") + "#status";
        a.innerHTML = "⚠️ " + bi("Outage", "Διακοπή");
        nav.insertBefore(a, nav.firstChild);
      }
    }
  }

  document.addEventListener("DOMContentLoaded", function () {
    var els = document.querySelectorAll("[data-status]");
    if (!els.length) return;
    var base = FEEDS_BASE;
    fetch(FEEDS_BASE + "status.json")
      .then(function (r) { return r.json(); })
      .then(function (d) { [].forEach.call(els, function (el) { render(el, d); }); })
      .catch(function () {
        [].forEach.call(els, function (el) {
          el.innerHTML = '<p class="muted">' + bi("Status could not be loaded. Check ", "Δεν φορτώθηκε η κατάσταση. Δες ") +
            '<a href="https://azure.status.microsoft/" target="_blank" rel="noopener">Azure status ↗</a> · <a href="https://status.cloud.microsoft/" target="_blank" rel="noopener">Microsoft 365 status ↗</a></p>';
        });
      });
  });
})();
