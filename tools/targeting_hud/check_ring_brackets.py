"""Check ordinary HUD brackets for all three ring variants, without running the game."""
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/nebula_control'))
from build_asf_hq import compiler_env

CLIENT = ROOT / 'src/freelancer/Client'
SOURCE = (CLIENT / 'hud_targetable_objects.cpp').read_text(encoding='utf-8')
HEADER = (CLIENT / 'hud_targetable_objects.h').read_text(encoding='utf-8')


def section(start, end, source=SOURCE):
    a = source.index(start)
    return source[a:source.index(end, a)] + '\n'


stub = r'''
#include <cassert>
#include <cmath>
#include <cstdio>
#include <initializer_list>
struct Vector {float x, y, z;};
'''
project = r'''
float Project(double Distance, float Radius) {
    float size;
    float* OutScreenRadius=&size;
''' + section('    double const Scale = Distance /', '    return true;') + r'''
    return size;
}
'''
selected = r'''
void CheckSelected(FHudContactRecord* Record, float frame) {
    unsigned TypeBits=Record->TypeFlags;
    float SelectPulse=0.1f;
    auto PlayOrRewindUiSoundSlot=[](int){};
    auto GetClientFrameTimeCapped=[frame](){return double(frame)-0.1;};
''' + section('    float Scale = static_cast<float>(\n        1.0 - (1.0 - static_cast<double>(Record->ScreenRadius)',
              '    // 0x004ef21d') + r'''
    float pulse = std::fmin(1.0f, frame/0.3f);
    assert(TypeBits==0x80 && Scale>0 && Scale<=1);
    assert(std::fabs(CornerX-.08f*pulse)<.00001f);
    assert(std::fabs(CornerY-.05f*pulse)<.00001f);
    assert(std::fabs(HatX-.091f*pulse)<.00001f);
    assert(HatY==0 && HatZ==0 && CornerZ==0);
}
'''
checks = r'''
int main() {
    static_assert(sizeof(FHudContactRecord)==0x34);
    for(float radius : {486.9054f,486.9054f,495.3247f}) {
        for(int distance : {250,750,1000,1500,2000,3000,5000,10000}) {
            FHudContactRecord r={};
            r.TypeFlags=0x80;
            r.Screen={800,450,0};
            r.ScreenRadius=Project(distance,radius);
            assert(r.ScreenRadius>=10 && r.ScreenRadius<=100);
            if(distance<=1000)assert(r.ScreenRadius==100);
            if(distance==2000)assert(std::fabs(r.ScreenRadius-(10+radius/10))<.001f);
            int edge=int(r.ScreenRadius);
            assert(CursorInBracket(r.Screen,r.ScreenRadius,800+edge,450-edge));
            assert(!CursorInBracket(r.Screen,r.ScreenRadius,801+edge,450));
            CheckSelected(&r,.15f);
            CheckSelected(&r,.4f);
        }
    }
    puts("PASS ordinary reticle, pulse and picking for three ring profiles at eight distances");
}
'''


def main():
    code = stub + section('struct FHudContactRecord\n', 'static_assert(', HEADER)
    code += section('constexpr float kProjectScaleMul', '// The inlined') + project
    code += section('bool CursorInBracket(', '\n}') + selected + checks
    compiler, env = compiler_env()
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        (work/'check.cpp').write_text(code, encoding='utf-8')
        subprocess.run([compiler/'cl.exe', '/nologo', '/std:c++17', '/EHsc', '/W4', '/WX',
                        'check.cpp'], cwd=work, env=env, check=True)
        subprocess.run([work/'check.exe'], cwd=work, check=True)


if __name__ == '__main__':
    main()
