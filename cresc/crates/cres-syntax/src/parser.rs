//! Parser für Cres, von Hand geschrieben (rekursiver Abstieg, Vorrangparser für
//! Ausdrücke). Er erkennt dieselbe Sprache wie `cres-grammar/Cres.g4`.
//!
//! Wo ANTLR mit unbegrenzter Vorausschau zwischen Alternativen entscheidet, probiert
//! dieser Parser die Alternativen in der Reihenfolge der Grammatik aus und setzt bei
//! einem Fehlschlag zurück ([`Parser::attempt`]). Bei einer Anweisung reicht ein
//! Versuch bis zum abschließenden `;`, sodass die erste Alternative gewinnt, die die
//! ganze Anweisung liest – wie die Auflösung von ANTLR nach der kleinsten Alternative.
//! Gemeldet wird der Fehler, der am weitesten im Quelltext liegt.

use crate::ast::*;
use crate::interp::FormatSpec;
use crate::lexer::{Keyword as K, Punct as P, Span, Token, TokenKind as T};

const NO_OWN_MUT: &str = "own is not allowed next to mut: a parameter is either borrowed or owned";
const NO_OWN_AS: &str = "own is not allowed after as: a downcast does not transfer ownership";
const NO_OWN_CAST: &str = "own is not allowed in cast<...>: the values it converts have no owner";
const NO_OWN_REF: &str = "own is not allowed after ref: a borrow does not own the value";
const NO_OWN_LOOP: &str = "own is not allowed before a loop variable: the loop keeps the element";
const NO_OWN_PART: &str = "own is not allowed before a part of a borrowed tuple: write it before the parentheses";
const NO_OWN_OWNED_PART: &str = "own is not allowed before a part of an owned tuple: own before the parentheses covers every part";
const NO_DECLARATION: &str = "A declaration is not allowed as a whole branch or loop body: put braces around it";

/// Ein Syntaxfehler mit Position.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct SyntaxError {
    pub span: Span,
    pub message: String,
}

impl std::fmt::Display for SyntaxError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "Line {}:{} {}", self.span.line, self.span.col, self.message)
    }
}

/// Markiert einen Fehlschlag; die Meldung steht in [`Parser::furthest`].
#[derive(Debug)]
pub(crate) struct Fail;

type PResult<T> = Result<T, Fail>;

pub(crate) struct Parser {
    toks: Vec<Token>,
    pos: usize,
    furthest: Option<(usize, String)>,
    next_id: u32,
    literals: Vec<LiteralSite>,
    /// Fehler in einem Platzhalter eines Interpolationsliterals (M44): gilt, solange
    /// `furthest` auf das Token des Literals zeigt; Stelle und Meldung aus dem Platzhalter
    sub: Option<(usize, SyntaxError)>,
}

/// Zusammenhang, in dem ein Typ steht.
#[derive(Clone, Copy, PartialEq, Eq)]
enum TypeCtx {
    /// gewöhnlich: Typargumente und `?` werden immer gelesen
    Plain,
    /// nach `as`: `<` und `?` können auch zum umgebenden Ausdruck gehören
    AfterAs,
}

/// M50: der Rumpf eines Lambdas mit zerlegenden Parametern: die Bindungen `pro`, dann der Block
/// bzw. `return` des Ausdrucks (mit der Marke `lam`: bei `void` ein Ausdruck, R-10.3). Das Ende
/// ist das des Blocks bzw. das Token hinter dem Ausdruck (`end`).
fn parts_body(mut pro: Vec<Stmt>, body: LambdaBody, span: Span, end: Span) -> Block {
    let end = match body {
        LambdaBody::Block(b) => {
            let e = b.end;
            let sp = b.span;
            pro.push(Stmt { kind: StmtKind::Block(b), span: sp, role: Role::Local });
            e
        }
        LambdaBody::Expr(x) => {
            let sp = x.span;
            pro.push(Stmt { kind: StmtKind::Return { borrow_mut: false, lam: true, value: Some(*x) }, span: sp, role: Role::Local });
            end
        }
    };
    Block { stmts: pro, span, end }
}

impl Parser {
    pub(crate) fn new(toks: Vec<Token>) -> Parser {
        Parser { toks, pos: 0, furthest: None, next_id: 0, literals: Vec::new(), sub: None }
    }

    fn expr_id(&mut self) -> u32 {
        self.next_id += 1;
        self.next_id
    }

    pub(crate) fn error(&self) -> SyntaxError {
        let (pos, message) = self.furthest.clone().unwrap_or((self.pos, "Syntax error".into()));
        if let Some((p, e)) = &self.sub {
            if self.furthest.as_ref().is_some_and(|(f, _)| f == p) {
                return e.clone();
            }
        }
        let pos = pos.min(self.toks.len() - 1);
        SyntaxError { span: self.toks[pos].span, message }
    }

    // ------------------------------------------------------------ Hilfen

    fn kind(&self, offset: usize) -> &T {
        let i = (self.pos + offset).min(self.toks.len() - 1);
        &self.toks[i].kind
    }

    fn span(&self) -> Span {
        self.toks[self.pos.min(self.toks.len() - 1)].span
    }

    fn bump(&mut self) {
        if self.pos < self.toks.len() - 1 {
            self.pos += 1;
        }
    }

    fn fail<V>(&mut self, expected: &str) -> PResult<V> {
        let found = match self.kind(0) {
            T::Error(msg) => msg.clone(),
            other => format!("found {other}"),
        };
        let message = format!("Expected {expected}, {found}");
        match &self.furthest {
            Some((p, _)) if *p >= self.pos => {}
            _ => self.furthest = Some((self.pos, message)),
        }
        Err(Fail)
    }

    fn is_p(&self, p: P) -> bool {
        *self.kind(0) == T::Punct(p)
    }

    fn is_p_at(&self, offset: usize, p: P) -> bool {
        *self.kind(offset) == T::Punct(p)
    }

    fn is_k(&self, k: K) -> bool {
        *self.kind(0) == T::Keyword(k)
    }

    fn eat_p(&mut self, p: P) -> bool {
        if self.is_p(p) {
            self.bump();
            true
        } else {
            false
        }
    }

    fn eat_k(&mut self, k: K) -> bool {
        if self.is_k(k) {
            self.bump();
            true
        } else {
            false
        }
    }

    fn expect_p(&mut self, p: P) -> PResult<()> {
        if self.eat_p(p) {
            Ok(())
        } else {
            self.fail(&format!("'{}'", p.as_str()))
        }
    }

    fn expect_k(&mut self, k: K) -> PResult<()> {
        if self.eat_k(k) {
            Ok(())
        } else {
            self.fail(&format!("'{}'", k.as_str()))
        }
    }

    /// Probiert `f`; bei einem Fehlschlag werden Position und Literalstellen zurückgesetzt.
    fn attempt<V>(&mut self, f: impl FnOnce(&mut Self) -> PResult<V>) -> Option<V> {
        let save = self.pos;
        let literals = self.literals.len();
        match f(self) {
            Ok(v) => Some(v),
            Err(Fail) => {
                self.pos = save;
                self.literals.truncate(literals);
                None
            }
        }
    }

    fn ident(&mut self) -> PResult<Ident> {
        if let T::Ident(name) = self.kind(0) {
            let id = Ident { name: name.clone(), span: self.span() };
            self.bump();
            Ok(id)
        } else {
            self.fail("name")
        }
    }

    fn is_ident(&self, offset: usize) -> bool {
        matches!(self.kind(offset), T::Ident(_))
    }

    fn qualified_name(&mut self) -> PResult<QualifiedName> {
        let mut parts = vec![self.ident()?];
        while self.is_p(P::Dot) && self.is_ident(1) {
            self.bump();
            parts.push(self.ident()?);
        }
        Ok(QualifiedName { parts })
    }

    // ------------------------------------------------------------ Dateien

    pub(crate) fn compilation_unit(&mut self) -> PResult<CompilationUnit> {
        let mut package = None;
        if self.eat_k(K::Package) {
            package = Some(self.qualified_name()?);
            self.expect_p(P::Semi)?;
        }
        let mut usings = Vec::new();
        while self.is_k(K::Using) {
            let span = self.span();
            self.bump();
            let mut alias = None;
            if self.is_ident(0) && self.is_p_at(1, P::Assign) {
                alias = Some(self.ident()?);
                self.bump();
            }
            let target = self.qualified_name()?;
            self.expect_p(P::Semi)?;
            usings.push(Using { alias, target, span });
        }
        let mut decls = Vec::new();
        while *self.kind(0) != T::Eof {
            if self.is_k(K::I32) {
                decls.push(TopDecl::Main(self.main_decl()?));
            } else {
                decls.push(self.type_decl()?);
            }
        }
        Ok(CompilationUnit { package, usings, decls, literals: std::mem::take(&mut self.literals), next_id: self.next_id + 1 })
    }

