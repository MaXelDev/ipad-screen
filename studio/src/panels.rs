//! Les autres sections : boutons, jeux, bruitages, thème, services, système.

use crate::{app::{IMAGES, Section, Studio, describe}, look::{self, AMBER, CYAN, FIELD, GREEN, LINE, MUTED, RED, TEXT, VIOLET, bold, font, plain, primary, section, small}, model::{self, ACTIONS, Action, IDEAS, PRESETS, s}, preview};
use eframe::egui::{self, Align2, Color32, Frame, Margin, Rect, RichText, Sense, Stroke, StrokeKind, TextEdit, Ui, pos2, vec2};
use serde_json::{Value, json};
use std::{fs, path::{Path, PathBuf}, time::{Duration, Instant}};

fn strings(v: &Value) -> Vec<String> { v.as_array().into_iter().flatten().filter_map(|x| x.as_str().map(String::from)).collect() }
/// Comme `art.plain()` côté Python : le nom d'un jeu sans espaces ni accents particuliers.
fn same(a: &str, b: &str) -> bool { let p = |t: &str| t.chars().filter(|c| c.is_alphanumeric()).flat_map(|c| c.to_lowercase()).collect::<String>(); p(a) == p(b) }
fn file_name(p: &str) -> String { Path::new(p).file_stem().map_or(String::new(), |n| n.to_string_lossy().into_owned()) }

/// Formats que le dashboard sait jouer.
const SOUNDS: &[&str] = if model::WIN { &["mp3", "wav"] } else { &["mp3", "wav", "ogg", "opus", "flac"] };

impl Studio {
    pub fn panel(&mut self, ui: &mut Ui) {
        match self.section { Section::Buttons => self.buttons_section(ui), Section::Games => self.games_section(ui), Section::Sounds => self.sounds_section(ui), Section::Theme => self.theme_section(ui), Section::Services => self.services_section(ui), Section::System => self.system_section(ui), Section::Layout => {} }
    }

    // ---- Boutons ----

    fn buttons_section(&mut self, ui: &mut Ui) {
        look::title(ui, "Boutons", "La rangée du bas de l'iPad. Un bouton peut faire plusieurs choses à la suite.");
        if !model::WIN { look::switch(ui, &mut self.store.now.config, "second_screen", true, "Ajouter le bouton « 2e écran » (GNOME)"); }
        // les boutons « media » appartiennent à la carte Musique : on les garde sans les montrer
        let all = self.store.now.buttons.as_array().cloned().unwrap_or_default();
        let (media, mut deck): (Vec<_>, Vec<_>) = all.iter().cloned().partition(|b| b["kind"] == "media");
        let mut open = self.button; self.buttons(ui, &mut deck, &mut open, false); self.button = open;
        deck.extend(media); if deck != all && deck.len() + 1 >= all.len() { let same = deck.len() == all.len() && deck.iter().all(|b| all.contains(b)) && deck.iter().filter(|b| b["kind"] != "media").eq(all.iter().filter(|b| b["kind"] != "media")); if !same { self.store.now.buttons = deck.into() } }
    }

