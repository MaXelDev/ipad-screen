//! Aperçu de l'iPad : même calcul des tailles que sur l'iPad, vraies données si le dashboard tourne.
//! Toutes les positions sont en pixels de l'iPad (1024 × 768), `k` les ramène à la taille de la fenêtre.

use crate::{engine::Data, look::{self, Art, bold, cover, font, line, thin, wrapped}, model::{self, ROWS, s}, store::Settings};
use eframe::egui::{self, Align2, Color32, Pos2, Rect, Sense, Stroke, StrokeKind, Ui, Vec2, pos2, vec2};
use serde_json::{Value, json};

/// Couleurs du thème choisi.
struct Skin { bg: Color32, card: Color32, line: Color32, pill: Color32, text: Color32, muted: Color32, accent: Color32, on: Color32, round: f32 }

fn css(v: &Value, key: &str, other: Color32) -> Color32 {
    let t = s(v, key);
    if let Some(c) = model::hex(t) { return look::rgb(c) }
    let n: Vec<f32> = t.trim_start_matches("rgba(").trim_end_matches(')').split(',').filter_map(|x| x.trim().parse().ok()).collect();
    if let [r, g, b, a] = n[..] { Color32::from_rgba_unmultiplied(r as u8, g as u8, b as u8, (a * 255.0) as u8) } else { other }
}
impl Skin {
    fn new(v: &Value) -> Skin {
        let d = |r, g, b| Color32::from_rgb(r, g, b);
        Skin { bg: css(v, "--bg", d(6, 8, 12)), card: css(v, "--card", d(17, 22, 32)), line: css(v, "--line", d(29, 35, 48)), pill: css(v, "--pill", d(27, 33, 45)), text: css(v, "--tx", d(238, 242, 247)), muted: css(v, "--mut", d(141, 151, 169)),
            accent: css(v, "--teal", d(53, 214, 191)), on: css(v, "--on", d(5, 20, 15)), round: s(v, "--r").trim_end_matches("px").parse().unwrap_or(18.0) }
    }
}

#[derive(Clone, PartialEq, Debug)]
pub enum Drag {
    /// Depuis la palette : une carte fournie, ou un type de carte à créer.
    New(String),
    /// Une carte personnelle qui existe déjà (sur une autre page).
    Own(String),
    /// Une carte de cette page : (rangée, numéro).
    Card(String, usize),
}

/// Ce que l'utilisateur vient de faire dans l'aperçu.
pub enum Act { Select(String, usize), Clear, Drop(String, usize), Out, Deck }

struct Pen<'a> { ui: &'a Ui, p: egui::Painter, art: &'a mut Art, data: &'a Data, at: Pos2, k: f32, skin: Skin, set: &'a Settings }

