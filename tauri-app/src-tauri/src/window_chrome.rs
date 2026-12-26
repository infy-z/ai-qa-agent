//! OS-specific window chrome configured in Rust setup() to avoid RFC 7396
//! `app.windows` array wipeouts across Tauri platform JSON config files.
//!
//! Every platform keeps native decorations so minimize / maximize /
//! close are always present: Windows and Linux get the native title
//! bar, macOS gets traffic lights overlaid on the app header.
//! (v1.1.0 disabled Windows decorations without shipping custom
//! controls, leaving no way to minimize, maximize, or close.)

use tauri::{App, Manager};

/// Native decorations (minimize/maximize/close) on every platform.
pub fn decorations_enabled() -> bool {
    true
}

pub fn apply_platform_window_chrome(app: &App) -> tauri::Result<()> {
    let Some(window) = app.get_webview_window("main") else {
        return Ok(());
    };

    window.set_decorations(decorations_enabled())?;
    window.set_minimizable(true)?;
    window.set_maximizable(true)?;
    window.set_closable(true)?;

    #[cfg(target_os = "macos")]
    {
        use tauri::{LogicalPosition, TitleBarStyle};
        window.set_title_bar_style(TitleBarStyle::Overlay)?;
        window.set_title("")?;
        let _ = window.set_traffic_light_position(LogicalPosition::new(16.0, 18.0));
    }

    Ok(())
}

#[cfg(test)]
mod tests {
    use super::decorations_enabled;

    #[test]
    fn native_window_controls_stay_enabled() {
        // Regression: v1.1.0 set decorations(false) on Windows with no
        // custom controls, so minimize/maximize/close were missing.
        assert!(decorations_enabled());
    }
}
