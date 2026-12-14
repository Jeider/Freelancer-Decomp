"""Use the Walker build and verification procedure for the Lines density field."""
import sys

import walker_integrator as test
from walker_integrator import ROOT, SHADER, job

OUT = ROOT / 'out/graphics_settings/nebula_badlands/integrator'
for module in (test, test.flight, test.walker, test.bench, job, job.abi, job.base, job.hidden):
    module.OUT, module.BUILD = OUT, OUT / 'build'
test.FOUR = SHADER.with_name('nebula_badlands_four.hlsl')
test.FILES = (SHADER, test.FOUR, *test.BINARIES)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    action = sys.argv[1]
    OUT.mkdir(parents=True, exist_ok=True)
    job.hidden.run_hidden(action, __file__)
    if action == 'compare':
        from lines_performance import badlands_frames
        test.compare('timings', badlands_frames)
    elif action == 'build':
        test.build()
    elif action == 'objects':
        test.objects()
    elif action == 'install':
        test.install()
    elif action == 'verify':
        test.verify()
    else:
        raise SystemExit('Expected build, compare, objects, install or verify')
