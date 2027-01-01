use std::net::{SocketAddr, TcpStream};
use std::path::{Path, PathBuf};
use std::process::{Child, Command};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Mutex, OnceLock};
use std::time::Duration;
use tauri::{AppHandle, Emitter, Manager};
use tauri_plugin_opener::OpenerExt;

const MAX_BACKEND_RESTARTS: u32 = 3;

static SESSION_TOKEN: OnceLock<String> = OnceLock::new();
static BACKEND_CHILD: Mutex<Option<Child>> = Mutex::new(None);
static BACKEND_STOPPING: AtomicBool = AtomicBool::new(false);
static BACKEND_ERROR: Mutex<Option<String>> = Mutex::new(None);
static EMBED_CHILD: Mutex<Option<Child>> = Mutex::new(None);
static REASONER_CHILD: Mutex<Option<Child>> = Mutex::new(None);
static SITE_BUILDER_CHILDREN: Mutex<Vec<Child>> = Mutex::new(Vec::new());

fn generate_256bit_token() -> String {
    #[cfg(unix)]
    {
        use std::io::Read;
        if let Ok(mut f) = std::fs::File::open("/dev/urandom") {
            let mut buf = [0u8; 32];
            if f.read_exact(&mut buf).is_ok() {
                return buf.iter().map(|b| format!("{:02x}", b)).collect();
            }
        }
    }
    let t = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .unwrap_or_default()
        .as_nanos();
    format!("{:032x}", t)
}

fn app_support_dir() -> PathBuf {
    dirs::data_dir()
        .map(|p| p.join("Brenda"))
        .or_else(|| dirs::home_dir().map(|h| h.join(".brenda")))
        .unwrap_or_else(|| PathBuf::from(".brenda"))
}

fn get_or_create_session_token() -> &'static str {
    SESSION_TOKEN.get_or_init(|| {
        let token_path = app_support_dir().join("brenda_session.token");

        if let Ok(content) = std::fs::read_to_string(&token_path) {
            let trimmed = content.trim().to_string();
            if trimmed.len() >= 32 {
                return trimmed;
            }
        }

        let token = generate_256bit_token();
        if let Some(parent) = token_path.parent() {
            let _ = std::fs::create_dir_all(parent);
        }
        if std::fs::write(&token_path, &token).is_ok() {
            #[cfg(unix)]
            {
                use std::os::unix::fs::PermissionsExt;
                let _ = std::fs::set_permissions(&token_path, std::fs::Permissions::from_mode(0o600));
            }
        }
        token
    })
}

fn is_backend_listening(port: u16) -> bool {
    let addr: SocketAddr = format!("127.0.0.1:{}", port).parse().unwrap();
    TcpStream::connect_timeout(&addr, Duration::from_millis(250)).is_ok()
}

fn resolve_backend_dir() -> PathBuf {
    let manifest_backend = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../backend");
    if manifest_backend.exists() {
        return manifest_backend;
    }
    for rel in ["../../backend", "../backend", "backend"] {
        let p = PathBuf::from(rel);
        if p.exists() {
            return p;
        }
    }
    manifest_backend
}

fn resolve_resource_path(app: Option<&AppHandle>, rel: &str) -> Option<PathBuf> {
    if let Some(handle) = app {
        if let Ok(res_dir) = handle.path().resource_dir() {
            let p = res_dir.join("resources").join(rel);
            if p.exists() {
                return Some(p);
            }
            let direct = res_dir.join(rel);
            if direct.exists() {
                return Some(direct);
            }
        }
    }
    if let Ok(exe) = std::env::current_exe() {
        if let Some(exe_dir) = exe.parent() {
            let p = exe_dir.join("../Resources/resources").join(rel);
            if p.exists() {
                return Some(p);
            }
        }
    }
    let manifest = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("resources").join(rel);
    if manifest.exists() {
        return Some(manifest);
    }
    None
}

fn resolve_llama_bin(app: Option<&AppHandle>) -> Option<PathBuf> {
    let bin_name = if cfg!(windows) {
        "brenda_llm/llama-server.exe"
    } else {
        "brenda_llm/llama-server"
    };
    resolve_resource_path(app, bin_name)
}

