"""Local working-source notes for the native loader fix and silhouette LOD."""
import json,struct
import bw_freighter_final as d
from bw_freighter_min_lod import OUT,ATLAS
from bw_freighter_final_record import append


def main():
    raw=(OUT/(ATLAS+'.dds')).read_bytes()
    assert raw[:4]==b'DDS ' and raw[84:88]==b'DXT1' and struct.unpack_from('<I',raw,28)[0]==12
    _,ns=d.tree(d.MAT)
    source={p.rsplit('/',1)[1]:n.blob.hex() for p,n in d.f.mesh.walk(ns)
        if '/material library/bw_pir_elite_b04_projection_lod/' in p.lower()}
    assert source['Type']==b'DcDt\0'.hex()
    fields=dict(source,Dt_name=(ATLAS+'.tga\0').encode().hex())
    d.prototype.native.dump(OUT/'atlas.json',dict(material=ATLAS,material_crc=d.f.mesh.crc(ATLAS),
        texture=ATLAS+'.tga',texture_payload='MIPS',fields_hex=fields,type='DcDt',Dc=[1,1,1],
        png_sha256=d.f.digest(OUT/(ATLAS+'.png')),dds_sha256=d.f.digest(OUT/(ATLAS+'.dds')),
        format='DXT1',width=2048,height=2048,mips=12,bytes=len(raw),
        target_shared_library=str(d.MAT),shared_library_unchanged=True,user_merge_required=True))
    d.prototype.native.dump(OUT/'authoring_controls.json',d.prototype.old.controls.extract(OUT/'bw_pir_freighter.cmp'))
    marker='## BF28: native Part* и минимальный LOD — 3 декабря 2026'
    note=marker+f'''

Пользователь показал пропавшую верхнюю часть и отдельно отклонил 7539 треугольников
последнего LOD. План с силуэтной геометрией и запечённым атласом был упущен при
финализации: обычная decimation с сохранением нативных UV не выполняет этот план.

Исходник — установленный CMP `42c632850c65e4eaeae49da9e45a01cf2fae3dcfacd654d4c932f37eebb25673`.
Все 59 HP, пользовательские контрейлы, LOD0/LOD1, Cons/Animation и центровка сохранены.
Сначала проверены код EngBase::ParseCmpndChildren и G_NamePartStar=`Part*`.
Предыдущий экспорт ошибочно назвал три папки Cmpnd без Part_: crown и оба cargo_lift.
Настоящая установленная EngBase.dll в отдельном тесте не нашла эти три части и пять
связей. После переименования папок все части/родители найдены, Sc_launch extend и
Sc_open baydoor проигрываются. Semantic Object, имена HP и анимационных каналов не менялись.
Проверять лишь совпадение Cons с прежним прототипом было недостаточно: ошибка уже
содержалась в прототипе, а Python-читатель не повторял native фильтр имён папок.

Исправлены исходный setup_rig, финальный экспортёр и его проверка. Native-only CMP
содержит только эту коррекцию и свежую соль ресурсов; все три геометрических LOD точны.
Отдельный основной вариант дополнительно заменяет LOD2: **794 треугольника** вместо 7539
(сокращение 89,47%). Крылья — по 18 треугольников; main_engine — 26; crown — 144.
Панельные рамки, люверсы и ниши не моделируются: остаются профиль корпуса/горбов,
цельные крылья, простые двигатели с креплениями, кабина и движущиеся створки.
54 проекции текущей LOD0 сняты через OptiX RTX 5080, сведены в атлас 2048².
DDS DXT1, 12 mip, 2796344 байта проверен через GPU/D3DX harness.
Промежуточный вариант переворачивал низкие передние грани loft относительно общего
центра: исправлен обход граней по порядку кольца. Проверены виды спереди, сзади и
сбоку, включая одинаковый дальний масштаб; это офлайн-ревью, не игровой тест.

SUR, модели разрушений, настройки Pythonlancer и установленная игра на этом этапе
не менялись. Новый CMP использует материал `{ATLAS}`. В общий bw_pir_ships.mat
пользователь добавляет материал Type=DcDt, Dc=(1,1,1), Dt_name={ATLAS}.tga и Texture
library/{ATLAS}.tga/MIPS с подготовленным DDS. Отдельная MAT не создана.
До такого добавления вариант с атласом в игру не ставить. Native-only исправление
от нового материала не зависит. Точные значения и хеши находятся в atlas.json.

Рабочие файлы: [{OUT}]({OUT.as_posix()}). Новый редактируемый Blender сохраняется
рядом, со всеми прежними LOD/повреждениями и новой сценой LOD2. Архивный финал и
реестр выбранных архивных сцен не обновлялись; общий snapshot не выполнялся.
Следующий этап: пользовательское добавление атласа в общий MAT, проверка его
материала/пикселей, отдельное разрешение установки исправленного CMP и игровое ревью.
'''
    (OUT/'README.md').write_text('# BF28 — исправление сборки и силуэтный LOD\n\n'+note,encoding='utf8')
    for path in (d.ROOT/'docs/ru/ship_design/bw_freighter_final.md',d.ROOT/'docs/ru/ship_design/model_work_experience.md',
                 d.ROOT/'docs/ru/ship_design/model_review_lessons.md'):
        append(path,marker,note)
    append(d.ROOT/'AGENTS.md','BF28 native loader correction, 3 December 2026:', '''BF28 native loader correction, 3 December 2026: EngBase loads Cmpnd/Root and
Cmpnd/Part* only. Crown and cargo_lift folders without Part_ were skipped by the
game, despite passing Python-only geometry/animation checks. Check folder names
against the actual native loader; preserve semantic Object names and HP bindings.
Offline correction and 794-triangle silhouette LOD2 are in the final freighter's
lod_revision directory. User rejected 7539 triangles and modeled panel relief on
the last LOD: keep only major outlines and use a baked atlas. Native-only fixed
CMP remains usable without the atlas. The atlas CMP requires the user to add
bw_pir_freighter_projection_lod to the shared BW MAT; no separate MAT. These
corrections have not been installed or archived. Working Blender is saved locally.
''')
    print('WORKING NOTES AND ATLAS HANDOFF READY')


if __name__=='__main__':main()
