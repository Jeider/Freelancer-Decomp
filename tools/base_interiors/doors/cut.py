"""Cut authored hangar tracks directly from installed deck CMPs."""
import csv
import json
import numpy as np
from assets import child, digest, geometry, optional, read_tree, text
from capture import DATA, OUT, HERE, sampler, model
from clips import keys, library_bytes, new_clip, scripts, target

FOLDER = OUT / 'by_door'
STEPS = 100


def cut_track(track, closing):
    name = target(track)
    frames = keys(track)
    hold = None
    if len(frames) == 4:
        assert frames[1, 1] == frames[2, 1] and frames[0, 1] == frames[-1, 1]
        opening = frames[:2]
        hold = frames[1:3]
        close = frames[2:]
        origin = 'Sc_no loop'
    elif closing is not None:
        close_track, = [c for c in closing.children if target(c) == name]
        original = keys(close_track)
        assert np.array_equal(original[0], original[1]) and original[-1, 1] == original[-2, 1]
        opening = frames
        close = original[1:3]
        origin = closing.name
    else:
        opening = frames
        close = frames[::-1].copy()
        close[:, 0] = frames[-1, 0] - close[:, 0]
        origin = 'reverse'
    assert np.allclose(close[:, 1][[0, -1]], opening[:, 1][[-1, 0]])
    return opening, hold, close, origin


def write_clip(folder, header, root, clip):
    folder.mkdir(parents=True, exist_ok=True)
    file = folder / (clip.name[3:] + '.anm')
    file.write_bytes(library_bytes(header, root, [clip]))
    restored, = scripts(read_tree(file.read_bytes())[1][0]).children
    assert restored.name == clip.name
    assert [target(t) for t in restored.children] == [target(t) for t in clip.children]
    for track, saved in zip(clip.children, restored.children):
        assert np.array_equal(keys(track), keys(saved))
        assert child(track, 'Parent name').blob == child(saved, 'Parent name').blob
    return file


def verify(run, path, clips, files, names):
    poses = {}
    for kind, clip in clips.items():
        duration, frames = model(run, path, clip.name, STEPS, files[kind])
        expected = max(keys(t)[-1, 0] for t in clip.children)
        assert abs(duration - expected) < .001
        motion = np.array([[frames[i][n] for n in names] for i in range(STEPS+2)])
        assert np.isfinite(motion).all()
        assert np.max(abs(motion[-2]-motion[-1])) < .001
        poses[kind] = motion[:-1]
    assert np.max(abs(poses['open']-poses['close'][::-1])) < .001, (path, names)
    if 'hold' in poses:
        assert np.max(abs(poses['hold']-poses['open'][-1])) < .001
    return poses


def export(run, path):
    header, (root,) = read_tree(path.read_bytes())
    original = child(scripts(root), 'Sc_no loop')
    closing = optional(scripts(root), 'Sc_close doors')
    meshes = geometry(root)
    folder = FOLDER / path.stem
    record = dict(model=str(path), sha256=digest(path), source=original.name, doors=[])
    viewer = []
    groups = []
    if 'outpost' in path.stem:
        for track in original.children:
            groups.append((target(track), [track]))
    else:
        groups.append(('gate', original.children))
    combined = []
    for group, tracks in groups:
        names = [target(t) for t in tracks]
        source = [cut_track(t, closing) for t in tracks]
        assert len({s[3] for s in source}) == 1
        reverse = source[0][3] == 'reverse'
        kinds = ['open', 'hold', 'close'] if source[0][1] is not None else ['open', 'close']
        clips, files = {}, {}
        channels = []
        for track, parts in zip(tracks, source):
            obj = target(track)
            individual = {}
            channel = dict(name=obj, parent=text(child(track, 'Parent name')),
                           source_keys=keys(track).tolist(), files={})
            for k, frames in zip(('open', 'hold', 'close'), parts[:3]):
                if frames is None:
                    continue
                suffix = 'close_reverse' if k == 'close' and reverse else k
                clip = new_clip(original, obj + '_' + suffix, [(obj, track, frames)])
                file = write_clip(folder / obj, header, root, clip)
                channel['files'][k] = str(file)
                individual[k] = clip
                if len(names) == 1:
                    clips[k] = clip
                    files[k] = file
            if len(names) > 1:
                verify(run, path, individual, channel['files'], [obj])
            channels.append(channel)
        if len(names) > 1:
            for k, index in zip(('open', 'hold', 'close'), range(3)):
                if k not in kinds:
                    continue
                suffix = 'close_reverse' if k == 'close' and reverse else k
                seq = [(target(t), t, parts[index]) for t, parts in zip(tracks, source)]
                clips[k] = new_clip(original, group + '_' + suffix, seq)
                files[k] = write_clip(folder / group, header, root, clips[k])
        combined.extend(clips.values())
        poses = verify(run, path, clips, files, names)
        values = {k:float(keys(c.children[0])[-1, 0]) for k,c in clips.items()}
        for clip in clips.values():
            assert len({keys(t)[-1, 0] for t in clip.children}) == 1
        item = dict(group=group, names=names, channels=channels, close_source=source[0][3],
                    files={k:str(v) for k,v in files.items()}, seconds=values)
        record['doors'].append(item)
        viewer.append(dict(deck=path.stem, **item,
                      triangles=[meshes[n].reshape(-1, 3).round(5).tolist() for n in names],
                      opening=poses['open'].round(7).tolist(), closing=poses['close'].round(7).tolist()))
    assembly = folder / (path.stem + '.anm')
    assembly.write_bytes(library_bytes(header, root, combined))
    record['library'] = str(assembly)
    record['library_sha256'] = digest(assembly)
    assert record['sha256'] == digest(path)
    print(path.stem, [(d['group'], d['names'], d['close_source']) for d in record['doors']], flush=True)
    return record, viewer


def render():
    js = (FOLDER / 'motion.json').read_text(encoding='utf8')
    page = (HERE / 'doors.html').read_text(encoding='utf8')
    (FOLDER / 'index.html').write_text(page.replace('/*DOORS*/[]', js), encoding='utf8')


def main():
    FOLDER.mkdir(parents=True, exist_ok=True)
    records, preview = [], []
    with sampler() as run:
        for path in sorted((DATA/'BASES').rglob('*_deck.cmp')):
            if not any(k in path.stem for k in ('station_deck','battleship_deck','outpost_deck')):
                continue
            record, tracks = export(run, path)
            records.append(record)
            preview.extend(tracks)
    (FOLDER / 'sources.json').write_text(json.dumps(records, indent=2), encoding='utf8')
    (FOLDER / 'motion.json').write_text(json.dumps(preview, separators=(',', ':')), encoding='utf8')
    with (FOLDER / 'cuts.csv').open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['deck','group','channel','parent','motion','source','seconds','file'])
        for d in preview:
            for channel in d['channels']:
                for k, file in channel['files'].items():
                    writer.writerow([d['deck'], d['group'], channel['name'], channel['parent'], k,
                                     d['close_source'] if k=='close' else 'Sc_no loop', d['seconds'][k], file])
    if (HERE / 'doors.html').exists():
        render()


if __name__ == '__main__':
    main()
