// exlab core script (loaded in <head> on every page, ~3 KB)
//  1. EN / EL language switch (runs before the page paints, so no flash of the wrong language)
//  2. Motion: scroll reveals, count-up stats, 3D tilt, header shadow
//  3. Speed: animations pause while their section is off screen
// Everything animated is skipped for visitors who ask their OS for reduced motion.
(function () {
  var root = document.documentElement;

  // ---------- 1. Language
  function load() { try { return localStorage.getItem("exlab-lang"); } catch (e) { return null; } }
  function save(v) { try { localStorage.setItem("exlab-lang", v); } catch (e) {} }
  var browserGreek = (navigator.language || "").toLowerCase().indexOf("el") === 0;
  root.lang = load() || (browserGreek ? "el" : "en");
  window.toggleLang = function () {
    var next = root.lang === "en" ? "el" : "en";
    root.lang = next;
    save(next);
  };

  // ---------- 2. Motion
  var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var hasIO = "IntersectionObserver" in window;
  if (!reduce) root.classList.add("motion");

  var io = hasIO && !reduce
    ? new IntersectionObserver(function (entries) {
        entries.forEach(function (e) {
          if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); }
        });
      }, { threshold: 0.12 })
    : null;

  window.exlabReveal = function (scope) {
    var els = (scope || document).querySelectorAll(".reveal:not(.in)");
    [].forEach.call(els, function (el) { io ? io.observe(el) : el.classList.add("in"); });
    bindTilt(scope || document);
  };

  function countUp(el) {
    var end = parseFloat(el.getAttribute("data-count"));
    var suffix = el.getAttribute("data-suffix") || "";
    var t0 = null, dur = 1400;
    function step(t) {
      if (!t0) t0 = t;
      var p = Math.min((t - t0) / dur, 1);
      el.textContent = Math.round(end * (1 - Math.pow(1 - p, 3))) + suffix;
      if (p < 1) requestAnimationFrame(step);
    }
    requestAnimationFrame(step);
  }

  // 3D tilt: at most one update per screen frame (requestAnimationFrame)
  var canTilt = !reduce && window.matchMedia && window.matchMedia("(hover: hover) and (pointer: fine)").matches;
  function bindTilt(scope) {
    if (!canTilt) return;
    [].forEach.call(scope.querySelectorAll(".card:not([data-tilt]), .profile:not([data-tilt])"), function (el) {
      el.setAttribute("data-tilt", "");
      var pending = false, ev = null, rect = null;
      function apply() {
        pending = false;
        if (!ev) return;
        var x = (ev.clientX - rect.left) / rect.width - 0.5;
        var y = (ev.clientY - rect.top) / rect.height - 0.5;
        var s = el.style;
        s.setProperty("--rx", (-y * 6).toFixed(2) + "deg");
        s.setProperty("--ry", (x * 8).toFixed(2) + "deg");
        s.setProperty("--mx", ((x + 0.5) * 100).toFixed(1) + "%");
        s.setProperty("--my", ((y + 0.5) * 100).toFixed(1) + "%");
      }
      el.addEventListener("mouseenter", function () { rect = el.getBoundingClientRect(); });
      el.addEventListener("mousemove", function (e) {
        ev = e;
        if (!rect) rect = el.getBoundingClientRect();
        if (!pending) { pending = true; requestAnimationFrame(apply); }
      }, { passive: true });
      el.addEventListener("mouseleave", function () {
        ev = null; rect = null;
        el.style.setProperty("--rx", "0deg");
        el.style.setProperty("--ry", "0deg");
      });
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    // Language button and mini quizzes (no inline scripts, so the site can use a strict Content-Security-Policy)
    [].forEach.call(document.querySelectorAll(".lang-btn"), function (b) { b.addEventListener("click", window.toggleLang); });
    [].forEach.call(document.querySelectorAll(".quiz"), function (q) {
      var ans = q.querySelector(".answer"), ok = q.querySelector("template.quiz-ok"), no = q.querySelector("template.quiz-no");
      q.addEventListener("click", function (e) {
        var b = e.target.closest("button");
        if (!b || !ans) return;
        var right = b.getAttribute("data-a") === q.getAttribute("data-correct");
        [].forEach.call(q.querySelectorAll("button"), function (x) { x.classList.remove("right", "wrong"); });
        b.classList.add(right ? "right" : "wrong");
        var tpl = right ? ok : no;
        ans.textContent = "";
        if (tpl) ans.appendChild(tpl.content.cloneNode(true));
      });
    });

    var y = document.getElementById("year");
    if (y) y.textContent = new Date().getFullYear();

    window.exlabReveal(document);

    var counters = document.querySelectorAll("[data-count]");
    if (!io) {
      [].forEach.call(counters, function (el) { el.textContent = el.getAttribute("data-count") + (el.getAttribute("data-suffix") || ""); });
    } else {
      var cio = new IntersectionObserver(function (entries) {
        entries.forEach(function (e) { if (e.isIntersecting) { countUp(e.target); cio.unobserve(e.target); } });
      }, { threshold: 0.6 });
      [].forEach.call(counters, function (el) { cio.observe(el); });
    }

    // Header shadow: only touch the DOM when the state actually changes
    var header = document.querySelector("header.site");
    if (header) {
      var scrolled = null;
      var onScroll = function () {
        var s = window.scrollY > 10;
        if (s !== scrolled) { scrolled = s; header.classList.toggle("scrolled", s); }
      };
      window.addEventListener("scroll", onScroll, { passive: true });
      onScroll();
    }

    // ---------- 3. Pause looping animations in sections that are off screen
    if (hasIO && !reduce) {
      var pio = new IntersectionObserver(function (entries) {
        entries.forEach(function (e) { e.target.classList.toggle("paused", !e.isIntersecting); });
      }, { rootMargin: "100px 0px" });
      [].forEach.call(document.querySelectorAll("section, article.post, .figure"), function (s) { pio.observe(s); });
    }
  });
})();
