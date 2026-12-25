//! Ce que le Studio sait du dashboard : les cartes qui existent, leurs tailles, les actions des boutons, les couleurs.
//! Aucune interface ici : tout se teste avec `cargo test`.

use serde_json::{Value, json};

pub const WIN: bool = cfg!(windows);
pub const ROWS: [&str; 3] = ["top", "stats", "bottom"];

/// Une carte que l'on peut poser sur l'iPad.
pub struct Card {
    /// Identifiant d'une carte fournie (`clock`), ou type d'une carte que l'on crée (`note`).
    pub kind: &'static str,
    pub name: &'static str,
    pub about: &'static str,
    pub icon: &'static str,
    pub color: &'static str,
    /// Titre affiché sur l'iPad si l'utilisateur n'en choisit pas.
    pub title: &'static str,
    /// Créée autant de fois que l'on veut (note, commande…), ou une seule par page (horloge…).
    pub custom: bool,
    pub gauge: bool,
    pub windows_only: bool,
}

const fn card(kind: &'static str, name: &'static str, about: &'static str, icon: &'static str, color: &'static str, title: &'static str) -> Card {
    Card { kind, name, about, icon, color, title, custom: false, gauge: false, windows_only: false }
}
const fn custom(c: Card) -> Card { Card { custom: true, ..c } }
const fn gauge(c: Card) -> Card { Card { gauge: true, ..c } }
const fn windows(c: Card) -> Card { Card { windows_only: true, ..c } }

pub const CARDS: &[Card] = &[
    card("clock", "Horloge", "Heure, date, météo du moment", "clock", "#35d6bf", ""),
    card("media", "Musique", "Titre, pochette, lecture, volume", "music", "#35d6bf", ""),
    windows(card("games", "Jeux", "Tes jeux, et le jeu en cours en grand", "gamepad", "#35d6bf", "MES JEUX")),
    card("discord", "Discord", "Salon vocal, micro, casque, volume", "headphones", "#8c96ff", "DISCORD"),
    card("sounds", "Bruitages", "Les sons de Discord et les tiens", "music", "#35d6bf", "BRUITAGES"),
    card("claude", "Claude", "Utilisation et sessions Claude Code", "robot", "#a78bfa", "CLAUDE"),
    card("trams", "Trams", "Prochains passages TCL (Lyon)", "pin", "#35d6bf", "TRAMS"),
    card("notion", "Tâches Notion", "Tâches du jour et prochain DS", "check", "#7fd1ae", "AUJOURD'HUI"),
    card("mail", "Mails", "Gmail et IMAP : les urgents", "mail", "#ff8ab4", "MAILS URGENTS"),
    custom(card("note", "Note", "Texte et cases à cocher sur l'iPad", "pencil", "#f5c451", "NOTE")),
    custom(card("agenda", "Agenda", "Google, Outlook, ADE… par lien .ics", "calendar", "#8c96ff", "AGENDA")),
    custom(card("weather", "Prévisions", "Météo des 6 prochains jours", "cloud", "#56d6e6", "MÉTÉO")),
    custom(card("countdown", "Compte à rebours", "Jours avant une date", "star", "#a78bfa", "COMPTE À REBOURS")),
    custom(card("timer", "Minuteur", "Travail / pause (Pomodoro)", "bell", "#ff8ab4", "MINUTEUR")),
    custom(card("rss", "Actus", "Titres de tes sites (flux RSS)", "globe", "#ff8ab4", "ACTUS")),
    custom(card("photo", "Photos", "Une image ou un diaporama", "image", "#35d6bf", "")),
    custom(card("graph", "Courbes", "5 minutes de CPU, GPU, température…", "chart", "#56d6e6", "COURBES")),
    custom(card("procs", "Programmes", "Ce qui utilise le plus le PC", "bolt", "#f5c451", "PROGRAMMES")),
    custom(card("mixer", "Volumes", "Le volume de chaque app", "music", "#35d6bf", "VOLUMES")),
    custom(card("launcher", "Raccourcis", "Une grille de boutons en plus", "rocket", "#35d6bf", "RACCOURCIS")),
    custom(card("command", "Commande", "Le résultat de ta propre commande", "terminal", "#7fd1ae", "COMMANDE")),
    gauge(card("cpu", "CPU", "Processeur", "bolt", "#56d6e6", "CPU")),
    gauge(card("ram", "RAM", "Mémoire", "chart", "#a78bfa", "RAM")),
    gauge(card("temp", "Température", "Rouge à partir de 90 °C", "fire", "#f5c451", "TEMP")),
    gauge(card("gpu", "GPU", "Carte graphique", "gamepad", "#7fd1ae", "GPU")),
    gauge(card("disk", "Disque", "Espace utilisé", "folder", "#ff8ab4", "DISQUE")),
    gauge(card("net", "Réseau", "Débit et ping", "wifi", "#35d6bf", "RÉSEAU")),
    gauge(card("ping", "Ping", "Temps de réponse d'Internet", "wifi", "#35d6bf", "PING")),
    gauge(card("battery", "Batterie", "Batterie du PC portable", "bolt", "#7fd1ae", "BATTERIE")),
    gauge(custom(card("gauge", "Ma mesure", "Un nombre donné par ta commande", "terminal", "#a78bfa", "MESURE"))),
];

