"""Exercise the M08 pilot name draw and reservation code without starting the game."""
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/nebula_control'))
from build_asf_hq import compiler_env


def main():
    source = (ROOT / 'src/Content/FactionProps.cpp').read_text(encoding='utf-8-sig')
    code = '#include "FactionProps.h"\n#include <cassert>\n#include <cstdio>\n'
    for signature in (
        'int FactionRandIndex(', 'std::vector<FFactionNamePairUse>::iterator FindPairUse(',
        'void AddPairUse(', 'bool ReleasePairUse(', 'FFactionNameList::FFactionNameList(',
        'int FFactionNameList::GetName(', 'bool FFactionNameList::IsEmpty(',
        'FFactionNames::FFactionNames(', 'bool FFactionNames::PickPilotName(',
    ):
        start = source.index(signature)
        indent = source[source.rindex('\n', 0, start) + 1:start]
        end = source.index('\n' + indent + '}', start)
        code += source[start:end + len(indent) + 2] + '\n'
    code += r'''
int main()
{
    FFactionNames names;
    names.MaleFirstNames.Ranges.push_back({229609, 229609});
    names.MaleFirstNames.Count = 1;
    names.LastNames.Ranges.push_back({229608, 229608});
    names.LastNames.Count = 1;
    int first, last;
    for (int i = 0; i < 12; ++i)
    {
        bool fresh = names.PickPilotName(&first, &last, 2, true);
        assert(first == 229609 && last == 229608 && fresh == (i == 0));
        assert(names.PilotNameUses.size() == 1 && names.PilotNameUses[0].UseCount == i + 1);
    }
    for (int i = 0; i < 12; ++i)
        assert(ReleasePairUse(&names.PilotNameUses, first, last, nullptr));
    assert(names.PilotNameUses.empty());
    puts("PASS M08 core_fighter1..12 with gender 2 and one fc_uk_grp name, including release");

    names.FemaleFirstNames.Ranges.push_back({100, 100});
    names.FemaleFirstNames.Count = 1;
    assert(names.PickPilotName(&first, &last, 1, false) && first == 229609);
    assert(names.PickPilotName(&first, &last, 2, false) && first == 100);
    names.MaleFirstNames = FFactionNameList();
    assert(names.PickPilotName(&first, &last, 1, false) && first == 100);
    names.FemaleFirstNames = FFactionNameList();
    names.PickPilotName(nullptr, &last, 2, false);
    assert(last == 229608);
    assert(!names.PickPilotName(&first, &last, 2, true) && first == 0 && last == 0);
    names.LastNames = FFactionNameList();
    assert(!names.PickPilotName(nullptr, &last, 1, true) && last == 0);
    assert(names.PilotNameUses.empty());
    puts("PASS normal selection, reverse fallback, surname only and missing name lists");
}
'''
    compiler, env = compiler_env()
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder)
        (path / 'check.cpp').write_text(code, encoding='utf-8')
        subprocess.run([compiler / 'cl.exe', '/nologo', '/EHsc', '/std:c++17', '/utf-8',
                        '/D_ITERATOR_DEBUG_LEVEL=1', '/I' + str(ROOT / 'src/include'),
                        '/I' + str(ROOT / 'src/Content'), 'check.cpp'], cwd=path, env=env, check=True)
        subprocess.run([path / 'check.exe'], cwd=path, env=env, check=True)


if __name__ == '__main__':
    main()
