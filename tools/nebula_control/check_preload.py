"""Exercise the client load path with the real density fields and a recording device."""
from pathlib import Path
import tempfile

from badlands import ROOT, base, function, run
import badlands


client = ROOT / 'src/freelancer/Client'
volume = (client / 'nebula_volume.cpp').read_text(encoding='utf-8-sig')
system = (client / 'star_sys.cpp').read_text(encoding='utf-8-sig')
enter = function(system, 'void StarSysEnter(unsigned SystemId)')
assert enter.index('StarSysLoadIni(') < enter.index('NebulaVolume::PrepareSystem()')
assert enter.index('NebulaVolume::PrepareSystem()') < enter.index('Warmup->WarmSceneCaches()')
assert enter.index('Warmup->WarmSceneCaches()') < enter.index('NebulaVolume::FinishSystemPreparation(')


def section(start, stop):
    a = volume.index(start)
    return volume[a:volume.index(stop, a)]


out = ROOT / 'out/graphics_settings/nebula_exterior/preload'
out.mkdir(parents=True, exist_ok=True)
badlands.OUT = out
compiler, env = base.compiler_env()
with tempfile.TemporaryDirectory(dir=out) as folder:
    temp = Path(folder)
    env['TEMP'] = env['TMP'] = folder
    code = section('    const char kNebulaVolumeShader[]', '    // Must match nebula_volume.hlsl')
    code += section('    const unsigned long kNoiseSize =', ';') + ';\n'
    code += section('    FRPExProgram* GRaymarchProgram', '    // MaxPixelShaderInstructionsExecuted')
    code += function(volume, 'float Clamp(float V, float Lo, float Hi)')
    code += section('    unsigned int Hash(unsigned int X)', '    void CoverageRemap(')
    code += section('    bool LoadBadlandsField(', '    bool QueryCaps(')
    code += function(volume, 'void NebulaVolume::PrepareApproach()')
    code += function(volume, 'std::future<NebulaVolume::FNoiseData> NebulaVolume::PrepareSystem()')
    code += function(volume, 'void NebulaVolume::FinishSystemPreparation(')
    (temp / 'preload.inl').write_text(code, encoding='utf-8')
    (temp / 'shaft_selection.inl').write_text(
        function(volume, 'float NebulaVolume::SunShaftStrength(') +
        function(volume, 'float NebulaVolume::SunHaloOpacity('))
    (temp / 'object_visibility.inl').write_text(
        function(volume, 'FRPExTexture* NebulaVolume::ObjectFadeVisibility('))
    for name in ('check_preload', 'badlands_shafts_lifetime'):
        exe = temp / (name + '.exe')
        run(name + '_compile', [
            compiler / 'cl.exe', '/nologo', '/EHsc', '/MT', '/O2', '/std:c++17', '/utf-8',
            '/D_CRT_SECURE_NO_WARNINGS', '/DNOMINMAX', '/I' + folder, '/I' + str(client),
            Path(__file__).with_name(name + '.cpp').resolve(),
            '/Fo' + str(temp / (name + '.obj')), '/Fe' + str(exe)], env)
        run(name, [exe], env)
