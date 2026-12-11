"""Collision-only follow-up: new geometries, no repetition of the spacing test."""
import argparse, json, pathlib, subprocess
from PIL import Image

# Reuse the exact already-validated synthetic resources. Load only definitions;
# probe.py is made import-safe by the companion guard patch.
from probe import generate

CX=CY=.08789
# Separate labels horizontally at the same latitude: no screen-edge ambiguity.
# Near field uses stronger pitch-perspective magnification than the previous test.
CASES={'near':(-.10,[.030,.050]), 'far':(.28,[.052,.080])}

def mask(path,color):
    im=Image.open(path).convert('RGB')
    assert im.size==(768,512),path
    if color=='red': return {(i%768,i//768) for i,(r,g,b) in enumerate(im.getdata()) if r>150 and g<100 and b<100}
    return {(i%768,i//768) for i,(r,g,b) in enumerate(im.getdata()) if b>150 and r<100 and g<100}

def bounds(points):
    assert points
    return min(x for x,y in points),min(y for x,y in points),max(x for x,y in points),max(y for x,y in points)

def full(points):
    if not points: return False
    x0,y0,x1,y1=bounds(points)
    xs=sorted({x for x,y in points})
    runs=1+sum(b!=a+1 for a,b in zip(xs,xs[1:]))
    return runs==5 and len(points)>100 and min(x0,y0,767-x1,511-y1)>=8

def render(exe,root):
    root.mkdir(parents=True,exist_ok=True)
    generate(root)
    def job(name,lat,sep,which,allow,camera_lat=CY):
        style={'version':8,'glyphs':(root/'glyphs').as_uri()+'/{fontstack}/{range}.pbf',
               'sprite':(root/'sprite').as_uri(),'sources':{},
               'layers':[{'id':'bg','type':'background','paint':{'background-color':'white'}}]}
        for color,offset in [('red',-sep/2),('blue',sep/2)]:
            if color not in which: continue
            x=CX+offset
            style['sources'][color]={'type':'geojson','data':{'type':'FeatureCollection','features':[
                {'type':'Feature','properties':{},'geometry':{'type':'LineString',
                 'coordinates':[[x-.035,lat],[x+.035,lat]]}}]}}
            style['layers'].append({'id':color,'type':'symbol','source':color,
               'layout':{'symbol-placement':'line-center','symbol-spacing':500,'text-font':['Probe'],
                         'text-field':'HHHHH','text-size':24,'text-rotation-alignment':'map',
                         'text-pitch-alignment':'viewport','text-allow-overlap':allow},
               'paint':{'text-color':color}})
        s=root/(name+'.json'); s.write_text(json.dumps(style))
        with (root/(name+'.log')).open('w') as log:
            subprocess.run([str(exe),'-s',str(s),'-o',str(root/(name+'.png')),
                '-c',str(root/'cache.sqlite'),'-w','768','-h','512','-x',str(CX),'-y',str(camera_lat),
                '-z','11','-p','60'],stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60)
    for label,(delta,seps) in CASES.items():
        for sep in seps:
            name=f'{label}-{sep:.3f}'
            # Solos run with collisions enabled: demonstrate actual placement and full visibility
            # rather than an allow-overlap override masking an inability to place.
            for color in ['red','blue']:
                job(name+'-'+color,CY+delta,sep,[color],False)
            job(name+'-pair',CY+delta,sep,['red','blue'],False)
def compare(frozen, revised):
    for label,(_,seps) in CASES.items():
        for sep in seps:
            name=f'{label}-{sep:.3f}'
            contact=sep==seps[0]
            for root in [frozen,revised]:
                a=mask(root/(name+'-red.png'),'red')
                b=mask(root/(name+'-blue.png'),'blue')
                pa=mask(root/(name+'-pair.png'),'red')
                pb=mask(root/(name+'-pair.png'),'blue')
                assert full(a) and full(b), (root,name,'solo clipping/placement')
                both=len(pa)>20 and len(pb)>20
                overlap=len(a&b)
                gap=bounds(b)[0]-bounds(a)[2]-1
                print(root.name,name,'solo overlap',overlap,'gap',gap,'pair counts',len(pa),len(pb),flush=True)
                if root==frozen:
                    old_a,old_b=a,b
                    assert overlap>=4 if contact else gap>=24
                    assert both == (label=='far' or not contact)
                else:
                    assert a==old_a and b==old_b,(name,'solo ink changed')
                    if contact:
                        assert overlap>=4 and not both and (pa==a or pb==b),(name,'contact not rejected')
                    else:
                        assert gap>=24 and pa==a and pb==b,(name,'clear-gap excessive rejection')
    print('PASS four scoped collision cases; no broader claim')

if __name__=='__main__':
    p=argparse.ArgumentParser()
    s=p.add_subparsers(dest='command',required=True)
    r=s.add_parser('render');r.add_argument('exe',type=pathlib.Path);r.add_argument('root',type=pathlib.Path)
    c=s.add_parser('compare');c.add_argument('frozen',type=pathlib.Path);c.add_argument('revised',type=pathlib.Path)
    args=p.parse_args()
    if args.command=='render':render(args.exe.resolve(),args.root.resolve())
    else:compare(args.frozen,args.revised)

