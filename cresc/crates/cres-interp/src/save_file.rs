use std::fs::{self, File, OpenOptions};
use std::hash::{BuildHasher, RandomState};
use std::io::{self, Write};
use std::path::{Path, PathBuf};

use super::files;

pub(super) struct SaveFile {
    target: PathBuf,
    temporary: Option<PathBuf>,
    file: Option<File>,
}

impl SaveFile {
    pub fn open(path: &str) -> io::Result<Self> {
        let target = Path::new(path);
        // "s.txt/" und "s.txt/." nennen ein Verzeichnis; file_name lieferte trotzdem "s.txt"
        let last = path.rsplit(files::sys_sep).next().unwrap_or("");
        let name = target.file_name().filter(|_| !matches!(last, "" | "."))
            .ok_or_else(|| io::Error::new(io::ErrorKind::InvalidInput, "the path has no file name"))?;
        let parent = target.parent().unwrap_or(Path::new("."));
        let random = RandomState::new();
        let mut options = OpenOptions::new();
        options.write(true).create_new(true);
        #[cfg(unix)]
        {
            use std::os::unix::fs::OpenOptionsExt;
            // Eine neue Datei bekommt ihre Rechte wie bei File::writeText. Gibt es das Ziel schon, liest den
            // neuen Inhalt bis zum commit nur der Besitzer; dort kommen die Rechte des Ziels hinzu.
            options.mode(if fs::metadata(target).is_ok() { 0o600 } else { 0o666 });
        }
        for attempt in 0..128 {
            let temporary = parent.join(format!(".cres-save-{:016x}.tmp", random.hash_one(attempt)));
            if temporary.file_name().is_some_and(|candidate| candidate.eq_ignore_ascii_case(name)) {
                continue;
            }
            match options.open(&temporary) {
                Ok(file) => return Ok(Self { target: target.into(), temporary: Some(temporary), file: Some(file) }),
                Err(e) if e.kind() == io::ErrorKind::AlreadyExists => continue,
                Err(e) => return Err(e),
            }
        }
        Err(io::Error::new(io::ErrorKind::AlreadyExists, "No free temporary file name"))
    }

    pub fn write(&mut self, bytes: &[u8]) -> io::Result<()> {
        self.file.as_mut().unwrap().write_all(bytes)
    }

    pub fn commit(mut self) -> io::Result<()> {
        let file = self.file.take().unwrap();
        #[cfg(unix)]
        match fs::metadata(&self.target) {
            Ok(metadata) => {
                use std::os::unix::fs::PermissionsExt;
                file.set_permissions(fs::Permissions::from_mode(metadata.permissions().mode() & 0o777))?;
            }
            Err(e) if e.kind() == io::ErrorKind::NotFound => {}
            Err(e) => return Err(e),
        }
        file.sync_all()?;
        drop(file);
        if fs::symlink_metadata(&self.target).is_ok_and(|m| m.is_dir()) {
            return Err(io::ErrorKind::IsADirectory.into());
        }
        files::replace(self.temporary.as_ref().unwrap(), &self.target)?;
        self.temporary.take();
        Ok(())
    }
}

impl Drop for SaveFile {
    fn drop(&mut self) {
        drop(self.file.take());
        if let Some(path) = self.temporary.take() {
            let _ = fs::remove_file(path);
        }
    }
}
