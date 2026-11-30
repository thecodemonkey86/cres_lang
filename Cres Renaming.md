# Renaming R++ to Cres

[Deutsch](Cres%20Renaming.de.md)

Status: 28.11.2026, Draft 0.3. This plan describes how the language R++ gets the name **Cres**. The renaming is decided as milestone M16 (Implementation Plan, Sections 5 and 6); the decision is recorded in Design Decisions, Section 28. The open questions were decided on 28.11.2026 (Section 7).

**Carried out on 28.11.2026, in a single pass instead of three stages.** The Rust reference `cresc` does not depend on the seed: it runs the renamed compiler `crescc` from source and so generates the new seed `crescc.c`, as the `bootstrap.yml` workflow does. Stages 1 and 3 were therefore unnecessary. The renaming consists of two commits: the first only renames files (contents byte for byte unchanged), the second changes the contents, the runtime and the seed together. The second commit builds and bootstraps without Rust. Old names below describe the state before the renaming.

## 1. Why

- "R++" is taken several times over: the rule-based C++ extension from Bell Labs and a commercial front end for the statistics language R.
- The name suggests, wrongly, an extension of R.
- "++" makes searches, package names and URLs awkward. Almost everything is already called "rpp" today.
- The extension `.rpp` belongs to project files of the music software REAPER.

**Cres** stands for *Corrosion-Resistant Steel*. It is a nod to Rust: ownership and borrowing exist here too, only without lifetime annotations. The C stands for the C-family syntax. A web search on 28.11.2026 found no language called Cres and no file extension `.cres`. The closest are small hobby languages called "Ceres".

## 2. Naming scheme

Decided on 28.11.2026 (Section 7).

| Before | After | Extent today |
|---|---|---|
| Language "R++" | "Cres", pronounced "kress" | 641 lines in 97 files |
| Extension `.rpp` | `.cres` | 798 files |
| Manifest `rpp.yaml`, lock file `rpp.lock` | `cres.yaml`, `cres.lock` | 90 manifests, 6 lock files |
| Standard library `rpp.*` (`rppc/std/rpp/`) | `cres.*` (`…/std/cres/`) | 1961 lines in 309 files |
| Reference implementation `rppc` (Rust) | `cresc` | 547 lines in 81 files |
| Self-hosting compiler `rppcc` | `crescc` | 334 lines in 37 files |
| Directories `rppc/`, `rpp-compiler/`, `rpp-grammar/` | `cresc/`, `cres-compiler/`, `cres-grammar/` | |
| Crates `rpp-syntax`, `rpp-sema`, `rpp-interp` | `cres-syntax`, `cres-sema`, `cres-interp` | |
| Grammar `RPP.g4` | `Cres.g4`; regenerate `gen/` | |
| Environment variables `RPP_HOME`, `RPP_CC`, `RPP_REGISTRY`, `RPP_LIB`, `RPP_PROFILE`, `RPP_MAINTHREAD`, macros `RPP_NATCHECK`, `RPP_NOFREE`, `RPP_SSE` etc. | `CRES_…` | 103 lines in 20 files |
| C runtime `rpp_rt.c/.h`, `rpp_unicode*.h`, symbols `rpp_*` | `cres_rt.c/.h`, `cres_unicode*.h`, `cres_*` | |
| C test library `rpptest.c` | `crestest.c` | |
| FR++ (`fr-model/frpp`, `to_rpp.py`) | FCres (`fr-model/fcres`, `to_cres.py`) | 39 lines in 11 files |
| Documents `R++ *.md`, `R++ *.de.md` | `Cres *.md`, `Cres *.de.md`; adjust links containing `R%2B%2B` | 34 files |
| GitHub repository `rpp_lang` | `cres_lang` | GitHub redirects old addresses |

**Unchanged:**

- The identifiers of rules and proposals (`R-5.10`, `V-13.60`). "R" stands for rule. Changing them would break every reference in commits, tests and diagnostics.
- The Git history and earlier commit messages.
- The note "formerly R++" in the README and the design decisions, so that old references can still be found.

## 3. The bootstrap problem

The checked-in seed `rpp-compiler/bootstrap/rppcc.c` is a translated compiler of the old state. It has the old names built in:

- It only reads `*.rpp` and `rpp.yaml` (`Project.rpp`, `main.rpp`, `Registry.rpp`).
- It calls the standard library `rpp` and reserves that name (R-11.17, `Project.rpp:394`).
- The generated C code calls the runtime through the names `rpp_*`, and `rppcc.c` is compiled against `runtime/`.

Renaming everything in one step would leave the old seed unable to read the new sources, and the bootstrap without Rust would be broken. The renaming therefore runs in three stages, and after each stage there is a valid seed.

## 4. Procedure

### Stage 1: Transition, both names allowed