pub fn info(kind: &str) -> Option<&'static Card> { CARDS.iter().find(|c| c.kind == kind) }

// ---- Lecture facile d'un JSON que l'utilisateur a pu modifier à la main ----

pub fn s<'a>(v: &'a Value, key: &str) -> &'a str { v[key].as_str().unwrap_or("") }

/// Liste `v[key]`, créée si elle manque ou si ce n'est pas une liste.
pub fn list<'a>(v: &'a mut Value, key: &str) -> &'a mut Vec<Value> {
    if !v.is_object() { *v = json!({}) }
    if !v[key].is_array() { v[key] = json!([]) }
    v[key].as_array_mut().unwrap()
}

pub fn remove(v: &mut Value, key: &str) { if let Some(o) = v.as_object_mut() { o.shift_remove(key); } }

/// Type d'une carte posée : le sien si elle est fournie, celui de sa fiche si l'utilisateur l'a créée.
pub fn kind_of<'a>(layout: &'a Value, id: &'a str) -> &'a str {
    layout["cards"].as_array().and_then(|l| l.iter().find(|c| c["id"] == id)).map_or(id, |c| s(c, "type"))
}

pub fn card_mut<'a>(layout: &'a mut Value, id: &str) -> Option<&'a mut Value> { list(layout, "cards").iter_mut().find(|c| c["id"] == id) }

pub fn slug(text: &str) -> String {
    let plain: String = text.to_lowercase().chars().map(|c| match c { 'à' | 'â' | 'ä' => 'a', 'é' | 'è' | 'ê' | 'ë' => 'e', 'î' | 'ï' => 'i', 'ô' | 'ö' => 'o', 'ù' | 'û' | 'ü' => 'u', 'ç' => 'c', c => c }).collect();
    let parts: Vec<_> = plain.split(|c: char| !c.is_ascii_alphanumeric()).filter(|p| !p.is_empty()).collect();
    let mut out = parts.join("-"); out.truncate(28);
    if out.is_empty() { "x".into() } else { out }
}

/// Identifiant libre, tiré d'un nom : `note`, `note-2`, `note-3`…
pub fn free_id(base: &str, taken: impl Fn(&str) -> bool) -> String {
    let base = slug(base);
    (1..).map(|n| if n == 1 { base.clone() } else { format!("{base}-{n}") }).find(|i| !taken(i)).unwrap()
}

// ---- Mise en page ----

fn place(id: &str, size: u8) -> Value { json!({"id": id, "size": size}) }
#[cfg(test)]
fn places(ids: &[(&str, u8)]) -> Value { ids.iter().map(|(i, n)| place(i, *n)).collect() }

