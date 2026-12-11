# SPDX-License-Identifier: BSD-2-Clause
"""Run from fixture directory inside an Xvfb session; no remote tile resources."""
import json, subprocess, sys
from pathlib import Path
from statistics import median
from PIL import Image
root = Path.cwd()
renderer = Path(sys.argv[1]).resolve()

def period(image, y, lo, hi):
    red = [image.getpixel((x, y))[0] > image.getpixel((x, y))[2] for x in range(lo, hi)]
    edges = [i for i in range(1, len(red)) if red[i] != red[i-1]]
    if len(edges) < 3:
        raise AssertionError(f'not enough stripe boundaries: {edges}')
    return median(edges[i]-edges[i-2] for i in range(2, len(edges)))

results = []
for s in (1, 2):
    for m in (1, 2):
        for mode in ('constant', 'expression', 'solid'):
            for aa in (False, True) if mode != 'solid' else (False,):
                case = f's{s}-m{m}-{mode}-aa{int(aa)}'
                style = json.loads(Path(f'style{s}.json').read_text())
                style['sprite'] = (root/f'sprite{s}').as_uri()
                paint = style['layers'][1]['paint']
                paint['fill-antialias'] = aa
                if mode == 'expression':
                    paint['fill-pattern'] = ['get', 'pattern']
                elif mode == 'solid':
                    style['layers'][1]['paint'] = {'fill-color':'#00ff00','fill-antialias':False}
                path = root/f'{case}.json'
                path.write_text(json.dumps(style))
                output = root/f'{case}.png'
                subprocess.run([str(renderer), '--style', str(path), '--output', str(output), '--ratio', str(m), '--width','512','--height','512','--zoom','0','--lon','0','--lat','0','--cache',str(root/'probe-cache.sqlite')], check=True)
                image = Image.open(output).convert('RGBA')
                assert image.size == (512*m,512*m), (case,image.size)
                bg = period(image,32*m,0,512*m)
                expected = 64*m/s
                assert abs(bg-expected)<=1, (case,'background control',bg,expected)
                row = dict(case=case, sprite_ratio=s, map_ratio=m, mode=mode, antialias=aa, background=bg, expected=expected)
                if mode == 'solid':
                    center = image.getpixel((256*m,256*m))
                    assert center == (0,255,0,255), (case,'solid geometry control',center)
                    row['center'] = center
                else:
                    fill = period(image,256*m,140*m,372*m)
                    row.update(fill=fill, matches_desired=abs(fill-expected)<=1, matches_release_bug=abs(fill-64)<=1)
                results.append(row)
                print(json.dumps(row), flush=True)
Path('observations.json').write_text(json.dumps(results,indent=2))
patterns=[r for r in results if r['mode']!='solid']
assert len(patterns)==16 and len(results)==20
bad=[r for r in patterns if not r['matches_desired']]
print('CURRENT_BASELINE:',len(bad),'incorrect out of',len(patterns), 'pattern cases',flush=True)
if bad:
    assert len(bad)==8 and all(r['matches_release_bug'] for r in patterns), 'current behavior differs from historical release signature; inspect images'
    print('CURRENT_PATTERN_DPR_BUG_REPRODUCED', flush=True)
else:
    print('CURRENT_PATTERN_DPR_BUG_NOT_REPRODUCED', flush=True)
