"""Shared Blender construction tools for the original rooftop collection.

Layout coordinates use glTF metres (x, elevation, z). Ornament helpers use
drawing coordinates (x, z, elevation). The final mesh is batched by surface.
"""
import json
import math
from collections import Counter
from math import atan2, cos, pi, sin, sqrt, tau
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector, Quaternion, geometry

from course_materials import export_scene, surface

MESH = {}
PLACED = set()


def count():
    return sum(len(face) - 2 for verts, faces, smooth in MESH.values() for face in faces)


def store(mat, pts, faces, smooth=()):
    """Reverse winding when reflecting Z into Blender's Y."""
    vertices, polygons, soft = MESH.setdefault(mat, ([], [], set()))
    base = len(vertices)
    vertices.extend((x, -z, h) for x,z,h in pts)
    soft.update(len(polygons)+k for k in smooth)
    polygons.extend(tuple(base+i for i in reversed(f)) for f in faces)


def loft(mat, levels, caps=True, smooth=False, closed=False):
    n = len(levels[0])
    faces = []
    for i in range(len(levels) if closed else len(levels)-1):
        a, b = n*i, n*((i+1)%len(levels))
        for j in range(n):
            k=(j+1)%n
            faces.append((a+j,a+k,b+k,b+j))
    soft=range(len(faces)) if smooth else ()
    if caps and not closed:
        faces += [tuple(reversed(range(n))),tuple(range((len(levels)-1)*n,len(levels)*n))]
    store(mat,[p for row in levels for p in row],faces,soft)


def slab(mat, poly, low, high):
    loft(mat, [[(x,z,h) for x,z in poly] for h in (low,high)])


def box(mat, x,z,low,high, width,depth, angle=0, bevel=0):
    levels=[]
    a,b=width/2, depth/2
    profile = [(low,0),(high,0)]
    if bevel:
        assert bevel < min(a,b,(high-low)/2)
        profile=[(low,bevel),(low+bevel,0),(high-bevel,0),(high,bevel)]
    for h,d in profile:
        levels.append([(x+cos(angle)*u-sin(angle)*v,z+sin(angle)*u+cos(angle)*v,h)
                       for u,v in ((-a+d,-b+d),(a-d,-b+d),(a-d,b-d),(-a+d,b-d))])
    loft(mat,levels)


def axis(d):
    w=Vector(d).normalized()
    a=Vector((0,0,1)) if abs(w.z)<.999 else Vector((0,1,0))
    u=a.cross(w).normalized()
    return u,w.cross(u)


def beam(mat, a,b,width, depth=None):
    u,v=axis(Vector(b)-Vector(a))
    u*=width/2
    v*=(depth or width)/2
    loft(mat,[[Vector(p)+s*u+t*v for s,t in ((-1,-1),(1,-1),(1,1),(-1,1))] for p in (a,b)])


def lathe(mat,x,z,profile,n=24,smooth=True,phase=0):
    """Profile ordered from foot to crown, each pair (height, radius)."""
    rim=[(cos(tau*i/n+phase),sin(tau*i/n+phase)) for i in range(n)]
    loft(mat,[[(x+r*u,z+r*v,h) for u,v in rim] for h,r in profile],smooth=smooth)


def rod(mat,a,b,r,n=10,r2=None):
    u,v=axis(Vector(b)-Vector(a))
    rim=[u*cos(tau*i/n)+v*sin(tau*i/n) for i in range(n)]
    loft(mat,[[Vector(p)+s*e for e in rim] for p,s in ((a,r),(b,r if r2 is None else r2))],smooth=True)


def bead(mat,x,z,h,r,n=12,k=6,vscale=1):
    a=[(i/k-.5)*pi*.94 for i in range(k+1)]
    lathe(mat,x,z,[(h+r*sin(v)*vscale,r*cos(v)) for v in a],n)


