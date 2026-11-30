"""Choose editable dialogue anchors from source cues, without measuring audio.

Old lipsync tails can overlap later lines. Only the part before the next
spoken cue (or scene end) is allocated to this line. Sparse late gestures
follow its end; physical motion sequences keep their source intervals.
"""
import re


EPSILON = 1e-6
LOCOMOTION = re.compile(r'_(?:WLKG|WALK|RNNG|RUN\w*|JOG\w*|TURN|STROLL|\d?STEP\w*)_', re.I)


def locomotion(event):
    return (event[1] == 'START_MOTION' and
            bool(LOCOMOTION.search(event[3]['animation'])))


def motion_channel(animation):
    animation = animation.lower()
    if animation.startswith('sc_dx_'):
        return 'face'
    match = re.match(r'sc_(?:ml|fm)(head|hand)_', animation)
    return match[1] if match else 'body'


def sequential_motions(actions):
    """Protect touching clips on the same actor/channel, including blends.

    A broad nominal gesture duration overlapping another gesture is not
    evidence that the clips form a continuous animation sequence.
    """
    channels = {}
    for index, event, *_ in actions:
        if event[1] != 'START_MOTION':
            continue
        channel = motion_channel(event[3]['animation'])
        channels.setdefault((tuple(event[2]), channel), []).append((index, event))
    protected = set()
    for motions in channels.values():
        motions.sort(key=lambda pair: (pair[1][0], pair[0]))
        for (before_index, before), (after_index, after) in zip(motions, motions[1:]):
            duration = before[3].get('duration', 0)
            tolerance = max(.1, after[3].get('trans_time', 0))
            if duration > 0 and abs(after[0] - before[0] - duration) <= tolerance + EPSILON:
                protected.update((before_index, after_index))
    return protected


def coupled_motions(actions, speech):
    """Do not shift a motion away from its camera, placement, or pose sequence."""
    protected = set()
    ordered = sorted(actions, key=lambda item: (item[1][0], item[0]))
    previous = {}
    def line_at(time):
        return next((line['event'] for line in reversed(speech) if line['start'] <= time), None)
    for index, event, *_ in ordered:
        if event[1] != 'START_MOTION':
            continue
        for other_index, other, *_ in ordered:
            if other_index == index or abs(event[0] - other[0]) > EPSILON:
                continue
            if (other[1] == 'SET_CAMERA' or other[2][0] == event[2][0] and
                    other[1] in ('START_MOTION', 'START_SPATIAL_PROP_ANIM', 'START_IK') or
                    other[1] in ('CONNECT_HARDPOINTS', 'ATTACH_ENTITY') and event[2][0] in other[2]):
                protected.add(index)
        channel = motion_channel(event[3]['animation'])
        key = (tuple(event[2]), channel)
        preceding = previous.get(key)
        if preceding:
            before_index, before = preceding
            overlap = before[0] + before[3].get('duration', 0) >= event[0] - EPSILON
            same_line = line_at(before[0]) == line_at(event[0])
            transition = any('_TRNS_' in e[3]['animation'].upper() for e in (before, event))
            if overlap and (locomotion(before) or channel == 'body' and same_line and transition):
                protected.update((index, before_index))
        previous[key] = (index, event)
    return protected


