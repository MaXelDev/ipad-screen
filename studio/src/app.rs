//! La fenêtre : menu à gauche, une section au milieu. Ici, la section « Disposition » ; les autres sont dans `panels.rs`.

use crate::{engine::Engine, look::{self, Art, CYAN, FIELD, GREEN, LINE, MUTED, RED, SIDE, TEXT, VIOLET, bold, font, primary}, model::{self, Action, CARDS, ROWS, TEMPLATES, s}, preview::{self, Act, Drag}, store::Store};
use eframe::egui::{self, Align2, Color32, Frame, Margin, RichText, ScrollArea, Sense, Stroke, StrokeKind, Ui, pos2, vec2};
use serde_json::{Value, json};
use std::{collections::HashMap, sync::Arc, time::{Duration, Instant}};

#[derive(Clone, Copy, PartialEq, Debug)]
pub enum Section { Layout, Buttons, Games, Sounds, Theme, Services, System }
pub const SECTIONS: &[(Section, &str, &str)] = &[(Section::Layout, "Disposition", "grid"), (Section::Buttons, "Boutons", "rocket"), (Section::Games, "Jeux", "gamepad"), (Section::Sounds, "Bruitages", "music"),
    (Section::Theme, "Thème", "star"), (Section::Services, "Services", "globe"), (Section::System, "Système", "gear")];

/// Fenêtre de choix ouverte : `key` dit qui a demandé, la réponse est rangée dans `picked`.
pub struct Picker { pub key: String, pub icons: bool, pub search: String }

pub struct Studio {
    pub store: Store,
    pub eng: Engine,
    pub art: Art,
    pub section: Section,
    pub page: usize,
    pub sel: Option<(String, usize)>,
    pub drag: Option<Drag>,
    pub picker: Option<Picker>,
    pub picked: HashMap<String, String>,
    /// Message en bas de la fenêtre : texte, erreur ou non, heure.
    pub toast: Option<(String, bool, Instant)>,
    pub apps: Vec<String>,
    pub asked_icons: bool,
    /// Dernière réponse de chaque tâche de l'assistant.
    pub answers: HashMap<String, Value>,
    /// Textes en cours de frappe qui ne sont pas des réglages (mots de passe, recherche de ville…).
    pub drafts: HashMap<String, String>,
    pub button: usize,
    pub follow: bool,
    /// Suppression à confirmer par un deuxième clic.
    pub sure: Option<(String, Instant)>,
    pub log: Option<(Instant, String)>,
}

impl Studio {
    pub fn new(ctx: &egui::Context, store: Store) -> Studio {
        look::install(ctx);
        let c = ctx.clone();
        let eng = Engine::start(store.home.clone(), store.dir.clone(), Arc::new(move || c.request_repaint()));
        Studio { store, eng, art: Art::default(), section: Section::Layout, page: 0, sel: None, drag: None, picker: None, picked: HashMap::new(), toast: None, apps: vec![], asked_icons: false, answers: HashMap::new(), drafts: HashMap::new(), button: 0, follow: true, sure: None, log: None }
    }

    pub fn say(&mut self, t: impl Into<String>) { self.toast = Some((t.into(), false, Instant::now())) }
    pub fn fail(&mut self, t: impl Into<String>) { self.toast = Some((t.into(), true, Instant::now())) }

    /// Demande une confirmation : vrai au deuxième clic, dans les 4 secondes.
    pub fn confirm(&mut self, ui: &mut Ui, id: &str, text: &str) -> bool {
        let armed = self.sure.as_ref().is_some_and(|(i, t)| i == id && t.elapsed() < Duration::from_secs(4));
        if !look::danger(ui, if armed { "Cliquer encore pour confirmer" } else { text }).clicked() { return false }
        self.sure = if armed { None } else { Some((id.into(), Instant::now())) };
        armed
    }

