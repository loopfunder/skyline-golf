"""Observatory Dome Spiral • a playable Blender miniature for Skyline Rooftop Mini-Golf.

Rebuild with Blender 5.3, offline, from this file alone
  blender -b --factory-startup --disable-autoexec -t 2 -P build.py -- --out hole.gltf

Dimensions are metres. Construction coordinates are (X, Z, elevation), with
positive Z toward the player. All cushions start at the physics boundary.
"""
import base64
import json
import math
import struct
import sys
import tempfile
from math import cos, sin, pi, tau, sqrt, atan2
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector, geometry

# Fairway and obstacle footprints are the closed wall loops from hole.json.
OUTLINE = [[-5.49, -2.8], [-4.85, -4.68], [-3.18, -6.4], [-1.33, -7.3], [1.33, -7.3], [3.18, -6.4], [4.85, -4.68], [5.49, -2.8], [5.49, 0.1], [4.95, 2.2], [4.34, 4.54], [3.62, 6.6], [2.28, 7.77], [-2.28, 7.77], [-3.62, 6.6], [-4.34, 4.54], [-4.95, 2.2], [-5.49, 0.1]]
ISLANDS = [[[2.5566, -0.8061], [2.2946, 0.0003], [1.7963, 0.6863], [1.1103, 1.1846], [0.3039, 1.4466], [-0.5439, 1.4466], [-1.3503, 1.1846], [-2.0363, 0.6863], [-2.5346, 0.0003], [-2.7966, -0.8061], [-2.7966, -1.6539], [-2.5346, -2.4603], [-2.0363, -3.1463], [-1.3503, -3.6446], [-0.5439, -3.9066], [0.3039, -3.9066], [1.1103, -3.6446], [1.7963, -3.1463], [2.2946, -2.4603], [2.5566, -1.6539]]]
BUMPERS = [[0, 3.22, 0.7], [-2.12, 4.79, 0.49], [3.85, -2.05, 0.46]]
TEE = [1.25, 6.54]
CUP = [-1.45, -5.8]

# Hex sRGB, metalness, perceptual roughness, texture family.
FINISH = {
    'Croquet': ('559562', 0, .98, 'turf'),
    'Slab': ('4c534e', .04, .82, 'stone'),
    'Coping': ('c6a77a', .02, .82, 'stone'),
    'Rubber': ('273835', .06, .74, 'steel'),
    'Trim': ('f4ba5c', .79, .26, 'steel'),
    'Bronze': ('ae6336', .74, .28, 'steel'),
    'Girder': ('b64528', .45, .42, 'steel'),
    'Patina': ('39847a', .57, .42, 'steel'),
    'Iron': ('334852', .62, .36, 'steel'),
    'Glass': ('173a47', .52, .13, 'steel'),
    'Caramel': ('e1a545', .08, .34, 'steel'),
    'Depth': ('10161b', .07, .90, 'stone'),
    'Silk': ('d9331d', .03, .67, 'stone'),
    'Ivory': ('f7e2ae', .08, .50, 'stone'),
    'Water': ('10525a', .45, .10, 'water'),
    'Frond': ('5a8838', 0, .64, 'stone'),
    'Fern': ('346039', 0, .72, 'stone'),
    'Blossom': ('d66343', .02, .61, 'stone'),
    'Tile': ('197080', .48, .23, 'steel')
}
EMISSION = {'Caramel': (.88,.45,.11), 'Glass': (.006,.020,.023)}
MESH = {}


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


