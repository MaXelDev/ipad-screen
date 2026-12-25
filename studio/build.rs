//! Icône et nom du programme, visibles dans l'Explorateur de Windows.
fn main() {
    println!("cargo:rerun-if-changed=../windows/icon.ico");
    #[cfg(windows)]
    winresource::WindowsResource::new().set_icon("../windows/icon.ico").set("ProductName", "iPad Screen Studio").set("FileDescription", "iPad Screen Studio").compile().expect("ressources Windows");
}
