"""New curved/reversed and offset-only fixtures; no old straight-line cases."""
import argparse, json, math, pathlib, subprocess
from PIL import Image
from probe import generate, blob, integer

CX=CY=.08789
LAT=CY+.22
SHAPE=[(-.040,.004),(-.022,-.003),(-.008,.001),(.008,.001),(.022,-.003),(.040,.004)]
CASES={'curve-contact':(.042,False),'curve-clear':(.080,False),
       'offset-contact':(.042,True),'offset-clear':(.080,True)}
COLORS=['red','blue']

def resources(root):
    # Keep the exact previous H SDF, sprite and metrics; add narrow I with
    # a different advance so forward/reversed endpoint lengths are asymmetric.
    generate(root)
    p=root/'glyphs'/'Probe'/'0-255.pbf'
    old=p.read_bytes()
    # The existing generator writes a single outer length-delimited field 1.
    i=1
    length=shift=0
    while True:
        b=old[i]; i+=1; length|=(b&127)<<shift
        if not b&128:break
        shift+=7
    assert old[0]==10 and i+length==len(old)
    pixels=[]
    for y in range(22):
        for x in range(11):
            d=min(x-2.5,7.5-x,y-2.5,18.5-y)
            pixels.append(max(0,min(255,round(191+d*32))))
    glyph=b''.join([integer(1,73),blob(2,bytes(pixels)),integer(3,5),
                   integer(4,16),integer(5,0),integer(6,32),integer(7,12)])
    p.write_bytes(blob(1,old[i:]+blob(3,glyph)))

def render(exe,root):
    root.mkdir(parents=True,exist_ok=True)
    resources(root)
    def job(name,sep,colors,offset=False,forward=False,keep=True,allow=False):
        style={'version':8,'glyphs':(root/'glyphs').as_uri()+'/{fontstack}/{range}.pbf',
               'sprite':(root/'sprite').as_uri(),'sources':{},
               'layers':[{'id':'bg','type':'background','paint':{'background-color':'white'}}]}
        for color,sign in [('red',-1),('blue',1)]:
            if color not in colors: continue
            x=CX+sign*sep/2
            coords=[[x+dx,LAT+dy] for dx,dy in SHAPE]
            # Test the real reversed coordinate order with keep-upright=true.
            # Offset cases are forward to isolate the offset fallback.
            if color=='red' and not offset and not forward: coords.reverse()
            style['sources'][color]={'type':'geojson','data':{'type':'FeatureCollection','features':[
                {'type':'Feature','properties':{},'geometry':{'type':'LineString','coordinates':coords}}]}}
            layout={'symbol-placement':'line-center','symbol-spacing':500,'text-font':['Probe'],
                    'text-field':'IHHHH','text-size':24,'text-rotation-alignment':'map',
                    'text-pitch-alignment':'viewport','text-keep-upright':keep,
                    'text-allow-overlap':allow}
            if offset:layout['text-offset']=[0,.5]
            style['layers'].append({'id':color,'type':'symbol','source':color,'layout':layout,
                                    'paint':{'text-color':color}})
        s=root/(name+'.json'); s.write_text(json.dumps(style))
        with (root/(name+'.log')).open('w') as log:
            subprocess.run([str(exe),'-s',str(s),'-o',str(root/(name+'.png')),
                '-c',str(root/'cache.sqlite'),'-w','768','-h','512','-x',str(CX),'-y',str(CY),
                '-z','11','-p','60'],stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60)
        assert (root/(name+'.png')).is_file()
    for name,(sep,offset) in CASES.items():
        for color in COLORS: job(name+'-'+color,sep,[color],offset)
        job(name+'-pair',sep,COLORS,offset)
    # Same location and curve as red contact: negative orientation control,
    # and forward reference for the offset displacement.
    job('forward-control',.042,['red'],forward=True)
    job('reversed-no-upright',.042,['red'],keep=False,allow=True)

