"""Render only the existing Eagle glazing mesh, without the surrounding cabin."""
import hashlib
import json

import cv_family_audit as cv


def main():
    audit = cv.OUT / 'normal/vheavy_fighter/source_audit.json'
    data = json.loads(audit.read_text(encoding='utf8'))
    source = cv.a.source.DATA / data['render_spec']['model']
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    assert digest == data['source_sha256']
    scene, materials, _ = cv.a.source.load(data['render_spec'])
    glass = [part for part in scene
             if 'glass' in materials[part['material']]['name'].lower()]
    assert glass
    center, radius = cv.layout.frame(glass)
    folder = cv.OUT / 'references/glazing_only'
    folder.mkdir(parents=True, exist_ok=True)
    cameras = [cv.b.CAMS[0], cv.b.CAMS[2], cv.b.CAMS[4]]
    views = [(name, cv.a.source.render(glass, materials, center, radius * 1.15,
                                      camera, 420, 'texture'))
             for camera, name in cameras]
    cv.layout.sheet(folder / 'native_glass.jpg', [views], 3,
                    'EAGLE / ONLY THE EXISTING GLASS SURFACE',
                    'Native mesh, unchanged shape and scale. No frame or hull included.', size=420)
    report = dict(source=str(source), source_sha256=digest,
                  triangles=sum(len(part['corners']) for part in glass),
                  bounds=cv.layout.bounds(glass), geometry_modified=False,
                  mode='software rendering of native mesh, not bitmap editing',
                  output=str(folder / 'native_glass.jpg'))
    cv.write(folder / 'reference.json', report)
    print(json.dumps(report))


if __name__ == '__main__':
    main()