def terrace():
    # Turf is triangulated around a true recessed cup. Decorative and
    # collision coordinates agree, even in the undercut corners.
    cx,cz=CUP
    cup=[(cx+.24*cos(i*tau/48),cz-.24*sin(i*tau/48)) for i in range(48)]
    loops=[OUTLINE,cup]
    pts=[(x,z,0) for loop in loops for x,z in loop]
    triangles=geometry.tessellate_polygon([[Vector((x,z)) for x,z in loop] for loop in loops])
    faces=[]
    for a,b,c in triangles:
        A,B,C=map(Vector,(pts[a],pts[b],pts[c]))
        area=(B-A).cross(C-A).z
        if abs(area)<1e-8: continue
        if area<0: a,b=b,a
        faces.append((a,b,c))
    store('Croquet',pts,faces)
    # Outside and cup liners, plus the grounded bottom plate.
    for poly,mat in ((OUTLINE,'Slab'),(cup,'Depth')):
        loft(mat,[[(x,z,h) for x,z in poly] for h in (-.201,0)],caps=False)
    slab('Slab',OUTLINE,-.219,-.199)
    lathe('Depth',cx,cz,[(-.2,.242),(-.135,.242)],48)
    ring('Trim',cx,cz,.006,.302,.064,.019)
    ring('Ivory',cx,cz,.004,.334,.029,.009)
    ring('Trim',*TEE,.004,.301,.029,.009)
    ring('Rubber',*TEE,.003,.34,.036,.01)
    # Satin, scored cushion, contrasting copper nosing, recessed light reveal.
    mould('Slab',OUTLINE, [(-.006,-.214),(.22,-.214),(.22,.11),(-.006,.11)])
    mould('Rubber',OUTLINE, [(0,-.016),(.098,-.016),(.098,.17),(.023,.17),(0,.147)])
    mould('Coping',OUTLINE, [(.075,.03),(.25,.03),(.25,.196),(.233,.215),(.096,.215),(.075,.197)])
    mould('Bronze',OUTLINE, [(.042,.154),(.107,.154),(.107,.213),(.042,.213)])
    mould('Trim',OUTLINE, [(.033,.195),(.102,.195),(.102,.227),(.044,.227),(.033,.216)])
    mould('Caramel',OUTLINE, [(.216,-.091),(.231,-.091),(.231,-.068),(.216,-.068)])
    # Painted fairway lines sit within the natural nap of the turf.
    mould('Ivory',OUTLINE, [(-.141,-.005),(-.121,-.005),(-.121,.003),(-.141,.003)])


def pin():
    x,z=CUP
    lathe('Iron', x,z,[(-.149,.033),(1.72,.029)],16)
    for i in range(4):
        a=.22+.356*i
        lathe('Ivory',x,z,[(a,.034),(a+.155,.032)],16)
    bead('Trim',x,z,1.756,.062,14,7)
    # A rippling sewn pennant with its two hems modelled separately.
    def sample(u,v):
        wave=sin(u*6.5-.63*v)
        return (x+.016+.88*u,z+.123*u*wave+.027*u,1.695-.495*v+.074*u*wave-.06*u*u)
    for mat,low,high in (('Ivory',0,.076),('Silk',.076,.917),('Ivory',.917,1)):
        pts=[sample(i/14,v) for i in range(15) for v in (low,high)]
        store(mat,pts,[(2*i,2*i+1,2*i+3,2*i+2) for i in range(14)],range(14))
    for h in (1.21,1.68):
        lathe('Trim',x,z,[(h-.029,.046),(h+.02,.046)],14)


def arrow(x,z,angle,scale=.52):
    c,s=cos(angle),sin(angle)
    pts=[(x+scale*(a*c-b*s),z+scale*(b*c+a*s)) for a,b in
         ((-.58,-.4),(0,-.4),(.56,0),(0,.4),(-.58,.4),(-.08,0))]
    slab('Trim',pts,-.004,.005)


def marker(x,z,digit):
    # Hand-set numerals in an octagonal enamel cartouche, flush with the nap.
    def plate(mat,width,depth,cut,top):
        a,b=width/2,depth/2
        pts=[(x+u,z+v) for u,v in ((-a+cut,-b),(a-cut,-b),(a,-b+cut),(a,b-cut),
                                    (a-cut,b),(-a+cut,b),(-a,b-cut),(-a,-b+cut))]
        slab(mat,pts,-.009-top,top)
    plate('Trim',1.26,.94,.186,.003)
    plate('Glass',1.18,.86,.159,.006)
    def glyph(pts):
        slab('Ivory',[(x+u,z+v) for u,v in pts],-.002,.011)
    glyph([(-.36,-.176),(-.201,-.263),(-.149,-.263),(-.149,.209),(-.066,.209),
           (-.066,.252),(-.331,.252),(-.331,.209),(-.239,.209),(-.239,-.19),(-.344,-.143)])
    if digit==5:
        glyph([(.055,-.26),(.346,-.26),(.325,-.18),(.115,-.18),(.105,-.069),(.235,-.084),
               (.328,-.039),(.381,.038),(.378,.144),(.326,.217),(.231,.26),(.119,.245),
               (.05,.208),(.056,.133),(.107,.134),(.147,.198),(.222,.212),(.284,.163),
               (.294,.061),(.238,-.001),(.143,-.011),(.04,.007)])
    elif digit==6:
        ring('Ivory',x+.196,z+.096,.011,.177,.068,.014,16)
        pts=[(.034,.029),(.077,-.133),(.151,-.227),(.29,-.270),(.298,-.229),(.192,-.172),(.137,-.096),(.104,.026)]
        slab('Ivory',[(x+u,z+v) for u,v in pts],-.003,.009)
    else:
        for v,r,h in ((-.131,.14,.009),(.116,.16,.011)):
            ring('Ivory',x+.18,z+v,h,r,.064,.014,16)