impl Pen<'_> {
    fn pos(&self, x: f32, y: f32) -> Pos2 { self.at + vec2(x, y) * self.k }
    fn rect(&self, x: f32, y: f32, w: f32, h: f32) -> Rect { Rect::from_min_size(self.pos(x, y), vec2(w, h) * self.k) }
    fn t(&self, x: f32, y: f32, t: &str, size: f32, c: Color32, w: f32) { line(&self.p, self.pos(x, y), Align2::LEFT_TOP, t, font(size * self.k), c, w * self.k); }
    fn b(&self, x: f32, y: f32, t: &str, size: f32, c: Color32, w: f32) { line(&self.p, self.pos(x, y), Align2::LEFT_TOP, t, bold(size * self.k), c, w * self.k); }
    fn right(&self, x: f32, y: f32, t: &str, size: f32, c: Color32) { line(&self.p, self.pos(x, y), Align2::RIGHT_TOP, t, font(size * self.k), c, 400.0); }
    fn mid(&self, x: f32, y: f32, t: &str, size: f32, c: Color32) { line(&self.p, self.pos(x, y), Align2::CENTER_CENTER, t, font(size * self.k), c, 900.0); }
    fn icon(&self, name: &str, x: f32, y: f32, size: f32, c: Color32) { self.art.icon(self.ui, name, self.pos(x, y), size * self.k, c) }
    fn bar(&self, x: f32, y: f32, w: f32, h: f32, part: f32, c: Color32) {
        self.p.rect_filled(self.rect(x, y, w, h), h * self.k / 2.0, self.skin.pill);
        self.p.rect_filled(self.rect(x, y, w * part.clamp(0.0, 1.0), h), h * self.k / 2.0, c);
    }
    fn disc(&self, x: f32, y: f32, r: f32, c: Color32) { self.p.circle_filled(self.pos(x, y), r * self.k, c); }
    fn get(&self, key: &str) -> &Value { self.data.get(key).unwrap_or(&Value::Null) }
    fn arc(&self, x: f32, y: f32, r: f32, part: f32, c: Color32) {
        self.p.circle_stroke(self.pos(x, y), r * self.k, Stroke::new(6.0 * self.k, self.skin.pill));
        let n = (part.clamp(0.0, 1.0) * 48.0) as usize;
        let l = (0..=n).map(|i| { let a = i as f32 / 48.0 * std::f32::consts::TAU - std::f32::consts::FRAC_PI_2; self.pos(x + r * a.cos(), y + r * a.sin()) }).collect();
        if n > 0 { self.p.line(l, Stroke::new(6.0 * self.k, c)); }
    }

    /// Une carte et son contenu. `w`, `h` : sa taille sur l'iPad.
    fn card(&mut self, c: &Value, x: f32, y: f32, w: f32, h: f32) {
        let id = s(c, "id").to_string();
        let kind = model::kind_of(&self.set.layout, &id).to_string();
        let Some(info) = model::info(&kind) else { return };
        let r = self.rect(x, y, w, h);
        let round = self.skin.round * self.k;
        self.p.rect(r, round, self.skin.card, Stroke::new(1.0, self.skin.line), StrokeKind::Inside);
        let def = self.set.layout["cards"].as_array().and_then(|l| l.iter().find(|d| d["id"] == id.as_str())).cloned().unwrap_or(Value::Null);
        let color = model::hex(s(c, "color")).map(look::rgb).unwrap_or(if ["clock", "media", "games", "trams", "photo", "sounds", "mixer", "launcher", "net", "ping"].contains(&kind.as_str()) { self.skin.accent } else { look::hex(info.color) });
        let name = [s(c, "title"), s(&def, "title"), info.title].into_iter().find(|t| !t.is_empty()).unwrap_or("").to_uppercase();
        let old = self.p.clone(); self.p = old.with_clip_rect(r.shrink(1.0).intersect(old.clip_rect()));
        if info.gauge { self.gauge(&id, &kind, &def, &name, color, x, y, w) }
        else {
            match kind.as_str() {
                "clock" => self.clock(x, y, w, h), "media" => self.media(x, y, w, h), "photo" => self.photo(&id, r, round),
                _ => {}
            }
            if !["clock", "media"].contains(&kind.as_str()) { self.b(x + 16.0, y + 14.0, &name, 11.0, color, w - 32.0) }
            let (x, y, w, h) = (x + 16.0, y + 38.0, w - 32.0, h - 52.0);
            match kind.as_str() {
                "games" => self.games(x, y, w), "discord" => self.discord(x, y, w, h), "sounds" => self.sounds(x, y, w), "claude" => self.claude(x, y, w, h), "launcher" => self.launcher(&def, x, y, w), "graph" => self.graph(&def, x, y, w, h), "timer" => self.timer(&def, x, y, w),
                "clock" | "media" | "photo" => {}
                _ => self.lines(&kind, &id, &def, color, x, y, w, h),
            }
        }
        self.p = old;
    }

    fn clock(&self, x: f32, y: f32, w: f32, h: f32) {
        let (st, k) = (self.get("stats"), &self.skin);
        let (hh, mm, ss) = now(); let c = &self.set.layout["clock"];
        let hh = if c["h12"] == true { (hh + 11) % 12 + 1 } else { hh };
        self.disc(x + 24.0, y + 24.0, 4.0, if self.data.is_empty() { k.muted } else { Color32::from_rgb(127, 209, 174) });
        self.b(x + 36.0, y + 15.0, st["host"].as_str().unwrap_or("Mon PC"), 13.0, k.text, 150.0);
        let t = line(&self.p, self.pos(x + 18.0, y + 38.0), Align2::LEFT_TOP, &format!("{hh:02}"), thin(112.0 * self.k), k.text, 900.0) / self.k;
        let u = line(&self.p, self.pos(x + 20.0 + t, y + 30.0), Align2::LEFT_TOP, ":", thin(112.0 * self.k), k.accent, 900.0) / self.k;
        let v = line(&self.p, self.pos(x + 22.0 + t + u, y + 38.0), Align2::LEFT_TOP, &format!("{mm:02}"), thin(112.0 * self.k), k.text, 900.0) / self.k;
        if c["seconds"] != false { self.t(x + 30.0 + t + u + v, y + 64.0, &format!("{ss:02}"), 22.0, k.muted, 60.0) }
        self.t(x + 20.0, y + h - 36.0, &today(), 15.0, k.text, 230.0);
        let m = self.get("weather"); self.right(x + w - 20.0, y + h - 42.0, &m["temp"].as_f64().map_or("--°".into(), |t| format!("{t:.0}°")), 23.0, k.text);
    }

    fn media(&mut self, x: f32, y: f32, w: f32, h: f32) {
        let (np, art) = (self.get("now_playing").clone(), self.get("art")["uri"].as_str().unwrap_or("").to_string());
        let mut x0 = x + 20.0;
        if w >= 590.0 {
            let r = self.rect(x + 20.0, y + 20.0, 190.0, 190.0); self.p.rect_filled(r, 12.0 * self.k, self.skin.pill);
            if let Some(t) = self.art.picture(self.ui.ctx(), &art) { cover(&self.p, &t, r, 12.0 * self.k) } else { self.icon("music", x + 115.0, y + 115.0, 56.0, self.skin.muted) }
            x0 += 210.0;
        }
        let (k, w0) = (&self.skin, x + w - 20.0 - x0);
        self.b(x0, y + 20.0, &s(&np, "player").to_uppercase(), 11.0, k.muted, w0);
        self.b(x0, y + 38.0, np["title"].as_str().unwrap_or("Aucune lecture"), 25.0, k.text, w0);
        self.t(x0, y + 74.0, np["artist"].as_str().unwrap_or("Lance de la musique sur le PC"), 15.0, k.muted, w0);
        let part = np["pos"].as_f64().unwrap_or(0.0) / np["len"].as_f64().filter(|l| *l > 0.0).unwrap_or(1.0);
        if np.is_object() { self.bar(x0, y + 106.0, w0, 5.0, part as f32, k.text) }
        let cy = y + h.min(232.0) - 60.0;
        for (i, (icon, r)) in [("prev", 22.0), ("play", 27.0), ("next", 22.0)].into_iter().enumerate() {
            let cx = x0 + 22.0 + i as f32 * 56.0; self.disc(cx, cy, r, if i == 1 { k.accent } else { k.pill }); self.icon(icon, cx, cy, 24.0, if i == 1 { k.on } else { k.text });
        }
        if w >= 370.0 { let e = x + w - 20.0; for (dx, r, t) in [(22.0, 22.0, "+"), (137.0, 22.0, "–")] { self.disc(e - dx, cy, r, k.pill); self.mid(e - dx, cy, t, 22.0, k.text) } self.p.rect_filled(self.rect(e - 111.0, cy - 22.0, 62.0, 44.0), 22.0 * self.k, k.pill); self.mid(e - 80.0, cy, &self.get("volume")["pct"].as_i64().map_or("--".into(), |v| format!("{v} %")), 14.0, k.text) }
    }

    fn gauge(&self, id: &str, kind: &str, def: &Value, name: &str, color: Color32, x: f32, y: f32, w: f32) {
        let (st, k) = (self.get("stats"), &self.skin);
        if kind == "net" {
            self.b(x + 16.0, y + 17.0, name, 11.0, color, w - 32.0);
            let rate = |v: &Value| v.as_f64().map_or("--".into(), |v| if v < 1000.0 { format!("{v:.0} Ko") } else { format!("{:.1} Mo", v / 1024.0) });
            self.t(x + 16.0, y + 34.0, &format!("{} ↓  {} ↑", rate(&st["net_down_kbs"]), rate(&st["net_up_kbs"])), 21.0, k.text, w - 26.0); return
        }
        let (v, max, unit) = match kind {
            "cpu" => (&st["cpu"], 100.0, "%"), "ram" => (&st["ram_pct"], 100.0, "%"), "temp" => (&st["temp_c"], 100.0, "°C"), "gpu" => (&st["gpu_pct"], 100.0, "%"), "disk" => (&st["disk_pct"], 100.0, "%"), "battery" => (&st["battery"]["pct"], 100.0, "%"),
            "ping" => (&self.get("ping")["ms"], 200.0, "ms"), _ => (&self.data.get(&format!("x-{id}")).unwrap_or(&Value::Null)["v"], def["max"].as_f64().unwrap_or(100.0), s(def, "unit")),
        };
        let v = v.as_f64(); let slim = w < 140.0;
        let (cx, r, tx, size) = if slim { (29.0, 16.0, 58.0, 21.0) } else { (42.0, 23.0, 82.0, 25.0) };
        self.arc(x + cx, y + 41.0, r, (v.unwrap_or(0.0) / max) as f32, color);
        self.b(x + tx, y + 17.0, name, if slim { 10.0 } else { 11.0 }, color, w - tx - 4.0);
        let text = v.map_or("--".into(), |v| if v.abs() < 10.0 && kind == "gauge" { format!("{v:.1}") } else { format!("{v:.0}") });
        let n = line(&self.p, self.pos(x + tx, y + 31.0), Align2::LEFT_TOP, &text, font(size * self.k), k.text, w) / self.k;
        self.t(x + tx + n + 4.0, y + 43.0, unit, 13.0, k.muted, 40.0);
    }

    fn games(&mut self, x: f32, y: f32, w: f32) {
        let l = self.get("games").as_array().cloned().unwrap_or_default();
        if l.is_empty() { for i in 0..4 { let r = self.rect(x + i as f32 * 122.0, y, 110.0, 165.0); self.p.rect_filled(r, 12.0 * self.k, self.skin.pill); self.icon("gamepad", x + i as f32 * 122.0 + 55.0, y + 80.0, 44.0, self.skin.muted) } }
        for (i, g) in l.iter().enumerate().take((w / 122.0) as usize + 1) {
            let gx = x + i as f32 * 122.0; let r = self.rect(gx, y, 110.0, 165.0);
            game_cover(self.ui, &self.p, self.art, g, r, 12.0 * self.k, self.skin.pill);
            self.b(gx, y + 171.0, s(g, "label"), 13.0, self.skin.text, 110.0); self.t(gx, y + 189.0, s(g, "when"), 11.0, self.skin.muted, 110.0);
        }
    }

    fn empty(&self, x: f32, y: f32, w: f32, icon: &str, t: &str) {
        self.icon(icon, x + w / 2.0, y + 70.0, 42.0, self.skin.muted);
        for (i, l) in t.lines().enumerate() { self.mid(x + w / 2.0, y + 112.0 + i as f32 * 20.0, l, 14.0, self.skin.muted) }
    }

    fn discord(&self, x: f32, y: f32, w: f32, h: f32) {
        let (d, k) = (self.get("discord"), &self.skin); let r = &d["rpc"];
        if let Some(c) = r["channel"].as_str() {
            self.b(x, y, c, 16.0, k.text, w);
            for (i, u) in r["users"].as_array().into_iter().flatten().enumerate() { let y = y + 34.0 + i as f32 * 28.0; self.disc(x + 5.0, y + 8.0, 5.0, if u["talk"] == true { look::GREEN } else { k.pill }); self.t(x + 19.0, y - 1.0, s(u, "name"), 14.0, k.text, w - 20.0) }
        } else { self.empty(x, y - 10.0, w, "headphones", if d["open"] == false { "Discord est fermé" } else { "Pas en vocal" }) }
        for (i, icon) in ["mic", "headphones"].into_iter().enumerate() { self.disc(x + 20.0 + i as f32 * 47.0, y + h - 20.0, 20.0, k.pill); self.icon(icon, x + 20.0 + i as f32 * 47.0, y + h - 20.0, 22.0, k.text) }
    }

    fn claude(&self, x: f32, y: f32, w: f32, h: f32) {
        let (c, q, k) = (self.get("cube"), self.get("quota"), &self.skin); let mut y = y; let cube = c["name"].is_string();
        if cube { self.p.rect_filled(self.rect(x + 6.0, y + 4.0, 60.0, 60.0), 14.0 * self.k, look::hex("#6eb4f5")); self.disc(x + 26.0, y + 32.0, 5.0, k.bg); self.disc(x + 47.0, y + 32.0, 5.0, k.bg); self.b(x + 86.0, y + 8.0, s(c, "name"), 16.0, k.text, w - 86.0); self.t(x + 86.0, y + 30.0, s(c, "label"), 13.0, look::hex("#6eb4f5"), w - 86.0); y += 88.0 }
        let step = if cube { 64.0 } else { h / 2.0 };
        for (i, (key, name)) in [("session", "Session"), ("semaine", "Semaine")].into_iter().enumerate() {
            let (v, y) = (q[key]["used"].as_f64(), y + i as f32 * step + if cube { 0.0 } else { 26.0 });
            self.t(x, y, name, 14.0, k.text, 100.0); self.right(x + w, y - 2.0, &v.map_or("--".into(), |v| format!("{v:.0} %")), 16.0, k.text); self.bar(x, y + 24.0, w, 6.0, v.unwrap_or(0.0) as f32 / 100.0, look::hex("#a78bfa"));
        }
    }

    fn sounds(&mut self, x: f32, y: f32, w: f32) {
        let l: Vec<Value> = self.get("sounds")["list"].as_array().into_iter().flatten().map(|b| json!({"label": b["label"], "icon": "music"})).collect();
        if l.is_empty() { self.empty(x, y, w, "music", "Tes sons s'affichent quand\nle dashboard est lancé") } else { self.tiles(&l, x, y, w, 105.0) }
    }

    fn launcher(&mut self, def: &Value, x: f32, y: f32, w: f32) {
        let l = def["buttons"].as_array().cloned().unwrap_or_default();
        if l.is_empty() { return self.empty(x, y, w, "rocket", "Ajoute des boutons\ndans le panneau de droite") }
        self.tiles(&l, x, y, w, 111.0)
    }

    /// Grille de tuiles, `size` : leur largeur (la même que dans style.css).
    fn tiles(&mut self, l: &[Value], x: f32, y: f32, w: f32, size: f32) {
        let n = ((w + 12.0) / (size + 11.0)).floor().max(1.0) as usize;
        for (i, b) in l.iter().enumerate() {
            let (bx, by) = (x + (i % n) as f32 * (size + 11.0), y + (i / n) as f32 * 103.0);
            self.p.rect_filled(self.rect(bx, by, size, 92.0), 14.0 * self.k, self.skin.pill); self.button_face(b, bx, by, size, 92.0);
        }
    }

    /// Dessin d'un bouton : logo de l'app (donné par le dashboard) ou pictogramme et nom.
    fn button_face(&mut self, b: &Value, x: f32, y: f32, w: f32, h: f32) {
        let live = |l: &Value| l.as_array().and_then(|l| l.iter().find(|m| m["id"] == b["id"]).map(|m| s(m, "icon").to_string()));
        let logo = if b["kind"] == "app" { self.art.apps.get(s(b, "icon")).cloned().or_else(|| live(self.get("buttons"))).or_else(|| self.get("layout")["cards"].as_array().and_then(|l| l.iter().find_map(|c| live(&c["buttons"])))) } else { None };
        if b["kind"] == "app" {
            if let Some(t) = logo.and_then(|u| self.art.picture(self.ui.ctx(), &u)) { let r = Rect::from_center_size(self.pos(x + w / 2.0, y + h / 2.0), Vec2::splat(48.0 * self.k)); self.p.image(t.id(), r, Rect::from_min_max(pos2(0.0, 0.0), pos2(1.0, 1.0)), Color32::WHITE); return }
            self.mid(x + w / 2.0, y + h / 2.0, s(b, "label"), 13.0, self.skin.text); return
        }
        self.icon(s(b, "icon"), x + w / 2.0, y + h / 2.0 - 13.0, 32.0, model::hex(s(b, "color")).map(look::rgb).unwrap_or(self.skin.accent));
        line(&self.p, self.pos(x + w / 2.0, y + h / 2.0 + 21.0), Align2::CENTER_CENTER, s(b, "label"), bold(13.0 * self.k), self.skin.text, (w - 6.0) * self.k);
    }

    fn graph(&self, def: &Value, x: f32, y: f32, w: f32, h: f32) {
        let names = [("cpu", "CPU", "#56d6e6", 0.7), ("gpu", "GPU", "#7fd1ae", 1.3), ("temp", "TEMP", "#f5c451", 0.35), ("ram", "RAM", "#a78bfa", 0.2), ("net", "RÉSEAU", "#35d6bf", 2.0)];
        let mut lx = x;
        for (key, name, color, f) in names {
            if !def["curves"].as_array().is_some_and(|l| l.iter().any(|c| c == key)) { continue }
            self.b(lx, y, name, 12.0, look::hex(color), 80.0); lx += 62.0;
            let l = (0..=60).map(|i| { let t = i as f32 / 60.0; self.pos(x + t * w, y + 34.0 + (h - 40.0) * (0.55 - 0.18 * ((t * 9.0 * f).sin() + (t * 23.0 * f).cos() * 0.4) - 0.1 * f)) }).collect(); self.p.line(l, Stroke::new(2.0 * self.k, look::hex(color)));
        }
    }

    fn timer(&self, def: &Value, x: f32, y: f32, w: f32) {
        line(&self.p, self.pos(x + w / 2.0, y + 48.0), Align2::CENTER_CENTER, &format!("{}:00", def["work"].as_i64().unwrap_or(25)), thin(66.0 * self.k), self.skin.text, 900.0);
        self.mid(x + w / 2.0, y + 98.0, "Concentration", 14.0, self.skin.muted); self.bar(x + 24.0, y + 118.0, w - 48.0, 5.0, 0.0, self.skin.accent);
        for (dx, r, i) in [(-56.0, 22.0, "refresh"), (0.0, 27.0, "play"), (56.0, 22.0, "next")] { self.disc(x + w / 2.0 + dx, y + 164.0, r, if dx == 0.0 { self.skin.accent } else { self.skin.pill }); self.icon(i, x + w / 2.0 + dx, y + 164.0, 24.0, if dx == 0.0 { self.skin.on } else { self.skin.text }) }
    }

    fn photo(&mut self, id: &str, r: Rect, round: f32) {
        let uri = self.data.get(&format!("x-{id}")).map(|d| s(d, "uri").to_string()).unwrap_or_default();
        if let Some(t) = self.art.picture(self.ui.ctx(), &uri) { cover(&self.p, &t, r, round) } else { let c = (r.center() - self.at) / self.k; self.icon("image", c.x, c.y - 14.0, 52.0, self.skin.muted); self.mid(c.x, c.y + 30.0, "Choisis une image ou un dossier", 14.0, self.skin.muted) }
    }

    /// Cartes faites de lignes : mêmes informations que sur l'iPad, en plus simple.
    fn lines(&self, kind: &str, id: &str, def: &Value, color: Color32, x: f32, y: f32, w: f32, h: f32) {
        let (k, null) = (&self.skin, Value::Null); let own = self.data.get(&format!("x-{id}")).unwrap_or(&null);
        let arr = |v: &Value| v.as_array().cloned().unwrap_or_default(); let mut y0 = y; let end = y + h;
        let mut row = |left: &str, right: &str, small: &str, mark: Option<Color32>| {
            if y0 > end - 14.0 { return }
            let mut tx = x; if let Some(c) = mark { self.disc(x + 7.0, y0 + 9.0, 5.5, c); tx += 22.0 }
            let rw = if right.is_empty() { 0.0 } else { 74.0 };
            let hh = wrapped(&self.p, self.pos(tx, y0), left, font(14.0 * self.k), k.text, (x + w - tx - rw) * self.k, 3) / self.k;
            if rw > 0.0 { self.right(x + w, y0, right, 14.0, k.text) }
            if !small.is_empty() { self.t(tx, y0 + hh, small, 12.0, k.muted, w) }
            y0 += hh + if small.is_empty() { 13.0 } else { 28.0 };
        };
        match kind {
            "note" => for l in s(def, "text").lines() { let t = l.trim(); let todo = t.trim_start_matches("- "); if let Some(r) = todo.strip_prefix("[ ]").or(todo.strip_prefix("[]")) { row(r.trim(), "", "", Some(k.pill)) } else if let Some(r) = todo.strip_prefix("[x]").or(todo.strip_prefix("[X]")) { row(r.trim(), "", "", Some(look::GREEN)) } else if t.starts_with('#') { row(&t.trim_start_matches(['#', ' ']).to_uppercase(), "", "", Some(color)) } else if let Some(r) = t.strip_prefix("- ") { row(&format!("•  {r}"), "", "", None) } else { row(t, "", "", None) } },
            "weather" => if own["days"].is_array() { row(&format!("{}°, vent {} km/h", own["temp"], own["wind"]), "", "", Some(color)); for d in arr(&own["days"]) { row(s(&d, "d"), &format!("{}° / {}°", d["max"], d["min"]), "", None) } } else { self.empty(x, y, w, "cloud", "Prévisions") },
            "agenda" => { for e in arr(&own["events"]) { row(s(&e, "t"), "", &format!("{} {} {}", s(&e, "day"), s(&e, "from"), s(&e, "place")), Some(color)) } if own["events"].as_array().is_none_or(|l| l.is_empty()) { self.empty(x, y, w, "calendar", if own["events"].is_array() { "Rien de prévu" } else { "Colle le lien de\nton agenda (.ics)" }) } }
            "rss" => { for i in arr(&own["items"]) { row(i.as_str().unwrap_or(""), "", "", None) } if own["items"].is_null() { self.empty(x, y, w, "globe", "Titres des sites") } }
            "countdown" => { for (d, t) in countdown(def) { row(&t, &if d == 0 { "Jour J".into() } else { format!("J-{d}") }, "", Some(color)) } if countdown(def).is_empty() { self.empty(x, y, w, "star", "Ajoute une date") } }
            "command" => if own["text"].is_string() { wrapped(&self.p, self.pos(x, y), s(own, "text"), egui::FontId::monospace(if def["big"] == true { 40.0 } else { 13.0 } * self.k), k.text, w * self.k, 14); } else { self.empty(x, y, w, "terminal", "Écris ta commande") },
            "procs" => for p in arr(&own["list"]) { row(s(&p, "n"), &format!("{} %", p["cpu"]), "", None) },
            "mixer" => { for a in arr(&own["apps"]) { row(s(&a, "n"), &if a["mute"] == true { "muet".into() } else { format!("{} %", a["vol"]) }, "", None) } if own["apps"].as_array().is_none_or(|l| l.is_empty()) { self.empty(x, y, w, "music", "Aucune app\nne fait de son") } }
            "trams" => { for g in arr(&self.get("transport")["by_dir"]) { for d in arr(&g["deps"]) { row(s(&d, "dir"), &format!("{} min", d["min"]), "", Some(color)) } } if self.get("transport")["by_dir"].is_null() { self.empty(x, y, w, "pin", "À régler\ndans Services") } }
            "notion" => { for t in arr(&self.get("notion")["tasks"]) { row(s(&t, "title"), "", s(&t, "subject"), Some(if t["done"] == true { look::GREEN } else { k.pill })) } if self.get("notion")["tasks"].is_null() { self.empty(x, y, w, "check", "À régler\ndans Services") } }
            "mail" => { for m in arr(&self.get("mail")["urgent"]) { row(s(&m, "subject"), "", s(&m, "src"), None) } if self.get("mail")["urgent"].is_null() { self.empty(x, y, w, "mail", "À régler\ndans Services") } }
            _ => {}
        }
    }
}

