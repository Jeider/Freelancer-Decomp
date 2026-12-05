"""Read F3 transitions from an existing process. Never writes or pauses it."""
import datetime
import json
import struct
import time


def capture(a, modules):
    read, u32 = a['read'], a['u32']
    a['symbols'].clear()
    for mask in (b'*PlayerRoute*', b'*G_PlayerShipWatcher*', b'*G_SpaceApp*'):
        assert a['d'].SymEnumSymbols(a['handle'], a['base'], mask, a['visit'], None)
    symbols = {s['name'].split('::')[-1]: s for s in a['symbols']}
    out = a['args'].output.resolve()
    assert out.is_relative_to(a['ROOT'] / 'out')
    out.parent.mkdir(parents=True, exist_ok=True)
    previous = None
    start = time.monotonic()
    with out.open('w', encoding='utf-8') as stream:
        while time.monotonic() - start < 30:
            try:
                row = {}
                for key in ('state', 'mooringTarget', 'mooringNative', 'internal'):
                    s = symbols[key]
                    row[key] = int.from_bytes(read(s['address'], s['size']), 'little')
                row['callback'] = struct.unpack('<i', read(symbols['mooringCallback']['address'] + 4, 4))[0]
                # Verified x86 layouts: SpaceApp, CShip, IBehaviorManager, DockBehavior.
                app = symbols['G_SpaceApp']['address']
                row['pending'] = read(app + 0xbaa, 1)[0]
                row['camera_offset'] = hex(u32(app + 0xba0) - app)
                watched = u32(symbols['G_PlayerShipWatcher']['address'])
                if watched:
                    ship = u32(watched - 8 + 0x10)
                    manager = u32(ship + 0x194)
                    row['controls'] = u32(ship + 0x190)
                    if manager:
                        row['behavior'] = u32(manager + 0xc0)
                        row['lock'] = read(manager + 0xbc, 1)[0]
                        row['port_flag'] = read(manager + 0x169, 1)[0]
                        row['port_status'] = u32(manager + 0x16c)
                        row['result'] = list(struct.unpack('<2i', read(manager + 0x118, 8)))
                        dock = u32(manager + 0x190)
                        if dock:
                            row['dock_mode'] = u32(dock + 0x320)
                            row['dock_substate'] = u32(dock + 0x440)
                if row != previous:
                    previous = row.copy()
                    row['utc'] = datetime.datetime.now(datetime.timezone.utc).isoformat()
                    stream.write(json.dumps(row) + '\n')
                    stream.flush()
                    print(json.dumps(row), flush=True)
            except (OSError, KeyError) as error:
                print(repr(error), flush=True)
                break
            time.sleep(.002)