CENTRE=(-.12,-1.23)
BEARING=.9


def local(forward,right,h):
    return (CENTRE[0]+forward*cos(BEARING)-right*sin(BEARING),
            CENTRE[1]+forward*sin(BEARING)+right*cos(BEARING),h)


def drum():
    x,z=CENTRE
    footing=ISLANDS[0]
    slab('Rubber',footing,-.021,.175)
    mould('Trim',footing,[(-.098,.157),(-.021,.157),(-.021,.199),(-.098,.199)])
    lathe('Coping',x,z,[(.11,2.55),(.229,2.57),(.306,2.43),(.363,2.43)],40)
    lathe('Slab',x,z,[(.333,2.275),(1.389,2.275)],48)
    lathe('Patina',x,z,[(.341,2.41),(.392,2.417),(.456,2.347)],48)
    lathe('Bronze',x,z,[(.434,2.357),(.478,2.357)],48)
    # Deep window reveals on a regular 16-bay masonry drum.
    for i in range(16):
        a=BEARING+i*tau/16
        def face(mat,rad,side,lo,hi,w,d):
            box(mat,x+rad*cos(a)-side*sin(a),z+rad*sin(a)+side*cos(a),lo,hi,w,d,a)
        face('Coping',2.237,0,.434,1.404,.184,.819)
        face('Iron',2.317,0,.49,1.37,.054,.656)
        face('Glass' if i%4 else 'Caramel',2.342,0,.55,1.33,.034,.549)
        for s in (-1,1):
            face('Bronze',2.353,.302*s,.482,1.375,.056,.046)
        face('Trim',2.361,0,.53,1.342,.021,.023)
        face('Trim',2.364,0,1.06,1.096,.02,.593)
        face('Bronze',2.36,0,.496,.565,.11,.686)
        face('Coping',2.371,0,1.331,1.407,.149,.717)
    lathe('Coping',x,z,[(1.336,2.368),(1.435,2.507),(1.519,2.507)],48)
    lathe('Bronze',x,z,[(1.487,2.56),(1.563,2.56),(1.603,2.427)],48)
    lathe('Iron',x,z,[(1.588,2.399),(1.713,2.399)],48)
    ring('Caramel',x,z,1.671,2.421,.07,.034,56)
    lathe('Trim',x,z,[(1.688,2.454),(1.759,2.454)],48)


