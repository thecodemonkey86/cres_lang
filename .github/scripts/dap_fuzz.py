"""Fuzzer for the debug adapter `crescc dap` (M60, part 5).

    python .github/scripts/check.py dap-fuzz [--compiler CRESCC] [--sequences N] [--seed S] [-j J]
                                             [--max-time SECONDS] [--keep DIR] [--only N]

Each session takes an accepted program of cres-compiler/fuzz_lang.py (profile default), runs it
once with `crescc run --interp` without the debugger, and then under `crescc dap` with random
breakpoints and requests. Three kinds of sessions alternate:

  count   breakpoints on print lines with a tag of their own (plain, condition `true`, `false`,
          an expression of the frame, an unknown name, a number, hitCondition in every form,
          logMessage) and only continue: a plain breakpoint stops as often as the line printed
          (T-5.3: every time its first statement runs), one with hitCondition at the hits that
          fulfil it, condition false never, a log message prints its text on the console as often
          instead of stopping; at every stop the argument of the print, evaluated (T-5.4), is the next
          line the program prints. After MAX_STOPS stops (FEW_STOPS in every fifth of these
          sessions) the breakpoints go and the program runs to its end without another stop; what
          they did until then is compared with what it had printed until then
  step    a few breakpoints (one the adapter does not verify never stops), then random next, stepIn, stepOut and continue with threads,
          stackTrace, scopes, variables (one level expanded) and evaluate of the locals: every
          answer arrives within the time limit, a local shows the value evaluate gives
  abort   like step, but disconnect at a random stop while the program still runs

Every session: the output of the program (stdout events) and its exit code are those of the run
without the debugger (count and step; release mode for one session in four), no crash, no hang
(TIMEOUT seconds per answer, or 20 times the run without the debugger), and after disconnect the adapter ends with exit code 0, in half of
the sessions although its input stays open.

A finding is written to --keep (default cres-compiler/build/fuzz/dap) as seedN.cres with the
requests of the session in seedN.txt. --only N repeats session N. Exit code 0 without finding.
"""

import json
import os
import queue
import random
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
COMPILER = ROOT / "cres-compiler"
STD = ROOT / "cresc" / "std"
sys.path.insert(0, str(HERE))
import check  # noqa: E402  (DapClient, dap_start)

TIMEOUT = 20 * check.TIME_SCALE
RUN_TIMEOUT = 30
MAX_STOPS = 150
FEW_STOPS = 5
SAFE_CALLS = {"toString", "length", "isEmpty", "cast"}
# the forms of hitCondition (T-5.3)
HITS = {"": lambda i, k: i == k, "== ": lambda i, k: i == k, "> ": lambda i, k: i > k, ">=": lambda i, k: i >= k,
        "< ": lambda i, k: i < k, "<=": lambda i, k: i <= k, "%": lambda i, k: i % k == 0}
TAG = re.compile(r'^print\("([a-z]+\d+)[ "]')


class Finding(Exception):
    pass


class FuzzClient(check.DapClient):
    """The client of check.py with a time limit per answer and a log of the requests."""

    def __init__(self, crescc, work):
        # in the directory of the session, like the run without the debugger: programs write files
        super().__init__(crescc, cwd=work)
        self.log = []
        self.limit = TIMEOUT

    def _next(self):
        try:
            message = self.messages.get(timeout=self.limit)
        except queue.Empty:
            raise Finding(f"no answer within {self.limit:g} s (hang)")
        if message is None:
            err = self.process.stderr.read().decode("utf-8", "replace")
            raise Finding("crescc dap ended: " + err[-1500:])
        return message

    def request(self, command, arguments=None):
        self.log.append(json.dumps({"command": command, "arguments": arguments or {}}))
        return super().request(command, arguments)

    def wait_stop(self):
        """The next stopped or exited event: ("stopped", body) or ("exited", exit code)."""
        while True:
            for index, message in enumerate(self.events):
                if message.get("event") in ("stopped", "exited"):
                    self.events.pop(index)
                    if message["event"] == "stopped":
                        return "stopped", message["body"]
                    return "exited", message["body"]["exitCode"]
            message = self._next()
            self.events.append(message)

    def kill(self):
        try:
            self.process.kill()
        except OSError:
            pass


