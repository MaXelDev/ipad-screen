//! Réglages sur le disque : les trois mêmes fichiers que lit le dashboard (`config`, `buttons`, `layout`).
//! Enregistrés tout seuls après chaque changement, avec retour en arrière et sauvegardes.

use crate::model;
use serde_json::{Value, json};
use std::{env, fs, io, path::{Path, PathBuf}, time::{Duration, Instant, SystemTime}};

pub const NAMES: [&str; 3] = ["config", "buttons", "layout"];

#[derive(Clone, PartialEq, Default)]
pub struct Settings { pub config: Value, pub buttons: Value, pub layout: Value }

impl Settings {
    fn get(&self, i: usize) -> &Value { [&self.config, &self.buttons, &self.layout][i] }
    /// Corrige ce qui empêcherait l'interface de marcher, sans toucher au reste.
    fn tidy(&mut self) {
        if !self.config.is_object() { self.config = json!({}) }
        if !self.buttons.is_array() { self.buttons = json!([]) }
        model::normalize(&mut self.layout, self.config["mode"] == "gaming");
    }
}

pub struct Store {
    pub dir: PathBuf,
    /// Dossier de l'app installée (ou du dépôt) : `dashboard/`, Python…
    pub home: PathBuf,
    pub now: Settings,
    saved: Settings,
    undo: Vec<Settings>,
    redo: Vec<Settings>,
    changed: Option<Instant>,
    seen: [Option<SystemTime>; 3],
    checked: Instant,
    pub error: Option<String>,
}

pub fn data_dir() -> PathBuf {
    if cfg!(windows) { return PathBuf::from(env::var_os("APPDATA").unwrap_or_default()).join("ipad-screen") }
    env::var_os("XDG_CONFIG_HOME").filter(|v| !v.is_empty()).map(PathBuf::from).unwrap_or_else(|| home_dir().join(".config")).join("ipad-screen")
}
pub fn home_dir() -> PathBuf { PathBuf::from(env::var_os(if cfg!(windows) { "USERPROFILE" } else { "HOME" }).unwrap_or_default()) }

/// Où est le dashboard : à côté du programme, plus haut (pendant le développement), ou à sa place habituelle.
fn find_home() -> PathBuf {
    let mut all: Vec<PathBuf> = env::var_os("IPAD_SCREEN_HOME").map(PathBuf::from).into_iter().collect();
    if let Ok(exe) = env::current_exe() { all.extend(exe.ancestors().skip(1).map(Path::to_path_buf)) }
    all.push(if cfg!(windows) { PathBuf::from(env::var_os("LOCALAPPDATA").unwrap_or_default()).join("ipad-screen") } else { home_dir().join(".app/ipad-screen") });
    all.iter().find(|p| p.join("dashboard/studio.py").exists()).or(all.last()).cloned().unwrap_or_default()
}

/// Lit un JSON, même enregistré par le Bloc-notes (qui ajoute une marque au début).
fn read(path: &Path) -> io::Result<Value> {
    let text = fs::read_to_string(path)?;
    serde_json::from_str(text.trim_start_matches('\u{feff}')).map_err(|e| io::Error::new(io::ErrorKind::InvalidData, format!("{} : {e}", path.display())))
}

/// Écrit à côté puis remplace : le dashboard ne lit jamais un fichier à moitié écrit.
fn write(path: &Path, v: &Value) -> io::Result<()> {
    let tmp = path.with_extension("json.tmp");
    fs::write(&tmp, serde_json::to_string_pretty(v)? + "\n")?;
    fs::rename(&tmp, path)
}

impl Store {
    pub fn open() -> Store { Store::at(data_dir(), find_home()) }

    pub fn at(dir: PathBuf, home: PathBuf) -> Store {
        let mut st = Store { dir, home, now: Settings::default(), saved: Settings::default(), undo: vec![], redo: vec![], changed: None, seen: [None; 3], checked: Instant::now(), error: None };
        if let Err(e) = fs::create_dir_all(&st.dir) { st.error = Some(e.to_string()) }
        st.load();
        st.backup("ouverture");
        st
    }

    fn path(&self, i: usize) -> PathBuf { self.dir.join(NAMES[i]).with_extension("json") }
    fn stamps(&self) -> [Option<SystemTime>; 3] { std::array::from_fn(|i| fs::metadata(self.path(i)).and_then(|m| m.modified()).ok()) }

