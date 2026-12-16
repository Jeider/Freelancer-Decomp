"""Write a standalone comparison of the installed Insane and the recut mesh."""
import base64
import io
import json

import numpy as np
from PIL import Image

from ice_insane_study import OUT, MAT, a, sources, check_volume


def preview_texture():
    root = a.read_tree(MAT.read_bytes())[1][0]
    textures = a.child(root, "texture library")
    dds = a.child(a.child(textures, "ast_icecrystal2.tga"), "MIPS").blob
    image = Image.open(io.BytesIO(dds))
    assert image.size == (4096, 4096)
    buffer = io.BytesIO()
    image.convert("RGB").resize((1024, 1024), Image.Resampling.LANCZOS).save(buffer, "PNG")
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")


def section(xyz, uv, share):
    center = np.average(xyz.sum(1) / 4, axis=0, weights=np.linalg.det(xyz))
    vertices = np.concatenate((xyz.round(4), uv.round(6)), axis=2)
    return dict(center=center.round(4).tolist(), vertices=vertices.ravel().tolist(), share=share)


def main():
    old, hashes = sources()
    checks = json.loads((OUT / "checks.json").read_text("utf8"))
    assert hashes == checks["source_hashes"]
    study = json.loads((OUT / "study.json").read_text("utf8"))
    coords = np.array(study["vertices"])
    current = []
    for part in old:
        xyz = part[:, :, :3]
        share = round(100 * check_volume(xyz) / checks["old_volume"], 2)
        current.append(section(xyz, part[:, :, 6:8], share))
    proposed = [section(coords[p["faces"]], np.array(p["uv"]), p["share"]) for p in study["parts"]]
    data = dict(old=current, cut=proposed, texture=preview_texture())
    template = (OUT / "viewer.html").read_text("utf8")
    page = template.replace("/*STUDY*/null", json.dumps(data, separators=(",", ":")))
    (OUT / "index.html").write_text(page, encoding="utf8")


if __name__ == "__main__":
    main()
