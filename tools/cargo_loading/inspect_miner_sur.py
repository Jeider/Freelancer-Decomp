"""Compare the installed miner's cargo-side panels with its collision geometry.

Reads DATA only. Writes the audit and an orthographic overlay under out/cargo_loading.
"""
import hashlib
import json
from pathlib import Path
import struct
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/procedural_ships"))
import full_ship_audit as audit
from ship_collision_audit import sur_parts, surface

DATA = Path("D:/Games/FL_MOD/DATA")
MINING = DATA / "SHIPS/UTILITY/MINING"
OUT = ROOT / "out/cargo_loading/sur_audit"


def read_hulls(blob):
    """Read original SUR triangles, without reconstructing a new convex hull."""
    surface(blob)  # Validate offsets and the complete leaf tree first.
    hulls = []

    def visit(offset):
        right, ledge = struct.unpack_from("<ii", blob, offset)
        if right:
            visit(offset + 28)
            visit(offset + right)
            return

        start = offset + ledge
        points, client, flags, count, unused = struct.unpack_from("<iIIHH", blob, start)
        triangles = []
        for face in range(count):
            triangle = []
            for corner in range(3):
                index = struct.unpack_from("<H", blob, start + 20 + face * 16 + corner * 4)[0]
                triangle.append(struct.unpack_from("<3f", blob, start + points + index * 16))
            triangles.append(triangle)
        hulls.append((client, np.array(triangles)))

    visit(struct.unpack_from("<i", blob, 32)[0])
    return hulls


def bounds(triangles):
    points = triangles.reshape(-1, 3)
    return [points.min(0).tolist(), points.max(0).tolist()]


