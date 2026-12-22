"""Build separate, non-looping scripts. Keep the original room scripts intact."""
import copy
import struct
import numpy as np
from assets import child, optional, text, write_tree
from capture import OUT

# World axes at the exit. Zero displacement preserves the installed open pose.
# The lateral strokes align the interlocking edges with the reflected entry.
EXIT = {
    'Lev_DVER 01': ((1, 0, 0), 11.5044177),
    'Prav_DVER 01': ((-1, 0, 0), 13.9684232),
    'Niz_Dver 01': ((0, 1, 0), 2.843),
    'ExitDoorInsert': ((0, 1, 0), 6.07),
}


def scripts(root):
    return child(child(root, 'Animation'), 'Script')


def target(track):
    return text(child(track, 'Child name'))


def keys(track):
    channel = child(track, 'Channel')
    frames = np.frombuffer(child(channel, 'Frames').blob, '<f4').reshape(-1, 2)
    assert struct.unpack('<ifi', child(channel, 'Header').blob) == (len(frames), -1., 1)
    return frames.astype(float)


def new_clip(source, name, sequence):
    clip = copy.deepcopy(source)
    clip.name = 'Sc_' + name
    clip.children = []
    for index, (obj, template, frames) in enumerate(sequence):
        track = copy.deepcopy(template)
        track.name = 'Joint map ' + str(index)
        child(track, 'Child name').blob = obj.encode('ascii') + b'\0'
        channel = child(track, 'Channel')
        samples = np.array(frames, '<f4')
        samples[:, 0] -= samples[0, 0]
        assert np.all(np.diff(samples[:, 0]) > 0)
        child(channel, 'Header').blob = struct.pack('<ifi', len(samples), -1, 1)
        child(channel, 'Frames').blob = samples.tobytes()
        clip.children.append(track)
    return clip


def split(source, name, tracks, closing=None):
    opening = []
    returning = []
    for track in tracks:
        obj = target(track)
        frames = keys(track)
        if len(frames) == 4:
            assert frames[1, 1] == frames[2, 1] and frames[0, 1] == frames[-1, 1]
            forward, backward = frames[:2], frames[2:]
        elif closing:
            original, = [c for c in closing.children if target(c) == obj]
            forward = frames
            backward = keys(original)[1:3]
        else:
            forward = frames
            backward = frames[::-1].copy()
            backward[:, 0] = frames[-1, 0] - backward[:, 0]
        opening.append((obj, track, forward))
        returning.append((obj, track, backward))
    return [new_clip(source, name + '_open', opening), new_clip(source, name + '_close', returning)]


def library_bytes(header, root, clips):
    library = copy.copy(root)
    animation = copy.copy(child(root, 'Animation'))
    motions = copy.copy(scripts(root))
    library.children = [animation]
    animation.children = [motions]
    motions.children = clips
    return write_tree(header, [library])


def prepare(path, header, root):
    source = child(scripts(root), 'Sc_no loop')
    if 'station' in path.stem:
        clips = split(source, 'entry', source.children)
        ref = source.children[0]
        duration = keys(ref)[1, 0]
        opening, closing = [], []
        for obj, (_, travel) in EXIT.items():
            opening.append((obj, ref, [(0, travel), (duration, 0)]))
            closing.append((obj, ref, [(0, 0), (duration, travel)]))
        clips += [new_clip(source, 'exit_open', opening), new_clip(source, 'exit_close', closing)]
    elif 'outpost' in path.stem:
        entry, exit_ = source.children
        assert target(entry) == 'door01' and target(exit_) == 'door02'
        clips = split(source, 'entry', [entry]) + split(source, 'exit', [exit_])
    else:
        assert 'battleship' in path.stem
        clips = split(source, 'gate', source.children, optional(scripts(root), 'Sc_close doors'))

    file = OUT / 'clips' / (path.stem + '.anm')
    file.parent.mkdir(exist_ok=True)
    file.write_bytes(library_bytes(header, root, clips))
    return file, clips
