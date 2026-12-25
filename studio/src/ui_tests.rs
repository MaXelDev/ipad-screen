//! Tests de l'interface, sans fenêtre : on clique et on glisse comme un utilisateur.
//! `IPAD_STUDIO_SHOTS=dossier cargo test` enregistre en plus une image de chaque section (données inventées).

use crate::{app::{SECTIONS, Section, Studio}, model::s, preview::Drag, store::Store};
use eframe::egui::{self, Vec2, pos2};
use egui_kittest::{Harness, kittest::Queryable};
use serde_json::{Value, json};
use std::{fs, path::{Path, PathBuf}};

fn repo() -> PathBuf { Path::new(env!("CARGO_MANIFEST_DIR")).parent().unwrap().to_path_buf() }

/// Un Studio tout neuf dans un dossier temporaire ; aucun réglage réel n'est lu ni écrit.
fn studio(name: &str) -> Harness<'static, Option<Studio>> {
    let d = std::env::temp_dir().join(format!("ipad-studio-ui-{}-{name}", std::process::id())); let _ = fs::remove_dir_all(&d); fs::create_dir_all(&d).unwrap();
    fs::write(d.join("config.json"), "{\"mode\": \"gaming\", \"latitude\": 48.8584, \"longitude\": 2.2945}").unwrap();
    let mut h = Harness::builder().with_size(Vec2::new(1360.0, 820.0)).build_ui_state(move |ui, st: &mut Option<Studio>| {
        let st = st.get_or_insert_with(|| Studio::new(ui.ctx(), Store::at(d.clone(), repo())));
        st.update(&ui.ctx().clone()); st.draw(ui);
    }, None);
    h.run_steps(4); h
}
fn me<'a>(h: &'a mut Harness<'static, Option<Studio>>) -> &'a mut Studio { h.state_mut().as_mut().unwrap() }
fn row(st: &Studio, r: &str) -> Vec<String> { st.store.now.layout["pages"][st.page][r].as_array().unwrap().iter().map(|c| s(c, "id").to_string()).collect() }

/// Données inventées, comme si le dashboard tournait.
fn fake(st: &mut Studio) {
    for (k, v) in json!({
        "engine": {"ipad": true, "why": "", "win": true}, "stats": {"host": "Mon PC", "cpu": 23, "ram_pct": 41, "temp_c": 58, "gpu_pct": 37, "disk_pct": 52, "net_down_kbs": 2400, "net_up_kbs": 180, "battery": {"pct": 86}}, "weather": {"temp": 7.4}, "ping": {"ms": 14}, "volume": {"pct": 46},
        "now_playing": {"title": "Minuit sous la pluie", "artist": "Lofi Tokyo", "player": "Musique", "pos": 74, "len": 201}, "discord": {"open": true, "rpc": {"status": "ok", "channel": "Salon vocal", "users": [{"name": "Alex", "talk": true}, {"name": "Sam"}, {"name": "Noa"}]}},
        "quota": {"session": {"used": 34}, "semaine": {"used": 58}}, "games": [{"id": "game-a", "label": "Jeu A", "when": "hier"}, {"id": "game-b", "label": "Jeu B", "when": "il y a 2 j"}, {"id": "game-c", "label": "Jeu C"}, {"id": "game-d", "label": "Jeu D"}], "sounds": {"to": "me", "list": [{"id": "s-1", "label": "Coin-coin"}, {"id": "s-4", "label": "Bravo"}]}
    }).as_object().unwrap() { st.eng.data.insert(k.clone(), v.clone()); }
    st.eng.on = true;
}

#[test]
fn looking_around_changes_nothing() {
    let mut h = studio("look");
    for with_data in [false, true] { for (sec, ..) in SECTIONS { let st = me(&mut h); if with_data { fake(st) } st.section = *sec; h.run_steps(3); let st = me(&mut h); assert!(!st.store.pending() && st.store.error.is_none(), "{sec:?}") } }
    assert!(!me(&mut h).store.dir.join("layout.json").exists());
}

