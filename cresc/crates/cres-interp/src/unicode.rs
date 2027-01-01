//! Eigenschaften und Abbildungen der Zeichen nach Unicode 16.0 (R-13.12, R-13.13). Die Standardbibliothek
//! von Rust folgt der Version ihres Übersetzers und taugt deshalb nicht dafür: Eine neuere ändert auch
//! Zeichen, die es vorher schon gab.
#[path = "unicode_tables.rs"]
mod tables;
use tables::*;

fn within(ranges: &[[u32; 2]], c: char) -> bool {
    let at = ranges.partition_point(|r| r[1] < c as u32);
    ranges.get(at).is_some_and(|r| r[0] <= c as u32)
}

pub(crate) fn is_letter(c: char) -> bool {
    within(&ALPHA, c)
}

pub(crate) fn is_upper(c: char) -> bool {
    within(&UPPER, c)
}

pub(crate) fn is_lower(c: char) -> bool {
    within(&LOWER, c)
}

pub(crate) fn is_whitespace(c: char) -> bool {
    within(&SPACE, c)
}

/// Dezimalziffern nach Unicode 16.0 (Kategorie Nd, R-13.12): Anfänge der Läufe von je zehn Ziffern
const DIGIT0: [u32; 76] = [
    0x30, 0x660, 0x6F0, 0x7C0, 0x966, 0x9E6, 0xA66, 0xAE6,
    0xB66, 0xBE6, 0xC66, 0xCE6, 0xD66, 0xDE6, 0xE50, 0xED0,
    0xF20, 0x1040, 0x1090, 0x17E0, 0x1810, 0x1946, 0x19D0, 0x1A80,
    0x1A90, 0x1B50, 0x1BB0, 0x1C40, 0x1C50, 0xA620, 0xA8D0, 0xA900,
    0xA9D0, 0xA9F0, 0xAA50, 0xABF0, 0xFF10, 0x104A0, 0x10D30, 0x10D40,
    0x11066, 0x110F0, 0x11136, 0x111D0, 0x112F0, 0x11450, 0x114D0, 0x11650,
    0x116C0, 0x116D0, 0x116DA, 0x11730, 0x118E0, 0x11950, 0x11BF0, 0x11C50,
    0x11D50, 0x11DA0, 0x11F50, 0x16130, 0x16A60, 0x16AC0, 0x16B50, 0x16D70,
    0x1CCF0, 0x1D7CE, 0x1D7D8, 0x1D7E2, 0x1D7EC, 0x1D7F6, 0x1E140, 0x1E2F0,
    0x1E4F0, 0x1E5F1, 0x1E950, 0x1FBF0,
];

pub(crate) fn is_digit(c: char) -> bool {
    DIGIT0.iter().any(|&zero| (zero..zero + 10).contains(&(c as u32)))
}

/// Volle Abbildung eines Zeichens, wenn sie ein anderes oder mehrere ergibt
fn full(map: &[[u32; 4]], c: char) -> Option<&[u32]> {
    let row = &map[map.binary_search_by_key(&(c as u32), |r| r[0]).ok()?];
    let n = row[1..].iter().position(|&m| m == 0).unwrap_or(3);
    Some(&row[1..1 + n])
}

fn scalar(c: u32) -> char {
    char::from_u32(c).expect("the tables hold only scalar values")
}

/// Einfache Abbildung eines Zeichens auf Großschreibung (R-13.12): Hat die volle Abbildung mehrere
/// Zeichen (`ß` → `SS`), bleibt es, wie es ist; nur griechische Buchstaben mit Iota darunter haben
/// daneben eine einfache, ihre Titelform.
pub(crate) fn simple_upper(c: char) -> char {
    match (full(&UPMAP, c), c) {
        (None, _) => c,
        (Some(&[one]), _) => scalar(one),
        (_, '\u{1F80}'..='\u{1FAF}') if c as u32 & 8 == 0 => scalar(c as u32 + 8),
        (_, '\u{1FB3}' | '\u{1FC3}' | '\u{1FF3}') => scalar(c as u32 + 9),
        _ => c,
    }
}

/// Einfache Abbildung auf Kleinschreibung; mehrteilig ist die volle nur bei `İ`, dessen einfache
/// Abbildung ihr erstes Zeichen ist.
pub(crate) fn simple_lower(c: char) -> char {
    full(&LOWMAP, c).map_or(c, |m| scalar(m[0]))
}

fn push(out: &mut String, map: &[[u32; 4]], c: char) {
    match full(map, c) {
        Some(m) => out.extend(m.iter().map(|&x| scalar(x))),
        None => out.push(c),
    }
}

pub(crate) fn to_upper(text: &str) -> String {
    let mut out = String::with_capacity(text.len());
    text.chars().for_each(|c| push(&mut out, &UPMAP, c));
    out
}

/// Volle Abbildung auf Kleinschreibung mit der Regel für das Sigma am Wortende
pub(crate) fn to_lower(text: &str) -> String {
    let mut out = String::with_capacity(text.len());
    for (at, c) in text.char_indices() {
        if c == 'Σ' && ends_word(text, at) {
            out.push('ς');
        } else {
            push(&mut out, &LOWMAP, c);
        }
    }
    out
}

/// Steht das Sigma bei `at` am Ende eines Worts? Davor steht ein Zeichen mit Groß- und
/// Kleinschreibung, dahinter keines; Zeichen, die dabei nicht zählen, werden übergangen.
fn ends_word(text: &str, at: usize) -> bool {
    let cased = |c: Option<char>| c.is_some_and(|c| within(&CASED, c));
    let counts = |c: &char| !within(&IGNORABLE, *c);
    cased(text[..at].chars().rev().find(counts)) && !cased(text[at + 'Σ'.len_utf8()..].chars().find(counts))
}

pub(crate) fn trim_start(text: &str) -> &str {
    text.trim_start_matches(is_whitespace)
}

pub(crate) fn trim_end(text: &str) -> &str {
    text.trim_end_matches(is_whitespace)
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Zeichen, deren Eigenschaften sich nach Unicode 16.0 geändert haben
    #[test]
    fn version_16() {
        assert!(is_lower('\u{295}') && is_letter('\u{295}') && !is_letter('\u{10940}'));
        assert_eq!((simple_upper('\u{277}'), simple_upper('\u{19B}')), ('\u{277}', '\u{A7DC}'));
    }

    #[test]
    fn mappings() {
        assert_eq!(to_upper("straße ŉ ᾳ"), "STRASSE ʼN ΑΙ");
        assert_eq!((simple_upper('ß'), simple_upper('ᾳ'), simple_lower('İ')), ('ß', 'ᾼ', 'i'));
        assert_eq!(to_lower("İ ΟΔΟΣ ΟΔΟΣ. Σ ΣΑ Α'Σ' ΑΣ'Α"), "i\u{307} οδος οδος. σ σα α'ς' ασ'α");
    }
}
