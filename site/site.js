/* housewise.dev: stars, nav colour, scroll reveal, count-up numbers and the hero demo. No libraries. */
(function () {
  "use strict";
  var calm = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // Stars in the hero sky
  var sky = document.querySelector(".sky");
  if (sky && !calm) {
    for (var s = 0; s < 70; s++) {
      var i = document.createElement("i"), size = Math.random() < 0.15 ? 3 : 2;
      i.style.left = (Math.random() * 100) + "%"; i.style.top = (Math.random() * 100) + "%";
      i.style.width = i.style.height = size + "px"; i.style.animationDelay = (Math.random() * 4) + "s";
      i.style.animationDuration = (3 + Math.random() * 4) + "s";
      sky.appendChild(i);
    }
  }

  // Nav turns light once the hero is passed
  var nav = document.getElementById("top"), hero = document.querySelector(".hero");
  function navColour() { nav.classList.toggle("light", window.scrollY > hero.offsetHeight - 70); }
  window.addEventListener("scroll", navColour, { passive: true }); navColour();

  // Menu (☰): open/close, close on a link, outside click or Escape
  var toggle = document.querySelector(".nav-toggle"), panel = document.getElementById("menuPanel");
  if (toggle && panel) {
    var setOpen = function (open) {
      panel.hidden = !open; toggle.setAttribute("aria-expanded", open ? "true" : "false");
      toggle.setAttribute("aria-label", open ? "Close menu" : "Menu");
    };
    toggle.addEventListener("click", function (e) { e.stopPropagation(); setOpen(panel.hidden); });
    panel.addEventListener("click", function (e) { if (e.target.closest("a")) setOpen(false); });
    document.addEventListener("click", function (e) { if (!panel.hidden && !panel.contains(e.target)) setOpen(false); });
    document.addEventListener("keydown", function (e) { if (e.key === "Escape" && !panel.hidden) { setOpen(false); toggle.focus(); } });
  }

  // Count-up numbers
  function countUp(el) {
    var to = +el.getAttribute("data-to"); if (!to || calm) return;
    var t0 = null, dur = 1600;
    function frame(t) {
      if (!t0) t0 = t;
      var p = Math.min(1, (t - t0) / dur), e = 1 - Math.pow(1 - p, 3);
      el.textContent = Math.round(to * e).toLocaleString("en-US");
      if (p < 1) requestAnimationFrame(frame);
    }
    el.textContent = "0"; requestAnimationFrame(frame);
  }

  // Scroll reveal
  var items = document.querySelectorAll(".reveal");
  if ("IntersectionObserver" in window && !calm) {
    var io = new IntersectionObserver(function (es) {
      es.forEach(function (e) {
        if (!e.isIntersecting) return;
        e.target.classList.add("in");
        e.target.querySelectorAll(".count").forEach(countUp);
        if (e.target.classList.contains("count")) countUp(e.target);
        io.unobserve(e.target);
      });
    }, { threshold: 0.2 });
    items.forEach(function (el) { io.observe(el); });
  } else {
    items.forEach(function (el) { el.classList.add("in"); });
  }

  // Hero demo: a sentence becomes JSON, code checks it, the device reacts
  var ICON = {
    bulb: '<svg viewBox="0 0 24 24" fill="none" stroke="#c98d1c" stroke-width="2" stroke-linecap="round"><path d="M9 18h6M10 21h4M12 3a6 6 0 0 0-3.5 10.9c.6.5 1 1.2 1 2.1h5c0-.9.4-1.6 1-2.1A6 6 0 0 0 12 3z" fill="#ffd76a"/></svg>',
    drop: '<svg viewBox="0 0 24 24" fill="#8fd3ff" stroke="#2a86c9" stroke-width="2" stroke-linejoin="round"><path d="M12 3s6 6.5 6 11a6 6 0 0 1-12 0c0-4.5 6-11 6-11z"/></svg>',
    lock: '<svg viewBox="0 0 24 24" fill="none" stroke="#b9661c" stroke-width="2" stroke-linecap="round"><rect x="5" y="11" width="14" height="9" rx="2" fill="#ffe2c4"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/></svg>'
  };
  var SCENES = [
    { say: "Turn on the porch light.", code: '{"device": "porch_light", "action": "on"}',
      checks: [["Device found: porch_light"], ["Action “on” is allowed"]], icon: "bulb", name: "Porch light", state: "On", cls: "on" },
    { say: "Water the garden for 10 minutes.", code: '{"device": "garden_valve", "action": "open", "minutes": 10}',
      checks: [["Device found: garden_valve"], ["10 minutes is within its limit"]], icon: "drop", name: "Garden water", state: "On for 10 minutes", cls: "on" },
    { say: "Unlock the front door.", code: '{"device": "front_door", "action": "unlock"}',
      checks: [["Device found: front_door"], ["Risky action: it waits for your yes", "ask"]], icon: "lock", name: "Front door", state: "Still locked, waiting for your OK", cls: "wait" }
  ];
  var $ = function (id) { return document.getElementById(id); };
  var say = $("say"), code = $("code"), checks = $("checks"), result = $("result"), dots = $("dots").children;
  if (!say) return;

  function wait(ms) {
    return new Promise(function (ok) {
      setTimeout(function again() { if (document.hidden) setTimeout(again, 400); else ok(); }, ms);
    });
  }
  function type(el, text, ms) {
    var n = 0;
    return new Promise(function (ok) {
      (function tick() {
        if (document.hidden) return setTimeout(tick, 400);
        el.textContent = text.slice(0, ++n);
        if (n < text.length) setTimeout(tick, ms); else ok();
      })();
    });
  }
  function show(sc, k, instant) {
    for (var d = 0; d < dots.length; d++) dots[d].classList.toggle("on", d === k);
    $("ricon").innerHTML = ICON[sc.icon]; $("rname").textContent = sc.name;
    if (instant) {
      say.textContent = sc.say; code.textContent = sc.code;
      checks.innerHTML = sc.checks.map(function (c) { return '<li class="in ' + (c[1] || "") + '">' + c[0] + "</li>"; }).join("");
      $("rstate").textContent = sc.state; result.className = "result " + sc.cls;
    }
  }
  function reset(sc) {
    say.textContent = ""; code.textContent = ""; checks.innerHTML = "";
    result.className = "result"; $("rstate").textContent = sc.cls === "wait" ? "Locked" : "Off";
  }

  if (calm) { show(SCENES[0], 0, true); return; }

  (async function loop() {
    for (var k = 0; ; k = (k + 1) % SCENES.length) {
      var sc = SCENES[k];
      reset(sc); show(sc, k, false);
      await wait(500);
      await type(say, sc.say, 48);
      await wait(450);
      await type(code, sc.code, 20);
      for (var c = 0; c < sc.checks.length; c++) {
        await wait(550);
        var li = document.createElement("li");
        li.textContent = sc.checks[c][0]; if (sc.checks[c][1]) li.className = sc.checks[c][1];
        checks.appendChild(li); li.offsetWidth; li.classList.add("in");
      }
      await wait(600);
      result.className = "result " + sc.cls; $("rstate").textContent = sc.state;
      await wait(2800);
    }
  })();
})();

