//! Bedingte Kompilierung (Kapitel 11, R-11.23 bis R-11.25).
//!
//! Löst `#if`, `#elif`, `#else` und `#endif` vor dem Lexer auf. Direktiven und die
//! Zeilen inaktiver Zweige werden durch Leerzeilen ersetzt, damit Zeilennummern
//! erhalten bleiben. Inaktive Zweige werden nicht geprüft, die Direktiven darin und
//! ihre Bedingungen dagegen immer. Direktiven werden zeilenweise erkannt, bevor es
//! Kommentare gibt, also auch in einem Blockkommentar. Entspricht
//! `cres-grammar/tools/preprocess.py`.

use crate::lexer::Keyword;
use std::collections::HashSet;
use std::fmt;

/// Fehler in einer Direktive, mit der Zeile, in der er auftritt.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct DirectiveError {
    pub line: u32,
    pub message: String,
}

impl fmt::Display for DirectiveError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "Line {}: {}", self.line, self.message)
    }
}

fn err<T>(line: u32, message: impl Into<String>) -> Result<T, DirectiveError> {
    Err(DirectiveError { line, message: message.into() })
}

#[derive(Debug, Clone, PartialEq, Eq)]
enum CondToken {
    And,
    Or,
    Not,
    Open,
    Close,
    Symbol(String),
}

impl fmt::Display for CondToken {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            CondToken::And => write!(f, "'&&'"),
            CondToken::Or => write!(f, "'||'"),
            CondToken::Not => write!(f, "'!'"),
            CondToken::Open => write!(f, "'('"),
            CondToken::Close => write!(f, "')'"),
            CondToken::Symbol(s) => write!(f, "'{s}'"),
        }
    }
}

/// Leerraum in einer Direktivzeile wie im übrigen Quelltext (Kapitel 2), kein anderes
/// Unicode-Leerzeichen
const BLANK: [char; 3] = [' ', '\t', '\r'];

fn tokenize(text: &str, line: u32) -> Result<Vec<CondToken>, DirectiveError> {
    let chars: Vec<char> = text.trim_matches(BLANK).chars().collect();
    let mut tokens = Vec::new();
    let mut i = 0;
    while i < chars.len() {
        let c = chars[i];
        if BLANK.contains(&c) {
            i += 1;
            continue;
        }
        let two = |a: char, b: char| c == a && chars.get(i + 1) == Some(&b);
        if two('&', '&') {
            tokens.push(CondToken::And);
            i += 2;
        } else if two('|', '|') {
            tokens.push(CondToken::Or);
            i += 2;
        } else if c == '!' {
            tokens.push(CondToken::Not);
            i += 1;
        } else if c == '(' {
            tokens.push(CondToken::Open);
            i += 1;
        } else if c == ')' {
            tokens.push(CondToken::Close);
            i += 1;
        } else if c.is_ascii_alphabetic() || c == '_' {
            let start = i;
            while i < chars.len() && in_name(chars[i]) {
                i += 1;
            }
            tokens.push(CondToken::Symbol(chars[start..i].iter().collect()));
        } else {
            return err(line, format!("invalid condition: unexpected character {}", crate::lexer::shown(c)));
        }
    }
    Ok(tokens)
}

/// Wertet eine Bedingung aus; `&&` bindet stärker als `||`.
pub fn evaluate(text: &str, symbols: &HashSet<String>, line: u32) -> Result<bool, DirectiveError> {
    let tokens = tokenize(text, line)?;
    if tokens.is_empty() {
        return err(line, "missing condition");
    }
    let mut eval = Eval { tokens: &tokens, pos: 0, symbols, line };
    let value = eval.or_expr()?;
    if eval.pos != tokens.len() {
        return err(line, format!("unexpected {}", tokens[eval.pos]));
    }
    Ok(value)
}

struct Eval<'a> {
    tokens: &'a [CondToken],
    pos: usize,
    symbols: &'a HashSet<String>,
    line: u32,
}

impl Eval<'_> {
    fn peek(&self) -> Option<&CondToken> {
        self.tokens.get(self.pos)
    }

    fn or_expr(&mut self) -> Result<bool, DirectiveError> {
        let mut value = self.and_expr()?;
        while self.peek() == Some(&CondToken::Or) {
            self.pos += 1;
            let right = self.and_expr()?;
            value = value || right;
        }
        Ok(value)
    }

    fn and_expr(&mut self) -> Result<bool, DirectiveError> {
        let mut value = self.unary()?;
        while self.peek() == Some(&CondToken::And) {
            self.pos += 1;
            let right = self.unary()?;
            value = value && right;
        }
        Ok(value)
    }

    fn unary(&mut self) -> Result<bool, DirectiveError> {
        let token = self.peek().cloned();
        self.pos += 1;
        match token {
            Some(CondToken::Not) => Ok(!self.unary()?),
            Some(CondToken::Open) => {
                let value = self.or_expr()?;
                let close = self.peek().cloned();
                self.pos += 1;
                if close != Some(CondToken::Close) {
                    return err(self.line, "missing ')'");
                }
                Ok(value)
            }
            Some(CondToken::Symbol(s)) => match s.as_str() {
                "true" => Ok(true),
                "false" => Ok(false),
                word if Keyword::lookup(word).is_some() => err(self.line, format!("'{word}' is a keyword, not a symbol")),
                word => Ok(self.symbols.contains(word)),
            },
            _ => err(self.line, "expected a symbol"),
        }
    }
}

