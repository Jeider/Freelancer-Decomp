# BW pirate ELITE — B04 UV/01

25 ноября 2026. Первый статичный прототип с родными материалами BW. Художественное согласование ещё предстоит.

Пользователь отклонил предложенную анимацию и попросил сначала попробовать текстуры. Форма B04/07 сохранена, включая симметричное нижнее крыло и положение стойки. Новый CMP не содержит Animation; Blender сохранён в одном раскрытом положении. Предыдущая motion study остаётся только историческим экспериментом.

Использованы `pir_bw_panel_256`, `pir_bw_panel_128`, `pir_bw_engine` и `engine_grill01` из исходного `bw_pir_ships.mat`. Родная кабина, её треугольники и UV сохранены точно. Основные поверхности разбиты на небольшие поля из двух панельных атласов; вырезы получают тёмные участки двигателя, лопатки — светлые металлические полосы. Оранжевый оставлен локальным акцентом. Это первая композиция, а не утверждённая финальная раскладка.

UV-разбиения не меняют силуэт. Их дополнительная триангуляция не является LOD-оптимизацией. Проверяются площадь исходных поверхностей, границы каждой детали, топология, чтение экспортированного CMP, сохранение и повторное открытие Blender. Рендер — Cycles OptiX на RTX 5080, с отсечением обратных сторон.

## Просмотр

- [Галерея](D:/work/Freelancer-Decomp/out/ship_design/bw_family/elite/prototypes/b04_uv_01/index.html)
- [Blender](D:/work/Freelancer-Decomp/out/ship_design/bw_family/elite/prototypes/b04_uv_01/bw_pir_elite_b04.blend)
- [Статичный CMP](D:/work/Freelancer-Decomp/out/ship_design/bw_family/elite/prototypes/b04_uv_01/bw_pir_elite_b04_review_open.cmp)
- [Проверки](D:/work/Freelancer-Decomp/out/ship_design/bw_family/elite/prototypes/b04_uv_01/review_validation.json)

CMP использует внешние родные MAT; в Blender текстуры упакованы для удобного просмотра. Экспорт получает свежую соль ресурсов. Хардпоинты пока исходные, их подгонка не входит в этот проход. Файлы игры и Pythonlancer не изменялись.

## Источники и воспроизведение

Пути, SHA256, соль и таблица внутренних ресурсов записаны в `manifest.json`. Нативные атласы и исходная статистика UV: `D:/work/Freelancer-Decomp/out/ship_design/bw_family/elite/references/native_uv/`.

```powershell
python tools/procedural_ships/bw_elite_b04_uv_01.py
python tools/blender_workspace.py --topic ship_design --script tools/procedural_ships/bw_elite_b04_uv_01_blender.py
python tools/procedural_ships/bw_elite_b04_uv_01_review.py
```
