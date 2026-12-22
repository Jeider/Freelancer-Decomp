"""Verify the prison skin binding with and without a second texture."""
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

from build_asf_hq import compiler_env

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / 'tools'))
from generate_station_lods import read_tree, child, crc

game = Path(sys.argv[1]) if len(sys.argv) > 1 else Path('D:/Games/FL_MOD')
solar = game / 'DATA/SOLAR'
model = read_tree((solar / 'DOCKABLE/prison_lod.cmp').read_bytes())[1][0]
library = read_tree((solar / 'Solar_mat_dockable01.mat').read_bytes())[1][0]
skin = child(child(library, 'Material library'), 'detailmap_skin')
fields = {node.name.lower(): node.blob.rstrip(b'\0') for node in skin.children}
assert fields['type'] == b'DcDtBt' and 'bt_name' not in fields
base = child(child(library, 'Texture library'), fields['dt_name'].decode('ascii'))
assert child(base, 'MIPS').blob.startswith(b'DDS ')
assert b'name = ^detailmap_.* = BtDetailMapMaterial' in (game / 'bin/dacom.ini').read_bytes()

triangles = {}
for mesh in child(model, 'VMeshLibrary').children:
    data = child(mesh, 'VMeshData').blob
    groups = struct.unpack_from('<H', data, 8)[0]
    for i in range(groups):
        material, first, last, count, _ = struct.unpack_from('<I4H', data, 16 + 12 * i)
        if material == crc(skin.name):
            triangles[mesh.name.split('.lod')[-1]] = count // 3
assert len(triangles) == 4 and all(triangles.values())
print('PASS', skin.name, base.name, triangles)

source = (root / 'src/Shading/Material.cpp').read_text(encoding='utf-8-sig')
tables = source[source.index('static const unsigned long GBindTable_06ed1484'):]
tables = tables[:tables.index(';', tables.index('GBindTable_06ed1514')) + 1]
binding = source[source.index('static void BindDetailTexture('):source.index('static void BindMaterialAndContext(')]
method = source[source.index('void FMaterial::BindBtDetailTables('):source.index('GENRESULT DACOM_API FMaterial::Bind(')]
stub = r'''
#include <cassert>
#include <cstdio>
enum { D3DTSS_TEXCOORDINDEX=11, D3DTSS_ADDRESSU=13, D3DTSS_ADDRESSV=14 };
using D3DRENDERSTATETYPE=unsigned long;
struct FTexBlock { unsigned long Handle, Flags, AddressU, AddressV; };
struct IRenderPipeline {
    void* texture[3]={};
    unsigned long op[3]={};
    void SetRenderState(unsigned long,unsigned long) {}
    void SetTextureStageTexture(int stage,void* handle) { texture[stage]=handle; }
    void SetTextureStageState(int stage,unsigned long state,unsigned long value) {
        if(state==1) op[stage]=value;
    }
};
void BindMaterialAndContext(IRenderPipeline*,float*,void*) {}
struct FMaterial {
    IRenderPipeline* Pipeline;
    float DiffuseR=1;
    FTexBlock TexBlocks[2]={{17},{23}};
    unsigned TexCount=2;
    bool bSecondaryTextureVerified=true;
    void BindBtDetailTables(void*);
};
'''
cases = r'''
int main() {
    IRenderPipeline pipe;
    FMaterial mat{&pipe};
    for (unsigned handle : {23u,0u,23u}) {
        mat.TexBlocks[1].Handle=handle;
        mat.BindBtDetailTables(nullptr);
        assert(pipe.texture[0]==(void*)17 && pipe.op[0]==4);
        if (handle) assert(pipe.texture[1]==(void*)23 && pipe.op[1]==5 && pipe.op[2]==1);
        else assert(pipe.op[1]==1);
    }
    mat.bSecondaryTextureVerified=false;
    mat.BindBtDetailTables(nullptr);
    assert(pipe.op[1]==1);
    mat.bSecondaryTextureVerified=true;
    mat.TexCount=1;
    mat.BindBtDetailTables(nullptr);
    assert(pipe.op[1]==1);
    puts("PASS BtDetail: present, absent after detail, restored, disabled, single texture");
}
'''
vc, env = compiler_env()
with tempfile.TemporaryDirectory(dir=root / 'src/obj') as tmp:
    cpp = Path(tmp) / 'prison.cpp'
    cpp.write_text('#include <initializer_list>\n' + stub + tables + binding + method + cases)
    subprocess.run([vc / 'cl.exe', '/nologo', '/std:c++17', '/EHsc', '/MT', cpp],
                   env=env, cwd=tmp, check=True)
    subprocess.run([Path(tmp) / 'prison.exe'], cwd=tmp, check=True)