struct Level {
    outer: bool,
    active: bool,
    taken: bool,
    seen_else: bool,
    line: u32,
}

/// Zeichen, das in einem Bezeichner stehen kann (Kapitel 2)
fn in_name(c: char) -> bool {
    c.is_ascii_alphanumeric() || c == '_'
}

/// Länge des Namens am Anfang von `s`. Er reicht so weit wie ein Bezeichner: `#if_debug` ist nicht
/// `#if` (R-11.23).
fn name_length(s: &str) -> usize {
    s.chars().take_while(|c| in_name(*c)).count()
}

/// Ohne die Zeilenkommentare hinter einer Direktive (R-11.23). Ein Kommentar endet mit der Zeile oder an
/// einem einzelnen CR (Kapitel 2); was danach steht, gehört wieder zur Direktive.
fn without_comments(mut rest: &str) -> String {
    let mut out = String::new();
    while let Some(start) = rest.find("//") {
        out.push_str(&rest[..start]);
        rest = &rest[start..];
        rest = &rest[rest.find('\r').unwrap_or(rest.len())..];
    }
    out + rest
}

/// Hinter `#else` und `#endif` steht höchstens ein Zeilenkommentar (R-11.23)
fn no_rest(directive: &str, rest: &str, line: u32) -> Result<(), DirectiveError> {
    if rest.is_empty() {
        return Ok(());
    }
    let hint = if directive == "else" && rest.starts_with("if") { " (use #elif)" } else { "" };
    err(line, format!("unexpected '{rest}' after #{directive}{hint}"))
}

/// Keine Direktive; bei `# if` ein Hinweis auf den Leerraum
fn unknown(body: &str, line: u32) -> DirectiveError {
    let n = name_length(body);
    if n > 0 {
        return DirectiveError { line, message: format!("unknown directive #{}", &body[..n]) };
    }
    let inner = body.trim_matches(BLANK);
    let word = &inner[..name_length(inner)];
    let hint = match word {
        "if" | "elif" | "else" | "endif" => format!(" (write #{word} without a space)"),
        _ => String::new(),
    };
    DirectiveError { line, message: format!("unknown directive #{body}{hint}") }
}

/// Eine Direktive ist eine Zeile, deren erstes Zeichen nach Leerraum `#` ist (R-11.23)
fn is_directive(line: &str) -> bool {
    line.trim_start_matches(BLANK).starts_with('#')
}

/// Enthält `source` eine Direktive? Ohne eine bleibt der Text in jedem Modus derselbe
pub fn has_directive(source: &str) -> bool {
    source.contains('#') && source.split('\n').any(is_directive)
}

/// Wendet die Direktiven mit den gesetzten Symbolen an (R-11.24).
pub fn preprocess(source: &str, symbols: &HashSet<String>) -> Result<String, DirectiveError> {
    let mut out: Vec<&str> = Vec::new();
    let mut stack: Vec<Level> = Vec::new();
    let all_active = |stack: &Vec<Level>| stack.iter().all(|l| l.active);

    // eine BOM am Dateianfang gehört nicht zum Text (R-11.1)
    let source = source.strip_prefix('\u{FEFF}').unwrap_or(source);
    for (index, line) in source.split('\n').enumerate() {
        let number = index as u32 + 1;
        if !is_directive(line) {
            out.push(if all_active(&stack) { line } else { "" });
            continue;
        }
        let body = &line.trim_matches(BLANK)[1..];
        let (directive, rest) = body.split_at(name_length(body));
        let rest = without_comments(rest);
        let rest = rest.trim_matches(BLANK);
        match directive {
            "if" => {
                let outer = all_active(&stack);
                let value = evaluate(rest, symbols, number)?;
                stack.push(Level { outer, active: outer && value, taken: value, seen_else: false, line: number });
            }
            "elif" => {
                if stack.last().map_or(true, |l| l.seen_else) {
                    return err(number, "#elif without a matching #if");
                }
                let value = evaluate(rest, symbols, number)?;
                let level = stack.last_mut().unwrap();
                level.active = level.outer && !level.taken && value;
                level.taken = level.taken || value;
            }
            "else" => {
                if stack.last().map_or(true, |l| l.seen_else) {
                    return err(number, "#else without a matching #if");
                }
                no_rest(directive, rest, number)?;
                let level = stack.last_mut().unwrap();
                level.active = level.outer && !level.taken;
                level.taken = true;
                level.seen_else = true;
            }
            "endif" => {
                if stack.is_empty() {
                    return err(number, "#endif without a matching #if");
                }
                no_rest(directive, rest, number)?;
                stack.pop();
            }
            _ => return Err(unknown(body, number)),
        }
        out.push("");
    }
    if let Some(level) = stack.last() {
        return err(level.line, "#if without #endif");
    }
    Ok(out.join("\n"))
}