fn start_backend_sidecar(app: &AppHandle) {
    if is_backend_listening(18765) {
        return;
    }
    let token = get_or_create_session_token();
    let backend_bin_rel = if cfg!(windows) {
        "brenda-backend/brenda-backend.exe"
    } else {
        "brenda-backend/brenda-backend"
    };
    let bundled_bin = resolve_resource_path(Some(app), backend_bin_rel);
    let llama_bin = resolve_llama_bin(Some(app));

    let log_file = std::fs::File::create("/tmp/brenda_backend.log").ok();
    let mut cmd = if let Some(bin_path) = bundled_bin {
        let mut c = Command::new(&bin_path);
        if let Some(parent) = bin_path.parent() {
            c.current_dir(parent);
        }
        c
    } else {
        let backend_dir = resolve_backend_dir();
        if !backend_dir.exists() {
            return;
        }
        let venv_python = backend_dir.join(".venv/bin/python3");
        let python_bin = if venv_python.exists() {
            venv_python.to_string_lossy().to_string()
        } else {
            "python3".to_string()
        };
        let mut c = Command::new(python_bin);
        c.args(["-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", "18765"])
            .current_dir(&backend_dir);
        c
    };

    cmd.env("BRENDA_SESSION_TOKEN", token)
        .env("BRENDA_EMBED_BACKEND", "nomic")
        .env("BRENDA_RERANK_BACKEND", "bge");

    let brenda_home = app_support_dir();
    let data_dir = brenda_home.join("data");
    let _ = std::fs::create_dir_all(&data_dir);
    cmd.env("BRENDA_HOME", &brenda_home)
        .env("BRENDA_DATA_DIR", &data_dir)
        .env("BRENDA_MODELS_DIR", brenda_home.join("models"))
        .env("BRENDA_DB_PATH", data_dir.join("sovereign.db"))
        .env("BRENDA_CHROMA_DIR", data_dir.join("chroma"))
        .env("BRENDA_AUDIT_DB_PATH", data_dir.join("tool_audit.db"));
    if let Some(llama) = llama_bin {
        cmd.env("BRENDA_LLAMA_BIN", llama);
    }

    if let Some(f) = log_file {
        if let Ok(f_err) = f.try_clone() {
            cmd.stdout(f).stderr(f_err);
        }
    }

    if let Ok(proc_child) = cmd.spawn() {
        if let Ok(mut guard) = BACKEND_CHILD.lock() {
            *guard = Some(proc_child);
        }
    }
}

fn spawn_backend_watchdog(app: AppHandle) {
    std::thread::spawn(move || {
        let mut restarts: u32 = 0;
        loop {
            std::thread::sleep(Duration::from_secs(1));
            if BACKEND_STOPPING.load(Ordering::Relaxed) {
                break;
            }
            let exited = {
                let mut guard = match BACKEND_CHILD.lock() {
                    Ok(g) => g,
                    Err(_) => break,
                };
                match guard.as_mut() {
                    Some(child) => match child.try_wait() {
                        Ok(Some(status)) => {
                            *guard = None;
                            Some(format!("{}", status))
                        }
                        Ok(None) => None,
                        Err(e) => {
                            *guard = None;
                            Some(format!("wait error: {}", e))
                        }
                    },
                    None => None,
                }
            };
            if let Some(status_str) = exited {
                if BACKEND_STOPPING.load(Ordering::Relaxed) {
                    break;
                }
                if restarts < MAX_BACKEND_RESTARTS {
                    restarts += 1;
                    eprintln!(
                        "brenda-backend exited unexpectedly ({}); restarting ({}/{})",
                        status_str, restarts, MAX_BACKEND_RESTARTS
                    );
                    let _ = app.emit(
                        "backend-restarting",
                        format!("Backend crashed ({}); restarting ({}/{})...", status_str, restarts, MAX_BACKEND_RESTARTS),
                    );
                    start_backend_sidecar(&app);
                } else {
                    let msg = format!(
                        "Brenda backend exited ({}) and could not be restarted after {} attempts. Check /tmp/brenda_backend.log for details.",
                        status_str, MAX_BACKEND_RESTARTS
                    );
                    eprintln!("{}", msg);
                    if let Ok(mut err_guard) = BACKEND_ERROR.lock() {
                        *err_guard = Some(msg.clone());
                    }
                    let _ = app.emit("backend-crashed", msg);
                    break;
                }
            }
        }
    });
}

