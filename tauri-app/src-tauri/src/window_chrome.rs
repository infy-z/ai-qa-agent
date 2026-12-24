//! OS-specific window chrome configured in Rust setup() to avoid RFC 7396
//! `app.windows` array wipeouts across Tauri platform JSON config files.

use tauri::{App, Manager};

pub fn apply_platform_window_chrome(app: &App) -> tauri::Result<()> {
    let Some(window) = app.get_webview_window("main") else {
        return Ok(());
    };

    #[cfg(target_os = "macos")]
    {
        use tauri::TitleBarStyle;
        window.set_decorations(true)?;
        window.set_title_bar_style(TitleBarStyle::Overlay)?;
        window.set_title("")?;
        // Traffic-light positioning API is unavailable in this Tauri version; Overlay style keeps default position.
    }

    #[cfg(target_os = "windows")]
    {
        window.set_decorations(false)?;
    }

    #[cfg(target_os = "linux")]
    {
        window.set_decorations(true)?;
    }

    Ok(())
}