    fn main_decl(&mut self) -> PResult<MainDecl> {
        let span = self.span();
        self.expect_k(K::I32)?;
        if !matches!(self.kind(0), T::Ident(n) if n == "main") {
            return self.fail("'main'");
        }
        self.bump();
        self.expect_p(P::LParen)?;
        self.expect_k(K::String)?;
        self.expect_p(P::LBracket)?;
        self.expect_p(P::RBracket)?;
        let args = self.ident()?;
        self.expect_p(P::RParen)?;
        let body = self.block()?;
        Ok(MainDecl { args, body, span })
    }

    fn type_decl(&mut self) -> PResult<TopDecl> {
        let export = self.eat_k(K::Export);
        let span = self.span();
        // extern("lib") vor einer Klasse oder einem Handle-Typ (Kapitel 15)
        let mut ext = None;
        if self.eat_k(K::Extern) {
            self.expect_p(P::LParen)?;
            let lib_span = self.span();
            let T::Str(lib) = self.kind(0).clone() else { return self.fail("string") };
            self.bump();
            self.expect_p(P::RParen)?;
            ext = Some((lib, lib_span));
            if matches!(self.kind(0), T::Ident(n) if n == "handle") {
                self.bump();
                let name = self.ident()?;
                self.expect_p(P::LParen)?;
                let free = self.ident()?;
                self.expect_p(P::RParen)?;
                self.expect_p(P::Semi)?;
                let decl = ClassDecl { export, ext, handle_free: Some(free), is_abstract: false, name, type_params: Vec::new(), base: None, members: Vec::new(), span };
                return Ok(TopDecl::Class(decl));
            }
            if !self.is_k(K::Abstract) && !self.is_k(K::Class) {
                return self.fail("'class' or 'handle'");
            }
        }
        if self.is_k(K::Abstract) || self.is_k(K::Class) {
            let is_abstract = self.eat_k(K::Abstract);
            self.expect_k(K::Class)?;
            let name = self.ident()?;
            let type_params = self.type_params_opt()?;
            let base = if self.eat_p(P::Colon) { Some(self.type_name(TypeCtx::Plain)?) } else { None };
            self.expect_p(P::LBrace)?;
            let mut members = Vec::new();
            let in_extern = ext.is_some();
            while !self.eat_p(P::RBrace) {
                members.push(self.class_member(in_extern)?);
            }
            Ok(TopDecl::Class(ClassDecl { export, ext, handle_free: None, is_abstract, name, type_params, base, members, span }))
        } else if self.eat_k(K::Mixin) {
            let name = self.ident()?;
            let type_params = self.type_params_opt()?;
            self.expect_p(P::LBrace)?;
            let mut members = Vec::new();
            while !self.eat_p(P::RBrace) {
                members.push(self.mixin_member()?);
            }
            Ok(TopDecl::Mixin(MixinDecl { export, name, type_params, members, span }))
        } else if self.eat_k(K::Enum) {
            let name = self.ident()?;
            self.expect_p(P::LBrace)?;
            let mut variants = vec![self.enum_variant()?];
            loop {
                if self.eat_p(P::RBrace) {
                    break;
                }
                self.expect_p(P::Comma)?;
                if self.eat_p(P::RBrace) {
                    break;
                }
                variants.push(self.enum_variant()?);
            }
            Ok(TopDecl::Enum(EnumDecl { export, name, variants, span }))
        } else {
            self.fail("type declaration")
        }
    }

    fn enum_variant(&mut self) -> PResult<EnumVariant> {
        let name = self.ident()?;
        let payload = if self.eat_p(P::LParen) {
            let params = self.param_list()?;
            self.expect_p(P::RParen)?;
            VariantPayload::Data(params)
        } else if self.eat_p(P::Assign) {
            let neg = self.eat_p(P::Minus);
            match self.kind(0).clone() {
                T::Int(v) => {
                    self.bump();
                    VariantPayload::Value(if neg { format!("-{v}") } else { v })
                }
                _ => return self.fail("integer"),
            }
        } else {
            VariantPayload::None
        };
        Ok(EnumVariant { name, payload })
    }

    /// Schranken eines Typ-Parameters nach dem Doppelpunkt, mit & verbunden
    fn constraint_list(&mut self) -> PResult<Vec<Constraint>> {
        let mut constraints = Vec::new();
        loop {
            if self.eat_k(K::New) {
                self.expect_p(P::LParen)?;
                self.expect_p(P::RParen)?;
                constraints.push(Constraint::New);
            } else {
                constraints.push(Constraint::Type(self.type_name(TypeCtx::Plain)?));
            }
            if !self.eat_p(P::Amp) {
                break;
            }
        }
        Ok(constraints)
    }

    /// where-Klausel einer Methode (R-7.30); where ist nur hier ein Schlüsselwort
    fn where_clause(&mut self) -> PResult<(Vec<TypeParam>, Span)> {
        let span = self.span();
        self.bump();
        let mut items = Vec::new();
        loop {
            let name = self.ident()?;
            self.expect_p(P::Colon)?;
            let constraints = self.constraint_list()?;
            items.push(TypeParam { name, constraints });
            if !self.eat_p(P::Comma) {
                break;
            }
        }
        Ok((items, span))
    }

    fn type_params_opt(&mut self) -> PResult<Vec<TypeParam>> {
        let mut params = Vec::new();
        if self.eat_p(P::Lt) {
            loop {
                let name = self.ident()?;
                let mut constraints = Vec::new();
                if self.eat_p(P::Colon) {
                    constraints = self.constraint_list()?;
                }
                params.push(TypeParam { name, constraints });
                if !self.eat_p(P::Comma) {
                    break;
                }
            }
            self.expect_p(P::Gt)?;
        }
        Ok(params)
    }

    // ------------------------------------------------------------ Member

    fn class_member(&mut self, in_extern: bool) -> PResult<ClassMember> {
        let span = self.span();
        for (k, access) in [(K::Public, Access::Public), (K::Private, Access::Private), (K::Protected, Access::Protected)] {
            if self.is_k(k) {
                self.bump();
                self.expect_p(P::Colon)?;
                return Ok(ClassMember::Access(access, span));
            }
        }
        if self.eat_k(K::Constructor) {
            let params = self.params()?;
            let mut base_args = None;
            if self.eat_p(P::Colon) {
                self.expect_k(K::Base)?;
                base_args = Some(self.args()?);
            }
            let body = self.block()?;
            return Ok(ClassMember::Constructor(ConstructorDecl { params, base_args, body, span }));
        }
        if self.eat_k(K::Destructor) {
            self.expect_p(P::LParen)?;
            self.expect_p(P::RParen)?;
            return Ok(ClassMember::Destructor(self.block()?, span));
        }
        if self.eat_k(K::Copy) {
            self.expect_p(P::LParen)?;
            let param = self.param()?;
            self.expect_p(P::RParen)?;
            return Ok(ClassMember::Copy(param, self.block()?, span));
        }
        if self.eat_k(K::Import) {
            let ty = self.type_name(TypeCtx::Plain)?;
            self.expect_p(P::Semi)?;
            return Ok(ClassMember::Import(ty));
        }
        if let Some(field) = self.attempt(|p| p.field_decl()) {
            return Ok(ClassMember::Field(field));
        }
        Ok(ClassMember::Method(self.method_decl(false, in_extern)?))
    }

    fn mixin_member(&mut self) -> PResult<ClassMember> {
        if self.eat_k(K::Import) {
            let ty = self.type_name(TypeCtx::Plain)?;
            self.expect_p(P::Semi)?;
            return Ok(ClassMember::Import(ty));
        }
        Ok(ClassMember::Method(self.method_decl(true, false)?))
    }

    fn field_decl(&mut self) -> PResult<FieldDecl> {
        let mut is_static = false;
        let mut is_const = false;
        if self.eat_k(K::Static) {
            is_static = true;
            self.expect_k(K::Const)?;
            is_const = true;
        } else if self.eat_k(K::Const) {
            is_const = true;
        }
        let ty = self.ty(TypeCtx::Plain)?;
        let name = self.ident()?;
        let init = if self.eat_p(P::Assign) { Some(self.expression()?) } else { None };
        self.expect_p(P::Semi)?;
        Ok(FieldDecl { is_static, is_const, ty, name, init })
    }

