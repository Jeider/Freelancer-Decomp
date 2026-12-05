"""Regression checks for editable timing, including changed voice lengths."""
import unittest
import json
from pathlib import Path

from relative_timing import plan_relative_timing, emit_relative_timing


def speech(event, start, window, gap=0):
    return dict(event=event, start=start, window=window, gap=gap,
                prefix='fixture', index=event, actor='Actor', ru='Line')


def action(index, start, kind='START_MOTION', target='actor', duration=2,
           animation='Sc_MLBODY_STND_GEST_01', **params):
    event = [start, kind, ['Monitor', target] if kind == 'SET_CAMERA' else [target]]
    if kind != 'SET_CAMERA':
        event.append(dict(duration=duration, **params))
        if kind == 'START_MOTION':
            event[3]['animation'] = animation
    # Deliberate wrapping covers delays written on the next generated line.
    code = f'        record({index}, group=MAIN,\n            time_delay=t)'
    return index, event, code


class Clock:
    def __init__(self, time=0):
        self.time = time

    def get_time(self):
        return self.time

    def append_time(self, delay):
        if delay < 0:
            raise AssertionError('The group clock must never rewind')
        self.time += delay


class Scheduler:
    def __init__(self, lengths):
        self.groups = {'MAIN': Clock()}
        self.lengths = lengths
        self.events = {}
        self.voices = {}

    def clone_group(self, name, original):
        clock = Clock(self.groups[original].get_time())
        self.groups[name] = clock
        return clock

    def record(self, index, group, time_delay=0):
        if index in self.events:
            raise AssertionError('Duplicated source event')
        self.events[index] = self.groups[group].get_time() + time_delay

    def voice(self, index, append=True):
        self.voices[index] = self.groups['MAIN'].get_time()
        if append:
            self.groups['MAIN'].append_time(self.lengths[index])


def run(speeches, actions, duration, lengths, **options):
    plan = plan_relative_timing(speeches, actions, duration, {'cam'}, {'actor'}, **options)
    lines = []
    def voice(line):
        lines.append(f"        self.voice({line['event']}, append={line['window'] is not None})")
        if line['window'] is None:
            return f"self.lengths[{line['event']}]"
    emit_relative_timing(lines, speeches, actions, plan, voice)
    source = 'def execute(self):\n        main_group = self.groups[MAIN]\n' + '\n'.join(lines)
    scheduler = Scheduler(lengths)
    namespace = dict(MAIN='MAIN', record=scheduler.record)
    exec(compile(source, '<relative timing>', 'exec'), namespace)
    namespace['execute'](scheduler)
    assert len(scheduler.events) == len(actions)
    return scheduler, plan, source