fn bootstrap_bundled_models(app: &AppHandle) {
    let target_dir = app_support_dir().join("models");
    let _ = std::fs::create_dir_all(&target_dir);

    let resource_models = app
        .path()
        .resource_dir()
        .map(|d| d.join("resources").join("models"))
        .ok();

    if let Some(src_dir) = resource_models.filter(|p| p.exists()) {
        if let Ok(entries) = std::fs::read_dir(&src_dir) {
            for entry in entries.flatten() {
                let src = entry.path();
                if src.is_file() {
                    if let Some(name) = src.file_name() {
                        let dst = target_dir.join(name);
                        if !dst.exists() {
                            #[cfg(unix)]
                            let linked = std::os::unix::fs::symlink(&src, &dst).is_ok();
                            #[cfg(not(unix))]
                            let linked = false;
                            if !linked {
                                let _ = std::fs::copy(&src, &dst);
                            }
                        }
                    }
                }
            }
        }
    }
}

fn start_reasoner_sidecar() {
    if is_backend_listening(8181) {
        return;
    }
    let manifest_dir = PathBuf::from(env!("CARGO_MANIFEST_DIR"));
    let llm_dir = manifest_dir.join("resources/brenda_llm");
    let llama_bin = llm_dir.join("llama-server");
    let allow_dev_models = std::env::var("BRENDA_ALLOW_DEV_MODELS").as_deref() == Ok("1");
    let app_model = app_support_dir().join("models/Qwen3-4B-Instruct-2507-Q4_K_M.gguf");
    let model_path = Some(app_model)
        .filter(|p| p.exists())
        .or_else(|| {
            dirs::home_dir()
                .map(|h| h.join(".brenda/models/Qwen3-4B-Instruct-2507-Q4_K_M.gguf"))
                .filter(|p| p.exists())
        })
        .or_else(|| {
            if !allow_dev_models {
                return None;
            }
            let p = manifest_dir.join("../../models/Qwen3-4B-Instruct-2507-Q4_K_M.gguf");
            if p.exists() {
                Some(p)
            } else {
                Some(manifest_dir.join("../../models/reasoner.gguf"))
            }
        });
    let Some(model_path) = model_path.filter(|p| p.exists()) else {
        return;
    };
    if !llama_bin.exists() {
        return;
    }

    let log_file = std::fs::File::create("/tmp/brenda_reasoner.log").ok();
    let mut cmd = Command::new(&llama_bin);
    cmd.args([
        "-m",
        &model_path.to_string_lossy(),
        "-c",
        "8192",
        "-np",
        "1",
        "--host",
        "127.0.0.1",
        "--port",
        "8181",
        "-ngl",
        "99",
        "--cache-ram",
        "0",
        "--metrics",
    ])
    .current_dir(&llm_dir);

    if let Some(f) = log_file {
        if let Ok(f_err) = f.try_clone() {
            cmd.stdout(f).stderr(f_err);
        }
    }

    if let Ok(proc_child) = cmd.spawn() {
        if let Ok(mut guard) = REASONER_CHILD.lock() {
            *guard = Some(proc_child);
        }
    }
}

