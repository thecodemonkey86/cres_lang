"""Does another build of crescc generate the same C code for a program? (--same EXE of combos.py,
fuzz_lang.py and compare_c.py)

faults.py puts an old fault back into the code generator and asks the tools whether they notice it.
Such a fault changes the C code of few programs. Where the C code is the same as the one of today's
crescc, the native program is the same too: building and running it again shows nothing about the
fault. With --same EXE a tool asks this first and builds only the programs whose C code differs, so
that the same time is enough for many times the programs.

Only the C code is compared: the runtime (cres-compiler/runtime) has to be the same for both builds.
The answers of EXE are kept in a file (CRES_SAME_CACHE, default build/samecode-cache of this
directory), keyed by the build, the program and the variant, because every fault asks the same
question of the same build.
"""

import hashlib
import os
import re
import subprocess
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
STD = os.path.join(os.path.dirname(HERE), "cresc", "std")
LINE = re.compile(r"^[0-9a-f]{64} [0-9a-f]{64}$")
# the variants of the code generation; everything else in the environment is the same for both builds
SWITCHES = ("CRES_GEN_NOCOMPACT", "CRES_GEN_NOSPEC", "CRES_SANITIZE")


def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def input_digest(path):
    """a program: one file, or every file of a project"""
    path = str(path)
    if os.path.isfile(path):
        return digest(path)
    h = hashlib.sha256()
    for base, dirs, files in os.walk(path):
        dirs[:] = sorted(d for d in dirs if d not in ("build", ".cres"))
        for name in sorted(files):
            p = os.path.join(base, name)
            h.update((os.path.relpath(p, path).replace("\\", "/") + "\0" + digest(p) + "\0").encode("utf-8"))
    return h.hexdigest()


def same_file(a, b):
    return os.path.isfile(a) and os.path.isfile(b) and digest(a) == digest(b)


class Unchanged:
    def __init__(self, exe, same):
        """exe: the build under test; same: the build to compare with"""
        self.exe = str(exe)
        self.same = str(same)
        ext = os.path.splitext(self.exe)[1]
        # neither the checker nor the generator differs: every program has the same C code
        self.compiler_same = same_file(self.exe, self.same)
        self.cresi_same = same_file(os.path.join(os.path.dirname(self.exe), "cresi" + ext),
                                    os.path.join(os.path.dirname(self.same), "cresi" + ext))
        self.std = STD
        self.key = digest(self.same)
        cache = os.environ.get("CRES_SAME_CACHE") or os.path.join(HERE, "build", "samecode-cache")
        os.makedirs(cache, exist_ok=True)
        self.file = os.path.join(cache, self.key[:32] + ".txt")
        self.known = {}
        if os.path.isfile(self.file):
            with open(self.file, encoding="ascii", errors="replace") as f:
                for line in f:
                    if LINE.match(line.rstrip("\n")):
                        k, v = line.split()
                        self.known[k] = v
        self.lock = threading.Lock()
        self.asked = 0
        self.changed = 0

    def code(self, exe, path, release, env, out):
        """hash of the C code of path (or of the refusal)"""
        cmd = [exe, "c"] + (["--release"] if release else []) + [self.std, str(path), out]
        if os.path.exists(out):
            os.remove(out)
        try:
            p = subprocess.run(cmd, env=env, input=b"", capture_output=True, timeout=900)
        except subprocess.TimeoutExpired:
            return "timeout"
        if p.returncode != 0 or not os.path.isfile(out):
            return hashlib.sha256(b"refused\0" + str(p.returncode).encode() + b"\0" + p.stdout).hexdigest()
        h = digest(out)
        os.remove(out)
        return h

    def native(self, path, release=False, env=None, out=None):
        """True if both builds generate the same C code for the program at path; out: a file for
        the C code (default: next to the program)"""
        if self.compiler_same:
            return True
        env = dict(os.environ if env is None else env)
        switches = ",".join(f"{s}={env.get(s, '')}" for s in SWITCHES)
        key = hashlib.sha256("\0".join((input_digest(path), str(release), switches)).encode()).hexdigest()
        out = str(out) if out else f"{os.path.splitext(str(path))[0]}.{threading.get_ident()}.same.c"
        mine = self.code(self.exe, path, release, env, out)
        want = self.known.get(key)
        if want is None:
            want = self.code(self.same, path, release, env, out)
            if want != "timeout":
                with self.lock:
                    self.known[key] = want
                    # every line has the same length: a line of another process can be lost, never mixed
                    with open(self.file, "a", encoding="ascii", newline="\n") as f:
                        f.write(f"{key} {want}\n")
        with self.lock:
            self.asked += 1
            self.changed += mine != want
        return mine == want and mine != "timeout"
