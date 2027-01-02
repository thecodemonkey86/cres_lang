use std::io::{self, BufRead, Write};

/// Die drei Ströme des Prozesses
pub(crate) struct Console;

impl Console {
    /// Eine Zeile; ungültiges UTF-8 wie bei `read_bytes` durch U+FFFD ersetzt (R-4.18, R-13.21).
    pub(crate) fn read_line(&mut self) -> Option<String> {
        let mut bytes = Vec::new();
        if io::stdin().lock().read_until(b'\n', &mut bytes).ok()? == 0 {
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
        let mut reader = io::stdin().lock();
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
        String::from_utf8_lossy(&bytes).into_owned()
    }

    /// At least one byte and at most `max`, empty at the end of the input (R-13.136); an error is
    /// not the end (R-13.128). Shares the buffer of `read_line`.
    pub(crate) fn read_some(&mut self, max: usize) -> io::Result<Vec<u8>> {
        let mut reader = io::stdin().lock();
        loop {
            let available = match reader.fill_buf() {
                Ok(available) => available,
                Err(e) if e.kind() == io::ErrorKind::Interrupted => continue,
                Err(e) => return Err(e),
            };
            let take = available.len().min(max);
            let out = available[..take].to_vec();
            reader.consume(take);
            return Ok(out);
        }
    }

    /// Bytes to the standard output or the error output, in order with `print` (R-13.136).
    pub(crate) fn write_bytes(&mut self, error: bool, bytes: &[u8]) -> io::Result<()> {
        if error {
            return io::stderr().lock().write_all(bytes);
        }
        let mut stdout = io::stdout().lock();
        stdout.write_all(bytes).and_then(|()| stdout.flush())
    }

    /// An error is a program error (R-13.21, `Interp::output`).
    pub(crate) fn write_stdout(&mut self, text: &str) -> io::Result<()> {
        // Show prompts even if they do not end in a newline.
        self.write_bytes(false, text.as_bytes())
    }

    /// An error has no effect: there is nowhere left to report it (R-13.21).
    pub(crate) fn write_stderr(&mut self, text: &str) {
        let _ = self.write_bytes(true, text.as_bytes());
    }
}