def draw_view(size, limits, miner, panels, collision):
    image = Image.new("RGB", size, "white")
    draw = ImageDraw.Draw(image, "RGBA")
    xmin, xmax, ymin, ymax = limits
    scale = min((size[0] - 80) / (xmax - xmin), (size[1] - 80) / (ymax - ymin))
    font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 18)

    def project(point):
        return (size[0] / 2 + (point[0] - (xmin + xmax) / 2) * scale,
                size[1] / 2 - (point[1] - (ymin + ymax) / 2) * scale)

    for x in range(int(xmin / 10) * 10, int(xmax), 10):
        a, b = project((x, ymin)), project((x, ymax))
        draw.line([a, b], fill=(220, 225, 230), width=1)
        draw.text((a[0] - 10, a[1] + 5), str(x), font=font, fill="black")
    for y in range(int(ymin / 10) * 10, int(ymax), 10):
        a, b = project((xmin, y)), project((xmax, y))
        draw.line([a, b], fill=(220, 225, 230), width=1)
        draw.text((a[0] - 35, a[1] - 9), str(y), font=font, fill="black")
    for triangle in miner:
        draw.polygon([project(p) for p in triangle], fill=(186, 192, 199, 70))
    for triangle in panels:
        draw.polygon([project(p) for p in triangle], fill=(247, 167, 82, 150),
                     outline=(184, 92, 22, 150))
    for hull in collision:
        for triangle in hull:
            points = [project(p) for p in triangle]
            draw.line(points + points[:1], fill=(18, 107, 209, 210), width=1)
    draw.text((size[0] - 75, size[1] - 30), "X, m", font=font, fill="black")
    draw.text((10, 5), "Y, m", font=font, fill="black")
    return image


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    miner_path = MINING / "mining_with_panels.cmp"
    panels_path = MINING / "mining_panels.3db"
    miner, miner_groups = audit.read_model(miner_path, {"aliases": {}}, {})
    panels, panel_groups = audit.read_model(panels_path, {"aliases": {}}, {})
    miner_triangles = np.concatenate([g["corners"][..., :3] for g in miner_groups])
    panel_triangles = np.concatenate([g["corners"][..., :3] for g in panel_groups])

    # Front projection X/Y is identical for either HpRoot in this CMP:
    # both have identity rotation and differ only in Z (0 versus -1.5 m).
    root_id = audit.m.crc("Root")
    names = {root_id: "Root"}
    names.update({audit.m.crc(j["name"]): j["name"] for j in miner["constructs"]})
    transforms = audit.matrices(miner["constructs"])
    collision = []
    root_hardpoints = []
    for part, chunks in sur_parts(miner_path.with_suffix(".sur").read_bytes()):
        if part == root_id:
            for tag, blob in chunks:
                if tag == b"hpid":
                    root_hardpoints = list(struct.unpack("<" + "I" * (len(blob) // 4), blob))
        # Root aggregates the fixed hull. !fxd children have their own bodies.
        if part != root_id and not any(tag == b"!fxd" for tag, blob in chunks):
            continue
        rotation, origin = transforms[names[part].lower()]
        for tag, blob in chunks:
            if tag == b"surf":
                for client, triangles in read_hulls(blob):
                    collision.append(triangles @ rotation.T + origin)

    # AABB exclusion is conclusive here: even the enclosing boxes of every
    # active body miss the lower side panels. It is not a general contact test.
    side_hulls = []
    for hull in collision:
        low, high = np.array(bounds(hull))
        if high[0] >= 65 and low[0] <= 96:
            side_hulls.append(hull)
    side_collision = np.concatenate(side_hulls)
    panel_points = panel_triangles.reshape(-1, 3)
    side_points = panel_points[panel_points[:, 0] >= 65]

    sources = [miner_path, miner_path.with_suffix(".sur"), panels_path,
               MINING / "mining_panel.sur", MINING / "mining_cargo.3db",
               DATA / "EQUIPMENT/select_equip.ini", DATA / "SOLAR/loadouts.ini",
               DATA / "UNIVERSE/SYSTEMS_MOD/KU_TAGAKI/ku_tgk.ini"]
    report = {
        "sources": {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in sources},
        "panel_triangles": len(panel_triangles),
        "panel_local_bounds": bounds(panel_triangles),
        "panel_sur_exists": panels_path.with_suffix(".sur").exists(),
        "cargo_depot_sur_exists": (MINING / "mining_cargo.sur").exists(),
        "miner_root_contains_hproot_collision": audit.m.crc("HpRoot") in root_hardpoints,
        "side_panel_x_range": [65, 96],
        "side_panel_min_y": float(side_points[:, 1].min()),
        "side_parent_collision_min_y": float(side_collision[..., 1].min()),
        "singular_panel_sur_is_miner_sur": (MINING / "mining_panel.sur").read_bytes()
                                             == miner_path.with_suffix(".sur").read_bytes(),
        "projection": "X/Y; independent of the duplicate HpRoot Z placement",
        "scope": "Installed assets and source-code fallback; no live-game contact test",
    }
    (OUT / "panel_summary.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    image = Image.new("RGB", (1600, 880), "white")
    image.paste(draw_view((1050, 650), (-103, 103, -68, 42),
                         miner_triangles, panel_triangles, collision), (0, 115))
    image.paste(draw_view((500, 650), (62, 100, -66, 8),
                         miner_triangles, panel_triangles, collision), (1080, 115))
    draw = ImageDraw.Draw(image)
    title = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 30)
    label = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 23)
    draw.text((25, 20), "Installed geometry audit - front projection (X/Y)", font=title, fill="black")
    draw.text((25, 80), "Miner and both attached side panels", font=label, fill="black")
    draw.text((1090, 80), "Right panel close-up", font=label, fill="black")
    draw.text((25, 780), "Grey: miner mesh     Orange: attached mining_panels.3db     Blue: miner SUR", font=label, fill="black")
    draw.text((25, 820), "At X = 65..96 m: collision ends at Y = -9.99 m; visible panel reaches -61.77 m.", font=label, fill="black")
    image.save(OUT / "panel_collision.png")
    print(json.dumps({key: value for key, value in report.items() if key != "sources"}, indent=2))


if __name__ == "__main__":
    main()
