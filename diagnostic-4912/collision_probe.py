"""Collision-only follow-up: new geometries, no repetition of the spacing test."""
import argparse, json, pathlib, subprocess
from PIL import Image

# Reuse the exact already-validated synthetic resources. Load only definitions;
# probe.py is made import-safe by the companion guard patch.
from probe import generate

CX=CY=.08789
# Separate labels horizontally at the same latitude: no screen-edge ambiguity.
# Near field uses stronger pitch-perspective magnification than the previous test.
CASES={'near':(-.10,[.024,.027,.028,.029,.030,.031,.032,.033,.034,.035,.036,.040,.050]),
       'far':(.28,[.040,.045,.049,.052,.055,.059,.064,.080])}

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
    # Diagnose the one failed old fixture without replaying prior positive cases.
    # Old far-separate blue feature: exact original geometry, camera, paint.
    job('old-far-blue-alone',CY+.35,.006,['blue'],False)
    job('old-far-blue-overlap-allowed',CY+.35,.006,['blue'],True)
    job('old-far-blue-camera-shift',CY+.35,.006,['blue'],True,camera_lat=CY+.07)

def compare(b,c):
    rows=[]
    failed=[]
    for root in [b,c]:
        alone=mask(root/"old-far-blue-alone.png","blue")
        allowed=mask(root/"old-far-blue-overlap-allowed.png","blue")
        shifted=mask(root/"old-far-blue-camera-shift.png","blue")
        print(json.dumps({"source":root.name,"old_far_blue_alone":len(alone),
            "old_far_blue_overlap_allowed":len(allowed),"old_far_blue_camera_shift":len(shifted),
            "shifted_complete":full(shifted)}))
        if not alone and not allowed and full(shifted):
            print("Old missing label attributable to camera-dependent visibility/placement, not pairwise collision")
        else:
            failed.append(root.name+" old far blue missing-label mechanism unresolved")
    for label,(_,seps) in CASES.items():
        observations={}
        for root in [b,c]:
            obs=[]
            for sep in seps:
                name=f'{label}-{sep:.3f}'
                a=mask(root/(name+'-red.png'),'red')
                z=mask(root/(name+'-blue.png'),'blue')
                pa=mask(root/(name+'-pair.png'),'red')
                pz=mask(root/(name+'-pair.png'),'blue')
                valid=full(a) and full(z)
                overlap=len(a&z)
                gap=bounds(z)[0]-bounds(a)[2]-1 if a and z else None
                # At the end-to-end threshold, a surviving partially obscured
                # label still has many ink pixels. Use the solo masks as oracle.
                both=len(pa)>20 and len(pz)>20
                record={'source':root.name,'range':label,'separation':sep,
                        'solo_complete':valid,'red_bounds':bounds(a) if a else None,
                        'blue_bounds':bounds(z) if z else None,'solo_ink_overlap':overlap,
                        'bbox_gap':gap,'pair_red_pixels':len(pa),'pair_blue_pixels':len(pz),
                        'both_placed':both}
                rows.append(record); obs.append(record)
                print(json.dumps(record,sort_keys=True))
                if not valid: failed.append(f'{root.name} {name}: solo visibility incomplete; no valid oracle')
                elif overlap>=4 and both: failed.append(f'{root.name} {name}: both placed despite intersecting solid ink')
                if valid and max(len(pa),len(pz))<=20:
                    failed.append(f'{root.name} {name}: both labels vanish')
            observations[root.name]=obs
            valid_rows=[r for r in obs if r['solo_complete']]
            if not any(r['solo_ink_overlap']>=4 for r in valid_rows):
                failed.append(f'{root.name} {label}: sweep did not exercise solid-ink overlap')
            if not any(r['bbox_gap']>=24 and r['both_placed'] for r in valid_rows):
                failed.append(f'{root.name} {label}: no clear separated positive control')
            last=obs[-1]
            if not(last['solo_complete'] and last['both_placed'] and last['bbox_gap']>=24):
                failed.append(f'{root.name} {label}: max separation did not place two fully visible labels')
        # Candidate-specific regression, distinct from baseline collision failures.
        for old,new in zip(observations[b.name],observations[c.name]):
            if old['solo_complete'] and new['solo_complete']:
                if new['solo_ink_overlap']>=4 and new['both_placed'] and not(old['solo_ink_overlap']>=4 and old['both_placed']):
                    failed.append(f"NEW ink-overlap regression {label} {new['separation']}")
                if old['both_placed'] and not new['both_placed'] and new['bbox_gap']>=24:
                    failed.append(f"NEW clear-gap suppression {label} {new['separation']}")
    print('HOLD' if failed else 'PASS scoped end-to-end collision probes')
    for reason in failed: print('FAIL:',reason)
    if failed: raise SystemExit(1)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    s=p.add_subparsers(dest='command',required=True)
    r=s.add_parser('render'); r.add_argument('exe',type=pathlib.Path);r.add_argument('root',type=pathlib.Path)
    a=s.add_parser('compare');a.add_argument('baseline',type=pathlib.Path);a.add_argument('candidate',type=pathlib.Path)
    args=p.parse_args()
    if args.command=='render':render(args.exe.resolve(),args.root.resolve())
    else:compare(args.baseline,args.candidate)