fn start_embed_sidecar(app: &AppHandle) {
    if is_backend_listening(8183) {
        return;
    }
    let manifest_dir = PathBuf::from(env!("CARGO_MANIFEST_DIR"));
    let exe_res_dir = std::env::current_exe()
        .ok()
        .and_then(|p| p.parent().map(|d| d.join("../Resources/resources")));
    let Some(llama_bin) = resolve_llama_bin(Some(app)) else {
        eprintln!("VISIBLE WARNING: Semantic search is degraded; llama-server not found.");
        return;
    };
    let llm_dir = llama_bin.parent().unwrap_or(&manifest_dir).to_path_buf();

    let app_models = app_support_dir().join("models");
    let home_models = dirs::home_dir().map(|h| h.join(".brenda/models"));
    let candidates = [
        Some(app_models.join("nomic-embed-text-v1.5-Q4_K_M.gguf")),
        Some(app_models.join("nomic-embed.gguf")),
        home_models.as_ref().map(|m| m.join("nomic-embed-text-v1.5-Q4_K_M.gguf")),
        home_models.as_ref().map(|m| m.join("nomic-embed.gguf")),
        exe_res_dir.as_ref().map(|r| r.join("models/nomic-embed-text-v1.5-Q4_K_M.gguf")),
        exe_res_dir.as_ref().map(|r| r.join("models/nomic-embed.gguf")),
        Some(manifest_dir.join("resources/models/nomic-embed-text-v1.5-Q4_K_M.gguf")),
        Some(manifest_dir.join("resources/models/nomic-embed.gguf")),
        cfg!(debug_assertions).then(|| manifest_dir.join("../../models/nomic-embed.gguf")),
    ];
    let Some(model_path) = candidates.into_iter().flatten().find(|p| p.exists()) else {
        eprintln!("VISIBLE WARNING: Semantic search is degraded; nomic-embed model not found for port 8183.");
        return;
    };

    let log_file = std::fs::File::create("/tmp/brenda_embed.log").ok();
    let mut cmd = Command::new(&llama_bin);
    cmd.args([
        "-m",
        &model_path.to_string_lossy(),
        "--host",
        "127.0.0.1",
        "--port",
        "8183",
        "--embeddings",
        "-ngl",
        "99",
        "-c",
        "2048",
        "--cache-ram",
        "0",
    ])
    .current_dir(&llm_dir);

    if let Some(f) = log_file {
        if let Ok(f_err) = f.try_clone() {
            cmd.stdout(f).stderr(f_err);
        }
    }

    if let Ok(proc_child) = cmd.spawn() {
        if let Ok(mut guard) = EMBED_CHILD.lock() {
            *guard = Some(proc_child);
        }
    }
}

fn resolve_repo_root() -> PathBuf {
    let manifest_root = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../..");
    if manifest_root.exists() {
        return manifest_root;
    }
    for rel in ["../..", "..", "."] {
        let p = PathBuf::from(rel);
        if p.join("apps").exists() {
            return p;
        }
    }
    manifest_root
}

fn resolve_node_bin() -> PathBuf {
    for candidate in ["/opt/homebrew/bin/node", "/usr/local/bin/node", "/usr/bin/node"] {
        let p = PathBuf::from(candidate);
        if p.exists() {
            return p;
        }
    }
    if let Some(home) = dirs::home_dir() {
        let nvm_dir = home.join(".nvm/versions/node");
        if let Ok(entries) = std::fs::read_dir(&nvm_dir) {
            let mut versions: Vec<PathBuf> = entries
                .filter_map(|e| e.ok().map(|e| e.path()))
                .filter(|p| p.join("bin/node").exists())
                .collect();
            versions.sort();
            if let Some(latest) = versions.pop() {
                return latest.join("bin/node");
            }
        }
    }
    PathBuf::from("node")
}

fn spawn_node_sidecar(
    node_bin: &Path,
    port: u16,
    working_dir: &Path,
    args: &[&str],
    extra_env: &[(&str, &str)],
    log_path: &str,
) -> Option<Child> {
    if is_backend_listening(port) || !working_dir.exists() {
        return None;
    }

    let mut cmd = Command::new(node_bin);
    cmd.args(args).current_dir(working_dir);
    for (k, v) in extra_env {
        cmd.env(k, v);
    }
    // Ensure npm/npx from the same Node toolchain are on PATH for macOS .app launches.
    if let Some(bin_dir) = node_bin.parent() {
        let base_path = std::env::var("PATH").unwrap_or_default();
        let combined = if base_path.is_empty() {
            format!("{}:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin", bin_dir.display())
        } else {
            format!("{}:{}", bin_dir.display(), base_path)
        };
        cmd.env("PATH", combined);
    }

    if let Ok(f) = std::fs::File::create(log_path) {
        if let Ok(f_err) = f.try_clone() {
            cmd.stdout(f).stderr(f_err);
        }
    }

    cmd.spawn().ok()
}

