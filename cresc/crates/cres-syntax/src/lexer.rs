//! Lexer (Kapitel 2 des Spezifikationsgerüsts, Lexer-Regeln in `Cres.g4`).

use std::fmt;

/// Position im Quelltext: Zeile ab 1, Spalte ab 0 (wie ANTLR).
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Default, Hash)]
pub struct Span {
    pub line: u32,
    pub col: u64,
}

/// Erzeugte Stellen (Umschreibung von Ketten, M39) tragen in den Spalten ab diesem Bit
/// eine laufende Nummer. Darunter hat jede Spalte des Quelltexts Platz.
pub const SPAN_SYNTH: u64 = 1 << 32;

impl Span {
    /// Die Stelle im Quelltext (ohne die Nummer einer erzeugten Stelle)
    pub fn real(self) -> Span {
        Span { line: self.line, col: self.col % SPAN_SYNTH }
    }
}

impl fmt::Display for Span {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{}:{}", self.line, self.col % SPAN_SYNTH)
    }
}

macro_rules! keywords {
    ($($variant:ident = $text:literal),* $(,)?) => {
        /// Reservierte Wörter. `main` ist keines (Gerüst, Abschnitt 2).
        #[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
        pub enum Keyword { $($variant),* }

        impl Keyword {
            pub fn lookup(s: &str) -> Option<Keyword> {
                match s { $($text => Some(Keyword::$variant),)* _ => None }
            }
            pub fn as_str(self) -> &'static str {
                match self { $(Keyword::$variant => $text),* }
            }
        }
    };
}

keywords! {
    Abstract = "abstract", As = "as", Base = "base", Bool = "bool", Break = "break",
    Byte = "byte", Case = "case", Cast = "cast", Catch = "catch", Char = "char",
    Class = "class", Const = "const", Constructor = "constructor", Continue = "continue",
    Copy = "copy", Default = "default", Destructor = "destructor", Discard = "discard",
    Do = "do", Else = "else", Enum = "enum", Export = "export", Extern = "extern", F32 = "f32", F64 = "f64",
    False = "false", Finally = "finally", For = "for", I8 = "i8", I16 = "i16", I32 = "i32",
    I64 = "i64", If = "if", Import = "import", Mixin = "mixin", Mut = "mut", New = "new",
    Nodiscard = "nodiscard", Null = "null", Override = "override", Own = "own",
    Package = "package", Private = "private", Protected = "protected", Public = "public",
    Ref = "ref", Return = "return", Shared = "shared", Static = "static", String = "string",
    Switch = "switch", This = "this", Throw = "throw", True = "true", Try = "try",
    Ui8 = "ui8", Ui16 = "ui16", Ui32 = "ui32", Ui64 = "ui64", Using = "using", Var = "var",
    Virtual = "virtual", Void = "void", Weak = "weak", While = "while",
}

macro_rules! puncts {
    ($($variant:ident = $text:literal),* $(,)?) => {
        /// Satzzeichen und Operatoren. `<<` und `>>` gibt es nicht als Token.
        #[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
        pub enum Punct { $($variant),* }

        impl Punct {
            pub fn as_str(self) -> &'static str {
                match self { $(Punct::$variant => $text),* }
            }
            /// Alle Satzzeichen, längste zuerst (größter Treffer gewinnt).
            const ALL: &'static [Punct] = &[$(Punct::$variant),*];
        }
    };
}

