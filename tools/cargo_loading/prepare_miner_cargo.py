"""Prepare this one-time miner migration for review. Never part of a game build.

Pythonlancer source changes remove satellite objects. Static loadouts/equipment
are edited once here; no INI updater is added to Pythonlancer.
"""
import ast
import difflib
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
GAME = Path("D:/Games/FL_MOD")
PL = GAME / "Assets/Pythonlancer"
OUT = ROOT / "out/cargo_loading/miner_cargo"
STAGE = OUT / "stage"
sys.path.insert(0, str(PL))
from tools.data_folder import DataFolder


def digest(data):
    return hashlib.sha256(data).hexdigest()


def sections(text):
    starts = list(re.finditer(r"(?m)^\[([^\]\r\n]+)\][^\r\n]*", text))
    for i, match in enumerate(starts):
        end = starts[i + 1].start() if i + 1 < len(starts) else len(text)
        body = text[match.start():end]
        values = {}
        for line in body.splitlines():
            if "=" in line and not line.lstrip().startswith(";"):
                key, value = line.split("=", 1)
                values.setdefault(key.strip().lower(), []).append(value.split(";", 1)[0].strip())
        yield match.group(1).lower(), values, body


def one(values, key):
    return values.get(key, [""])[0]


def without_members(text, class_name, names):
    definition = next(n for n in ast.parse(text).body if isinstance(n, ast.ClassDef) and n.name == class_name)
    lines = text.splitlines(keepends=True)
    for member in reversed(definition.body):
        name = member.name if isinstance(member, ast.FunctionDef) else (
            member.targets[0].id if isinstance(member, ast.Assign) and isinstance(member.targets[0], ast.Name) else "")
        if name in names:
            del lines[member.lineno - 1:member.end_lineno]
    return "".join(lines)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    data = DataFolder(root=STAGE)
    changes = []

    def stage(target, after, kind):
        before = target.read_bytes()
        encoding = "utf-8-sig" if before.startswith(b"\xef\xbb\xbf") else "utf-8"
        if target.suffix.lower() in (".py", ".ini"):
            try:
                before.decode(encoding)
            except UnicodeDecodeError:
                encoding = "cp1251"
        if isinstance(after, str):
            newline = "\r\n" if b"\r\n" in before else "\n"
            after = after.replace("\r\n", "\n").replace("\n", newline).encode(encoding)
        assert before != after, target
        if kind == "DATA":
            relative = target.relative_to(GAME / "DATA").as_posix()
            staged = data.sync_data_file(relative, after)
        else:
            relative = target.relative_to(PL).as_posix()
            staged = STAGE / "Pythonlancer" / relative
            staged.parent.mkdir(parents=True, exist_ok=True)
            staged.write_bytes(after)
        changes.append(dict(target=str(target), staged=str(staged), kind=kind,
                            before=digest(before), after=digest(after)))
        if target.suffix.lower() in (".py", ".ini"):
            patch = difflib.unified_diff(before.decode(encoding).replace("\r\n", "\n").splitlines(True),
                                        after.decode(encoding).replace("\r\n", "\n").splitlines(True),
                                        fromfile=str(target), tofile=str(staged))
            with (OUT / "migration.patch").open("a", encoding="utf-8", newline="\n") as stream:
                stream.write("".join(patch))

    (OUT / "migration.patch").write_text("", encoding="utf-8")
    path = PL / "universe/content/main_objects.py"
    text = path.read_text(encoding="utf-8")
    text = without_members(text, "GasMinerOld", {
        "CARGO_PODS_POSITION_Y_DRIFT", "CARGO_PODS_TEMPLATE", "get_cargo_pods", "get_sattelites"})
    text = without_members(text, "RoidMiner", {
        "CARGO_PODS_POSITION_Y_DRIFT", "CARGO_PODS_LOADOUT", "CARGO_PODS_TEMPLATE", "get_cargo_pods"})
    text = text.replace("return [self.get_cargo_pods(), self.get_asteroid()]", "return [self.get_asteroid()]")
    text = re.sub(r"\n{4,}", "\n\n\n", text)
    stage(path, text, "Pythonlancer")
    for name in ("ku_tgk", "li_cal", "om15", "tau37"):
        path = PL / f"universe/systems/{name}.py"
        text = path.read_text(encoding="utf-8")
        text, count = re.subn(r"(?m)^    CARGO_PODS_LOADOUT = .*\n", "", text)
        assert count == 1
        stage(path, text, "Pythonlancer")

    path = PL / "universe/faction.py"
    text = path.read_text(encoding="utf-8")
    text = text.replace("    TRAIN_LOCOMOTIVE_LOSS = -0.2", "    TRAIN_LOCOMOTIVE_LOSS = -0.2\n    CARGO_POD_DESTRUCTION = -0.1")
    text = text.replace("event = train_locomotive_loss, {self.TRAIN_LOCOMOTIVE_LOSS:.6f}",
                        "event = train_locomotive_loss, {self.TRAIN_LOCOMOTIVE_LOSS:.6f}\n"
                        "event = cargo_pod_destruction, {self.CARGO_POD_DESTRUCTION:.6f}")
    stage(path, text, "Pythonlancer")

    path = GAME / "DATA/SOLAR/loadouts.ini"
    original = path.read_text(encoding="utf-8-sig")
    loadouts = {one(v, "nickname"): (v, body) for k, v, body in sections(original) if k == "loadout"}
    cargo_loadouts = {
        "roid_miner_ku_tgk": "roid_miner_ku_tgk_cargo",
        "roid_miner_li_cal": "roid_miner_li_cal_cargo",
        "roid_miner_om15": "roid_miner_om15_cargo",
        "roid_miner_tau37": "roid_miner_tau37_cargo",
        "gas_miner_old_li": "gas_miner_cargo",
        "gas_miner_old_rh": "gas_miner_cargo",
        "gas_miner_old_br": "gas_miner_cargo",
        "gas_miner_old_ku": "gas_miner_cargo",
    }
    revised = original
    for parent, child in cargo_loadouts.items():
        values, body = loadouts[child]
        cargo_lines = [line for line in body.splitlines() if
                       re.match(r"(?i)^(equip\s*=\s*cargopod_|cargo\s*=)", line)]
        assert len(cargo_lines) == (30 if parent.startswith("gas_") else 56), child
        old = loadouts[parent][1]
        new = old.rstrip() + "\n; Cargo is mounted on the miner itself.\n" + "\n".join(cargo_lines) + "\n\n"
        revised = revised.replace(old, new)
    revised, removed_panels = re.subn(r"(?mi)^equip\s*=\s*attached_mining_panels,\s*HpRoot\s*\n", "", revised)
    assert removed_panels == 6
    stage(path, revised, "DATA")

    # Explicit stock commodity shells. Service CargoPods, the default and HpRoot
    # helper variant are deliberately untouched; future archetypes must opt in.
    real_pods = {"cargopod_" + name for name in (
        "foods", "hightech", "medical", "refinedmats", "electronics", "machines",
        "munitions", "industrial", "consumer", "rawmats", "contraband", "transparts")}
    path = GAME / "DATA/EQUIPMENT/comm_equip.ini"
    original = path.read_text(encoding="utf-8-sig")
    revised = original
    found = set()
    for kind, values, body in sections(original):
        name = one(values, "nickname")
        if kind != "cargopod" or name not in real_pods:
            continue
        found.add(name)
        new = re.sub(r"(?m)^(nickname\s*=.*)$", r"\1\nreputation_on_destroy = true", body, count=1)
        revised = revised.replace(body, new)
    assert found == real_pods
    stage(path, revised, "DATA")

    path = GAME / "DATA/MISSIONS/empathy.ini"
    original = path.read_text(encoding="utf-8-sig")
    revised, count = re.subn(r"(?mi)^(event\s*=\s*object_destruction,.*)$",
                            r"\1\nevent = cargo_pod_destruction, -0.100000", original)
    assert count > 20
    stage(path, revised, "DATA")

    # Only systems listed by the active universe, with verified parent/child pairs.
    universe = GAME / "DATA/UNIVERSE"
    removed = []
    for kind, values, _ in sections((universe / "universe.ini").read_text(encoding="utf-8-sig")):
        if kind != "system":
            continue
        path = universe / one(values, "file").replace("\\", "/")
        try:
            original = path.read_text(encoding="utf-8-sig")
        except UnicodeDecodeError:
            original = path.read_text(encoding="cp1251")
        objects = {one(v, "nickname"): v for k, v, _ in sections(original) if k == "object"}
        revised = original
        for kind, values, body in sections(original):
            archetype = one(values, "archetype").lower()
            if kind != "object" or archetype not in ("mining_cargo", "gas_mining_cargo"):
                continue
            name = one(values, "nickname")
            assert name.endswith("_cargo"), name
            parent = objects[name[:-6]]
            assert one(parent, "loadout") in cargo_loadouts, name
            assert one(parent, "archetype").lower() == ("roid_miner2" if archetype == "mining_cargo" else "gas_miner_old")
            assert one(parent, "reputation") == one(values, "reputation")
            revised = revised.replace(body, "")
            removed.append(dict(system=str(path), child=name, parent=name[:-6]))
        if revised != original:
            stage(path, revised, "DATA")
    assert len(removed) > 33

    for name, relative in (
        ("mining_with_panels.cmp", "SHIPS/UTILITY/MINING/mining_with_panels.cmp"),
        ("mining_with_panels.sur", "SHIPS/UTILITY/MINING/mining_with_panels.sur"),
        ("gas_miner_b_lod.cmp", "SOLAR/DOCKABLE/gas_miner_b_lod.cmp"),
    ):
        stage(GAME / "DATA" / relative, (OUT / "assets" / name).read_bytes(), "DATA")

    # Minimal native fixture: unchanged dependencies, via the same DATA API.
    fixture_files = ["SOLAR/solararch.ini", "SOLAR/DOCKABLE/gas_miner_b_lod.sur"]
    for stem in ("SHIPS/UTILITY/FREIGHT_TRAIN/train_wagons", "SHIPS/UTILITY/FREIGHT_TRAIN/train_locomotive",
                 "SOLAR/asteroids_mod/ku_tgk/ku_tgk_xast_gen", "Equipment/models/commodities/crates_old/pod_rawmats"):
        for extension in (".cmp", ".3db", ".sur"):
            relative = stem + extension
            if (GAME / "DATA" / relative).is_file():
                fixture_files.append(relative)
    for relative in fixture_files:
        data.sync_data_file(relative, (GAME / "DATA" / relative).read_bytes())
    report = dict(changes=changes, removed_depots=removed, enabled_cargo_pods=sorted(real_pods),
                  removed_service_panels=removed_panels, installed=False)
    (OUT / "migration.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Prepared {len(changes)} files, removed {len(removed)} child depots, merged {len(cargo_loadouts)} loadouts")


if __name__ == "__main__":
    main()