def ring(mat,x,z,h,r,width,thickness,n=48):
    a=[(cos(tau*i/n),sin(tau*i/n)) for i in range(n)]
    loft(mat,[[(x+d*u,z+d*v,h+k) for d,k in ((r,0),(r,-thickness),(r-width,-thickness),(r-width,0))]
              for u,v in a],caps=False,closed=True)


def welt(mat,x,z,h,r,width,n):
    """Thin metal laid directly into the nap, including its folded outer seam."""
    arc=[(cos(tau*i/n),sin(tau*i/n)) for i in range(n)]
    sections=[[(x+d*u,z+d*v,k) for d,k in ((r,-.001),(r,h),(r-width,h))] for u,v in arc]
    pts=[p for section in sections for p in section]
    faces=[]
    for i in range(n):
        a,b=i*3,((i+1)%n)*3
        faces.extend([(a,b,b+1,a+1),(a+1,b+1,b+2,a+2)])
    store(mat,pts,faces)


def rim(poly,d):
    """Miter joined offsets around a continuous polygon."""
    ans=[]
    for i,q in enumerate(poly):
        a,b,c=map(Vector,(poly[i-1],q,poly[(i+1)%len(poly)]))
        e,f=(b-a).normalized(),(c-b).normalized()
        m=(e+f)/(1+e.dot(f))
        ans.append((q[0]+d*m.y,q[1]-d*m.x))
    return ans


def mould(mat, poly, section):
    """Sweep a CCW cross section around a CCW footprint."""
    forms=[[(x,z,h) for x,z in rim(poly,d)] for d,h in section]
    loft(mat,list(zip(*reversed(forms))),caps=False,closed=True)


def inlay(mat, pts):
    """Cut the outline from thin sheet metal. The drawing order may vary."""
    triangles = geometry.tessellate_polygon([[Vector(p) for p in pts]])
    store(mat,pts,triangles)


def vines(x,z,h,width,drop,phase,petals='Amethyst',n=5,scale=1):
    """A split tendril with alternating folded leaves and drooping florets."""
    last=(x,z,h)
    for i in range(n):
        t=(i+1)/n
        point=(x+width*(sin(phase+t*4.1)-sin(phase)),z+.055*sin(i*1.5),h-drop*t)
        rod('Fern',last,point,.023,4,.015)
        last=point
        X,Z,H=point
        k=(-1)**i
        a=(X+.085*k*scale,Z+.078*scale,H+.06)
        b=(X+.23*k*scale,Z+.04,H+.018)
        c=(X+.093*k*scale,Z-.071*scale,H-.037)
        d=(X+.105*k,Z+.012,H+.004)
        store('Lime' if i%3 else 'Fern',[point,a,b,c,d],[(0,1,4),(1,2,4),(2,3,4),(3,0,4)])
        if i+1>=n*.45:
            a=.13*scale*(1-.32*t)
            # Pendent flowers have a bright throat and a folded, fluted edge.
            lathe(petals,X,Z,[(H-.168*scale,a*.32),(H-.092*scale,a),(H+.014,a*.38)],5,False,phase+t)


def pin(cup):
    x,z=cup
    lathe('Iron',x,z,[(-.084,.033),(1.77,.027)],10)
    for i in range(3):
        a=.254+.34*i
        lathe('Ivory',x,z,[(a,.035),(a+.146,.034)],9)
    lathe('Gold',x,z,[(1.73,.048),(1.81,.071),(1.88,.026)],9)
    def sample(u,v):
        wave=sin(u*6.5-.63*v)
        return (x+.016+.87*u,z+.12*u*wave+.027*u,1.745-.50*v+.074*u*wave-.06*u*u)
    for mat,low,high in (('Ivory',0,.076),('Silk',.076,.917),('Ivory',.917,1)):
        pts=[sample(i/10,v) for i in range(11) for v in (low,high)]
        store(mat,pts,[(2*i,2*i+1,2*i+3,2*i+2) for i in range(10)],range(10))