    /// methodDecl und abstractMethodDecl, im Mixin auch requirement.
    /// In einer extern-Klasse darf jede Methode ohne Rumpf stehen; R-15.2 prüft die Semantik.
    fn method_decl(&mut self, in_mixin: bool, in_extern: bool) -> PResult<MethodDecl> {
        let nodiscard = self.eat_k(K::Nodiscard);
        let mut modifier = None;
        if !in_mixin && self.eat_k(K::Abstract) {
            modifier = Some(MethodModifier::Abstract);
        } else if self.eat_k(K::Static) {
            modifier = Some(MethodModifier::Static);
        } else if self.eat_k(K::Virtual) {
            modifier = Some(MethodModifier::Virtual);
        } else if self.eat_k(K::Override) {
            modifier = Some(MethodModifier::Override);
        }
        let ret = self.return_type()?;
        let name = self.ident()?;
        let type_params = self.type_params_opt()?;
        let params = self.params()?;
        let mut_this = self.eat_k(K::Mut);
        // eine Methode mit where hat immer einen Rumpf
        let has_where = matches!(self.kind(0), T::Ident(n) if n == "where") && modifier != Some(MethodModifier::Abstract);
        let where_clause = if has_where { Some(self.where_clause()?) } else { None };
        let without_body = modifier == Some(MethodModifier::Abstract) || (in_mixin && modifier.is_none()) || in_extern;
        let body = if !has_where && without_body && self.eat_p(P::Semi) {
            None
        } else if modifier == Some(MethodModifier::Abstract) {
            return self.fail("';'");
        } else {
            Some(self.block()?)
        };
        Ok(MethodDecl { nodiscard, modifier, ret, name, type_params, params, mut_this, body, where_clause })
    }

    fn params(&mut self) -> PResult<Vec<Param>> {
        self.expect_p(P::LParen)?;
        if self.eat_p(P::RParen) {
            return Ok(Vec::new());
        }
        let list = self.param_list()?;
        self.expect_p(P::RParen)?;
        Ok(list)
    }

    fn param_list(&mut self) -> PResult<Vec<Param>> {
        let mut list = vec![self.param()?];
        while self.eat_p(P::Comma) {
            list.push(self.param()?);
        }
        Ok(list)
    }

    fn param(&mut self) -> PResult<Param> {
        let mutable = self.eat_k(K::Mut);
        self.no_own(mutable, NO_OWN_MUT)?;
        let ty = self.ty(TypeCtx::Plain)?;
        let name = self.ident()?;
        Ok(Param { ty, mutable, name })
    }

    // ------------------------------------------------------------ Typen

    fn primitive(&self) -> Option<Primitive> {
        let T::Keyword(k) = self.kind(0) else { return None };
        Some(match k {
            K::Bool => Primitive::Bool,
            K::Char => Primitive::Char,
            K::Byte => Primitive::Byte,
            K::String => Primitive::String,
            K::I8 => Primitive::I8,
            K::I16 => Primitive::I16,
            K::I32 => Primitive::I32,
            K::I64 => Primitive::I64,
            K::Ui8 => Primitive::Ui8,
            K::Ui16 => Primitive::Ui16,
            K::Ui32 => Primitive::Ui32,
            K::Ui64 => Primitive::Ui64,
            K::F32 => Primitive::F32,
            K::F64 => Primitive::F64,
            _ => return None,
        })
    }

    fn return_type(&mut self) -> PResult<ReturnType> {
        if self.eat_k(K::Void) {
            return Ok(ReturnType::Void);
        }
        if self.eat_k(K::Ref) {
            let mutable = self.eat_k(K::Mut);
            return Ok(ReturnType::Ref { ty: self.borrow_type()?, mutable });
        }
        Ok(ReturnType::Type(self.ty(TypeCtx::Plain)?))
    }

    /// `own` steht nur, wo ein Wert besessen wird (Grammatik: `unownedType`). `here`: Dies ist
    /// eine Stelle ohne `own`; der Typ steht noch bevor.
    fn no_own(&mut self, here: bool, message: &str) -> PResult<()> {
        if here && self.is_k(K::Own) {
            return self.hole_failure(self.span(), message.into());
        }
        Ok(())
    }

    /// Wie `no_own` für einen schon gelesenen Typ
    fn unowned(&mut self, ty: &Type, message: &str) -> PResult<()> {
        if ty.ownership == Some(Ownership::Own) {
            return self.hole_failure(ty.span, message.into());
        }
        Ok(())
    }

    /// Der Typ hinter `ref`: `shared` und `weak` nur vor einem Vektor oder festen Array, dort gehören
    /// sie zu den Elementen (R-5.17); vor einem Objekt nimmt `ref` die Form von dem, was es leiht.
    fn borrow_type(&mut self) -> PResult<Type> {
        self.no_own(true, NO_OWN_REF)?;
        let span = self.span();
        let ownership = if self.eat_k(K::Shared) {
            Some(Ownership::Shared)
        } else if self.eat_k(K::Weak) {
            Some(Ownership::Weak)
        } else {
            None
        };
        let base = self.base_type(TypeCtx::Plain)?;
        let suffixes = self.type_suffixes(TypeCtx::Plain)?;
        if ownership.is_some() && !suffixes.iter().any(|s| matches!(s, TypeSuffix::Vector | TypeSuffix::Array(_))) {
            return self.fail("'['");
        }
        Ok(Type { ownership, base, suffixes, span })
    }

    fn ty(&mut self, ctx: TypeCtx) -> PResult<Type> {
        let span = self.span();
        let ownership = if self.eat_k(K::Own) {
            Some(Ownership::Own)
        } else if self.eat_k(K::Shared) {
            Some(Ownership::Shared)
        } else if self.eat_k(K::Weak) {
            Some(Ownership::Weak)
        } else {
            None
        };
        let base = self.base_type(ctx)?;
        let suffixes = self.type_suffixes(ctx)?;
        Ok(Type { ownership, base, suffixes, span })
    }

    fn base_type(&mut self, ctx: TypeCtx) -> PResult<BaseType> {
        if let Some(prim) = self.primitive() {
            self.bump();
            return Ok(BaseType::Primitive(prim));
        }
        if self.eat_p(P::LParen) {
            let mut types = vec![self.ty(TypeCtx::Plain)?];
            self.expect_p(P::Comma)?;
            types.push(self.ty(TypeCtx::Plain)?);
            while self.eat_p(P::Comma) {
                types.push(self.ty(TypeCtx::Plain)?);
            }
            self.expect_p(P::RParen)?;
            return Ok(BaseType::Tuple(types));
        }
        if self.is_ident(0) {
            return Ok(BaseType::Named(self.type_name(ctx)?));
        }
        self.fail("type")
    }

    fn type_name(&mut self, ctx: TypeCtx) -> PResult<TypeName> {
        let name = self.qualified_name()?;
        let args = if !self.is_p(P::Lt) {
            Vec::new()
        } else if ctx == TypeCtx::AfterAs {
            self.attempt(|p| p.type_args()).unwrap_or_default()
        } else {
            self.type_args()?
        };
        Ok(TypeName { name, args })
    }

    fn type_args(&mut self) -> PResult<Vec<TypeArg>> {
        self.expect_p(P::Lt)?;
        let mut args = Vec::new();
        loop {
            if self.eat_k(K::Void) {
                args.push(TypeArg::Void);
            } else {
                let mutable = self.eat_k(K::Mut);
                self.no_own(mutable, NO_OWN_MUT)?;
                let ty = self.ty(TypeCtx::Plain)?;
                args.push(TypeArg::Type { ty, mutable });
            }
            if !self.eat_p(P::Comma) {
                break;
            }
        }
        self.expect_p(P::Gt)?;
        Ok(args)
    }

    fn type_suffixes(&mut self, ctx: TypeCtx) -> PResult<Vec<TypeSuffix>> {
        let mut suffixes = Vec::new();
        loop {
            if self.is_p(P::Question) {
                // Nach `as` gehört `?` zum Bedingungsausdruck, wenn danach ein Ausdruck beginnt.
                if ctx == TypeCtx::AfterAs && self.starts_expression(1) {
                    break;
                }
                self.bump();
                suffixes.push(TypeSuffix::Nullable);
            } else if self.eat_p(P::LBracket) {
                if self.eat_p(P::RBracket) {
                    suffixes.push(TypeSuffix::Vector);
                    continue;
                }
                let size = self.array_size()?;
                self.expect_p(P::RBracket)?;
                suffixes.push(TypeSuffix::Array(size));
            } else {
                break;
            }
        }
        Ok(suffixes)
    }

