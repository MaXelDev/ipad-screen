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
    screen: '<path d="M3 5h18v11H3zM8 20h8M12 16v4"/>',
    home: '<path d="M3 11l9-8 9 8M5.5 9.5V20h13V9.5M10 20v-6h4v6"/>',
    star: '<path d="M12 3l2.7 5.8 6.3.8-4.6 4.3 1.2 6.3L12 17l-5.6 3.2 1.2-6.3L3 9.6l6.3-.8z"/>',
    heart: '<path d="M12 20S3.5 15 3.5 8.8A4.6 4.6 0 0 1 12 6.4a4.6 4.6 0 0 1 8.5 2.4C20.5 15 12 20 12 20z"/>',
    chat: '<path d="M4 5h16v11H10l-5 4v-4H4zM8 9h8M8 12h5"/>',
    mail: '<path d="M3 6h18v13H3zM3 7l9 7 9-7"/>',
    bell: '<path d="M6 16V11a6 6 0 0 1 12 0v5l2 2H4zM10 21h4M12 5V3"/>',
    power: '<path d="M12 3v9M7 6.5a8 8 0 1 0 10 0"/>',
    sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2.5v2.5M12 19v2.5M2.5 12H5M19 12h2.5M5.3 5.3L7 7M17 17l1.7 1.7M18.7 5.3L17 7M7 17l-1.7 1.7"/>',
    cloud: '<path d="M7 18a4.5 4.5 0 0 1 0-9 5.5 5.5 0 0 1 10.5 1.5A3.8 3.8 0 0 1 17 18z"/>',
    rocket: '<path d="M12 3c4 2.5 5 7 4 12H8c-1-5 0-9.5 4-12zM8 11l-3 4v3l3-2M16 11l3 4v3l-3-2M10.5 18l1.5 3 1.5-3"/><circle cx="12" cy="9.5" r="1.6"/>',
    coffee: '<path d="M4 9h13v6a5 5 0 0 1-5 5H9a5 5 0 0 1-5-5zM17 10h1.5a2.5 2.5 0 0 1 0 6H17M8 3v3M12 3v3"/>',
    book: '<path d="M12 6C10 4.5 7 4 3.5 4.5V19c3.5-.5 6.5 0 8.5 1.5 2-1.5 5-2 8.5-1.5V4.5C17 4 14 4.5 12 6zM12 6v14.5"/>',
    headphones: '<path d="M4 14v-2a8 8 0 0 1 16 0v2M3.5 14H7v6H3.5zM17 14h3.5v6H17z"/>',
    video: '<path d="M3 6h12v12H3zM15 10.5l6-3.5v10l-6-3.5z"/>',
    tv: '<path d="M3 7h18v12H3zM8 3l4 4 4-4"/>',
    cart: '<path d="M3 4h2.5l2.5 11h10l2-8H6.5"/><circle cx="9.5" cy="19" r="1.5"/><circle cx="16.5" cy="19" r="1.5"/>',
    trophy: '<path d="M7 4h10v6a5 5 0 0 1-10 0zM7 6H3.5c0 3 1.5 5 4 5M17 6h3.5c0 3-1.5 5-4 5M12 15v4M8 20h8"/>',
    sword: '<path d="M20 4l-1 5L9.5 18.5l-4-4L15 5zM4.5 13.5l6 6M7 17l-3.5 3.5"/>',
    skull: '<path d="M5 11a7 7 0 0 1 14 0v4l-2.5 1.5V20h-9v-3.5L5 15zM12 14.5v1.5M10.5 20v-2M13.5 20v-2"/><circle cx="9" cy="11.5" r="1.5"/><circle cx="15" cy="11.5" r="1.5"/>',
    ghost: '<path d="M5 20V11a7 7 0 0 1 14 0v9l-2.3-2-2.4 2-2.3-2-2.3 2-2.4-2zM9.5 10.5h.01M14.5 10.5h.01"/>',
    bolt: '<path d="M13.5 3L5 13.5h6L10 21l9-11h-6.5z"/>',
    fire: '<path d="M12 3c1 4 6 6 6 11a6 6 0 0 1-12 0c0-2.5 1-4 2.5-5 0 2 1 3 2 3 1.5-2.5 0-6 1.5-9z"/>',
    wifi: '<path d="M2.5 9.5a14 14 0 0 1 19 0M6 13a9 9 0 0 1 12 0M9.3 16.3a4 4 0 0 1 5.4 0M12 19.5h.01"/>',
    keyboard: '<path d="M2.5 6h19v12h-19zM6 10h.01M9.5 10h.01M13 10h.01M16.5 10h.01M7.5 14h9"/>',
    mouse: '<rect x="7" y="3" width="10" height="18" rx="5"/><path d="M12 7v3"/>',
    clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.5 2"/>',
    calendar: '<path d="M4 6h16v14H4zM4 10.5h16M8.5 3.5V7M15.5 3.5V7"/>',
    check: '<circle cx="12" cy="12" r="9"/><path d="M8 12.5l2.8 2.8L16 9.5"/>',
    pencil: '<path d="M4 20l1-4.5L16 4.5l3.5 3.5L8.5 19zM14 6.5l3.5 3.5"/>',
    palette: '<path d="M12 3a9 9 0 1 0 0 18c1.5 0 2-1 1.5-2-.7-1.5.3-3 2-3H18a3 3 0 0 0 3-3c0-5.5-4-10-9-10zM7.5 12h.01M9.5 7.5h.01M14.5 7.5h.01"/>',
    image: '<path d="M3 5h18v14H3zM3 16l5-5 4.5 4.5L15 13l6 5"/><circle cx="15.5" cy="9" r="1.5"/>',
    chart: '<path d="M4 4v16h16M8 16v-4M12 16V8M16 16v-6"/>',
    refresh: '<path d="M20 12a8 8 0 1 1-2.5-5.8M20 3.5V8h-4.5"/>',
    download: '<path d="M12 3.5V15M7 10.5l5 5 5-5M4 20h16"/>',
    trash: '<path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v5.5M14 11v5.5"/>',
    gear: '<circle cx="12" cy="12" r="3"/><path d="M12 3v3M12 18v3M3 12h3M18 12h3M5.6 5.6l2.2 2.2M16.2 16.2l2.2 2.2M18.4 5.6l-2.2 2.2M7.8 16.2l-2.2 2.2"/><circle cx="12" cy="12" r="6.5"/>',
    bulb: '<path d="M9 17c0-2.5-3-3.8-3-7.5a6 6 0 0 1 12 0c0 3.7-3 5-3 7.5zM9.5 20.5h5"/>',
    eye: '<path d="M2.5 12C5 7.5 8.3 5.5 12 5.5s7 2 9.5 6.5c-2.5 4.5-5.8 6.5-9.5 6.5S5 16.5 2.5 12z"/><circle cx="12" cy="12" r="3"/>',
    shield: '<path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z"/>',
    pin: '<path d="M12 21c-4-5-6.5-8-6.5-11.5a6.5 6.5 0 0 1 13 0C18.5 13 16 16 12 21z"/><circle cx="12" cy="9.5" r="2.3"/>',
    car: '<path d="M4 16v-4l2-5.5h12L20 12v4zM4 12h16M5.5 16v2.5h2V16M16.5 16v2.5h2V16M7.5 14h.01M16.5 14h.01"/>',
    robot: '<rect x="5" y="8" width="14" height="11" rx="2.5"/><path d="M12 8V4.5M9.5 12.5v1.5M14.5 12.5v1.5M9.5 16.5h5M2.8 12v3.5M21.2 12v3.5"/>',
    next: '<path d="M9 5l7 7-7 7"/>',
    prev: '<path d="M15 5l-7 7 7 7"/>'
  };
  var spr = null, cubeTimer = 0, cubeStep = 0, mood = "";
  var zen = false, away = null, snooze = 0, shown = -1, born = new Date(), lastData = 0, track = null, trackAt = 0, net = [], game = null, hist = { cpu: [], gpu: [], temp: [], ram: [], net: [] }, pending = {};
  var lay = null, page = 0, before = -1, menuList = [], extra = {}, defs = {}, timers = {}, sun = 0, swipe = null;

  function $(id) { return document.getElementById(id); }
  function pad(n) { return n < 10 ? "0" + n : "" + n; }
  function esc(s) { return String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;"); }
  function txt(id, v) { var e = $(id); v = String(v); if (e.textContent !== v) { e.textContent = v; } }      // réécrire le même texte force Safari à redessiner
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
    if (lay && lay.clock.h12) { h = h % 12 || 12; }
    txt("t-h", pad(h)); txt("t-m", pad(d.getMinutes())); txt("t-s", pad(d.getSeconds()));
    txt("date", DAYS[d.getDay()] + " " + d.getDate() + " " + MONTHS[d.getMonth()]);
    txt("a-h", pad(h)); txt("a-m", pad(d.getMinutes())); txt("a-date", $("date").textContent); wid("a-s", d.getSeconds() * 100 / 59);
    var cls = (lost ? "lost" : lastData ? "live" : "") + (big ? " huge" : ""); if (document.body.className !== cls) { document.body.className = cls; }
    txt("status", lost ? "PC déconnecté" : lastData ? "en direct" : "en attente du PC…");
    $("dim").style.opacity = night(d) && d > sun ? lay.night.level / 100 : 0;
    timersTick(d);
    if (track && track.len) {
      var p = Math.min(track.len, track.pos + (track.status === "Playing" ? (d - trackAt) / 1000 : 0));
      wid("np-bar", 100 * p / track.len); txt("np-pos", mmss(p)); txt("np-len", mmss(track.len));
    }
  }

  var render = {
    stats: function (s) {
      txt("s-host", s.host.split(".")[0]);
      txt("s-cpu", Math.round(s.cpu)); ring("m-cpu", s.cpu);
      txt("s-ram", Math.round(s.ram_pct)); ring("m-ram", s.ram_pct);
      txt("s-disk", Math.round(s.disk_pct)); ring("m-disk", s.disk_pct);
      txt("s-temp", s.temp_c == null ? "--" : Math.round(s.temp_c)); ring("m-temp", s.temp_c || 0);
      heat("st-temp", s.temp_c >= 90);
      if (s.gpu_pct != null) { txt("s-gpu", Math.round(s.gpu_pct)); ring("m-gpu", s.gpu_pct); }
      if (s.battery) { txt("s-battery", s.battery.pct); ring("m-battery", s.battery.pct); heat("st-battery", s.battery.pct <= 20 && !s.battery.plug); }
      txt("s-down", rate(s.net_down_kbs)); txt("s-up2", rate(s.net_up_kbs));
      net.push(s.net_down_kbs + s.net_up_kbs); if (net.length > 60) { net.shift(); }
      var max = Math.max.apply(null, net.concat(50)), n = net.length, d = "M100 20", i;
      for (i = n - 1; i >= 0; i--) { d += "L" + (100 - (n - 1 - i) * 100 / 59).toFixed(1) + " " + (20 - 19 * net[i] / max).toFixed(1); }
      $("spark").setAttribute("d", d + "V20z");
      curve("cpu", s.cpu); curve("gpu", s.gpu_pct || 0); curve("temp", s.temp_c || 0); curve("ram", s.ram_pct); curve("net", 100 * net[n - 1] / max);
      for (i in defs) { if (defs[i].type === "graph") { graph(defs[i], s); } }
    },
    weather: function (w) { txt("w-temp", Math.round(w.temp) + "°"); txt("w-feels", "ressenti " + Math.round(w.feels) + "°"); },
    now_playing: function (np) {
      track = np; trackAt = Date.now();
      mark($("media"), "idle", !np);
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
    layout: function (l) {
      var name = lay && lay.pages[page] ? lay.pages[page].id : "", i;
      lay = l; page = Math.min(page, l.pages.length - 1);
      for (i = 0; i < l.pages.length; i++) { if (l.pages[i].id === name) { page = i; } }
      before = -1; dress(l.theme); mark($("clock"), "nosec", !l.clock.seconds); make(l.cards); place(); tick();
    },
    wall: function (u) { $("wall").style.backgroundImage = u ? "url(" + u + ")" : ""; mark($("wrap"), "walled", !!u); },
    page: function (p) { go(p === "next" ? page + 1 : p === "prev" ? page - 1 : isNaN(p) ? indexOf(p) : p - 1); },
    buttons: function (list) {
      var h = "", i, b;
      menuList = list; list = list.filter(function (b) { return !b.pages || !lay || b.pages.indexOf(lay.pages[page].id) >= 0; });
      for (i = 0; i < list.length; i++) {
        b = list[i];
        if (b.kind === "app") { h += '<div class="card tile app btn" role="button" aria-label="' + esc(b.label) + '" data-cmd="' + esc(b.id) + '">' + (b.icon ? '<span class="ico" style="background-image:url(' + esc(b.icon) + ')"></span>' : esc(b.label)) + "</div>"; }
      }
      for (i = 0; i < list.length; i++) {
        b = list[i];
        if (b.kind === "cmd") { h += '<div class="card tile btn"' + (b.mic ? ' id="mic"' : "") + ' role="button" data-cmd="' + esc(b.id) + '">' + picto(b) + "<span>" + esc(b.label) + "</span></div>"; }
      }
      $("deck").innerHTML = h; if (h ? $("deck").style.display : !$("deck").style.display) { size(); }
    },
    cube: function (c) {
      var h = "", i, o, cls = { done: "done1" };
      mark($("claude"), "withcube", true);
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
    ping: function (p) { txt("s-ping", p.ms == null ? "hors ligne" : p.ms + " ms"); txt("s-pingv", p.ms == null ? "--" : p.ms); ring("m-ping", p.ms == null ? 0 : p.ms / 2); heat("st-ping", p.ms == null || p.ms > 120); },
    sounds: function (v) {
      var h = "", i, b;
      mark($("game"), "hassnd", true);
      for (i = 0; i < v.list.length; i++) { b = v.list[i]; h += '<div class="vx btn" role="button" data-cmd="' + esc(b.id) + '"><svg viewBox="0 0 24 24"><g class="st">' + (SND[b.icon] || ICON.music) + "</g></svg><span>" + esc(b.label) + "</span></div>"; }
      $("v-list").innerHTML = $("s-list").innerHTML = h;
      i = { all: "En vocal : tout le salon entend.", linked: "Toi seul entends. En vocal sur Discord, tout le salon entendra.", me: "Toi seul entends. Pour tes amis : relie Discord dans iPad Screen Studio." }[v.to];
      txt("v-note", i); txt("s-note", i);
    },
    games: function (list) {
      var h = "", i, g;
      for (i = 0; i < list.length; i++) {
        g = list[i];
        h += '<div class="g btn" role="button" aria-label="' + esc(g.label) + '" data-cmd="' + esc(g.id) + '">' + cover(g) + "<b>" + esc(g.label) + "</b><small>" + esc(g.when) + "</small></div>";
      }
      $("g-list").innerHTML = h || '<div class="mut">Aucun jeu trouvé. Ajoute les tiens dans iPad Screen Studio.</div>';
    },
    playing: function (g) {
      var el = $("game");
      if ((g.id || null) !== game) { game = g.id || null; view(game ? "play" : "list"); follow(); }      // un jeu s'ouvre ou se ferme : montrer la bonne page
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
  function picto(b) { return '<svg viewBox="0 0 24 24"' + (b.color ? ' style="color:' + esc(b.color) + '"' : "") + '><g class="st">' + (ICON[b.icon] || '<circle cx="12" cy="12" r="6"/>') + "</g></svg>"; }
  function heat(id, on) { mark($(id), "hot", on); }
  function curve(k, v) {      // une mesure toutes les 2 s : 150 points = 5 minutes
    var a = hist[k];
    a.push(v); if (a.length > 150) { a.shift(); }
    if (!$("h-" + k) || $("game").className.indexOf("v-play") < 0) { return; }
    $("h-" + k).setAttribute("d", line(a));
  }

  function line(a) {
    for (var d = "", i = 0, n = a.length; i < n; i++) { d += (i ? "L" : "M") + (100 - (n - 1 - i) * 100 / 149).toFixed(1) + " " + (98 - .96 * Math.min(100, a[i])).toFixed(1); }
    return d;
  }

  // ---- Mise en page : les cartes sont déplacées de la réserve aux rangées. Tailles en pixels, comme dans l'aperçu du Studio.
  var IDS = { games: "game", trams: "c-trams", notion: "c-notion", mail: "c-mail", sounds: "c-sounds" }, W = 996, H = 740, GAP = 12;
  var STAT = { cpu: ["CPU", "%", "cyan"], ram: ["RAM", "%", "purple"], temp: ["TEMP", "°C", "amber"], gpu: ["GPU", "%", "green"], disk: ["DISQUE", "%", "pink"], battery: ["BATTERIE", "%", "green"], ping: ["PING", "ms", "teal"] };
  function card(row, id) { return $(row === "stats" && !defs[id] ? "st-" + id : defs[id] ? "k-" + id : IDS[id] || id); }
  function gauge(id, el, name, unit, color) {
    el.className = "card stat " + color;
    el.innerHTML = '<svg class="ring" viewBox="0 0 52 52"><circle cx="26" cy="26" r="22"/><circle class="arc" id="m-' + id + '" stroke-dasharray="0 200" cx="26" cy="26" r="22"/></svg><h2>' + esc(name) + '</h2><div class="v"><b id="s-' + (id === "ping" ? "pingv" : id) + '">--</b> ' + esc(unit) + "</div>";
  }
  function widths(row, list) {
    var room = W - GAP * (list.length - 1), out = [], flex = 0, sum = 0, i, w;
    for (i = 0; i < list.length; i++) {
      w = row === "stats" ? (list[i].id === "net" ? 236 : 0) : list[i].id === "clock" ? 394 : list[i].size === 1 ? 230 : 0;
      out.push(w); sum += w; if (!w) { flex += row === "stats" ? 1 : list[i].size - 1; }
    }
    for (i = 0; i < list.length; i++) { out[i] = Math.floor(flex ? out[i] || (room - sum) * (row === "stats" ? 1 : list[i].size - 1) / flex : room * out[i] / sum); }
    for (sum = 0, i = 0; i < out.length; i++) { sum += out[i]; } if (i) { out[i - 1] += room - sum; }      // arrondis : la dernière va jusqu'au bord
    return out;
  }
  function size() {      // hauteur libre à la rangée du bas, sinon à celle du haut
    var p = lay.pages[page], deck = !!$("deck").innerHTML && p.deck, left = H, fixed = { top: 232, stats: 84 }, last = p.bottom.length ? "bottom" : p.top.length ? "top" : "stats", el;
    if (deck) { left -= 98; }
    ["top", "stats", "bottom"].forEach(function (r) { if (p[r].length) { left -= (r === last ? 0 : fixed[r] + GAP); } });
    if (deck) { left -= GAP; }
    $("deck").style.display = deck ? "" : "none"; $("deck").style.height = "98px";
    ["top", "stats", "bottom"].forEach(function (r) { el = $("r-" + r); el.style.display = p[r].length ? "" : "none"; el.style.height = (r !== last ? fixed[r] : r === "stats" ? Math.min(left, 84) : left) + "px"; });
  }
  function place() {
    var p = lay.pages[page], h = "", i;
    ["top", "stats", "bottom"].forEach(function (r) {
      var box = $("r-" + r), w = widths(r, p[r]), n, el, c, title;
      while (box.firstChild) { $("store").appendChild(box.firstChild); }
      for (n = 0; n < p[r].length; n++) {
        c = p[r][n]; el = card(r, c.id); if (!el) { continue; }
        el.style.width = w[n] + "px";
        if (c.color) { el.style.setProperty("--c", c.color); } else { el.style.removeProperty("--c"); }
        title = el.querySelector("h2");
        if (title && c.id !== "games") { if (!title._t) { title._t = title.firstChild.nodeValue; } title.firstChild.nodeValue = c.title || title._t; }
        if (c.id === "media") { mark(el, "slim", w[n] < 590); mark(el, "tiny", w[n] < 370); }
        if (r === "stats") { mark(el, "thin", w[n] < 140); }
        box.appendChild(el);
      }
    });
    for (i = 0; lay.pages.length > 1 && i < lay.pages.length; i++) { h += "<i" + (i === page ? ' class="here"' : "") + "></i>"; }
    $("dots").innerHTML = h; render.buttons(menuList); size();
    for (i in extra) { fill(i); }
  }
  function indexOf(name) { for (var i = 0; i < lay.pages.length; i++) { if (lay.pages[i].id === name || lay.pages[i].name === name) { return i; } } return page; }
  function go(n) {
    var w = $("wrap"), back = n < page; n = (n + lay.pages.length) % lay.pages.length; if (n === page) { return; }
    page = n; place(); mark(w, "turn", false); mark(w, "back", back); void w.offsetWidth; mark(w, "turn", true);
  }
  function follow() {      // un jeu s'ouvre : aller à sa page, et revenir après
    var i; if (!lay) { return; }
    if (!game) { if (before >= 0) { i = before; before = -1; go(i); } return; }
    for (i = 0; i < lay.pages.length; i++) { if (lay.pages[i].auto === "game") { if (i !== page) { if (before < 0) { before = page; } go(i); } return; } }
  }
  function dress(t) {
    var i, k, h = "", n = { snow: 16, rain: 16, stars: 18, embers: 12 }[t.fx] || 0, z, s = "";
    for (k in t.vars) { s += k + ":" + t.vars[k] + ";"; }
    $("skin").textContent = "body{" + s + "}";      // une vraie feuille de style : Safari 9 oublie des éléments si on change les variables une à une
    if ($("fx").className === (t.fx || "none")) { return; }
    for (i = 0; i < n; i++) {
      z = 2 + (i * 7 % 5) / 1.5;
      h += '<i style="left:' + (i * 61 % 100) + "%;" + (t.fx === "rain" ? "" : "width:" + z + "px;height:" + z + "px;") + (t.fx === "stars" ? "top:" + (i * 37 % 97) + "%;" : "") +
        "-webkit-animation-duration:" + ({ rain: .9, stars: 2.5 }[t.fx] || 9) * (1 + (i * 3 % 7) / 7) + "s;-webkit-animation-delay:-" + (i * 1.7 % 9) + "s;animation-duration:" + ({ rain: .9, stars: 2.5 }[t.fx] || 9) * (1 + (i * 3 % 7) / 7) + "s;animation-delay:-" + (i * 1.7 % 9) + 's"></i>';
    }
    $("fx").innerHTML = h; $("fx").className = t.fx || "none";
  }
  function night(d) {
    var n = lay && lay.night, t = pad(d.getHours()) + ":" + pad(d.getMinutes()); if (!n) { return false; }
    return n.from <= n.to ? t >= n.from && t < n.to : t >= n.from || t < n.to;
  }

  // ---- Cartes créées dans le Studio
  var KIND = { note: ["NOTE", "amber"], weather: ["MÉTÉO", "cyan"], agenda: ["AGENDA", "indigo"], rss: ["ACTUS", "pink"], countdown: ["COMPTE À REBOURS", "purple"], command: ["COMMANDE", "green"], photo: ["", "teal"],
    procs: ["PROGRAMMES", "amber"], mixer: ["VOLUMES", "teal"], graph: ["COURBES", "cyan"], timer: ["MINUTEUR", "pink"], launcher: ["RACCOURCIS", "teal"], gauge: ["MESURE", "purple"] };
  var CURVE = { cpu: ["CPU", "--cyan", "%"], gpu: ["GPU", "--green", "%"], temp: ["TEMP", "--amber", "°"], ram: ["RAM", "--purple", "%"], net: ["RÉSEAU", "--teal", ""] };
  function make(cards) {
    var old = defs, i, c, el, k; defs = {};
    for (i = 0; i < cards.length; i++) {
      c = cards[i]; defs[c.id] = c; k = KIND[c.type]; if (!k) { continue; } el = $("k-" + c.id);
      if (el && old[c.id] && JSON.stringify(old[c.id]) === JSON.stringify(c)) { continue; }
      if (el) { el.parentNode.removeChild(el); }
      el = document.createElement("section"); el.id = "k-" + c.id;
      if (c.type === "gauge") { gauge(c.id, el, c.title || k[0], c.unit || "", k[1]); }
      else {
        el.className = "card panel " + k[1] + " k-" + c.type;
        el.innerHTML = "<h2>" + (esc(c.title || k[0]) || " ") + '<span class="end"></span></h2><div class="body" id="b-' + esc(c.id) + '"></div>';
      }
      $("store").appendChild(el);
      if (START[c.type]) { START[c.type](c, $("b-" + c.id)); }
    }
    for (i in old) { if (!defs[i] && $("k-" + i)) { $("k-" + i).parentNode.removeChild($("k-" + i)); delete extra[i]; } }
  }
  function fill(id) {
    var c = defs[id], d = extra[id], b = c && $("b-" + id); if (!c || d === undefined) { return; }
    if (c.type === "gauge") { d = d && d.v != null ? d.v : null; txt("s-" + id, d == null ? "--" : Math.abs(d) < 10 ? Math.round(d * 10) / 10 : Math.round(d)); ring("m-" + id, d == null ? 0 : 100 * d / (c.max || 100)); return; }
    if (!FILL[c.type]) { return; }
    if (d && d.todo) { b.innerHTML = '<div class="empty">' + esc(d.todo) + '<br>dans iPad Screen Studio</div>'; return; }
    if (!d || d.error) { b.innerHTML = '<div class="empty">Indisponible<br>nouvel essai bientôt</div>'; return; }
    FILL[c.type](c, d, b);
  }
  function none(s) { return '<div class="empty">' + s + "</div>"; }
  function sky(code, day) {      // codes météo de l'OMS
    var cloud = '<path d="M7 17a4 4 0 0 1 0-8 5 5 0 0 1 9.7 1.2A3.5 3.5 0 0 1 16.5 17z"/>';
    return '<svg viewBox="0 0 24 24">' + (code < 1 || code === 1 ? (day === false ? ICON.moon : ICON.sun) : code === 2 ? '<path d="M8 6.5a4 4 0 0 1 7-1M6 3.5L5 2.5M11 2V.8M16.5 3.5l1-1"/>' + cloud : code < 50 ? cloud + (code > 40 ? '<path d="M5 20.5h13"/>' : "") :
      cloud + (code > 94 ? '<path d="M12.5 13l-2.5 4h4l-2.5 4.5"/>' : (code > 70 && code < 78) || code === 85 || code === 86 ? '<path d="M8 20.5h.01M12 22h.01M16 20.5h.01M12 19.3h.01"/>' : '<path d="M8 19.5l-1 2.5M12 19.5l-1 2.5M16 19.5l-1 2.5"/>')) + "</svg>";
  }
  var FILL = {
    note: function (c, d, b) {
      var h = "", top = b.scrollTop; d.lines.forEach(function (l) {
        h += l.k === "todo" ? '<div class="it btn' + (l.done ? " done" : "") + '" role="button" data-cmd="k-' + esc(c.id) + "-" + l.n + '"><i class="chk"></i><span class="t">' + esc(l.t) + "</span></div>"
          : l.t ? '<div class="' + ({ head: "head", dot: "dot1" }[l.k] || "") + '">' + (l.k === "dot" ? "• " : "") + esc(l.t) + "</div>" : '<div class="gap"></div>';
      });
      b.innerHTML = h || none("Note vide"); b.scrollTop = top;
    },
    weather: function (c, d, b) {
      var h = '<div class="line now">' + sky(d.code, d.day) + "<b>" + d.temp + "°</b><span>hum. " + d.hum + " %<br>vent " + d.wind + " km/h</span></div>";
      d.days.forEach(function (x) { h += '<div class="line day"><span>' + esc(x.d) + "</span>" + sky(x.code) + "<em>" + (x.rain ? x.rain + " %" : "") + '</em><b class="end">' + x.max + "°</b><i>" + x.min + "°</i></div>"; });
      b.innerHTML = h;
    },
    agenda: function (c, d, b) {
      var h = "", day = ""; d.events.forEach(function (e) {
        if (e.day !== day) { day = e.day; h += '<div class="when">' + esc(day) + "</div>"; }
        h += '<div class="ev' + (e.now ? " nowon" : "") + '">' + esc(e.t) + "<small>" + (e.from ? esc(e.from) + " – " + esc(e.to) : "toute la journée") + (e.place ? " · " + esc(e.place) : "") + "</small></div>";
      });
      b.innerHTML = h || none("Rien de prévu");
    },
    rss: function (c, d, b) { b.innerHTML = d.items.map(function (t) { return '<div class="news">' + esc(t) + "</div>"; }).join("") || none("Aucun titre"); },
    command: function (c, d, b) { b.innerHTML = '<div class="out' + (c.big ? " big" : "") + '">' + esc(d.text) + "</div>"; },
    photo: function (c, d, b) { b.innerHTML = '<div class="pic" style="background-image:url(' + d.uri + ')"></div>'; },
    procs: function (c, d, b) { b.innerHTML = d.list.map(function (p) { return '<div class="line pr"><span>' + esc(p.n) + "</span><b>" + p.cpu + " %</b><em>" + (p.mb < 1000 ? p.mb + " Mo" : (p.mb / 1024).toFixed(1).replace(".", ",") + " Go") + "</em></div>"; }).join(""); },
    mixer: function (c, d, b) {
      var top = b.scrollTop; b.innerHTML = d.apps.map(function (a) {
        return '<div class="line mx' + (a.mute ? " muted" : "") + '"><span class="btn" role="button" data-cmd="' + a.id + '-mute">' + esc(a.n) + "</span><b>" + (a.mute ? "muet" : a.vol) + "</b>" + round(a.id + "-down", "Baisser", "M6 12h12") + round(a.id + "-up", "Monter", "M12 6v12M6 12h12") + "</div>";
      }).join("") || none("Aucune app ne fait de son"); b.scrollTop = top;
    }
  };
  var START = {      // cartes qui vivent sur l'iPad
    graph: function (c, b) {
      var h = '<div class="line legend">', p = "", list = c.curves && c.curves.length ? c.curves : ["cpu", "gpu", "temp"];
      list.forEach(function (k) { if (CURVE[k]) { h += '<span style="--k:var(' + CURVE[k][1] + ')">' + CURVE[k][0] + ' <b id="l-' + c.id + "-" + k + '"></b></span>'; p += '<path id="p-' + c.id + "-" + k + '" style="--k:var(' + CURVE[k][1] + ')" d=""/>'; } });
      b.innerHTML = h + '</div><div class="plot"><svg viewBox="0 0 100 100" preserveAspectRatio="none"><line x1="0" x2="100" y1="2" y2="2"/><line x1="0" x2="100" y1="50" y2="50"/><line x1="0" x2="100" y1="98" y2="98"/>' + p + "</svg></div>";
    },
    countdown: function (c, b) {
      var today = new Date(), out = [], h = ""; today.setHours(0, 0, 0, 0);
      (c.events || []).forEach(function (e) { var m = /^(\d{4})-(\d\d)-(\d\d)$/.exec(e.date); if (m) { out.push({ n: Math.round((new Date(+m[1], m[2] - 1, +m[3]) - today) / 864e5), t: e.label, d: +m[3] + " " + MONTHS[m[2] - 1] }); } });
      out = out.filter(function (e) { return e.n >= 0; }).sort(function (x, y) { return x.n - y.n; });
      out.forEach(function (e) { h += '<div class="line cd' + (out.length === 1 ? " solo" : "") + '"><b>' + (e.n ? "J-" + e.n : "Jour J") + "</b><span>" + esc(e.t) + "<small>" + e.d + "</small></span></div>"; });
      b.innerHTML = h || none("Aucune date à venir"); b._day = today.getTime();
    },
    launcher: function (c, b) {
      b.innerHTML = '<div class="vlist">' + (c.buttons || []).map(function (x) { return '<div class="vx btn" role="button" data-cmd="' + esc(x.id) + '">' + (x.kind === "app" ? '<span class="ico" style="background-image:url(' + esc(x.icon) + ')"></span>' : picto(x)) + "<span>" + esc(x.label) + "</span></div>"; }).join("") + "</div>";
    },
    timer: function (c, b) {
      var t = timers[c.id]; if (!t || t.work !== (c.work || 25) || t.rest !== (c.rest || 5)) { t = timers[c.id] = { work: c.work || 25, rest: c.rest || 5, phase: "work", left: (c.work || 25) * 60, end: 0, ring: 0 }; }
      b.innerHTML = '<div class="tm"><b id="tt-' + c.id + '"></b><span class="mut" id="tp-' + c.id + '"></span><div class="bar"><span id="tb-' + c.id + '"></span></div><div class="line">' + round("tm-" + c.id + "-reset", "Recommencer", "M20 12a8 8 0 1 1-2.5-5.8M20 3.5V8h-4.5") +
        '<div class="btn round big" role="button" aria-label="Démarrer ou pause" data-cmd="tm-' + c.id + '-go"><svg viewBox="0 0 24 24"><path id="ti-' + c.id + '" d=""/></svg></div>' + round("tm-" + c.id + "-skip", "Passer", "M6 6l8 6-8 6zM18 6v12") + "</div></div>";
      timerDraw(c.id);
    }
  };
  function graph(c, s) {
    var now = { cpu: s.cpu, gpu: s.gpu_pct, temp: s.temp_c, ram: s.ram_pct }, k;
    for (k in CURVE) { if ($("p-" + c.id + "-" + k)) { $("p-" + c.id + "-" + k).setAttribute("d", line(hist[k])); txt("l-" + c.id + "-" + k, k === "net" ? rate(s.net_down_kbs) : now[k] == null ? "--" : Math.round(now[k]) + CURVE[k][2]); } }
  }
  function timerDraw(id) {
    var t = timers[id], left = t.end ? Math.max(0, Math.round((t.end - Date.now()) / 1000)) : t.left, all = (t.phase === "work" ? t.work : t.rest) * 60; if (!$("tt-" + id)) { return; }
    txt("tt-" + id, mmss(left)); txt("tp-" + id, t.phase === "work" ? "Concentration" : "Pause"); wid("tb-" + id, 100 * (all - left) / all);
    $("ti-" + id).setAttribute("d", t.end ? "M7 5h3.5v14H7zM13.5 5H17v14h-3.5z" : "M8 5v14l11-7z"); mark($("k-" + id), "ring1", t.ring > Date.now());
  }
  function timerTap(id, what) {
    var t = timers[id]; if (!t) { return; } t.ring = 0;
    if (what === "go") { if (t.end) { t.left = Math.max(1, Math.round((t.end - Date.now()) / 1000)); t.end = 0; } else { t.end = Date.now() + t.left * 1000; } }
    else { if (what === "skip") { t.phase = t.phase === "work" ? "rest" : "work"; } t.end = 0; t.left = (t.phase === "work" ? t.work : t.rest) * 60; }
    timerDraw(id);
  }
  function timersTick(d) {
    var i, t; for (i in timers) {
      t = timers[i]; if (!defs[i]) { delete timers[i]; continue; }
      if (t.end && d >= t.end) { t.phase = t.phase === "work" ? "rest" : "work"; t.end = 0; t.left = (t.phase === "work" ? t.work : t.rest) * 60; t.ring = +d + 20000; }
      if (t.end || t.ring) { timerDraw(i); }
    }
    for (i in defs) { if (defs[i].type === "countdown" && $("b-" + i) && $("b-" + i)._day !== new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime()) { START.countdown(defs[i], $("b-" + i)); } }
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
      if (k.slice(0, 2) === "x-") { extra[k.slice(2)] = snap[k]; try { fill(k.slice(2)); } catch (x) { if (window.console) { console.error(k + " : " + x); } } continue; }
      if (!snap.hasOwnProperty(k) || !render[k]) { continue; }
      if (k === "quota") { render.quota(snap[k] || {}); continue; }
      if (k === "cube" && snap[k] && snap[k].off) { mark($("claude"), "withcube", false); continue; }
      if (snap[k] && snap[k].off) { if (FAIL[k]) { empty(FAIL[k], "Non configuré<br>voir iPad Screen Studio"); } continue; }
      if (snap[k] && snap[k].error) { if (FAIL[k]) { empty(FAIL[k], "Service injoignable<br>nouvel essai dans 30 s"); } continue; }
      try { render[k](snap[k]); } catch (e) { if (window.console) { console.error(k + " : " + e); } }
    }
  };

  // L'app native intercepte ipadcmd://<id> et transmet au PC.
  window.battery = function (pct, plugged) {      // appelée par l'app iPad, même sans PC
    var l = document.querySelectorAll(".bat"), i;      // carte Horloge et grande horloge
    for (i = 0; i < l.length; i++) {
      l[i].innerHTML = '<svg viewBox="0 0 26 12"><rect class="shell" x=".5" y=".5" width="22" height="11" rx="3"/><path d="M24 4v4q1.5-.5 1.5-2T24 4z"/><rect class="in" x="2" y="2" width="' + 19 * pct / 100 +
        '" height="8" rx="1.5"/>' + (plugged ? '<path class="plug" d="M13 1L7.5 7H11l-1 4 5.5-6H12z"/>' : "") + "</svg>" + pct + " %";
      mark(l[i], "plugged", plugged); mark(l[i], "low", !plugged && pct <= 20);
    }
  };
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
    var tm = /^tm-(.+)-(go|reset|skip)$/.exec(id); if (tm) { timerTap(tm[1], tm[2]); return; }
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
    x0 = e.touches[0].clientX; y0 = e.touches[0].clientY; swipe = e.touches.length === 1 && !inside(e.target, "covers") ? [x0, y0] : null;
    if (night(new Date()) && +$("dim").style.opacity) { sun = Date.now() + 20000; tick(); }      // la nuit, toucher rallume 20 s
    cur = target(e.target); if (!cur) { return; }
    mark(cur, "on", true);
  }, false);
  document.addEventListener("touchmove", function (e) {
    if (cur && Math.abs(e.touches[0].clientX - x0) + Math.abs(e.touches[0].clientY - y0) > 30) { mark(cur, "on", false); cur = null; }
  }, false);
  function inside(n, c) { while (n && n !== document) { if ((" " + n.className + " ").indexOf(" " + c + " ") >= 0) { return true; } n = n.parentNode; } return false; }
  document.addEventListener("touchend", function (e) {
    var t = e.changedTouches && e.changedTouches[0], dx = swipe && t ? t.clientX - swipe[0] : 0;      // glisser à l'horizontale : changer de page
    if (Math.abs(dx) > 110 && Math.abs(t.clientY - swipe[1]) < 70 && lay.pages.length > 1 && document.body.className.indexOf("huge") < 0) { swipe = null; if (cur) { mark(cur, "on", false); cur = null; } go(page + (dx < 0 ? 1 : -1)); return; }
    if (!cur) { return; }
    var el = cur; cur = null; e.preventDefault(); press(el);
    setTimeout(function () { mark(el, "on", false); }, 100);
  }, false);
  document.addEventListener("touchcancel", function () { if (cur) { mark(cur, "on", false); cur = null; } }, false);
  document.addEventListener("click", function (e) { var el = target(e.target); if (el) { press(el); } }, false);

  // Avant tout message du PC : la mise en page d'origine.
  for (var name in STAT) { var st = document.createElement("div"); st.id = "st-" + name; gauge(name, st, STAT[name][0], STAT[name][1], STAT[name][2]); $("store").appendChild(st); }
  render.layout({ pages: [{ id: "", name: "", deck: true, top: [{ id: "clock" }, { id: "media", size: 2 }], stats: [{ id: "cpu" }, { id: "ram" }, { id: "temp" }, { id: "disk" }, { id: "net" }],
    bottom: [{ id: "trams", size: 2 }, { id: "notion", size: 2 }, { id: "mail", size: 2 }, { id: "claude", size: 2 }] }], cards: [], clock: { seconds: true }, theme: { vars: {}, fx: "" }, night: null });

  (function loop() {      // sans PC : réveil toutes les 5 s au plus, à l'heure pile pour changer de minute
    tick(); setTimeout(loop, away ? Math.min(5000, 60050 - Date.now() % 60000) : 1000);
  })();
  if (window.__CABLE__) { send("battery"); send("refresh"); return; }
  // Navigateur (server.py) : lecture seule, sans boutons.
  ["layout", "stats", "weather", "transport", "notion", "mail", "quota"].forEach(function (k) {
    function get() {
      var x = new XMLHttpRequest(), o = {};
      x.onload = function () { try { o[k] = JSON.parse(x.responseText); } catch (e) { return; } window.applyData(o); };
      x.open("GET", "/api/" + k, true); x.send();
    }
    get(); setInterval(get, k === "stats" ? 3000 : 20000);
  });
})();