    /// Liste de boutons et réglage de celui qui est ouvert. `narrow` : dans le panneau de droite d'une carte Raccourcis.
    pub fn buttons(&mut self, ui: &mut Ui, l: &mut Vec<Value>, open: &mut usize, narrow: bool) {
        *open = (*open).min(l.len().saturating_sub(1));
        ui.horizontal_wrapped(|ui| {
            let size = if narrow { vec2(82.0, 70.0) } else { vec2(112.0, 92.0) };
            for (i, b) in l.iter().enumerate() {
                let (r, resp) = ui.allocate_exact_size(size, Sense::click()); let on = i == *open;
                resp.widget_info(|| egui::WidgetInfo::selected(egui::Role::Button, true, on, s(b, "label")));
                ui.painter().rect(r, 14.0, if on { VIOLET.gamma_multiply(0.25) } else { look::CARD }, Stroke::new(if on { 2.0 } else { 1.0 }, if on { VIOLET } else if resp.hovered() { CYAN } else { LINE }), StrokeKind::Inside);
                self.face(ui, b, r);
                if resp.on_hover_text(model::steps(&b["cmd"]).iter().map(describe).collect::<Vec<_>>().join("\n")).clicked() { *open = i }
            }
            let (r, resp) = ui.allocate_exact_size(size, Sense::hover()); let _ = resp;
            ui.new_child(egui::UiBuilder::new().max_rect(r)).scope(|ui| ui.centered_and_justified(|ui| ui.menu_button(RichText::new("+").font(bold(26.0)).color(CYAN), |ui| {
                ui.set_min_width(220.0);
                let mut new = None;
                if ui.button("Une app du PC…").clicked() { new = Some(("App".to_string(), "rocket", json!("@app "))); self.pick(if narrow { "step-l-0" } else { "step-d-0" }, false) }
                if ui.button("Bouton vide").clicked() { new = Some(("Nouveau".into(), "star", json!("@open https://"))) }
                ui.separator();
                for (n, i, c) in IDEAS { if ui.button(*n).clicked() { new = Some((n.to_string(), i, json!(c))) } }
                if let Some((n, i, c)) = new {
                    let used = self.store.now.clone(); let taken = |id: &str| used.buttons.as_array().into_iter().flatten().chain(used.layout["cards"].as_array().into_iter().flatten().flat_map(|c| c["buttons"].as_array().into_iter().flatten())).chain(l.iter()).any(|b| b["id"] == id);
                    l.push(json!({"id": model::free_id(&format!("b-{n}"), taken), "label": n, "kind": "cmd", "icon": i, "cmd": c})); *open = l.len() - 1; ui.close();
                }
            })));
        });
        if l.len() > 9 && !narrow { small(ui, "Au-delà de 9 boutons par page, ils deviennent petits : répartis-les entre plusieurs pages, ou crée une carte Raccourcis."); }
        if l.is_empty() { return }
        ui.add_space(6.0);
        let mut b = l[*open].clone(); let who = if narrow { "l" } else { "d" }; let mut gone = false;
        let mut edit = |ui: &mut Ui, me: &mut Studio| {
            ui.horizontal(|ui| {
                if ui.add_enabled_ui(*open > 0, |ui| me.art.button(ui, "left", "Vers la gauche", TEXT)).inner.clicked() { l.swap(*open, *open - 1); *open -= 1 }
                if ui.add_enabled_ui(*open + 1 < l.len(), |ui| me.art.button(ui, "right", "Vers la droite", TEXT)).inner.clicked() { l.swap(*open, *open + 1); *open += 1 }
                if me.eng.on && me.art.button(ui, "play", "Essayer sur ce PC", GREEN).clicked() { if me.store.pending() { me.store.save(); me.eng.press("reload") } me.eng.press(s(&b, "id")) }
                if me.art.button(ui, "trash", "Supprimer ce bouton (Ctrl+Z pour annuler)", RED).clicked() { gone = true }
            });
            look::label(ui, "NOM"); look::text(ui, &mut b, "label", "Nom du bouton");
            look::label(ui, "IMAGE");
            ui.horizontal_wrapped(|ui| {
                let app = b["kind"] == "app";
                if plain(ui, if app { "Changer le logo" } else { "Logo d'une app" }).clicked() { me.pick(&format!("logo-{who}"), false) }
                if plain(ui, "Pictogramme").clicked() { me.pick(&format!("icon-{who}"), true) }
            });
            if let Some(a) = me.take(&format!("logo-{who}")) { b["kind"] = "app".into(); b["icon"] = a.into() }
            if let Some(a) = me.take(&format!("icon-{who}")) { b["kind"] = "cmd".into(); b["icon"] = a.into() }
            if b["kind"] != "app" { look::color(ui, &mut b, "color", "#35d6bf", "Couleur du pictogramme") }
            look::label(ui, "ACTION"); let mut steps = model::steps(&b["cmd"]); let old = steps.clone(); let mut cut = None; let many = steps.len();
            for (i, a) in steps.iter_mut().enumerate() {
                Frame::new().fill(if narrow { FIELD } else { look::BG }).stroke(Stroke::new(1.0, LINE)).corner_radius(12).inner_margin(Margin::same(10)).show(ui, |ui| {
                    ui.set_width(ui.available_width());
                    ui.horizontal(|ui| {
                        let mut k = a.index();
                        egui::ComboBox::from_id_salt(("action", who, i)).width(ui.available_width() - if many > 1 { 48.0 } else { 8.0 }).selected_text(ACTIONS[k].0).show_ui(ui, |ui| for (n, (t, win)) in ACTIONS.iter().enumerate() { if model::WIN || !win { ui.selectable_value(&mut k, n, *t); } });
                        if k != a.index() { *a = Action::start(k) }
                        if many > 1 && me.art.button(ui, "trash", "Enlever cette action", RED).clicked() { cut = Some(i) }
                    });
                    me.action(ui, a, &format!("step-{who}-{i}"), &mut b);
                });
            }
            if let Some(i) = cut { steps.remove(i); }
            if ui.add(egui::Button::new(RichText::new("+ Puis faire autre chose").color(CYAN)).fill(Color32::TRANSPARENT).stroke(Stroke::NONE)).clicked() { steps.push(Action::App(String::new())) }
            if steps != old { b["cmd"] = model::command(&steps) }
            let pages: Vec<(String, String)> = me.store.now.layout["pages"].as_array().into_iter().flatten().map(|p| (s(p, "id").into(), s(p, "name").into())).collect();
            if !narrow && pages.len() > 1 {
                look::label(ui, "PAGES"); let ids = strings(&b["pages"]); let mut every = ids.is_empty();
                if look::toggle(ui, &mut every, "Sur toutes les pages").changed() { if every { model::remove(&mut b, "pages") } else { b["pages"] = json!([pages[me.page.min(pages.len() - 1)].0]) } }
                if !every { for (id, name) in &pages { let mut on = ids.contains(id); if look::toggle(ui, &mut on, name).changed() { let l = model::list(&mut b, "pages"); if on { l.push(id.as_str().into()) } else if l.len() > 1 { l.retain(|x| x != id.as_str()) } } } }
            }
        };
        if narrow { edit(ui, self) } else { section(ui, "Ce bouton", |ui| edit(ui, self)) }
        if gone { l.remove(*open); *open = open.saturating_sub(1) } else { l[*open] = b }
    }

    /// Champs propres à une action.
    fn action(&mut self, ui: &mut Ui, a: &mut Action, key: &str, b: &mut Value) {
        let field = |ui: &mut Ui, t: &mut String, hint: &str| ui.add(TextEdit::singleline(t).hint_text(hint).desired_width(f32::INFINITY).margin(Margin::symmetric(10, 7)));
        let got = self.take(key);
        match a {
            Action::App(n) => {
                if let Some(g) = got { if n.is_empty() && matches!(s(b, "label"), "App" | "Nouveau" | "") { b["label"] = g.as_str().into(); b["kind"] = "app".into(); b["icon"] = g.as_str().into() } *n = g }
                ui.horizontal(|ui| { if plain(ui, if n.is_empty() { "Choisir l'app…" } else { n.as_str() }).clicked() { self.pick(key, false) } });
            }
            Action::Open(t) => { if let Some(g) = got { *t = g } field(ui, t, "https://… ou un chemin"); ui.horizontal(|ui| { if plain(ui, "Fichier…").clicked() { self.browse(key, "", &["*"]) } if plain(ui, "Dossier…").clicked() { self.browse(key, "", &[]) } }); }
            Action::Page(p) => { let mut o: Vec<(String, String)> = vec![("next".into(), "Suivante".into()), ("prev".into(), "Précédente".into())]; for (i, q) in self.store.now.layout["pages"].as_array().into_iter().flatten().enumerate() { o.push(((i + 1).to_string(), s(q, "name").into())) } let o: Vec<(String, &str)> = o.iter().map(|(a, b)| (a.clone(), b.as_str())).collect(); look::choices(ui, p, &o); }
            Action::Media(m) => { look::choices(ui, m, &[("play".into(), "Lecture / pause"), ("prev".into(), "Précédent"), ("next".into(), "Suivant")]); }
            Action::Volume(app, step) => {
                look::choices(ui, step, &[("mute".into(), "Muet"), ("+5".into(), "+5"), ("-5".into(), "−5"), ("+10".into(), "+10"), ("-10".into(), "−10")]);
                field(ui, app, if model::WIN { "Une seule app (Discord.exe) ; vide = tout le PC" } else { "Une seule app (Discord) ; vide = tout le PC" });
            }
            Action::Keys(k) => { field(ui, k, "ctrl+shift+m"); small(ui, "ctrl, shift, alt, win, puis une touche : a, f5, espace, entrée… séparés par +"); }
            Action::Sound(id) => {
                let l = self.eng.data.get("sounds").map(|d| d["list"].clone()).unwrap_or(Value::Null); let name = l.as_array().and_then(|l| l.iter().find(|x| x["id"] == id.as_str())).map_or(id.clone(), |x| s(x, "label").into());
                egui::ComboBox::from_id_salt((key, "son")).width(200.0).selected_text(name).show_ui(ui, |ui| for x in l.as_array().into_iter().flatten() { ui.selectable_value(id, s(x, "id").to_string(), s(x, "label")); });
            }
            Action::Discord(d) => { look::choices(ui, d, &[("mute".into(), "Micro Discord"), ("deaf".into(), "Casque Discord")]); }
            Action::Shell(c) => { field(ui, c, "commande"); small(ui, "Exécutée telle quelle sur ce PC."); }
            Action::Mic => { small(ui, "Coupe le micro pour tout le PC. Le bouton devient rouge."); }
            Action::Capture | Action::Captures | Action::Lock => {}
        }
    }