    fn array_size(&mut self) -> PResult<ArraySize> {
        if let T::Int(v) = self.kind(0).clone() {
            let span = self.span();
            self.bump();
            return Ok(ArraySize::Int(v, span));
        }
        if let Some(s) = self.attempt(|p| p.static_ref()) {
            return Ok(ArraySize::Static(s));
        }
        Ok(ArraySize::Name(self.ident()?))
    }

    /// Kann an `offset` ein Ausdruck beginnen?
    fn starts_expression(&self, offset: usize) -> bool {
        match self.kind(offset) {
            T::Ident(_) | T::Int(_) | T::Float(_) | T::Str(_) | T::Char(_) | T::Interp(_) => true,
            T::Keyword(k) => matches!(
                k,
                K::This | K::Base | K::New | K::Cast | K::Copy | K::True | K::False | K::Null | K::Own
                    | K::Bool | K::Char | K::Byte | K::String | K::I8 | K::I16 | K::I32 | K::I64
                    | K::Ui8 | K::Ui16 | K::Ui32 | K::Ui64 | K::F32 | K::F64
            ),
            T::Punct(p) => matches!(
                p,
                P::LParen | P::LBracket | P::Bang | P::Tilde | P::Minus | P::PlusPlus | P::MinusMinus
            ),
            _ => false,
        }
    }

    // ------------------------------------------------------------ Anweisungen

    pub(crate) fn block(&mut self) -> PResult<Block> {
        let span = self.span();
        self.expect_p(P::LBrace)?;
        let mut stmts = Vec::new();
        while !self.is_p(P::RBrace) {
            stmts.push(self.statement()?);
        }
        let end = self.span();
        self.bump();
        Ok(Block { stmts, span, end })
    }

    fn statement(&mut self) -> PResult<Stmt> {
        let span = self.span();
        let kind = self.statement_kind()?;
        Ok(Stmt { kind, span, role: Role::Local })
    }

    /// Ein Zweig von `if` oder der Rumpf einer Schleife: eine Anweisung außer einer Deklaration
    /// (R-8.16)
    fn embedded_stmt(&mut self) -> PResult<Stmt> {
        let s = self.statement()?;
        if matches!(s.kind, StmtKind::LocalVar(_) | StmtKind::Ref { .. } | StmtKind::Tuple(_)) {
            return self.hole_failure(s.span, NO_DECLARATION.into());
        }
        Ok(s)
    }

    fn statement_kind(&mut self) -> PResult<StmtKind> {
        match self.kind(0).clone() {
            T::Punct(P::LBrace) => return Ok(StmtKind::Block(self.block()?)),
            T::Keyword(K::If) => {
                self.bump();
                let cond = self.paren_expr()?;
                let then = Box::new(self.embedded_stmt()?);
                let otherwise = if self.eat_k(K::Else) { Some(Box::new(self.embedded_stmt()?)) } else { None };
                return Ok(StmtKind::If { cond, then, otherwise });
            }
            T::Keyword(K::While) => {
                self.bump();
                let cond = self.paren_expr()?;
                let body = Box::new(self.embedded_stmt()?);
                return Ok(StmtKind::While { cond, body });
            }
            T::Keyword(K::Do) => {
                self.bump();
                let body = Box::new(self.embedded_stmt()?);
                self.expect_k(K::While)?;
                let cond = self.paren_expr()?;
                self.expect_p(P::Semi)?;
                return Ok(StmtKind::DoWhile { body, cond });
            }
            T::Keyword(K::For) => return self.for_stmt(),
            T::Keyword(K::Switch) => return self.switch_stmt(),
            T::Keyword(K::Return) => {
                self.bump();
                if self.eat_p(P::Semi) {
                    return Ok(StmtKind::Return { borrow_mut: false, lam: false, value: None });
                }
                let borrow_mut = self.eat_k(K::Mut);
                let value = Some(self.expression()?);
                self.expect_p(P::Semi)?;
                return Ok(StmtKind::Return { borrow_mut, lam: false, value });
            }
            T::Keyword(K::Break) => {
                self.bump();
                self.expect_p(P::Semi)?;
                return Ok(StmtKind::Break);
            }
            T::Keyword(K::Continue) => {
                self.bump();
                self.expect_p(P::Semi)?;
                return Ok(StmtKind::Continue);
            }
            T::Keyword(K::Throw) => {
                self.bump();
                let e = self.expression()?;
                self.expect_p(P::Semi)?;
                return Ok(StmtKind::Throw(e));
            }
            T::Keyword(K::Try) => return self.try_stmt(),
            T::Keyword(K::Discard) => {
                self.bump();
                let e = self.expression()?;
                self.expect_p(P::Semi)?;
                return Ok(StmtKind::Discard(e));
            }
            T::Keyword(K::Ref) => {
                let kind = self.ref_decl()?;
                self.expect_p(P::Semi)?;
                return Ok(kind);
            }
            _ => {}
        }
        // localVarDecl, tupleDecl und exprStatement: die erste Alternative, die die
        // ganze Anweisung liest, gewinnt.
        if let Some(decl) = self.attempt(|p| {
            let d = p.local_var_decl()?;
            p.expect_p(P::Semi)?;
            Ok(d)
        }) {
            return Ok(StmtKind::LocalVar(decl));
        }
        if self.is_p(P::LParen) {
            if let Some(decl) = self.attempt(|p| {
                let d = p.tuple_decl()?;
                p.expect_p(P::Semi)?;
                Ok(d)
            }) {
                return Ok(StmtKind::Tuple(decl));
            }
        }
        let e = self.expr_statement()?;
        self.expect_p(P::Semi)?;
        Ok(StmtKind::Expr(e))
    }

    fn paren_expr(&mut self) -> PResult<Expr> {
        self.expect_p(P::LParen)?;
        let e = self.expression()?;
        self.expect_p(P::RParen)?;
        Ok(e)
    }

    fn local_var_decl(&mut self) -> PResult<LocalVarDecl> {
        let is_const = self.eat_k(K::Const);
        let ty = if self.eat_k(K::Var) { VarType::Var } else { VarType::Type(self.ty(TypeCtx::Plain)?) };
        let name = self.ident()?;
        let init = if self.eat_p(P::Assign) { Some(self.expression()?) } else { None };
        Ok(LocalVarDecl { is_const, ty, name, init, late: false })
    }

    fn ref_decl(&mut self) -> PResult<StmtKind> {
        self.expect_k(K::Ref)?;
        let mutable = self.eat_k(K::Mut);
        let ty = self.borrow_type()?;
        let name = self.ident()?;
        self.expect_p(P::Assign)?;
        if mutable {
            self.expect_k(K::Mut)?;
        }
        let init = self.expression()?;
        Ok(StmtKind::Ref { ty: VarType::Type(ty), mutable, name, init })
    }

    fn tuple_decl(&mut self) -> PResult<TupleDecl> {
        self.expect_p(P::LParen)?;
        let mut vars = Vec::new();
        loop {
            let ty = self.ty(TypeCtx::Plain)?;
            let name = self.ident()?;
            vars.push((ty, name));
            if !self.eat_p(P::Comma) {
                break;
            }
        }
        if vars.len() < 2 {
            return self.fail("','");
        }
        self.expect_p(P::RParen)?;
        self.expect_p(P::Assign)?;
        let init = self.expression()?;
        Ok(TupleDecl { vars, init })
    }

    fn assign_op(&self) -> Option<AssignOp> {
        Some(match self.kind(0) {
            T::Punct(P::Assign) => AssignOp::Assign,
            T::Punct(P::PlusEq) => AssignOp::Add,
            T::Punct(P::MinusEq) => AssignOp::Sub,
            T::Punct(P::StarEq) => AssignOp::Mul,
            T::Punct(P::SlashEq) => AssignOp::Div,
            T::Punct(P::PercentEq) => AssignOp::Rem,
            _ => return None,
        })
    }

    /// exprStatement : unaryExpr assignOp expression | ('++'|'--') unaryExpr | postfixExpr
    fn expr_statement(&mut self) -> PResult<ExprStmt> {
        let target = self.unary()?;
        if let Some(op) = self.assign_op() {
            self.bump();
            let value = self.expression()?;
            return Ok(ExprStmt::Assign { target, op, value });
        }
        match &target.kind {
            ExprKind::Unary { op: UnaryOp::PreInc | UnaryOp::PreDec, .. } => Ok(ExprStmt::Expr(target)),
            ExprKind::Unary { .. } => self.fail("assignment"),
            _ => Ok(ExprStmt::Expr(target)),
        }
    }

