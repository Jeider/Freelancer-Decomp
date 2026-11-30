"""Contain Blender caches and archive permanent design sources before/after work.

Example: python tools/blender_workspace.py --topic base_interiors
         --script tools/base_interiors/rheinland_inspect.py -- rh_depot_deck
"""
import argparse
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
BLENDER = Path('C:/Program Files/Blender Foundation/Blender 5.2/blender.exe')


def configure(topic):
    if not re.fullmatch(r'[a-z0-9_]+', topic):
        raise ValueError('Expected a single output topic name')
    cache = (ROOT / 'out' / topic / 'tool_cache/blender').resolve()
    if not cache.is_relative_to(ROOT / 'out'):
        raise ValueError('Blender cache escapes the output tree')
    cache.mkdir(parents=True, exist_ok=True)
    for variable, subfolder in (('XDG_CACHE_HOME', 'cache'),
                                ('OPTIX_CACHE_PATH', 'optix'),
                                ('CUDA_CACHE_PATH', 'cuda')):
        target = cache / subfolder
        target.mkdir(exist_ok=True)
        os.environ[variable] = str(target)
    os.chdir(cache)
    # The working directory is the main protection even when a thumbnail
    # backend misreads a path. Disable unnecessary .blend previews as well.
    bpy = sys.modules.get('bpy')
    if bpy is not None:
        prefs = bpy.context.preferences.filepaths
        prefs.save_version = 0
        prefs.file_preview_type = 'NONE'
    return cache


def configure_cycles_gpu(scene=None):
    """Prefer OptiX, then CUDA; never silently fall back to CPU rendering."""
    import bpy
    scene = scene or bpy.context.scene
    prefs = bpy.context.preferences.addons['cycles'].preferences
    errors = []
    for backend in ('OPTIX', 'CUDA'):
        try:
            prefs.compute_device_type = backend
            prefs.refresh_devices()
            devices = [d for d in prefs.devices if d.type == backend]
            if not devices:
                errors.append(backend + ': no devices')
                continue
            for device in prefs.devices:
                device.use = device.type == backend
            scene.render.engine = 'CYCLES'
            scene.cycles.device = 'GPU'
            result = dict(backend=backend, devices=[d.name for d in devices])
            print('CYCLES_GPU', result, flush=True)
            return result
        except (TypeError, RuntimeError) as exc:
            errors.append(backend + ': ' + str(exc))
    raise RuntimeError('No Cycles GPU available; CPU fallback requires an explicit decision: ' + '; '.join(errors))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--topic', required=True)
    parser.add_argument('--script', required=True, type=Path)
    parser.add_argument('script_args', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    script = args.script.resolve(strict=True)
    if not script.is_relative_to(ROOT / 'tools'):
        raise ValueError('Expected a script under the repository tools directory')
    from design_archive import Archive
    archive = Archive(ROOT)
    label = script.relative_to(ROOT).as_posix()
    # Preserve manual .blend/CMP edits before a generator can overwrite them.
    # Unknown topics must be registered, including image-only design work.
    archive.snapshot(topic=args.topic, fast=True, label='Before Blender: '+label)
    cache = configure(args.topic)
    bootstrap = ('import sys;sys.path.insert(0,' + repr(str(ROOT / 'tools')) +
                 ');from blender_workspace import configure;configure(' + repr(args.topic) + ')')
    extra = args.script_args[1:] if args.script_args[:1] == ['--'] else args.script_args
    command = [str(BLENDER), '--background', '--python-exit-code', '1',
               '--python-expr', bootstrap, '--python', str(script)]
    if extra:
        command += ['--', *extra]
    result = subprocess.run(command, cwd=cache, check=False).returncode
    # Failed jobs can leave valuable intermediate work too; label it accurately.
    archive.snapshot(topic=args.topic, fast=True, label=f'After Blender (exit {result}): '+label)
    return result


if __name__ == '__main__':
    raise SystemExit(main())