def plain_run(crescc, program, release, work):
    args = [str(crescc), "run", "--interp"] + (["--release"] if release else []) + [str(program)]
    try:
        p = subprocess.run(args, cwd=work, input=b"", capture_output=True, timeout=RUN_TIMEOUT)
    except subprocess.TimeoutExpired:
        return None
    return p.returncode, p.stdout.decode("utf-8", "replace").replace("\r\n", "\n")


def all_print_lines(text):
    """{line number: argument} of every line that is one print statement."""
    out = {}
    for i, line in enumerate(text.split("\n")):
        s = line.strip()
        if s.startswith("print(") and s.endswith(");") and s.count("print(") == 1:
            out[i + 1] = s[len("print("):-2]
    return out


def print_lines(text):
    """{line number: (tag, argument)} of print lines whose tag is used by exactly one print."""
    lines = text.split("\n")
    found = {}
    tags = {}
    for i, line in enumerate(lines):
        s = line.strip()
        m = TAG.match(s)
        if m and s.endswith(");") and s.count("print(") == 1:
            found[i + 1] = (m.group(1), s[len("print("):-2])
            tags[m.group(1)] = tags.get(m.group(1), 0) + 1
    return {n: v for n, v in found.items() if tags[v[0]] == 1}


def safe_argument(arg):
    """Only arguments that evaluate without effects: no new, no static call, only harmless
    method calls, no assignment."""
    if "new " in arg or "::" in arg or "++" in arg or "--" in arg or "=>" in arg:
        return False
    if re.search(r"[^=!<>]=[^=]", arg):
        return False
    for name in re.findall(r"([A-Za-z_]\w*)\s*[<(]", arg):
        if name not in SAFE_CALLS:
            return False
    return True


def shown(value):
    """The text of a string as evaluate shows it (quoted and escaped like JSON)."""
    if value.startswith('"') and value.endswith('"'):
        try:
            return json.loads(value)
        except ValueError:
            return None
    return None


def count_of(stdout, tag):
    return sum(1 for line in stdout.split("\n") if line == tag or line.startswith(tag + " "))


_conformance = None
_conformance_lock = threading.Lock()


def conformance_pool():
    """Runtime tests of one file from chapters 4 to 10, 12 and 16 whose output does not depend
    on time, input or arguments (threads included: when one thread stops, all stop, T-5.5).
    Without memory the process ends at once, and the adapter with it (T-5.7)."""
    global _conformance
    # several sessions ask at the same time: the list becomes visible only when it is complete,
    # otherwise a session would choose from a part of it (or from nothing) and not be repeatable
    with _conformance_lock:
        if _conformance is None:
            words = ("Duration", "sleep", "Within", "within", "Instant", "timeout", "Console::", "args[",
                     "args.length", "Höchstdauer", "extern", "Process", "Random", "OutOfMemory")
            pool = []
            for chapter in sorted((ROOT / "conformance").glob("ch*")):
                if chapter.name[:4] not in ("ch04", "ch05", "ch06", "ch07", "ch08", "ch09", "ch10", "ch12", "ch16"):
                    continue
                for path in sorted((chapter / "runtime").glob("*.cres")):
                    text = path.read_bytes().decode("utf-8").replace("\r\n", "\n")
                    if not any(w in text for w in words):
                        pool.append(text)
            _conformance = pool
    return _conformance