    /// Fichier de l'utilisateur, sinon l'ancien emplacement sous Linux, sinon l'exemple fourni.
    fn fetch(&mut self, i: usize) -> Value {
        let dash = self.home.join("dashboard");
        let sys = if cfg!(windows) { ".windows" } else { "" };
        for p in [self.path(i), dash.join(format!("{}.json", NAMES[i])), dash.join(format!("{}{sys}.example.json", NAMES[i]))] {
            match read(&p) {
                Ok(v) => return v,
                Err(e) if e.kind() == io::ErrorKind::InvalidData => {
                    // réglage abîmé : le garder de côté plutôt que de l'écraser au prochain enregistrement
                    let _ = fs::copy(&p, p.with_extension("json.abime"));
                    self.error = Some(format!("Fichier illisible, copie gardée à côté : {e}"));
                }
                Err(_) => {}
            }
        }
        Value::Null
    }

    fn load(&mut self) {
        self.seen = self.stamps();
        self.now = Settings { config: self.fetch(0), buttons: self.fetch(1), layout: self.fetch(2) };
        self.now.tidy();
        self.saved = self.now.clone();
        self.changed = None;
    }

    /// À appeler à chaque image. Renvoie vrai quand des réglages viennent d'être enregistrés.
    pub fn tick(&mut self) -> bool {
        if self.now != self.saved {
            let since = *self.changed.get_or_insert_with(Instant::now);
            // attendre un court calme : un curseur que l'on glisse ne doit pas écrire 60 fois par seconde
            if since.elapsed() < Duration::from_millis(300) { return false }
            return self.save();
        }
        self.changed = None;
        if self.checked.elapsed() > Duration::from_secs(1) {
            self.checked = Instant::now();
            if self.stamps() != self.seen { self.undo.push(self.saved.clone()); self.load() }          // modifié ailleurs (à la main, « Relier Discord »…)
        }
        false
    }

    pub fn pending(&self) -> bool { self.now != self.saved }

    pub fn save(&mut self) -> bool {
        self.changed = None;
        let mut done = false;
        // un autre programme a pu changer un fichier entre-temps : on ne réécrit que ceux qui ont vraiment changé ici
        for i in 0..3 {
            if self.now.get(i) == self.saved.get(i) && self.path(i).exists() { continue }
            if i != 2 && self.now.get(i) == self.saved.get(i) { continue }
            if let Err(e) = write(&self.path(i), self.now.get(i)) { self.error = Some(format!("Enregistrement impossible : {e}")); return false }
            done = true;
        }
        self.undo.push(std::mem::replace(&mut self.saved, self.now.clone()));
        if self.undo.len() > 200 { self.undo.remove(0); }
        self.redo.clear(); self.seen = self.stamps();
        done
    }

    pub fn can_undo(&self) -> bool { !self.undo.is_empty() }
    pub fn can_redo(&self) -> bool { !self.redo.is_empty() }
    pub fn undo(&mut self) { if self.pending() { self.save(); } if let Some(old) = self.undo.pop() { self.travel(old, true) } }
    pub fn redo(&mut self) { if let Some(next) = self.redo.pop() { self.travel(next, false) } }
    fn travel(&mut self, to: Settings, back: bool) {
        let here = self.saved.clone();
        let (undo, redo) = (std::mem::take(&mut self.undo), std::mem::take(&mut self.redo));
        self.now = to; self.save();
        (self.undo, self.redo) = (undo, redo);
        if back { self.redo.push(here) } else { self.undo.push(here) }
    }

    // ---- Sauvegardes, export ----

    pub fn bundle(&self) -> Value { json!({"ipad-screen": 1, "config": self.now.config, "buttons": self.now.buttons, "layout": self.now.layout}) }

    /// Remplace tout par un fichier exporté. Aucun mot de passe dedans : ils restent dans le coffre-fort de chaque PC.
    pub fn import(&mut self, path: &Path) -> Result<(), String> {
        let v = read(path).map_err(|e| e.to_string())?;
        if v["ipad-screen"] != 1 || !v["config"].is_object() || !v["buttons"].is_array() { return Err("Ce n'est pas un export d'iPad Screen Studio".into()) }
        self.backup("avant import");
        self.now = Settings { config: v["config"].clone(), buttons: v["buttons"].clone(), layout: v["layout"].clone() };
        self.now.tidy(); Ok(())
    }

    pub fn export(&self, path: &Path) -> Result<(), String> { write(path, &self.bundle()).map_err(|e| e.to_string()) }