    fn for_stmt(&mut self) -> PResult<StmtKind> {
        self.expect_k(K::For)?;
        self.expect_p(P::LParen)?;
        // M45: forEachStmt : FOR '(' '(' forPart (',' forPart)+ ')' ':' MUT? expression ')'
        // statement mit forPart : MUT? (type | VAR) identifier (Zerlegung der Teile eines Elements;
        // M54: mut vor einem Teil und vor der Quelle, R-8.23)
        if self.is_p(P::LParen) {
            if let Some((parts, muts)) = self.attempt(|p| {
                p.expect_p(P::LParen)?;
                let mut parts = Vec::new();
                let mut muts = Vec::new();
                loop {
                    muts.push(p.eat_k(K::Mut));
                    let ty = if p.eat_k(K::Var) { VarType::Var } else { VarType::Type(p.ty(TypeCtx::Plain)?) };
                    let name = p.ident()?;
                    parts.push((ty, name));
                    if !p.eat_p(P::Comma) {
                        break;
                    }
                }
                if parts.len() < 2 {
                    return p.fail("','");
                }
                p.expect_p(P::RParen)?;
                p.expect_p(P::Colon)?;
                Ok((parts, muts))
            }) {
                for (ty, _) in &parts {
                    if let VarType::Type(t) = ty {
                        self.unowned(t, NO_OWN_LOOP)?;
                    }
                }
                let borrow_mut = self.eat_k(K::Mut);
                let iter = self.expression()?;
                self.expect_p(P::RParen)?;
                let body = Box::new(self.embedded_stmt()?);
                return Ok(StmtKind::ForEachParts { parts, muts, borrow_mut, iter, body });
            }
        }
        // forEachStmt : FOR '(' MUT? (type | VAR) identifier ':' MUT? expression ')' statement
        if let Some((ty, mutable, name)) = self.attempt(|p| {
            let mutable = p.eat_k(K::Mut);
            let ty = if p.eat_k(K::Var) { VarType::Var } else { VarType::Type(p.ty(TypeCtx::Plain)?) };
            let name = p.ident()?;
            p.expect_p(P::Colon)?;
            Ok((ty, mutable, name))
        }) {
            if let VarType::Type(t) = &ty {
                self.unowned(t, NO_OWN_LOOP)?;
            }
            let borrow_mut = self.eat_k(K::Mut);
            let iter = self.expression()?;
            self.expect_p(P::RParen)?;
            let body = Box::new(self.embedded_stmt()?);
            return Ok(StmtKind::ForEach { ty, mutable, name, borrow_mut, iter, body });
        }
        let init = if self.is_p(P::Semi) {
            None
        } else if let Some(d) = self.attempt(|p| {
            let d = p.local_var_decl()?;
            if !p.is_p(P::Semi) {
                return p.fail("';'");
            }
            Ok(d)
        }) {
            Some(ForInit::Var(d))
        } else if let Some(d) = self.attempt(|p| {
            let d = p.tuple_decl()?;
            if !p.is_p(P::Semi) {
                return p.fail("';'");
            }
            Ok(d)
        }) {
            Some(ForInit::Tuple(d))
        } else {
            Some(ForInit::Exprs(self.expr_statement_list()?))
        };
        self.expect_p(P::Semi)?;
        let cond = if self.is_p(P::Semi) { None } else { Some(self.expression()?) };
        self.expect_p(P::Semi)?;
        let update = if self.is_p(P::RParen) { Vec::new() } else { self.expr_statement_list()? };
        self.expect_p(P::RParen)?;
        let body = Box::new(self.embedded_stmt()?);
        Ok(StmtKind::For { init, cond, update, body })
    }

    fn expr_statement_list(&mut self) -> PResult<Vec<ExprStmt>> {
        let mut list = vec![self.expr_statement()?];
        while self.eat_p(P::Comma) {
            list.push(self.expr_statement()?);
        }
        Ok(list)
    }

    fn switch_stmt(&mut self) -> PResult<StmtKind> {
        self.expect_k(K::Switch)?;
        let subject = self.paren_expr()?;
        self.expect_p(P::LBrace)?;
        let mut cases = Vec::new();
        while !self.eat_p(P::RBrace) {
            let span = self.span();
            let mut patterns = Vec::new();
            let is_default = if self.eat_k(K::Default) {
                true
            } else {
                self.expect_k(K::Case)?;
                patterns.push(self.pattern()?);
                while self.eat_p(P::Comma) {
                    patterns.push(self.pattern()?);
                }
                false
            };
            self.expect_p(P::Colon)?;
            let mut body = Vec::new();
            while !(self.is_k(K::Case) || self.is_k(K::Default) || self.is_p(P::RBrace)) {
                body.push(self.statement()?);
            }
            cases.push(CaseClause { patterns, is_default, body, span });
        }
        Ok(StmtKind::Switch { subject, cases })
    }

    /// pattern : '-'? (IntLiteral | floatLiteral) | caseLiteral | (identifier | staticRef) …
    fn pattern(&mut self) -> PResult<Pattern> {
        if matches!(self.kind(0), T::Interp(_)) {
            let span = self.span();
            return self.hole_failure(span, "An interpolated string literal cannot be a case label".into());
        }
        let negative = self.eat_p(P::Minus);
        if negative && !matches!(self.kind(0), T::Int(_) | T::Float(_)) {
            return self.fail("number");
        }
        if let Some(lit) = self.literal_at(0) {
            self.bump();
            let id = self.expr_id();
            self.literals.push(LiteralSite { id, literal: lit.clone(), context: LiteralContext::Pattern { negative } });
            return Ok(Pattern::Literal { id, negative, lit });
        }
        let name = match self.attempt(|p| p.static_ref()) {
            Some(s) => PatternName::Static(s),
            None => PatternName::Simple(self.ident()?),
        };
        let bindings = if self.eat_p(P::LParen) {
            let mut ids = vec![self.ident()?];
            while self.eat_p(P::Comma) {
                ids.push(self.ident()?);
            }
            self.expect_p(P::RParen)?;
            Some(ids)
        } else {
            None
        };
        Ok(Pattern::Name { name, bindings })
    }

    fn try_stmt(&mut self) -> PResult<StmtKind> {
        self.expect_k(K::Try)?;
        let body = self.block()?;
        let mut catches = Vec::new();
        while self.eat_k(K::Catch) {
            self.expect_p(P::LParen)?;
            let ty = self.ty(TypeCtx::Plain)?;
            let name = self.ident()?;
            self.expect_p(P::RParen)?;
            catches.push(CatchClause { ty, name, body: self.block()? });
        }
        let finally = if self.eat_k(K::Finally) {
            Some(self.block()?)
        } else if catches.is_empty() {
            return self.fail("'catch' or 'finally'");
        } else {
            None
        };
        Ok(StmtKind::Try { body, catches, finally })
    }

    // ------------------------------------------------------------ Ausdrücke

    /// expression : lambda | conditionalExpr
    pub(crate) fn expression(&mut self) -> PResult<Expr> {
        if self.is_k(K::Own) || self.is_p(P::LParen) {
            let span = self.span();
            if let Some((own, params, pro)) = self.attempt(|p| p.lambda_head()) {
                let mut body = if self.is_p(P::LBrace) {
                    LambdaBody::Block(self.block()?)
                } else {
                    LambdaBody::Expr(Box::new(self.expression()?))
                };
                if !pro.is_empty() {
                    // M50 (R-10.19): zerlegende Parameter; die Bindungen stehen vor dem Rumpf
                    let end = self.span();
                    body = LambdaBody::Block(parts_body(pro, body, span, end));
                }
                return Ok(Expr { kind: ExprKind::Lambda { own, params, body }, span, id: self.expr_id() });
            }
        }
        self.conditional()
    }

    /// OWN? '(' paramList? ')' '=>'
    fn lambda_head(&mut self) -> PResult<(bool, Vec<Param>, Vec<Stmt>)> {
        let own = self.eat_k(K::Own);
        let mut pro = Vec::new();
        let params = self.lambda_params(&mut pro)?;
        self.expect_p(P::Arrow)?;
        Ok((own, params, pro))
    }