def mask(path,color):
    im=Image.open(path).convert('RGB')
    assert im.size==(768,512),path
    return {(i%768,i//768) for i,(r,g,b) in enumerate(im.getdata())
            if (r>150 and g<100 and b<100 if color=='red' else b>150 and g<100 and r<100)}

def bbox(m):
    return min(x for x,y in m),min(y for x,y in m),max(x for x,y in m),max(y for x,y in m)

def components(m):
    remaining=set(m); result=[]
    while remaining:
        seed=remaining.pop(); stack=[seed]; comp={seed}
        while stack:
            x,y=stack.pop()
            for dx in [-1,0,1]:
                for dy in [-1,0,1]:
                    pos=x+dx,y+dy
                    if pos in remaining:
                        remaining.remove(pos);comp.add(pos);stack.append(pos)
        if len(comp)>=4:result.append(comp)
    return sorted(result,key=lambda q:sum(x for x,y in q)/len(q))

def inspect(m):
    if not m:return False,[],None
    bb=bbox(m);c=components(m);sizes=[len(x) for x in c]
    valid=len(c)==5 and min(bb[0],bb[1],767-bb[2],511-bb[3])>=8 and min(sizes)>=12
    marker=sizes.index(min(sizes)) if valid and min(sizes)<.75*sorted(sizes)[1] else None
    return valid,sizes,marker

def shift(m):
    return sum(y for x,y in m)/len(m)

def compare(frozen,trial):
    failures=[]
    def check(ok,*msg):
        print('PASS' if ok else 'HOLD',*msg,flush=True)
        if not ok:failures.append(msg)
    old={}
    for root in [frozen,trial]:
        for name,(sep,offset) in CASES.items():
            a=mask(root/(name+'-red.png'),'red'); b=mask(root/(name+'-blue.png'),'blue')
            pa=mask(root/(name+'-pair.png'),'red');pb=mask(root/(name+'-pair.png'),'blue')
            va,sa,ia=inspect(a);vb,sb,ib=inspect(b)
            check(va and vb and ia==0 and ib==0,root.name,name,'full upright solos',sa,sb,ia,ib)
            overlap=len(a&b);gap=bbox(b)[0]-bbox(a)[2]-1 if a and b else -999
            both=len(pa)>20 and len(pb)>20
            print(root.name,name,'overlap',overlap,'gap',gap,'pair',len(pa),len(pb))
            # Pair-vs-solo assertions: not merely pixel differences.
            if 'contact' in name:
                check(overlap>=4,root.name,name,'actual solid ink intersection')
                if root==trial and not offset:
                    check((pa==a and not pb) or (pb==b and not pa),name,'one complete surviving label')
            else:
                check(gap>=24,root.name,name,'clear gap')
                check(pa==a and pb==b,root.name,name,'both complete labels')
            if root==frozen:old[name]=(a,b,pa,pb)
            elif offset:check((a,b,pa,pb)==old[name],name,'unchanged frozen offset fallback')
            else:
                check((a,b)==old[name][:2],name,'unchanged solo glyph geometry')
        forward=mask(root/'forward-control.png','red')
        reverse=mask(root/'curve-contact-red.png','red')
        disabled=mask(root/'reversed-no-upright.png','red')
        f,fs,fi=inspect(forward);r,rs,ri=inspect(reverse);d,ds,di=inspect(disabled)
        check(f and r and d and fi==0 and ri==0 and di==4,
              root.name,'visible keep-upright negative control',fs,rs,ds,fi,ri,di)
        if f and r:
            check(all(abs(x-y)<=3 for x,y in zip(bbox(forward),bbox(reverse))),
                  root.name,'reversal preserves visible footprint')
        shifted=mask(root/'offset-contact-red.png','red')
        check(bool(forward and shifted) and abs(shift(shifted)-shift(forward))>=5,
              root.name,'nonzero offset causes visible displacement')
    if failures:raise SystemExit('HOLD: '+str(len(failures))+' fixture/oracle failures')
    print('PASS scoped curved and offset controls; no broad collision claim')

if __name__=='__main__':
    p=argparse.ArgumentParser()
    s=p.add_subparsers(dest='command',required=True)
    r=s.add_parser('render');r.add_argument('exe',type=pathlib.Path);r.add_argument('root',type=pathlib.Path)
    c=s.add_parser('compare');c.add_argument('frozen',type=pathlib.Path);c.add_argument('trial',type=pathlib.Path)
    args=p.parse_args()
    if args.command=='render':render(args.exe.resolve(),args.root.resolve())
    else:compare(args.frozen,args.trial)
