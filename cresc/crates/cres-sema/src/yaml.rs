//! Die Teilmenge von YAML, die `cres.yaml` und `cres.lock` verwenden (R-11.13): Zuordnungen,
//! Listen, `[a, b]`, einfache Werte mit oder ohne Anführungszeichen und Kommentare. Jeder Wert
//! kennt seine Zeile; was nicht dazugehört, ist ein Fehler an seiner Zeile.

#[derive(Debug, Clone, PartialEq)]
pub enum Value {
    Str(String),
    List(Vec<Node>),
    Map(Vec<(String, Node)>),
}

#[derive(Debug, Clone, PartialEq)]
pub struct Node {
    pub value: Value,
    /// Zeile, in der der Wert bzw. sein Schlüssel steht (ab 1)
    pub line: u32,
}

impl Node {
    pub fn as_str(&self) -> Option<&str> {
        match &self.value {
            Value::Str(s) => Some(s),
            _ => None,
        }
    }
    pub fn as_list(&self) -> &[Node] {
        match &self.value {
            Value::List(l) => l,
            _ => &[],
        }
    }
    pub fn entries(&self) -> &[(String, Node)] {
        match &self.value {
            Value::Map(m) => m,
            _ => &[],
        }
    }
    pub fn get(&self, key: &str) -> Option<&Node> {
        self.entries().iter().find(|(k, _)| k == key).map(|(_, v)| v)
    }
}

#[derive(Debug)]
pub struct YamlError {
    pub line: u32,
    pub message: String,
}

type Res<T> = Result<T, YamlError>;

fn fail<T>(line: u32, message: impl Into<String>) -> Res<T> {
    Err(YamlError { line, message: message.into() })
}

const NO_TAB: &str = "A tab is not allowed here; use spaces";
const UNSUPPORTED: &str = "This form of YAML is not supported";
const OPEN_LIST: &str = "The list in brackets does not end on this line";
const INDENTATION: &str = "Unexpected indentation";

/// Eine Zeile mit Inhalt: Einrückung und Text ab dort
struct Line {
    indent: usize,
    text: Vec<char>,
    number: u32,
}

fn blank(c: char) -> bool {
    c == ' ' || c == '\t'
}

fn text(line: u32, s: impl Into<String>) -> Node {
    Node { value: Value::Str(s.into()), line }
}

/// Liest Schlüssel und Werte innerhalb einer Zeile
struct Scan {
    s: Vec<char>,
    p: usize,
    line: u32,
}

impl Scan {
    fn at(&self, i: usize) -> Option<char> {
        self.s.get(i).copied()
    }

    /// Ist das Zeichen an `i` Leerraum oder die Zeile dort zu Ende?
    fn gap(&self, i: usize) -> bool {
        self.at(i).is_none_or(blank)
    }

    /// Steht hier ein Kommentar? `#` am Anfang oder nach Leerraum
    fn comment(&self) -> bool {
        self.at(self.p) == Some('#') && (self.p == 0 || blank(self.s[self.p - 1]))
    }

    /// Ist der Rest der Zeile leer oder ein Kommentar? Überspringt Leerzeichen; ein Tabulator
    /// vor weiterem Inhalt ist ein Fehler
    fn at_end(&mut self) -> Res<bool> {
        let mut tab = false;
        while let Some(c) = self.at(self.p).filter(|c| blank(*c)) {
            tab |= c == '\t';
            self.p += 1;
        }
        if self.p >= self.s.len() || self.comment() {
            return Ok(true);
        }
        if tab { fail(self.line, NO_TAB) } else { Ok(false) }
    }

    /// Stelle nach dem `:` eines Schlüssels, der an `p` beginnt
    fn key_end(&self) -> Option<usize> {
        if "\"'[]{},&*!|>%@`#".contains(self.at(self.p)?) {
            return None;
        }
        let mut i = self.p;
        while self.at(i).is_some_and(|c| c != ':' && !blank(c)) {
            i += 1;
        }
        let stop = i;
        while self.at(i) == Some(' ') {
            i += 1;
        }
        (stop != self.p && self.at(i) == Some(':') && self.gap(i + 1)).then_some(i + 1)
    }

    /// Der Schlüssel an `p`; danach steht `p` hinter dem `:`
    fn key(&mut self) -> Res<String> {
        let Some(stop) = self.key_end() else {
            let first = self.at(self.p).unwrap_or(' ');
            if first == '"' || first == '\'' {
                return fail(self.line, "A key is written without quotes");
            }
            let marker = self.s.starts_with(&['-', '-', '-']) || self.s == ['.', '.', '.'];
            return fail(self.line, if marker || "[]{},&*!|>%@`".contains(first) { UNSUPPORTED } else { "Expected a key" });
        };
        let name: String = self.s[self.p..stop - 1].iter().collect();
        self.p = stop;
        Ok(name.trim_end_matches(' ').to_string())
    }