#[test]
fn menu_palette_and_drag_and_drop() {
    let mut h = studio("drag"); me(&mut h).store.now.layout = Value::Null; crate::model::normalize(&mut me(&mut h).store.now.layout, false); h.run_steps(2);
    me(&mut h).remove("bottom", 3); h.run_steps(2); let first = row(me(&mut h), "bottom");
    h.get_by_label("GPU").scroll_to_me(); h.run_steps(30); h.get_by_label("GPU").click(); h.run_steps(2); assert!(row(me(&mut h), "stats").contains(&"gpu".to_string()));                    // clic dans la palette
    h.get_by_label("Note").scroll_to_me(); h.run_steps(30); h.get_by_label("Note").click(); h.run_steps(2); let after = row(me(&mut h), "bottom"); assert_eq!(after.len(), first.len() + 1); assert!(after.contains(&"note".to_string()));
    let at = after.iter().position(|i| i == "note").unwrap();
    // la sortir de l'iPad avec la souris
    let from = card(&mut h, "bottom", at); mouse(&mut h, from, pos2(from.x, 20.0)); assert!(!row(me(&mut h), "bottom").contains(&"note".to_string()));
    assert_eq!(me(&mut h).store.now.layout["cards"][0]["id"], "note");                 // ses réglages restent
    // glisser la première carte du bas après la deuxième
    let (a, b) = (card(&mut h, "bottom", 0), card(&mut h, "bottom", 1)); mouse(&mut h, a, b + Vec2::new(110.0, 0.0)); assert_eq!(row(me(&mut h), "bottom")[..2], [first[1].clone(), first[0].clone()]);
    // une mesure ne va pas en bas
    let g = card(&mut h, "stats", 0); let b = card(&mut h, "bottom", 0); let was = row(me(&mut h), "stats"); mouse(&mut h, g, b); assert_eq!(row(me(&mut h), "stats"), was); assert!(me(&mut h).drag.is_none());
    h.get_by_label("Boutons").click(); h.run_steps(2); assert_eq!(me(&mut h).section, Section::Buttons);
}