/// Pages prêtes à l'emploi : (nom, description, haut, mesures, bas). Une carte à créer est écrite `+type`.
pub type Template = (&'static str, &'static str, &'static [(&'static str, u8)], &'static [(&'static str, u8)], &'static [(&'static str, u8)]);
pub const TEMPLATES: &[Template] = &[
    ("Jeu", "Jeux, Discord et Claude", &[("clock", 2), ("media", 2)], &[("cpu", 2), ("ram", 2), ("temp", 2), ("gpu", 2), ("net", 2)], &[("games", 2), ("discord", 1), ("claude", 1)]),
    ("Travail", "Trams, tâches, mails et Claude", &[("clock", 2), ("media", 2)], &[("cpu", 2), ("ram", 2), ("temp", 2), ("disk", 2), ("net", 2)], &[("trams", 2), ("notion", 2), ("mail", 2), ("claude", 2)]),
    ("Étudiant", "Agenda, note, minuteur, compte à rebours", &[("clock", 2), ("media", 2)], &[("cpu", 2), ("ram", 2), ("battery", 2), ("net", 2)], &[("+agenda", 2), ("+note", 2), ("+timer", 1), ("+countdown", 1)]),
    ("Performances", "Grandes courbes et programmes gourmands", &[("clock", 2), ("media", 2)], &[("cpu", 2), ("gpu", 2), ("temp", 2), ("ram", 2), ("disk", 2), ("net", 2)], &[("+graph", 3), ("+procs", 2)]),
    ("Stream", "Raccourcis, volumes de chaque app, vocal", &[("clock", 2), ("+launcher", 2)], &[("cpu", 2), ("gpu", 2), ("temp", 2), ("ping", 2), ("net", 2)], &[("+mixer", 2), ("discord", 1), ("+rss", 2)]),
    ("Vocal", "Discord, bruitages et volumes", &[("clock", 2), ("media", 2)], &[("cpu", 2), ("ram", 2), ("temp", 2), ("ping", 2), ("net", 2)], &[("discord", 1), ("sounds", 2), ("+mixer", 2)]),
    ("Salon", "Horloge, musique, photos et météo", &[("clock", 2), ("media", 2)], &[], &[("+photo", 3), ("+weather", 1)]),
    ("Page vide", "À remplir comme tu veux", &[("clock", 2), ("media", 2)], &[], &[]),
];

/// Sous Linux, un modèle fait pour des cartes Windows (jeux) n'est pas proposé.
pub fn offered(t: &Template) -> bool { WIN || !t.4.iter().any(|(k, _)| info(k.trim_start_matches('+')).is_some_and(|c| c.windows_only)) }

/// Ajoute une page tirée d'un modèle, avec les cartes qu'elle demande. Renvoie son numéro.
pub fn add_page(layout: &mut Value, t: &Template) -> usize {
    let id = free_id(t.0, |i| layout["pages"].as_array().is_some_and(|l| l.iter().any(|p| p["id"] == i)));
    let mut page = json!({"id": id, "name": t.0, "auto": "", "deck": true});
    for (row, ids) in [("top", t.2), ("stats", t.3), ("bottom", t.4)] {
        let mut out = vec![];
        for (kind, size) in ids {
            let bare = kind.trim_start_matches('+');
            if !WIN && info(bare).is_some_and(|c| c.windows_only) { continue }
            let id = if kind.starts_with('+') { add_card(layout, bare) } else { bare.to_string() };
            out.push(place(&id, *size));
        }
        page[row] = out.into();
    }
    list(layout, "pages").push(page);
    list(layout, "pages").len() - 1
}

/// Crée une carte personnelle avec des réglages de départ. Renvoie son identifiant.
pub fn add_card(layout: &mut Value, kind: &str) -> String {
    let id = free_id(kind, |i| info(i).is_some_and(|c| !c.custom) || layout["cards"].as_array().is_some_and(|l| l.iter().any(|c| c["id"] == i)));
    let mut c = json!({"id": id, "type": kind, "title": ""});
    let extra = match kind {
        "note" => json!({"text": "# À faire\n[ ] Une chose à cocher\n[ ] Une autre"}),
        "timer" => json!({"work": 25, "rest": 5}),
        "graph" => json!({"curves": ["cpu", "gpu", "temp"]}),
        "photo" => json!({"path": "", "every": 5}),
        "command" => json!({"cmd": "", "every": 60, "big": false}),
        "gauge" => json!({"cmd": "", "every": 10, "unit": "%", "max": 100}),
        "countdown" => json!({"events": []}),
        "launcher" => json!({"buttons": []}),
        "agenda" => json!({"days": 7}),
        "rss" => json!({"url": "https://www.lemonde.fr/rss/une.xml"}),
        _ => json!({}),
    };
    for (k, v) in extra.as_object().unwrap() { c[k] = v.clone() }
    list(layout, "cards").push(c);
    id
}

/// Rend une mise en page complète et sûre : au moins une page, des cartes sous la forme {id, size}.
pub fn normalize(layout: &mut Value, gaming: bool) {
    if !layout.is_object() { *layout = json!({}) }
    list(layout, "cards").retain(|c| info(s(c, "type")).is_some_and(|i| i.custom) && c["id"].is_string());
    if list(layout, "pages").iter().all(|p| !p.is_object()) {
        list(layout, "pages").clear();
        add_page(layout, &TEMPLATES[if gaming && WIN { 0 } else { 1 }]);
    }
    let known: Vec<String> = layout["cards"].as_array().unwrap().iter().map(|c| s(c, "id").to_string()).collect();
    let pages = list(layout, "pages");
    pages.retain(|p| p.is_object());
    for (n, p) in pages.iter_mut().enumerate() {
        if !p["id"].is_string() { p["id"] = format!("p{}", n + 1).into() }
        if !p["name"].is_string() { p["name"] = format!("Page {}", n + 1).into() }
        if !p["deck"].is_boolean() { p["deck"] = true.into() }
        for row in ROWS {
            for c in list(p, row).iter_mut() {
                if let Some(id) = c.as_str() { *c = place(id, 2) }
                if c.is_object() && !c["size"].is_u64() { c["size"] = 2.into() }
            }
            list(p, row).retain(|c| c["id"].as_str().is_some_and(|i| known.iter().any(|k| k == i) || info(i).is_some_and(|c| !c.custom)));
        }
    }
}