1. `rppc` and `rppcc` additionally accept `.cres`, `cres.yaml` and `cres.lock`. Having both `rpp.yaml` and `cres.yaml` in one directory is an error.
2. The name of the standard library is defined in one place (Rust: `project.rs`, R++: `Project.rpp`). `cres` and `cres.*` are reserved in addition. The library itself is still called `rpp` in this stage.
3. Regenerate the seed. The fixed point must hold, all tests and comparisons must pass unchanged.
4. Commit: "Renaming stage 1: Cres names also allowed".

### Stage 2: Renaming

Every file is renamed with `git mv`. So that history follows the files, renames and content changes go into separate commits (Git only detects a rename when the content is similar enough).

1. **Commit 2a, renames only:** directories, `*.rpp` → `*.cres`, `rpp.yaml` → `cres.yaml`, `rpp.lock` → `cres.lock`, documents, `RPP.g4`, runtime files, the FR++ module. This state does not build. That is fine as long as 2b follows immediately and both are pushed together.
2. **Commit 2b, contents:**
   - `package rpp.…` and `using rpp.…` → `cres.…` in the standard library, the compiler and the tests. Switch the name of the standard library to `cres`.
   - Expected output and diagnostics in the conformance tests that contain a package name or "R++".
   - `Cargo.toml` and `Cargo.lock` (crate names, binary name), the compiler's `cres.yaml`, scripts (`check.py`, `compare.py`, `compare_c.py`, `run_tests.py`, `bootstrap.cmd`, `bootstrap.sh`, `enter-msvc.ps1`), workflows `ci.yml` and `bootstrap.yml`, `.gitattributes` (path of the seed).
   - Environment variables and macros `RPP_*` → `CRES_*`.
   - Grammar: name in `Cres.g4`, regenerate `gen/`; `run_tests.py` reads `Cres *.md` from now on.
   - Documents: text, titles and links. Add a section on the name to the README, with pronunciation and origin.
   - Regenerate the lock files. The checksums change because file names and contents of the test libraries change.
3. **Runtime and seed in one commit (2c):** First build the compiler from stage 1 as a finished program and set it aside. Then switch `CGen` to `cres_*` and rename the runtime. Use the compiler set aside to translate the new sources to C and build them against the new runtime. From that compiler, generate the new seed `cres-compiler/bootstrap/crescc.c`. The fixed point must hold.
4. Full check as for every milestone (Section 5).

### Stage 3: Cleanup

1. Remove the transition rules from stage 1. `.rpp` and `rpp.yaml` are no longer read, and `rpp` is no longer a reserved name. There are no outside users, so no transition period with a warning is needed.
2. Regenerate the seed, check the fixed point.
3. `git grep -niE 'r\+\+|rpp'` may only find the intended places: the note "formerly R++", the history in the implementation plan and words in which "rpp" occurs by chance.
4. Rename the GitHub repository (only by you) and update the address in the README.
5. Switch the working notes outside the repository to the new paths.

## 5. Done when

- All conformance tests pass with `cresc test` and `crescc test` in both modes, on Windows (MSVC) and Linux (gcc).
- `compare.py` and `compare_c.py` show no difference. The number of comparisons is the same as before the renaming (M15: 473 conformance tests, 504 comparisons in the C check).
- The fixed point and `--check-seed` hold on Windows and Linux, also in the `bootstrap.yml` workflow.
- Grammar, syntax and coverage tests without failures, with the same coverage (349 of 362 rules).
- `diagnose` of `crescc` stays faster than `cresc` (criterion of M7).
- The CI run on Ubuntu and Windows is green.
- The search from stage 3 finds no forgotten places.

## 6. Risks

- **Accidental matches when replacing:** "rpp" also occurs inside other words, and "R++" appears in string literals of tests. Replace with word boundaries and pattern by pattern, not wholesale. The tests check the result.
- **Line endings:** Almost all files use CRLF, and the seed is checked in byte for byte (`-text`). The replacement scripts must not convert line endings.
- **Checksums in the lock files:** Forgetting them leads to errors under R-11.29. That is why "regenerate lock files" is an explicit part of stage 2b.
- **Size of the diff:** Splitting into 2a (renames only) and 2b/2c (contents) keeps the content changes manageable.

## 7. Decisions (28.11.2026)

1. **Spelling:** "Cres" for the language, lowercase for tools, files and packages (`cresc`, `.cres`, `cres.io`). Pronounced "kress".
2. **Tool names:** `cresc` for the Rust reference and `crescc` for the self-hosting compiler. This carries over the existing scheme directly, so documents, scripts and habits stay the same. The risk of mixing them up is the same as with `rppc` and `rppcc`.
3. **FR++** will be called **FCres** (Featherweight Cres), the Python module `fr-model/fcres`.
4. **Rule identifiers** `R-…` and `V-…` stay. "R" stands for rule.
5. **Repository:** `cres-lang`, following the usual pattern as in `rust-lang`. It was then renamed to `cres_lang`, with an underscore like the former `rpp_lang`; that name stays.
6. **Old names** are removed completely in stage 3, without a transition period.
7. **Timing:** directly as M16, before further features.
