//! Liaison avec le dashboard qui tourne, et avec l'assistant Python (`dashboard/studio.py`).
//! Le Studio se branche comme un deuxième iPad : il reçoit les mêmes données, et peut toucher les mêmes boutons.

use serde_json::{Value, json};
use std::{collections::HashMap, fs, io::{BufRead, BufReader, Write}, net::{Ipv4Addr, TcpStream}, path::{Path, PathBuf}, process::{Command, Stdio}, sync::{Arc, Mutex, mpsc}, thread, time::Duration};

pub type Data = HashMap<String, Value>;

/// Réponse d'une tâche lancée en arrière-plan : (nom de la tâche, résultat).
pub type Answer = (String, Value);

pub struct Engine {
    home: PathBuf,
    /// Dernières valeurs reçues du dashboard ; vide quand il est arrêté.
    pub data: Data,
    pub on: bool,
    messages: mpsc::Receiver<Option<Value>>,
    out: Arc<Mutex<Option<TcpStream>>>,
    answers: (mpsc::Sender<Answer>, mpsc::Receiver<Answer>),
    wake: Arc<dyn Fn() + Send + Sync>,
}

/// Une connexion, du jeton à la coupure. Chaque ligne reçue est un objet JSON.
fn listen(file: &Path, out: &Mutex<Option<TcpStream>>, send: &dyn Fn(Option<Value>) -> bool) -> Option<()> {
    let door: Value = serde_json::from_str(&fs::read_to_string(file).ok()?).ok()?;
    let mut s = TcpStream::connect_timeout(&(Ipv4Addr::LOCALHOST, door["port"].as_u64()? as u16).into(), Duration::from_secs(1)).ok()?;
    s.write_all(format!("{}\n", json!({"token": door["token"]})).as_bytes()).ok()?;
    let lines = BufReader::new(s.try_clone().ok()?).lines();
    *out.lock().unwrap() = Some(s);
    for line in lines { if let Ok(v) = serde_json::from_str(&line.ok()?) { if !send(Some(v)) { return None } } }
    Some(())
}

impl Engine {
    pub fn start(home: PathBuf, dir: PathBuf, wake: Arc<dyn Fn() + Send + Sync>) -> Engine {
        let (tx, messages) = mpsc::channel();
        let out = Arc::new(Mutex::new(None));
        let (o, w) = (out.clone(), wake.clone());
        thread::spawn(move || loop {
            let send = |v| { let ok = tx.send(v).is_ok(); w(); ok };
            listen(&dir.join("studio.json"), &o, &send);
            *o.lock().unwrap() = None;
            if !send(None) { return }              // le Studio est fermé
            thread::sleep(Duration::from_millis(1000));
        });
        Engine { home, data: Data::new(), on: false, messages, out, answers: mpsc::channel(), wake }
    }

    /// Range les messages arrivés depuis la dernière image.
    pub fn poll(&mut self) -> Vec<Answer> {
        while let Ok(m) = self.messages.try_recv() {
            match m {
                Some(Value::Object(o)) => { self.on = true; self.data.extend(o) }
                Some(_) => {}
                None => { self.on = false; self.data.clear() }
            }
        }
        self.answers.1.try_iter().collect()
    }

    /// Appuie sur un bouton du dashboard (`reload` : relire les réglages, `page-2` : changer de page).
    pub fn press(&self, id: &str) {
        if let Some(s) = self.out.lock().unwrap().as_mut() { let _ = s.write_all(format!("{}\n", json!({"cmd": id})).as_bytes()); }
    }

    fn python(&self) -> Command {
        let own = [self.home.join("runtime/python.exe"), self.home.join("windows/.venv/Scripts/python.exe")];
        let exe = own.into_iter().find(|p| cfg!(windows) && p.exists()).unwrap_or_else(|| if cfg!(windows) { "python".into() } else { "python3".into() });
        let mut c = Command::new(exe);
        c.arg(self.home.join("dashboard/studio.py")).env("PYTHONUTF8", "1");
        #[cfg(windows)] { use std::os::windows::process::CommandExt; c.creation_flags(0x0800_0000); }          // sans fenêtre noire
        c
    }