/// Supprime les cartes personnelles qui ne sont plus posées nulle part, sauf celles où l'on a écrit quelque chose.
pub fn placed(layout: &Value, id: &str) -> bool {
    layout["pages"].as_array().is_some_and(|l| l.iter().any(|p| ROWS.iter().any(|r| p[*r].as_array().is_some_and(|l| l.iter().any(|c| c["id"] == id)))))
}

// ---- Tailles : le même calcul que `widths()` et `size()` dans dashboard/app.js, en pixels de l'iPad (1024 × 768) ----

pub const GAP: f32 = 12.0;
pub const WIDTH: f32 = 996.0;

pub fn widths(row: &str, cards: &[Value]) -> Vec<f32> {
    if cards.is_empty() { return vec![] }
    let stats = row == "stats";
    let room = WIDTH - GAP * (cards.len() - 1) as f32;
    let weight = |c: &Value| if stats { 1.0 } else { c["size"].as_f64().unwrap_or(2.0) as f32 - 1.0 };
    let fixed: Vec<f32> = cards.iter().map(|c| match (stats, s(c, "id")) { (true, "net") => 236.0, (true, _) => 0.0, (_, "clock") => 394.0, _ if c["size"] == 1 => 230.0, _ => 0.0 }).collect();
    let sum: f32 = fixed.iter().sum();
    let flex: f32 = cards.iter().zip(&fixed).filter(|(_, w)| **w == 0.0).map(|(c, _)| weight(c)).sum();
    let mut out: Vec<f32> = cards.iter().zip(&fixed).map(|(c, w)| if flex == 0.0 { room * w / sum } else if *w > 0.0 { *w } else { (room - sum) * weight(c) / flex }.floor()).collect();
    let total: f32 = out.iter().sum();
    *out.last_mut().unwrap() += room - total;
    out
}

/// Hauteur des rangées (haut, mesures, bas, boutons) ; 0 = absente.
pub fn heights(page: &Value, deck: bool) -> [f32; 4] {
    let n = |r: &str| page[r].as_array().map_or(0, |l| l.len()) > 0;
    let has = [n("top"), n("stats"), n("bottom")];
    let mut left = 740.0;
    let mut out = [0.0; 4];
    if deck { out[3] = 98.0; left -= 98.0 }
    let last = if has[2] { 2 } else if has[0] { 0 } else { 1 };
    for i in 0..3 { if has[i] && i != last { out[i] = [232.0, 84.0, 0.0][i]; left -= out[i] + GAP } }
    if deck { left -= GAP }
    if has[last] { out[last] = if last == 1 { left.min(84.0) } else { left } }
    out
}

/// Largeur sous laquelle une carte n'est plus lisible.
fn least(id: &str, row: &str) -> f32 {
    match id { "clock" => 370.0, "media" => 330.0, "games" => 340.0, "net" => 200.0, _ if row == "stats" => 104.0, _ => 190.0 }
}

pub fn fits(row: &str, cards: &[Value]) -> bool { widths(row, cards).iter().zip(cards).all(|(w, c)| *w >= least(s(c, "id"), row)) }

/// Une carte a-t-elle le droit d'aller dans cette rangée ?
pub fn allowed(layout: &Value, id: &str, row: &str) -> bool {
    info(kind_of(layout, id)).is_some_and(|c| c.gauge == (row == "stats")) && !(id == "games" && row == "top")
}