def plan_relative_timing(speech, actions, duration, cameras, characters, blocks=(), anchor_overrides=None):
    if not speech:
        raise ValueError('Relative dialogue timing requires spoken cues')
    first = speech[0]['start']
    opening_end = first
    # Walking that starts before the dialogue must not be interrupted/restarted
    # according to the length of each voice line. Keep the opening shot timed
    # through its first dialogue-aligned cut; MAIN catches up at that cut.
    if any(locomotion(e) and e[0] < first and e[0] + e[3]['duration'] > first
           for _, e, *_ in actions):
        cuts = sorted(e[0] for _, e, *_ in actions if e[1] == 'SET_CAMERA' and e[0] >= first)
        if cuts and any(abs(line['start'] - cuts[0]) < EPSILON for line in speech):
            opening_end = cuts[0]
    protected = sequential_motions(actions)
    coupled = coupled_motions(actions, speech)
    windows = {}
    timed_lines = {}
    for j, line in enumerate(speech):
        end = speech[j + 1]['start'] if j + 1 < len(speech) else duration
        window = line['window']
        allocated = line.get('allocated_window', min(window, end - line['start']) if window is not None else None)
        if allocated is not None and allocated <= 0:
            raise ValueError(f'Non-positive dialogue window: {line}')
        windows[line['event']] = None if allocated is None else round(allocated, 6)
        if window is not None and line['gap'] > 0:
            lip_end = line['start'] + allocated
            section = [e for _, e, *_ in actions if line['start'] <= e[0] < end]
            has_tail = any(e[0] >= lip_end for e in section)
            crossing_walk = any(locomotion(e) and e[0] < lip_end < e[0] + e[3].get('duration', 0)
                                for e in section)
            prop_action = any(e[1] == 'CONNECT_HARDPOINTS' and any(n in characters for n in e[2])
                              for e in section)
            if has_tail and (crossing_walk or prop_action):
                timed_lines[str(line['event'])] = round(end - line['start'], 6)

    last = speech[-1]
    # A final tracking shot / departure must run for its authored interval,
    # even when the last spoken line is shorter than its old facial clip.
    final_timed = any(e[0] >= last['start'] and
                      (locomotion(e) or e[1] in ('START_SPATIAL_PROP_ANIM', 'START_PATH_ANIMATION')
                       and e[2][0] in cameras)
                      for _, e, *_ in actions)
    anchors = {}
    for index, event, *_ in actions:
        time = event[0]
        if time < opening_end:
            anchors[str(index)] = dict(anchor='opening', delay=time)
            continue
        line = next(s for s in reversed(speech) if s['start'] <= time)
        offset = round(time - line['start'], 6)
        window = windows[line['event']]
        anchor, reason = 'start', 'line_timer'
        if str(line['event']) in timed_lines:
            reason = 'physical_sequence_across_facial_end'
        elif final_timed and line is last:
            # The departure is one physical sequence, even if the old facial
            # tail ends in the middle of a walk, camera path or door animation.
            reason = 'timed_departure'
        elif window is not None and offset >= window:
            anchor, reason = 'end', 'after_allocated_window'
        elif (window is not None and offset + EPSILON >= window * 2 / 3
              and event[1] == 'START_MOTION' and event[2][0] in characters
              and not event[3]['animation'].lower().startswith('sc_dx_')
              and not locomotion(event) and index not in protected | coupled
              and not (final_timed and line is last)):
            anchor, reason = 'end', 'late_independent_motion'
        anchors[str(index)] = dict(anchor=anchor, line=line['event'],
                                   delay=round(offset - window, 6) if anchor == 'end' else offset,
                                   reason=reason)
    physical_blocks = []
    block_actions = set()
    for block in sorted(blocks, key=lambda b: b['start']):
        block = dict(block)
        assert re.fullmatch('[a-z][a-z0-9_]*', block['name']), block
        assert first <= block['start'] < block['end'] <= duration, block
        start_line = next(line for line in speech if abs(line['start'] - block['start']) < EPSILON)
        block['line'] = start_line['event']
        gated = block.get('gate_dialogue', True)
        if gated:
            assert block['end'] == duration or any(abs(s['start'] - block['end']) < EPSILON for s in speech), block
            assert all(not b.get('gate_dialogue', True) or b['end'] <= block['start'] for b in physical_blocks)
        selected = [i for i, e, *_ in actions if
                    (i in block['events'] if block.get('events') is not None else block['start'] <= e[0] < block['end'])]
        if block.get('events') is not None:
            assert set(selected) == set(block['events']), block
        assert not block_actions.intersection(selected), block
        for index, event, *_ in actions:
            if index in selected:
                assert block['start'] <= event[0] <= block['end']
                anchors[str(index)] = dict(anchor='block', block=block['name'], line=start_line['event'],
                                           delay=round(event[0] - block['start'], 6), reason='continuous_physical_sequence')
        block_actions.update(selected)
        block['events'] = selected
        physical_blocks.append(block)
        if gated:
            for line in speech:
                if block['start'] <= line['start'] < block['end']:
                    timed_lines.pop(str(line['event']), None)
            if block['end'] == duration:
                final_timed = False
    for index, anchor in (anchor_overrides or {}).items():
        assert index in anchors and anchors[index]['anchor'] != 'block'
        assert any(s['event'] == anchor['line'] for s in speech)
        anchors[index] = dict(anchor)
    return dict(version=2 if physical_blocks or anchor_overrides else 1,
                opening_end=opening_end, opening_gate=opening_end > first,
                allocated_windows={str(k): v for k, v in windows.items()},
                sequential_motions=sorted(protected), actions=anchors,
                coupled_motions=sorted(coupled),
                timed_lines=timed_lines,
                physical_blocks=physical_blocks,
                final_minimum=round(duration - last['start'], 6) if final_timed else 0)