def copper_shell(side):
    # Cut both hemispheres at the same radial offset, leaving a true
    # meridian aperture for the refractor rather than a painted stripe.
    r=2.348
    cut=math.asin(.468/r)
    def sph(a,b,offset=0):
        d=r+offset
        return local(d*cos(a)*cos(b),side*d*sin(a),1.734+d*cos(a)*sin(b))
    rows,cols=16,32
    params=[cut+(pi/2-.021-cut)*q/rows for q in range(rows+1)]
    pts=[sph(a,j*pi/cols) for a in params for j in range(cols+1)]
    faces=[]
    for i in range(rows):
        for j in range(cols):
            k=i*(cols+1)+j
            face=(k,k+cols+1,k+cols+2,k+1)
            faces.append(face[::side])
    outer_end=len(faces)
    faces.append(tuple(range(rows*(cols+1),(rows+1)*(cols+1)))[::-side])
    # Circular aperture edge. The solid inner lip casts a shadow in the slit.
    k=len(pts)
    pts.extend(sph(cut,j*pi/cols,-.109) for j in range(cols+1))
    for j in range(cols):
        faces.append((j,j+1,k+j+1,k+j)[::side])
    store('Patina',pts,faces,range(outer_end))
    # The dark return liner can be seen through the eyepiece slot.
    back=[]
    for a in params[::2]:
        back.extend(sph(a,j*pi/16,-.109) for j in range(17))
    reversed_faces=[]
    for i in range(8):
        for j in range(16):
            k=i*17+j
            reversed_faces.append((k,k+17,k+18,k+1)[::-side])
    store('Iron',back,reversed_faces,range(len(reversed_faces)))
    # Swept brass ribs and recessed verdigris standing seams.
    for i,a in enumerate(params[::4]):
        if i==4: continue
        section=[]
        spread=.027 if i==0 else .012
        for j in range(25):
            section.append([sph(a+da,j*pi/24,h) for da,h in
                            ((-spread,-.034),(spread,-.034),(spread,.043),(-spread,.043))][::-side])
        loft('Trim' if not i else 'Bronze',section)
    # Cross ribs following great circles from the eaves towards the seam.
    for j in range(1,8):
        b=j*pi/8
        section=[]
        for a in params:
            section.append([sph(a,b+db,h) for db,h in
                            ((-.012,-.021),(-.012,.023),(.012,.023),(.012,-.021))][::-side])
        loft('Trim',section)
    rod('Bronze',sph(pi/2,0,-.097),sph(pi/2,0,.09),.108,14)
    rod('Trim',sph(pi/2,0,.054),sph(pi/2,0,.135),.074,14)


def telescope():
    x,z=CENTRE
    lathe('Iron',x,z,[(1.735,.45),(1.855,.46),(2.178,.292)],24)
    incline=.714
    def target(t):
        return local(t*cos(incline),0,2.164+t*sin(incline))
    def sleeve(mat,a,b,r,r2=None):
        rod(mat,target(a),target(b),r,28,r2)
    sleeve('Iron',-.5,3.487,.247)
    sleeve('Bronze',-.16,2.723,.284,.311)
    sleeve('Ivory',2.65,3.174,.299)
    sleeve('Iron',3.142,3.57,.341)
    sleeve('Trim',3.315,3.42,.361)
    sleeve('Bronze',3.473,3.862,.376,.406)
    sleeve('Trim',3.818,3.917,.426)
    sleeve('Depth',3.888,3.939,.361)
    sleeve('Tile',3.927,3.95,.309)
    sleeve('Glass',3.936,3.958,.299)
    for t in (.29,1.465,2.295,2.61,3.128):
        sleeve('Trim',t,t+.094,.337)
    # The finder is fixed alongside the main barrel on two lateral brackets.
    def offset(t): return Vector(target(t))+Vector((-sin(BEARING),cos(BEARING),0))*.402
    for t in (2.45,3.129):
        rod('Bronze',target(t),offset(t),.044,8)
    rod('Iron',offset(2.29),offset(3.36),.062,12)
    rod('Trim',offset(3.315),offset(3.414),.094,12)


def belt(mat,p,normal,r,width,thickness,n=26):
    u,v=axis(normal)
    w=Vector(normal).normalized()
    section=[]
    for i in range(n):
        t=i*tau/n
        a=u*cos(t)+v*sin(t)
        section.append([Vector(p)+a*d+k*w for d,k in
                       ((r,width),(r,-width),(r-thickness,-width),(r-thickness,width))])
    loft(mat,section,caps=False,closed=True)