    /// Text in Anführungszeichen: in `'…'` steht `''` für ein `'`, in `"…"` stehen `\"` und
    /// `\\` für `"` und `\`
    fn quoted(&mut self) -> Res<String> {
        let q = self.s[self.p];
        self.p += 1;
        let mut out = String::new();
        while let Some(mut c) = self.at(self.p) {
            self.p += 1;
            let next = self.at(self.p);
            if c == q {
                if q == '"' || next != Some(q) {
                    return Ok(out);
                }
                self.p += 1;
            } else if c == '\\' && q == '"' {
                match next {
                    Some(e @ ('"' | '\\')) => c = e,
                    _ => return fail(self.line, "In double quotes, \\ may only stand before \" or \\; use single quotes"),
                }
                self.p += 1;
            }
            out.push(c);
        }
        fail(self.line, "The quoted text does not end on this line")
    }

    /// Text ohne Anführungszeichen bis zum Kommentar, in einer Liste in Klammern bis `,` oder `]`
    fn plain(&mut self, in_list: bool) -> Res<String> {
        let start = self.p;
        let first = self.s[start];
        if "[]{},&*!|>%@`".contains(first) || (matches!(first, '-' | '?' | ':') && self.gap(start + 1)) {
            return fail(self.line, UNSUPPORTED);
        }
        while let Some(c) = self.at(self.p).filter(|_| !self.comment()) {
            if in_list && (c == ',' || c == ']') {
                break;
            }
            if in_list && matches!(c, '[' | '{' | '}') {
                return fail(self.line, UNSUPPORTED);
            }
            if c == ':' && self.gap(self.p + 1) {
                return fail(self.line, "A value with ':' before a space or at its end must be in quotes");
            }
            self.p += 1;
        }
        let out: String = self.s[start..self.p].iter().collect();
        let out = out.trim_end_matches(blank);
        if out.contains('\t') { fail(self.line, NO_TAB) } else { Ok(out.to_string()) }
    }

    fn text(&mut self, in_list: bool) -> Res<String> {
        if matches!(self.s[self.p], '"' | '\'') { self.quoted() } else { self.plain(in_list) }
    }

    /// Der Wert im Rest der Zeile; `None`, wenn dort keiner steht
    fn value(&mut self) -> Res<Option<Node>> {
        if self.at_end()? {
            return Ok(None);
        }
        let node = if self.s[self.p] != '[' {
            text(self.line, self.text(false)?)
        } else {
            let mut items = Vec::new();
            self.p += 1;
            loop {
                if self.at_end()? {
                    return fail(self.line, OPEN_LIST);
                }
                match self.s[self.p] {
                    ']' => {
                        self.p += 1;
                        break;
                    }
                    ',' => return fail(self.line, "Expected a value before ','"),
                    _ => items.push(text(self.line, self.text(true)?)),
                }
                if self.at_end()? {
                    return fail(self.line, OPEN_LIST);
                }
                match self.s[self.p] {
                    ',' => self.p += 1,
                    ']' => {}
                    _ => return fail(self.line, "Expected ',' or ']' in the list"),
                }
            }
            Node { value: Value::List(items), line: self.line }
        };
        if self.at_end()? { Ok(Some(node)) } else { fail(self.line, "Unexpected text after the value") }
    }
}

fn is_item(text: &[char]) -> bool {
    text.first() == Some(&'-') && text.get(1).copied().is_none_or(blank)
}

struct Reader {
    lines: Vec<Line>,
    pos: usize,
}

impl Reader {
    fn here(&self) -> Option<&Line> {
        self.lines.get(self.pos)
    }

    fn scan(&self, p: usize) -> Scan {
        let l = &self.lines[self.pos];
        Scan { s: l.text.clone(), p, line: l.number }
    }

    /// Eine Zeile `schlüssel: …` einer Zuordnung mit der Einrückung `indent`; `scan` steht am Schlüssel
    fn entry(&mut self, map: &mut Vec<(String, Node)>, mut scan: Scan, indent: usize) -> Res<()> {
        let name = scan.key()?;
        if map.iter().any(|(k, _)| *k == name) {
            return fail(scan.line, format!("Duplicate entry '{name}'"));
        }
        self.pos += 1;
        let value = match scan.value()? {
            Some(v) => v,
            None => self.below(scan.line, indent)?,
        };
        map.push((name, value));
        Ok(())
    }