def badge(tee,n):
    """Flush tee and hand-set enamel numerals behind the player."""
    x,z=tee
    welt('Gold',x,z,.004,.32,.03,24)
    welt('Iron',x,z,.003,.364,.044,24)
    # The Clocktower tee is only 1.1 m from its tall back cushion. Mount
    # its number on the right where the player can see the entire plate.
    if n==13:
        x+=1.051
        z+=.10
    else:
        z+=.71
    def plate(mat,a,b,h):
        pts=[(x+u,z+v) for u,v in ((-a+.11,-b),(a-.11,-b),(a,-b+.11),(a,b-.11),
                                     (a-.11,b),(-a+.11,b),(-a,b-.11),(-a,-b+.11))]
        slab(mat,pts,-.006-h,h)
    plate('Gold',.511,.303,.002)
    plate('Ink',.474,.272,.005)
    digits=['abcedf','bc','abged','abgcd','fgbc','afgcd','afgecd','abc','abcdefg','abfgcd']
    segments=[(0,-.172,0),(.103,-.085,1),(.103,.085,1),(0,.172,0),
              (-.103,.085,1),(-.103,-.085,1),(0,0,0)]
    for j,char in enumerate(str(n).zfill(2)):
        for code in digits[int(char)]:
            u,v,up=segments[ord(code)-97]
            a,b=(.022,.074) if up else (.093,.021)
            cx,cz=x+.329*(j-.5)+u,z+v
            box('Ivory',cx,cz,.003,.009,2*a,2*b)


def opening(poly,h,cup):
    """Triangulate a horizontal panel around the true 240 mm cup radius."""
    cx,cz=cup
    hole=[(cx+.24*cos(tau*i/32),cz-.24*sin(tau*i/32)) for i in range(32)]
    loops=[poly,hole]
    triangles=geometry.tessellate_polygon([[Vector(p) for p in loop] for loop in loops])
    pts=[(x,z,h) for loop in loops for x,z in loop]
    faces=[]
    for a,b,c in triangles:
        A,B,C=map(Vector,(pts[a],pts[b],pts[c]))
        area=(B-A).cross(C-A).z
        if abs(area)<1e-9:
            continue
        if area<0:
            a,b=b,a
        faces.append((a,b,c))
    return pts,faces,hole


def punch(points,faces,cup):
    """Replace a triangulated top face, leaving bevels and sidewalls intact."""
    high=max(p[2] for p in points)
    if high<-.083:
        return points,faces
    keep=[]
    edges=Counter()
    for face in faces:
        if all(abs(points[i][2]-high)<.00001 for i in face):
            for a,b in zip(face,face[1:]+face[:1]):
                edges[tuple(sorted((a,b)))]+=1
        else:
            keep.append(face)
    links={}
    for (a,b),n in edges.items():
        if n==1:
            links.setdefault(a,[]).append(b)
            links.setdefault(b,[]).append(a)
    assert links and all(len(v)==2 for v in links.values()),'Open supporting plate'
    loop=[min(links)]
    while len(loop)<len(links):
        loop.append(next(i for i in links[loop[-1]] if i not in loop))
    poly=[points[i][:2] for i in loop]
    if sum(a[0]*b[1]-a[1]*b[0] for a,b in zip(poly,poly[1:]+poly[:1]))<0:
        poly.reverse()
        loop.reverse()
    verts,top,hole=opening(poly,high,cup)
    ids=loop+list(range(len(points),len(points)+len(hole)))
    points.extend(verts[len(loop):])
    keep.extend(tuple(ids[i] for i in f) for f in top)
    return points,keep


def plan(hole):
    walls=hole['walls']
    poly=[tuple(walls[0][:2])]
    for side in walls:
        if tuple(side[2:])==poly[0]:
            break
        poly.append(tuple(side[2:]))
    if sum(a[0]*b[1]-a[1]*b[0] for a,b in zip(poly,poly[1:]+poly[:1]))<0:
        poly.reverse()
    return poly


