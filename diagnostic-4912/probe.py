"""Offline mbgl-render probe. Requires Python/Pillow and a built native renderer."""
import argparse, json, math, pathlib, statistics, subprocess
from PIL import Image, ImageChops

def vi(v):
    b=bytearray()
    while v>127:
        b.append((v&127)|128); v >>= 7
    return bytes(b)+bytes([v])
def integer(f,v): return vi(f*8)+vi(v)
def blob(f,v): return vi(f*8+2)+vi(len(v))+v
def generate(root):
    # Synthetic 10x16 rectangle with 24 design-unit advance; 3-pixel SDF border.
    pixels=[]
    for y in range(22):
        for x in range(16):
            d=min(x-2.5,12.5-x,y-2.5,18.5-y)
            pixels.append(max(0,min(255,round(191+d*32))))
    g=b''.join([integer(1,72),blob(2,bytes(pixels)),integer(3,10),
                integer(4,16),integer(5,0),integer(6,32),integer(7,24)])
    glyph=root/'glyphs'/'Probe'/'0-255.pbf'
    glyph.parent.mkdir(parents=True,exist_ok=True)
    glyph.write_bytes(blob(1,blob(1,b'Probe')+blob(2,b'0-255')+blob(3,g)))
    Image.new('RGBA',(12,12),(0,0,0,255)).save(root/'sprite.png')
    (root/'sprite.json').write_text(json.dumps({'dot':{'x':0,'y':0,'width':12,'height':12,'pixelRatio':1}}))

def render(exe,root):
    root.mkdir(parents=True,exist_ok=True)
    generate(root)
    cx,cy=.08789,.08789
    def feature(x,y,point):
        return {'type':'Feature','properties':{},'geometry':{'type':'Point' if point else 'LineString',
          'coordinates':[x,y] if point else [[x-.035,y],[x+.035,y]]}}
    def job(name,lat,mode,pitch=60,collision=None):
        point=mode=='point'
        layout={'symbol-placement':'point' if point else ('line' if mode=='line-repeat' else 'line-center'),
                'symbol-spacing':500,
                'text-font':['Probe'],'text-field':'HHHHH','text-size':24,
                'text-rotation-alignment':'viewport' if point else 'map',
                'text-pitch-alignment':'map' if mode=='map' else 'viewport',
                'text-allow-overlap':True}
        if mode=='icon':
            layout={'symbol-placement':'line-center','icon-image':'dot','icon-size':2,
                    'icon-rotation-alignment':'map','icon-pitch-alignment':'viewport','icon-allow-overlap':True}
        base={'version':8,'glyphs':(root/'glyphs').as_uri()+'/{fontstack}/{range}.pbf',
              'sprite':(root/'sprite').as_uri(),'sources':{},
              'layers':[{'id':'bg','type':'background','paint':{'background-color':'white'}}]}
        def add(key,x,y,color,allow):
            base['sources'][key]={'type':'geojson','data':{'type':'FeatureCollection','features':[feature(x,y,point)]}}
            l=dict(layout)
            if mode!='icon': l['text-allow-overlap']=allow
            base['layers'].append({'id':key,'type':'symbol','source':key,'layout':l,
             'paint':{} if mode=='icon' else {'text-color':color}})
        if collision is None:
            add('a',cx,lat,'black',True)
        else:
            separation,allow=collision
            add('a',cx-.003,lat,'red',allow)
            add('b',cx+.003,lat+separation,'blue',allow)
        s=root/(name+'.json'); s.write_text(json.dumps(base))
        png=root/(name+'.png')
        with (root/(name+'.log')).open('w') as log:
            subprocess.run([str(exe),'-s',str(s),'-o',str(png),'-c',str(root/'cache.sqlite'),
                '-w','768','-h','512','-x',str(cx),'-y',str(cy),'-z','11','-p',str(pitch)],
                stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60)
        assert png.is_file(),name
    for label,lat in [('near',cy-.07),('center',cy),('far',cy+.28)]:
        for mode in ['line','line-repeat','point','map','icon']:
            job(label+'-'+mode,lat,mode)
        for suffix,sep,allow in [('overlap',.004,True),('blocked',.004,False),('separate',.07,False)]:
            job(label+'-collision-'+suffix,lat,'line',collision=(sep,allow))
    for mode in ['line','line-repeat','point']: job('flat-'+mode,cy,mode,pitch=0)

