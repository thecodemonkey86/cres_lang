# Working on Cres

Cres is a programming language with two independent checkers (`cresc` in Rust, `crescc`/`cresi` in Cres itself), three runtimes (`cresc run`, `cresi`, native code from `crescc`) and a specification that decides when they disagree. The [README](README.md) explains the language, the [README of the compiler](cres-compiler/README.md) the sources and tools. This file is for everybody who changes the repository, whether a person or an agent. `CLAUDE.md` includes it.

## Procedure

Section 4 of the [implementation plan](Cres%20Implementation%20Plan.md#4-audit-strategy) is binding. It distinguishes two cases.

**A milestone that changes the language** goes through eight phases: design, check of the specification with seven questions, statements and decision tables in the [rule catalog](Cres%20Rule%20Catalog.md), independent cross-check, generated tests, implementation in both checkers and all runtimes, mutants, acceptance. Its section in the plan has one line per phase.

**A correction that changes a verdict or an output** gives a result for each of these points, or one sentence why the point does not apply:

1. The smallest counterexample, with a neighbouring control case that must keep its verdict.
2. The expectation (verdict, rule, output), derived from the specification and written down before the code changes. If the specification is silent or says two things, that is a question for the language designer: record it as the next number `F-…` in the catalog. Do not settle it in code.
3. Every place with the same assumption: the other checker, the other runtimes, the specification in both languages, the neighbouring forms (base class and mixin, field and parameter, `T?` and `T`).
4. Mutants of the changed checking functions. A survivor gets a test or a reason in `cres-compiler/mutants-equivalent.txt`.

A correction can bring in a new fault: CRES-065, a data race in accepted programs, came with the correction of CRES-051. [reviews/findings.json](reviews/findings.json) lists the findings of the reviews and the phase that should have found each of them. Add every new finding there.

## Building

| What | Command |
|---|---|
| `cresc` | `cargo build --manifest-path cresc/Cargo.toml` |
| `crescc` and `cresi` from the seed | `cres-compiler/bootstrap/bootstrap.sh`, on Windows `cres-compiler\bootstrap\bootstrap.cmd` |

On Windows `crescc build`, `run` and `test` need the environment of MSVC (`vcvars64.bat`). A `crescc` outside the repository finds the libraries through `CRES_HOME`, the root of the repository.

## Checking

Run Python with `-X utf8`.

| What | Command |
|---|---|
| Specification: references, both languages, named tests | `python cres-grammar/tools/spec_check.py` |
| Grammar, headers of the tests, catalog | `python cres-grammar/tools/run_tests.py` |
| Reference models | `python fr-model/places/test_model.py`, `python fr-model/transfer/test_model.py`, `python fr-model/calls/test_model.py`, `python fr-model/library/test_model.py` |
| Proofs in Lean | in `fr-model/lean`: `lake build`, `python check_proofs.py`, `python mutants.py --build`; then `python fr-model/compare_lean.py 500`, the same with `--transfer --impl none` |
| Conformance tests | `cresc test .`, `crescc test .`, `crescc test --interp .` |
| Decision tables against the models | `python cres-compiler/combos.py --stop` with `--loans`, `--results`, `--choices`, `--locks`, `--operands`, `--transfer`, `--calls` |
| Pure functions of chapter 13 against the model | `python fr-model/library/compare.py --count 1000` |
| Both checkers against each other | `python cres-compiler/compare.py --cresc` |
| Runtimes against each other | `python cres-compiler/compare_c.py` with and without `--interp` |
| Random programs | `python fr-model/transfer/compare.py`, `python cres-compiler/fuzz_lang.py` |
| Mutants of the checkers | `python cres-compiler/mutate_checker.py --impl cresc`, the same with `--impl crescc` |

`.github/workflows/ci.yml` shows the full set with its options. Pick the checks that a change can break, and say in the plan or in the commit which ones ran.

## Pitfalls

- **Line endings are mixed.** The specification, the plan and many tests have CRLF or both in the index. Look with `git ls-files --eol FILE` before you edit, keep what is there, and check `git -c core.autocrlf=false diff --stat` before you commit: a whole file in the diff means the endings changed.
- **The specification exists twice.** Every change goes into the German (`.de.md`) and the English file; `spec_check.py` compares numbers and structure, not the sense.
- **The seed belongs to the sources.** `cres-compiler/bootstrap/crescc.c` is generated. After a change of `crescc` or of its libraries, build, write the C code anew and build once more: the second and the third stage must agree byte for byte.
- **One test root per run.** Two test runs in the same root overwrite each other's native libraries, and a bootstrap during a run replaces the compiler under test. For a second run use a copy of the chapters, including the `native` folder of `conformance/ch15_c_interop`. Some tests of chapter 13 write files into the current directory; look at `git status` afterwards.
- **Do not change tests while `compare.py` or `check.py jobs` runs.** Both read the suite again at the end.
- **Compare a comparison.** Before you trust "0 differences", let the tool see one known difference. Several tools have reported success without comparing anything.
- **Stop only your own processes,** by their process id. Other agents work in the same checkout or in worktrees below `.claude/worktrees`.
- **The repository is public.** Reports of reviewers, personal data and access data do not belong in it.
- The text of commits, of the plan and of the catalog is German, with English versions of the documents; comments in the tools are English.
