"""Index all existing design Markdown journals without inventing missing history."""
from collections import defaultdict
from pathlib import Path
import sys

from design_archive import Archive, ROOT, linked


def main():
    archive = Archive()
    roots = sorted(p.name for p in (ROOT/'out').iterdir()
                   if p.is_dir() and not linked(p) and p.name.casefold() not in archive.exclude_dirs)
    notes = {}
    for topic in roots:
        for p in archive.walk(ROOT/'out'/topic):
            if p.suffix.lower() == '.md' or p.name.lower() in ('readme.txt', 'lessons.txt'):
                notes[p.relative_to(ROOT).as_posix()] = topic
    _, old = archive.latest()
    for rel in old:
        parts = Path(rel).parts
        if len(parts) > 2 and parts[0] == 'out' and parts[1] in roots:
            if Path(rel).suffix.lower() == '.md' or Path(rel).name.lower() in ('readme.txt', 'lessons.txt'):
                notes.setdefault(rel, parts[1])
    groups = defaultdict(list)
    for rel, topic in sorted(notes.items()): groups[topic].append(rel)
    lines = ['# Указатель журналов дизайнерской работы', '',
             'Индекс перечисляет рабочие журналы; отдельная архивная ссылка даётся только для сохраняемой копии.',
             'Опыт character_rounding перенесён в character_rounding_experience.md и character_rounding_history.md.',
             'Содержимое и исправления MD остаются в снимках. Старые README описывают состояние своего этапа;',
             'их слова «актуально» или «ожидает ревью» не заменяют более позднее решение пользователя.', '',
             f'Журналов и записей: **{len(notes)}**. Индекс собирается `tools/design_experience_index.py`.', '',
             'Корабельные выводы: [D:\\work\\Freelancer-Decomp\\docs\\ru\\ship_design\\model_work_experience.md](D:/work/Freelancer-Decomp/docs/ru/ship_design/model_work_experience.md).', '',
             'Персонажи: [D:\\work\\Freelancer-Decomp\\docs\\ru\\character_rounding_experience.md](D:/work/Freelancer-Decomp/docs/ru/character_rounding_experience.md),',
             '[D:\\work\\Freelancer-Decomp\\docs\\ru\\character_rounding_history.md](D:/work/Freelancer-Decomp/docs/ru/character_rounding_history.md).', '',
             'Интерьеры: [D:\\work\\Freelancer-Decomp\\docs\\ru\\base_interiors_experience.md](D:/work/Freelancer-Decomp/docs/ru/base_interiors_experience.md),',
             '[D:\\work\\Freelancer-Decomp\\docs\\ru\\base_interiors_history.md](D:/work/Freelancer-Decomp/docs/ru/base_interiors_history.md).', '',
             'Индекс не восстанавливает несохранённую историю чатов; он перечисляет реально существующие записи.', '']
    for topic, paths in groups.items():
        lines += ['## '+topic, '']
        for rel in paths:
            p = ROOT/rel
            stored = archive.current_path(rel)
            # Current journal is easy to edit; the independent copy stays usable
            # even if an old prototype is later removed from the working tree.
            line = f'- [{str(p)}]({p.as_posix()})'
            if not archive.excluded_source(rel) and stored.is_file():
                line += f' — [архив: {str(stored)}]({stored.as_posix()})'
            lines.append(line)
        lines.append('')
    target = ROOT/'docs/ru/design_work_log_index.md'
    target.write_text('\n'.join(lines)+'\n', encoding='utf8')
    print(f'Indexed {len(notes)} design journals in {target}')


if __name__ == '__main__':
    main()