/// Die Symbole, die ohne Projektdatei gesetzt sind: Modus und Betriebssystem.
pub fn default_symbols() -> HashSet<String> {
    ["debug", "linux"].iter().map(|s| s.to_string()).collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    fn syms(list: &[&str]) -> HashSet<String> {
        list.iter().map(|s| s.to_string()).collect()
    }

    #[test]
    fn verschachtelt() {
        let src = "a\n#if debug && !windows\nb\n#elif linux\nc\n#else\nd\n#endif\ne";
        assert_eq!(preprocess(src, &syms(&["debug", "linux"])).unwrap(), "a\n\nb\n\n\n\n\n\ne");
        assert_eq!(preprocess(src, &syms(&["release", "linux"])).unwrap(), "a\n\n\n\nc\n\n\n\ne");
    }

    #[test]
    fn fehler() {
        assert!(preprocess("#define X 1", &syms(&[])).is_err());
        assert_eq!(preprocess("x\n#if debug\ny", &syms(&[])).unwrap_err().line, 2);
        assert!(preprocess("#if (debug && linux\n#endif", &syms(&[])).is_err());
        assert!(preprocess("#if debug && && linux\n#endif", &syms(&[])).is_err());
    }

    #[test]
    fn meldungen() {
        let msg = |s: &str| preprocess(s, &syms(&["debug"])).unwrap_err().message;
        assert_eq!(msg("#if debug\n#endif foo"), "unexpected 'foo' after #endif");
        assert_eq!(msg("#if debug\n#else if x\n#endif"), "unexpected 'if x' after #else (use #elif)");
        assert_eq!(msg("# if x\n#endif"), "unknown directive # if x (write #if without a space)");
        assert_eq!(msg("/*\n# Titel\n*/"), "unknown directive # Titel");
        assert_eq!(msg("#if a\\b\n#endif"), "invalid condition: unexpected character '\\'");
        assert_eq!(msg("#if a\u{A0}\n#endif"), "invalid condition: unexpected character U+00A0");
        assert_eq!(msg("#if release\n#define X\n#endif"), "unknown directive #define");
        assert_eq!(msg("#if_debug\n#endif"), "unknown directive #if_debug");
        assert_eq!(msg("#if debug\n#endif2 x"), "unknown directive #endif2");
        assert_eq!(msg("#if debug || null\n#endif"), "'null' is a keyword, not a symbol");
    }

    #[test]
    fn wahrheitswerte() {
        let run = |cond: &str| preprocess(&format!("#if {cond}\nx\n#endif"), &syms(&["debug"])).unwrap() == "\nx\n";
        assert!(run("true") && run("!false") && run("release || true") && run("(true)&&debug"));
        assert!(!run("false") && !run("!true") && !run("debug && false") && !run("_true") && !run("True"));
    }

    #[test]
    fn kommentar_endet_an_cr() {
        let run = |s: &str| preprocess(s, &syms(&["debug"]));
        let msg = |s: &str| run(s).unwrap_err().message;
        assert_eq!(msg("#if debug\n#endif // text\r rest"), "unexpected 'rest' after #endif");
        assert_eq!(msg("#if debug\n#else // text\r rest\n#endif"), "unexpected 'rest' after #else");
        assert_eq!(msg("#if debug // text\r rest\n#endif"), "unexpected 'rest'");
        // Leerraum, ein weiterer Kommentar und der Rest einer Bedingung sind erlaubt
        assert_eq!(run("#if debug // a\r\t// b\r\nx\n#endif // c\r").unwrap(), "\nx\n");
        assert_eq!(run("#if debug // a\r && release\nx\n#endif").unwrap(), "\n\n");
    }

    #[test]
    fn leerraum() {
        // nur Leerzeichen, Tabulator und \r vor #; eine BOM am Dateianfang zählt nicht
        assert_eq!(preprocess("\u{FEFF}#if debug // a\n \t#endif\r\nx", &syms(&["debug"])).unwrap(), "\n\nx");
        assert_eq!(preprocess("\u{A0}#if debug", &syms(&["debug"])).unwrap(), "\u{A0}#if debug");
    }
}