/// Centre d'une carte dans la fenêtre : on la cherche en cliquant dessus.
fn card(h: &mut Harness<'static, Option<Studio>>, r: &str, i: usize) -> egui::Pos2 {
    for y in (100..760).step_by(24) { for x in (430..1040).step_by(18) {
        let p = pos2(x as f32, y as f32); me(h).sel = None; me(h).section = Section::Layout; h.run_steps(1); click(h, p);
        if me(h).sel == Some((r.into(), i)) { return p + Vec2::new(14.0, 10.0) }
    } }
    panic!("carte {r} {i} introuvable")
}
fn click(h: &mut Harness<'static, Option<Studio>>, p: egui::Pos2) { press(h, p, true); press(h, p, false); }
fn press(h: &mut Harness<'static, Option<Studio>>, p: egui::Pos2, down: bool) { h.input_mut().events.push(egui::Event::PointerMoved(p)); h.input_mut().events.push(egui::Event::PointerButton { pos: p, button: egui::PointerButton::Primary, pressed: down, modifiers: Default::default() }); h.run_steps(1); }
fn mouse(h: &mut Harness<'static, Option<Studio>>, a: egui::Pos2, b: egui::Pos2) {
    press(h, a, true); for t in 1..=6 { h.input_mut().events.push(egui::Event::PointerMoved(a + (b - a) * (t as f32 / 6.0))); h.run_steps(1) } press(h, b, false); h.run_steps(2);
}

#[test]
fn every_card_and_every_action_can_be_opened() {
    let mut h = studio("cards"); fake(me(&mut h));
    for c in crate::model::CARDS {
        let st = me(&mut h); st.store.now.layout["pages"][0] = json!({"id": "p", "name": "P", "auto": "", "deck": true, "top": [], "stats": [], "bottom": []}); st.page = 0;
        st.drop_at(Drag::New(c.kind.into()), if c.gauge { "stats" } else { "bottom" }, 0); assert!(st.sel.is_some(), "{}", c.kind); h.run_steps(3); assert!(me(&mut h).sel.is_some(), "{}", c.kind);
    }
    me(&mut h).section = Section::Buttons;
    for i in 0..crate::model::ACTIONS.len() { let st = me(&mut h); st.store.now.buttons = json!([{"id": "b", "label": "B", "kind": "cmd", "icon": "star", "cmd": [crate::model::Action::start(i).text(), "@mic"]}]); let was = st.store.now.buttons.clone(); h.run_steps(3); assert_eq!(me(&mut h).store.now.buttons, was) }
}

#[test]
fn buttons_pick_images_and_undo() {
    let mut h = studio("buttons"); me(&mut h).section = Section::Buttons; h.run_steps(2); let n = me(&mut h).store.now.buttons.as_array().unwrap().len();
    h.get_by_label("Supprimer ce bouton (Ctrl+Z pour annuler)").click(); h.run_steps(2); assert_eq!(me(&mut h).store.now.buttons.as_array().unwrap().len(), n - 1); assert!(me(&mut h).store.now.buttons.as_array().unwrap().iter().any(|b| b["kind"] == "media"));
    me(&mut h).store.save(); h.key_press_modifiers(egui::Modifiers::COMMAND, egui::Key::Z); h.run_steps(2); assert_eq!(me(&mut h).store.now.buttons.as_array().unwrap().len(), n);
    me(&mut h).pick("icon-d", true); h.run_steps(2); h.get_by_label("trophy").click(); h.run_steps(3); assert_eq!(me(&mut h).store.now.buttons[0]["icon"], "trophy"); assert_eq!(me(&mut h).store.now.buttons[0]["kind"], "cmd");
    // image d'un jeu : copiée, puis remplacée
    let st = me(&mut h); let (dir, png) = (st.store.dir.clone(), repo().join("studio/icon.png")); st.keep_image("a", "fond", &png).unwrap(); fs::write(dir.join("x.jpg"), "x").unwrap(); st.keep_image("a", "fond", &dir.join("x.jpg")).unwrap();
    assert!(dir.join("images/a-fond.jpg").exists() && !dir.join("images/a-fond.png").exists()); assert!(st.keep_image("a", "fond", &dir.join("config.json")).is_err());
}

#[test]
fn theme_presets_and_services() {
    let mut h = studio("theme"); me(&mut h).section = Section::Theme; h.run_steps(2); h.get_by_label("Néon").click(); h.run_steps(3);
    let t = me(&mut h).store.now.layout["theme"].clone(); assert_eq!((s(&t["vars"], "--teal"), s(&t, "fx")), ("#b14bff", "rain"));
    let st = me(&mut h); st.section = Section::Services; st.store.now.config["imap"] = json!({"name": "Mail", "host": "imap.exemple.fr"}); h.run_steps(3); let c = &me(&mut h).store.now.config; assert_eq!(c["imap"]["host"], "imap.exemple.fr"); assert!(c["notion"].is_null());
}

#[test]
fn pictures() {
    let Some(out) = std::env::var_os("IPAD_STUDIO_SHOTS").map(PathBuf::from) else { return };
    fs::create_dir_all(&out).unwrap(); let mut h = studio("shots"); fake(me(&mut h));
    for (sec, name, _) in SECTIONS { let st = me(&mut h); st.section = *sec; fake(st); if *sec == Section::Layout { st.sel = Some(("bottom".into(), 0)) } h.run_steps(8); h.render().unwrap().save(out.join(format!("{}.png", crate::model::slug(name)))).unwrap() }
    let st = me(&mut h); st.section = Section::Layout; st.sel = None; for t in 1..crate::model::TEMPLATES.len() - 1 { let st = me(&mut h); st.page = crate::model::add_page(&mut st.store.now.layout, &crate::model::TEMPLATES[t]); fake(st); h.run_steps(8); h.render().unwrap().save(out.join(format!("page-{t}.png"))).unwrap() }
    me(&mut h).pick("icon-d", true); h.run_steps(6); h.render().unwrap().save(out.join("pictos.png")).unwrap();
}
