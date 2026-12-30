#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::env;
use std::fs::{self, File};
use std::io::{self, Read, Seek, SeekFrom, Write};
use std::path::{Path, PathBuf};
use std::process::Command;

const FOOTER_SIZE: usize = 40;
const MAGIC: &[u8; 12] = b"AION_SFX_V1\0";

struct Footer {
    payload_offset: u64,
    file_count: u32,
    build_hash: String,
}

fn read_footer(file: &mut File) -> io::Result<Footer> {
    let len = file.metadata()?.len();
    if len < FOOTER_SIZE as u64 {
        return Err(io::Error::new(io::ErrorKind::InvalidData, "file too small"));
    }
    file.seek(SeekFrom::End(-(FOOTER_SIZE as i64)))?;
    let mut buf = [0u8; FOOTER_SIZE];
    file.read_exact(&mut buf)?;

    if &buf[28..40] != MAGIC {
        return Err(io::Error::new(
            io::ErrorKind::InvalidData,
            "missing standalone payload footer",
        ));
    }

    let payload_offset = u64::from_le_bytes(buf[0..8].try_into().unwrap());
    let file_count = u32::from_le_bytes(buf[8..12].try_into().unwrap());
    let build_hash = String::from_utf8_lossy(&buf[12..28])
        .trim_matches('\0')
        .to_string();

    Ok(Footer {
        payload_offset,
        file_count,
        build_hash,
    })
}

fn copy_exact_bytes<R: Read, W: Write>(reader: &mut R, writer: &mut W, mut remaining: u64) -> io::Result<()> {
    let mut buf = vec![0u8; 256 * 1024];
    while remaining > 0 {
        let to_read = remaining.min(buf.len() as u64) as usize;
        let n = reader.read(&mut buf[..to_read])?;
        if n == 0 {
            return Err(io::Error::new(
                io::ErrorKind::UnexpectedEof,
                "unexpected EOF while extracting payload",
            ));
        }
        writer.write_all(&buf[..n])?;
        remaining -= n as u64;
    }
    Ok(())
}

fn extract_payload(file: &mut File, footer: &Footer, target_dir: &Path) -> io::Result<()> {
    fs::create_dir_all(target_dir)?;
    file.seek(SeekFrom::Start(footer.payload_offset))?;

    for _ in 0..footer.file_count {
        let mut name_len_buf = [0u8; 4];
        file.read_exact(&mut name_len_buf)?;
        let name_len = u32::from_le_bytes(name_len_buf) as usize;

        let mut name_buf = vec![0u8; name_len];
        file.read_exact(&mut name_buf)?;
        let rel_name = String::from_utf8(name_buf)
            .map_err(|e| io::Error::new(io::ErrorKind::InvalidData, e))?;

        let mut data_len_buf = [0u8; 8];
        file.read_exact(&mut data_len_buf)?;
        let data_len = u64::from_le_bytes(data_len_buf);

        let dest_path = target_dir.join(&rel_name);
        if let Some(parent) = dest_path.parent() {
            fs::create_dir_all(parent)?;
        }
        let mut out = File::create(&dest_path)?;
        copy_exact_bytes(file, &mut out, data_len)?;
        out.flush()?;
    }

    fs::write(target_dir.join(".ready"), footer.build_hash.as_bytes())?;
    Ok(())
}

fn cleanup_old_runtimes(runtime_root: &Path, keep_hash: &str) {
    if let Ok(entries) = fs::read_dir(runtime_root) {
        for entry in entries.flatten() {
            let path = entry.path();
            if path.is_dir() {
                if let Some(name) = path.file_name().and_then(|n| n.to_str()) {
                    if name != keep_hash {
                        let _ = fs::remove_dir_all(&path);
                    }
                }
            }
        }
    }
}

fn ensure_runtime(exe_file: &mut File, footer: &Footer, runtime_root: &Path) -> io::Result<PathBuf> {
    let runtime_dir = runtime_root.join(&footer.build_hash);
    let ready_marker = runtime_dir.join(".ready");
    let main_exe = runtime_dir.join("aion-track-organizer.exe");

    if !ready_marker.is_file() || !main_exe.is_file() {
        extract_payload(exe_file, footer, &runtime_dir)?;
        cleanup_old_runtimes(runtime_root, &footer.build_hash);
    }

    Ok(main_exe)
}

fn main() {
    let exe_path = match env::current_exe() {
        Ok(p) => p,
        Err(_) => return,
    };
    let app_dir = exe_path
        .parent()
        .map(|p| p.to_path_buf())
        .unwrap_or_else(|| PathBuf::from("."));

    let mut exe_file = match File::open(&exe_path) {
        Ok(f) => f,
        Err(_) => return,
    };

    let footer = match read_footer(&mut exe_file) {
        Ok(f) => f,
        Err(_) => return,
    };

    let mut candidate_roots = Vec::new();
    if let Some(lad) = env::var_os("LOCALAPPDATA") {
        candidate_roots.push(PathBuf::from(lad).join("AionTrackOrganizer").join("runtime"));
    }
    candidate_roots.push(env::temp_dir().join("AionTrackOrganizer").join("runtime"));

    let mut launched_exe = None;
    for root in candidate_roots {
        if let Ok(main_exe) = ensure_runtime(&mut exe_file, &footer, &root) {
            launched_exe = Some(main_exe);
            break;
        }
    }

    let main_exe = match launched_exe {
        Some(p) => p,
        None => return,
    };

    let mut cmd = Command::new(&main_exe);
    cmd.current_dir(&app_dir)
        .env("AION_APP_DIR", &app_dir)
        .args(env::args_os().skip(1));
    let _ = cmd.spawn();
}
