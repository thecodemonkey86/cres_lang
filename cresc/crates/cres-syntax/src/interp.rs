//! Formatangabe eines Platzhalters in einem Interpolationsliteral (M44, R-13.115), gleichwertig
//! zu `cres-compiler/front/src/compiler/syntax/FormatSpec.cres`:
//! `[-] [+] [0] [Breite] [. Stellen] [x]`. Der Parser schreibt nur gültige Angaben um; die
//! Prüfung meldet die übrigen und prüft den Typ.

#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct FormatSpec {
    /// linksbündig (`-`), Vorzeichen immer (`+`), mit Nullen füllen (`0`), hexadezimal (`x`)
    pub left: bool,
    pub plus: bool,
    pub zero: bool,
    pub hex: bool,
    /// `.` mit Stellen
    pub dot: bool,
    /// Ziffern der Breite und der Stellen wie geschrieben; leer ohne
    pub width: String,
    pub digits: String,
    /// Abstand des ersten Zeichens von Breite, Stellen und `x` zum Anfang der Angabe
    pub width_at: usize,
    pub digits_at: usize,
    pub hex_at: usize,
    /// in sich stimmig: Form, Breite 1 bis 999 ohne führende Null, höchstens drei Ziffern für die
    /// Stellen, `-` und `0` nur mit Breite und nicht zusammen, `.` und `x` nicht zusammen
    pub valid: bool,
}

impl FormatSpec {
    pub fn parse(text: &str) -> FormatSpec {
        let cs: Vec<char> = text.chars().collect();
        let n = cs.len();
        let mut f = FormatSpec::default();
        let mut q = 0;
        if q < n && cs[q] == '-' {
            f.left = true;
            q += 1;
        }
        if q < n && cs[q] == '+' {
            f.plus = true;
            q += 1;
        }
        if q < n && cs[q] == '0' {
            f.zero = true;
            q += 1;
        }
        f.width_at = q;
        while q < n && cs[q].is_ascii_digit() {
            q += 1;
        }
        f.width = cs[f.width_at..q].iter().collect();
        if q < n && cs[q] == '.' {
            f.dot = true;
            q += 1;
            f.digits_at = q;
            while q < n && cs[q].is_ascii_digit() {
                q += 1;
            }
            f.digits = cs[f.digits_at..q].iter().collect();
        }
        if q < n && cs[q] == 'x' {
            f.hex = true;
            f.hex_at = q;
            q += 1;
        }
        let shape = q == n && n > 0 && (!f.dot || !f.digits.is_empty());
        let sizes = f.width.len() <= 3 && !f.width.starts_with('0') && f.digits.len() <= 3;
        let flags = (!f.left || !f.width.is_empty()) && (!f.zero || !f.width.is_empty()) && !(f.left && f.zero) && !(f.dot && f.hex) && !(f.plus && f.hex);
        f.valid = shape && sizes && flags;
        f
    }

    /// Ziffern ohne führende Nullen (für das Zahlliteral der Umschreibung)
    pub fn number(ds: &str) -> String {
        let t = ds.trim_start_matches('0');
        if t.is_empty() { "0".to_string() } else { t.to_string() }
    }
}