    fn face(&mut self, ui: &Ui, b: &Value, r: Rect) {
        let logo = if b["kind"] == "app" { self.art.apps.get(s(b, "icon")).cloned().or_else(|| self.eng.data.get("buttons").and_then(|l| l.as_array()?.iter().find(|m| m["id"] == b["id"]).map(|m| s(m, "icon").to_string()))) } else { None };
        let c = r.center() - vec2(0.0, 10.0);
        if let Some(t) = logo.and_then(|u| self.art.picture(ui.ctx(), &u)) { ui.painter().image(t.id(), Rect::from_center_size(c, vec2(34.0, 34.0)), Rect::from_min_max(pos2(0.0, 0.0), pos2(1.0, 1.0)), Color32::WHITE); }
        else { self.art.icon(ui, if b["kind"] == "app" { "rocket" } else { s(b, "icon") }, c, 28.0, model::hex(s(b, "color")).map_or(CYAN, look::rgb)) }
        look::line(ui.painter(), pos2(r.center().x, r.bottom() - 16.0), Align2::CENTER_CENTER, s(b, "label"), font(12.5), TEXT, r.width() - 12.0);
    }

    // ---- Jeux ----

    fn games_section(&mut self, ui: &mut Ui) {
        look::title(ui, "Jeux", "Steam, Minecraft et Roblox sont trouvés tout seuls. Ajoute les autres ici.");
        let games = self.eng.data.get("games").and_then(|g| g.as_array()).cloned().unwrap_or_default();
        section(ui, "Affichés sur l'iPad", |ui| {
            if games.is_empty() { small(ui, if self.eng.on { "Aucun jeu trouvé, ou aucune page n'a la carte Jeux." } else { "Lance le dashboard pour voir tes jeux." }); return }
            small(ui, "Le premier de la liste est le premier sur l'iPad. Sans ordre choisi, le dernier joué passe devant.");
            let names: Vec<String> = games.iter().map(|g| s(g, "label").into()).collect(); let mut order = None;
            ui.horizontal_wrapped(|ui| for (i, g) in games.iter().enumerate() {
                let (r, _) = ui.allocate_exact_size(vec2(118.0, 232.0), Sense::hover()); let poster = Rect::from_min_size(r.min, vec2(118.0, 172.0));
                preview::game_cover(ui, ui.painter(), &mut self.art, g, poster, 12.0, FIELD);
                look::line(ui.painter(), pos2(r.center().x, poster.bottom() + 11.0), Align2::CENTER_CENTER, &names[i], bold(12.5), TEXT, 114.0);
                // `new_child` : dessiné par-dessus la tuile, sans déplacer la suivante
                let mut bar = ui.new_child(egui::UiBuilder::new().max_rect(Rect::from_min_max(pos2(r.left(), poster.bottom() + 24.0), r.max)).id_salt(&names[i]));
                bar.horizontal(|ui| {
                    ui.spacing_mut().item_spacing.x = 4.0;
                    if ui.add_enabled_ui(i > 0, |ui| self.art.button(ui, "left", "Avant", TEXT)).inner.clicked() { let mut n = names.clone(); n.swap(i, i - 1); order = Some(n) }
                    if self.art.button(ui, "image", "Changer les images", CYAN).clicked() { self.drafts.insert("game".into(), s(g, "id").into()); self.drafts.insert("game-name".into(), names[i].clone()); }
                    if self.art.button(ui, "eyeoff", "Cacher", RED).clicked() { let mut l = strings(&self.store.now.config["games_hidden"]); l.push(names[i].clone()); self.store.now.config["games_hidden"] = json!(l) }
                });
            });
            if let Some(n) = order { self.store.now.config["games_first"] = json!(n) }
            if !strings(&self.store.now.config["games_first"]).is_empty() && plain(ui, "Revenir à l'ordre automatique").clicked() { self.store.now.config["games_first"] = json!([]) }
        });
        if let Some(id) = self.drafts.get("game").cloned() {
            let name = self.drafts.get("game-name").cloned().unwrap_or_default(); let slug = id.trim_start_matches("game-").trim_start_matches("steam-").to_string(); let mut close = false;
            section(ui, &format!("Images de {name}"), |ui| {
                for (kind, t, about) in [("affiche", "Affiche", "Image verticale de la liste (2:3)."), ("fond", "Fond", "Image large, affichée en grand quand le jeu est lancé."), ("logo", "Logo", "PNG transparent, posé sur le fond.")] {
                    ui.horizontal(|ui| { let k = format!("img-{kind}"); if plain(ui, &format!("{t}…")).clicked() { self.browse(&k, "Images", IMAGES) } small(ui, about); if let Some(p) = self.take(&k) { match self.keep_image(&slug, kind, Path::new(&p)) { Ok(()) => self.say(format!("{t} changé")), Err(e) => self.fail(e) } } });
                }
                ui.horizontal(|ui| { if plain(ui, "Remettre celles d'origine").clicked() { self.forget_images(&slug); self.say("Images d'origine remises") } if plain(ui, "Fermer").clicked() { close = true } });
            });
            if close { self.drafts.remove("game"); }
        }
        section(ui, "Ajouter un jeu", |ui| {
            small(ui, "Une app du menu Démarrer, un programme, ou une adresse (steam://…, com.epicgames.launcher://…).");
            let mut l = self.store.now.config["games"].as_array().cloned().unwrap_or_default(); let old = l.clone(); let mut gone = None;
            for (i, g) in l.iter_mut().enumerate() {
                Frame::new().fill(look::BG).stroke(Stroke::new(1.0, LINE)).corner_radius(12).inner_margin(Margin::same(10)).show(ui, |ui| {
                    ui.horizontal(|ui| { ui.scope(|ui| { ui.set_max_width(ui.available_width() - 44.0); look::text(ui, g, "name", "Nom du jeu"); }); if self.art.button(ui, "trash", "Supprimer", RED).clicked() { gone = Some(i) } });
                    look::text(ui, g, "cmd", "Commande de lancement");
                    ui.collapsing("Reconnaître le jeu quand il tourne", |ui| { look::text(ui, g, "exe", "jeu.exe"); small(ui, "Nom du programme du jeu, si son lanceur en ouvre un autre."); });
                });
            }
            if let Some(i) = gone { l.remove(i); }
            let mut add = |name: String, cmd: String, icon: String, exe: String| { let name = if l.iter().any(|g| same(s(g, "name"), &name)) { format!("{name} 2") } else { name }; let mut g = json!({"name": name, "cmd": cmd}); if !icon.is_empty() { g["icon"] = icon.into() } if !exe.is_empty() { g["exe"] = exe.into() } l.push(g) };
            if let Some(a) = self.take("game-app") { add(a.clone(), format!("@app {a}"), a, "".into()) }
            if let Some(p) = self.take("game-file") { let exe = Path::new(&p).file_name().map_or("".into(), |n| n.to_string_lossy().into_owned()); if model::WIN { add(file_name(&p), format!("@open {p}"), p, exe) } else { add(file_name(&p), format!("'{}'", p.replace('\'', "'\\''")), "".into(), exe) } }
            ui.horizontal_wrapped(|ui| {
                if primary(ui, "Une app du PC…").clicked() { self.pick("game-app", false) }
                if plain(ui, "Un programme…").clicked() { self.browse("game-file", "", &["*"]) }
                if plain(ui, "Une adresse").clicked() { add("Nouveau jeu".into(), "@open https://".into(), "".into(), "".into()) }
            });
            if l != old { self.store.now.config["games"] = l.into() }
        });
        section(ui, "Dossiers de jeux", |ui| {
            small(ui, "Chaque sous-dossier devient un jeu.");
            let mut l = strings(&self.store.now.config["games_folders"]); let n = l.len(); let mut gone = None;
            for (i, f) in l.iter().enumerate() { ui.horizontal(|ui| { if self.art.button(ui, "trash", "Ne plus regarder ce dossier (rien n'est effacé)", RED).clicked() { gone = Some(i) } ui.label(f); }); }
            if let Some(i) = gone { l.remove(i); }
            if let Some(p) = self.take("game-folder") { if !l.contains(&p) { l.push(p) } }
            if plain(ui, "+ Ajouter un dossier").clicked() { self.browse("game-folder", "", &[]) }
            if l.len() != n || gone.is_some() { self.store.now.config["games_folders"] = json!(l) }
            let c = &mut self.store.now.config; look::switch(ui, c, "online_images", true, "Chercher les images des jeux sur Steam");
        });
        let mut hidden = strings(&self.store.now.config["games_hidden"]);
        if !hidden.is_empty() { section(ui, "Cachés", |ui| ui.horizontal_wrapped(|ui| { let n = hidden.len(); hidden.retain(|h| !plain(ui, &format!("Remettre {h}")).clicked()); if hidden.len() != n { self.store.now.config["games_hidden"] = json!(hidden) } }).inner) }
    }