/// Pose une carte (ou la déplace). `from` : (rangée, numéro) si elle est déjà sur la page. Renvoie sa place, ou pourquoi c'est refusé.
pub fn put(layout: &mut Value, page: usize, id: &str, from: Option<(&str, usize)>, row: &str, mut at: usize) -> Result<(String, usize), &'static str> {
    if !allowed(layout, id, row) {
        return Err(if row == "stats" { "Cette rangée est réservée aux mesures" } else if id == "games" { "Les jeux sont trop hauts pour la rangée du haut" } else { "Les mesures vont dans la rangée du milieu" });
    }
    let p = &mut layout["pages"][page];
    if from.is_none() && ROWS.iter().any(|r| p[*r].as_array().is_some_and(|l| l.iter().any(|c| c["id"] == id))) { return Err("Cette carte est déjà sur la page") }
    let before = p.clone();
    let c = match from {
        Some((r, i)) => { if r == row && i < at { at -= 1 } list(p, r).remove(i) }
        None => place(id, if ["discord", "claude", "timer", "countdown", "weather"].contains(&id) { 1 } else { 2 }),
    };
    let l = list(p, row);
    let at = at.min(l.len());
    l.insert(at, c);
    if !fits(row, l) {
        if from.is_none_or(|f| f.0 != row) && id != "clock" { l[at]["size"] = 1.into() }          // essayer en petit
        if !fits(row, l) {
            for c in l.iter_mut() { if s(c, "id") != "media" && s(c, "id") != "games" && row != "stats" { c["size"] = 1.into() } }     // puis serrer les voisines
        }
        if !fits(row, l) { *p = before; return Err("Pas assez de place : retire une carte de cette rangée") }
    }
    Ok((row.into(), at))
}

// ---- Boutons ----

/// Une étape d'un bouton, telle que l'utilisateur la voit.
#[derive(Clone, PartialEq, Debug)]
pub enum Action { App(String), Open(String), Page(String), Media(String), Volume(String, String), Mic, Capture, Captures, Lock, Keys(String), Sound(String), Discord(String), Shell(String) }

pub const ACTIONS: &[(&str, bool)] = &[("Ouvrir une app", false), ("Ouvrir un site, un fichier ou un dossier", false), ("Changer de page sur l'iPad", false), ("Musique", false), ("Volume", false), ("Couper / remettre le micro", false),
    ("Capture d'écran", false), ("Ouvrir mes captures", false), ("Verrouiller le PC", false), ("Raccourci clavier", true), ("Bruitage", false), ("Discord", false), ("Commande", false)];

impl Action {
    pub fn parse(cmd: &str) -> Action {
        let (name, arg) = cmd.trim().split_once(' ').unwrap_or((cmd.trim(), ""));
        let arg = arg.trim().to_string();
        match name {
            "@app" => Action::App(arg), "@open" => Action::Open(arg), "@page" => Action::Page(arg), "@media" => Action::Media(arg),
            "@volume" => { let (app, step) = arg.rsplit_once(' ').unwrap_or(("", &arg)); Action::Volume(app.into(), step.into()) }
            "@mic" => Action::Mic, "@capture" => Action::Capture, "@captures" => Action::Captures, "@lock" => Action::Lock,
            "@keys" => Action::Keys(arg), "@sound" => Action::Sound(arg), "@discord" => Action::Discord(arg),
            _ => Action::Shell(cmd.into()),
        }
    }
    pub fn text(&self) -> String {
        match self {
            Action::App(a) => format!("@app {a}"), Action::Open(a) => format!("@open {a}"), Action::Page(a) => format!("@page {a}"), Action::Media(a) => format!("@media {a}"),
            Action::Volume(app, step) if app.is_empty() => format!("@volume {step}"), Action::Volume(app, step) => format!("@volume {app} {step}"),
            Action::Mic => "@mic".into(), Action::Capture => "@capture".into(), Action::Captures => "@captures".into(), Action::Lock => "@lock".into(),
            Action::Keys(a) => format!("@keys {a}"), Action::Sound(a) => format!("@sound {a}"), Action::Discord(a) => format!("@discord {a}"), Action::Shell(a) => a.clone(),
        }
    }
    /// Place dans `ACTIONS`.
    pub fn index(&self) -> usize {
        match self { Action::App(_) => 0, Action::Open(_) => 1, Action::Page(_) => 2, Action::Media(_) => 3, Action::Volume(..) => 4, Action::Mic => 5, Action::Capture => 6, Action::Captures => 7, Action::Lock => 8, Action::Keys(_) => 9, Action::Sound(_) => 10, Action::Discord(_) => 11, Action::Shell(_) => 12 }
    }
    pub fn start(index: usize) -> Action {
        match index { 0 => Action::App("".into()), 1 => Action::Open("https://".into()), 2 => Action::Page("next".into()), 3 => Action::Media("play".into()), 4 => Action::Volume("".into(), "mute".into()), 5 => Action::Mic, 6 => Action::Capture, 7 => Action::Captures, 8 => Action::Lock,
            9 => Action::Keys("ctrl+shift+m".into()), 10 => Action::Sound("s-2".into()), 11 => Action::Discord("mute".into()), _ => Action::Shell("".into()) }
    }
}

