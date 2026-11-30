"""Build checked RP9/client relief transition, preserving installed exports."""
import subprocess,sys
import check_asteroid_material as check
import build_decor as build

if __name__=='__main__':
    subprocess.run([sys.executable,'-B','tools/check_features.py','--data','D:/Games/FL_MOD/DATA'],cwd=check.ROOT,check=True)
    build.ROOT,build.OUT,build.BUILD=check.ROOT,check.OUT,check.BUILD
    build.check=check
    build.main()
