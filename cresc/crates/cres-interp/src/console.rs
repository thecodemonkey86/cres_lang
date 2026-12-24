use std::io::{self, BufRead, Cursor, Write};

pub(crate) enum Console {
    Captured {
        input: Cursor<String>,
        stdout: String,
        stderr: String,
    },
    Stdio,
}

impl Console {
    pub(crate) fn captured(input: String) -> Self {
        Self::Captured {
            input: Cursor::new(input),
            stdout: String::new(),
            stderr: String::new(),
        }
    }

    /// Eine Zeile; ungültiges UTF-8 wie bei `read_bytes` durch U+FFFD ersetzt (R-4.18, R-13.21).
    pub(crate) fn read_line(&mut self) -> Option<String> {
        let mut bytes = Vec::new();
        let read = match self {
            Self::Captured { input, .. } => input.read_until(b'\n', &mut bytes),
            Self::Stdio => io::stdin().lock().read_until(b'\n', &mut bytes),
        };
        if read.ok()? == 0 {
            return None;
        }
        let mut line = String::from_utf8_lossy(&bytes).into_owned();
        // R-13.21: CR gehört nur vor LF zum Zeilenende; vor dem Ende der Eingabe bleibt es stehen
        if line.ends_with('\n') {
            line.pop();
            if line.ends_with('\r') {
                line.pop();
            }
        }
        Some(line)
    }

    /// Exactly `count` bytes, fewer at the end of the input, decoded as UTF-8 with U+FFFD
    /// (R-13.21). Shares the buffer of `read_line`.
    pub(crate) fn read_bytes(&mut self, count: usize) -> String {
        // ohne den Platz vorab: count darf beliebig groß sein, die Eingabe endet früher
        let mut bytes = Vec::new();
        let mut fill = |reader: &mut dyn BufRead| {
            while bytes.len() < count {
                let available = match reader.fill_buf() {
                    Ok(available) => available,
                    Err(e) if e.kind() == io::ErrorKind::Interrupted => continue,
                    Err(_) => break,
                };
                if available.is_empty() {
                    break;
                }
                let take = available.len().min(count - bytes.len());
                bytes.extend_from_slice(&available[..take]);
                reader.consume(take);
            }
        };
        match self {
            Self::Captured { input, .. } => fill(input),
            Self::Stdio => fill(&mut io::stdin().lock()),
        }
        String::from_utf8_lossy(&bytes).into_owned()
    }

    /// At least one byte and at most `max`, empty at the end of the input (R-13.136).
    /// Shares the buffer of `read_line`.
    pub(crate) fn read_some(&mut self, max: usize) -> Vec<u8> {
        let fill = |reader: &mut dyn BufRead| -> Vec<u8> {
            loop {
                let available = match reader.fill_buf() {
                    Ok(available) => available,
                    Err(e) if e.kind() == io::ErrorKind::Interrupted => continue,
                    Err(_) => return Vec::new(),
                };
                let take = available.len().min(max);
                let out = available[..take].to_vec();
                reader.consume(take);
                return out;
            }
        };
        match self {
            Self::Captured { input, .. } => fill(input),
            Self::Stdio => fill(&mut io::stdin().lock()),
        }
    }

    /// Bytes to the standard output or the error output, in order with `print` (R-13.136).
    pub(crate) fn write_bytes(&mut self, error: bool, bytes: &[u8]) -> io::Result<()> {
        match self {
            Self::Captured { stdout, stderr, .. } => {
                let text = String::from_utf8_lossy(bytes);
                if error { stderr.push_str(&text) } else { stdout.push_str(&text) }
                Ok(())
            }
            Self::Stdio if error => io::stderr().lock().write_all(bytes),
            Self::Stdio => {
                let mut stdout = io::stdout().lock();
                stdout.write_all(bytes).and_then(|()| stdout.flush())
            }
        }
    }

    /// An error is a program error (R-13.21, `Interp::output`).
    pub(crate) fn write_stdout(&mut self, text: &str) -> io::Result<()> {
        match self {
            Self::Captured { stdout, .. } => {
                stdout.push_str(text);
                Ok(())
            }
            Self::Stdio => {
                // Show prompts even if they do not end in a newline.
                let mut stdout = io::stdout().lock();
                stdout.write_all(text.as_bytes()).and_then(|()| stdout.flush())
            }
        }
    }

    /// An error has no effect: there is nowhere left to report it (R-13.21).
    pub(crate) fn write_stderr(&mut self, text: &str) {
        match self {
            Self::Captured { stderr, .. } => stderr.push_str(text),
            Self::Stdio => {
                let _ = io::stderr().lock().write_all(text.as_bytes());
            }
        }
    }

    pub(crate) fn into_output(self) -> (String, String) {
        match self {
            Self::Captured { stdout, stderr, .. } => (stdout, stderr),
            Self::Stdio => (String::new(), String::new()),
        }
    }
}