    /// Lance une commande de l'assistant sans bloquer la fenêtre. Chaque ligne de réponse arrive dans `poll()` sous le nom `job`.
    /// `input` : donné par l'entrée standard, pour qu'un mot de passe n'apparaisse jamais dans la liste des programmes.
    pub fn ask(&self, job: &str, args: &[&str], input: Option<String>) {
        let (mut c, job, tx, wake) = (self.python(), job.to_string(), self.answers.0.clone(), self.wake.clone());
        c.args(args).stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::null());
        thread::spawn(move || {
            let one = |v: Value| { let _ = tx.send((job.clone(), v)); wake() };
            let mut child = match c.spawn() { Ok(c) => c, Err(e) => return one(json!({"error": format!("Python introuvable : {e}")})) };
            if let Some(mut i) = child.stdin.take() { let _ = i.write_all(input.unwrap_or_default().as_bytes()); }
            let mut said = false;
            if let Some(o) = child.stdout.take() {
                for line in BufReader::new(o).lines().map_while(Result::ok) { if let Ok(v) = serde_json::from_str(&line) { said = true; one(v) } }
            }
            let _ = child.wait();
            if !said { one(json!({"error": "L'assistant du dashboard n'a pas répondu"})) }
        });
    }

    /// Fait un travail lent (fenêtre de choix de fichier, lecture d'images) dans un autre fil ; la réponse arrive dans `poll()`.
    pub fn later(&self, job: &str, work: impl FnOnce() -> Value + Send + 'static) {
        let (job, tx, wake) = (job.to_string(), self.answers.0.clone(), self.wake.clone());
        thread::spawn(move || { let _ = tx.send((job, work())); wake() });
    }

    /// Ouvre un assistant du dashboard dans une fenêtre de terminal (relier Discord, copier l'app sur l'iPad).
    #[cfg(windows)]
    pub fn wizard(&self, what: &str) -> bool {
        use std::os::windows::process::CommandExt;
        let script = [self.home.join("ipad_screen.py"), self.home.join("windows/ipad_screen.py")].into_iter().find(|p| p.exists());
        let exe = self.python().get_program().to_os_string();
        script.is_some_and(|s| Command::new(exe).arg(s).arg(what).creation_flags(0x10).spawn().is_ok())
    }
    #[cfg(not(windows))]
    pub fn wizard(&self, _what: &str) -> bool { false }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::net::TcpListener;

    #[test]
    fn talks_like_a_second_ipad() {
        let d = std::env::temp_dir().join(format!("ipad-studio-engine-{}", std::process::id())); fs::create_dir_all(&d).unwrap();
        let srv = TcpListener::bind("127.0.0.1:0").unwrap();
        fs::write(d.join("studio.json"), json!({"port": srv.local_addr().unwrap().port(), "token": "abc"}).to_string()).unwrap();
        let mut e = Engine::start(d.clone(), d, Arc::new(|| {}));
        let (s, _) = srv.accept().unwrap(); let mut r = BufReader::new(s.try_clone().unwrap()); let mut line = String::new();
        r.read_line(&mut line).unwrap(); assert_eq!(serde_json::from_str::<Value>(&line).unwrap()["token"], "abc");
        (&s).write_all("{\"stats\": {\"cpu\": 5}}\npas du json\n{\"ping\": {\"ms\": 3}}\n".as_bytes()).unwrap();
        let wait = |e: &mut Engine, ok: &dyn Fn(&Engine) -> bool| for _ in 0..300 { e.poll(); if ok(e) { return } thread::sleep(Duration::from_millis(10)) };
        wait(&mut e, &|e| e.data.contains_key("ping")); assert!(e.on && e.data["stats"]["cpu"] == 5);
        e.press("page-2"); line.clear(); r.read_line(&mut line).unwrap(); assert_eq!(line, "{\"cmd\":\"page-2\"}\n");
        s.shutdown(std::net::Shutdown::Both).unwrap(); drop((r, s)); wait(&mut e, &|e| !e.on); assert!(!e.on && e.data.is_empty());
    }
}