def orrery(i,x,z,r):
    lathe('Rubber',x,z,[(-.018,r),(.163,r),(.184,r-.031)],20)
    lathe('Bronze',x,z,[(.158,r-.042),(.236,r-.045),(.273,r-.091)],20)
    lathe('Caramel',x,z,[(.249,r-.088),(.304,r-.088)],20)
    lathe('Iron',x,z,[(.284,r-.054),(.363,r-.109),(.451,.155)],20)
    h=.472+r*.77
    lathe('Trim',x,z,[(.41,.11),(h,.041)],14)
    pos=Vector((x,z,h))
    direction=Vector((.36,.15,1)).normalized()
    bead(('Tile','Girder','Patina')[i],x,z,h,r*.45,20,10)
    rod('Trim',pos-direction*r*.785,pos+direction*r*.87,.031,8)
    belt('Trim',pos,direction.cross(Vector((1,0,0))),r*.81,.025,.047)
    belt('Bronze',pos,direction,r*.819,.019,.066)
    belt('Trim',pos,direction,r*.467,.022,.037)
    bead('Caramel',*(pos+direction*r*.87),.061,8,4)


def star(x,z,r):
    slab('Ivory',[(x+q*sin(a*pi/4),z-q*cos(a*pi/4))
                  for a in range(8) for q in [r if a%2==0 else r*.28]],-.005,.004)


def sliding_shutter():
    # Rolling cladding covers the rear of the slot. Its leading edge sits
    # above the aperture and both edges run inside the brass guides.
    def edge(angle,d,r):
        return local(cos(angle)*r,d,1.734+sin(angle)*r)
    angles=[pi*(.397+.603*j/20) for j in range(21)]
    cross_section=((-.473,2.183),(-.473,2.32),(.473,2.32),(.473,2.183))
    loft('Iron',[[edge(a,d,r) for d,r in cross_section] for a in angles])
    for a in angles[::2]:
        rod('Bronze',edge(a,-.472,2.323),edge(a,.472,2.323),.032,8)
    for side in (-1,1):
        rod('Trim',local(.04,.382*side,1.788),local(2.307,.382*side,1.788),.034,8)
    lathe('Depth',*CENTRE,[(1.741,2.222),(1.766,2.229)],32)


def objective():
    # Convex cap catches a reflection across the face of the glass.
    t=.714
    centre=Vector(local(3.932*cos(t),0,2.164+3.932*sin(t)))
    w=Vector(local(4.932*cos(t),0,2.164+4.932*sin(t)))-centre
    u,v=axis(w)
    dirs=[u*cos(i*tau/24)+v*sin(i*tau/24) for i in range(24)]
    loft('Tile',[[centre+a*w+d*r for d in dirs] for a,r in
                  ((0,.269),(.037,.267),(.056,.19),(.064,.115),(.068,.038))],smooth=True)


def architecture():
    drum()
    for s in (-1,1):
        copper_shell(s)
    sliding_shutter()
    telescope()
    objective()
    for i,(x,z,r) in enumerate(BUMPERS):
        orrery(i,x,z,r)
    marker(-1.25,6.54,6)
    for i in range(20):
        a=tau*i/20
        star(CENTRE[0]+3.046*cos(a),CENTRE[1]+3.046*sin(a),.183 if i%5==0 else .120)


def assemble():
    """Batch by finish. UV0 stays in slot coordinates for the turf AO bake."""
    turf=None
    for key,(verts,polys,soft) in MESH.items():
        mesh=bpy.data.meshes.new(key)
        mesh.from_pydata(verts,[],polys)
        mesh.update()
        obj=bpy.data.objects.new(key,mesh)
        bpy.context.collection.objects.link(obj)
        mat=bpy.data.materials.new(key)
        mat.use_nodes=True
        obj.data.materials.append(mat)
        uv=mesh.uv_layers.new(name='Surface')
        for face in mesh.polygons:
            face.use_smooth = face.index in soft
            axis_id=max(range(3),key=lambda k: abs(face.normal[k]))
            for i in face.loop_indices:
                x,y,h=mesh.vertices[mesh.loops[i].vertex_index].co
                if key=='Croquet':
                    point=(x/12+.5,y/18+.5)
                    turf=obj
                else:
                    u,v=((y,h),(x,h),(x,y))[axis_id]
                    scale=1.63 if FINISH[key][3]=='stone' else 2.82
                    if key=='Water': scale=4
                    point=(u/scale,v/scale)
                uv.data[i].uv=point
    return turf