    /// Choix d'un fichier (ou d'un dossier si `kinds` est vide) ; le chemin arrive dans `picked`.
    pub fn browse(&self, key: &str, name: &str, kinds: &'static [&'static str]) {
        let name = name.to_string();
        self.eng.later(&format!("file:{key}"), move || {
            let d = rfd::FileDialog::new();
            let p = if kinds.is_empty() { d.pick_folder() } else if kinds == ["*"] { d.pick_file() } else { d.add_filter(name, kinds).pick_file() };
            p.map_or(Value::Null, |p| p.to_string_lossy().into_owned().into())
        });
    }
    pub fn take(&mut self, key: &str) -> Option<String> { self.picked.remove(key) }

    pub fn pick(&mut self, key: &str, icons: bool) {
        self.picker = Some(Picker { key: key.into(), icons, search: String::new() });
        if !icons && !self.asked_icons { self.asked_icons = true; self.eng.ask("apps", &["apps"], None); self.eng.ask("icons", &["icons"], None) }
    }

    fn receive(&mut self) {
        for (job, v) in self.eng.poll() {
            if let Some(key) = job.strip_prefix("file:") { if let Some(p) = v.as_str() { self.picked.insert(key.into(), p.into()); } continue }
            if let Some(e) = v["error"].as_str() { self.fail(e); if job == "apps" { self.asked_icons = false } self.answers.insert(job, v); continue }
            match job.as_str() {
                "apps" => self.apps = v.as_array().into_iter().flatten().filter_map(|a| a.as_str().map(String::from)).collect(),
                "icons" => if !s(&v, "png").is_empty() { self.art.apps.insert(s(&v, "name").into(), s(&v, "png").into()); },
                "secrets" => if let (Some(new), Some(Value::Object(old))) = (v.as_object(), self.answers.get_mut("secrets")) { old.extend(new.clone()) } else { self.answers.insert(job, v); },
                "secret-set" => { self.say("Enregistré dans le coffre-fort du système"); self.answers.remove("secrets"); self.store.now.config["secrets_changed"] = preview::local().into() }      // réglage modifié : le dashboard redemande tout
                "discord-link" => self.say("Discord est relié : ouvre-le et accepte la demande qui s'affiche"),
                "claude" => { if !s(&v, "note").is_empty() { let n = s(&v, "note").to_string(); self.say(n) } self.answers.insert(job, v); }
                _ => { self.answers.insert(job, v); }
            }
        }
    }

    fn sidebar(&mut self, ui: &mut Ui) {
        ui.add_space(6.0);
        let (r, _) = ui.allocate_exact_size(vec2(ui.available_width(), 58.0), Sense::hover());
        let p = ui.painter(); let c = r.left_center() + vec2(24.0, 0.0);
        for i in 0..4 { p.rect_filled(egui::Rect::from_center_size(c, vec2(42.0, 32.0)).expand((8 - 2 * i) as f32), 12.0, VIOLET.gamma_multiply(0.05)); }
        p.rect(egui::Rect::from_center_size(c, vec2(42.0, 32.0)), 7.0, look::BG, Stroke::new(1.8, VIOLET), StrokeKind::Inside);
        for (i, (h, col)) in [(8.0, CYAN), (15.0, VIOLET), (11.0, look::PINK)].into_iter().enumerate() { p.rect_filled(egui::Rect::from_min_max(pos2(c.x - 12.0 + i as f32 * 9.0, c.y + 9.0 - h), pos2(c.x - 6.0 + i as f32 * 9.0, c.y + 9.0)), 2.0, col); }
        p.text(c + vec2(34.0, -9.0), Align2::LEFT_CENTER, "iPad Screen", bold(17.0), TEXT); p.text(c + vec2(34.0, 11.0), Align2::LEFT_CENTER, "STUDIO", bold(11.0), CYAN);
        ui.add_space(12.0);
        for (sec, name, icon) in SECTIONS {
            if *sec == Section::Games && !model::WIN { continue }
            let on = self.section == *sec;
            let (r, resp) = ui.allocate_exact_size(vec2(ui.available_width(), 42.0), Sense::click());
            resp.widget_info(|| egui::WidgetInfo::selected(egui::Role::Button, true, on, *name));
            let t = ui.ctx().animate_bool(resp.id, on); let hot = resp.hovered() || resp.has_focus();
            ui.painter().rect_filled(r, 12.0, VIOLET.gamma_multiply(0.22 * t + if hot && !on { 0.08 } else { 0.0 }));
            ui.painter().rect_filled(egui::Rect::from_min_size(r.left_top() + vec2(0.0, 11.0), vec2(3.0 * t, 20.0)), 2.0, CYAN);
            self.art.icon(ui, icon, r.left_center() + vec2(24.0, 0.0), 20.0, if on { CYAN } else { MUTED });
            ui.painter().text(r.left_center() + vec2(46.0, 0.0), Align2::LEFT_CENTER, *name, if on { bold(14.5) } else { font(14.5) }, if on || hot { TEXT } else { MUTED });
            if resp.on_hover_cursor(egui::CursorIcon::PointingHand).clicked() { self.section = *sec }
        }
        ui.with_layout(egui::Layout::bottom_up(egui::Align::Min), |ui| {
            ui.add_space(6.0);
            let (dot, t, small) = self.status();
            ui.horizontal(|ui| {
                let (undo, redo) = (self.store.can_undo(), self.store.can_redo());
                if ui.add_enabled_ui(undo, |ui| self.art.button(ui, "undo", "Annuler (Ctrl+Z)", TEXT)).inner.clicked() { self.store.undo(); self.eng.press("reload") }
                if ui.add_enabled_ui(redo, |ui| self.art.button(ui, "redo", "Rétablir (Ctrl+Y)", TEXT)).inner.clicked() { self.store.redo(); self.eng.press("reload") }
                ui.label(RichText::new(if self.store.pending() { "Enregistrement…" } else { "Enregistré" }).size(12.0).color(MUTED));
            });
            ui.add_space(4.0);
            let (r, _) = ui.allocate_exact_size(vec2(ui.available_width(), if self.eng.on { 96.0 } else { 134.0 }), Sense::hover());
            ui.painter().rect_filled(r, 12.0, FIELD);
            ui.scope_builder(egui::UiBuilder::new().max_rect(r.shrink(12.0)).layout(egui::Layout::top_down(egui::Align::Min)), |ui| {
                ui.horizontal(|ui| { let (r, _) = ui.allocate_exact_size(vec2(10.0, 16.0), Sense::hover()); ui.painter().circle_filled(r.center(), 4.5, dot); ui.label(RichText::new(t).font(bold(13.0))); });
                look::small(ui, &small);
                if !self.eng.on && primary(ui, "Lancer").clicked() { self.engine("start") }
            });
        });
    }

    pub fn engine(&mut self, what: &str) { self.eng.ask("engine", &["engine", what], None); self.say(match what { "stop" => "Arrêt du dashboard…", "start" => "Lancement du dashboard…", _ => "Redémarrage du dashboard…" }) }

    pub fn status(&self) -> (Color32, &'static str, String) {
        let e = self.eng.data.get("engine").unwrap_or(&Value::Null);
        if !self.eng.on { (RED, "Dashboard arrêté", "Tes réglages sont quand même gardés.".into()) }
        else if e["ipad"] == true { (GREEN, "iPad connecté", "Les changements s'affichent tout de suite.".into()) }
        else { (look::AMBER, "iPad absent", s(e, "why").to_string()) }
    }

    // ---- Disposition ----

    fn go(&mut self, page: usize) { self.page = page; self.sel = None; if self.follow { self.eng.press(&format!("page-{}", page + 1)) } }

    fn layout_section(&mut self, ui: &mut Ui) {
        let full = ui.available_rect_before_wrap();
        let (left, right) = (196.0, 292.0);
        let side = |r: egui::Rect| egui::UiBuilder::new().max_rect(r);
        ui.scope_builder(side(egui::Rect::from_min_size(full.min, vec2(left, full.height()))), |ui| self.palette(ui));
        let mid = egui::Rect::from_min_max(full.min + vec2(left + 14.0, 0.0), full.max - vec2(right + 14.0, 0.0));
        ui.scope_builder(side(mid), |ui| {
            let (mut pages, count) = (vec![], self.store.now.layout["pages"].as_array().map_or(0, |l| l.len()));
            for p in self.store.now.layout["pages"].as_array().into_iter().flatten() { pages.push((s(p, "name").to_string(), p["auto"] == "game")) }
            ui.horizontal_wrapped(|ui| {
                for (i, (name, auto)) in pages.iter().enumerate() {
                    let on = i == self.page;
                    let b = egui::Button::new(RichText::new(if *auto { format!("{name}  ·  auto") } else { name.clone() }).font(bold(13.5)).color(if on { TEXT } else { MUTED })).fill(if on { VIOLET.gamma_multiply(0.35) } else { FIELD }).stroke(Stroke::new(1.0, if on { VIOLET } else { LINE })).corner_radius(20);
                    if ui.add(b).clicked() { self.go(i) }
                }
                if count < 9 {
                    ui.menu_button(RichText::new("+ Page").font(bold(13.5)).color(CYAN), |ui| {
                        ui.set_min_width(290.0);
                        for t in TEMPLATES.iter().filter(|t| model::offered(t)) { if ui.add(egui::Button::new(RichText::new(t.0).font(bold(14.0))).right_text(RichText::new(t.1).size(11.5).color(MUTED)).min_size(vec2(280.0, 0.0)).wrap_mode(egui::TextWrapMode::Extend)).clicked() { let n = model::add_page(&mut self.store.now.layout, t); self.store.save(); self.eng.press("reload"); self.go(n); ui.close() } }
                    });
                }
            });
            let mut area = ui.available_rect_before_wrap(); area.max.y -= 26.0; area.min.y += 6.0;
            let acts = preview::show(ui, area, &mut self.art, &self.eng.data, &self.store.now, self.page, &self.sel, &mut self.drag, true);
            for a in acts { self.act(a) }
            ui.painter().text(pos2(area.center().x, area.bottom() + 14.0), Align2::CENTER_CENTER, "Glisse les cartes pour les placer. Sors-en une de l'iPad pour l'enlever.", font(12.5), MUTED);
        });
        let r = egui::Rect::from_min_max(pos2(full.right() - right, full.top()), full.max);
        ui.scope_builder(side(r), |ui| {
            ui.painter().rect(r, 16.0, look::CARD, Stroke::new(1.0, LINE), StrokeKind::Inside);
            let inner = r.shrink(16.0);
            ui.scope_builder(side(inner), |ui| ScrollArea::vertical().auto_shrink(false).show(ui, |ui| { ui.set_max_width(inner.width() - 6.0); self.inspector(ui) }));
        });
        if let (Some(d), Some(m)) = (&self.drag, ui.input(|i| i.pointer.hover_pos())) {
            let id = match d { Drag::New(i) | Drag::Own(i) => i.clone(), Drag::Card(r, i) => s(&self.store.now.layout["pages"][self.page][r][*i], "id").to_string() };
            if let Some(c) = model::info(model::kind_of(&self.store.now.layout, &id)) {
                let p = ui.ctx().layer_painter(egui::LayerId::new(egui::Order::Tooltip, ui.scope_id().with("drag"))); let r = egui::Rect::from_min_size(m + vec2(14.0, 10.0), vec2(150.0, 36.0));
                p.rect(r, 11.0, look::CARD, Stroke::new(1.5, look::hex(c.color)), StrokeKind::Inside); p.text(r.center(), Align2::CENTER_CENTER, c.name, bold(13.5), TEXT);
            }
        }
    }

    pub fn act(&mut self, a: Act) {
        match a {
            Act::Select(r, i) => self.sel = Some((r, i)),
            Act::Clear => self.sel = None,
            Act::Deck => self.section = Section::Buttons,
            Act::Out => if let Some(Drag::Card(r, i)) = self.drag.take() { self.remove(&r, i) },
            Act::Drop(row, at) => if let Some(d) = self.drag.take() { self.drop_at(d, &row, at) },
        }
    }

    pub fn remove(&mut self, row: &str, i: usize) {
        let l = model::list(&mut self.store.now.layout["pages"][self.page], row);
        if i < l.len() { l.remove(i); }
        self.sel = None;
    }

    pub fn drop_at(&mut self, d: Drag, row: &str, at: usize) {
        let mut l = self.store.now.layout.clone();
        let (id, from) = match &d {
            Drag::New(k) if model::info(k).is_some_and(|c| c.custom) => (model::add_card(&mut l, k), None),
            Drag::New(i) | Drag::Own(i) => (i.clone(), None),
            Drag::Card(r, i) => (s(&l["pages"][self.page][r][*i], "id").to_string(), Some((r.as_str(), *i))),
        };
        match model::put(&mut l, self.page, &id, from, row, at) { Ok(p) => { self.store.now.layout = l; self.sel = Some(p) } Err(e) => self.fail(e) }
    }

    /// Clic dans la palette : à la première place libre.
    fn add(&mut self, d: Drag) {
        let kind = match &d { Drag::New(i) | Drag::Own(i) => model::kind_of(&self.store.now.layout, i).to_string(), _ => return };
        let gauge = model::info(&kind).is_some_and(|c| c.gauge);
        for row in if gauge { &["stats"][..] } else { &["bottom", "top"][..] } { self.toast = None; self.drop_at(d.clone(), row, 99); if self.toast.is_none() { return } }
    }

    fn palette(&mut self, ui: &mut Ui) {
        let here: Vec<String> = ROWS.iter().flat_map(|r| self.store.now.layout["pages"][self.page][*r].as_array().into_iter().flatten()).map(|c| s(c, "id").to_string()).collect();
        let own: Vec<(String, String, String)> = self.store.now.layout["cards"].as_array().into_iter().flatten().filter(|c| !here.iter().any(|h| *h == s(c, "id"))).map(|c| (s(c, "id").into(), s(c, "type").into(), s(c, "title").into())).collect();
        ScrollArea::vertical().id_salt("palette").auto_shrink(false).show(ui, |ui| {
            ui.set_max_width(184.0); ui.spacing_mut().item_spacing.y = 5.0;
            for (title, test) in [("CARTES", (|c| !c.custom && !c.gauge) as fn(&model::Card) -> bool), ("À CRÉER", |c| c.custom && !c.gauge), ("MESURES", |c| c.gauge)] {
                ui.add_space(3.0); ui.label(RichText::new(title).font(bold(11.0)).color(MUTED));
                for c in CARDS.iter().filter(|c| test(c) && (model::WIN || !c.windows_only)) { self.chip(ui, Drag::New(c.kind.into()), c, c.name, !c.custom && here.iter().any(|h| h == c.kind)) }
            }
            if !own.is_empty() {
                ui.add_space(3.0); ui.label(RichText::new("PAS SUR CETTE PAGE").font(bold(11.0)).color(MUTED));
                for (id, kind, title) in &own {
                    let Some(c) = model::info(kind) else { continue };
                    ui.horizontal(|ui| {
                        ui.scope(|ui| { ui.set_max_width(144.0); self.chip(ui, Drag::Own(id.clone()), c, if title.is_empty() { id } else { title }, false) });
                        if !model::placed(&self.store.now.layout, id) && self.art.button(ui, "trash", "Supprimer pour de bon", RED).clicked() { model::list(&mut self.store.now.layout, "cards").retain(|c| c["id"] != id.as_str()) }
                    });
                }
            }
        });
    }

    fn chip(&mut self, ui: &mut Ui, d: Drag, c: &model::Card, name: &str, used: bool) {
        let (r, resp) = ui.allocate_exact_size(vec2(ui.available_width(), 36.0), if used { Sense::hover() } else { Sense::click_and_drag() });
        let col = look::hex(c.color).gamma_multiply(if used { 0.35 } else { 1.0 });
        resp.widget_info(|| egui::WidgetInfo::labeled(egui::Role::Button, !used, name));
        ui.painter().rect(r, 11.0, if resp.hovered() && !used { FIELD } else { look::CARD }, Stroke::new(1.0, if resp.hovered() && !used { col } else { LINE }), StrokeKind::Inside);
        self.art.icon(ui, c.icon, r.left_center() + vec2(20.0, 0.0), 18.0, col);
        look::line(ui.painter(), r.left_center() + vec2(38.0, 0.0), Align2::LEFT_CENTER, name, font(13.5), if used { MUTED.gamma_multiply(0.6) } else { TEXT }, r.width() - 46.0);
        let resp = resp.on_hover_text(if used { "Déjà sur cette page" } else { c.about });
        if resp.hovered() && !used && self.drag.is_none() { ui.ctx().set_cursor_icon(egui::CursorIcon::Grab) }
        if resp.drag_started() { self.drag = Some(d) } else if resp.clicked() { self.add(d) }
    }

    fn inspector(&mut self, ui: &mut Ui) {
        ui.spacing_mut().slider_width = 130.0;
        let Some((row, i)) = self.sel.clone().filter(|(r, i)| self.store.now.layout["pages"][self.page][r].get(*i).is_some()) else { return self.page_inspector(ui) };
        let mut c = self.store.now.layout["pages"][self.page][&row][i].clone(); let before = c.clone(); let id = s(&c, "id").to_string();
        let Some(info) = model::info(model::kind_of(&self.store.now.layout, &id)) else { return };
        ui.horizontal(|ui| {
            let (r, _) = ui.allocate_exact_size(vec2(34.0, 34.0), Sense::hover()); ui.painter().rect_filled(r, 10.0, look::hex(info.color).gamma_multiply(0.18)); self.art.icon(ui, info.icon, r.center(), 20.0, look::hex(info.color));
            ui.label(RichText::new(info.name).font(bold(18.0)));
        });
        look::small(ui, info.about);
        if !info.gauge && id != "clock" { look::label(ui, "TAILLE"); let mut n = c["size"].as_u64().unwrap_or(2); if look::choices(ui, &mut n, &[(1, "Petite"), (2, "Moyenne"), (3, "Large")]) { c["size"] = n.into() } }
        if !matches!(info.kind, "clock" | "media") { look::label(ui, "TITRE"); look::text(ui, &mut c, "title", if info.title.is_empty() { "Sans titre" } else { info.title }); if s(&c, "title").is_empty() { model::remove(&mut c, "title") } }
        look::label(ui, "COULEUR"); look::color(ui, &mut c, "color", info.color, "Couleur de la carte");
        if c != before {
            let old = self.store.now.layout["pages"][self.page].clone();
            self.store.now.layout["pages"][self.page][&row][i] = c;
            if !model::fits(&row, self.store.now.layout["pages"][self.page][&row].as_array().unwrap()) { self.store.now.layout["pages"][self.page] = old; self.fail("Pas assez de place dans cette rangée") }
        }
        if info.custom {
            if let Some(mut def) = model::card_mut(&mut self.store.now.layout, &id).map(|c| c.clone()) { let old = def.clone(); ui.add_space(6.0); self.options(ui, info.kind, &id, &mut def); if def != old { if let Some(c) = model::card_mut(&mut self.store.now.layout, &id) { *c = def } } }
        }
        match info.kind { "games" if look::plain(ui, "Régler mes jeux").clicked() => self.section = Section::Games, "sounds" if look::plain(ui, "Ajouter mes sons").clicked() => self.section = Section::Sounds, "discord" | "trams" | "notion" | "mail" | "claude" if look::plain(ui, "Régler ce service").clicked() => self.section = Section::Services, _ => {} }
        ui.add_space(12.0);
        ui.horizontal(|ui| {
            let n = self.store.now.layout["pages"][self.page][&row].as_array().map_or(0, |l| l.len()); let l = model::list(&mut self.store.now.layout["pages"][self.page], &row);
            if ui.add_enabled_ui(i > 0, |ui| self.art.button(ui, "left", "Vers la gauche", TEXT)).inner.clicked() { l.swap(i, i - 1); self.sel = Some((row.clone(), i - 1)) }
            if ui.add_enabled_ui(i + 1 < n, |ui| self.art.button(ui, "right", "Vers la droite", TEXT)).inner.clicked() { l.swap(i, i + 1); self.sel = Some((row.clone(), i + 1)) }
            if look::danger(ui, "Enlever de la page").clicked() { self.remove(&row, i) }
        });
        if info.custom { look::small(ui, "Une carte enlevée garde ses réglages : tu la retrouves en bas de la liste de gauche."); }
    }

    fn page_inspector(&mut self, ui: &mut Ui) {
        let n = self.store.now.layout["pages"].as_array().map_or(0, |l| l.len());
        ui.label(RichText::new("Page").font(bold(18.0))); look::small(ui, "Clique sur une carte pour la régler. Sur l'iPad, on change de page en glissant le doigt.");
        let mut p = self.store.now.layout["pages"][self.page].clone(); let old = p.clone();
        look::label(ui, "NOM"); look::text(ui, &mut p, "name", "Nom de la page");
        ui.add_space(6.0);
        let mut auto = p["auto"] == "game"; if model::WIN && look::toggle(ui, &mut auto, "S'ouvre toute seule en jeu").changed() { p["auto"] = if auto { "game" } else { "" }.into() }
        look::switch(ui, &mut p, "deck", true, "Afficher les boutons en bas");
        if p != old { self.store.now.layout["pages"][self.page] = p; if auto { let me = self.page; for (i, q) in model::list(&mut self.store.now.layout, "pages").iter_mut().enumerate() { if i != me && q["auto"] == "game" { q["auto"] = "".into() } } } }
        ui.add_space(8.0);
        ui.horizontal(|ui| {
            let at = self.page;
            if ui.add_enabled_ui(at > 0, |ui| self.art.button(ui, "left", "Avancer la page", TEXT)).inner.clicked() { model::list(&mut self.store.now.layout, "pages").swap(at, at - 1); self.page -= 1 }
            if ui.add_enabled_ui(at + 1 < n, |ui| self.art.button(ui, "right", "Reculer la page", TEXT)).inner.clicked() { model::list(&mut self.store.now.layout, "pages").swap(at, at + 1); self.page += 1 }
            if ui.add_enabled_ui(n < 9, |ui| self.art.button(ui, "copy", "Dupliquer", TEXT)).inner.clicked() {
                let l = model::list(&mut self.store.now.layout, "pages"); let mut c = l[at].clone();
                c["id"] = model::free_id(s(&c, "id"), |i| l.iter().any(|p| p["id"] == i)).into(); c["name"] = format!("{} (copie)", s(&c, "name")).into(); c["auto"] = "".into(); l.insert(at + 1, c); self.page += 1;
            }
        });
        if n > 1 && self.confirm(ui, "page", "Supprimer la page") { model::list(&mut self.store.now.layout, "pages").remove(self.page); self.page = self.page.min(n - 2) }
        ui.add_space(8.0); look::toggle(ui, &mut self.follow, "L'iPad suit la page affichée ici");
    }

    /// Réglages propres à chaque type de carte.
    fn options(&mut self, ui: &mut Ui, kind: &str, id: &str, c: &mut Value) {
        match kind {
            "note" => { look::label(ui, "TEXTE"); look::long_text(ui, c, "text", "Écris ici…", 9); look::small(ui, "« [ ] » : case à cocher sur l'iPad.  « # » : titre.  « - » : liste."); }
            "agenda" => {
                look::label(ui, "LIEN DE L'AGENDA (.ics)"); self.secret(ui, &format!("ics-{id}"), "Colle le lien ici");
                look::small(ui, "Google Agenda : Paramètres de l'agenda → « Adresse secrète au format iCal ». ADE, Outlook et iCloud en donnent un aussi. Il vaut un mot de passe : il est gardé dans le coffre-fort du système.");
                look::label(ui, "JOURS AFFICHÉS"); look::number(ui, c, "days", 1.0..=30.0, 7.0, " j");
            }
            "weather" => { look::small(ui, "Utilise la ville choisie dans Services, ou une autre :"); if let Some(p) = self.city(ui, id) { c["latitude"] = p["latitude"].clone(); c["longitude"] = p["longitude"].clone(); c["title"] = s(&p, "name").split(',').next().unwrap_or("").into() } }
            "rss" => {
                look::label(ui, "ADRESSES (4 AU PLUS)"); look::long_text(ui, c, "url", "https://…", 3);
                for (n, u) in [("Le Monde", "https://www.lemonde.fr/rss/une.xml"), ("Numerama", "https://www.numerama.com/feed/"), ("Korben", "https://korben.info/feed"), ("L'Équipe", "https://dwh.lequipe.fr/api/edito/rss?path=/")] {
                    if ui.add(egui::Button::new(RichText::new(format!("+ {n}")).size(12.5).color(CYAN)).fill(FIELD)).clicked() && !s(c, "url").contains(u) { c["url"] = format!("{}\n{u}", s(c, "url")).trim().into() }
                }
            }
            "countdown" => self.dates(ui, c),
            "command" | "gauge" => {
                look::label(ui, "COMMANDE"); look::long_text(ui, c, "cmd", if model::WIN { "powershell -c \"Get-Date\"" } else { "uptime -p" }, 2);
                if kind == "gauge" { look::small(ui, "Elle doit afficher un nombre."); ui.horizontal(|ui| { ui.label("Unité"); ui.scope(|ui| { ui.set_max_width(70.0); look::text(ui, c, "unit", "%"); }); }); look::label(ui, "MAXIMUM"); let mut m = c["max"].as_f64().unwrap_or(100.0); if ui.add(egui::DragValue::new(&mut m).range(0.1..=1e9)).changed() { c["max"] = json!(m) } }
                else { look::switch(ui, c, "big", false, "En grand"); }
                look::label(ui, "TOUTES LES"); look::number(ui, c, "every", 2.0..=600.0, 60.0, " s"); look::small(ui, "Elle s'exécute avec tes droits, sur ce PC. L'iPad n'en reçoit que le résultat.");
            }
            "photo" => {
                look::label(ui, "IMAGE OU DOSSIER"); look::text(ui, c, "path", "Chemin");
                let k = format!("photo-{id}"); ui.horizontal(|ui| { if look::plain(ui, "Une image").clicked() { self.browse(&k, "Images", IMAGES) } if look::plain(ui, "Un dossier").clicked() { self.browse(&k, "", &[]) } });
                if let Some(p) = self.take(&k) { c["path"] = p.into() }
                look::label(ui, "CHANGER TOUTES LES"); look::number(ui, c, "every", 1.0..=120.0, 5.0, " min"); look::switch(ui, c, "shuffle", false, "Dans le désordre");
            }
            "graph" => { look::label(ui, "COURBES"); for (k, n) in [("cpu", "CPU"), ("gpu", "GPU"), ("temp", "Température"), ("ram", "RAM"), ("net", "Réseau")] { let l = model::list(c, "curves"); let mut on = l.iter().any(|x| x == k); if look::toggle(ui, &mut on, n).changed() { if on { l.push(k.into()) } else { l.retain(|x| x != k) } } } }
            "timer" => { look::label(ui, "TRAVAIL"); look::number(ui, c, "work", 5.0..=90.0, 25.0, " min"); look::label(ui, "PAUSE"); look::number(ui, c, "rest", 1.0..=30.0, 5.0, " min"); }
            "launcher" => {
                look::label(ui, "BOUTONS"); let mut l = c["buttons"].as_array().cloned().unwrap_or_default(); let mut open = self.drafts.get("launcher").and_then(|t| t.parse().ok()).unwrap_or(0usize);
                self.buttons(ui, &mut l, &mut open, true); self.drafts.insert("launcher".into(), open.to_string()); if c["buttons"].as_array() != Some(&l) { c["buttons"] = l.into() }
            }
            "procs" => { look::small(ui, "Rien à régler : les programmes qui utilisent le plus le processeur."); }
            "mixer" => { look::small(ui, "Rien à régler : une ligne par app qui fait du son, avec − / + / muet."); }
            _ => {}
        }
    }

    fn dates(&mut self, ui: &mut Ui, c: &mut Value) {
        look::label(ui, "DATES"); let now = preview::civil(preview::local().div_euclid(86400)); let mut gone = None;
        for (i, e) in model::list(c, "events").iter_mut().enumerate() {
            Frame::new().fill(FIELD).corner_radius(12).inner_margin(Margin::same(10)).show(ui, |ui| {
                ui.horizontal(|ui| { ui.scope(|ui| { ui.set_max_width(ui.available_width() - 42.0); look::text(ui, e, "label", "Vacances, exam, sortie d'un jeu…"); }); if self.art.button(ui, "trash", "Supprimer", RED).clicked() { gone = Some(i) } });
                let (mut y, mut m, mut d) = preview::date(s(e, "date")).unwrap_or(now); let old = (y, m, d);
                ui.horizontal(|ui| {
                    ui.add(egui::DragValue::new(&mut d).range(1..=31)); egui::ComboBox::from_id_salt(("mois", i)).width(92.0).selected_text(preview::MONTHS[m as usize - 1]).show_ui(ui, |ui| for (n, t) in preview::MONTHS.iter().enumerate() { ui.selectable_value(&mut m, n as u32 + 1, *t); });
                    ui.add(egui::DragValue::new(&mut y).range(now.0..=now.0 + 50).custom_formatter(|n, _| format!("{n:.0}")));
                });
                while preview::date(&format!("{y}-{m}-{d}")).is_none() && d > 28 { d -= 1 }           // 31 avril -> 30 avril
                if (y, m, d) != old { e["date"] = format!("{y}-{m:02}-{d:02}").into() }
            });
        }
        if let Some(i) = gone { model::list(c, "events").remove(i); }
        if look::plain(ui, "+ Ajouter une date").clicked() { let (y, m, d) = preview::civil(preview::local().div_euclid(86400) + 7); model::list(c, "events").push(json!({"label": "", "date": format!("{y}-{m:02}-{d:02}")})) }
    }

    /// Fenêtre de choix d'une app ou d'un pictogramme.
    fn picker(&mut self, ctx: &egui::Context) {
        let Some(mut p) = self.picker.take() else { return };
        let mut got = None;
        let m = egui::Modal::new(egui::Id::unique("choix")).show(ctx, |ui| {
            ui.set_width(560.0); ui.label(RichText::new(if p.icons { "Choisir un pictogramme" } else { "Choisir une app" }).font(bold(18.0)));
            if !p.icons { ui.add(egui::TextEdit::singleline(&mut p.search).hint_text("Chercher…").desired_width(f32::INFINITY).margin(Margin::symmetric(10, 8))).request_focus(); }
            ScrollArea::vertical().max_height(400.0).min_scrolled_height(400.0).auto_shrink(false).show(ui, |ui| ui.horizontal_wrapped(|ui| {
                if p.icons { for n in self.art.names.clone() { let (r, resp) = ui.allocate_exact_size(vec2(56.0, 56.0), Sense::click()); resp.widget_info(|| egui::WidgetInfo::labeled(egui::Role::Button, true, &n)); ui.painter().rect(r, 12.0, FIELD, Stroke::new(1.0, if resp.hovered() { VIOLET } else { LINE }), StrokeKind::Inside); self.art.icon(ui, &n, r.center(), 28.0, if resp.hovered() { CYAN } else { TEXT }); if resp.clicked() { got = Some(n) } } return }
                let q = model::slug(&p.search); let all = p.search.trim().is_empty();
                if self.apps.is_empty() { ui.spinner(); ui.label("Lecture des apps du PC…"); }
                for n in self.apps.clone().into_iter().filter(|n| all || model::slug(n).contains(&q)).take(400) {
                    let (r, resp) = ui.allocate_exact_size(vec2(172.0, 46.0), Sense::click()); resp.widget_info(|| egui::WidgetInfo::labeled(egui::Role::Button, true, &n));
                    if !ui.is_rect_visible(r) { continue }
                    ui.painter().rect(r, 12.0, FIELD, Stroke::new(1.0, if resp.hovered() { VIOLET } else { LINE }), StrokeKind::Inside);
                    let at = egui::Rect::from_center_size(r.left_center() + vec2(24.0, 0.0), vec2(28.0, 28.0));
                    if let Some(t) = self.art.apps.get(&n).cloned().and_then(|u| self.art.picture(ui.ctx(), &u)) { ui.painter().image(t.id(), at, egui::Rect::from_min_max(pos2(0.0, 0.0), pos2(1.0, 1.0)), Color32::WHITE); } else { self.art.icon(ui, "rocket", at.center(), 18.0, MUTED) }
                    look::line(ui.painter(), r.left_center() + vec2(46.0, 0.0), Align2::LEFT_CENTER, &n, font(13.0), TEXT, r.width() - 54.0);
                    if resp.on_hover_text(&n).clicked() { got = Some(n) }
                }
            }));
            look::plain(ui, "Fermer").clicked()
        });
        if let Some(g) = got { self.picked.insert(p.key, g); } else if !m.inner && !m.should_close() { self.picker = Some(p) }
    }

    /// Tout ce qui tourne même quand on ne regarde pas : messages reçus, enregistrement, raccourcis.
    pub fn update(&mut self, ctx: &egui::Context) {
        self.receive();
        let pages = self.store.now.layout["pages"].as_array().map_or(1, |l| l.len().max(1)); self.page = self.page.min(pages - 1);
        if self.store.tick() { self.eng.press("reload") }
        if let Some(e) = self.store.error.take() { self.fail(e) }
        if ctx.memory(|m| m.focused()).is_none() || !ctx.egui_wants_keyboard_input() {
            let (z, y, del) = ctx.input_mut(|i| (i.consume_key(egui::Modifiers::COMMAND, egui::Key::Z), i.consume_key(egui::Modifiers::COMMAND, egui::Key::Y), self.section == Section::Layout && i.key_pressed(egui::Key::Delete)));
            if z && self.store.can_undo() { self.store.undo(); self.eng.press("reload") } if y { self.store.redo(); self.eng.press("reload") }
            if let (true, Some((r, i))) = (del, self.sel.clone()) { self.remove(&r, i) }
        }
        ctx.request_repaint_after(Duration::from_millis(if self.store.pending() { 100 } else { 1000 }));
    }

    pub fn draw(&mut self, ui: &mut Ui) {
        egui::Panel::left("menu").exact_size(212.0).resizable(false).show_separator_line(false).frame(Frame::new().fill(SIDE).inner_margin(Margin::same(14))).show(ui, |ui| self.sidebar(ui));
        egui::CentralPanel::default().frame(Frame::new().fill(look::BG).inner_margin(Margin::same(18))).show(ui, |ui| {
            if self.section == Section::Layout { return self.layout_section(ui) }
            ScrollArea::vertical().id_salt(self.section as u8).auto_shrink(false).show(ui, |ui| { ui.set_max_width((ui.available_width() - 12.0).min(1040.0)); self.panel(ui) });
        });
        self.picker(&ui.ctx().clone());
        if let Some((t, bad, at)) = &self.toast {
            let left = 5.0 - at.elapsed().as_secs_f32(); if left <= 0.0 { self.toast = None; return }
            let p = ui.ctx().layer_painter(egui::LayerId::new(egui::Order::Tooltip, egui::Id::unique("toast"))); let g = p.layout(t.clone(), font(14.0), TEXT, 620.0);
            let r = egui::Rect::from_center_size(ui.ctx().content_rect().center_bottom() - vec2(0.0, 44.0 + g.size().y / 2.0 - 8.0), g.size() + vec2(36.0, 22.0)); let c = if *bad { RED } else { CYAN };
            p.rect(r, 14.0, look::CARD.lerp_to_gamma(c, 0.12), Stroke::new(1.5, c), StrokeKind::Inside); p.galley(r.min + vec2(18.0, 11.0), g, TEXT);
        }
    }
}

pub const IMAGES: &[&str] = &["jpg", "jpeg", "png", "webp", "bmp"];

impl eframe::App for Studio {
    fn logic(&mut self, ctx: &egui::Context, _: &mut eframe::Frame) { self.update(ctx) }
    fn ui(&mut self, ui: &mut Ui, _: &mut eframe::Frame) { self.draw(ui) }
    fn on_exit(&mut self, _: Option<&eframe::glow::Context>) { if self.store.pending() && self.store.save() { self.eng.press("reload") } }
}

/// Nom court d'une action, pour les listes.
pub fn describe(a: &Action) -> String {
    match a { Action::App(n) => n.clone(), Action::Open(n) | Action::Shell(n) => n.clone(), Action::Page(n) => match n.as_str() { "next" => "Page suivante".into(), "prev" => "Page précédente".into(), n => format!("Page {n}") }, _ => model::ACTIONS[a.index()].0.into() }
}