    /// M50 (R-10.19): Parameterliste eines Lambdas; ein Parameter darf ein Tupel zerlegen
    /// (OWN? '(' type identifier (',' type identifier)+ ')'). Er wird ein Parameter
    /// `$lp_Zeile_Spalte` vom Tupeltyp, und `pro` erhält die Bindungen: ohne Markierung lesende
    /// Borrows bzw. Kopien über `$lp.$i` wie die Zerlegung in `for` (M49), mit `own` eine
    /// Zerlegung. Mit `mut` heißt der Parameter `$lpm_…`, den die Prüfung als Fehler meldet.
    fn lambda_params(&mut self, pro: &mut Vec<Stmt>) -> PResult<Vec<Param>> {
        self.expect_p(P::LParen)?;
        let mut list = Vec::new();
        if self.eat_p(P::RParen) {
            return Ok(list);
        }
        loop {
            let marked = self.is_k(K::Own) || self.is_k(K::Mut);
            let mut parts = None;
            if self.is_p_at(usize::from(marked), P::LParen) {
                parts = self.attempt(|q| q.parts_param());
            }
            match parts {
                Some((p, stmts)) => {
                    list.push(p);
                    pro.extend(stmts);
                }
                None => list.push(self.param()?),
            }
            if !self.eat_p(P::Comma) {
                break;
            }
        }
        self.expect_p(P::RParen)?;
        Ok(list)
    }

    fn parts_param(&mut self) -> PResult<(Param, Vec<Stmt>)> {
        let span = self.span();
        let own = self.eat_k(K::Own);
        let mutable = !own && self.eat_k(K::Mut);
        self.expect_p(P::LParen)?;
        let mut vars = Vec::new();
        loop {
            let ty = self.ty(TypeCtx::Plain)?;
            let name = self.ident()?;
            vars.push((ty, name));
            if !self.eat_p(P::Comma) {
                break;
            }
        }
        if vars.len() < 2 {
            return self.fail("','");
        }
        self.expect_p(P::RParen)?;
        for (ty, _) in &vars {
            self.unowned(ty, if own { NO_OWN_OWNED_PART } else { NO_OWN_PART })?;
        }
        let pn = format!("{}_{}_{}", if mutable { "$lpm" } else { "$lp" }, span.line, span.col);
        let tuple = Type {
            ownership: if own { Some(Ownership::Own) } else { None },
            base: BaseType::Tuple(vars.iter().map(|(t, _)| t.clone()).collect()),
            suffixes: Vec::new(),
            span,
        };
        // mut steht nur im Namen: die Prüfung meldet R-10.19 statt eines unpassenden Typs
        let param = Param { ty: tuple, mutable: false, name: Ident { name: pn.clone(), span } };
        let mut stmts = Vec::new();
        if own {
            let init = Expr { kind: ExprKind::Name(Ident { name: pn, span }), span, id: self.expr_id() };
            stmts.push(Stmt { kind: StmtKind::Tuple(TupleDecl { vars, init }), span, role: Role::Local });
            return Ok((param, stmts));
        }
        for (i, (ty, name)) in vars.into_iter().enumerate() {
            let prim = ty.ownership.is_none() && ty.suffixes.is_empty() && matches!(ty.base, BaseType::Primitive(_));
            let at = name.span;
            let obj = Expr { kind: ExprKind::Name(Ident { name: pn.clone(), span: at }), span: at, id: self.expr_id() };
            let member = ExprKind::Member { object: Box::new(obj), name: Ident { name: format!("${i}"), span: at }, safe: false, cont: false };
            let mem = Expr { kind: member, span: at, id: self.expr_id() };
            let tspan = ty.span;
            if prim {
                let d = LocalVarDecl { is_const: true, ty: VarType::Type(ty), name, init: Some(mem), late: false };
                stmts.push(Stmt { kind: StmtKind::LocalVar(d), span: tspan, role: Role::Param });
            } else {
                stmts.push(Stmt { kind: StmtKind::Ref { ty: VarType::Type(ty), mutable: false, name, init: mem }, span: tspan, role: Role::Param });
            }
        }
        Ok((param, stmts))
    }

    fn conditional(&mut self) -> PResult<Expr> {
        let cond = self.coalesce()?;
        if self.is_p(P::Question) {
            let span = cond.span;
            self.bump();
            let then = self.expression()?;
            self.expect_p(P::Colon)?;
            let otherwise = self.expression()?;
            return Ok(Expr {
                kind: ExprKind::Conditional { cond: Box::new(cond), then: Box::new(then), otherwise: Box::new(otherwise) },
                span,
                id: self.expr_id(),
            });
        }
        Ok(cond)
    }

    fn coalesce(&mut self) -> PResult<Expr> {
        let left = self.binary(0)?;
        if self.eat_p(P::QuestionQuestion) {
            let right = self.coalesce()?;
            let span = left.span;
            return Ok(Expr { kind: ExprKind::Coalesce { left: Box::new(left), right: Box::new(right) }, span, id: self.expr_id() });
        }
        Ok(left)
    }

    /// Nächster zweistelliger Operator: (Operator, Anzahl Tokens, Vorrang × 2).
    /// `as` hat Stufe 10a, also 21.
    fn binary_op(&self) -> Option<(Option<BinaryOp>, usize, u8)> {
        let op = match self.kind(0) {
            T::Keyword(K::As) => return Some((None, 1, 21)),
            T::Punct(P::Lt) if self.is_p_at(1, P::Lt) => return Some((Some(BinaryOp::Shl), 2, 22)),
            T::Punct(P::Gt) if self.is_p_at(1, P::Gt) => return Some((Some(BinaryOp::Shr), 2, 22)),
            T::Punct(P::Star) => BinaryOp::Mul,
            T::Punct(P::Slash) => BinaryOp::Div,
            T::Punct(P::Percent) => BinaryOp::Rem,
            T::Punct(P::Plus) => BinaryOp::Add,
            T::Punct(P::Minus) => BinaryOp::Sub,
            T::Punct(P::Lt) => BinaryOp::Lt,
            T::Punct(P::Gt) => BinaryOp::Gt,
            T::Punct(P::LtEq) => BinaryOp::Le,
            T::Punct(P::GtEq) => BinaryOp::Ge,
            T::Punct(P::EqEq) => BinaryOp::Eq,
            T::Punct(P::NotEq) => BinaryOp::Ne,
            T::Punct(P::Amp) => BinaryOp::BitAnd,
            T::Punct(P::Caret) => BinaryOp::BitXor,
            T::Punct(P::Pipe) => BinaryOp::BitOr,
            T::Punct(P::AndAnd) => BinaryOp::And,
            T::Punct(P::OrOr) => BinaryOp::Or,
            _ => return None,
        };
        Some((Some(op), 1, op.precedence() * 2))
    }

    fn binary(&mut self, min_prec: u8) -> PResult<Expr> {
        let mut left = self.unary()?;
        while let Some((op, width, prec)) = self.binary_op() {
            if prec < min_prec {
                break;
            }
            let span = left.span;
            for _ in 0..width {
                self.bump();
            }
            left = match op {
                None => {
                    self.no_own(true, NO_OWN_AS)?;
                    let ty = self.ty(TypeCtx::AfterAs)?;
                    Expr { kind: ExprKind::As { expr: Box::new(left), ty }, span, id: self.expr_id() }
                }
                Some(op) => {
                    let right = self.binary(prec + 1)?;
                    Expr { kind: ExprKind::Binary { op, left: Box::new(left), right: Box::new(right) }, span, id: self.expr_id() }
                }
            };
        }
        Ok(left)
    }

    fn unary(&mut self) -> PResult<Expr> {
        let span = self.span();
        let op = match self.kind(0) {
            T::Punct(P::Bang) => UnaryOp::Not,
            T::Punct(P::Tilde) => UnaryOp::BitNot,
            T::Punct(P::Minus) => UnaryOp::Neg,
            T::Punct(P::PlusPlus) => UnaryOp::PreInc,
            T::Punct(P::MinusMinus) => UnaryOp::PreDec,
            _ => return self.postfix(),
        };
        self.bump();
        let expr = Box::new(self.unary()?);
        let id = self.expr_id();
        if let (UnaryOp::Neg, ExprKind::Literal(lit @ (Literal::Int(_) | Literal::Float(_)))) = (op, &expr.kind) {
            self.literals.push(LiteralSite { id, literal: lit.clone(), context: LiteralContext::NegatedNumber });
        }
        Ok(Expr { kind: ExprKind::Unary { op, expr }, span, id })
    }

