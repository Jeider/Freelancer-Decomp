"""Exercise the staged Pythonlancer object methods without generating DATA."""
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
PL=Path('D:/Games/FL_MOD/Assets/Pythonlancer')
OUT=ROOT/'out/cargo_loading/miner_cargo'
STAGE=OUT/'stage'
sys.path.insert(0,str(PL))


def main():
    import universe.content.main_objects as objects
    import universe.faction as factions
    for module,relative in [(objects,'universe/content/main_objects.py'),(factions,'universe/faction.py')]:
        path=STAGE/'Pythonlancer'/relative
        exec(compile(path.read_text(encoding='utf-8-sig'),str(path),'exec'),module.__dict__)
    miner=objects.RoidMiner.__new__(objects.RoidMiner)
    miner.get_position=lambda:(-8000,0,-30000)
    miner.get_inspace_nickname=lambda:'fixture_miner'
    satellites=miner.get_sattelites()
    assert len(satellites)==1 and 'nickname = fixture_miner_ast' in satellites[0]
    assert 'pos = -8000, 5, -30235' in satellites[0]
    assert 'mining_cargo' not in satellites[0]
    gas=objects.GasMinerOld.__new__(objects.GasMinerOld)
    assert gas.get_sattelites()==[]
    faction=factions.KusariMain.__new__(factions.KusariMain)
    faction.relations={}
    assert 'event = cargo_pod_destruction, -0.100000' in faction.get_empathy_content()
    faction.CARGO_POD_DESTRUCTION=-.27
    assert 'event = cargo_pod_destruction, -0.270000' in faction.get_empathy_content()
    print('PASS: actual ore/gas satellite generation and configurable faction empathy template')
    (OUT/'generation_checked.json').write_text(json.dumps(dict(status='passed',
        checks=['ore keeps asteroid only','gas has no child depot','per-faction cargo event template']),indent=2))


if __name__=='__main__':main()
