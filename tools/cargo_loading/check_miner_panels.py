"""Build small offline checks against the installed engine; never start the game."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
GAME = Path("D:/Games/FL_MOD")
OUT = ROOT / "out/cargo_loading/miner_panel_fix"
WORK = OUT / "native"
sys.path.insert(0, str(ROOT / "tools/nebula_control"))
from build_asf_hq import compiler_env


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    WORK.mkdir(exist_ok=True)
    compiler, env = compiler_env()
    env["PATH"] = str(GAME / "bin") + ";" + env["PATH"]
    env["LIB"] = str(ROOT / "bin") + ";" + env["LIB"]
    env["INCLUDE"] = str(ROOT / "src/include") + ";" + str(ROOT / "src/Common") + ";" + env["INCLUDE"]
    (WORK / "check_dacom.ini").write_text(
        "[DACOM]\nIgnoreDACOMEnv = true\nDllPath = " + str(GAME / "bin") + "\\\n"
        "[Libraries]\nReadFile.dll\nx86math.dll\nEngBase.dll\nsystem.dll\n"
        "[System]\n[Engine]\nHardpoint\nAnimation\n")
    assets = OUT / "assets/mining_with_panels"
    for name, source, arguments in [
        ("structure", ROOT / "tools/train_sur/check.cpp", [str(assets.with_suffix(".sur"))]),
        ("contact", ROOT / "tools/cargo_loading/check_miner_panels.cpp",
         [str(OUT), "source/mining_with_panels.cmp", "assets/mining_with_panels.cmp"]),
    ]:
        exe = WORK / (name + ".exe")
        command = [str(compiler / "cl.exe"), "/nologo", "/std:c++17", "/O2", "/MD", "/EHsc",
                   "/D_ITERATOR_DEBUG_LEVEL=1", "/D_CRT_SECURE_NO_WARNINGS", str(source),
                   "/Fe:" + str(exe), "/Fo:" + str(WORK / (name + ".obj")),
                   "/link", "Common.lib", "DALib.lib", "dacom.lib"]
        for phase, cmd in [("compile", command), ("run", [str(exe), *arguments])]:
            result = subprocess.run(cmd, cwd=WORK, env=env, capture_output=True, timeout=60,
                                    creationflags=subprocess.CREATE_NO_WINDOW)
            log = result.stdout + result.stderr
            (WORK / (name + "_" + phase + ".log")).write_bytes(log)
            print(log.decode(errors="replace"), flush=True)
            result.check_returncode()
    paths = [assets.with_suffix(".cmp"), assets.with_suffix(".sur"),
             GAME / "bin/Common.dll", GAME / "bin/EngBase.dll",
             ROOT / "tools/cargo_loading/check_miner_panels.cpp", Path(__file__)]
    report = {"status": "passed", "inputs": {
        str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}}
    (OUT / "native_checked.json").write_text(json.dumps(report, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