puncts! {
    // drei Zeichen gibt es nicht; zwei Zeichen zuerst
    QuestionDot = "?.", QuestionQuestion = "??", ColonColon = "::", DotDot = "..",
    PlusPlus = "++", MinusMinus = "--", AndAnd = "&&", OrOr = "||", EqEq = "==",
    NotEq = "!=", LtEq = "<=", GtEq = ">=", PlusEq = "+=", MinusEq = "-=", StarEq = "*=",
    SlashEq = "/=", PercentEq = "%=", Arrow = "=>",
    LBrace = "{", RBrace = "}", LParen = "(", RParen = ")", LBracket = "[", RBracket = "]",
    Semi = ";", Comma = ",", Dot = ".", Question = "?", Colon = ":", Assign = "=",
    Lt = "<", Gt = ">", Plus = "+", Minus = "-", Star = "*", Slash = "/", Percent = "%",
    Bang = "!", Tilde = "~", Amp = "&", Pipe = "|", Caret = "^",
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum TokenKind {
    Keyword(Keyword),
    /// Bezeichner, einschließlich `main`
    Ident(String),
    Int(String),
    Float(String),
    /// Inhalt ohne Anführungszeichen, Escapes noch nicht aufgelöst
    Str(String),
    Char(String),
    /// Interpolationsliteral `$"…"` (M44): Inhalt ohne `$"` und `"`, Platzhalter noch nicht zerlegt
    Interp(String),
    Punct(Punct),
    /// Zeichen, das kein Token beginnt; der Parser meldet es als Fehler.
    Error(String),
    Eof,
}

impl fmt::Display for TokenKind {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            TokenKind::Keyword(k) => write!(f, "'{}'", k.as_str()),
            TokenKind::Ident(s) | TokenKind::Int(s) | TokenKind::Float(s) => write!(f, "'{s}'"),
            TokenKind::Str(s) => write!(f, "'\"{s}\"'"),
            TokenKind::Char(s) => write!(f, "''{s}''"),
            TokenKind::Interp(s) => write!(f, "'$\"{s}\"'"),
            TokenKind::Punct(p) => write!(f, "'{}'", p.as_str()),
            TokenKind::Error(s) => write!(f, "{s}"),
            TokenKind::Eof => write!(f, "end of file"),
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Token {
    pub kind: TokenKind,
    pub span: Span,
}

struct Lexer<'a> {
    chars: Vec<char>,
    pos: usize,
    line: u32,
    col: u64,
    _src: &'a str,
    /// M50 (R-4.49): das letzte Token war `.` oder `?.`; dann sind Ziffern eine Ganzzahl ohne
    /// Nachkommastellen (`t.0.1` ist Element 1 von Element 0)
    after_dot: bool,
    /// Abstand der Fehlerstelle zum Anfang des letzten Tokens, wenn es ein Fehler ist
    bad_at: usize,
}

/// Zerlegt den (vorverarbeiteten) Quelltext in Tokens. Ein Zeichen, das kein Token
/// beginnt, wird zu einem `Error`-Token; danach endet die Zerlegung.
pub fn lex(source: &str) -> Vec<Token> {
    let mut lx = Lexer { chars: source.chars().collect(), pos: 0, line: 1, col: 0, _src: source, after_dot: false, bad_at: 0 };
    let mut tokens = Vec::new();
    loop {
        lx.skip_trivia_or_error(&mut tokens);
        if matches!(tokens.last(), Some(Token { kind: TokenKind::Error(_), .. })) {
            break;
        }
        let span = Span { line: lx.line, col: lx.col };
        if lx.pos >= lx.chars.len() {
            tokens.push(Token { kind: TokenKind::Eof, span });
            break;
        }
        let kind = lx.next_token();
        lx.after_dot = matches!(kind, TokenKind::Punct(Punct::Dot | Punct::QuestionDot));
        let stop = matches!(kind, TokenKind::Error(_));
        // ein Literal liegt bis zur Fehlerstelle in einer Zeile
        let span = if stop { Span { line: span.line, col: span.col + lx.bad_at as u64 } } else { span };
        tokens.push(Token { kind, span });
        if stop {
            break;
        }
    }
    tokens
}

/// Grund und Stelle, an der ein Interpolationsliteral scheitert
type Bad = (&'static str, usize);

const BAD_ESCAPE: &str = "invalid escape sequence";
const OPEN_HOLE: &str = "unterminated placeholder in an interpolated string literal";

/// Länge der Escape-Folge ab `n` (dort steht `\`); `None`, wenn sie ungültig ist (Kapitel 2):
/// `\n \t \r \0 \\ \" \'`, `\u` mit genau vier Hexziffern oder `\u{…}` mit einer bis sechs;
/// der Codepunkt ist höchstens 10FFFF und kein Surrogat.
pub(crate) fn escape_len(cs: &[char], n: usize) -> Option<usize> {
    match cs.get(n + 1)? {
        'n' | 't' | 'r' | '0' | '\\' | '"' | '\'' => return Some(2),
        'u' => {}
        _ => return None,
    }
    let braces = cs.get(n + 2) == Some(&'{');
    let start = if braces { n + 3 } else { n + 2 };
    let limit = if braces { 6 } else { 4 };
    let mut end = start;
    let mut code: u32 = 0;
    while end - start < limit {
        match cs.get(end).and_then(|c| if c.is_ascii_hexdigit() { c.to_digit(16) } else { None }) {
            Some(d) => code = code * 16 + d,
            None => break,
        }
        end += 1;
    }
    let digits = end - start;
    if braces {
        if digits == 0 || cs.get(end) != Some(&'}') {
            return None;
        }
        end += 1;
    } else if digits != 4 {
        return None;
    }
    if code > 0x10FFFF || (0xD800..=0xDFFF).contains(&code) {
        return None;
    }
    Some(end - n)
}

/// Ende eines gewöhnlichen Stringliterals im Platzhalter ab `start` (dort steht `"`): die Stelle
/// hinter dem schließenden `"`. Ein Fehler ist eine ungültige Escape-Folge oder das Zeilenende
/// (dann ist der Platzhalter ab `hole` offen).
fn plain_end(cs: &[char], start: usize, hole: usize) -> Result<usize, Bad> {
    let mut n = start + 1;
    loop {
        match cs.get(n) {
            Some('"') => return Ok(n + 1),
            Some('\\') => n += escape_len(cs, n).ok_or((BAD_ESCAPE, n))?,
            Some(c) if *c != '\r' && *c != '\n' => n += 1,
            _ => return Err((OPEN_HOLE, hole)),
        }
    }
}

/// Länge eines Zeichenliterals ab `n` (dort steht `'`) im Platzhalter; `None`, wenn keins folgt.
fn char_lit_len(cs: &[char], n: usize) -> Option<usize> {
    let len = match cs.get(n + 1)? {
        '\\' => escape_len(cs, n + 1)?,
        '\'' | '\r' | '\n' => return None,
        _ => 1,
    };
    (cs.get(n + 1 + len) == Some(&'\'')).then_some(len + 2)
}

/// Ende eines Interpolationsliterals ab `start` (dort steht `$"`, M44): die Stelle hinter dem
/// schließenden `"`, sonst Grund und Stelle des Fehlers. `{{` und `}}` sind Text; ein
/// Platzhalter endet an der passenden `}`.
pub(crate) fn interp_end(cs: &[char], start: usize) -> Result<usize, Bad> {
    let mut n = start + 2;
    loop {
        let next = cs.get(n + 1).copied();
        match cs.get(n) {
            None | Some('\r' | '\n') => return Err(("unterminated interpolated string literal", start)),
            Some('"') => return Ok(n + 1),
            Some('\\') => n += escape_len(cs, n).ok_or((BAD_ESCAPE, n))?,
            Some('{') if next == Some('{') => n += 2,
            Some('{') => n = hole_end(cs, n + 1)?,
            Some('}') if next == Some('}') => n += 2,
            Some('}') => return Err(("unmatched '}' in an interpolated string literal (write '}}' for a brace)", n)),
            Some(_) => n += 1,
        }
    }
}

/// Ende eines Platzhalters, dessen Inhalt bei `start` beginnt: die Stelle hinter der
/// passenden `}`; ein Fehler, wenn er vor dem Zeilenende nicht endet oder einen Kommentar enthält.
pub(crate) fn hole_end(cs: &[char], start: usize) -> Result<usize, Bad> {
    let mut n = start;
    let mut depth = 1;
    loop {
        let at = |i: usize| cs.get(i).copied().unwrap_or('\0');
        let c = match cs.get(n) {
            None | Some('\r' | '\n') => return Err((OPEN_HOLE, start - 1)),
            Some(c) => *c,
        };
        if c == '/' && matches!(at(n + 1), '/' | '*') {
            return Err(("a placeholder cannot contain a comment", n));
        }
        if c == '"' {
            n = plain_end(cs, n, start - 1)?;
        } else if c == '$' && at(n + 1) == '"' {
            n = interp_end(cs, n)?;
        } else if let Some(len) = if c == '\'' { char_lit_len(cs, n) } else { None } {
            n += len;
        } else {
            if c == '{' {
                depth += 1;
            } else if c == '}' {
                depth -= 1;
                if depth == 0 {
                    return Ok(n + 1);
                }
            }
            n += 1;
        }
    }
}

/// Ein Zeichen für eine Meldung: `'x'`, unsichtbare als `U+XXXX`
pub(crate) fn shown(c: char) -> String {
    let hidden = matches!(c, '\0'..=' ' | '\u{7F}'..='\u{A0}' | '\u{AD}' | '\u{2000}'..='\u{200F}'
        | '\u{2028}'..='\u{202F}' | '\u{205F}'..='\u{206F}' | '\u{3000}' | '\u{FEFF}');
    if hidden { format!("U+{:04X}", c as u32) } else { format!("'{c}'") }
}

fn is_ident_start(c: char) -> bool {
    c.is_ascii_alphabetic() || c == '_'
}

fn is_ident_char(c: char) -> bool {
    c.is_ascii_alphanumeric() || c == '_'
}

impl Lexer<'_> {
    fn peek(&self, offset: usize) -> Option<char> {
        self.chars.get(self.pos + offset).copied()
    }

    fn bump(&mut self) -> char {
        let c = self.chars[self.pos];
        self.pos += 1;
        if c == '\n' {
            self.line += 1;
            self.col = 0;
        } else {
            self.col += 1;
        }
        c
    }

    fn skip_trivia_or_error(&mut self, tokens: &mut Vec<Token>) {
        loop {
            match self.peek(0) {
                Some(' ' | '\t' | '\r' | '\n') => {
                    self.bump();
                }
                Some('/') if self.peek(1) == Some('/') => {
                    while !matches!(self.peek(0), None | Some('\r' | '\n')) {
                        self.bump();
                    }
                }
                Some('/') if self.peek(1) == Some('*') => {
                    let span = Span { line: self.line, col: self.col };
                    self.bump();
                    self.bump();
                    loop {
                        match self.peek(0) {
                            None => {
                                tokens.push(Token {
                                    kind: TokenKind::Error("unterminated block comment".into()),
                                    span,
                                });
                                return;
                            }
                            Some('*') if self.peek(1) == Some('/') => {
                                self.bump();
                                self.bump();
                                break;
                            }
                            _ => {
                                self.bump();
                            }
                        }
                    }
                }
                _ => return,
            }
        }
    }

    /// Länge einer Ziffernfolge ab `offset`: `[0-9] ([0-9_]* [0-9])?` bzw. hexadezimal.
    fn digits_len(&self, offset: usize, hex: bool) -> usize {
        let ok = |c: char| if hex { c.is_ascii_hexdigit() } else { c.is_ascii_digit() };
        if !self.peek(offset).is_some_and(ok) {
            return 0;
        }
        let mut end = offset + 1;
        let mut last_digit = end;
        while let Some(c) = self.peek(end) {
            if ok(c) {
                end += 1;
                last_digit = end;
            } else if c == '_' {
                end += 1;
            } else {
                break;
            }
        }
        last_digit - offset
    }

    fn take(&mut self, n: usize) -> String {
        (0..n).map(|_| self.bump()).collect()
    }

    fn next_token(&mut self) -> TokenKind {
        self.bad_at = 0;
        let c = self.peek(0).unwrap();
        if is_ident_start(c) {
            let mut n = 1;
            while self.peek(n).is_some_and(is_ident_char) {
                n += 1;
            }
            let text = self.take(n);
            return match Keyword::lookup(&text) {
                Some(k) => TokenKind::Keyword(k),
                None => TokenKind::Ident(text),
            };
        }
        if c.is_ascii_digit() {
            return self.number();
        }
        if c == '"' {
            return self.quoted('"', true);
        }
        if c == '\'' {
            return self.quoted('\'', false);
        }
        if c == '$' && self.peek(1) == Some('"') {
            return match interp_end(&self.chars, self.pos) {
                Ok(end) => {
                    let text = self.take(end - self.pos);
                    let inner: String = text.chars().skip(2).take(text.chars().count() - 3).collect();
                    TokenKind::Interp(inner)
                }
                Err((why, at)) => {
                    self.bad_at = at - self.pos;
                    self.bump();
                    TokenKind::Error(why.into())
                }
            };
        }
        for p in Punct::ALL {
            let text = p.as_str();
            if text.chars().enumerate().all(|(i, ch)| self.peek(i) == Some(ch)) {
                self.take(text.chars().count());
                return TokenKind::Punct(*p);
            }
        }
        self.bump();
        TokenKind::Error(format!("unexpected character {}", shown(c)))
    }

    fn number(&mut self) -> TokenKind {
        if self.peek(0) == Some('0') && self.peek(1) == Some('x') {
            let hex = self.digits_len(2, true);
            if hex > 0 {
                return TokenKind::Int(self.take(2 + hex));
            }
        }
        let int = self.digits_len(0, false);
        // FloatLiteral : Digits '.' Digits ([eE] [+-]? Digits)?
        if self.peek(int) == Some('.') && !self.after_dot {
            let frac = self.digits_len(int + 1, false);
            if frac > 0 {
                let mut n = int + 1 + frac;
                if matches!(self.peek(n), Some('e' | 'E')) {
                    let sign = usize::from(matches!(self.peek(n + 1), Some('+' | '-')));
                    let exp = self.digits_len(n + 1 + sign, false);
                    if exp > 0 {
                        n += 1 + sign + exp;
                    }
                }
                return TokenKind::Float(self.take(n));
            }
        }
        TokenKind::Int(self.take(int))
    }

    /// StringLiteral : '"' (~["\\\r\n] | Escape)* '"'
    /// CharLiteral   : '\'' (~['\\\r\n] | Escape) '\''
    fn quoted(&mut self, quote: char, many: bool) -> TokenKind {
        // Länge eines Elements ab n: ein Zeichen oder ein Escape; None, wenn keins folgt.
        let element = |lx: &Self, n: usize| -> Option<usize> {
            match lx.peek(n) {
                Some('\\') => escape_len(&lx.chars, lx.pos + n),
                Some(c) if c != quote && c != '\r' && c != '\n' => Some(1),
                _ => None,
            }
        };
        let mut n = 1;
        let mut count = 0;
        loop {
            if self.peek(n) == Some(quote) && (many || count == 1) {
                break;
            }
            match element(self, n) {
                Some(len) if many || count == 0 => {
                    n += len;
                    count += 1;
                }
                _ => {
                    let bad_escape = self.peek(n) == Some('\\') && element(self, n).is_none();
                    self.bump();
                    if bad_escape {
                        // an der Escape-Folge, nicht am Anfang des Literals
                        self.bad_at = n;
                        return TokenKind::Error(BAD_ESCAPE.to_string());
                    }
                    let what = if many { "string" } else { "character" };
                    return TokenKind::Error(format!("invalid {what} literal"));
                }
            }
        }
        let text = self.take(n + 1);
        let inner: String = text.chars().skip(1).take(n - 1).collect();
        if many {
            TokenKind::Str(inner)
        } else {
            TokenKind::Char(inner)
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn kinds(src: &str) -> Vec<TokenKind> {
        lex(src).into_iter().map(|t| t.kind).collect()
    }

    #[test]
    fn zahlen() {
        use TokenKind::*;
        assert_eq!(kinds("1..3"), vec![Int("1".into()), Punct(super::Punct::DotDot), Int("3".into()), Eof]);
        assert_eq!(kinds("1.0e10 2.5E-3"), vec![Float("1.0e10".into()), Float("2.5E-3".into()), Eof]);
        assert_eq!(kinds("1.0e"), vec![Float("1.0".into()), Ident("e".into()), Eof]);
        assert_eq!(kinds("1_"), vec![Int("1".into()), Ident("_".into()), Eof]);
        assert_eq!(kinds("0xFF_FF"), vec![Int("0xFF_FF".into()), Eof]);
        assert_eq!(kinds("1e10"), vec![Int("1".into()), Ident("e10".into()), Eof]);
    }

    #[test]
    fn satzzeichen() {
        use super::Punct as P;
        use TokenKind::Punct as T;
        assert_eq!(kinds("a?.b ?? c"), vec![
            TokenKind::Ident("a".into()), T(P::QuestionDot), TokenKind::Ident("b".into()),
            T(P::QuestionQuestion), TokenKind::Ident("c".into()), TokenKind::Eof]);
        assert_eq!(kinds(">>"), vec![T(P::Gt), T(P::Gt), TokenKind::Eof]);
    }

    /// Spalten über 2^20 bleiben erhalten, auch in Platzhaltern und an erzeugten Stellen.
    #[test]
    fn weite_spalten() {
        let blank = " ".repeat(1_048_595);
        let tokens = super::lex(&format!("i32 main(string[] args) {{{blank}x; return 0; }}\n"));
        let x = tokens.iter().find(|t| t.kind == TokenKind::Ident("x".into())).expect("x");
        assert_eq!(x.span.to_string(), "1:1048620");
        let made = super::Span { line: 1, col: x.span.col + super::SPAN_SYNTH * 70_000 };
        assert_eq!(made.to_string(), "1:1048620");
        assert_eq!(made.real(), x.span);
        assert_ne!(made, x.span);
    }
}