/// `cmd` d'un bouton : une commande, ou une liste.
pub fn steps(cmd: &Value) -> Vec<Action> {
    match cmd { Value::Array(l) => l.iter().filter_map(|c| c.as_str()).map(Action::parse).collect(), Value::String(c) => vec![Action::parse(c)], _ => vec![] }
}
pub fn command(steps: &[Action]) -> Value { if let [one] = steps { one.text().into() } else { steps.iter().map(|a| Value::from(a.text())).collect() } }

/// Boutons prêts à ajouter : (nom, pictogramme, commande).
pub const IDEAS: &[(&str, &str, &str)] = &[("YouTube", "play", "@open https://www.youtube.com"), ("Twitch", "video", "@open https://www.twitch.tv"), ("Netflix", "tv", "@open https://www.netflix.com"), ("Musique", "music", "@open https://music.youtube.com"),
    ("Capture", "camera", "@capture"), ("Mes captures", "folder", "@captures"), ("Micro", "mic", "@mic"), ("Verrouiller", "lock", "@lock"), ("Page suivante", "next", "@page next"), ("Muet", "bell", "@volume mute"),
    ("ChatGPT", "chat", "@open https://chatgpt.com"), ("Claude", "robot", "@open https://claude.ai"), ("GitHub", "code", "@open https://github.com")];

// ---- Couleurs ----

pub type Rgb = [u8; 3];
pub fn hex(text: &str) -> Option<Rgb> {
    let t = text.strip_prefix('#').filter(|t| t.len() == 6 && t.is_ascii())?;
    Some([u8::from_str_radix(&t[0..2], 16).ok()?, u8::from_str_radix(&t[2..4], 16).ok()?, u8::from_str_radix(&t[4..6], 16).ok()?])
}
pub fn to_hex(c: Rgb) -> String { format!("#{:02x}{:02x}{:02x}", c[0], c[1], c[2]) }
fn mix(a: Rgb, b: Rgb, t: f32) -> Rgb { std::array::from_fn(|i| (a[i] as f32 + (b[i] as f32 - a[i] as f32) * t).round() as u8) }
fn light(c: Rgb) -> f32 { (0.299 * c[0] as f32 + 0.587 * c[1] as f32 + 0.114 * c[2] as f32) / 255.0 }

pub struct Preset { pub name: &'static str, pub bg: &'static str, pub card: &'static str, pub text: &'static str, pub accent: &'static str, pub fx: &'static str }
const fn preset(name: &'static str, bg: &'static str, card: &'static str, text: &'static str, accent: &'static str, fx: &'static str) -> Preset { Preset { name, bg, card, text, accent, fx } }
pub const PRESETS: &[Preset] = &[
    preset("Nuit", "#06080c", "#0e1219", "#eef2f7", "#35d6bf", ""),
    preset("Néon", "#07040f", "#140c26", "#f3edff", "#b14bff", "rain"),
    preset("Tokyo", "#050a18", "#0b1530", "#e8f0ff", "#ff2e97", "rain"),
    preset("Cyber", "#04090b", "#08181d", "#e2fbff", "#00e5ff", ""),
    preset("Braise", "#0d0604", "#1d0f0a", "#fff0e6", "#ff7a2f", "embers"),
    preset("Noël", "#0a0d14", "#1a1418", "#fff6f0", "#ff4d5e", "snow"),
    preset("Forêt", "#050b08", "#0d1a14", "#eaf7ef", "#4fd18b", ""),
    preset("Sakura", "#120810", "#241422", "#ffeef7", "#ff8ac4", "stars"),
    preset("Or noir", "#000000", "#0d0c09", "#f7f1e1", "#e8b949", ""),
    preset("Jour", "#dfe5ee", "#ffffff", "#16202e", "#2f7df6", ""),
];

