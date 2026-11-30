# Blender-исходники в сфокусированном архиве

28 ноября 2026. Результаты: только корабли ship_design, Хасслер и оригинальные сгенерированные арты.
Текстуры упакованы. Внутри корабельных сцен Text-блок ARCHIVE_authoring_controls.json хранит
поздние ручные HP, Cmpnd и Animation; ARCHIVE_provenance.json — источник и статус.
Поздние HP могут быть новее объектов сцены: перед игровым экспортом их надо согласовать.
Все выбранные копии повторно открыты: геометрия, UV, нормали, веса и rig сохранены;
внешних текстурных зависимостей нет. Для корабельных сцен также сверены
ключи анимации и пиксели используемых текстур. Проверка Хасслера отдельно охватывает
геометрию, UV, веса и rig.

| Модель | Архивная копия | SHA256 |
|---|---|---|
| rh_pir_fighter / main | [D:\work\Freelancer-Decomp\assets\design\files\out\ship_design\source_preservation\blender\rh_pir_fighter.blend](D:/work/Freelancer-Decomp/assets/design/files/out/ship_design/source_preservation/blender/rh_pir_fighter.blend) | `a110acfa0794dce059df0945ee5ce23a9a5daf89e9e23209bed8c7efc144b6ca` |
| rh_pir_freighter / main | [D:\work\Freelancer-Decomp\assets\design\files\out\ship_design\source_preservation\blender\rh_pir_freighter.blend](D:/work/Freelancer-Decomp/assets/design/files/out/ship_design/source_preservation/blender/rh_pir_freighter.blend) | `087401a5d2fa01c88d2ef548242fbb0bcdc6434260cb9ae38acb99a7214de12a` |
| rh_pir_elite / main | [D:\work\Freelancer-Decomp\assets\design\files\out\ship_design\source_preservation\blender\rh_pir_elite.blend](D:/work/Freelancer-Decomp/assets/design/files/out/ship_design/source_preservation/blender/rh_pir_elite.blend) | `2c9630d38f49d188ac072a5e5dd94e0abf968b74e5658ffd9b144ffda3d7729a` |
| bw_pir_elite / main | [D:\work\Freelancer-Decomp\assets\design\files\out\ship_design\source_preservation\blender\bw_pir_elite.blend](D:/work/Freelancer-Decomp/assets/design/files/out/ship_design/source_preservation/blender/bw_pir_elite.blend) | `abd8a48714c352b8df25548b3c5b864d5de0c18fef96e58c9b65cce02d43a6e5` |
| bw_pir_fighter / main | [D:\work\Freelancer-Decomp\assets\design\files\out\ship_design\source_preservation\blender\bw_pir_fighter.blend](D:/work/Freelancer-Decomp/assets/design/files/out/ship_design/source_preservation/blender/bw_pir_fighter.blend) | `d4424e156afdb18ad50175d6bcb150acdbf6155db8c42987c59f066dee0d26fb` |
| bw_pir_elite2 / main | [D:\work\Freelancer-Decomp\assets\design\files\out\ship_design\source_preservation\blender\bw_pir_elite2.blend](D:/work/Freelancer-Decomp/assets/design/files/out/ship_design/source_preservation/blender/bw_pir_elite2.blend) | `713654f877e9fbdb946c6d9507e84ed35d96d6145146d84a05358b402e0a684c` |
| rh_pir_freighter / damage_lods | [D:\work\Freelancer-Decomp\assets\design\files\out\ship_design\source_preservation\blender\rh_pir_freighter_damage_lods.blend](D:/work/Freelancer-Decomp/assets/design/files/out/ship_design/source_preservation/blender/rh_pir_freighter_damage_lods.blend) | `bd0ec4634633bf459652fe9a2591fbe600f4212dd9c24a1d7d9d59f834d2eb80` |
| bw_pir_freighter / main | [D:\work\Freelancer-Decomp\assets\design\files\out\ship_design\source_preservation\blender\bw_pir_freighter.blend](D:/work/Freelancer-Decomp/assets/design/files/out/ship_design/source_preservation/blender/bw_pir_freighter.blend) | `088705dc9cae5eda5d5c489a24c58032cdb35e2f99c77480eec1b50e63ec3b02` |
| hassler_body / main | [D:\work\Freelancer-Decomp\assets\design\files\out\character_rounding\hassler\archive_source\hassler_body.blend](D:/work/Freelancer-Decomp/assets/design/files/out/character_rounding/hassler/archive_source/hassler_body.blend) | `6821f4b706add9dedf382aa2aecbaa3708a389458971de20dcff49a0c9041e75` |

Рабочие оригиналы и их хеши остаются в retained_models.json и Text-блоках Blender.
У RH freighter дополнительная damage_lods сцена хранит геометрию разрушений/LOD, которой нет
в последней сцене целого корпуса hold_repair. BW ELITE2 сохранён как финальный исходник
bw_pir_vheavy_fighter с тремя LOD и разрушениями; установлен в DATA по отдельному запросу пользователя.
Higa — неудачный эксперимент; результаты исключены, опыт сохранён.
