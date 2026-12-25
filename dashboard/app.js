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
    gamepad: '<path d="M7 8h10a4.5 4.5 0 0 1 4.4 5.3l-.6 3a2.3 2.3 0 0 1-4 1.1L15 15.5H9l-1.8 1.9a2.3 2.3 0 0 1-4-1.1l-.6-3A4.5 4.5 0 0 1 7 8zM8 10.5v3M6.5 12h3M16 11h.01M17.5 13h.01"/>',
    mic: '<path d="M12 4a2.5 2.5 0 0 1 2.5 2.5v5a2.5 2.5 0 0 1-5 0v-5A2.5 2.5 0 0 1 12 4zM6 11.5a6 6 0 0 0 12 0M12 17.5V21"/>',
    camera: '<path d="M3 8h4l2-2.5h6L17 8h4v11H3z"/><circle cx="12" cy="13" r="3.5"/>',
    record: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="3.5"/>',
    screen: '<path d="M3 5h18v11H3zM8 20h8M12 16v4"/>'
  };
  var spr = null, cubeTimer = 0, cubeStep = 0, mood = "";
  var zen = false, away = null, snooze = 0, shown = -1, born = new Date(), lastData = 0, track = null, trackAt = 0, net = [], game = null, hist = { cpu: [], gpu: [], temp: [] }, pending = {};

  function $(id) { return document.getElementById(id); }
  function pad(n) { return n < 10 ? "0" + n : "" + n; }
  function esc(s) { return String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;"); }
  function txt(id, v) { $(id).textContent = v; }
  function wid(id, p) { $(id).style.width = Math.max(0, Math.min(100, p)) + "%"; }
  function ring(id, p) { $(id).setAttribute("stroke-dasharray", (138.2 * Math.max(0, Math.min(100, p)) / 100).toFixed(1) + " 200"); }
  var VOID = {   // icône des cartes vides
    "tcl-list": '<rect x="6" y="4" width="12" height="13" rx="2.5"/><path d="M6 11h12M9.5 14h.01M14.5 14h.01M9 17l-2 3M15 17l2 3M10 4l2-2 2 2"/>',
    "task-list": '<circle cx="12" cy="12" r="9"/><path d="M8 12.5l2.8 2.8L16 9.5"/>',
    "d-body": '<path d="M5 13v-1a7 7 0 0 1 14 0v1"/><rect x="3" y="13" width="4" height="6" rx="1.5"/><rect x="17" y="13" width="4" height="6" rx="1.5"/>',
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
      heat("c-temp", s.temp_c >= 90);
      if (s.gpu_pct != null) { txt("s-gpu", Math.round(s.gpu_pct)); ring("m-gpu", s.gpu_pct); }
      curve("cpu", s.cpu); curve("gpu", s.gpu_pct || 0); curve("temp", s.temp_c || 0);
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
        var v = q[k];      // absent, éteint ou en erreur : effacer, jamais laisser une ancienne valeur
        txt("q-" + k, v ? v.used + " %" : "--"); wid("mq-" + k, v ? v.used : 0);
        $("mq-" + k).parentNode.parentNode.className = "q" + (v && v.used >= 85 ? " hot" : "");
        txt("qr-" + k, !v ? (q.off ? "non configuré" : q.wait ? "attend un message à Claude" : "indisponible")
          : (v.reset ? "remise à zéro " + (k === "session" ? "à " + v.reset.split(" à ")[1] : "le " + v.reset.slice(0, 5)) : "remis à zéro") + (v.seen ? " · vu " + v.seen : ""));
      });
    },
    buttons: function (list) {
      var h = "", i, b;
      for (i = 0; i < list.length; i++) {
        b = list[i];
        if (b.kind === "app") { h += '<div class="card tile app btn" role="button" aria-label="' + esc(b.label) + '" data-cmd="' + esc(b.id) + '">' + (b.icon ? '<span class="ico" style="background-image:url(' + esc(b.icon) + ')"></span>' : esc(b.label)) + "</div>"; }
      }
      for (i = 0; i < list.length; i++) {
        b = list[i];
        if (b.kind === "cmd") { h += '<div class="card tile btn"' + (b.mic ? ' id="mic"' : "") + ' role="button" data-cmd="' + esc(b.id) + '"><svg viewBox="0 0 24 24"><g class="st">' + (ICON[b.icon] || '<circle cx="12" cy="12" r="6"/>') + "</g></svg><span>" + esc(b.label) + "</span></div>"; }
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
    mic: function (m) {
      var el = $("mic"), cut = !!(m && m.muted); if (!el) { return; }
      mark(el, "cut", cut); el.querySelector("span").textContent = cut ? "Micro coupé" : "Micro";
      el.querySelector("g").innerHTML = '<path d="' + MIC + (cut ? "M4 4l16 16" : "") + '"/>';
    },
    mode: function (m) { $("wrap").className = m; },
    ping: function (p) { txt("s-ping", p.ms == null ? "hors ligne" : p.ms + " ms"); },
    sounds: function (v) {
      var h = "", i, b;
      for (i = 0; i < v.list.length; i++) { b = v.list[i]; h += '<div class="vx btn" role="button" data-cmd="' + esc(b.id) + '"><svg viewBox="0 0 24 24"><g class="st">' + (SND[b.icon] || ICON.music) + "</g></svg><span>" + esc(b.label) + "</span></div>"; }
      $("v-list").innerHTML = h;
      txt("v-note", { all: "En vocal : tout le salon entend.", linked: "Toi seul entends. En vocal sur Discord, tout le salon entendra.", me: "Toi seul entends. Pour tes amis : Réglages > Outils > Relier Discord." }[v.to]);
    },
    games: function (list) {
      var h = "", i, g;
      for (i = 0; i < list.length; i++) {
        g = list[i];
        h += '<div class="g btn" role="button" aria-label="' + esc(g.label) + '" data-cmd="' + esc(g.id) + '">' + cover(g) + "<b>" + esc(g.label) + "</b><small>" + esc(g.when) + "</small></div>";
      }
      $("g-list").innerHTML = h || '<div class="mut">Aucun jeu trouvé. Ajoute les tiens dans config.json.</div>';
    },
    playing: function (g) {
      var el = $("game");
      if ((g.id || null) !== game) { game = g.id || null; view(game ? "play" : "list"); }      // un jeu s'ouvre ou se ferme : montrer la bonne page
      mark(el, "ingame", !!g.id); mark(el, "wait", !!g.wait);
      txt("g-time", g.id && !g.wait ? (g.min < 60 ? g.min + " min" : Math.floor(g.min / 60) + " h " + pad(g.min % 60)) : "");
      $("g-hero").style.backgroundImage = g.hero ? "url(" + g.hero + ")" : "";
      if (!g.id) { return; }
      $("g-title").style.display = g.title ? "block" : "none"; if (g.title) { $("g-title").src = g.title; }
      txt("g-name", g.title ? "" : g.name); $("g-name").className = g.name.length > 11 ? "long" : ""; txt("g-detail", g.detail);
      $("g-logo").style.display = g.logo ? "block" : "none"; $("g-logo").style.backgroundImage = g.logo ? "url(" + g.logo + ")" : "";
    },
    discord: function (d) {
      var r = d.rpc || {}, ok = d.open && r.status === "ok", h = "", i, u;
      txt("d-state", !d.open ? "" : (ok ? r.channel : d.voice) ? "en vocal" : "ouvert");
      if (!d.open) { empty("d-body", 'Discord est fermé<br><div class="open btn" role="button" data-cmd="dopen">Ouvrir</div>'); }
      else if (r.status === "auth") { empty("d-body", "Accepte la demande<br>dans Discord sur le PC"); }
      else if (r.status === "refused") { empty("d-body", r.why === "redirect" ? "Ajoute http://localhost<br>dans OAuth2 > Redirects,<br>puis relance iPad Screen" : r.why === "owner" ? "L'application Discord doit<br>être à ton compte, pas à<br>une équipe (Relier Discord)" : "Accès refusé par Discord<br>voir le journal sur le PC"); }
      else if (ok && r.channel) {
        h = '<div class="chan">' + esc(r.channel) + "</div>";
        for (i = 0; i < r.users.length; i++) {
          u = r.users[i];
          h += '<div class="line who' + (u.talk ? " talk" : "") + (u.mute || u.deaf ? " mut" : "") + '"><i></i><span>' + esc(u.name) + "</span>" + (u.deaf ? "<em>casque coupé</em>" : u.mute ? "<em>muet</em>" : "") + "</div>";
        }
        $("d-body").innerHTML = h;
      } else { empty("d-body", d.voice ? "Tu es en vocal" : "Pas en vocal"); }
      h = "";
      if (ok) { h += round("dmute", "Couper le micro", MIC, r.mute) + round("ddeaf", "Couper le casque", EAR, r.deaf); }
      if (d.vol != null) { h += round("dvdown", "Baisser Discord", "M6 12h12") + (ok ? "" : "<span>" + d.vol + " %</span>") + round("dvup", "Monter Discord", "M12 6v12M6 12h12"); }
      $("d-ctl").innerHTML = d.open ? h : "";
    },
    ack: function (id) { clearTimeout(pending[id]); flash(id, "ok"); }
  };
  var FAIL = { transport: "tcl-list", notion: "task-list", mail: "mail-list" };

  var SND = {      // un dessin par son par défaut de Discord
    2: '<path d="M3 10v4h4l9 5V5L7 10zM19 8.5c1.5 2 1.5 5 0 7M21.5 6c2.5 3.5 2.5 8.5 0 12"/>',
    7: '<ellipse cx="12" cy="9" rx="8" ry="3"/><path d="M4 9v7c0 1.7 3.6 3 8 3s8-1.3 8-3V9M15 7l5-5M9 7L4 2"/>',
    5: '<path d="M3 9h13a3 3 0 0 1 0 6H8a2 2 0 0 1 0-4h7M16 9l5-3v12l-5-3"/>',
    1: '<path d="M14 4a4 4 0 0 1 4 4l3 1.5-3 1.5c0 2 2 3 2 5 0 3-3 4-7 4H9c-4 0-6-3-6-7 2 2 5 2 7 0V8a4 4 0 0 1 4-4zM14.5 7.5h.01"/>',
    3: '<ellipse cx="11" cy="13" rx="7" ry="3.5"/><path d="M17 11c1-3 2-5 4-6M17 12c2-2 3-2 5-2M8 16l-2 4M12 16.5l2 3.5M9 10L6 5l-3 4"/>',
    4: '<path d="M8 12L5.5 8.5M10.5 10.5L7 6M13 9l-2.5-3.5M15 11l-1-4M8 12c-2 2-2 5 0 7s6 2 8 0 3-4 1-8M18 3v2M21 5l-1.5 1.5M14.5 2.5l.5 1.5"/>'
  };
  var MIC = "M12 4a2.5 2.5 0 0 1 2.5 2.5v5a2.5 2.5 0 0 1-5 0v-5A2.5 2.5 0 0 1 12 4zM6 11.5a6 6 0 0 0 12 0M12 17.5V21", EAR = "M5 14v-2a7 7 0 0 1 14 0v2M4 14h3v5H4zM17 14h3v5h-3z";
  function round(id, label, d, cut) { return '<div class="btn round' + (cut ? " cut" : "") + '" role="button" aria-label="' + label + '" data-cmd="' + id + '"><svg viewBox="0 0 24 24"><path class="st" d="' + d + (cut ? "M4 4l16 16" : "") + '"/></svg></div>'; }
  function cover(g) {      // sans affiche : le fond du jeu avec le logo du lanceur par-dessus
    return '<div class="cover' + (g.cover && g.logo ? " on" : "") + (g.sk ? " sk" : "") + '"' + (g.cover ? ' style="background-image:url(' + g.cover + ')"' : "") + ">" + (g.logo ? '<i style="background-image:url(' + g.logo + ')"></i>' : "") + "</div>";
  }
  function view(v) { ["play", "list", "snd"].forEach(function (k) { mark($("game"), "v-" + k, k === v); }); }
  function heat(id, on) { mark($(id), "hot", on); }
  function curve(k, v) {      // une mesure toutes les 2 s : 150 points = 5 minutes
    var a = hist[k], d = "", i, n;
    a.push(v); if (a.length > 150) { a.shift(); }
    if ($("game").className.indexOf("v-play") < 0) { return; }
    for (i = 0, n = a.length; i < n; i++) { d += (i ? "L" : "M") + (100 - (n - 1 - i) * 100 / 149).toFixed(1) + " " + (98 - .96 * Math.min(100, a[i])).toFixed(1); }
    $("h-" + k).setAttribute("d", d);
  }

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
      if (k === "quota") { render.quota(snap[k] || {}); continue; }
      if (k === "cube" && snap[k] && snap[k].off) { $("claude").className = "card panel purple claude"; continue; }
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
    if (id.indexOf("tab-") === 0) { view(id.slice(4)); return; }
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