fn start_site_builder_sidecars() {
    let root = resolve_repo_root();
    let node_bin = resolve_node_bin();
    let specs: [(u16, PathBuf, &[&str], &[(&str, &str)], &str); 3] = [
        (
            18108,
            root.join("apps/sovereign-studio"),
            &["server/index.js"],
            &[("STUDIO_PORT", "18108")],
            "/tmp/brenda_site_compiler.log",
        ),
        (
            3005,
            root.join("apps/sovereign-studio/workspace"),
            &["node_modules/vite/bin/vite.js", "--port", "3005", "--strictPort"],
            &[],
            "/tmp/brenda_site_workspace.log",
        ),
        (
            5176,
            root.join("apps/site-generator"),
            &["node_modules/vite/bin/vite.js", "--port", "5176", "--strictPort"],
            &[],
            "/tmp/brenda_site_generator.log",
        ),
    ];

    let mut spawned = Vec::new();
    for (port, dir, args, env, log_path) in specs {
        if let Some(child) = spawn_node_sidecar(&node_bin, port, &dir, args, env, log_path) {
            spawned.push(child);
        }
    }
    if !spawned.is_empty() {
        if let Ok(mut guard) = SITE_BUILDER_CHILDREN.lock() {
            guard.extend(spawned);
        }
    }
}

fn terminate_child_gracefully(mut child: Child) {
    #[cfg(unix)]
    {
        let pid = child.id().to_string();
        let _ = Command::new("kill").args(["-TERM", &pid]).status();
        for _ in 0..20 {
            if let Ok(Some(_)) = child.try_wait() {
                return;
            }
            std::thread::sleep(Duration::from_millis(100));
        }
    }
    let _ = child.kill();
    let _ = child.wait();
}

fn stop_backend_sidecar() {
    BACKEND_STOPPING.store(true, Ordering::Relaxed);
    if let Ok(mut guard) = BACKEND_CHILD.lock() {
        if let Some(child) = guard.take() {
            terminate_child_gracefully(child);
        }
    }
    if let Ok(mut guard) = EMBED_CHILD.lock() {
        if let Some(child) = guard.take() {
            terminate_child_gracefully(child);
        }
    }
    if let Ok(mut guard) = REASONER_CHILD.lock() {
        if let Some(child) = guard.take() {
            terminate_child_gracefully(child);
        }
    }
    if let Ok(mut guard) = SITE_BUILDER_CHILDREN.lock() {
        for child in guard.drain(..) {
            terminate_child_gracefully(child);
        }
    }
}

#[tauri::command]
fn get_session_token() -> String {
    get_or_create_session_token().to_string()
}

#[tauri::command]
fn backend_health() -> bool {
    is_backend_listening(18765)
}

#[tauri::command]
fn backend_error() -> Option<String> {
    BACKEND_ERROR.lock().ok().and_then(|g| g.clone())
}

#[tauri::command]
fn open_external_url(app: AppHandle, url: String) -> Result<(), String> {
    if !url.starts_with("http://") && !url.starts_with("https://") {
        return Err("Only http and https schemes are permitted".to_string());
    }
    app.opener()
        .open_url(&url, None::<&str>)
        .map_err(|e| format!("{:?}", e))
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_opener::init())
        .plugin(tauri_plugin_shell::init())
        .setup(|app| {
            bootstrap_bundled_models(app.handle());
            start_embed_sidecar(app.handle());
            start_backend_sidecar(app.handle());
            spawn_backend_watchdog(app.handle().clone());
            start_site_builder_sidecars();
            Ok(())
        })
        .on_window_event(|_window, event| {
            if let tauri::WindowEvent::Destroyed = event {
                stop_backend_sidecar();
            }
        })
        .invoke_handler(tauri::generate_handler![
            get_session_token,
            backend_health,
            backend_error,
            open_external_url
        ])
        .run(tauri::generate_context!())
        .expect("error while running Brenda");
}