    fn postfix(&mut self) -> PResult<Expr> {
        let mut e = self.primary()?;
        // nach ?. gehören weitere Zugriffe, Indizes, Bereiche und Aufrufe zur selben Kette (R-6.16)
        let mut chain = false;
        loop {
            let span = e.span;
            if self.is_p(P::Dot) || self.is_p(P::QuestionDot) {
                let safe = self.is_p(P::QuestionDot);
                self.bump();
                let name = if let T::Int(n) = self.kind(0) {
                    // M50 (R-4.49): Elementzugriff t.0 als Member $0 wie die Umschreibung (M49)
                    let id = Ident { name: format!("${n}"), span: self.span() };
                    self.bump();
                    id
                } else {
                    self.ident()?
                };
                let cont = chain && !safe;
                chain = chain || safe;
                e = Expr { kind: ExprKind::Member { object: Box::new(e), name, safe: safe || cont, cont }, span, id: self.expr_id() };
            } else if self.is_p(P::LParen) {
                let args = self.args()?;
                e = Expr { kind: ExprKind::Call { callee: Box::new(e), args, fmt: None }, span, id: self.expr_id() };
            } else if self.eat_p(P::LBracket) {
                let from = if self.is_p(P::DotDot) { None } else { Some(Box::new(self.expression()?)) };
                if self.eat_p(P::DotDot) {
                    let to = if self.is_p(P::RBracket) { None } else { Some(Box::new(self.expression()?)) };
                    self.expect_p(P::RBracket)?;
                    e = Expr { kind: ExprKind::Slice { object: Box::new(e), from, to, cont: chain }, span, id: self.expr_id() };
                } else {
                    self.expect_p(P::RBracket)?;
                    let index = from.expect("an index without a range has an expression");
                    e = Expr { kind: ExprKind::Index { object: Box::new(e), index, cont: chain }, span, id: self.expr_id() };
                }
            } else if self.eat_p(P::PlusPlus) {
                chain = false;
                e = Expr { kind: ExprKind::PostInc(Box::new(e)), span, id: self.expr_id() };
            } else if self.eat_p(P::MinusMinus) {
                chain = false;
                e = Expr { kind: ExprKind::PostDec(Box::new(e)), span, id: self.expr_id() };
            } else {
                return Ok(e);
            }
        }
    }

    fn args(&mut self) -> PResult<Vec<Arg>> {
        self.expect_p(P::LParen)?;
        let mut args = Vec::new();
        if self.eat_p(P::RParen) {
            return Ok(args);
        }
        loop {
            let borrow_mut = self.eat_k(K::Mut);
            let expr = self.expression()?;
            args.push(Arg { borrow_mut, expr });
            if !self.eat_p(P::Comma) {
                break;
            }
        }
        self.expect_p(P::RParen)?;
        Ok(args)
    }

    fn literal_at(&self, offset: usize) -> Option<Literal> {
        Some(match self.kind(offset) {
            T::Int(v) => Literal::Int(v.clone()),
            T::Float(v) => Literal::Float(v.clone()),
            T::Str(v) => Literal::Str(v.clone()),
            T::Char(v) => Literal::Char(v.clone()),
            T::Keyword(K::True) => Literal::Bool(true),
            T::Keyword(K::False) => Literal::Bool(false),
            T::Keyword(K::Null) => Literal::Null,
            _ => return None,
        })
    }

    /// staticRef : (qualifiedName typeArgs? | primitiveType) '::' identifier
    /// Ein Name allein ist auch ein Ausdruck: Fehlt dahinter `::`, scheitert der Versuch, ohne
    /// dass es als Fehler zählt (sonst hieße jedes fehlende `;` nach einem Namen "Expected
    /// '::'"). Nach einem einfachen Typ und bei `List<T>.create()` ist `::` gemeint.
    fn static_ref(&mut self) -> PResult<StaticRef> {
        let span = self.span();
        let owner = if let Some(prim) = self.primitive() {
            self.bump();
            StaticOwner::Primitive(prim)
        } else {
            let name = self.qualified_name()?;
            let args = if self.is_p(P::Lt) { self.attempt(|p| p.type_args()).unwrap_or_default() } else { Vec::new() };
            if !self.is_p(P::ColonColon) && (args.is_empty() || !self.is_p(P::Dot)) {
                return Err(Fail);
            }
            StaticOwner::Named(TypeName { name, args })
        };
        self.expect_p(P::ColonColon)?;
        let member = self.ident()?;
        Ok(StaticRef { owner, member, span })
    }

    // ------------------------------------------------------------ Interpolation (M44)

    /// Ein Fehler in einem Platzhalter gilt als Fehler am Token des Literals (an `pos`), mit
    /// eigener Stelle und Meldung; wie bei [`Parser::fail`] gewinnt der am weitesten hinten.
    fn hole_failure<V>(&mut self, span: Span, message: String) -> PResult<V> {
        match &self.furthest {
            Some((p, _)) if *p > self.pos => {}
            _ => {
                self.furthest = Some((self.pos, String::new()));
                self.sub = Some((self.pos, SyntaxError { span, message }));
            }
        }
        Err(Fail)
    }

    fn lit(&mut self, lit: Literal, span: Span) -> Expr {
        let id = self.expr_id();
        self.literals.push(LiteralSite { id, literal: lit.clone(), context: LiteralContext::Expression });
        Expr { kind: ExprKind::Literal(lit), span, id }
    }

    /// Schreibt das Interpolationsliteral am aktuellen Token um (R-8.29): Textteile und
    /// Platzhalter werden mit `+` verkettet, jeder Platzhalter wird zu `e.toString()` bzw. zu den
    /// Aufrufen aus `cres.fmt.Fmt`, die seine Formatangabe verlangt. Der Aufruf, der den Wert in
    /// Text wandelt, trägt `fmt` (für die Prüfung, R-8.29 und R-13.115), die Aufrufe darum
    /// `$pad`; keiner davon ist ein Aufruf im Sinn von R-8.12 und R-8.14.
    fn interpolation(&mut self, text: &str, at: Span) -> PResult<Expr> {
        let cs: Vec<char> = text.chars().collect();
        let (l, c0) = (at.line, at.col);
        let mut acc: Option<Expr> = None;
        let mut holes = false;
        let mut all = String::new();
        let mut i = 0;
        let n = cs.len();
        loop {
            let start = i;
            let mut part = String::new();
            while i < n {
                let ch = cs[i];
                if ch == '\\' {
                    // die ganze Escape-Folge (der Lexer hat sie geprüft), auch \u{…}
                    let len = crate::lexer::escape_len(&cs, i).expect("the lexer checked the escape");
                    part.extend(&cs[i..i + len]);
                    i += len;
                } else if (ch == '{' || ch == '}') && i + 1 < n && cs[i + 1] == ch {
                    part.push(ch);
                    i += 2;
                } else if ch == '{' {
                    break;
                } else {
                    part.push(ch);
                    i += 1;
                }
            }
            if i > start {
                all.push_str(&part);
                let s = self.lit(Literal::Str(part), Span { line: l, col: c0 + 2 + start as u64 });
                acc = Some(self.concat_part(acc, s, at));
            }
            if i >= n {
                break;
            }
            let end = crate::lexer::hole_end(&cs, i + 1).unwrap_or_else(|(why, _)| unreachable!("the lexer checked the placeholder: {why}"));
            holes = true;
            let hole: String = cs[i + 1..end - 1].iter().collect();
            let h = self.placeholder(&hole, l, c0 + 3 + i as u64)?;
            acc = Some(self.concat_part(acc, h, at));
            i = end;
        }
        if !holes {
            return Ok(self.lit(Literal::Str(all), at));
        }
        Ok(match acc {
            Some(e) => e,
            None => self.lit(Literal::Str(String::new()), at),
        })
    }

    fn concat_part(&mut self, acc: Option<Expr>, part: Expr, at: Span) -> Expr {
        match acc {
            None => part,
            Some(a) => Expr { kind: ExprKind::Binary { op: BinaryOp::Add, left: Box::new(a), right: Box::new(part) }, span: at, id: self.expr_id() },
        }
    }

