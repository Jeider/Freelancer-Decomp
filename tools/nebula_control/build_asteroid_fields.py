"""Build the multi-field client/server with installed export ordinals preserved."""
import json
import re
import subprocess
import sys
import check_asteroid_fields as check

ROOT,OUT=check.ROOT,check.OUT
BUILD=OUT/'build'
FILES=('Server.dll','Server.pdb','freelancer.exe','freelancer.pdb')
sys.path.insert(0,str(ROOT/'tools/shader_startup'))
import install_animation as base

def main():
    sources={n:base.digest(ROOT/n) for n in check.SOURCES}
    subprocess.run([sys.executable,'-B','tools/check_features.py','--data',str(base.GAME.parent/'DATA')],cwd=ROOT,check=True)
    subprocess.run([sys.executable,'-B','tools/shader_startup/build.py','--client-only','--server','--build-dir',str(BUILD)],cwd=ROOT,check=True)
    compiler,env=base.compiler_env()
    def exports(path):
        s=subprocess.check_output([str(compiler/'dumpbin.exe'),'/exports',str(path)],env=env,text=True)
        return {name:int(ordinal) for ordinal,name in re.findall(r'^\s+(\d+)\s+[0-9A-F]+\s+(?:[0-9A-F]+\s+)?(\S+)',s,re.M)}
    records={}
    for project,name in [('Server','Server.dll'),('freelancer','freelancer.exe')]:
        installed=base.GAME/name;target=BUILD/'bin'/name
        original,current=exports(installed),exports(target);assert original.keys()<=current.keys()
        pinned=dict(original)
        for item in sorted(current.keys()-original.keys()):pinned[item]=max(pinned.values())+1
        definition=BUILD/(project+'_exports.def')
        definition.write_text('EXPORTS\n'+''.join(f'    {k} @{v}\n' for k,v in pinned.items()))
        lines=(BUILD/'obj'/project/(project+'.tlog/link.command.1.tlog')).read_text(encoding='utf-16').splitlines()
        assert sum(x.startswith('^') for x in lines)==1
        command='\n'.join(lines[1:]);assert '/DEF:' not in command.upper()
        response=BUILD/(project+'_exports.rsp');response.write_text(command+f'\n/DEF:"{definition}"\n',encoding='utf-8')
        with (BUILD/(project+'_exports.log')).open('wb') as log:
            r=subprocess.run([str(compiler/'link.exe'),'@'+str(response)],cwd=ROOT/'src'/project,env=env,stdout=log,stderr=subprocess.STDOUT)
        r.check_returncode();assert exports(target)==pinned
        records[name]={'before':base.digest(installed),'preserved':len(original),'added':len(pinned)-len(original)}
    assert sources=={n:base.digest(ROOT/n) for n in sources}
    (OUT/'build.json').write_text(json.dumps({'sources':sources,'exports':records,'binaries':{n:base.digest(BUILD/'bin'/n) for n in FILES}},indent=2))
    print('PASS client/server exports and source/build hashes')
if __name__=='__main__':main()