def bake_turf(turf):
    """Bake occlusion in Cycles, then blend into a brushed, striped green."""
    scene=bpy.context.scene
    scene.render.engine='CYCLES'
    scene.cycles.samples=12
    scene.cycles.seed=16
    scene.cycles.use_adaptive_sampling=False
    scene.render.threads_mode='FIXED'
    scene.render.threads=2
    bpy.ops.object.select_all(action='DESELECT')
    turf.select_set(True)
    bpy.context.view_layer.objects.active=turf
    width,height=448,672
    image=bpy.data.images.new('Contact sweep',width,height,float_buffer=True,alpha=False)
    image.colorspace_settings.name='Non-Color'
    nodes=turf.active_material.node_tree.nodes
    target=nodes.new('ShaderNodeTexImage')
    target.image=image
    nodes.active=target
    bpy.ops.object.bake(type='AO',margin=4,use_clear=True)
    pixels=np.empty(width*height*4,dtype='f')
    image.pixels.foreach_get(pixels)
    ao=pixels.reshape(height,width,4)[:,:,0]
    nodes.remove(target)
    if ao.max()<.65:
        raise RuntimeError('Ambient occlusion bake missed the turf')
    for _ in range(2):
        ao=sum(np.roll(ao,(x,y),(0,1)) for x in (-1,0,1) for y in (-1,0,1))/9
    return np.clip(ao,0,1)


def grains(h,w,kx,kz,rng):
    """Tileable, smooth two-dimensional noise at a chosen grain scale."""
    m=rng.uniform(-1,1,(kz,kx))
    def knots(length,count):
        uv=np.arange(length)*count/length
        low=uv.astype(int)
        t=uv-low
        return low,(low+1)%count,t*t*(3-2*t)
    a,b,s=knots(w,kx)
    c,d,t=knots(h,kz)
    q=m[:,a]*(1-s)+m[:,b]*s
    return q[c,:]*(1-t[:,None])+q[d,:]*t[:,None]


def normal_map(relief,scale):
    du=(np.roll(relief,1,1)-np.roll(relief,-1,1))*scale
    dv=(np.roll(relief,1,0)-np.roll(relief,-1,0))*scale
    xyz=np.stack((du,dv,np.ones_like(du)),axis=2)
    return .5+.5*xyz/np.linalg.norm(xyz,axis=2,keepdims=True)


def textures(ao):
    rng=np.random.default_rng(6721)
    def rgb(r,g,b): return np.stack((r,g,b),axis=2)
    h,w=ao.shape
    x,y=np.meshgrid(np.arange(w)/w,np.arange(h)/h)
    blade=rng.random((h,w))-.5
    tuft=grains(h,w,55,97,rng)
    blade+=.32*tuft
    stripe=np.tanh(5*np.sin(tau*(y*7+x*2+.014*tuft)))
    field=(.957+.086*stripe+.20*blade+.054*grains(h,w,17,20,rng))*(.50+.50*ao)
    grass=rgb(.693*field,.935*field,.758*field)
    yield 'Mown bentgrass • baked contact',grass,92
    yield 'Cropped nap',normal_map(blade,.29),78
    yield 'Turf roughness',rgb(.66+.34*ao,.93+.09*blade,np.ones_like(ao)),81
    h=w=256
    x,y=np.meshgrid(np.arange(w)/w,np.arange(h)/h)
    large=grains(h,w,6,6,rng)
    chips=grains(h,w,29,27,rng)
    pits=rng.random((h,w))-.5
    cuts=grains(h,w,4,196,rng)
    wear=.838+.091*large+.084*chips+.071*pits+.057*cuts
    oxide=np.clip(-.35-large*.67-chips*.23,0,1)
    yield 'Brushed mill finish',rgb(wear-.29*oxide,wear+.042*oxide,wear+.13*oxide),89
    stone=.9+large*.032+chips*.061+pits*.135
    strata=np.clip((np.sin(23*(y+.025*large+.024*chips))-.75)*.31,0,.19)
    yield 'Sawn mineral',rgb(stone-strata,stone-.021-strata,stone-.015-strata*.9),90
    yield 'Weathering',rgb(.92+.07*chips,.85+.087*large+.045*chips+.17*pits,.95-.5*oxide),86
    yield 'Fine relief',normal_map(.51*cuts+chips*.3+pits*.29,.29),83
    if 'Patina' in MESH and 'Water' not in MESH:
        oxidized=.865+.085*large+.067*chips+.091*pits+.042*cuts
        film=np.clip(large+chips*.38-.19,0,1)
        yield 'Pitted copper',rgb(oxidized-film*.32,oxidized+film*.093,oxidized+.024*film),90
    if 'Water' in MESH:
        ripple=grains(h,w,5,15,rng)+.6*grains(h,w,8,32,rng)+.18*grains(h,w,15,42,rng)
        yield 'Reflected ripples',normal_map(ripple,1.25),93


