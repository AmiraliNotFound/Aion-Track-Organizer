use std::net::{TcpListener, TcpStream};
use std::path::PathBuf;
use std::process::{Child, Command};
use std::sync::Mutex;
use std::thread;
use std::time::{Duration, Instant};

#[cfg(target_os = "windows")]
use std::os::windows::process::CommandExt;

use tauri::{Manager, RunEvent};

struct BackendState(Mutex<Option<Child>>);

fn find_free_port(preferred: u16) -> u16 {
    for port in preferred..preferred.saturating_add(30) {
        if TcpListener::bind(("127.0.0.1", port)).is_ok() {
            return port;
        }
    }
    if let Ok(listener) = TcpListener::bind(("127.0.0.1", 0)) {
        if let Ok(addr) = listener.local_addr() {
            return addr.port();
        }
    }
    preferred
}

fn locate_backend_exe() -> Option<PathBuf> {
    let exe_dir = std::env::current_exe()
        .ok()
        .and_then(|p| p.parent().map(|d| d.to_path_buf()))?;

    let candidates = [
        exe_dir.join("aion-backend.exe"),
        exe_dir.join("Aion-Backend.exe"),
        exe_dir.join("resources").join("aion-backend.exe"),
        exe_dir.join("Aion-Track-Organizer").join("dist").join("aion-backend.exe"),
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .parent()
            .unwrap_or(&exe_dir)
            .join("dist")
            .join("aion-backend.exe"),
    ];

    for c in candidates {
        if c.is_file() {
            return Some(c);
        }
    }
    None
}

fn spawn_backend(port: u16) -> Option<Child> {
    let app_dir = std::env::var("AION_APP_DIR")
        .ok()
        .filter(|s| !s.trim().is_empty())
        .unwrap_or_else(|| {
            std::env::current_exe()
                .ok()
                .and_then(|p| p.parent().map(|d| d.to_string_lossy().to_string()))
                .unwrap_or_else(|| ".".to_string())
        });

    if let Some(backend_exe) = locate_backend_exe() {
        let mut cmd = Command::new(backend_exe);
        cmd.env("AION_APP_DIR", &app_dir);
        cmd.args([
            "--host",
            "127.0.0.1",
            "--port",
            &port.to_string(),
            "--no-browser",
            "--app-dir",
            &app_dir,
        ]);
        #[cfg(target_os = "windows")]
        cmd.creation_flags(0x08000000); // CREATE_NO_WINDOW
        return cmd.spawn().ok();
    }

    // Dev fallback: run launcher.py via .venv python
    let project_root = PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .parent()
        .map(|p| p.to_path_buf())?;
    let venv_py = project_root.join(".venv").join("Scripts").join("python.exe");
    let launcher = project_root.join("launcher.py");
    if venv_py.is_file() && launcher.is_file() {
        let mut cmd = Command::new(venv_py);
        cmd.current_dir(&project_root).args([
            launcher.to_string_lossy().as_ref(),
            "--host",
            "127.0.0.1",
            "--port",
            &port.to_string(),
            "--no-browser",
            "--app-dir",
            &app_dir,
        ]);
        #[cfg(target_os = "windows")]
        cmd.creation_flags(0x08000000);
        return cmd.spawn().ok();
    }

    None
}

fn wait_for_port(port: u16, timeout: Duration) -> bool {
    let deadline = Instant::now() + timeout;
    while Instant::now() < deadline {
        if TcpStream::connect_timeout(
            &format!("127.0.0.1:{}", port).parse().unwrap(),
            Duration::from_millis(200),
        )
        .is_ok()
        {
            return true;
        }
        thread::sleep(Duration::from_millis(120));
    }
    false
}

fn stop_backend(app: &tauri::AppHandle) {
    if let Some(state) = app.try_state::<BackendState>() {
        if let Ok(mut guard) = state.0.lock() {
            if let Some(mut child) = guard.take() {
                let _ = child.kill();
                let _ = child.wait();
            }
        }
    }
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    let port = find_free_port(8765);
    let child = spawn_backend(port);

    let app = tauri::Builder::default()
        .manage(BackendState(Mutex::new(child)))
        .setup(move |app| {
            let handle = app.handle().clone();
            thread::spawn(move || {
                if wait_for_port(port, Duration::from_secs(25)) {
                    if let Some(window) = handle.get_webview_window("main") {
                        let url = format!("http://127.0.0.1:{}", port);
                        if let Ok(parsed) = url.parse() {
                            let _ = window.navigate(parsed);
                        }
                    }
                }
            });
            Ok(())
        })
        .build(tauri::generate_context!())
        .expect("error while building Aion Track Organizer");

    app.run(|app_handle, event| {
        if let RunEvent::Exit = event {
            stop_backend(app_handle);
        }
    });
}
