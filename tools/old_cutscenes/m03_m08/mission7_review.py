"""Reviewed M07 dialogue changes and physical sequences in the saved source.

These decisions are explicit authoring edits, not guesses from WAV lengths.
The generated scene carries REVIEW comments beside the affected dialogue.
"""
import copy


REMOVED_LINES = {
    'm07_battleship': {('m07_battleship', 60)},
    'm07_offer': {('m06_freeport', 60)},
    'm07_reward': {('m07_reward', 30), ('m07_reward', 40)},
    # Two FX versions of the SAME sentence, at exactly the same source time.
    # The cockpit version 35 owns the facial; do not play 30 a second time.
    'm07_omega13': {('m07_omega13', 30)},
}
RENUMBERED_LINES = {'m07_offer': {('m06_freeport', 90): 80, ('m06_freeport', 100): 90}}

# Remove complete gesture sequences belonging to deleted dialogue. Never
# silently discard an unsupported event or half of a physical sequence.
RETIRED_ACTIONS = {
    'm07_battleship': {49, 50, 51, 52},
    'm07_offer': {65, 66, 67, 68, 75, 76, 77, 78},
    'm07_reward': {66},
}
NOTES = {
    'm07_battleship': [
        'REVIEW M07: реплика 60 удалена из VOICE_LINES. Её отдельная связка жестов',
        'Дерси (поднять руку / жестикулировать / опустить руку) убрана целиком;',
        'между текущими 50 и 70 нет пустого окна от удалённой реплики.',
    ],
    'm07_offer': [
        'REVIEW M07: в части m06_freeport реплика 60 удалена, её смысл включён в 50.',
        'Убраны отдельный повтор жеста Дельты и повтор фоновой анимации курильщика',
        'из удалённого окна 60; оставшиеся движения и реквизит сохранены.',
        'Старые 90/100 заменены текущими 80/90: предупреждение, затем прощание.',
        'Для 80 нужен текущий m06_freeport_0080_delta1.wav из Assets/AUDIO_CUTSCENE_RU.',
        'В разговоре с барменом используются текущие тексты 60–100 по порядку;',
        '110 остаётся в отдельной сцене offer_accept. Проверить при подключении.',
    ],
    'm07_gunners': [
        'REVIEW M07: у реплик cadiz 40 и 50 теперь CadizEnemyOne (enemy1).',
        'Говорит прежний Char_jester; устаревшие voice_actor enemy3/4 убраны.',
        'Нужны текущие RU WAV из Assets/AUDIO_CUTSCENE_RU, с суффиксом enemy1.',
    ],
    'm07_reward': [
        'REVIEW M07: реплики 30 и 40 удалены из VOICE_LINES; пустые окна не оставлены.',
        'Камера удалённого ответа 40 убрана, его переход Трента в idle перенесён',
        'к сохранившемуся ответу 60. Реплика 50 использует текущий текст о бонусе.',
    ],
    'm07_omega13': [
        'REVIEW M07: 30 и 35 — варианты одной фразы для разных FX, а не две реплики.',
        'Оставлена 35 с facial в кабине; одновременный звуковой дубль 30 убран.',
    ],
}


def block(name, start, end, comment, events=None):
    return dict(name=name, start=start, end=end, comment=comment, events=events,
                gate_dialogue=events is None)


BLOCKS = {
    'm07_battleship': [
        block('approach_darcy', 11.8, 29, 'Подход к Дерси: ходьба, остановка и поза идут на одном таймере.'),
        block('show_artifact', 58.5, 65, 'Передача артефакта: книга, руки, взгляд и размещение Дерси синхронны.'),
        block('reset_darcy', 102, 109, 'Возврат Дерси в исходную позу: размещение предшествует motion.'),
    ],
    'm07_check_artifact': [
        block('enter_room', 10, 28, 'Вход в комнату: ходьба и остановка не зависят от длины первых реплик.'),
        block('leave_room', 50, 65, 'Выход Дерси: шаг назад, обе реплики и скрытие персонажей сохраняют порядок.'),
    ],
    'm07_gunners': [
        block('gunfight', 47, 61.5, 'Пистолет, выстрелы, попадания и падения идут на общем таймере.'),
        block('rockford_exit', 61.5, 68, 'Выход Рокфорда: переход в ходьбу и ходьба разделены ровно 1.05 с.'),
    ],
    'm07_offer': [
        block('background_exit', 100, 110.5,
              'Фоновый выход Дельты и сопровождающих; камеры разговора остаются у facial.',
              events=list(range(105, 112))),
    ],
    'm07_omega13': [
        block('gunfire', 7.5, 18, 'Разворот, пушки, вспышки и щиты сохраняют физические интервалы.'),
        block('missile', 18, 68, 'Ракеты, артефакт и исчезновение корабля идут на общем таймере.'),
    ],
    'm07_tau_arrival': [
        block('chair_final', 27, 32, 'Последний кадр у кресла: минимум 5 с, более длинный facial продлевает сцену.'),
    ],
}


def reconcile(name, speech, scripts, actors):
    """Keep current script order/text, with an auditable list of source edits."""
    original = copy.deepcopy(speech)
    removed, changed, result = [], [], []
    allowed_removed = REMOVED_LINES.get(name, set())
    renumber = RENUMBERED_LINES.get(name, {})
    for line in speech:
        key = line['prefix'], line['index']
        if key in allowed_removed:
            if name != 'm07_omega13':
                assert key[1] not in scripts[key[0]]['lines'], (name, 'Deleted line restored', key)
            else:
                other = next(s for s in original if s['index'] == 35)
                assert line['start'] == other['start'] and line['ru'] == other['ru'] and not line['lip_events']
            removed.append(copy.deepcopy(line))
            continue
        old = copy.deepcopy(line)
        line['index'] = renumber.get(key, line['index'])
        info = scripts[line['prefix']]['lines'][line['index']]
        line.update(actor=info['actor'], ru=info['ru'])
        line['sound'] = f"DX_{line['prefix']}_{line['index']:04}_{actors[line['actor']].NAME}"
        if any(line[k] != old[k] for k in ('index', 'actor', 'ru', 'sound')):
            line['source_sound'] = old['sound']
            line['review_notes'] = [f"REVIEW: исходная {old['index']} ({old['actor']}) → текущая "
                                    f"{line['index']} ({line['actor']}); текст из VOICE_LINES."]
            changed.append(dict(event=line['event'], before=old, after=copy.deepcopy(line)))
        result.append(line)
    assert len(removed) == len(allowed_removed), (name, allowed_removed)
    return result, dict(notes=NOTES.get(name, []), removed_lines=removed, changed_lines=changed,
                        retired_actions=sorted(RETIRED_ACTIONS.get(name, set())))


def review_actions(name, actions):
    retired = RETIRED_ACTIONS.get(name, set())
    removed = [(i, e) for i, e, *_ in actions if i in retired]
    assert len(removed) == len(retired)
    assert all(e[1] == 'START_MOTION' or name == 'm07_reward' and i == 66 and e[1] == 'SET_CAMERA'
               for i, e in removed), (name, removed)
    result = [a for a in actions if a[0] not in retired]
    overrides = {}
    if name == 'm07_reward':
        overrides['69'] = dict(anchor='start', line=81, delay=0, reason='review_deleted_reply_idle')
    return result, overrides
