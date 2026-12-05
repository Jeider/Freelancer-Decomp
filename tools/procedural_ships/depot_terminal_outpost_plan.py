"""Read native outpost details and calculate six-per-side cargo layouts, offline."""
import hashlib
import json
import shutil
from pathlib import Path

import numpy as np

import style_audit as source
import full_ship_audit as audit
import bw_family_audit as layout


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out/ship_design/depot_terminal/analysis/outpost_six_bays'


def main():
    assert shutil.disk_usage(ROOT).free > 2*1024**3
    OUT.mkdir(parents=True, exist_ok=True)
    path = source.DATA / 'solar/dockable/trading_outpost_lod.cmp'
    mats = source.material_table([path, source.DATA/'solar/solar_mat_dockable02.mat',
                                 source.DATA/'fx/envmapbasic.mat'])
    record, scene = audit.read_model(path, {'aliases': {}}, {})
    assert record['sha256'] == '2a1c6b4d114566735ed507fcc05779ba45a6fb64706633548825059f76fbc6a4'
    gate = [g for g in scene if g['part'].startswith('dock1_lod')]
    center, radius = layout.frame(gate)
    source.render(gate,mats,center,radius,(0,0,-1),720,'texture').save(OUT/'native_dock_1.png')
    source.render(scene,mats,center,35.,(0,0,-1),720,'texture').save(OUT/'native_dock_1_context.png')
    # Camera crop of unchanged native geometry, not an edited concept image.
    source.render(scene,mats,np.array([0.,92.,0.]),100.,(.5,.2,-1.3),820,'texture').save(OUT/'native_upper_tower.png')
    numbers = next(m for m in mats.values() if m['texture'].strip().lower() == 'stanums_256.tga')
    numbers['image'].save(OUT/'native_stanums_256.png')

    cargo_path = source.DATA/'equipment/models/commodities/crates_old/pod_rawmats.3db'
    cargo_record, cargo_scene = audit.read_model(cargo_path,{'aliases':{}},{})
    box = layout.bounds(cargo_scene)
    width,height,length = box['dimensions']
    gap = 2.5
    rim = 4.
    forebody = 24.
    aft = 12.
    core_width = 110.
    variants=[]
    for ident, middle_gap, depth in [('DT05',gap,14.),('DT06',10.,18.)]:
        cursor=forebody+rim
        wells=[]
        for i in range(6):
            wells.append(dict(index=i+1,z_min=cursor,z_max=cursor+width))
            cursor += width
            if i<5: cursor += middle_gap if i==2 else gap
        row_length=cursor+rim-forebody
        ceiling=-3.
        floor=-depth
        seated_top=floor+height
        inward_travel=length+2.
        # Local X=0 is the inner edge of the opening; covered core is X<0.
        hidden_box_x=[-inward_travel,length-inward_travel]
        assert seated_top < ceiling
        assert hidden_box_x[1] < 0
        assert all(wells[i+1]['z_min'] >= wells[i]['z_max'] for i in range(5))
        assert wells[0]['z_min'] >= forebody
        variants.append(dict(id=ident,slots_per_side=6,total_slots=12,
            opening_size_local=[length,width],depth_below_deck=depth,
            container_height=height,container_top_when_seated=seated_top,
            covered_channel_ceiling=ceiling,channel_headroom=ceiling-seated_top,
            internal_translation=inward_travel,hidden_box_x=hidden_box_x,
            wells=wells,normal_separator=gap,central_separator=middle_gap,
            end_margin=rim,row_length=row_length,front_ship_dock_reservation=forebody,
            aft_service_margin=aft,overall_depth=forebody+row_length+aft,
            core_width=core_width,overall_width=core_width+2*(length+4.),
            terminal_thickness=depth+2.,source_gate_scale=1.))
    result=dict(source_outpost_sha256=record['sha256'],source_cargo_sha256=cargo_record['sha256'],
        source_materials_sha256={str(source.DATA/p):hashlib.sha256((source.DATA/p).read_bytes()).hexdigest()
            for p in ('solar/solar_mat_dockable02.mat','fx/envmapbasic.mat')},
        source_first_panel_part=gate[0]['part'],source_first_panel_bounds=layout.bounds(gate),
        first_panel_bounds_are_not_aperture_dimensions=True,
        texture='stanums_256.tga',first_panel_uv=[dict(material=mats[g['material']]['name'],
            min=g['corners'][...,6:8].reshape(-1,2).min(0).tolist(),
            max=g['corners'][...,6:8].reshape(-1,2).max(0).tolist())
            for g in gate if mats[g['material']]['texture'].strip().lower()=='stanums_256.tga'],
        variants=variants,
        assumptions=['Widths/depths are trial dimensions, not a finished model.',
                     'Original ship docking aperture remains scale 1; whole hull is not uniformly scaled.',
                     'Six wells per side are mandatory; divider sizes and body dimensions are design choices.',
                     'Cargo is lowered, then translated under an opaque roof before being removed.',
                     'Numerical box envelope checks only, no mesh/SUR or runtime validation.'])
    (OUT/'layout_dimensions.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
    assert hashlib.sha256(path.read_bytes()).hexdigest()==record['sha256']
    assert hashlib.sha256(cargo_path.read_bytes()).hexdigest()==cargo_record['sha256']
    print(json.dumps(dict(output=str(OUT),variants=variants)))


if __name__ == '__main__':
    main()
