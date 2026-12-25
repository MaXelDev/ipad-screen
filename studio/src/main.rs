//! iPad Screen Studio : personnaliser le dashboard de l'iPad depuis le PC (Windows et Linux).
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]          // pas de console noire sous Windows

mod app;
mod engine;
mod look;
mod model;
mod panels;
mod preview;
mod store;
#[cfg(test)]
mod ui_tests;

fn main() -> eframe::Result {
    let icon = eframe::icon_data::from_png_bytes(include_bytes!("../icon.png")).unwrap_or_default();
    let options = eframe::NativeOptions {
        viewport: eframe::egui::ViewportBuilder::default().with_title("iPad Screen Studio").with_app_id("ipad-studio").with_inner_size([1360.0, 760.0]).with_min_inner_size([1080.0, 640.0]).with_icon(icon),
        centered: true,
        ..Default::default()
    };
    eframe::run_native("iPad Screen Studio", options, Box::new(|cc| Ok(Box::new(app::Studio::new(&cc.egui_ctx, store::Store::open())))))
}