    /// Ein Platzhalter: Ausdruck und Formatangabe; `hc` ist die Spalte seines ersten Zeichens
    fn placeholder(&mut self, hole: &str, l: u32, hc: u64) -> PResult<Expr> {
        let len = hole.chars().count() as u64;
        let mut ht = crate::lexer::lex(hole);
        for t in &mut ht {
            t.span = Span { line: l, col: t.span.col + hc };
        }
        if let Some(last) = ht.last_mut() {
            if last.kind == T::Eof {
                // statt des Endes der Eingabe die schließende Klammer, dann das Ende
                last.kind = T::Punct(P::RBrace);
                ht.push(Token { kind: T::Eof, span: Span { line: l, col: hc + len + 1 } });
            }
        }
        // Formatangabe: das erste einzelne `:` außerhalb von Klammern; ein `?` davor gehört zu
        // einem Bedingungsausdruck, der in Klammern stehen muss
        let mut colon = None;
        let mut question = None;
        let mut depth = 0i64;
        for (k, t) in ht.iter().enumerate() {
            match &t.kind {
                T::Error(_) => break,
                T::Punct(P::RBrace) if depth == 0 => break,
                T::Punct(P::LParen | P::LBracket | P::LBrace) => depth += 1,
                T::Punct(P::RParen | P::RBracket | P::RBrace) => depth -= 1,
                T::Punct(P::Question) if depth == 0 && question.is_none() => question = Some(k),
                T::Punct(P::Colon) if depth == 0 => {
                    colon = Some(k);
                    break;
                }
                _ => {}
            }
        }
        if let (Some(_), Some(q)) = (colon, question) {
            let span = ht[q].span;
            return self.hole_failure(span, "A conditional expression in a placeholder must be in parentheses".into());
        }
        let mut spec = String::new();
        let mut spec_col = 0;
        if let Some(k) = colon {
            spec_col = ht[k].span.col + 1;
            spec = hole.chars().skip((spec_col - hc) as usize).collect();
            ht.truncate(k + 1);
            ht.push(Token { kind: T::Eof, span: Span { line: l, col: hc + len + 1 } });
        }
        let e = self.hole_expression(ht)?;
        Ok(self.placeholder_value(e, colon.is_some(), &spec, l, spec_col))
    }

    /// Liest den Ausdruck eines Platzhalters aus seinen Tokens (das vorletzte ist `}` bzw. `:`)
    fn hole_expression(&mut self, ht: Vec<Token>) -> PResult<Expr> {
        let main_toks = std::mem::replace(&mut self.toks, ht);
        let main_pos = std::mem::replace(&mut self.pos, 0);
        let main_far = self.furthest.take();
        let main_sub = self.sub.take();
        let r = self.hole_expression_inner();
        let err = self.error();
        self.toks = main_toks;
        self.pos = main_pos;
        self.furthest = main_far;
        self.sub = main_sub;
        match r {
            Ok(e) => Ok(e),
            Err(Fail) => self.hole_failure(err.span, err.message),
        }
    }

    fn hole_expression_inner(&mut self) -> PResult<Expr> {
        let e = self.expression()?;
        if self.pos != self.toks.len() - 2 {
            return self.fail("'}'");
        }
        Ok(e)
    }

    /// Wandelt den Wert eines Platzhalters nach seiner Formatangabe in Text
    fn placeholder_value(&mut self, e: Expr, has_spec: bool, spec: &str, l: u32, sc: u64) -> Expr {
        let espan = e.span;
        if !has_spec {
            return self.member_call(e, "toString", None, Some("$fmt".into()), espan);
        }
        let fs = FormatSpec::parse(spec);
        let mark = format!("$fmt:{spec}");
        let at = Span { line: l, col: sc };
        if !fs.valid {
            return self.member_call(e, "toString", None, Some(mark), at);
        }
        let mut v = if fs.dot {
            let d = self.lit(Literal::Int(FormatSpec::number(&fs.digits)), Span { line: l, col: sc + fs.digits_at as u64 });
            self.fmt_call("fixed", e, Some(d), Some(mark), at)
        } else if fs.hex {
            let b = self.lit(Literal::Int("16".into()), Span { line: l, col: sc + fs.hex_at as u64 });
            self.member_call(e, "toString", Some(b), Some(mark), at)
        } else {
            self.member_call(e, "toString", None, Some(mark), at)
        };
        if fs.plus {
            v = self.fmt_call("forceSign", v, None, Some("$pad".into()), at);
        }
        if !fs.width.is_empty() {
            let w = self.lit(Literal::Int(fs.width), Span { line: l, col: sc + fs.width_at as u64 });
            let f = if fs.zero { "padZero" } else if fs.left { "padRight" } else { "padLeft" };
            v = self.fmt_call(f, v, Some(w), Some("$pad".into()), at);
        }
        v
    }

    fn args_of(a: Option<Expr>, b: Option<Expr>) -> Vec<Arg> {
        a.into_iter().chain(b).map(|expr| Arg { borrow_mut: false, expr }).collect()
    }

    /// `object.name(arg)` als Aufruf an `at`
    fn member_call(&mut self, object: Expr, name: &str, arg: Option<Expr>, fmt: Option<String>, at: Span) -> Expr {
        let m = Expr {
            kind: ExprKind::Member { object: Box::new(object), name: Ident { name: name.into(), span: at }, safe: false, cont: false },
            span: at,
            id: self.expr_id(),
        };
        Expr { kind: ExprKind::Call { callee: Box::new(m), args: Self::args_of(arg, None), fmt }, span: at, id: self.expr_id() }
    }

    /// `cres.fmt.Fmt::name(a, b)` als Aufruf an `at`; die erzeugten Namen haben keine Stelle im
    /// Quelltext (0:0), damit Hervorhebung und Hover sie nicht über die Formatangabe legen
    fn fmt_call(&mut self, name: &str, a: Expr, b: Option<Expr>, fmt: Option<String>, at: Span) -> Expr {
        let none = Span { line: 0, col: 0 };
        let parts = ["cres", "fmt", "Fmt"].iter().map(|p| Ident { name: (*p).into(), span: none }).collect();
        let sr = StaticRef {
            owner: StaticOwner::Named(TypeName { name: QualifiedName { parts }, args: Vec::new() }),
            member: Ident { name: name.into(), span: none },
            span: at,
        };
        let st = Expr { kind: ExprKind::Static(sr), span: at, id: self.expr_id() };
        Expr { kind: ExprKind::Call { callee: Box::new(st), args: Self::args_of(Some(a), b), fmt }, span: at, id: self.expr_id() }
    }

    fn primary(&mut self) -> PResult<Expr> {
        let span = self.span();
        if let T::Interp(text) = self.kind(0) {
            let text = text.clone();
            let e = self.interpolation(&text, span)?;
            self.bump();
            return Ok(e);
        }
        if let Some(lit) = self.literal_at(0) {
            self.bump();
            let id = self.expr_id();
            self.literals.push(LiteralSite { id, literal: lit.clone(), context: LiteralContext::Expression });
            return Ok(Expr { kind: ExprKind::Literal(lit), span, id });
        }
        let kind = match self.kind(0).clone() {
            T::Keyword(K::This) => {
                self.bump();
                ExprKind::This
            }
            T::Keyword(K::Base) => {
                self.bump();
                ExprKind::Base
            }
            T::Punct(P::LParen) => {
                self.bump();
                let first = self.expression()?;
                if self.eat_p(P::Comma) {
                    let mut items = vec![first, self.expression()?];
                    while self.eat_p(P::Comma) {
                        items.push(self.expression()?);
                    }
                    self.expect_p(P::RParen)?;
                    ExprKind::Tuple(items)
                } else {
                    self.expect_p(P::RParen)?;
                    ExprKind::Paren(Box::new(first))
                }
            }
            T::Punct(P::LBracket) => {
                self.bump();
                let mut items = Vec::new();
                if !self.eat_p(P::RBracket) {
                    items.push(self.expression()?);
                    while self.eat_p(P::Comma) {
                        items.push(self.expression()?);
                    }
                    self.expect_p(P::RBracket)?;
                }
                ExprKind::Array(items)
            }
            T::Keyword(K::New) => {
                self.bump();
                let ty = self.type_name(TypeCtx::Plain)?;
                let args = self.args()?;
                ExprKind::New { ty, args }
            }
            T::Keyword(K::Cast) => {
                self.bump();
                self.expect_p(P::Lt)?;
                self.no_own(true, NO_OWN_CAST)?;
                let ty = self.ty(TypeCtx::Plain)?;
                self.expect_p(P::Gt)?;
                let expr = Box::new(self.paren_expr()?);
                ExprKind::Cast { ty, expr }
            }
            T::Keyword(K::Copy) => {
                self.bump();
                ExprKind::Copy(Box::new(self.paren_expr()?))
            }
            T::Ident(_) => match self.attempt(|p| p.static_ref()) {
                Some(s) => ExprKind::Static(s),
                None => ExprKind::Name(self.ident()?),
            },
            // ein einfacher Typ beginnt nur mit '::' einen Ausdruck; i32.parse(s) meint '::'
            _ if self.primitive().is_some() && (self.is_p_at(1, P::ColonColon) || self.is_p_at(1, P::Dot)) => {
                ExprKind::Static(self.static_ref()?)
            }
            _ => return self.fail("expression"),
        };
        Ok(Expr { kind, span, id: self.expr_id() })
    }
}