    fn forget_images(&mut self, slug: &str) {
        for kind in ["affiche", "fond", "logo"] { self.drop_image(slug, kind) }
        self.store.now.config["images_changed"] = preview::local().into();
    }
    fn drop_image(&self, slug: &str, kind: &str) {
        let name = format!("{slug}-{kind}.");
        for f in fs::read_dir(self.store.dir.join("images")).into_iter().flatten().flatten() { if f.file_name().to_string_lossy().starts_with(&name) { let _ = fs::remove_file(f.path()); } }
    }
    /// Copie une image choisie par l'utilisateur dans ses réglages, à la place de l'ancienne.
    pub fn keep_image(&mut self, slug: &str, kind: &str, from: &Path) -> Result<(), String> {
        let ext = from.extension().map_or("".into(), |e| e.to_string_lossy().to_lowercase());
        if !IMAGES.contains(&ext.as_str()) { return Err("Ce n'est pas une image".into()) }
        let data = fs::read(from).map_err(|e| e.to_string())?; let dir = self.store.dir.join("images"); fs::create_dir_all(&dir).map_err(|e| e.to_string())?;
        self.drop_image(slug, kind);
        fs::write(dir.join(format!("{slug}-{kind}.{ext}")), data).map_err(|e| e.to_string())?;
        self.store.now.config["images_changed"] = preview::local().into();          // le dashboard relit ses jeux
        Ok(())
    }

    // ---- Bruitages ----

