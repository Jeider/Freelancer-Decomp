# B04 UV/04 — угловатые каналы и днище

Статичный офлайн-прототип на основе UV/03. Художественное принятие ожидается.

- Старые арки, отдельные передние переходы и перекрывающиеся щёки заменены парой замкнутых цельных оболочек.
- Глубина большого бокового канала — 0.58; у входа наклонная бронзовая кромка, далее тёмные стенки и отдельная внутренняя панель.
- Под кабиной вырезаны два угловатых сервисных поля глубиной 0.28. Исходная сплошная поверхность удалена.
- Углублены внутренние поля верхних/нижних крыльев и нижней гондолы, общие вершины стенок перемещены вместе с основанием выемки.
- Под baydoor и на внутренней стороне створок применяется metal03D. Снаружи metal не используется.
- Исходная кабина и её UV сохранены точно. Крылья сохраняют внешний силуэт. Анимация остаётся отложенной.

## Просмотр

[Blender, текстуры подключены](D:/work/Freelancer-Decomp/out/ship_design/bw_family/elite/prototypes/b04_uv_04/bw_pir_elite_b04.blend)

[CMP](D:/work/Freelancer-Decomp/out/ship_design/bw_family/elite/prototypes/b04_uv_04/bw_pir_elite_b04_review_open.cmp)

В CMP нет встроенных библиотек. Для просмотра подключить:

- `D:/Games/FL_MOD/DATA/ships/border_world/bw_pir_ships.mat`
- `D:/work/Freelancer-Decomp/out/ship_design/bw_family/elite/prototypes/b04_uv_04/b04_review_palette.mat`
- `D:/Games/FL_MOD/DATA/ships/rheinland/rh_pir_playerships.mat` — существующий metal03D для трюма.

Локальная палитра содержит только три определения цвета, без текстур. Общие игровые MAT не изменялись.

## Проверки и воспроизведение

Генератор: `D:/work/Freelancer-Decomp/tools/procedural_ships/bw_elite_b04_uv_04.py`.
Blender через `tools/blender_workspace.py`, topic ship_design, script `tools/procedural_ships/bw_elite_b04_uv_04_blender.py`.
Проверка: `tools/procedural_ships/bw_elite_b04_uv_04_review.py`.

Манифест фиксирует исходные хеши, свежую соль CMP/VMS, внешние материалы и сохранение нативных привязок. Проверяются ориентация граней, замыкание новых кожухов, ненулевая площадь UV, сохранённый/reopened blend и пять направлений внутри трюма. Рендеры выполняются с отсечением обратных граней, Cycles OptiX на RTX 5080. Это не игровая проверка.