class RelativeTimingTests(unittest.TestCase):
    def test_late_motion_tracks_end_when_voice_length_changes(self):
        lines = [speech(100, 0, 12), speech(200, 6, 2)]
        actions = [action(1, 1), action(2, 5), action(3, 0, 'SET_CAMERA', 'cam'),
                   action(4, 6, 'SET_CAMERA', 'cam')]
        for length in (4, 6, 10):
            with self.subTest(length=length):
                result, plan, code = run(lines, actions, 8, {100: length, 200: 2})
                self.assertEqual(result.events, {1: 1, 2: length - 1, 3: 0, 4: length})
                self.assertEqual(result.voices, {100: 0, 200: length})
                self.assertEqual(plan['actions']['2']['delay'], -1)
                self.assertIn('time_delay=-1', code)
                self.assertNotIn('time_delay=t', code)

    def test_last_third_boundary_and_early_motion(self):
        motions = [action(1, 3.9, duration=.5), action(2, 4, duration=.5)]
        _, plan, _ = run([speech(100, 0, 6)], motions, 6, {100: 8})
        self.assertEqual(plan['actions']['1']['anchor'], 'start')
        self.assertEqual(plan['actions']['2']['delay'], -2)

    def test_touching_sequence_and_blend_keep_intervals(self):
        for start, transition in ((6, 0), (5.8, .25)):
            with self.subTest(start=start):
                motions = [action(1, 0, duration=6), action(2, start, trans_time=transition)]
                result, plan, _ = run([speech(100, 0, 9)], motions, 9, {100: 12})
                self.assertEqual(plan['sequential_motions'], [1, 2])
                self.assertEqual(result.events[2], start)

    def test_head_and_body_are_separate_channels(self):
        motions = [action(1, 0, duration=5), action(2, 5, animation='Sc_MLHEAD_BASEPOSE_01')]
        result, _, _ = run([speech(100, 0, 6)], motions, 6, {100: 9})
        self.assertEqual(result.events[2], 8)

    def test_body_hold_head_pose_still_uses_the_body_channel(self):
        motions = [action(1, 0, duration=5, animation='Sc_MLBODY_STND_HOLD_HEAD_01'), action(2, 5)]
        result, plan, _ = run([speech(100, 0, 6)], motions, 6, {100: 9})
        self.assertEqual(plan['sequential_motions'], [1, 2])
        self.assertEqual(result.events[2], 5)

    def test_pause_after_lipsync_and_camera_timer_are_preserved(self):
        lines = [speech(100, 0, 4, gap=4), speech(200, 8, 2)]
        actions = [action(1, 3), action(2, 6, 'SET_CAMERA', 'cam')]
        result, _, code = run(lines, actions, 10, {100: 7, 200: 2})
        self.assertEqual(result.events, {1: 6, 2: 9})
        self.assertEqual(result.voices[200], 11)
        self.assertNotIn('time_delay=2', code)

    def test_camera_inside_speech_uses_its_own_relative_timer(self):
        actions = [action(1, 2, 'SET_CAMERA', 'cam'), action(2, 3, 'SET_CAMERA', 'cam')]
        result, _, code = run([speech(100, 0, 6)], actions, 6, {100: 9})
        self.assertEqual(result.events, {1: 2, 2: 3})
        self.assertEqual(result.voices[100], 0)
        self.assertEqual(result.groups['MAIN'].get_time(), 9)
        self.assertIn('shot_group.append_time(2)', code)
        self.assertIn('shot_group.append_time(1)', code)

    def test_walking_opening_is_timed_across_first_lines(self):
        lines = [speech(100, 2, 15), speech(200, 6, 12), speech(300, 7, 15), speech(400, 10.5, 2)]
        actions = [action(1, 0, duration=6, animation='Sc_MLBODY_WLKG_01'),
                   action(2, 6, animation='Sc_MLBODY_WALK_STND_01'),
                   action(3, 10.5, 'SET_CAMERA', 'cam')]
        for lengths in ({100: 3, 200: 1, 300: 2, 400: 2}, {100: 7, 200: 1, 300: 4, 400: 2}):
            result, plan, _ = run(lines, actions, 12.5, lengths)
            self.assertTrue(plan['opening_gate'])
            self.assertEqual(result.events[1], 0)
            self.assertEqual(result.events[2], 6)
            self.assertEqual(result.events[3], max(10.5, 2 + lengths[100] + lengths[200] + lengths[300]))
            self.assertEqual(result.events[3], result.voices[400])

    def test_final_departure_outlives_short_voice(self):
        actions = [action(1, 10, 'SET_CAMERA', 'cam'),
                   action(2, 12, animation='Sc_MLBODY_STND_WALK_01')]
        for length in (1, 10):
            result, _, _ = run([speech(100, 10, 15)], actions, 16, {100: length})
            self.assertEqual(result.groups['MAIN'].get_time(), 10 + max(6, length))
            self.assertEqual(result.events[2], 12)

    def test_audio_without_facial_keeps_source_interval(self):
        lines = [speech(100, 0, None, gap=3), speech(200, 3, 2)]
        for length in (1, 7):
            result, _, _ = run(lines, [action(1, 2, 'SET_CAMERA', 'cam')], 5, {100: length, 200: 2})
            self.assertEqual(result.voices[200], max(3, length))
            self.assertEqual(result.events[1], 2)

    def test_camera_and_placement_keep_their_simultaneous_motion(self):
        for companion in (action(2, 5, 'SET_CAMERA', 'cam'), action(2, 5, 'START_SPATIAL_PROP_ANIM')):
            result, plan, _ = run([speech(100, 0, 6)], [action(1, 5), companion], 6, {100: 9})
            self.assertEqual(result.events, {1: 5, 2: 5})
            self.assertIn(1, plan['coupled_motions'])

    def test_overlapping_pose_transition_with_hand_channel(self):
        actions = [action(1, 0, duration=6, animation='Sc_MLBODY_STND_CONV_RHNDUP_TRNS_01'),
                   action(2, 2, duration=2, animation='Sc_MLHAND_HOLD_01'),
                   action(3, 5, duration=3, animation='Sc_MLBODY_STND_CONV_RHNDDN_TRNS_01')]
        result, plan, _ = run([speech(100, 0, 6)], actions, 6, {100: 9})
        self.assertEqual(result.events[3], 5)
        self.assertIn(3, plan['coupled_motions'])

    def test_sidesteps_and_turn_to_prop_pose_are_physical_actions(self):
        actions = [action(1, 2, duration=6, animation='Sc_MLBODY_STND_TURN_270LV_01'),
                   action(2, 5, animation='Sc_MLBODY_STND_DEALR_PDA_01')]
        result, _, _ = run([speech(100, 0, 6)], actions, 6, {100: 9})
        self.assertEqual(result.events[2], 5)
        actions = [action(1, 5, animation='Sc_MLBODY_STND_1STEP_SIDWYSL_01')]
        result, _, _ = run([speech(100, 0, 6)], actions, 6, {100: 9})
        self.assertEqual(result.events[1], 5)

    def test_prop_sequence_is_not_split_at_old_facial_end(self):
        lines = [speech(100, 0, 4, gap=3), speech(200, 7, 2)]
        actions = [action(1, 2, 'CONNECT_HARDPOINTS'),
                   action(2, 3.8, animation='Sc_MLHEAD_BREATHE_01'),
                   action(3, 4.4, animation='Sc_MLHEAD_BASEPOSE_01')]
        for length in (2, 6):
            result, plan, _ = run(lines, actions, 9, {100: length, 200: 2})
            self.assertEqual(result.events, {1: 2, 2: 3.8, 3: 4.4})
            self.assertEqual(result.voices[200], max(7, length + 3))
            self.assertEqual(plan['timed_lines'], {'100': 7})

    def test_final_walk_sequence_crosses_facial_end_without_reordering(self):
        actions = [action(1, 3, duration=3, animation='Sc_MLBODY_WLKG_01'),
                   action(2, 6, duration=4, animation='Sc_MLBODY_WALK_STND_TRNS_01')]
        for length in (1, 8):
            result, _, _ = run([speech(100, 0, 4, gap=6)], actions, 10, {100: length})
            self.assertEqual(result.events, {1: 3, 2: 6})
            self.assertEqual(result.groups['MAIN'].get_time(), max(10, length + 6))

    def test_physical_block_keeps_walk_stop_and_cameras_across_lines(self):
        lines = [speech(100, 0, 4), speech(200, 4, 4), speech(300, 8, 2)]
        actions = [action(1, 3, duration=2, animation='Sc_MLBODY_WLKG_01'),
                   action(2, 5, animation='Sc_MLBODY_WALK_STND_TRNS_01'),
                   action(3, 4, 'SET_CAMERA', 'cam'), action(4, 8, 'SET_CAMERA', 'cam')]
        blocks = [dict(name='walk', start=0, end=8, comment='Walk across two lines.')]
        for length in (1, 4, 7):
            result, _, code = run(lines, actions, 10, {100: length, 200: length, 300: 2}, blocks=blocks)
            self.assertEqual(result.events[2] - result.events[1], 2)
            self.assertEqual(result.events[3], 4)
            self.assertEqual(result.voices[200], max(4, length))
            self.assertEqual(result.voices[300], max(8, max(4, length) + length))
            self.assertEqual(result.events[4], result.voices[300])
            self.assertIn('walk_group.append_time(1)', code)

    def test_background_exit_does_not_delay_foreground_dialogue(self):
        lines = [speech(100, 0, 4), speech(200, 4, 4)]
        actions = [action(1, 1), action(2, 6), action(3, 4, 'SET_CAMERA', 'cam')]
        blocks = [dict(name='background', start=0, end=6, comment='Background only.',
                       events=[1, 2], gate_dialogue=False)]
        result, _, _ = run(lines, actions, 8, {100: 1, 200: 1}, blocks=blocks)
        self.assertEqual(result.voices, {100: 0, 200: 1})
        self.assertEqual(result.events, {1: 1, 2: 6, 3: 1})
        self.assertEqual(result.groups['MAIN'].get_time(), 6)

    def test_physical_blocks_reject_unreviewable_boundaries(self):
        lines = [speech(100, 0, 4), speech(200, 4, 4)]
        for blocks in ([dict(name='bad', start=0, end=3)],
                       [dict(name='one', start=0, end=8), dict(name='two', start=4, end=8)]):
            with self.assertRaises(AssertionError):
                plan_relative_timing(lines, [], 8, {'cam'}, {'actor'}, blocks=blocks)

    def test_deleted_line_keeps_preceding_allocated_window(self):
        lines = [dict(speech(100, 0, 20), allocated_window=6), speech(300, 12, 2)]
        result, plan, _ = run(lines, [action(1, 5)], 14, {100: 9, 300: 2})
        self.assertEqual(plan['actions']['1']['delay'], -1)
        self.assertEqual(result.events[1], 8)
        self.assertEqual(result.voices[300], 9)

    def test_mount_reproduces_source_windows_and_retimes_late_motions(self):
        folder = Path(__file__).resolve().parents[3] / 'out/story_cutscenes/m03_m08/m06_mount'
        if not (folder / 'source.json').exists():
            self.skipTest('Audited mount fixture has not been prepared')
        source = json.loads((folder / 'source.json').read_text())
        spec = json.loads((folder / 'spec.json').read_text(encoding='utf-8'))
        actions = [(i, source['events'][i], f'        record({i}, group=MAIN, time_delay=t)')
                   for i in spec['actions']]
        plan = plan_relative_timing(spec['dialogue'], actions, source['duration'], spec['cameras'], spec['characters'])
        lengths = {int(k): v for k, v in plan['allocated_windows'].items()}
        lines = []
        emit_relative_timing(lines, spec['dialogue'], actions, plan,
                             lambda line: lines.append(f"        self.voice({line['event']})"))
        code = 'def execute(self):\n        main_group = self.groups[MAIN]\n' + '\n'.join(lines)

        def execute(lengths):
            result = Scheduler(lengths)
            namespace = dict(MAIN='MAIN', record=result.record)
            exec(compile(code, '<mount timing>', 'exec'), namespace)
            namespace['execute'](result)
            return result

        original = execute(lengths)
        self.assertEqual(original.events, {i: event[0] for i, event, _ in actions})
        self.assertEqual(original.groups['MAIN'].get_time(), 40)
        longer = execute({**lengths, 38: lengths[38] + 3})
        self.assertAlmostEqual(longer.events[44], 34.5)  # Still 2.5 seconds before facial ends.
        self.assertAlmostEqual(longer.events[41], 36.2)  # Still 0.8 seconds before facial ends.
        self.assertEqual(longer.events[45], 37)  # Next camera follows the longer line.
        self.assertEqual(longer.events[43], original.events[43])  # Early gesture retains its timer.
        self.assertEqual(longer.groups['MAIN'].get_time(), 43)

    def test_mission6_source_windows_and_physical_sequences(self):
        root = Path(__file__).resolve().parents[3] / 'out/story_cutscenes/m03_m08'
        names = ('m06_briefing', 'm06_lab_land', 'm06_order_deck', 'm06_prison_new', 'm06_offer_accept')
        for name in names:
            with self.subTest(scene=name):
                if not (root / name / 'source.json').exists():
                    self.skipTest('Audited mission 6 fixtures have not been prepared')
                source = json.loads((root / name / 'source.json').read_text())
                spec = json.loads((root / name / 'spec.json').read_text(encoding='utf-8'))
                actions = [(i, source['events'][i], f'        record({i}, group=MAIN, time_delay=t)') for i in spec['actions']]
                plan = plan_relative_timing(spec['dialogue'], actions, source['duration'], spec['cameras'], spec['characters'])
                lengths = {line['event']: plan['allocated_windows'][str(line['event'])] or line['gap']
                           for line in spec['dialogue']}
                emitted = []
                def voice(line):
                    emitted.append(f"        self.voice({line['event']}, append={line['window'] is not None})")
                    if line['window'] is None:
                        return f"self.lengths[{line['event']}]"
                emit_relative_timing(emitted, spec['dialogue'], actions, plan, voice)
                code = 'def execute(self):\n        main_group = self.groups[MAIN]\n' + '\n'.join(emitted)
                for scale in (1, .75, 1.5):
                    scheduler = Scheduler({i: length * scale for i, length in lengths.items()})
                    namespace = dict(MAIN='MAIN', record=scheduler.record)
                    exec(compile(code, '<mission 6 timing>', 'exec'), namespace)
                    namespace['execute'](scheduler)
                    self.assertEqual(set(scheduler.events), set(spec['actions']))
                    if scale == 1:
                        for i, event, _ in actions:
                            self.assertAlmostEqual(scheduler.events[i], event[0], places=5, msg=f'{name} event {i}')
                        self.assertAlmostEqual(scheduler.groups['MAIN'].get_time(), source['duration'], places=5)
                    for i, anchor in plan['actions'].items():
                        if anchor.get('reason') == 'late_independent_motion':
                            end = scheduler.voices[anchor['line']] + scheduler.lengths[anchor['line']]
                            self.assertAlmostEqual(scheduler.events[int(i)] - end, anchor['delay'], places=5)
                    if name == 'm06_prison_new':
                        # Before the fix this walk-to-stop ran BEFORE its walk.
                        self.assertAlmostEqual(scheduler.events[434] - scheduler.events[433], 5.6)
                        # Breathing/reset and cigarette smoke keep authored intervals.
                        self.assertAlmostEqual(scheduler.events[234] - scheduler.events[232], 1)
                        self.assertAlmostEqual(scheduler.events[232] - scheduler.events[236], .4)

    def test_mission7_review_preserves_choreography_and_removes_obsolete_slots(self):
        root = Path(__file__).resolve().parents[3] / 'out/story_cutscenes/m03_m08'
        removed_intervals = {'m07_offer': (55, 71)}
        names = ('m07_battleship', 'm07_check_artifact', 'm07_gunners', 'm07_offer',
                 'm07_reward', 'm07_omega13', 'm07_tau_arrival')
        for name in names:
            with self.subTest(scene=name):
                if not (root / name / 'spec.json').exists():
                    self.skipTest('Audited mission 7 fixtures have not been prepared')
                source = json.loads((root / name / 'source.json').read_text())
                spec = json.loads((root / name / 'spec.json').read_text(encoding='utf-8'))
                self.assertIsNotNone(spec.get('dialogue_review'), 'Build the current M07 review first')
                if name == 'm07_battleship':
                    self.assertEqual([line['index'] for line in spec['dialogue']], list(range(10, 181, 10)))
                    self.assertTrue({49, 50, 51, 52}.issubset(spec['actions']))
                    self.assertEqual(spec['dialogue_review']['removed_lines'], [])
                if name == 'm07_reward':
                    self.assertEqual([line['index'] for line in spec['dialogue']], list(range(10, 61, 10)))
                    self.assertTrue({66, 69}.issubset(spec['actions']))
                    self.assertEqual(spec['dialogue_review']['removed_lines'], [])
                plan = spec['relative_timing']
                actions = [(i, source['events'][i], f'        record({i}, group=MAIN, time_delay=t)') for i in spec['actions']]
                lengths = {line['event']: plan['allocated_windows'][str(line['event'])] or line['gap']
                           for line in spec['dialogue']}
                emitted = []
                def voice(line):
                    emitted.append(f"        self.voice({line['event']}, append={line['window'] is not None})")
                    if line['window'] is None:
                        return f"self.lengths[{line['event']}]"
                emit_relative_timing(emitted, spec['dialogue'], actions, plan, voice)
                code = 'def execute(self):\n        main_group = self.groups[MAIN]\n' + '\n'.join(emitted)
                for scale in (1, .75, 1.5):
                    scheduler = Scheduler({i: length * scale for i, length in lengths.items()})
                    namespace = dict(MAIN='MAIN', record=scheduler.record)
                    exec(compile(code, '<mission 7 timing>', 'exec'), namespace)
                    namespace['execute'](scheduler)
                    self.assertEqual(set(scheduler.events), set(spec['actions']))
                    finish = scheduler.groups['MAIN'].get_time()
                    self.assertTrue(all(-1e-6 <= t <= finish + 1e-6 for t in scheduler.events.values()))
                    if scale == 1:
                        cut_start, cut_end = removed_intervals.get(name, (0, 0))
                        for i, event, _ in actions:
                            expected = event[0] - (cut_end - cut_start if event[0] >= cut_end else 0)
                            self.assertAlmostEqual(scheduler.events[i], expected, places=5, msg=f'{name} event {i}')
                        self.assertAlmostEqual(finish, source['duration'] - cut_end + cut_start, places=5)
                    cameras = sorted((e[0], i) for i, e, _ in actions if e[1] == 'SET_CAMERA')
                    for (_, a), (_, b) in zip(cameras, cameras[1:]):
                        self.assertLessEqual(scheduler.events[a], scheduler.events[b] + 1e-6)
                    for i, anchor in plan['actions'].items():
                        if anchor.get('reason') == 'late_independent_motion':
                            end = scheduler.voices[anchor['line']] + scheduler.lengths[anchor['line']]
                            self.assertAlmostEqual(scheduler.events[int(i)] - end, anchor['delay'], places=5)
                    if name == 'm07_check_artifact':
                        for a, b, interval in ((36, 37, 2.6), (39, 40, 2.6), (43, 44, 3.4)):
                            self.assertAlmostEqual(scheduler.events[b] - scheduler.events[a], interval)
                    if name == 'm07_gunners':
                        self.assertAlmostEqual(scheduler.events[121] - scheduler.events[120], 1.05)
                        self.assertAlmostEqual(scheduler.events[104] - scheduler.events[89], 2.4)
                    if name == 'm07_battleship':
                        self.assertAlmostEqual(scheduler.events[85] - scheduler.events[80], 1)
                        self.assertAlmostEqual(scheduler.events[87] - scheduler.events[85], .6)
                    if name == 'm07_offer':
                        self.assertAlmostEqual(scheduler.events[107] - scheduler.events[105], 6)
                    if name == 'm07_omega13':
                        self.assertEqual([line['index'] for line in spec['dialogue']], [15, 20, 35, 40, 50, 60])


if __name__ == '__main__':
    unittest.main()