    fn sounds_section(&mut self, ui: &mut Ui) {
        look::title(ui, "Bruitages", "En vocal avec Discord relié, tout le salon les entend. Sinon, seulement ce PC.");
        let dir = self.store.dir.join("sons");
        section(ui, "Tes sons", |ui| {
            let mut l: Vec<PathBuf> = fs::read_dir(&dir).into_iter().flatten().flatten().map(|f| f.path()).filter(|p| p.extension().is_some_and(|e| SOUNDS.iter().any(|k| e.eq_ignore_ascii_case(k)))).collect(); l.sort();
            if l.is_empty() { small(ui, "Aucun pour l'instant. Ajoute des fichiers audio, courts de préférence."); }
            for p in l {
                let name = p.file_name().unwrap_or_default().to_string_lossy().into_owned();
                ui.horizontal(|ui| {
                    if self.eng.on && self.art.button(ui, "play", "Écouter", GREEN).clicked() { self.eng.press(&format!("s-f-{}", sound_id(&name))) }
                    ui.label(file_name(&name)); ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| if self.confirm(ui, &name, "Supprimer") { if let Err(e) = fs::remove_file(&p) { self.fail(e.to_string()) } });
                });
            }
            if let Some(p) = self.take("sound") { let to = dir.join(Path::new(&p).file_name().unwrap_or_default()); match fs::create_dir_all(&dir).and_then(|_| if to.exists() { Err(std::io::Error::other("Un son porte déjà ce nom")) } else { fs::copy(&p, &to).map(|_| ()) }) { Ok(()) => { self.say("Son ajouté"); self.eng.press("reload") } Err(e) => self.fail(e.to_string()) } }
            if primary(ui, "+ Ajouter un son").clicked() { self.browse("sound", "Sons", SOUNDS) }
        });
        section(ui, "Tous les sons sur l'iPad", |ui| {
            let d = self.eng.data.get("sounds").cloned().unwrap_or(Value::Null);
            small(ui, match s(&d, "to") { "all" => "Tu es en vocal : si tu cliques, tout le salon entend.", "linked" => "Discord est relié, tu n'es pas en vocal : joués sur ce PC.", _ => "Joués sur ce PC. Relie Discord dans Services pour les partager." });
            ui.horizontal_wrapped(|ui| for x in d["list"].as_array().into_iter().flatten() { if plain(ui, s(x, "label")).clicked() { self.eng.press(s(x, "id")) } });
            small(ui, "Pour en faire un bouton : Boutons → + → action « Bruitage ».");
        });
    }

    // ---- Thème ----

    fn theme_section(&mut self, ui: &mut Ui) {
        look::title(ui, "Thème", "");
        let full = ui.available_width(); let show = Rect::from_min_size(ui.cursor().min, vec2(full, (full * 0.5).min(380.0)));
        ui.allocate_rect(show, Sense::hover());
        let (mut sel, page) = (None, self.page); preview::show(ui, show, &mut self.art, &self.eng.data, &self.store.now, page, &sel.take(), &mut None, false);
        ui.add_space(8.0);
        let mut t = self.store.now.layout["theme"].clone(); if !t.is_object() { t = json!({}) } let old = t.clone();
        section(ui, "Ambiances", |ui| ui.horizontal_wrapped(|ui| for p in PRESETS {
            let (r, resp) = ui.allocate_exact_size(vec2(118.0, 82.0), Sense::click()); resp.widget_info(|| egui::WidgetInfo::labeled(egui::Role::Button, true, p.name));
            let on = s(&t, "accent") == p.accent && s(&t, "bg") == p.bg; let q = ui.painter();
            q.rect(r, 14.0, look::hex(p.bg), Stroke::new(if on { 2.0 } else { 1.0 }, if on { CYAN } else if resp.hovered() { VIOLET } else { LINE }), StrokeKind::Inside);
            q.rect_filled(Rect::from_min_size(r.min + vec2(12.0, 12.0), vec2(58.0, 30.0)), 7.0, look::hex(p.card)); q.rect_filled(Rect::from_min_size(r.min + vec2(20.0, 24.0), vec2(28.0, 5.0)), 2.0, look::hex(p.text)); q.circle_filled(r.min + vec2(92.0, 27.0), 12.0, look::hex(p.accent));
            q.text(r.left_bottom() + vec2(12.0, -17.0), Align2::LEFT_CENTER, p.name, bold(13.0), look::hex(p.text));
            if resp.on_hover_cursor(egui::CursorIcon::PointingHand).clicked() { for (k, v) in [("bg", p.bg), ("card", p.card), ("text", p.text), ("accent", p.accent), ("fx", p.fx)] { t[k] = v.into() } }
        }));
        section(ui, "Couleurs", |ui| {
            ui.columns(2, |c| {
                for (k, d, n) in [("accent", "#35d6bf", "Couleur principale"), ("bg", "#06080c", "Fond"), ("card", "#0e1219", "Cartes"), ("text", "#eef2f7", "Texte")] { look::color(&mut c[0], &mut t, k, d, n) }
                for (k, d, n) in [("cyan", "#56d6e6", "Cyan : CPU, courbes"), ("purple", "#a78bfa", "Violet : RAM, Claude"), ("amber", "#f5c451", "Jaune : température, notes"), ("pink", "#ff8ab4", "Rose : disque, mails"), ("green", "#7fd1ae", "Vert : GPU, tâches")] { look::color(&mut c[1], &mut t, k, d, n) }
            });
            look::label(ui, "OPACITÉ DES CARTES"); look::number(ui, &mut t, "opacity", 20.0..=100.0, 100.0, " %"); look::label(ui, "COINS"); look::number(ui, &mut t, "radius", 0.0..=36.0, 18.0, " px");
        });
        section(ui, "Fond d'écran", |ui| {
            ui.horizontal(|ui| { if primary(ui, "Choisir une image…").clicked() { self.browse("wall", "Images", IMAGES) } if !s(&t, "wallpaper").is_empty() { if plain(ui, "Enlever").clicked() { model::remove(&mut t, "wallpaper") } small(ui, &file_name(s(&t, "wallpaper"))); } });
            if let Some(p) = self.take("wall") { t["wallpaper"] = p.into(); if t["opacity"].is_null() { t["opacity"] = 78.into() } }
            if !s(&t, "wallpaper").is_empty() { look::label(ui, "FLOU"); look::number(ui, &mut t, "blur", 0.0..=30.0, 0.0, ""); look::label(ui, "ASSOMBRIR"); look::number(ui, &mut t, "dim", 0.0..=90.0, 30.0, " %"); }
            look::label(ui, "ANIMATION"); let mut fx = s(&t, "fx").to_string(); if look::choices(ui, &mut fx, &[("".into(), "Aucune"), ("rain".into(), "Pluie"), ("snow".into(), "Neige"), ("stars".into(), "Étoiles"), ("embers".into(), "Braises")]) { t["fx"] = fx.into() }
        });
        if t != old {
            let styled = ["bg", "card", "text", "accent", "opacity", "radius", "cyan", "purple", "amber", "pink", "green"].iter().any(|k| !t[*k].is_null());
            if styled { t["vars"] = model::theme_vars(&t) } else { model::remove(&mut t, "vars") }
            self.store.now.layout["theme"] = t;
        }
        let lay = &mut self.store.now.layout;
        section(ui, "Horloge et nuit", |ui| {
            let mut c = lay["clock"].clone(); if !c.is_object() { c = json!({}) } let old = c.clone();
            look::switch(ui, &mut c, "seconds", true, "Afficher les secondes"); look::switch(ui, &mut c, "h12", false, "Heure sur 12 h"); if c != old { lay["clock"] = c }
            let mut n = lay["night"].clone(); if !n.is_object() { n = json!({}) } let old = n.clone();
            if look::switch(ui, &mut n, "on", false, "Baisser la lumière la nuit") && n["from"].is_null() { n["from"] = "23:00".into(); n["to"] = "07:00".into(); n["level"] = 60.into() }
            if n["on"] == true {
                ui.horizontal(|ui| for (k, t) in [("from", "De"), ("to", "à")] { ui.label(t); let m: Vec<i32> = s(&n, k).split(':').filter_map(|x| x.parse().ok()).collect(); let (mut h, mut q) = if let [h, q] = m[..] { (h, q) } else { (0, 0) }; let a = ui.add(egui::DragValue::new(&mut h).range(0..=23).suffix(" h")).changed(); let b = ui.add(egui::DragValue::new(&mut q).range(0..=59)).changed(); if a || b { n[k] = format!("{h:02}:{q:02}").into() } });
                look::number(ui, &mut n, "level", 10.0..=95.0, 60.0, " % plus sombre"); small(ui, "Toucher l'iPad rallume l'écran pendant 20 secondes.");
            }
            if n != old { lay["night"] = n }
        });
        if !self.store.now.layout["theme"].as_object().is_none_or(|o| o.is_empty()) && plain(ui, "Revenir au thème d'origine").clicked() { self.store.now.layout["theme"] = json!({}) }
    }

    // ---- Services ----

    /// Recherche d'une ville. Renvoie celle que l'on choisit.
    pub fn city(&mut self, ui: &mut Ui, id: &str) -> Option<Value> {
        let (k, job) = (format!("city-{id}"), format!("geo-{id}")); let mut t = self.drafts.remove(&k).unwrap_or_default(); let mut got = None;
        ui.horizontal(|ui| {
            let r = ui.add(TextEdit::singleline(&mut t).hint_text("Ville").desired_width(ui.available_width() - 110.0).margin(Margin::symmetric(10, 7)));
            if (plain(ui, "Chercher").clicked() || r.lost_focus() && ui.input(|i| i.key_pressed(egui::Key::Enter))) && !t.trim().is_empty() { self.eng.ask(&job, &["geocode", t.trim()], None) }
        });
        if let Some(l) = self.answers.get(&job) { if l.as_array().is_some_and(|l| l.is_empty()) { small(ui, "Aucune ville trouvée."); } for p in l.as_array().into_iter().flatten() { if ui.button(s(p, "name")).clicked() { got = Some(p.clone()) } } }
        if got.is_some() { self.answers.remove(&job); t.clear() }
        self.drafts.insert(k, t); got
    }

    /// Champ d'un mot de passe : on peut l'écrire ou le remplacer, jamais le relire.
    pub fn secret(&mut self, ui: &mut Ui, name: &str, hint: &str) {
        let state = self.answers.get("secrets").map(|v| v[name].clone()).unwrap_or(Value::Null);
        if state.is_null() && !self.answers.contains_key(&format!("asked-{name}")) { self.answers.insert(format!("asked-{name}"), true.into()); self.eng.ask("secrets", &["secret-state", name], None) }
        let k = format!("secret-{name}"); let mut t = self.drafts.remove(&k).unwrap_or_default();
        ui.horizontal(|ui| {
            let known = state == true;
            ui.add(TextEdit::singleline(&mut t).password(true).hint_text(if known { "•••••• enregistré, écris pour remplacer" } else { hint }).desired_width(ui.available_width() - 122.0).margin(Margin::symmetric(10, 7)));
            if t.is_empty() { ui.label(RichText::new(if known { "Enregistré" } else { "Vide" }).font(bold(12.5)).color(if known { GREEN } else { MUTED })); }
            else if primary(ui, "Enregistrer").clicked() { self.eng.ask("secret-set", &["secret-set", name], Some(std::mem::take(&mut t))); self.answers.remove(&format!("asked-{name}")); }
        });
        if !t.is_empty() { self.drafts.insert(k, t); }
    }

    /// Service facultatif : un interrupteur, puis ses réglages. Éteint, ses réglages sont mis de côté dans `<clé>_off`.
    fn service(&mut self, ui: &mut Ui, key: &str, name: &str, about: &str, start: Value, add: impl FnOnce(&mut Self, &mut Ui, &mut Value)) {
        section(ui, name, |ui| {
            small(ui, about); let mut v = self.store.now.config[key].clone(); let old = v.clone(); let mut on = !v.is_null(); let off = format!("{key}_off"); let label = if on { "Activé" } else { "Désactivé" };
            if look::toggle(ui, &mut on, label).changed() {
                if on { let kept = self.store.now.config[&off].clone(); v = if kept.is_null() { start } else { kept }; model::remove(&mut self.store.now.config, &off) } else { self.store.now.config[&off] = v; v = Value::Null }
            }
            if on { add(self, ui, &mut v) }
            if v != old { self.store.now.config[key] = v }
        });
    }

    /// Linux : l'assistant de liaison, directement dans la fenêtre.
    fn discord_form(&mut self, ui: &mut Ui, linked: bool) {
        egui::CollapsingHeader::new(if linked { "Relier de nouveau" } else { "Relier Discord" }).default_open(!linked).show(ui, |ui| {
            for t in ["1. Ouvre le portail et choisis ton application (ou « New Application », propriétaire « Personal » : pas une équipe).", "2. Menu OAuth2 > Redirects : il faut http://localhost, puis « Save Changes ».", "3. Sur la même page, copie le Client ID, puis « Reset Secret » pour avoir un Client Secret. L'ancien secret ne marchera plus : si un autre PC s'en sert, crée plutôt une deuxième application."] { small(ui, t); }
            if plain(ui, "Ouvrir le portail Discord").clicked() { ui.ctx().open_url(egui::OpenUrl::new_tab("https://discord.com/developers/applications")) }
            let (mut id, mut key) = (self.drafts.remove("discord-id").unwrap_or_default(), self.drafts.remove("discord-key").unwrap_or_default());
            let field = |ui: &mut Ui, t: &mut String, hint: &str, hide: bool| ui.add(TextEdit::singleline(t).password(hide).hint_text(hint).desired_width(f32::INFINITY).margin(Margin::symmetric(10, 7)));
            field(ui, &mut id, "Client ID (une suite de chiffres)", false); field(ui, &mut key, "Client Secret (gardé dans le trousseau)", true);
            if !id.trim().is_empty() && !key.trim().is_empty() && primary(ui, "Relier").clicked() { self.say("Vérification auprès de Discord…"); self.eng.ask("discord-link", &["discord", id.trim()], Some(std::mem::take(&mut key))) }
            self.drafts.insert("discord-id".into(), id); self.drafts.insert("discord-key".into(), key);
        });
    }

    fn services_section(&mut self, ui: &mut Ui) {
        look::title(ui, "Services", "Les mots de passe vont dans le coffre-fort du système. Ils ne sont jamais dans un fichier, ni affichés.");
        section(ui, "Ville (météo)", |ui| {
            let c = &self.store.now.config; small(ui, &format!("{}{}, {}", if s(c, "city").is_empty() { "Position : ".into() } else { format!("{} : ", s(c, "city")) }, c["latitude"], c["longitude"]));
            if let Some(p) = self.city(ui, "home") { let c = &mut self.store.now.config; c["latitude"] = p["latitude"].clone(); c["longitude"] = p["longitude"].clone(); c["city"] = p["name"].clone() }
        });
        section(ui, "Discord", |ui| {
            let d = self.eng.data.get("discord").map(|d| d["rpc"]["status"].clone()).unwrap_or(Value::Null); let linked = self.store.now.config["discord_client_id"].is_string();
            small(ui, match d.as_str().unwrap_or("") { "ok" => "Relié : salon vocal, micro, casque et soundboard sur l'iPad.", _ if linked => "Relié. Les infos arrivent quand Discord est ouvert.", _ => "Pas encore relié : la carte montre seulement si Discord est ouvert, en vocal, et son volume." });
            if !model::WIN { return self.discord_form(ui, linked) }
            if plain(ui, if linked { "Relier de nouveau…" } else { "Relier Discord…" }).clicked() && !self.eng.wizard("--discord") { self.fail("L'assistant n'a pas pu s'ouvrir") }
        });
        section(ui, "Claude Code", |ui| {
            small(ui, "Affiche l'utilisation de ta session et de ta semaine. Ajoute une ligne à la barre d'état de Claude Code, en gardant la tienne.");
            if !self.answers.contains_key("claude") { self.answers.insert("claude".into(), Value::Null); self.eng.ask("claude", &["claude", "state"], None) }
            let mut on = self.answers["claude"]["on"] == true; if look::toggle(ui, &mut on, "Afficher l'utilisation de Claude").changed() { self.eng.ask("claude", &["claude", if on { "on" } else { "off" }], None) }
            look::label(ui, "DOSSIER DE CUBE HUB (FACULTATIF)"); let mut c = self.store.now.config["cube_hub"].clone(); let old = c.clone();
            ui.horizontal(|ui| { if plain(ui, "Choisir…").clicked() { self.browse("cube", "", &[]) } if c.is_string() { if plain(ui, "Enlever").clicked() { c = Value::Null } else { small(ui, c.as_str().unwrap_or("")); } } });
            if let Some(p) = self.take("cube") { c = p.into() } if c != old { self.store.now.config["cube_hub"] = c }
        });
        self.service(ui, "trams", "Trams TCL (Lyon)", "Compte gratuit sur data.grandlyon.com.", json!({"lines": ["T1"], "stop_ids": []}), |me, ui, v| {
            for (k, t, h) in [("lines", "LIGNES", "T1, T4"), ("stop_ids", "NUMÉROS D'ARRÊT (un par sens)", "12345, 67890")] {
                look::label(ui, t); let d = format!("list-{k}"); let now = v[k].as_array().into_iter().flatten().map(|x| x.as_str().map_or(x.to_string(), String::from)).collect::<Vec<_>>().join(", "); let mut text = me.drafts.get(&d).cloned().unwrap_or(now);
                let r = ui.add(TextEdit::singleline(&mut text).hint_text(h).desired_width(f32::INFINITY).margin(Margin::symmetric(10, 7)));
                if r.changed() { v[k] = text.split([',', ' ', ';']).filter(|x| !x.is_empty()).filter_map(|x| if k == "lines" { Some(json!(x)) } else { x.parse::<u64>().ok().map(Value::from) }).collect() }
                if r.has_focus() { me.drafts.insert(d, text); } else { me.drafts.remove(&d); }
            }
            look::label(ui, "IDENTIFIANT"); me.secret(ui, "grandlyon_user", "Adresse du compte"); look::label(ui, "MOT DE PASSE"); me.secret(ui, "grandlyon_password", "Mot de passe");
        });
        self.service(ui, "notion", "Tâches Notion", "Les tâches du jour d'une base Notion, et le prochain examen.", json!({"database": "", "title": "Nom", "date": "Date", "status": "Statut", "done": "Terminé", "kind": "Type", "exam": "Examen"}), |me, ui, v| {
            look::label(ui, "CLÉ D'INTÉGRATION (notion.so/my-integrations)"); me.secret(ui, "notion_token", "ntn_…"); look::label(ui, "IDENTIFIANT DE LA BASE"); look::text(ui, v, "database", "32 caractères, dans l'adresse de la base");
            ui.collapsing("Noms des colonnes", |ui| for (k, t) in [("title", "Titre"), ("date", "Date"), ("status", "Statut"), ("done", "Statut « fini »"), ("kind", "Type"), ("exam", "Type « examen »")] { ui.horizontal(|ui| { ui.add_sized([130.0, 24.0], egui::Label::new(t)); look::text(ui, v, k, t); }); });
        });
        self.service(ui, "imap", "Mails (IMAP)", "Les sujets d'un dossier de ta boîte mail.", json!({"name": "Mail", "host": "", "port": 993, "folder": "INBOX", "secret": "imap"}), |me, ui, v| {
            for (k, t, h) in [("name", "Nom affiché", "Mail"), ("host", "Serveur", "imap.exemple.fr"), ("folder", "Dossier", "INBOX")] { ui.horizontal(|ui| { ui.add_sized([130.0, 24.0], egui::Label::new(t)); look::text(ui, v, k, h); }); }
            let k = if s(v, "secret").is_empty() { "imap".to_string() } else { s(v, "secret").into() }; look::label(ui, "ADRESSE"); me.secret(ui, &format!("{k}_user"), "Adresse"); look::label(ui, "MOT DE PASSE"); me.secret(ui, &format!("{k}_password"), "Mot de passe, ou mot de passe d'application");
        });
        self.service(ui, "gmail", "Gmail", "Les mails non lus d'un libellé. Demande des clés Google Cloud : plus simple avec IMAP et un mot de passe d'application.", json!({"label": "Urgent"}), |me, ui, v| {
            look::label(ui, "LIBELLÉ"); look::text(ui, v, "label", "Urgent"); for (k, t) in [("gmail_client_id", "ID CLIENT"), ("gmail_client_secret", "SECRET CLIENT"), ("gmail_refresh_token", "REFRESH TOKEN")] { look::label(ui, t); me.secret(ui, k, ""); }
        });
    }

    // ---- Système ----

    fn system_section(&mut self, ui: &mut Ui) {
        look::title(ui, "Système", "");
        section(ui, "Dashboard", |ui| {
            let (c, t, small_) = self.status(); ui.horizontal(|ui| { let (r, _) = ui.allocate_exact_size(vec2(12.0, 16.0), Sense::hover()); ui.painter().circle_filled(r.center(), 5.0, c); ui.label(RichText::new(t).font(bold(15.0))); small(ui, &small_); });
            ui.horizontal(|ui| if self.eng.on { if plain(ui, "Redémarrer").clicked() { self.engine("restart") } if plain(ui, "Arrêter").clicked() { self.engine("stop") } } else if primary(ui, "Lancer").clicked() { self.engine("start") });
            if !self.answers.contains_key("autostart") { self.answers.insert("autostart".into(), Value::Null); self.eng.ask("autostart", &["autostart", "state"], None) }
            let mut on = self.answers["autostart"]["on"] == true; if look::toggle(ui, &mut on, "Lancer au démarrage du PC").changed() { self.eng.ask("autostart", &["autostart", if on { "on" } else { "off" }], None) }
        });
        section(ui, "Mes réglages", |ui| {
            small(ui, "Le même fichier marche sous Windows et sous Linux. Les mots de passe n'y sont pas ; les images restent sur ce PC.");
            ui.horizontal_wrapped(|ui| {
                if plain(ui, "Exporter…").clicked() { self.eng.later("file:export", || rfd::FileDialog::new().set_file_name("ipad-screen.json").add_filter("Réglages", &["json"]).save_file().map_or(Value::Null, |p| p.to_string_lossy().into_owned().into())) }
                if plain(ui, "Importer…").clicked() { self.browse("import", "Réglages", &["json"]) }
                if plain(ui, "Ouvrir le dossier").clicked() { open(&self.store.dir) }
            });
            if let Some(p) = self.take("export") { match self.store.export(Path::new(&p)) { Ok(()) => self.say("Réglages exportés"), Err(e) => self.fail(e) } }
            if let Some(p) = self.take("import") { match self.store.import(Path::new(&p)) { Ok(()) => { self.page = 0; self.say("Réglages importés (Ctrl+Z pour revenir)") } Err(e) => self.fail(e) } }
            ui.collapsing("Sauvegardes automatiques", |ui| for p in self.store.backups() {
                ui.horizontal(|ui| { let when = fs::metadata(&p).and_then(|m| m.modified()).ok().and_then(|t| t.elapsed().ok()).map_or(String::new(), ago); if plain(ui, "Remettre").clicked() { match self.store.import(&p) { Ok(()) => { self.page = 0; self.say("Sauvegarde remise (Ctrl+Z pour revenir)") } Err(e) => self.fail(e) } } ui.label(file_name(&p.to_string_lossy()).split_once(' ').map_or(String::new(), |n| n.1.to_string())); small(ui, &when); });
            });
        });
        if model::WIN { section(ui, "App de l'iPad", |ui| { small(ui, "Copie l'app iPadScreen sur l'iPad jailbreaké, par le câble. À faire une seule fois."); if plain(ui, "Installer sur l'iPad…").clicked() && !self.eng.wizard("--install-app") { self.fail("L'assistant n'a pas pu s'ouvrir") } }) }
        section(ui, "Journal", |ui| {
            if self.log.as_ref().is_none_or(|(t, _)| t.elapsed() > Duration::from_secs(2)) {
                let p = if model::WIN { self.store.dir.join("ipaddash.log") } else { crate::store::home_dir().join(".cache/ipaddash.log") }; let t = fs::read(p).map(|b| String::from_utf8_lossy(&b).into_owned()).unwrap_or_default(); let l: Vec<_> = t.lines().collect();
                self.log = Some((Instant::now(), l[l.len().saturating_sub(60)..].join("\n")));
            }
            let t = self.log.as_ref().map_or("", |l| l.1.as_str());
            egui::ScrollArea::vertical().id_salt("journal").max_height(220.0).stick_to_bottom(true).show(ui, |ui| ui.add(egui::Label::new(RichText::new(if t.is_empty() { "Vide" } else { t }).monospace().size(12.0).color(MUTED)).wrap()));
        });
        ui.label(RichText::new(format!("iPad Screen Studio {}", env!("CARGO_PKG_VERSION"))).color(MUTED).size(12.0)); ui.hyperlink_to("Code source", env!("CARGO_PKG_REPOSITORY"));
        if self.store.home.join("dashboard/studio.py").exists() { return }
        ui.label(RichText::new("Le dashboard n'est pas installé à sa place habituelle : lance le Studio depuis son dossier.").color(AMBER));
    }
}

/// Identifiant d'un son perso, comme dans `sounds.py`.
fn sound_id(file: &str) -> String { file.to_lowercase().split(|c: char| !(c.is_ascii_lowercase() || c.is_ascii_digit())).filter(|p| !p.is_empty()).collect::<Vec<_>>().join("-") }

fn ago(d: Duration) -> String { let m = d.as_secs() / 60; if m < 1 { "à l'instant".into() } else if m < 60 { format!("il y a {m} min") } else if m < 1440 { format!("il y a {} h", m / 60) } else { format!("il y a {} j", m / 1440) } }

fn open(p: &Path) { let _ = std::process::Command::new(if cfg!(windows) { "explorer" } else { "xdg-open" }).arg(p).spawn(); }

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn names() { assert!(same("Minecraft Rust", "minecraft-rust") && !same("Rust", "Trust")); assert_eq!(sound_id("Mon Rire.mp3"), "mon-rire-mp3"); assert_eq!((ago(Duration::from_secs(30)), ago(Duration::from_secs(7200))), ("à l'instant".into(), "il y a 2 h".into())) }
}