/// Affiche d'un jeu, avec le logo du lanceur s'il y en a un.
pub fn game_cover(ui: &Ui, p: &egui::Painter, art: &mut Art, g: &Value, r: Rect, round: f32, back: Color32) {
    p.rect_filled(r, round, back);
    if let Some(t) = art.picture(ui.ctx(), s(g, "cover")) { cover(p, &t, r, round) }
    if let Some(t) = art.picture(ui.ctx(), s(g, "logo")) { p.image(t.id(), Rect::from_center_size(pos2(r.center().x, r.top() + r.height() * if s(g, "cover").is_empty() { 0.5 } else { 0.78 }), Vec2::splat(r.width() * 0.44)), Rect::from_min_max(pos2(0.0, 0.0), pos2(1.0, 1.0)), Color32::WHITE); }
}

// ---- Date et heure locales, sans bibliothèque : le dashboard donne le décalage, sinon UTC ----

pub fn civil(days: i64) -> (i64, u32, u32) {      // algorithme de Howard Hinnant
    let z = days + 719468; let era = z.div_euclid(146097); let doe = z.rem_euclid(146097); let yoe = (doe - doe / 1460 + doe / 36524 - doe / 146096) / 365;
    let doy = doe - (365 * yoe + yoe / 4 - yoe / 100); let mp = (5 * doy + 2) / 153; let m = if mp < 10 { mp + 3 } else { mp - 9 };
    (yoe + era * 400 + i64::from(m <= 2), m as u32, (doy - (153 * mp + 2) / 5 + 1) as u32)
}
pub fn days_of(y: i64, m: u32, d: u32) -> i64 { let y = if m <= 2 { y - 1 } else { y }; let era = y.div_euclid(400); let yoe = y.rem_euclid(400); let doy = (153 * (if m > 2 { m - 3 } else { m + 9 }) as i64 + 2) / 5 + d as i64 - 1; era * 146097 + yoe * 365 + yoe / 4 - yoe / 100 + doy - 719468 }