    /// Weitere Zeilen einer Zuordnung mit der Einrückung `indent`
    fn entries(&mut self, map: &mut Vec<(String, Node)>, indent: usize) -> Res<()> {
        while self.here().is_some_and(|l| l.indent == indent && !is_item(&l.text)) {
            let scan = self.scan(0);
            self.entry(map, scan, indent)?;
        }
        self.no_deeper(indent)
    }

    fn no_deeper(&self, indent: usize) -> Res<()> {
        match self.here() {
            Some(l) if l.indent > indent => fail(l.number, INDENTATION),
            _ => Ok(()),
        }
    }

    /// Wert nach `schlüssel:` auf den folgenden, tiefer (bei Listen auch gleich) eingerückten Zeilen
    fn below(&mut self, number: u32, indent: usize) -> Res<Node> {
        match self.here() {
            Some(l) if l.indent > indent || (l.indent == indent && is_item(&l.text)) => {
                let mut node = self.block()?;
                node.line = number;
                Ok(node)
            }
            _ => Ok(text(number, "")),
        }
    }

    /// Liest den Block, der an `pos` beginnt: eine Liste oder eine Zuordnung
    fn block(&mut self) -> Res<Node> {
        let (indent, line) = (self.lines[self.pos].indent, self.lines[self.pos].number);
        if !is_item(&self.lines[self.pos].text) {
            let mut map = Vec::new();
            self.entries(&mut map, indent)?;
            return match self.here() {
                Some(l) if l.indent == indent => fail(l.number, "Expected a key"),
                _ => Ok(Node { value: Value::Map(map), line }),
            };
        }
        let mut items = Vec::new();
        while self.here().is_some_and(|l| l.indent == indent && is_item(&l.text)) {
            let mut scan = self.scan(1);
            let number = scan.line;
            if scan.at_end()? {
                self.pos += 1;
                let deeper = self.here().is_some_and(|l| l.indent > indent);
                items.push(if deeper { self.block()? } else { text(number, "") });
            } else if scan.key_end().is_some() {
                // Liste von Zuordnungen: "- name: x" und weitere Schlüssel darunter in derselben Spalte
                let column = indent + scan.p;
                let mut map = Vec::new();
                self.entry(&mut map, scan, column)?;
                self.entries(&mut map, column)?;
                items.push(Node { value: Value::Map(map), line: number });
            } else {
                self.pos += 1;
                items.extend(scan.value()?);
            }
        }
        self.no_deeper(indent)?;
        Ok(Node { value: Value::List(items), line })
    }
}

