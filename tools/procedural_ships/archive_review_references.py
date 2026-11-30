"""Pin explicitly user-supplied ship review attachments before Temp is cleared.

Only these conversation-provided filenames are read; never sweep the clipboard
folder or copy unrelated user attachments. Existing references are immutable.
"""
import hashlib
import json
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[2]
TEMP = Path('C:/Users/Freel/AppData/Local/Temp')
DEST = ROOT/'out/ship_design/references/user_review_history'
GROUPS = {
    'rh_family': '''Int7zq niElmj 8TNymS urPHpN OAOhvY rcZwBE H7wSKc aXM9Wg Dva28k'''.split(),
    'bw_family': '''tMU3v6 C4lKxF VIKfzf tnkfw2 yNiHfC sB2GeB b0eMtY LHV03V wsLQ8Z
        BxysBr rLYnty OdKAzd dRbPLL Sn5L1t 73Mz3g cb2gdY 25J9f2 uaWAdF E2yg7l TevU93
        FpNR4r DkUXtX VYaDY2 q9OrBR wWaQ61 dWhaQe e9OmMv A55yvn i3NiJQ a6RzQP LkJzmd
        Fng5pL QaDpJV pbQHb4 5fzYfH 8v6cMZ f5GqAo CrSQBB j2EtFu QyraGp F8kgGH ghEfMe
        8PCPvQ 74QHg7 TsflrE SxhpnP 5g7onO wKCehc c6ds5m RaMwFx hnwMhC pwiqRP p2PDW0
        vVKXlE SvEo3q 3Y7g6z VBoNRd mTYwtV R3w0Ws AM1Fbm tr8Ulz 3ko08u 4jpbaF E9Ivrc
        pUwxfX 7bEqkD 36Dhpx EzfdwS NcCROt JDKr7S Ifi2sK I5wSvw YnRQ3K h14MoN c5t02y
        RvjHDD 0ya7tX keyWYR UH6KgG C5fadw v5TY0c oNz9T3 2JWABv MI5wfD pWYl2s zGVVxv
        2hRKj1 WTa0Ty cR7ZIM PLyrNu loqrH0 8SS1nr dEQ5lo rMpDFa oc8N3I jNXjeA B9SgIy
        z0gCpt Z2fosK Awf9Ww Is6XsX'''.split(),
}
PINNED = {
    'tMU3v6': ('out/ship_design/bw_family/elite/references/b04_shape_review/user_side_profile_20261119.png',
               '3e77f3718f289451e2e559b4e3fa7ffaf3826bde983583aa219ef5cdb9268ab7'),
    'C4lKxF': ('out/ship_design/bw_family/elite/references/b04_shape_review/user_wing_sweep_20261119.png',
               'a23187eaeaaae466aca91b30381468d5c6645e4355c76a5e33c96ed85f92280f'),
    'aXM9Wg': ('out/ship_design/rh_fighter/references/wireframe_review/20261119_user_01.png',
               'dd9a3be1f5e0caa046486d616d52e24b417827a50dc5a09daf410198a9be49c7'),
    'Dva28k': ('out/ship_design/rh_fighter/references/wireframe_review/20261119_user_02.png',
               'fbd7e7d5fb1964c0777a9927c60ec0f8b0da5af7197216ddb5281c0bd0d34ea8'),
}


def main():
    records = []
    for group, names in GROUPS.items():
        target_root = DEST/group
        target_root.mkdir(parents=True, exist_ok=True)
        for ordinal, name in enumerate(names, 1):
            src = TEMP/('codex-clipboard-'+name+'.png')
            dst = target_root/src.name
            entry = dict(group=group, order=ordinal, original_path=str(src), project_copy=str(dst))
            read_source = src
            if not src.is_file() and name in PINNED:
                reference, expected = PINNED[name]
                read_source = ROOT/reference
                if hashlib.sha256(read_source.read_bytes()).hexdigest() != expected:
                    raise RuntimeError('Pinned reference no longer matches its recorded hash: '+str(read_source))
                entry['recovered_from_project_copy'] = str(read_source)
            if read_source.is_file():
                sha = hashlib.sha256(read_source.read_bytes()).hexdigest()
                if dst.exists() and hashlib.sha256(dst.read_bytes()).hexdigest() != sha:
                    raise RuntimeError('Reference changed; preserve both versions: '+str(dst))
                if not dst.exists():
                    shutil.copy2(read_source, dst)
                if hashlib.sha256(dst.read_bytes()).hexdigest() != sha:
                    raise RuntimeError('Reference copy verification failed: '+str(dst))
                entry.update(status='preserved', sha256=sha, bytes=dst.stat().st_size)
            elif dst.is_file():
                entry.update(status='preserved', sha256=hashlib.sha256(dst.read_bytes()).hexdigest(), bytes=dst.stat().st_size)
            else:
                entry['status'] = 'source_missing'
            records.append(entry)
    manifest = dict(captured_on='2026-11-27', purpose='Original user ship review screenshots, diagrams and texture crops',
                    references=records, metadata_only_for_missing_sources=True)
    (DEST/'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2)+'\n', encoding='utf8')
    print(json.dumps(dict(preserved=sum(r['status']=='preserved' for r in records),
                          missing=sum(r['status']=='source_missing' for r in records), manifest=str(DEST/'manifest.json'))))


if __name__ == '__main__':
    main()