/// Secondes locales depuis 1970.
pub fn local() -> i64 {
    let t = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).map_or(0, |d| d.as_secs() as i64);
    t + offset()
}
#[cfg(windows)]
fn offset() -> i64 {
    // GetTimeZoneInformation : appel direct à Windows, pour ne pas ajouter une dépendance entière
    #[repr(C)] struct Zone { bias: i32, standard_name: [u16; 32], standard_date: [u16; 8], standard_bias: i32, daylight_name: [u16; 32], daylight_date: [u16; 8], daylight_bias: i32 }
    #[link(name = "kernel32")] unsafe extern "system" { fn GetTimeZoneInformation(z: *mut Zone) -> u32; }
    // SAFETY : la structure a la taille et l'ordre documentés, Windows ne fait que la remplir.
    unsafe { let mut z: Zone = std::mem::zeroed(); let r = GetTimeZoneInformation(&mut z); -60 * (z.bias + if r == 2 { z.daylight_bias } else { z.standard_bias }) as i64 }
}
#[cfg(not(windows))]
fn offset() -> i64 {
    static CACHE: std::sync::OnceLock<i64> = std::sync::OnceLock::new();
    *CACHE.get_or_init(|| {
        let t = std::process::Command::new("date").arg("+%z").output().ok().and_then(|o| String::from_utf8(o.stdout).ok()).unwrap_or_default();
        let n: i64 = t.trim().parse().unwrap_or(0); (n / 100 * 60 + n % 100) * 60
    })
}
fn now() -> (i64, i64, i64) { let t = local().rem_euclid(86400); (t / 3600, t / 60 % 60, t % 60) }
pub const MONTHS: [&str; 12] = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"];
fn today() -> String { let d = local().div_euclid(86400); let (_, m, j) = civil(d); format!("{} {j} {}", ["Jeudi", "Vendredi", "Samedi", "Dimanche", "Lundi", "Mardi", "Mercredi"][d.rem_euclid(7) as usize], MONTHS[m as usize - 1]) }