/// Variables de style envoyées à l'iPad, calculées à partir de quelques choix simples.
pub fn theme_vars(t: &Value) -> Value {
    let pick = |k: &str, other: &str| hex(s(t, k)).or(hex(other)).unwrap();
    let (bg, card, text, accent) = (pick("bg", "#06080c"), pick("card", "#0e1219"), pick("text", "#eef2f7"), pick("accent", "#35d6bf"));
    let up: Rgb = if light(card) > 0.5 { [0, 0, 0] } else { [255, 255, 255] };
    let alpha = t["opacity"].as_f64().unwrap_or(100.0).clamp(20.0, 100.0) / 100.0;
    let rgba = |c: Rgb, a: f64| if a >= 1.0 { to_hex(c) } else { format!("rgba({},{},{},{:.2})", c[0], c[1], c[2], a) };
    let over = |a: f64| format!("rgba({},{},{},{:.2})", up[0], up[1], up[2], a);
    let mut v = json!({"--bg": to_hex(bg), "--card": rgba(card, alpha), "--hi": rgba(mix(card, up, 0.045), alpha), "--fade": rgba(card, 0.0), "--tx": to_hex(text), "--mut": to_hex(mix(text, card, 0.42)), "--teal": to_hex(accent),
        "--on": if light(accent) > 0.45 { "#07100e" } else { "#ffffff" }, "--r": format!("{}px", t["radius"].as_u64().unwrap_or(18).min(40))});
    // derrière une carte transparente, un gris opaque ferait tache : du blanc (ou du noir) léger suit le fond
    if alpha < 1.0 { v["--line"] = over(0.12).into(); v["--pill"] = over(0.12).into() } else { v["--line"] = to_hex(mix(card, up, 0.07)).into(); v["--pill"] = to_hex(mix(card, up, 0.065)).into() }
    if light(card) > 0.5 { v["--glass"] = over(0.10).into() }
    for (k, var) in [("cyan", "--cyan"), ("purple", "--purple"), ("amber", "--amber"), ("pink", "--pink"), ("green", "--green"), ("indigo", "--indigo")] { if let Some(c) = hex(s(t, k)) { v[var] = to_hex(c).into() } }
    v
}

