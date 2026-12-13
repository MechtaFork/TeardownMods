"""Mutants for the version 3 law (tests/smooth_perf_law.lua): each one brings back a version 2
behaviour, and the law has to fail on it. Copies of the mod go to D:/DevCache/fallingmoon/mut.

    python tools/mutate_v3.py
"""
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
MOD = os.path.join(HERE, "..", "mod")
LAW = os.path.join(HERE, "..", "tests", "smooth_perf_law.lua")
RUN = os.path.join(HERE, "..", "..", "_shared", "harness", "run.py")
OUT = "D:/DevCache/fallingmoon/mut"

MUTANTS = {
    "random_jolt": (
        "local dv = VecScale(g, dt * stride * massK)",
        "local dv = VecScale(Vec(rnd(-1, 1), rnd(0, 1.5), rnd(-1, 1)), 1.6 * I * massK)",
    ),
    "upward_bias": (
        "local ay = 0.8 * math.sin(t * 9.7 + 0.4)",
        "local ay = 0.8 * math.sin(t * 9.7 + 0.4) + 1.2",
    ),
    "big_push": (
        "local dv = VecScale(g, dt * stride * massK)",
        "local dv = VecScale(g, 6 * dt * stride * massK)",
    ),
    "perf_ignored": (
        "perf = PERF[s.perf] }",
        "perf = PERF[3] }",
    ),
    "blasts_fixed": (
        "local nb = ev.perf.blasts",
        "local nb = 6",
    ),
    "low_as_high": (
        "{ holeR2 = 400, holes = 20, probes = 50, shock = 30, maxBodies = 250,",
        "{ holeR2 = 1100, holes = 60, probes = 140, shock = 80, maxBodies = 600,",
    ),
    "particles_per_step": (
        "for i = 1, client.take(\"cloud\", CLOUD_RATE * fx, dt) do",
        "for i = 1, 14 do",
    ),
}


def main():
    src = open(os.path.join(MOD, "main.lua"), encoding="utf-8", newline="").read()
    caught = 0
    for name, (a, b) in MUTANTS.items():
        if src.count(a) != 1:
            print(f"{name}: anchor not found once - fix the mutant list")
            sys.exit(2)
        d = os.path.join(OUT, name)
        if os.path.isdir(d):
            shutil.rmtree(d)   # our own scratch copy under D:/DevCache
        shutil.copytree(MOD, d)
        with open(os.path.join(d, "main.lua"), "w", encoding="utf-8", newline="") as f:
            f.write(src.replace(a, b))
        r = subprocess.run([sys.executable, "-I", RUN, d, LAW], capture_output=True, text=True, encoding="utf-8")
        ok = "RESULT: OK" in r.stdout
        fails = [ln.strip() for ln in r.stdout.splitlines() if ln.strip().startswith("FAIL")]
        print(f"{name}: {'SURVIVED' if ok else 'caught'}" + ("" if ok else f" - {fails[0] if fails else 'crash'}"))
        caught += 0 if ok else 1
    print(f"caught {caught} of {len(MUTANTS)}")
    sys.exit(0 if caught == len(MUTANTS) else 1)


if __name__ == "__main__":
    main()
