"""Run the client's original-file check in a standalone x86 probe. No game process."""
from pathlib import Path
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/nebula_control"))
from build_asf_hq import compiler_env


def main():
    original = Path(os.environ.get("FL_ORIGINAL_DACOM", "D:/Games/FL_MOD/EXE/dacom.dll"))
    data = original.read_bytes()
    assert hashlib.sha256(data).hexdigest() == "1c2c809d8710a1cbedf37be750d03f1464475d7b790652b5a914b392bf297abb"
    compiler, env = compiler_env()
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        game = root / "Тест Freelancer"
        binary = game / "bin"
        binary.mkdir(parents=True)
        probe = binary / "check_original.exe"
        source = root / "probe.cpp"
        source.write_text('#include "original_game.h"\nint main() { return OriginalGameError(); }\n')
        subprocess.run([compiler / "cl.exe", "/nologo", "/std:c++17", "/EHsc", "/MT", "/O2",
                        "/I" + str(ROOT / "src/freelancer/Client"), str(source), "/Fe:" + str(probe)],
                       env=env, cwd=root, check=True)

        def check(expected):
            code = subprocess.run([probe], cwd=root, timeout=5).returncode
            assert code == expected, (code, expected)

        # A file in the launcher's working directory or in bin does not count.
        (root / "EXE").mkdir()
        shutil.copyfile(original, root / "EXE/dacom.dll")
        shutil.copyfile(original, binary / "dacom.dll")
        check(279)
        retail = game / "EXE/dacom.dll"
        retail.parent.mkdir()
        check(279)
        retail.write_bytes(data[:-1])
        check(280)
        retail.write_bytes(data[:-1] + bytes([data[-1] ^ 1]))
        check(280)
        retail.write_bytes(data + b"\0")
        check(280)
        retail.unlink()
        retail.mkdir()
        check(281)
        retail.rmdir()
        retail.write_bytes(data)
        check(0)
        assert retail.read_bytes() == data
        print("PASS: missing, wrong folder, wrong size, changed byte, unreadable, original")


if __name__ == "__main__":
    main()