def emit_relative_timing(lines, speech, actions, plan, voice):
    """Emit native facial/append_time calls; negative delays never rewind MAIN."""
    anchors = plan['actions']

    def append(code, group='MAIN', delay=0):
        code = code.replace('group=MAIN', f'group={group}')
        code = re.sub(r',\s*time_delay=t(?=\))', f', time_delay={delay:g}' if delay else '', code)
        lines.append(code)

    def timers(items, variable, group, finish=None):
        cursor = 0
        for _, _, code, delay in sorted(items, key=lambda a: (a[3], a[0])):
            if delay != cursor:
                lines.append(f'        {variable}.append_time({round(delay - cursor, 6):g})')
            append(code, group)
            cursor = delay
        if finish is not None and finish > cursor:
            lines.append(f'        {variable}.append_time({round(finish - cursor, 6):g})')

    opening = [(i, e, code, anchors[str(i)]['delay']) for i, e, code in actions
               if anchors[str(i)]['anchor'] == 'opening']
    lines += ['', '        # Вход: таймеры движения идут независимо от первых реплик.']
    if opening:
        if plan['opening_gate']:
            lines.append("        entrance_group = self.clone_group('entrance', original=MAIN)")
            timers(opening, 'entrance_group', "'entrance'", plan['opening_end'])
            lines.append(f"        main_group.append_time({speech[0]['start']:g})")
        else:
            timers(opening, 'main_group', 'MAIN', speech[0]['start'])
    elif speech[0]['start']:
        lines.append(f"        main_group.append_time({speech[0]['start']:g})")

    import textwrap
    for j, line in enumerate(speech):
        lines += ['', f"        # {line['prefix']} {line['index']}: {line['actor']}."]
        lines += ['        # ' + note for note in line.get('review_notes', [])]
        lines += ['        # ' + part for part in textwrap.wrap(line['ru'], width=100)]
        if plan['opening_gate'] and abs(line['start'] - plan['opening_end']) < EPSILON:
            lines += ['        # Дождаться конца входа, если первые реплики оказались короче.',
                      '        main_group.append_time(max(0, entrance_group.get_time() - main_group.get_time()))']
        for block in plan.get('physical_blocks', []):
            group = block['name']
            if block.get('gate_dialogue', True) and block['start'] < line['start'] <= block['end']:
                delay = round(line['start'] - block['start'], 6)
                lines.append(f'        main_group.append_time(max(0, {group}_start + {delay:g} - main_group.get_time()))')
            if block['line'] == line['event']:
                lines += ['        # ' + block['comment'],
                          f'        {group}_start = main_group.get_time()',
                          f'        {group}_group = self.clone_group({group!r}, original=MAIN)']
                items = [(i, e, code, anchors[str(i)]['delay']) for i, e, code in actions if i in block['events']]
                timers(items, group + '_group', repr(group), round(block['end'] - block['start'], 6))
        if j == len(speech) - 1 and plan['final_minimum']:
            lines.append('        departure_start = main_group.get_time()')
        minimum = plan.get('timed_lines', {}).get(str(line['event']))
        if minimum:
            lines += ['        # Связанное движение и реквизит сохраняют общий таймер через конец facial.',
                      '        action_start = main_group.get_time()']
        section = [(i, e, code, anchors[str(i)]) for i, e, code in actions
                   if anchors[str(i)].get('line') == line['event']]
        before = [a for a in section if a[3]['anchor'] == 'start']
        # Offset cameras use a clock cloned from this line, never an absolute
        # scene cursor. Zero-offset cuts stay directly beside their facial().
        delayed_cameras = [a for a in before if a[1][1] == 'SET_CAMERA' and a[3]['delay'] > 0]
        camera_ids = {a[0] for a in delayed_cameras}
        for index, _, code, anchor in sorted(before, key=lambda a: (a[3]['delay'], a[0])):
            if index not in camera_ids:
                append(code, delay=anchor['delay'])
        if delayed_cameras:
            group = f"shots_{line['event']}"
            lines.append(f'        shot_group = self.clone_group({group!r}, original=MAIN)')
            timers([(i, e, code, a['delay']) for i, e, code, a in delayed_cameras], 'shot_group', repr(group))
        audio_duration = voice(line)
        after = sorted([a for a in section if a[3]['anchor'] == 'end'], key=lambda a: (a[3]['delay'], a[0]))
        if any(a[3]['delay'] < 0 for a in after):
            lines.append('        # Поздние motion: отсчёт назад от конца facial; часы MAIN не сдвигаются.')
        for _, _, code, anchor in after:
            if anchor['delay'] <= 0 or anchor['delay'] > line['gap']:
                append(code, delay=anchor['delay'])
        # Pauses after the allocated source window are physical time. Advance
        # through events in them using append_time, including camera cuts.
        timers([(i, e, code, a['delay']) for i, e, code, a in after if 0 < a['delay'] <= line['gap']],
               'main_group', 'MAIN', line['gap'])
        if audio_duration:
            lines += ['        # Реплика без исходного facial: сохранить таймер и дождаться звука.',
                      f"        main_group.append_time(max(0, {audio_duration} - {line['gap']:g}))"]
        if minimum:
            lines.append(f'        main_group.append_time(max(0, action_start + {minimum:g} - main_group.get_time()))')
        if j == len(speech) - 1 and plan['final_minimum']:
            lines += ['        # Сохранить время финального движения при короткой последней реплике.',
                      f"        main_group.append_time(max(0, departure_start + {plan['final_minimum']:g} - main_group.get_time()))"]
    for block in plan.get('physical_blocks', []):
        # MAIN owns scene duration; a parallel exit must not be cut off if a
        # later revision makes every foreground voice shorter.
        lines.append(f"        main_group.append_time(max(0, {block['name']}_group.get_time() - main_group.get_time()))")