def green(hole,number):
    poly=plan(hole)
    cup=hole['cup']
    pts,top,well=opening(poly,0,cup)
    store('Croquet',pts,top)
    # The bottom of the sleeve meets the dark recessed floor and flagstick.
    for loop,key in ((poly,'Fern'),(well,'Depth')):
        loft(key,[[(x,z,h) for x,z in loop] for h in (-.085,0)],caps=False)
    lathe('Depth',*cup,[(-.089,.245),(-.082,.245)],32)
    welt('Gold',*cup,.006,.304,.066,32)
    welt('Ivory',*cup,.004,.345,.035,32)
    pin(cup)
    badge(hole['tee'],number)


def cushion(name,key,points,hole):
    """Miter each original perimeter member at the actual playable boundary.

    The old rectangular rails were centred on the physical collision planes.
    A steel ball can be hidden by a 14 cm overhang at a bank. Retain the
    original heights and finishes, with only a 6 mm lip over the fairway.
    """
    if not name.endswith(('_body','_cap','_plinth')):
        return False
    if name.startswith('island_wall_'):
        poly=plan({'walls':hole['walls'][len(plan(hole)):]})
        inside=True
    elif name.startswith(('perim_', 'perimeter_wall_', 'lwall_', 'curb_')):
        poly=plan(hole)
        inside=False
    else:
        return False

    # Match by location, since the original modelling order differs from
    # physics winding. Leave diagonal kickers and corner blocks untouched.
    x,z,h=zip(*points)
    mx,mz=(min(x)+max(x))/2,(min(z)+max(z))/2
    edges=zip(poly,poly[1:]+poly[:1])
    best,index=min((math.hypot(mx-(a[0]+b[0])/2,mz-(a[1]+b[1])/2),i)
                   for i,(a,b) in enumerate(edges))
    if best>.012:
        return False
    low,high=round(min(h),5),round(max(h),5)
    if name.endswith('_body'):
        inner,outer=0,.213
    elif name.endswith('_cap'):
        inner,outer=-.006,.248
    else:
        inner,outer=-.003,.237
    if inside:
        inner,outer=-outer,-inner
    section=[(inner+.008,low),(outer-.008,low),(outer,low+.008),(outer,high-.009),
             (outer-.009,high),(inner+.009,high),(inner,high-.009),(inner,low+.008)]

    def piece(mat,profile):
        rows=[[(x,z,y) for x,z in rim(poly,d)] for d,y in reversed(profile)]
        sections=list(zip(*rows))
        loft(mat,[sections[index],sections[(index+1)%len(poly)]],caps=False)
    piece(surface(key),section)
    if name.endswith('_cap'):
        # A fine metal inlay follows the complete run, through the corners.
        d=inner+.044 if not inside else outer-.078
        piece('Gold',[(d,high-.007),(d+.026,high-.007),(d+.026,high+.004),(d,high+.004)])
    return True


def original(name,key,points,faces,hole,shade=()):
    """Register an existing element, opening only the plates under the pin."""
    # The two adjoining railing runs sometimes include the same post twice.
    shape = (key, tuple(sorted(tuple(round(f, 5) for f in p) for p in points)))
    if shape in PLACED:
        return
    PLACED.add(shape)
    if cushion(name,key,points,hole):
        return
    # Lap the coping and trim at the corner. Without the 2 mm step in
    # height, adjacent horizontal faces fight for the same depth.
    if name.endswith('_cap') and max(p[2] for p in points) < .8:
        ids=[int(t) for t in name.split('_') if t.isnumeric()]
        step = ids[-1]%2 if ids else 2
        if name in ('curb_4_cap','curb_5_cap','lwall_8_cap'):
            step += 2
        if name.startswith(('chevron_', 'perim_', 'perimeter_', 'curb_', 'lwall_', 'island_wall_', 'sky_curb_')):
            dz=.0025*(step + (2 if name.startswith(('chevron_', 'sky_curb_')) else 0))
            points=[(x,z,h+dz) for x,z,h in points]
    if name.startswith(('deck_coping','deck_slab','rooftop_')) or name=='RoofSlab':
        points,faces=punch(points,faces,hole['cup'])
    store(surface(key),points,faces,shade)