/// Pictogrammes, lus dans le fichier de l'iPad lui-même : une seule liste pour les deux.
pub fn icons() -> Vec<(String, String)> {
    let js = include_str!("../../dashboard/app.js");
    let body = js.split("var ICON = {").nth(1).and_then(|r| r.split("\n  };").next()).unwrap_or("");
    body.lines().filter_map(|l| { let (name, rest) = l.trim().split_once(": '")?; Some((name.to_string(), rest.trim_end_matches(',').trim_end_matches('\'').to_string())) }).collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    fn page(layout: &Value) -> &Value { &layout["pages"][0] }
    fn ids(v: &Value) -> Vec<&str> { v.as_array().unwrap().iter().map(|c| s(c, "id")).collect() }

    #[test]
    fn widths_follow_the_ipad() {
        let w = widths("bottom", places(&[("games", 2), ("discord", 1), ("claude", 1)]).as_array().unwrap());
        assert_eq!(w, [512.0, 230.0, 230.0]);
        assert_eq!(widths("top", places(&[("clock", 2), ("media", 2)]).as_array().unwrap()), [394.0, 590.0]);
        assert_eq!(widths("bottom", places(&[("a", 1), ("b", 1)]).as_array().unwrap()), [492.0, 492.0]);
        for n in 1..8 { let l: Vec<_> = (0..n).map(|i| place(&format!("g{i}"), 2)).collect(); assert_eq!(widths("stats", &l).iter().sum::<f32>() + GAP * (n - 1) as f32, WIDTH) }
        assert_eq!(widths("top", &[]), [0f32; 0]);
    }

    #[test]
    fn heights_fill_the_screen() {
        let mut l = json!({}); add_page(&mut l, &TEMPLATES[0]);
        assert_eq!(heights(page(&l), true), [232.0, 84.0, 290.0, 98.0]);
        l["pages"][0]["bottom"] = json!([]); assert_eq!(heights(page(&l), true), [534.0, 84.0, 0.0, 98.0]);
        l["pages"][0]["top"] = json!([]); assert_eq!(heights(page(&l), false), [0.0, 84.0, 0.0, 0.0]);
    }

    #[test]
    fn every_template_is_valid_and_fits() {
        for t in TEMPLATES {
            let mut l = json!({"pages": [], "cards": []}); let n = add_page(&mut l, t);
            for row in ROWS { let c = l["pages"][n][row].as_array().unwrap(); assert!(fits(row, c), "{} {row}", t.0); assert!(c.iter().all(|c| allowed(&l, s(c, "id"), row)), "{} {row}", t.0) }
            let before = l.clone(); normalize(&mut l, true); assert_eq!(l, before);
        }
    }

    #[test]
    fn broken_files_become_usable() {
        for bad in [json!(null), json!([]), json!({"pages": 3}), json!({"pages": [4], "cards": "x"}), json!({"pages": [{"top": ["clock", "inconnue", 5, {"id": "note"}]}]})] {
            let mut l = bad; normalize(&mut l, false); assert_eq!(ids(&page(&l)["top"])[0], "clock"); assert!(l["pages"][0]["id"].is_string());
        }
        let mut l = json!({"pages": [{"top": ["clock"], "garde": 1}], "autre": 2}); normalize(&mut l, false);
        assert_eq!((&l["autre"], &l["pages"][0]["garde"]), (&json!(2), &json!(1)));      // ce que le Studio ne connaît pas est gardé
    }

    #[test]
    fn put_moves_shrinks_and_refuses() {
        let mut l = json!({"pages": [{"top": places(&[("clock", 2), ("media", 2)]), "stats": places(&[("cpu", 2), ("ram", 2), ("temp", 2), ("gpu", 2), ("net", 2)]), "bottom": places(&[("games", 2), ("discord", 1), ("claude", 1)])}]}); let row = |l: &Value, r: &str| ids(&l["pages"][0][r]).join(" ");
        assert!(put(&mut l, 0, "cpu", None, "bottom", 0).is_err() && put(&mut l, 0, "claude", None, "stats", 0).is_err() && put(&mut l, 0, "claude", None, "top", 0).is_err());
        assert_eq!(put(&mut l, 0, "games", Some(("bottom", 0)), "bottom", 3), Ok(("bottom".into(), 2))); assert_eq!(row(&l, "bottom"), "discord claude games");
        assert!(put(&mut l, 0, "games", Some(("bottom", 2)), "top", 0).is_err()); assert_eq!(row(&l, "bottom"), "discord claude games");
        let note = add_card(&mut l, "note"); assert_eq!(note, "note"); assert_eq!(add_card(&mut l, "note"), "note-2");
        assert!(put(&mut l, 0, &note, None, "bottom", 0).is_err());                      // 3 petites + les jeux : trop étroit
        assert_eq!(row(&l, "bottom"), "discord claude games");
        assert!(put(&mut l, 0, &note, None, "top", 9).is_ok()); assert_eq!(l["pages"][0]["top"][2]["size"], 1);
        assert!(put(&mut l, 0, "disk", None, "stats", 0).is_ok() && put(&mut l, 0, "ping", None, "stats", 0).is_ok() && put(&mut l, 0, "battery", None, "stats", 0).is_err());
    }

    #[test]
    fn actions_round_trip() {
        for c in ["@app Discord", "@open https://a.b/c d", "@page next", "@media play", "@volume +5", "@volume Discord.exe -10", "@volume mute", "@mic", "@capture", "@captures", "@lock", "@keys win+alt+r", "@sound s-2", "@discord mute", "code & firefox &", "@inconnu x", ""] {
            assert_eq!(Action::parse(c).text(), c); let i = Action::parse(c).index(); assert_eq!(Action::start(i).index(), i);
        }
        let many = json!(["@app Discord", "@app Steam"]); assert_eq!(command(&steps(&many)), many); assert_eq!(command(&steps(&json!("@mic"))), json!("@mic")); assert_eq!(command(&[]), json!([]));
        assert_eq!(ACTIONS.len(), 13);
    }

    #[test]
    fn themes_only_use_what_the_ipad_accepts() {
        for p in PRESETS { for opacity in [100, 70] {
            let v = theme_vars(&json!({"bg": p.bg, "card": p.card, "text": p.text, "accent": p.accent, "opacity": opacity, "cyan": "#123456"}));
            for (k, v) in v.as_object().unwrap() { let v = v.as_str().unwrap(); assert!(k.starts_with("--") && (hex(v).is_some() || (v.starts_with("rgba(") && !v.contains(' ')) || v.ends_with("px")), "{k} {v}") }
        } }
        assert_eq!(theme_vars(&json!({"bg": "url(x)"}))["--bg"], "#06080c");
    }

    #[test]
    fn icons_come_from_the_ipad_page() {
        let l = icons(); assert!(l.len() > 45, "{}", l.len());
        for c in CARDS { assert!(l.iter().any(|(n, _)| n == c.icon), "{}", c.icon) }
        for (_, i, _) in IDEAS { assert!(l.iter().any(|(n, _)| n == i), "{i}") }
        assert!(l.iter().all(|(_, svg)| svg.starts_with('<') && svg.ends_with("/>")));
    }

    #[test]
    fn slugs() { assert_eq!(slug("Soirée jeu !"), "soiree-jeu"); assert_eq!(slug("???"), "x"); assert_eq!(free_id("Été", |i| i == "ete"), "ete-2") }
}