/// Liest ein YAML-Dokument der eingeschränkten Form; eine BOM am Anfang gehört nicht zum Text.
pub fn parse(source: &str) -> Result<Node, YamlError> {
    let source = source.strip_prefix('\u{FEFF}').unwrap_or(source);
    let mut lines = Vec::new();
    for (i, raw) in source.split('\n').enumerate() {
        let raw: Vec<char> = raw.strip_suffix('\r').unwrap_or(raw).chars().collect();
        let indent = raw.iter().take_while(|c| **c == ' ').count();
        let mut start = Scan { s: raw, p: indent, line: i as u32 + 1 };
        if !start.at_end()? {
            lines.push(Line { indent, text: start.s.split_off(indent), number: start.line });
        }
    }
    let Some(first) = lines.first() else {
        return Ok(Node { value: Value::Map(Vec::new()), line: 1 });
    };
    if first.indent > 0 {
        return fail(first.number, INDENTATION);
    }
    let mut reader = Reader { lines, pos: 0 };
    let node = reader.block()?;
    match reader.here() {
        Some(l) => fail(l.number, INDENTATION),
        None => Ok(node),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn projektdatei() {
        let text = "# Kopf\nname: app   # Name\nversion: 0.1.0\nsources:\n  - src\ndependencies:\n  - name: acme.a\n    path: a   # FEHLER\nsymbols:\n  debug: [TRACE, X]\n  release: []\n";
        let doc = parse(text).unwrap();
        assert_eq!(doc.get("name").unwrap().as_str(), Some("app"));
        assert_eq!(doc.get("name").unwrap().line, 2);
        assert_eq!(doc.get("sources").unwrap().as_list()[0].as_str(), Some("src"));
        let dep = &doc.get("dependencies").unwrap().as_list()[0];
        assert_eq!(dep.get("path").unwrap().as_str(), Some("a"));
        assert_eq!(dep.get("path").unwrap().line, 8);
        assert_eq!(doc.get("symbols").unwrap().get("debug").unwrap().as_list().len(), 2);
        assert_eq!(doc.get("symbols").unwrap().get("release").unwrap().as_list().len(), 0);
    }

    /// Kurzform eines Werts: Text in Anführungszeichen, Listen und Zuordnungen in Klammern
    fn show(n: &Node) -> String {
        match &n.value {
            Value::Str(s) => format!("{s:?}"),
            Value::List(l) => format!("[{}]", l.iter().map(show).collect::<Vec<_>>().join(", ")),
            Value::Map(m) => format!("{{{}}}", m.iter().map(|(k, v)| format!("{k}: {}", show(v))).collect::<Vec<_>>().join(", ")),
        }
    }

    #[test]
    fn schreibweisen() {
        let cases = [
            ("a: 'x # y'   # z", r#"{a: "x # y"}"#),
            ("a: \"b, c\"\t# z", r#"{a: "b, c"}"#),
            ("a: ['b, c', \"d\", e f,]", r#"{a: ["b, c", "d", "e f"]}"#),
            ("a: 'it''s'", r#"{a: "it's"}"#),
            (r#"a: "N=\"x\\y\"""#, r#"{a: "N=\"x\\y\""}"#),
            ("a: it's # b", r#"{a: "it's"}"#),
            ("a: x#y", r#"{a: "x#y"}"#),
            ("a : https://h:1/p\r\nb: ''\r\n", r#"{a: "https://h:1/p", b: ""}"#),
            ("a:\n-   b: 1\n    c: 2\n-\n  b: 3\n- [x]\n", r#"{a: [{b: "1", c: "2"}, {b: "3"}, ["x"]]}"#),
            ("a:\n  b:\n    - c\nd: -1\n", r#"{a: {b: ["c"]}, d: "-1"}"#),
            ("\n# nur ein Kommentar\n\t\n", "{}"),
            ("\u{FEFF}a: x\nb: y", r#"{a: "x", b: "y"}"#),
            ("\u{FEFF}# Kommentar\na: x", r#"{a: "x"}"#),
            ("\u{FEFF}", "{}"),
        ];
        for (text, want) in cases {
            assert_eq!(show(&parse(text).unwrap_or_else(|e| panic!("{text:?}: {}", e.message))), want, "{text:?}");
        }
    }

    #[test]
    fn abweichungen() {
        let cases = [
            ("a: 1\nb: 2\na: 3", 3, "Duplicate"),
            ("l:\n  - n: 1\n    n: 2", 3, "Duplicate"),
            ("a: \"x", 1, "does not end"),
            ("a: 'x''", 1, "does not end"),
            ("a: \"x\" y", 1, "Unexpected text"),
            ("a: [x] y", 1, "Unexpected text"),
            ("a: [x,\n  y]", 1, "list in brackets"),
            ("a: [x, , y]", 1, "Expected a value"),
            ("a: [\"x\" y]", 1, "Expected ',' or ']'"),
            ("a: [[x]]", 1, "not supported"),
            ("a: \"C:\\dir\"", 1, "double quotes"),
            ("a:\tx", 1, "tab"),
            ("a: x\ty", 1, "tab"),
            ("a:\n\t- x", 2, "tab"),
            ("\"a\": x", 1, "without quotes"),
            ("---\na: x", 1, "not supported"),
            ("a: {b: c}", 1, "not supported"),
            ("a: |\n  x", 1, "not supported"),
            ("a: &b c", 1, "not supported"),
            ("a: b: c", 1, "in quotes"),
            ("a: b:", 1, "in quotes"),
            ("a: - b", 1, "not supported"),
            ("a:b", 1, "Expected a key"),
            ("a: x\n- y", 2, "Expected a key"),
            ("a: x\n  y", 2, "indentation"),
            (" a: x", 1, "indentation"),
            ("a:\n    b: 1\n  c: 2", 3, "indentation"),
            ("- a\nb: 1", 2, "indentation"),
            ("a:\n  -   b: 1\n    c: 2", 3, "indentation"),
            ("\u{FEFF} a: x", 1, "indentation"),
            ("\u{FEFF}a: x\na: y", 2, "Duplicate"),
        ];
        for (text, line, part) in cases {
            let e = parse(text).map(|n| panic!("{text:?}: {}", show(&n))).unwrap_err();
            assert!(e.line == line && e.message.contains(part), "{text:?}: {}: {}", e.line, e.message);
        }
    }
}
