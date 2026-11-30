"""Exercise multi-field production client/server and audit installed Ku Tagaki data."""
import hashlib
import json
from pathlib import Path
import check_asteroid_handoff as server
import check_asteroid_performance as client

ROOT=server.ROOT
OUT=ROOT/'out/graphics_settings/nebula_asteroid_mesh/handoff/ku_tgk'
SOURCES=['src/include/procedural_asteroids.h','src/include/procedural_asteroid_replica.h',
 'src/Server/server_asteroid_fields.cpp','src/Server/server_procedural_asteroids.inl',
 'src/freelancer/Client/procedural_asteroid_client.cpp','src/freelancer/Client/procedural_asteroid_client.h',
 'src/freelancer/Client/procedural_asteroid_mesh.inl','src/freelancer/Client/far_rocks.cpp',
 'src/freelancer/Client/space_scene_obj_draw.cpp',
 'tools/nebula_control/check_asteroid_fields.py','tools/nebula_control/check_asteroid_handoff.py',
 'tools/nebula_control/check_asteroid_handoff.cpp','tools/nebula_control/check_asteroid_performance.py',
 'tools/nebula_control/check_asteroid_performance.cpp','tools/nebula_control/asteroid_multifield_client.inl',
 'tools/nebula_control/asteroid_multifield_server.inl']
def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def main():
 OUT.mkdir(parents=True,exist_ok=True)
 sources={p:digest(ROOT/p) for p in SOURCES}
 server.OUT=client.OUT=OUT
 server.main();client.main()
 assert sources=={p:digest(ROOT/p) for p in SOURCES}
 (OUT/'checks.json').write_text(json.dumps({'passed':True,'game_launched':False,'sources':sources},indent=2))
if __name__=='__main__':main()
