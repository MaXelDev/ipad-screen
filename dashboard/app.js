/* ES5 strict (Safari 9). Chaque clé reçue du PC n'actualise que sa carte. */
(function () {
  "use strict";
  var DAYS = ["dimanche", "lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi"];
  var MONTHS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
    "septembre", "octobre", "novembre", "décembre"];
  var ICON = {
    music: '<path d="M9 18V6l10-2v12"/><circle cx="6.5" cy="18" r="2.5"/><circle cx="16.5" cy="16" r="2.5"/>',
    moon: '<path d="M20 14.5A8.5 8.5 0 0 1 9.5 4 8.5 8.5 0 1 0 20 14.5z"/>',
    code: '<path d="M8 7l-5 5 5 5M16 7l5 5-5 5M13.5 5l-3 14"/>',
    briefcase: '<path d="M3 8h18v11H3zM9 8V5h6v3M3 13h18"/>',
    lock: '<rect x="5" y="11" width="14" height="9" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>',
    terminal: '<path d="M3 5h18v14H3zM7 9.5l3 2.5-3 2.5M12.5 15H17"/>',
    folder: '<path d="M3 6h6l2 2h10v11H3z"/>',
    globe: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c5 5 5 13 0 18M12 3c-5 5-5 13 0 18"/>',
    play: '<path d="M7 4.5v15l12-7.5z"/>',
    screen: '<path d="M3 5h18v11H3zM8 20h8M12 16v4"/>'
  };
  var spr = null, cubeTimer = 0, cubeStep = 0, mood = "";
  var zen = false, away = null, snooze = 0, shown = -1, born = new Date(), lastData = 0, track = null, trackAt = 0, net = [], pending = {};

  function $(id) { return document.getElementById(id); }
  function pad(n) { return n < 10 ? "0" + n : "" + n; }
  function esc(s) { return String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;"); }
  function txt(id, v) { $(id).textContent = v; }
  function wid(id, p) { $(id).style.width = Math.max(0, Math.min(100, p)) + "%"; }
  function ring(id, p) { $(id).setAttribute("stroke-dasharray", (138.2 * Math.max(0, Math.min(100, p)) / 100).toFixed(1) + " 200"); }
  var VOID = {   // icône des cartes vides
    "tcl-list": '<rect x="6" y="4" width="12" height="13" rx="2.5"/><path d="M6 11h12M9.5 14h.01M14.5 14h.01M9 17l-2 3M15 17l2 3M10 4l2-2 2 2"/>',
    "task-list": '<circle cx="12" cy="12" r="9"/><path d="M8 12.5l2.8 2.8L16 9.5"/>',
    "mail-list": '<path d="M3 6h18v13H3zM3 7l9 7 9-7"/>'
  };
  function empty(id, s) { $(id).innerHTML = '<div class="empty"><svg viewBox="0 0 24 24"><g class="st">' + VOID[id] + "</g></svg>" + s + "</div>"; }
  function mmss(s) { return Math.floor(s / 60) + ":" + pad(Math.floor(s % 60)); }
  function rate(k) { return k < 1000 ? k + " Ko" : (k / 1024).toFixed(1).replace(".", ",") + " Mo"; }

  function tick() {
    var d = new Date(), h = d.getHours(), age = (d - (lastData || born)) / 1000;
    var lost = age > 12, big = zen || (lost && d > snooze);
    if (lost !== away) { away = lost; if (window.__CABLE__) { send(lost ? "away" : "back"); } }      // l'app baisse la luminosité sur batterie
    if (lost && big && shown === d.getMinutes()) { return; }      // sur batterie : ne redessiner qu'une fois par minute
    shown = lost && big ? d.getMinutes() : -1;
    txt("t-h", pad(h)); txt("t-m", pad(d.getMinutes())); txt("t-s", pad(d.getSeconds()));
    txt("date", DAYS[d.getDay()] + " " + d.getDate() + " " + MONTHS[d.getMonth()]);
    txt("a-h", pad(h)); txt("a-m", pad(d.getMinutes())); txt("a-date", $("date").textContent); wid("a-s", d.getSeconds() * 100 / 59);
    document.body.className = (lost ? "lost" : lastData ? "live" : "") + (big ? " huge" : "");
    txt("status", lost ? "PC déconnecté" : lastData ? "en direct" : "en attente du PC…");
    if (track && track.len) {
      var p = Math.min(track.len, track.pos + (track.status === "Playing" ? (d - trackAt) / 1000 : 0));
      wid("np-bar", 100 * p / track.len); txt("np-pos", mmss(p)); txt("np-len", mmss(track.len));
    }
  }

  var render = {
    stats: function (s) {
      txt("s-host", s.host.split(".")[0]); txt("s-up", "allumé depuis " + s.uptime);
      txt("s-cpu", Math.round(s.cpu)); ring("m-cpu", s.cpu);
      txt("s-ram", Math.round(s.ram_pct)); ring("m-ram", s.ram_pct);
      txt("s-disk", Math.round(s.disk_pct)); ring("m-disk", s.disk_pct);
      txt("s-temp", s.temp_c == null ? "--" : Math.round(s.temp_c)); ring("m-temp", s.temp_c || 0);
      txt("s-down", rate(s.net_down_kbs)); txt("s-up2", rate(s.net_up_kbs));
      net.push(s.net_down_kbs + s.net_up_kbs); if (net.length > 60) { net.shift(); }
      var max = Math.max.apply(null, net.concat(50)), n = net.length, d = "M100 20", i;
      for (i = n - 1; i >= 0; i--) { d += "L" + (100 - (n - 1 - i) * 100 / 59).toFixed(1) + " " + (20 - 19 * net[i] / max).toFixed(1); }
      $("spark").setAttribute("d", d + "V20z");
    },
    weather: function (w) { txt("w-temp", Math.round(w.temp) + "°"); txt("w-feels", "ressenti " + Math.round(w.feels) + "°"); },
    now_playing: function (np) {
      track = np; trackAt = Date.now();
      $("media").className = "card media" + (np ? "" : " idle");
      txt("np-player", np ? np.player : "");
      txt("np-title", np ? np.title || "Sans titre" : "Aucune lecture");
      txt("np-artist", np ? np.artist : "Lance de la musique sur le PC");
      $("np-icon").setAttribute("d", np && np.status === "Playing" ? "M7 5h3.5v14H7zM13.5 5H17v14h-3.5z" : "M8 5v14l11-7z");
      if (!np || !np.len) { wid("np-bar", 0); txt("np-pos", ""); txt("np-len", ""); }
      tick();
    },
    art: function (a) {
      $("art").style.backgroundImage = a ? "url(" + a.uri + ")" : "";
      $("tint").style.background = a ? "-webkit-linear-gradient(left, rgba(" + a.rgb + ",.75), rgba(" + a.rgb + ",.12))" : "";
    },
    volume: function (v) {
      txt("v-pct", v ? v.pct : "--");
      $("v-pct").parentNode.className = $("v-pct").parentNode.className.replace(/ muted/, "") + (v && v.muted ? " muted" : "");
      $("v-icon").setAttribute("d", v && v.muted ? "M16.5 9.5l5 5M21.5 9.5l-5 5" : "M16 9q2.5 3 0 6");
    },
    transport: function (t) {
      var g = t.by_dir || [], h = "", i, j, d;
      for (i = 0; i < g.length; i++) {
        h += '<div class="sens">';
        for (j = 0; j < g[i].deps.length; j++) {
          d = g[i].deps[j];
          h += '<div class="it"><span class="badge ' + esc(d.line) + '">' + esc(d.line) + '</span><span class="t">' + esc(d.dir) +
            "</span><b>" + (d.min < 1 ? "à quai" : d.min > 59 ? esc(d.at) : d.min + " min") + "</b></div>";
        }
        h += "</div>";
      }
      if (h) { $("tcl-list").innerHTML = h; } else { empty("tcl-list", "Aucun tram annoncé"); }
    },
    notion: function (n) {
      var t = n.tasks.slice(), h = "", i, done = 0;
      t.sort(function (a, b) { return (a.done ? 1 : 0) - (b.done ? 1 : 0); });
      for (i = 0; i < t.length; i++) {
        if (t[i].done) { done++; }
        h += '<div class="it' + (t[i].done ? " done" : "") + '"><i class="chk"></i><span class="t">' + (t[i].subject ? "<small>" + esc(t[i].subject) + "</small>" : "") + esc(t[i].title) + "</span></div>";
      }
      txt("n-count", t.length ? done + "/" + t.length : "");
      if (h) { $("task-list").innerHTML = h; } else { empty("task-list", "Rien de prévu"); }
      $("exam").style.display = n.exam ? "block" : "none";
      if (n.exam) { txt("exam", "DS " + n.exam.title + " · " + (n.exam.days < 1 ? "aujourd'hui" : "J-" + n.exam.days)); }
    },
    mail: function (m) {
      var u = m.urgent, off = m.errors.length ? "<br>" + esc(m.errors.join(" et ")) + " injoignable" : "", h = "", i;
      for (i = 0; i < u.length; i++) {
        h += '<div class="mail"><small class="' + (u[i].src === "Gmail" ? "g" : "") + '">' + esc(u[i].src) + "</small><div>" + esc(u[i].subject) + "</div></div>";
      }
      txt("m-count", u.length || "");
      if (h) { $("mail-list").innerHTML = h; } else { empty("mail-list", (m.errors.length < 2 ? "Aucun mail urgent" : "") + off); }
    },
    quota: function (q) {
      ["session", "semaine"].forEach(function (k) {
        if (!q[k]) { return; }
        txt("q-" + k, q[k].used + " %"); wid("mq-" + k, q[k].used);
        $("mq-" + k).parentNode.parentNode.className = "q" + (q[k].used >= 85 ? " hot" : "");
        txt("qr-" + k, q[k].reset ? "remise à zéro " + (k === "session" ? "à " + q[k].reset.split(" à ")[1] : "le " + q[k].reset) : "");
      });
    },
    buttons: function (list) {
      var h = "", i, b;
      for (i = 0; i < list.length; i++) {
        b = list[i];
        if (b.kind === "app") { h += '<div class="card tile app btn" role="button" aria-label="' + esc(b.label) + '" data-cmd="' + esc(b.id) + '">' + (b.icon ? '<span class="ico" style="background-image:url(' + esc(b.icon) + ')"></span>' : esc(b.label)) + "</div>"; }
      }
      list = list.concat({ id: "screen", label: "2e écran", kind: "cmd", icon: "screen" });
      for (i = 0; i < list.length; i++) {
        b = list[i];
        if (b.kind === "cmd") { h += '<div class="card tile btn" role="button" data-cmd="' + esc(b.id) + '"><svg viewBox="0 0 24 24"><g class="st">' + (ICON[b.icon] || '<circle cx="12" cy="12" r="6"/>') + "</g></svg>" + esc(b.label) + "</div>"; }
      }
      $("deck").innerHTML = h;
    },
    cube: function (c) {
      var h = "", i, o, cls = { done: "done1" };
      $("claude").className = "card panel purple claude withcube";
      $("cube").className = "cube " + (cls[c.status] || c.status);
      txt("c-name", c.name); txt("c-label", c.label); txt("c-sub", c.sub);
      for (i = 0; i < c.others.length; i++) {
        o = c.others[i];
        h += '<div class="line more ' + (cls[o.status] || esc(o.status)) + '"><i></i><span>' + esc(o.name) + "</span><em>" + esc(o.label) + "</em></div>";
      }
      $("c-more").innerHTML = h;
      if (mood !== c.status) { mood = c.status; cubeStep = 0; animate(); }
    },
    cube_sprite: function (s) {
      if (!s) { return; }
      spr = s; $("cb").style.width = s.w + "px"; $("cb").style.backgroundImage = "url(" + s.uri + ")"; animate();
    },
    ack: function (id) { clearTimeout(pending[id]); flash(id, "ok"); }
  };
  var FAIL = { transport: "tcl-list", notion: "task-list", mail: "mail-list" };

  // Bande : images 0 à 20 = Claude bosse (animé), 21 attend, 22 terminé, 23 dort.
  function animate() {
    clearTimeout(cubeTimer); if (!spr || away) { return; }
    var n = mood === "working" ? cubeStep : { waiting: 21, done: 22 }[mood] || 23;
    $("cb").style.backgroundPosition = -n * spr.w + "px 0";
    if (mood === "working") { cubeStep = (n + 1) % spr.ms.length; cubeTimer = setTimeout(animate, spr.ms[n]); }
  }

  window.applyData = function (snap) {
    lastData = Date.now(); if (away) { tick(); animate(); }
    for (var k in snap) {
      if (!snap.hasOwnProperty(k) || !render[k]) { continue; }
      if (snap[k] && snap[k].off) { if (FAIL[k]) { empty(FAIL[k], "Non configuré<br>voir config.json"); } continue; }
      if (snap[k] && snap[k].error) { if (FAIL[k]) { empty(FAIL[k], "Service injoignable<br>nouvel essai dans 30 s"); } continue; }
      try { render[k](snap[k]); } catch (e) { if (window.console) { console.error(k + " : " + e); } }
    }
  };

  // L'app native intercepte ipadcmd://<id> et transmet au PC.
  function send(id) {
    var f = document.createElement("iframe");
    f.style.display = "none"; f.src = "ipadcmd://" + id;
    document.body.appendChild(f);
    setTimeout(function () { document.body.removeChild(f); }, 200);
  }
  function mark(el, c, on) { el.className = el.className.replace(new RegExp(" " + c + "\\b", "g"), "") + (on ? " " + c : ""); }
  function flash(id, c) {
    var el = document.querySelector('[data-cmd="' + id + '"]'); if (!el) { return; }
    mark(el, c, true); setTimeout(function () { mark(el, c, false); }, 350);
  }
  function press(el) {
    var id = el.getAttribute("data-cmd");
    if (id === "clock") { zen = true; tick(); return; }      // reste sur l'iPad
    send(id);
    if (id === "screen") { return; }
    clearTimeout(pending[id]);
    pending[id] = setTimeout(function () { flash(id, "ko"); }, 2000);
  }
  function target(n) { while (n && n !== document) { if (n.getAttribute && n.getAttribute("data-cmd")) { return n; } n = n.parentNode; } return null; }

  // touchend plutôt que click : évite les ~300 ms d'attente de Safari 9.
  var cur = null, x0, y0;
  document.addEventListener("touchstart", function (e) {
    if (e.touches.length >= 3) { zen = false; if (away) { snooze = Date.now() + 20000; } tick(); }      // sans PC : dashboard 20 s
    cur = target(e.target); if (!cur) { return; }
    x0 = e.touches[0].clientX; y0 = e.touches[0].clientY; mark(cur, "on", true);
  }, false);
  document.addEventListener("touchmove", function (e) {
    if (cur && Math.abs(e.touches[0].clientX - x0) + Math.abs(e.touches[0].clientY - y0) > 30) { mark(cur, "on", false); cur = null; }
  }, false);
  document.addEventListener("touchend", function (e) {
    if (!cur) { return; }
    var el = cur; cur = null; e.preventDefault(); press(el);
    setTimeout(function () { mark(el, "on", false); }, 100);
  }, false);
  document.addEventListener("touchcancel", function () { if (cur) { mark(cur, "on", false); cur = null; } }, false);
  document.addEventListener("click", function (e) { var el = target(e.target); if (el) { press(el); } }, false);

  (function loop() {      // sans PC : réveil toutes les 5 s au plus, à l'heure pile pour changer de minute
    tick(); setTimeout(loop, away ? Math.min(5000, 60050 - Date.now() % 60000) : 1000);
  })();
  if (window.__CABLE__) { send("refresh"); return; }
  // Navigateur (server.py) : lecture seule, sans boutons.
  ["stats", "weather", "transport", "notion", "mail", "quota"].forEach(function (k) {
    function get() {
      var x = new XMLHttpRequest(), o = {};
      x.onload = function () { try { o[k] = JSON.parse(x.responseText); } catch (e) { return; } window.applyData(o); };
      x.open("GET", "/api/" + k, true); x.send();
    }
    get(); setInterval(get, k === "stats" ? 3000 : 20000);
  });
})();
