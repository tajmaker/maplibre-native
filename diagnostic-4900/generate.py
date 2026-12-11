# SPDX-License-Identifier: BSD-2-Clause
# Original synthetic stripe fixture; no external artwork.
from PIL import Image
import json
from pathlib import Path
for sprite_ratio in (1, 2):
    p = Path(f'sprite{sprite_ratio}')
    im = Image.new('RGBA',(64,64))
    im.paste((220,45,45,255),(0,0,32,64))
    im.paste((30,75,220,255),(32,0,64,64))
    meta = {'stripe':{'x':0,'y':0,'width':64,'height':64,'pixelRatio':sprite_ratio}}
    for suffix in ('','@2x'):
        im.save(str(p)+suffix+'.png')
        Path(str(p)+suffix+'.json').write_text(json.dumps(meta))
    style={'version':8,'sprite':f'https://fixture.invalid/sprite{sprite_ratio}', 'sources':{'box':{'type':'geojson','data':{'type':'Feature','properties':{'pattern':'stripe'},'geometry':{'type':'Polygon','coordinates':[[[-90,-66], [90,-66], [90,66], [-90,66], [-90,-66]]]}}}},'layers':[{'id':'bg','type':'background','paint':{'background-pattern':'stripe'}},{'id':'fill','type':'fill','source':'box','paint':{'fill-pattern':'stripe','fill-antialias':False}}]}
    Path(f'style{sprite_ratio}.json').write_text(json.dumps(style,indent=2))