/* Test list (#join): posts to /api/waitlist (functions/api/waitlist.js); nothing is stored in the browser. */
(function () {
  var f = document.getElementById("joinForm"); if (!f) return;
  var msg = document.getElementById("joinMsg"), btn = f.querySelector("button");
  var say = function (t, ok) { msg.textContent = t; msg.className = "msg " + (ok ? "ok" : "err"); };
  f.addEventListener("submit", function (e) {
    e.preventDefault();
    var email = f.email.value.trim();
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(email)) { say("Please check your email address.", false); f.email.focus(); return; }
    if (!f.consent.checked) { say("Please tick the box, so we may email you about the test.", false); return; }
    btn.disabled = true; say("Saving…", true);
    fetch("/api/waitlist", { method: "POST", headers: { "content-type": "application/json" },
      body: JSON.stringify({ email: email, idea: f.idea.value, website: f.website.value, consent: true,
        lang: (document.documentElement.lang || "en").slice(0, 2) }) })
      .then(function (r) { return r.json().catch(function () { return { ok: false }; }); })
      .then(function (d) {
        if (d.ok) { f.reset(); say("Thank you! You are on the list. We write when the test starts.", true); }
        else if (d.error === "email") say("Please check your email address.", false);
        else say("That did not work. Please try again in a minute, or email contact@housewise.dev.", false);
      })
      .catch(function () { say("No connection. Please try again in a minute.", false); })
      .then(function () { btn.disabled = false; });
  });
})();