    fn backups_dir(&self) -> PathBuf { self.dir.join("sauvegardes") }
    pub fn backups(&self) -> Vec<PathBuf> {
        let mut l: Vec<_> = fs::read_dir(self.backups_dir()).into_iter().flatten().flatten().map(|e| e.path()).filter(|p| p.extension().is_some_and(|e| e == "json")).collect();
        l.sort(); l.reverse(); l
    }

    /// Garde une copie si les réglages ont changé depuis la dernière. Les 15 plus récentes restent.
    pub fn backup(&mut self, why: &str) {
        let old = self.backups();
        if old.first().and_then(|p| read(p).ok()).is_some_and(|v| v == self.bundle()) { return }
        let n = old.first().and_then(|p| p.file_name()?.to_str()?.split(' ').next()?.parse::<u32>().ok()).unwrap_or(0) + 1;
        let _ = fs::create_dir_all(self.backups_dir());
        if let Err(e) = self.export(&self.backups_dir().join(format!("{n:05} {why}.json"))) { self.error = Some(e) }
        for p in self.backups().iter().skip(15) { let _ = fs::remove_file(p); }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn temp(name: &str) -> PathBuf { let d = env::temp_dir().join(format!("ipad-studio-test-{}-{name}", std::process::id())); let _ = fs::remove_dir_all(&d); fs::create_dir_all(&d).unwrap(); d }
    fn repo() -> PathBuf { Path::new(env!("CARGO_MANIFEST_DIR")).parent().unwrap().to_path_buf() }
    fn settle(st: &mut Store) { for _ in 0..100 { if st.tick() || !st.pending() { return } std::thread::sleep(Duration::from_millis(10)) } panic!("jamais enregistré") }

    #[test]
    fn first_run_uses_examples_and_saves_nothing() {
        let d = temp("first"); let mut st = Store::at(d.clone(), repo());
        assert!(st.now.buttons.as_array().unwrap().len() > 5 && !st.tick() && !d.join("layout.json").exists() && st.error.is_none());
    }

    #[test]
    fn saves_undoes_and_redoes() {
        let d = temp("undo"); let mut st = Store::at(d.clone(), repo()); let first = st.now.clone();
        st.now.layout["theme"]["fx"] = "snow".into(); assert!(!st.tick()); settle(&mut st);
        assert_eq!(read(&d.join("layout.json")).unwrap()["theme"]["fx"], "snow"); assert!(!d.join("config.json").exists());
        st.now.config["latitude"] = 1.into(); settle(&mut st); assert!(d.join("config.json").exists());
        st.undo(); st.undo(); assert!(st.now == first && !st.can_undo()); assert!(read(&d.join("layout.json")).unwrap()["theme"].is_null());
        st.redo(); assert_eq!(st.now.layout["theme"]["fx"], "snow"); st.redo(); assert!(!st.can_redo() && st.now.config["latitude"] == 1);
        st.now.layout["x"] = 1.into(); settle(&mut st); assert!(!st.can_redo());
    }

    #[test]
    fn outside_changes_are_read_and_broken_files_kept() {
        let d = temp("outside"); fs::write(d.join("config.json"), "\u{feff}{\"latitude\": 3}").unwrap();
        let mut st = Store::at(d.clone(), repo()); assert_eq!(st.now.config["latitude"], 3);
        std::thread::sleep(Duration::from_millis(1100)); fs::write(d.join("config.json"), "{\"latitude\": 4, \"inconnu\": true}").unwrap(); st.tick();
        assert_eq!(st.now.config, json!({"latitude": 4, "inconnu": true}));
        fs::write(d.join("buttons.json"), "[{]").unwrap(); let st = Store::at(d.clone(), repo());
        assert!(st.error.is_some() && fs::read_to_string(d.join("buttons.json.abime")).unwrap() == "[{]" && st.now.buttons.is_array());
    }

    #[test]
    fn export_import_and_backups() {
        let d = temp("export"); let mut st = Store::at(d.clone(), repo()); let f = d.join("export.json");
        st.now.config["latitude"] = 9.into(); settle(&mut st); st.export(&f).unwrap();
        st.now.config["latitude"] = 10.into(); settle(&mut st); st.import(&f).unwrap(); assert_eq!(st.now.config["latitude"], 9); settle(&mut st);
        fs::write(d.join("faux.json"), "{}").unwrap(); assert!(st.import(&d.join("faux.json")).is_err() && st.import(&d.join("absent")).is_err());
        for i in 0..20 { st.now.config["n"] = i.into(); st.backup("test") } st.backup("test"); assert_eq!(st.backups().len(), 15);
        assert!(st.backups()[0].file_name().unwrap().to_str().unwrap().starts_with("0002"));
    }
}