def encode_jpeg(pixels,quality,out):
    h,w=pixels.shape[:2]
    image=bpy.data.images.new('Sheet',w,h,alpha=False,float_buffer=True)
    image.colorspace_settings.name='Non-Color'
    rgba=np.ones((h,w,4),dtype='f')
    rgba[:,:,:3]=np.clip(pixels,0,1)
    image.pixels.foreach_set(rgba.ravel())
    scene=bpy.context.scene
    scene.view_settings.view_transform='Raw'
    scene.render.dither_intensity=0
    scene.render.image_settings.file_format='JPEG'
    scene.render.image_settings.color_mode='RGB'
    scene.render.image_settings.quality=quality
    image.save_render(str(out),scene=scene)
    bpy.data.images.remove(image)
    return out.read_bytes()


def export(out,ao):
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)
        bpy.ops.export_scene.gltf(filepath=str(path/'green.glb'),export_format='GLB',
            export_apply=True,export_yup=True,export_materials='EXPORT',export_texcoords=True,
            export_normals=True,export_animations=False,export_lights=False,
            export_cameras=False,export_skins=False,export_morph=False)
        source=(path/'green.glb').read_bytes()
        json_n=struct.unpack_from('<I',source,12)[0]
        doc=json.loads(source[20:20+json_n])
        size=doc['buffers'][0]['byteLength']
        data=bytearray(source[28+json_n:28+json_n+size])
        doc['textures']=[]
        doc['images']=[]
        for i,(name,pixels,quality) in enumerate(textures(ao)):
            raw=encode_jpeg(pixels,quality,path/'surface.jpg')
            data.extend(bytes((-len(data))%4))
            view=len(doc['bufferViews'])
            doc['bufferViews'].append(dict(buffer=0,byteOffset=len(data),byteLength=len(raw)))
            doc['images'].append(dict(name=name,mimeType='image/jpeg',bufferView=view))
            doc['textures'].append(dict(source=i))
            data.extend(raw)
    doc['buffers'][0]=dict(byteLength=len(data),uri='data:application/octet-stream;base64,'+base64.b64encode(data).decode())
    for mat in doc['materials']:
        key=mat['name']
        color,m,r,t=FINISH[key]
        linear=[round(((u/255+.055)/1.055)**2.4,6) for u in bytes.fromhex(color)]
        idx=0 if t=='turf' else (4 if t=='stone' else 3)
        if key=='Patina' and 'Water' not in MESH: idx=7
        mat['pbrMetallicRoughness']=dict(baseColorFactor=[*linear,1],metallicFactor=m,
            roughnessFactor=r,baseColorTexture=dict(index=idx),
            metallicRoughnessTexture=dict(index=2 if idx==0 else 5))
        mat['normalTexture']=dict(index=1 if idx==0 else (7 if t=='water' else 6),
                                  scale=.82 if t=='turf' else (.48 if t=='water' else (.84 if t=='stone' else .24)))
        mat['doubleSided']=key in {'Silk','Ivory','Frond','Blossom','Fern'}
        if key in EMISSION: mat['emissiveFactor']=EMISSION[key]
    out.write_text(json.dumps(doc,separators=(',',':'))+'\n',encoding='utf-8')
    print('Exported',out,out.stat().st_size,'bytes')


def main():
    args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    out=Path(args[args.index('--out')+1]) if '--out' in args else Path(__file__).with_name('hole.gltf')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    terrace()
    pin()
    architecture()
    counts={k:sum(len(f)-2 for f in p) for k,(_,p,_) in MESH.items()}
    print('Triangles',sum(counts.values()),counts)
    turf=assemble()
    export(out,bake_turf(turf))


if __name__ == '__main__':
    main()