def measure(path):
    im=Image.open(path).convert('RGB')
    assert im.size==(768,512),path
    # Only black pixels, no background or debug-overlay measurement.
    xs=[sum(max(im.getpixel((x,y)))<100 for y in range(im.height)) for x in range(im.width)]
    spans=[]
    for x,n in enumerate(xs):
        if n and (not spans or spans[-1][-1]!=x-1): spans.append([])
        if n: spans[-1].append(x)
    assert len(spans)==5,(path,[(s[0],s[-1]) for s in spans])
    centers=[statistics.mean(s) for s in spans]
    return statistics.mean(b-a for a,b in zip(centers,centers[1:])),statistics.mean(map(len,spans))

def compare(b,c):
    failures=[]
    def check(ok,msg):
        print(('PASS ' if ok else 'FAIL ')+msg)
        if not ok: failures.append(msg)
    for label in ['near','center','far','flat']:
        vals=[]
        for root in [b,c]:
            line,w=measure(root/(label+'-line.png'))
            point,pw=measure(root/(label+'-point.png'))
            vals.append(abs(line/point-1))
            print(root.name,label,'line spacing',line,'point spacing',point,'widths',w,pw)
        check(vals[1]<=.045,label+' candidate spacing within 4.5% of point oracle')
        if label=='flat': check(vals[0]<=.045,'flat baseline matches point')
        if label=='far': check(vals[0]>.07 and vals[1]<vals[0]/2,'far baseline mismatch substantially corrected')
        for root in [b,c]:
            repeat,rw=measure(root/(label+'-line-repeat.png'))
            point,pw=measure(root/(label+'-point.png'))
            print(root.name,label,'repeated-line spacing',repeat,'point spacing',point)
            if root==c: check(abs(repeat/point-1)<=.045,label+' repeated-line spacing within 4.5% of point oracle')
    for label in ['near','center','far']:
        for mode in ['point','map','icon']:
            name=label+'-'+mode
            a,z=[Image.open(root/(name+'.png')).convert('RGB') for root in [b,c]]
            check(sum(max(p)<100 for p in a.getdata())>20,name+' nonblank')
            check(ImageChops.difference(a,z).getbbox() is None,name+' pixels identical')
        for root in [b,c]:
            for kind in ['overlap','blocked','separate']:
                im=Image.open(root/(label+'-collision-'+kind+'.png')).convert('RGB')
                red=sum(r>150 and g<100 and blue<100 for r,g,blue in im.getdata())
                blue=sum(blue>150 and r<100 and g<100 for r,g,blue in im.getdata())
                print(root.name,label,kind,red,blue)
                if kind in ['overlap','separate']:
                    check(min(red,blue)>20,root.name+' '+label+' '+kind+' both labels visible')
                else:
                    check(max(red,blue)>20 and min(red,blue)==0,root.name+' '+label+' collision suppresses one label')
    if failures: raise SystemExit('HOLD: '+str(len(failures))+' checks failed')

if __name__ == "__main__":
    p=argparse.ArgumentParser()
    s=p.add_subparsers(dest='command',required=True)
    r=s.add_parser('render');r.add_argument('exe',type=pathlib.Path);r.add_argument('root',type=pathlib.Path)
    a=s.add_parser('compare');a.add_argument('baseline',type=pathlib.Path);a.add_argument('candidate',type=pathlib.Path)
    args=p.parse_args()
    if args.command=='render': render(args.exe.resolve(),args.root.resolve())
    else: compare(args.baseline,args.candidate)
