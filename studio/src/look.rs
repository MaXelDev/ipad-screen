//! Style du Studio (nuit, violet et cyan) et petits composants réutilisés partout.

use crate::model;
use base64::Engine as _;
use eframe::egui::{self, Align2, Color32, CornerRadius, FontData, FontDefinitions, FontFamily, FontId, Frame, Margin, Rect, Response, RichText, Sense, Stroke, StrokeKind, TextEdit, TextureHandle, Ui, Vec2, pos2, vec2};
use serde_json::Value;
use std::{collections::HashMap, hash::{DefaultHasher, Hash, Hasher}, sync::Arc};

pub const BG: Color32 = Color32::from_rgb(9, 6, 19);
pub const SIDE: Color32 = Color32::from_rgb(14, 10, 28);
pub const CARD: Color32 = Color32::from_rgb(22, 16, 42);
pub const FIELD: Color32 = Color32::from_rgb(32, 24, 58);
pub const LINE: Color32 = Color32::from_rgb(47, 36, 82);
pub const TEXT: Color32 = Color32::from_rgb(241, 237, 255);
pub const MUTED: Color32 = Color32::from_rgb(154, 143, 188);
pub const VIOLET: Color32 = Color32::from_rgb(166, 92, 255);
pub const CYAN: Color32 = Color32::from_rgb(63, 224, 255);
pub const PINK: Color32 = Color32::from_rgb(255, 78, 160);
pub const GREEN: Color32 = Color32::from_rgb(80, 220, 150);
pub const RED: Color32 = Color32::from_rgb(255, 104, 112);
pub const AMBER: Color32 = Color32::from_rgb(255, 196, 84);

pub fn bold(size: f32) -> FontId { FontId::new(size, FontFamily::Name("bold".into())) }
pub fn thin(size: f32) -> FontId { FontId::new(size, FontFamily::Name("thin".into())) }
pub fn font(size: f32) -> FontId { FontId::proportional(size) }
pub fn rgb(c: model::Rgb) -> Color32 { Color32::from_rgb(c[0], c[1], c[2]) }
pub fn hex(t: &str) -> Color32 { model::hex(t).map_or(VIOLET, rgb) }

