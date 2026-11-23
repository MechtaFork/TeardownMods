"""Where Teardown is installed.

Order: TEARDOWN_DIR (if set and it holds the game), then every Steam library listed in
libraryfolders.vdf (the game folder must hold teardown.exe; the vdf "apps" list is not trusted -
Steam rewrites it only on exit, so right after "Move install folder" it still names the old library),
then the default Steam folder. The game moved from C: to D:/SteamLibrary on 23.11.2026; before that
every script had the C: path written in.

    python _shared/tdlib/gamedir.py      prints the folder (exit 1 if the game is not found)
"""
from __future__ import annotations

import os
import re
import sys

STEAM_ROOTS = (r"C:\Program Files (x86)\Steam", r"C:\Program Files\Steam")
EXE = "teardown.exe"


def _is_game(d: str) -> bool:
    return bool(d) and os.path.isfile(os.path.join(d, EXE))


def libraries(vdf_text: str) -> list[str]:
    """Library paths from libraryfolders.vdf, in file order (escaped backslashes undone)."""
    return [p.replace("\\\\", "\\") for p in re.findall(r'"path"\s+"([^"]+)"', vdf_text)]


def teardown_dir(env: dict | None = None, steam_roots=STEAM_ROOTS) -> str | None:
    env = os.environ if env is None else env
    d = env.get("TEARDOWN_DIR", "")
    if _is_game(d):
        return d
    libs: list[str] = []
    for root in steam_roots:
        vdf = os.path.join(root, "steamapps", "libraryfolders.vdf")
        if os.path.isfile(vdf):
            with open(vdf, encoding="utf-8", errors="replace") as fh:
                libs += libraries(fh.read())
        libs.append(root)
    for lib in libs:
        g = os.path.join(lib, "steamapps", "common", "Teardown")
        if _is_game(g):
            return g
    return None


def teardown_dir_or_default() -> str:
    """For scripts that only read optional files from the game: the found folder or the old C: path."""
    return teardown_dir() or os.path.join(STEAM_ROOTS[0], "steamapps", "common", "Teardown")


def self_test() -> list[str]:
    """Fake Steam with two libraries; returns the cases the lookup got wrong."""
    import tempfile
    fails = []
    with tempfile.TemporaryDirectory() as t:
        steam = os.path.join(t, "Steam")
        lib2 = os.path.join(t, "Lib2")
        os.makedirs(os.path.join(steam, "steamapps"))
        old = os.path.join(steam, "steamapps", "common", "Teardown")
        new = os.path.join(lib2, "steamapps", "common", "Teardown")
        os.makedirs(old)
        os.makedirs(new)
        with open(os.path.join(steam, "steamapps", "libraryfolders.vdf"), "w", encoding="utf-8") as fh:
            fh.write('"libraryfolders"\n{\n\t"0"\n\t{\n\t\t"path"\t\t"%s"\n\t\t"apps"\n\t\t{\n\t\t\t"1167630"\t\t"1"\n'
                     '\t\t}\n\t}\n\t"1"\n\t{\n\t\t"path"\t\t"%s"\n\t}\n}\n'
                     % (steam.replace("\\", "\\\\"), lib2.replace("\\", "\\\\")))
        # moved game: the old folder is left without the exe (Steam leaves an empty shell), vdf still names library 0
        open(os.path.join(new, EXE), "w").close()
        if teardown_dir({}, (steam,)) != new:
            fails.append("moved game not found in the second library")
        open(os.path.join(old, EXE), "w").close()
        if teardown_dir({}, (steam,)) != old:
            fails.append("first library must win when both hold the game")
        if teardown_dir({"TEARDOWN_DIR": new}, (steam,)) != new:
            fails.append("TEARDOWN_DIR ignored")
        if teardown_dir({"TEARDOWN_DIR": os.path.join(t, "nowhere")}, (steam,)) != old:
            fails.append("TEARDOWN_DIR without the game must fall through")
        os.remove(os.path.join(old, EXE))
        os.remove(os.path.join(new, EXE))
        if teardown_dir({}, (steam,)) is not None:
            fails.append("no game must give None")
    return fails


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        f = self_test()
        print("gamedir self-test:", "OK" if not f else "FAIL " + "; ".join(f))
        sys.exit(1 if f else 0)
    d = teardown_dir()
    print(d or "Teardown not found")
    sys.exit(0 if d else 1)