def session(crescc, n, seed, work):
    """One session; raises Finding. Returns a short description of what it did."""
    sys.path.insert(0, str(COMPILER))
    import fuzz_lang
    rng = random.Random(seed * 1000003 + n)
    if n % 4 == 3:
        # every fourth session: a conformance test (threads, exceptions, program errors)
        text = rng.choice(conformance_pool())
    else:
        text, _ = fuzz_lang.generate(n + seed * 7919, profile="default")
    program = work / "main.cres"
    program.write_text(text, encoding="utf-8", newline="")
    p = subprocess.run([str(crescc), "diagnose", str(STD), str(program)], cwd=work, capture_output=True)
    if p.returncode != 0 or b"error " in p.stdout:
        return "rejected", text, []
    release = rng.random() < 0.25
    began = time.monotonic()
    plain = plain_run(crescc, program, release, work)
    # a program that takes seconds by itself (thousands of nested calls) takes longer still in the
    # debugger, which keeps the stack of every waiting thread
    limit = max(TIMEOUT, 20 * (time.monotonic() - began))
    if plain is None:
        return "slow", text, []
    code, stdout = plain
    kind = ("count", "step", "abort")[n % 3]
    if n % 4 == 3 and kind == "count":
        kind = "step"
    prints = print_lines(text)
    every_print = all_print_lines(text)
    # with threads another thread may print first after the stop
    threaded = any(w in text for w in ("spawn", "submit", "Pool", "Scope", "Thread"))
    # comparisons, hashing and toString may call methods of the program, which may print: an
    # evaluation then prints as well (T-5.4), and the next line is no longer the argument
    user_hooks = re.search(r"\b(equals|compareTo|hash|toString|length|isEmpty)\s*\([^)]*\)\s*(mut\s*)?\{", text)
    threaded = threaded or user_hooks is not None
    lines = text.split("\n")
    code_lines = [i + 1 for i, line in enumerate(lines)
                  if line.strip() and not line.strip().startswith(("//", "}", "{", "class ", "enum ", "public:",
                                                                  "private:", "protected:", "using ", "else"))]
    tolerant = code != 0 or "throw" in text or "catch" in text
    # breakpoints
    bps = {}
    want = {}
    ran = {}   # how often each line with a breakpoint ran while the breakpoint was set
    if kind == "count":
        candidates = list(prints)
        rng.shuffle(candidates)
        for line in candidates[:rng.randint(1, 8)]:
            tag, arg = prints[line]
            printed = count_of(stdout, tag)
            stopping = int   # of the first i times the line runs, how many stop
            choice = rng.choice(("plain", "plain", "true", "false", "frame", "unknown", "number", "hit", "hit", "log"))
            item = {"line": line}
            if choice == "true":
                item["condition"] = "true"
            elif choice == "false":
                item["condition"] = "false"
                stopping = lambda times: 0  # noqa: E731
            elif choice == "frame":
                item["condition"] = "1 + 1 == 2"
            elif choice == "unknown":
                item["condition"] = "zz_unknown > 0"
            elif choice == "number":
                item["condition"] = "1 + 1"
            elif choice == "hit":
                k, form = rng.randint(1, 3), rng.choice(list(HITS))
                item["hitCondition"] = f"{form}{k}"
                choice = f"hit {form}{k}"
                stopping = lambda times, form=form, k=k: sum(HITS[form](i, k) for i in range(1, times + 1))  # noqa: E731
            elif choice == "log":
                item["logMessage"] = f"LOG{line} {{1 + 1}}"
            bps[line] = item
            want[line] = (choice, stopping, tag, arg)
            ran[line] = printed
    else:
        pool = list(every_print) + rng.sample(code_lines, min(6, len(code_lines)))
        for line in rng.sample(pool, min(len(pool), rng.randint(1, 6))):
            bps[line] = {"line": line}
    most = FEW_STOPS if kind == "count" and n % 5 == 0 else MAX_STOPS
    client = FuzzClient(crescc, work)
    client.limit = limit
    try:
        response = client.request("initialize", {"adapterID": "cres"})
        if not response.get("success"):
            raise Finding(f"initialize failed: {response!r}")
        client.event("initialized")
        if not client.request("launch", {"program": str(program), "args": [], "release": release})["success"]:
            raise Finding("launch failed")
        response = client.request("setBreakpoints", {"source": {"path": str(program)}, "breakpoints": list(bps.values())})
        if not response.get("success") or len(response["body"]["breakpoints"]) != len(bps):
            raise Finding(f"setBreakpoints returned {response!r}")
        never = {line for line, b in zip(bps, response["body"]["breakpoints"]) if not b["verified"]}
        if never and kind == "count":
            raise Finding(f"breakpoints at print lines are not verified: {response!r}")
        client.request("setExceptionBreakpoints", {"filters": ["uncaught", "errors"]})
        client.request("configurationDone")
        stops = {line: 0 for line in bps}
        pending_eval = None   # (line, value) the next stdout line must be
        printed_seen = 0
        total = 0
        exit_code = None
        while True:
            what, body = client.wait_stop()
            out_now = "".join(e["body"]["output"] for e in client.events
                              if e.get("event") == "output" and e["body"].get("category") == "stdout")
            if pending_eval is not None:
                new = out_now.split("\n")
                if len(new) > printed_seen + 1:
                    line_printed = new[printed_seen]
                    if line_printed != pending_eval[1]:
                        raise Finding(f"line {pending_eval[0]}: evaluate of the print argument gave "
                                      f"{pending_eval[1]!r}, the program printed {line_printed!r}")
                pending_eval = None
            printed_seen = out_now.count("\n")
            if what == "exited":
                exit_code = body
                break
            total += 1
            thread = body.get("threadId")
            frames = client.frames(thread)
            if not frames:
                raise Finding(f"stop ({body.get('reason')}) without frames")
            top = frames[0]
            if body.get("reason") == "breakpoint":
                line = top["line"]
                if line in never and top.get("source", {}).get("name") == program.name:
                    raise Finding(f"stopped at the breakpoint in line {line}, which is not verified")
                if kind == "count":
                    if total > most:
                        raise Finding(f"stopped at the breakpoint in line {line}, which was deleted")
                    if line not in stops:
                        raise Finding(f"stopped at line {line} without a breakpoint there")
                    stops[line] += 1
                    choice = want[line][0]
                    if choice in ("false", "log"):
                        raise Finding(f"line {line}: stopped although the breakpoint is {choice}")
            # at a print line: its argument, evaluated, is the next line the program prints
            arg = every_print.get(top["line"])
            if arg is not None and safe_argument(arg) and not threaded and rng.random() < 0.7 \
                    and top.get("source", {}).get("name") == program.name:
                ok, value = client.evaluate(top["id"], arg)
                if ok:
                    s = shown(value)
                    if s is not None and "\n" not in s:
                        pending_eval = (top["line"], s)
            if kind != "count":
                # queries
                if rng.random() < 0.3:
                    names = [t["name"] for t in client.request("threads")["body"]["threads"]]
                    if "main" not in names:
                        raise Finding(f"threads without main: {names}")
                if rng.random() < 0.6:
                    scopes = client.request("scopes", {"frameId": top["id"]})
                    if not scopes.get("success"):
                        raise Finding(f"scopes failed: {scopes!r}")
                    local = client.variables(scopes["body"]["scopes"][0]["variablesReference"])
                    for name, v in list(local.items())[:6]:
                        if v.get("variablesReference"):
                            client.variables(v["variablesReference"])
                        if v.get("type") in ("i8", "i16", "i32", "i64", "ui8", "ui16", "ui32", "ui64", "bool",
                                             "string", "char") and v["value"] != "moved" and rng.random() < 0.5:
                            ok, value = client.evaluate(top["id"], name)
                            if ok and value != v["value"]:
                                raise Finding(f"line {top['line']}: variable {name} shows {v['value']!r}, "
                                              f"evaluate gives {value!r}")
                if kind == "abort" and rng.random() < 0.15:
                    break
            if total >= most:
                if total == most and kind == "count":
                    # from here on nothing stops: a line ran as often as it printed until now, and once more
                    # for every frame that is still in it (this stop, or a call in the argument of the print)
                    here = [f["line"] for f in frames if f.get("source", {}).get("name") == program.name]
                    ran = {line: count_of(out_now, want[line][2]) + here.count(line) for line in want}
                client.request("setBreakpoints", {"source": {"path": str(program)}, "breakpoints": []})
                client.request("continue", {"threadId": thread})
                continue
            if kind == "count" or rng.random() < 0.4:
                client.request("continue", {"threadId": thread})
            else:
                client.request(rng.choice(("next", "next", "stepIn", "stepOut")), {"threadId": thread})
        if exit_code is not None:
            client.event("terminated")
            out = client.output("stdout")
            if (exit_code, out) != (code, stdout):
                part = "exit code" if exit_code != code else "output"
                raise Finding(f"{part} differs from the run without the debugger: "
                              f"{code} {stdout[-600:]!r} against {exit_code} {out[-600:]!r}")
            if kind == "count":
                console = client.output("console")
                for line, (choice, stopping, tag, _) in want.items():
                    got, times = stops[line], ran[line]
                    if choice == "log":
                        n_log = console.count(f"LOG{line} 2\n")
                        if n_log != times and not (tolerant and n_log >= times):
                            raise Finding(f"line {line} ({tag}): log message {n_log} times, the line ran {times} times")
                        continue
                    expect = stopping(times)
                    if got < expect or (got > expect and not tolerant):
                        raise Finding(f"line {line} ({tag}, {choice}): {got} stops instead of {expect}, the line ran {times} times")
        try:
            client.request("disconnect")
            if n % 2:
                client.process.stdin.close()
            if client.process.wait(timeout=TIMEOUT) != 0:
                raise Finding(f"crescc dap ended with exit code {client.process.returncode} after disconnect")
        except subprocess.TimeoutExpired:
            raise Finding("crescc dap did not end after disconnect")
        return f"{kind} {total} stops", text, client.log
    except Finding as f:
        f.text = text
        f.log = client.log
        raise
    except Exception as e:  # a protocol error of the adapter is a finding as well
        f = Finding(f"{type(e).__name__}: {e}")
        f.text = text
        f.log = client.log
        raise f
    finally:
        client.kill()


