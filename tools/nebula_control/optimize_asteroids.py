"""Measure and optimize asteroid bookkeeping and persistent placement updates."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
sys.stdout.reconfigure(encoding='utf-8')

import band_lod2 as job

OUT = job.ROOT / 'out/graphics_settings/nebula_asteroid_mesh/lod/decor/optimization'
job.configure(OUT)
job.band.SOURCES += ('src/freelancer/Client/procedural_asteroid_client.cpp',
                     'src/freelancer/Client/asteroid_placement_updates.inl',
                     'src/freelancer/Client/procedural_asteroid_client.h',
                     'tools/nebula_control/check_asteroid_performance.py',
                     'tools/nebula_control/asteroid_multifield_client.inl',
                     'tools/nebula_control/optimize_asteroids.py')


def baseline():
    archive = OUT / 'baseline'
    assert not (archive / 'sources.json').exists(), 'Keep the original baseline evidence'
    archive.mkdir(parents=True, exist_ok=True)
    paths = ('src/freelancer/Client/procedural_asteroid_client.cpp',
             'src/freelancer/Client/procedural_asteroid_mesh.inl',
             'tools/nebula_control/check_asteroid_performance.cpp',
             'tools/nebula_control/asteroid_multifield_client.inl')
    for name in paths:
        shutil.copy2(job.ROOT / name, archive / Path(name).name)
    import check_asteroid_performance as cpu
    cpu.OUT = archive
    cpu.main()
    (archive / 'sources.json').write_text(json.dumps(
        {name: hashlib.sha256((job.ROOT / name).read_bytes()).hexdigest() for name in paths}, indent=2))


if __name__ == '__main__':
    if len(sys.argv) == 2 and sys.argv[1] == 'baseline':
        job.band.hidden.run_hidden('baseline', __file__)
        baseline()
    else:
        job.main(__file__)
