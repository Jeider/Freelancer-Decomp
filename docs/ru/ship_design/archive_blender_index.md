# Blender-исходники в сфокусированном архиве

**17 декабря 2026 года · четыре новых корабля, пять файлов.** Основные сцены соответствуют
установленным анимированным CMP. Для двух «Скатов» выбраны обычный cockpit_01 и пиратский
refit_02, для «Дикси» — LF47/09 с выступами носа. У `li_pir_elite` основная сцена совпадает
с ingame_02. Отдельная локальная копия ingame_03 с правкой решёток и палитрой e1bd0a45
хранит собственные привязки и остаётся вне игры. В список исключений Git добавлены четыре
основных файла. История предыдущих решений о составе архива приведена ниже.
Состав и проверка в [D:\work\Freelancer-Decomp\out\ship_design\source_preservation\current_results_20261217\ARCHIVE.md](D:/work/Freelancer-Decomp/out/ship_design/source_preservation/current_results_20261217/ARCHIVE.md).

**5 декабря 2026 — изменён только состав отслеживаемых файлов.** В Git остаются восемь
корабельных Blend из таблицы ниже. По последующему уточнению PNG-арты также исключены
из Git и сохранены локально, вместе с Хасслером, бинарной историей, снимками и описями.
Blend не перепаковывались;
приведённые ниже сведения об их содержимом и хешах относятся к прежним проверкам.

**3 декабря 2026 — актуальный выбор по просьбе «сохрани результаты по этим кораблям в архиве»:**
`rh_pir_fighter` с принятым и установленным HUD wire revision 01; `bw_pir_freighter`
с UV CMP08 и ручным HpMount `(0, −4.3, 0.5)`. Ссылки и хеши этих двух строк ниже
обновлены. У RH сохранены три LOD, повреждённые сборки, 55 HP и 299 редактируемых
рёбер wire; у BW — три LOD, пять повреждённых сборок и 59 HP. Текстуры упакованы,
native controls встроены. Остальные модели не перепаковывались. Старые версии
сохранены в истории; нижеследующая запись о первом бэкапе BW — история.