pub fn date(t: &str) -> Option<(i64, u32, u32)> { let mut p = t.split('-'); let d = (p.next()?.parse().ok()?, p.next()?.parse().ok()?, p.next()?.parse().ok()?); (civil(days_of(d.0, d.1, d.2)) == d).then_some(d) }
/// Dates à venir : (jours restants, nom).
pub fn countdown(def: &Value) -> Vec<(i64, String)> {
    let d = local().div_euclid(86400);
    let mut l: Vec<_> = def["events"].as_array().into_iter().flatten().filter_map(|e| { let (y, m, j) = date(s(e, "date"))?; Some((days_of(y, m, j) - d, s(e, "label").to_string())) }).filter(|e| e.0 >= 0).collect();
    l.sort(); l
}

/// Dessine l'iPad dans `area` et renvoie ce que l'utilisateur a fait. `drag` : carte en cours de déplacement.
pub fn show(ui: &mut Ui, area: Rect, art: &mut Art, data: &Data, set: &Settings, page: usize, sel: &Option<(String, usize)>, drag: &mut Option<Drag>, edit: bool) -> Vec<Act> {
    let edge = 34.0; let k = (area.width() / (1024.0 + 2.0 * edge + 46.0)).min(area.height() / (768.0 + 2.0 * edge));
    let body = Rect::from_center_size(area.center(), vec2(1024.0 + 2.0 * edge + 46.0, 768.0 + 2.0 * edge) * k);
    let at = body.min + Vec2::splat(edge) * k; let screen = Rect::from_min_size(at, vec2(1024.0, 768.0) * k);
    let mut acts = vec![];
    if edit { let r = ui.interact(body, ui.scope_id().with("ipad"), Sense::click()); if r.clicked() { acts.push(Act::Clear) } }
    // l'iPad 2, à l'horizontale
    let p = ui.painter().clone();
    for i in 0..5 { p.rect_filled(body.expand((14 - i * 3) as f32 * k), 52.0 * k, look::VIOLET.gamma_multiply(0.035)); }
    p.rect(body, 40.0 * k, Color32::from_rgb(8, 8, 11), Stroke::new(1.5, Color32::from_rgb(90, 84, 118)), StrokeKind::Inside);
    p.circle_stroke(pos2(body.right() - 40.0 * k, body.center().y), 20.0 * k, Stroke::new(1.5, Color32::from_rgb(52, 48, 70)));

    let skin = Skin::new(&set.layout["theme"]["vars"]); let empty = json!({});
    let pg = set.layout["pages"].get(page).unwrap_or(&empty);
    p.rect_filled(screen, 2.0, skin.bg);
    let inside = p.with_clip_rect(screen.intersect(p.clip_rect()));
    if let Some(t) = data.get("wall").and_then(|w| w.as_str()).filter(|_| !s(&set.layout["theme"], "wallpaper").is_empty()).and_then(|u| art.picture(ui.ctx(), u)) { cover(&inside, &t, screen, 0.0) }
    let mut pen = Pen { ui, p: inside, art, data, at, k, skin, set };

    let mut deck: Vec<Value> = set.buttons.as_array().into_iter().flatten().filter(|b| b["kind"] != "media" && b["pages"].as_array().is_none_or(|l| l.is_empty() || l.contains(&pg["id"]))).cloned().collect();
    if !model::WIN && set.config["second_screen"] != false { deck.push(json!({"id": "screen", "label": "2e écran", "kind": "cmd", "icon": "screen"})) }        // ajoutée par le dashboard sous GNOME
    let hs = model::heights(pg, pg["deck"] != false && !deck.is_empty());
    let pointer = ui.input(|i| i.pointer.hover_pos()); let mut y = 14.0; let mut target: Option<(String, usize, Rect)> = None; let mut picked = None;
    let moving = drag.as_ref().map(|d| match d { Drag::New(i) | Drag::Own(i) => i.clone(), Drag::Card(r, i) => s(&pg[r][*i], "id").to_string() });
    for (n, row) in ROWS.iter().enumerate() {
        let cards = pg[*row].as_array().cloned().unwrap_or_default();
        if hs[n] == 0.0 { continue }
        let mut x = 14.0; let ws = model::widths(row, &cards); let mut mark = None;
        for (i, (c, w)) in cards.iter().zip(&ws).enumerate() {
            let r = pen.rect(x, y, *w, hs[n]); let dragged = *drag == Some(Drag::Card(row.to_string(), i));
            if dragged { pen.p.set_opacity(0.3) }
            pen.card(c, x, y, *w, hs[n]);
            if dragged { pen.p.set_opacity(1.0) }
            if edit {
                let resp = ui.interact(r, ui.scope_id().with(("carte", row, i)), Sense::click_and_drag());
                if resp.hovered() && drag.is_none() { ui.ctx().set_cursor_icon(egui::CursorIcon::Grab); p.rect_stroke(r, pen.skin.round * k, Stroke::new(1.5, look::VIOLET.gamma_multiply(0.7)), StrokeKind::Inside); }
                if resp.clicked() { acts.push(Act::Select(row.to_string(), i)) }
                if resp.drag_started() { picked = Some(Drag::Card(row.to_string(), i)) }
                if sel.as_ref() == Some(&(row.to_string(), i)) { p.rect_stroke(r.expand(2.0), pen.skin.round * k + 2.0, Stroke::new(2.5, look::CYAN), StrokeKind::Inside); }
                if let Some(m) = pointer.filter(|m| r.expand2(vec2(6.0 * k, 0.0)).contains(*m)) { let after = m.x > r.center().x; mark = Some((i + usize::from(after), Rect::from_center_size(pos2(if after { r.right() + 6.0 * k } else { r.left() - 6.0 * k }, r.center().y), vec2(4.0, r.height())))) }
            }
            x += w + model::GAP;
        }
        if let (Some(id), Some((i, r))) = (&moving, mark) { if model::allowed(&set.layout, id, row) { target = Some((row.to_string(), i, r)) } }
        y += hs[n] + model::GAP;
    }
    if hs[3] > 0.0 {
        let (y, room) = (768.0 - 14.0 - 98.0, model::WIDTH - model::GAP * (deck.len() - 1) as f32); let all: f32 = deck.iter().map(|b| if b["kind"] == "app" { 1.0 } else { 1.35 }).sum(); let mut x = 14.0;
        let order = deck.iter().filter(|b| b["kind"] == "app").chain(deck.iter().filter(|b| b["kind"] != "app"));      // comme sur l'iPad : les logos d'abord
        for b in order { let w = room * if b["kind"] == "app" { 1.0 } else { 1.35 } / all; let r = pen.rect(x, y, w, 98.0); pen.p.rect(r, pen.skin.round * k, pen.skin.card, Stroke::new(1.0, pen.skin.line), StrokeKind::Inside); pen.button_face(b, x, y, w, 98.0); x += w + model::GAP }
        if edit { let r = pen.rect(14.0, y, model::WIDTH, 98.0); let resp = ui.interact(r, ui.scope_id().with("deck"), Sense::click()); if resp.hovered() && drag.is_none() { p.rect_stroke(r, pen.skin.round * k, Stroke::new(1.5, look::VIOLET.gamma_multiply(0.6)), StrokeKind::Inside); } if resp.on_hover_text("Régler les boutons").clicked() { acts.push(Act::Deck) } }
    }
    let count = set.layout["pages"].as_array().map_or(1, |l| l.len());
    if count > 1 { for i in 0..count { let x = 512.0 + (i as f32 - (count - 1) as f32 / 2.0) * 18.0; let on = i == page; pen.p.rect_filled(pen.rect(x - if on { 8.0 } else { 3.0 }, 757.0, if on { 16.0 } else { 6.0 }, 6.0), 3.0 * k, if on { pen.skin.accent } else { pen.skin.muted.gamma_multiply(0.5) }); } }

    // rangées absentes de la page : zones où déposer une première carte
    if let Some(id) = &moving {
        let gone: Vec<_> = ROWS.iter().enumerate().filter(|(n, r)| hs[*n] == 0.0 && model::allowed(&set.layout, id, r)).collect();
        for (i, (_, row)) in gone.iter().enumerate() {
            let r = pen.rect(212.0, 300.0 + i as f32 * 110.0, 600.0, 96.0); let on = pointer.is_some_and(|m| r.contains(m));
            p.rect(r, 18.0 * k, look::VIOLET.gamma_multiply(if on { 0.7 } else { 0.35 }), Stroke::new(2.0, look::CYAN), StrokeKind::Inside);
            p.text(r.center(), Align2::CENTER_CENTER, match **row { "top" => "Rangée du haut", "stats" => "Rangée des mesures", _ => "Rangée du bas" }, bold(24.0 * k), look::TEXT);
            if on { target = Some((row.to_string(), 0, Rect::NOTHING)) }
        }
        ui.ctx().set_cursor_icon(egui::CursorIcon::Grabbing);
        if let Some((_, _, r)) = &target { p.rect_filled(*r, 2.0, look::CYAN); }
        if ui.input(|i| i.pointer.any_released()) {
            if let Some((row, i, _)) = target { acts.push(Act::Drop(row, i)) } else if !pointer.is_some_and(|m| body.contains(m)) { acts.push(Act::Out) } else { *drag = None }
        }
    }
    if let Some(d) = picked { *drag = Some(d) }
    acts
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn dates() {
        assert_eq!((civil(0), days_of(1970, 1, 1), civil(days_of(2028, 2, 29))), ((1970, 1, 1), 0, (2028, 2, 29)));
        assert_eq!((date("2027-01-18"), date("2027-02-30"), date("x"), date("2027-13-01")), (Some((2027, 1, 18)), None, None, None));
        let (y, m, d) = civil(local().div_euclid(86400) + 3); let def = json!({"events": [{"date": format!("{y}-{m:02}-{d:02}"), "label": "A"}, {"date": "2001-01-01", "label": "passé"}]});
        assert_eq!(countdown(&def), [(3, "A".to_string())]);
    }
}