def main(crescc, sequences=200, seed=53, jobs=4, max_time=0.0, keep=None, only=None):
    os.environ.setdefault("CRES_HOME", str(ROOT))
    keep = Path(keep) if keep else COMPILER / "build" / "fuzz" / "dap"
    started = time.monotonic()
    deadline = started + max_time if max_time > 0 else None
    lock = threading.Lock()
    counts = {"sessions": 0, "rejected": 0, "skipped": 0, "stops": 0, "slow": 0}
    findings = []
    numbers = list(only) if only else list(range(sequences))

    def one(n):
        if deadline is not None and time.monotonic() > deadline:
            with lock:
                counts["skipped"] += 1
            return
        work = Path(tempfile.mkdtemp(prefix="cres-dapfuzz-"))
        try:
            try:
                what, _, _ = session(crescc, n, seed, work)
            except Finding as f:
                keep.mkdir(parents=True, exist_ok=True)
                (keep / f"seed{n}.cres").write_text(f.text, encoding="utf-8", newline="")
                (keep / f"seed{n}.txt").write_text(str(f) + "\n\n" + "\n".join(f.log) + "\n", encoding="utf-8")
                with lock:
                    findings.append((n, str(f)))
                    counts["sessions"] += 1
                print(f"session {n}: {f}", flush=True)
                return
            with lock:
                if what in ("rejected", "slow"):
                    counts[what] += 1
                else:
                    counts["sessions"] += 1
                    counts["stops"] += int(what.split()[1])
                done = counts["sessions"]
            if done and done % 50 == 0 and what not in ("rejected", "slow"):
                print(f"{done} sessions ({time.monotonic() - started:.0f} s)", flush=True)
        finally:
            shutil.rmtree(work, ignore_errors=True)

    with ThreadPoolExecutor(max(1, jobs)) as pool:
        list(pool.map(one, numbers))
    rest = f"; {counts['skipped']} not started (--max-time {max_time:g} s)" if counts["skipped"] else ""
    print(f"crescc dap-fuzz: {counts['sessions']} sessions (seed {seed}, {counts['stops']} stops; "
          f"{counts['rejected']} programs rejected, {counts['slow']} too slow){rest} in "
          f"{time.monotonic() - started:.0f} s: {len(findings)} with a finding", flush=True)
    if findings:
        raise SystemExit(1)