**3 декабря: по отдельной просьбе сохранён только bw_pir_freighter после исправления
crown/Part* и замены последнего LOD на 794 треугольника.** Актуальная строка ниже
ведёт на проверенный упакованный Blend размером 51 094 130 байт. Три LOD, пять
повреждённых сборок и 59 HP; другие сцены не перепаковывались.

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
| bh_freighter / main | [D:\work\Freelancer-Decomp\assets\design\files\out\ship_design\source_preservation\blender\bh_freighter.blend](D:/work/Freelancer-Decomp/assets/design/files/out/ship_design/source_preservation/blender/bh_freighter.blend) | `be47e1490eef15d4fa4c2e9b610fcb147a333e63ff34bb9df611d99aa69afa04` |
| bh_pir_freighter / main | [D:\work\Freelancer-Decomp\assets\design\files\out\ship_design\source_preservation\blender\bh_pir_freighter.blend](D:/work/Freelancer-Decomp/assets/design/files/out/ship_design/source_preservation/blender/bh_pir_freighter.blend) | `c0aa1a6a89d589f4f4dae631ede6390bbc4a29ea0abbfe825ca60b461320eaf1` |
| li_pir_freighter / main | [D:\work\Freelancer-Decomp\assets\design\files\out\ship_design\source_preservation\blender\li_pir_freighter.blend](D:/work/Freelancer-Decomp/assets/design/files/out/ship_design/source_preservation/blender/li_pir_freighter.blend) | `66f1f59b5d86c0a7a48dfde40a7511addcf080e39f7053d1496b2433f26eea88` |
| li_pir_elite / main | [D:\work\Freelancer-Decomp\assets\design\files\out\ship_design\source_preservation\blender\li_pir_elite.blend](D:/work/Freelancer-Decomp/assets/design/files/out/ship_design/source_preservation/blender/li_pir_elite.blend) | `4082f0496c56e7288110a478c3a65884a0532b377d171ac4e9d2fdbc0ca3f50b` |
| li_pir_elite / offline_ingame_03 | [D:\work\Freelancer-Decomp\assets\design\files\out\ship_design\source_preservation\blender\li_pir_elite_offline_ingame_03.blend](D:/work/Freelancer-Decomp/assets/design/files/out/ship_design/source_preservation/blender/li_pir_elite_offline_ingame_03.blend) | `a1d3c869225fca2dde6b26fd30b032e25daffdbefcd315cab2c854a8f72a354c` |
| rh_pir_fighter / main | [D:\work\Freelancer-Decomp\assets\design\files\out\ship_design\source_preservation\blender\rh_pir_fighter.blend](D:/work/Freelancer-Decomp/assets/design/files/out/ship_design/source_preservation/blender/rh_pir_fighter.blend) | `9d8342d36e9d9fd2703287b8f2623f4abf9cf4cb83e8fd2c60b6065398cc4249` |
| rh_pir_freighter / main | [D:\work\Freelancer-Decomp\assets\design\files\out\ship_design\source_preservation\blender\rh_pir_freighter.blend](D:/work/Freelancer-Decomp/assets/design/files/out/ship_design/source_preservation/blender/rh_pir_freighter.blend) | `087401a5d2fa01c88d2ef548242fbb0bcdc6434260cb9ae38acb99a7214de12a` |
| rh_pir_elite / main | [D:\work\Freelancer-Decomp\assets\design\files\out\ship_design\source_preservation\blender\rh_pir_elite.blend](D:/work/Freelancer-Decomp/assets/design/files/out/ship_design/source_preservation/blender/rh_pir_elite.blend) | `2c9630d38f49d188ac072a5e5dd94e0abf968b74e5658ffd9b144ffda3d7729a` |
| bw_pir_elite / main | [D:\work\Freelancer-Decomp\assets\design\files\out\ship_design\source_preservation\blender\bw_pir_elite.blend](D:/work/Freelancer-Decomp/assets/design/files/out/ship_design/source_preservation/blender/bw_pir_elite.blend) | `1cf4ab5fe1fb5a6e59479a9227cbb7862f6361091af4c44d49d53e5c70086644` |
| bw_pir_fighter / main | [D:\work\Freelancer-Decomp\assets\design\files\out\ship_design\source_preservation\blender\bw_pir_fighter.blend](D:/work/Freelancer-Decomp/assets/design/files/out/ship_design/source_preservation/blender/bw_pir_fighter.blend) | `b8ea9e82ec208d0b8fc537aca79e2bf6b6da05676f4ca9f449a8e9f814801b9d` |
| bw_pir_elite2 / main | [D:\work\Freelancer-Decomp\assets\design\files\out\ship_design\source_preservation\blender\bw_pir_elite2.blend](D:/work/Freelancer-Decomp/assets/design/files/out/ship_design/source_preservation/blender/bw_pir_elite2.blend) | `55370f1af404a310b3f97dcecd2c8197d5ec18e45ddb7a870e13c49d83f103b1` |
| rh_pir_freighter / damage_lods | [D:\work\Freelancer-Decomp\assets\design\files\out\ship_design\source_preservation\blender\rh_pir_freighter_damage_lods.blend](D:/work/Freelancer-Decomp/assets/design/files/out/ship_design/source_preservation/blender/rh_pir_freighter_damage_lods.blend) | `266b1d3de7eef41ad5f856f4387af74c815c489ee6349e13e445bbea8392eaed` |
| bw_pir_freighter / main | [D:\work\Freelancer-Decomp\assets\design\files\out\ship_design\source_preservation\blender\bw_pir_freighter.blend](D:/work/Freelancer-Decomp/assets/design/files/out/ship_design/source_preservation/blender/bw_pir_freighter.blend) | `30a6ee76ab053d873e41c1acfe98a43a87902548d90c92fa800c566db4d7723a` |
| hassler_body / main | [D:\work\Freelancer-Decomp\assets\design\files\out\character_rounding\hassler\archive_source\hassler_body.blend](D:/work/Freelancer-Decomp/assets/design/files/out/character_rounding/hassler/archive_source/hassler_body.blend) | `6821f4b706add9dedf382aa2aecbaa3708a389458971de20dcff49a0c9041e75` |

Рабочие оригиналы и их хеши остаются в retained_models.json и Text-блоках Blender.
У RH freighter дополнительная damage_lods сцена хранит геометрию разрушений/LOD, которой нет
в последней сцене целого корпуса hold_repair. BW ELITE2 сохранён как финальный исходник
bw_pir_vheavy_fighter с тремя LOD и разрушениями; установлен в DATA по отдельному запросу пользователя.
BW freighter BF28 CMP/07 принят и установлен 3 декабря: финальный Blender содержит три LOD
и пять повреждённых сборок. Все 59 пользовательских HP сохранены. Для новых LODranges и
CollisionGroup нужен обычный билд Pythonlancer; исходники уже обновлены, активный INI не менялся.
Higa — неудачный эксперимент; результаты исключены, опыт сохранён.