/// Polices du système (rien à fournir ni à télécharger) ; sinon celle d'egui.
fn fonts() -> FontDefinitions {
    let mut f = FontDefinitions::default();
    let base = f.families[&FontFamily::Proportional].clone();
    let sets: [(&str, &[&str]); 3] = [
        ("normal", &["C:/Windows/Fonts/segoeui.ttf", "/usr/share/fonts/adwaita-sans-fonts/AdwaitaSans-Regular.ttf", "/usr/share/fonts/google-noto-vf/NotoSans[wght].ttf", "/usr/share/fonts/abattis-cantarell-vf-fonts/Cantarell-VF.otf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]),
        ("bold", &["C:/Windows/Fonts/seguisb.ttf", "/usr/share/fonts/open-sans/OpenSans-Semibold.ttf", "/usr/share/fonts/liberation-sans-fonts/LiberationSans-Bold.ttf", "/usr/share/fonts/liberation-sans/LiberationSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]),
        ("thin", &["C:/Windows/Fonts/segoeuil.ttf", "/usr/share/fonts/open-sans/OpenSans-Light.ttf"]),
    ];
    for (name, files) in sets {
        let mut family = base.clone();
        if let Some(d) = files.iter().find_map(|p| std::fs::read(p).ok()) { f.font_data.insert(name.into(), Arc::new(FontData::from_owned(d))); family.insert(0, name.into()) }
        else if name != "normal" && f.font_data.contains_key("normal") { family.insert(0, "normal".into()) }
        f.families.insert(if name == "normal" { FontFamily::Proportional } else { FontFamily::Name(name.into()) }, family);
    }
    f
}

pub fn install(ctx: &egui::Context) {
    egui_extras::install_image_loaders(ctx);
    ctx.set_fonts(fonts());
    ctx.set_theme(egui::Theme::Dark);
    ctx.all_styles_mut(|s| {
        for (k, size) in [(egui::TextStyle::Body, 14.0), (egui::TextStyle::Button, 14.0), (egui::TextStyle::Small, 12.0), (egui::TextStyle::Monospace, 13.0)] { s.text_styles.get_mut(&k).unwrap().size = size }
        s.text_styles.insert(egui::TextStyle::Heading, bold(22.0));
        s.spacing.item_spacing = vec2(8.0, 8.0); s.spacing.button_padding = vec2(12.0, 7.0); s.spacing.interact_size.y = 30.0; s.spacing.combo_width = 120.0;
        s.spacing.scroll = egui::style::ScrollStyle::thin();
        let v = &mut s.visuals;
        v.dark_mode = true; v.panel_fill = BG; v.window_fill = CARD; v.extreme_bg_color = FIELD; v.faint_bg_color = CARD; v.override_text_color = None;
        v.window_stroke = Stroke::new(1.0, LINE); v.window_corner_radius = CornerRadius::same(16); v.menu_corner_radius = CornerRadius::same(12);
        v.selection.bg_fill = VIOLET.gamma_multiply(0.45); v.selection.stroke = Stroke::new(1.0, TEXT); v.hyperlink_color = CYAN; v.slider_trailing_fill = true;
        let w = &mut v.widgets;
        for (st, fill, edge, text) in [(&mut w.noninteractive, CARD, LINE, TEXT), (&mut w.inactive, FIELD, LINE, TEXT), (&mut w.hovered, Color32::from_rgb(44, 33, 80), VIOLET, TEXT), (&mut w.active, Color32::from_rgb(58, 42, 108), VIOLET, TEXT), (&mut w.open, FIELD, VIOLET, TEXT)] {
            st.bg_fill = fill; st.weak_bg_fill = fill; st.bg_stroke = Stroke::new(1.0, edge); st.fg_stroke = Stroke::new(1.2, text); st.corner_radius = CornerRadius::same(9); st.expansion = 0.0;
        }
    });
}

/// Images : pictogrammes de l'iPad et images reçues du dashboard.
pub struct Art { icons: HashMap<String, Arc<[u8]>>, pub names: Vec<String>, /// Logos des apps du PC : nom -> PNG en base64.
    pub apps: HashMap<String, String>, cache: HashMap<u64, Option<TextureHandle>> }

impl Default for Art {
    fn default() -> Self {
        let l = model::icons();
        let names = l.iter().map(|(n, _)| n.clone()).collect();
        // pictogrammes propres au Studio, absents de l'iPad
        let extra = [("grid", r#"<rect x="3.5" y="4" width="17" height="6.5" rx="1.8"/><rect x="3.5" y="14" width="7" height="6" rx="1.8"/><rect x="13.5" y="14" width="7" height="6" rx="1.8"/>"#), ("left", r#"<path d="M14.5 6l-6 6 6 6"/>"#), ("right", r#"<path d="M9.5 6l6 6-6 6"/>"#), ("up", r#"<path d="M6 14.500l6-6 6 6"/>"#), ("down", r#"<path d="M6 9.500l6 6 6-6"/>"#),
            ("undo", r#"<path d="M8.5 5L4 9.5 8.5 14M4 9.500h9.500a5.5 5.5 0 0 1 0 11H9"/>"#), ("redo", r#"<path d="M15.5 5L20 9.5 15.5 14M20 9.500h-9.500a5.5 5.5 0 0 0 0 11H15"/>"#), ("copy", r#"<rect x="8.5" y="8.5" width="11.5" height="11.5" rx="2.5"/><path d="M15.5 5.500A2 2 0 0 0 13.5 4H6a2 2 0 0 0-2 2v7.500a2 2 0 0 0 1.5 2"/>"#), ("eyeoff", r#"<path d="M4 4l16 16M9.9 5.800A9.7 9.7 0 0 1 12 5.500c5.5 0 9 6.5 9 6.500a16 16 0 0 1-2.5 3.200M6.3 7.400A15.5 15.5 0 0 0 3 12s3.5 6.5 9 6.500a9 9 0 0 0 4-.9"/>"#)];
        let icons = l.into_iter().chain(extra.map(|(n, b)| (n.to_string(), b.to_string()))).map(|(n, body)| (n, format!(r#"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="white" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">{body}</svg>"#).into_bytes().into())).collect();
        Art { icons, names, apps: HashMap::new(), cache: HashMap::new() }
    }
}

impl Art {
    pub fn icon(&self, ui: &Ui, name: &str, center: egui::Pos2, size: f32, color: Color32) {
        let Some(svg) = self.icons.get(name) else { ui.painter().circle_stroke(center, size * 0.28, Stroke::new(1.5, color)); return };
        egui::Image::from_bytes(format!("bytes://{name}.svg"), svg.clone()).tint(color).paint_at(ui, Rect::from_center_size(center, Vec2::splat(size)));
    }

    /// Petit bouton carré avec un pictogramme.
    pub fn button(&self, ui: &mut Ui, name: &str, tip: &str, color: Color32) -> Response {
        let (r, resp) = ui.allocate_exact_size(vec2(32.0, 32.0), Sense::click());
        let (hot, on) = (resp.hovered() || resp.has_focus(), ui.is_enabled());
        ui.painter().rect(r, 9.0, if hot && on { Color32::from_rgb(44, 33, 80) } else { FIELD }, Stroke::new(1.0, if hot && on { VIOLET } else { LINE }), StrokeKind::Inside);
        self.icon(ui, name, r.center(), 18.0, if on { color } else { color.gamma_multiply(0.3) });
        resp.widget_info(|| egui::WidgetInfo::labeled(egui::Role::Button, on, tip));
        resp.on_hover_text(tip).on_hover_cursor(egui::CursorIcon::PointingHand)
    }

    /// Image `data:image/…;base64,…`, décodée une seule fois.
    pub fn picture(&mut self, ctx: &egui::Context, uri: &str) -> Option<TextureHandle> {
        if uri.is_empty() { return None }
        let mut h = DefaultHasher::new(); uri.hash(&mut h); let key = h.finish();
        if self.cache.len() > 400 { self.cache.clear() }
        self.cache.entry(key).or_insert_with(|| {
            let data = base64::engine::general_purpose::STANDARD.decode(uri.split_once(',').map_or(uri, |p| p.1)).ok()?;
            texture(ctx, &data, 1200)
        }).clone()
    }
}

/// Décode une image et la réduit : une photo de 40 millions de pixels ne tient pas dans une texture.
pub fn texture(ctx: &egui::Context, data: &[u8], max: u32) -> Option<TextureHandle> {
    let mut im = image::load_from_memory(data).ok()?;
    if im.width() > max || im.height() > max { im = im.thumbnail(max, max) }
    let im = im.to_rgba8();
    Some(ctx.load_texture("image", egui::ColorImage::from_rgba_unmultiplied([im.width() as usize, im.height() as usize], &im), egui::TextureOptions::LINEAR))
}

/// Remplit `r` comme `background-size: cover`, avec des coins ronds.
pub fn cover(p: &egui::Painter, t: &TextureHandle, r: Rect, round: f32) {
    let (s, k) = (t.resolution_vec2(), r.aspect_ratio());
    let uv = if s.x / s.y > k { let w = k * s.y / s.x; Rect::from_min_max(pos2(0.5 - w / 2.0, 0.0), pos2(0.5 + w / 2.0, 1.0)) } else { let h = s.x / s.y / k; Rect::from_min_max(pos2(0.0, 0.5 - h / 2.0), pos2(1.0, 0.5 + h / 2.0)) };
    p.add(egui::epaint::RectShape::filled(r, round, Color32::WHITE).with_texture(t.id(), uv));
}

// ---- Composants ----

pub fn title(ui: &mut Ui, text: &str, about: &str) {
    ui.label(RichText::new(text).font(bold(24.0)).color(TEXT));
    if !about.is_empty() { ui.label(RichText::new(about).color(MUTED)); }
    ui.add_space(6.0);
}
pub fn small(ui: &mut Ui, text: &str) -> Response { ui.add(egui::Label::new(RichText::new(text).size(12.5).color(MUTED)).wrap()) }
pub fn label(ui: &mut Ui, text: &str) { ui.add_space(4.0); ui.label(RichText::new(text).font(bold(12.5)).color(MUTED)); }

/// Bloc avec un titre.
pub fn section<R>(ui: &mut Ui, name: &str, add: impl FnOnce(&mut Ui) -> R) -> R {
    let r = Frame::new().fill(CARD).stroke(Stroke::new(1.0, LINE)).corner_radius(16).inner_margin(Margin::same(16)).show(ui, |ui| {
        ui.set_width(ui.available_width());
        if !name.is_empty() { ui.label(RichText::new(name).font(bold(16.0)).color(TEXT)); ui.add_space(2.0); }
        add(ui)
    });
    ui.add_space(6.0);
    r.inner
}

fn button(ui: &mut Ui, text: &str, fill: Color32, color: Color32) -> Response {
    ui.add(egui::Button::new(RichText::new(text).font(bold(13.5)).color(color)).fill(fill).stroke(Stroke::NONE)).on_hover_cursor(egui::CursorIcon::PointingHand)
}
pub fn primary(ui: &mut Ui, text: &str) -> Response { button(ui, text, VIOLET, Color32::from_rgb(16, 4, 30)) }
pub fn plain(ui: &mut Ui, text: &str) -> Response { button(ui, text, FIELD, TEXT) }
pub fn danger(ui: &mut Ui, text: &str) -> Response { button(ui, text, RED.gamma_multiply(0.18), RED) }

pub fn toggle(ui: &mut Ui, on: &mut bool, text: &str) -> Response {
    ui.horizontal(|ui| {
        let (r, mut resp) = ui.allocate_exact_size(vec2(40.0, 22.0), Sense::click());
        let l = ui.add(egui::Label::new(text).sense(Sense::click()));
        if resp.clicked() || l.clicked() { *on = !*on; resp.mark_changed() }
        resp.widget_info(|| egui::WidgetInfo::selected(egui::Role::CheckBox, true, *on, text));
        let t = ui.ctx().animate_bool(resp.id, *on);
        ui.painter().rect(r, 11.0, FIELD.lerp_to_gamma(VIOLET, t), Stroke::new(1.0, LINE.lerp_to_gamma(VIOLET, t)), StrokeKind::Inside);
        ui.painter().circle_filled(pos2(egui::lerp(r.left() + 11.0..=r.right() - 11.0, t), r.center().y), 7.0, if *on { TEXT } else { MUTED });
        resp
    }).inner
}
/// Interrupteur relié à un réglage.
pub fn switch(ui: &mut Ui, v: &mut Value, key: &str, other: bool, text: &str) -> bool {
    let mut on = v[key].as_bool().unwrap_or(other);
    let changed = toggle(ui, &mut on, text).changed();
    if changed { v[key] = on.into() }
    changed
}

/// Choix côte à côte. Renvoie vrai si le choix change.
pub fn choices<T: PartialEq + Clone>(ui: &mut Ui, now: &mut T, all: &[(T, &str)]) -> bool {
    let mut changed = false;
    ui.horizontal_wrapped(|ui| {
        ui.spacing_mut().item_spacing.x = 5.0;
        for (v, name) in all {
            let on = now == v;
            let b = egui::Button::new(RichText::new(*name).font(if on { bold(13.0) } else { font(13.0) }).color(if on { TEXT } else { MUTED })).fill(if on { VIOLET.gamma_multiply(0.38) } else { FIELD }).stroke(Stroke::new(1.0, if on { VIOLET } else { LINE }));
            if ui.add(b).clicked() && !on { *now = v.clone(); changed = true }
        }
    });
    changed
}

pub fn text(ui: &mut Ui, v: &mut Value, key: &str, hint: &str) -> Response {
    let mut t = model::s(v, key).to_string();
    let r = ui.add(TextEdit::singleline(&mut t).hint_text(hint).desired_width(f32::INFINITY).margin(Margin::symmetric(10, 7)));
    if r.changed() { v[key] = t.into() }
    r
}
pub fn long_text(ui: &mut Ui, v: &mut Value, key: &str, hint: &str, rows: usize) -> Response {
    let mut t = model::s(v, key).to_string();
    let r = ui.add(TextEdit::multiline(&mut t).hint_text(hint).desired_rows(rows).desired_width(f32::INFINITY).margin(Margin::symmetric(10, 8)));
    if r.changed() { v[key] = t.into() }
    r
}
pub fn number(ui: &mut Ui, v: &mut Value, key: &str, range: std::ops::RangeInclusive<f64>, other: f64, suffix: &str) -> Response {
    let mut n = v[key].as_f64().unwrap_or(other);
    let r = ui.add(egui::Slider::new(&mut n, range).suffix(suffix).max_decimals(0));
    if r.changed() { v[key] = (n.round() as i64).into() }
    r
}
/// Couleur facultative : vide = celle d'origine.
pub fn color(ui: &mut Ui, v: &mut Value, key: &str, other: &str, name: &str) {
    ui.horizontal(|ui| {
        let mut c = model::hex(model::s(v, key)).or(model::hex(other)).unwrap_or([166, 92, 255]);
        if ui.color_edit_button_srgb(&mut c).changed() { v[key] = model::to_hex(c).into() }
        ui.label(name);
        if v[key].is_string() && ui.add(egui::Button::new(RichText::new("Origine").size(12.0).color(MUTED)).fill(Color32::TRANSPARENT).stroke(Stroke::NONE)).on_hover_text("Couleur d'origine").clicked() { model::remove(v, key) }
    });
}

/// Texte sur une ligne, coupé par « … » s'il dépasse. Renvoie sa largeur.
pub fn line(p: &egui::Painter, at: egui::Pos2, align: Align2, t: &str, f: FontId, c: Color32, width: f32) -> f32 {
    let mut job = egui::text::LayoutJob::simple_singleline(t.replace('\n', " "), f, c);
    job.wrap = egui::text::TextWrapping::truncate_at_width(width.max(1.0));
    let g = p.layout_job(job); let r = align.anchor_size(at, g.size());
    p.galley(r.min, g, c); r.width()
}
/// Texte sur plusieurs lignes, `rows` au plus. Renvoie sa hauteur.
pub fn wrapped(p: &egui::Painter, at: egui::Pos2, t: &str, f: FontId, c: Color32, width: f32, rows: usize) -> f32 {
    let mut job = egui::text::LayoutJob::simple(t.into(), f, c, width.max(1.0)); job.wrap.max_rows = rows;
    let g = p.layout_job(job); let h = g.size().y; p.galley(at, g, c); h
}