def replace(name):
    return (name.startswith(('fairway_turf','flag_','tee_m','tee_frame','TeeM')) or
            name in {'cup_rim','cup_well','CupFloor','CupLiner','Flag','FlagStick','Turf'})


def take_scene(hole,edit=None):
    """Collect layout elements from the first five procedural builders."""
    bpy.context.view_layer.update()
    for obj in sorted(bpy.context.scene.objects,key=lambda item:item.name):
        if obj.type!='MESH' or replace(obj.name):
            continue
        if edit and edit(obj) is False:
            continue
        points=[(x,-y,h) for x,y,h in (obj.matrix_world@v.co for v in obj.data.vertices)]
        faces=[tuple(reversed(face.vertices[:])) for face in obj.data.polygons]
        original(obj.name,obj.active_material.name,points,faces,hole)
    bpy.ops.wm.read_factory_settings(use_empty=True)


def layout(records,hole):
    """Place the recovered cabinet work in its original glTF coordinate system."""
    for kind,name,key,anchor,rotation,*props in records:
        if replace(name):
            continue
        q=Quaternion((rotation[3],*rotation[:3])) if rotation else Quaternion()
        anchor=Vector(anchor)
        def placed(p):
            x,h,z=anchor+q@Vector(p)
            return x,z,h
        shade=()
        if kind=='block':
            size,bevel=props
            bm=bmesh.new()
            bmesh.ops.create_cube(bm,size=1)
            bmesh.ops.scale(bm,vec=size,verts=bm.verts)
            if bevel:
                bmesh.ops.bevel(bm,geom=list(bm.edges),offset=bevel,segments=1,affect='EDGES',clamp_overlap=True)
            bm.verts.index_update()
            points=[placed(v.co) for v in bm.verts]
            faces=[tuple(v.index for v in reversed(list(f.verts))) for f in bm.faces]
            bm.free()
        elif kind=='drum':
            length,r1,r2,n,axis_id,angle=props
            axes=[i for i in range(3) if i!=axis_id]
            levels=[]
            for dx,r in ((-.5*length,r1),(.5*length,r2)):
                row=[]
                for i in range(n):
                    t=angle+(1 if axis_id==1 else -1)*tau*i/n
                    p=[0.0]*3
                    p[axis_id]=dx
                    p[axes[0]]=cos(t)*r
                    p[axes[1]]=sin(t)*r
                    row.append(placed(p))
                levels.append(row)
            loft(surface(key),levels,smooth=n>=10)
            continue
        else:
            verts,triangles=props
            points=[placed(v) for v in verts]
            faces=[tuple(reversed(triangles[i:i+3])) for i in range(0,len(triangles),3)]
        original(name,key,points,faces,hole,shade)


def finish(folder,out,artist,source,detail,*,layout_data=None,edit=None):
    path=Path(folder)
    hole=json.loads((path/'hole.json').read_text(encoding='utf8'))
    number=int(path.name[1:])
    MESH.clear()
    PLACED.clear()
    if layout_data is None:
        take_scene(hole,edit)
    else:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        layout(layout_data,hole)
    green(hole,number)
    print('Before ornament',count())
    detail(hole)
    print('Geometry',number,count(),'triangles',len(MESH),'materials')
    credit=(f"{hole['title']} by {artist}, {hole['licence']}. "
            f"Original https://github.com/loopfunder/skyline-golf/pull/{source}. "
            "Geometry restoration, ornament and materials by ~loopfunder-team.")
    export_scene(MESH,number,path,out,credit)
