"""Skyline Finale Crown • a playable Blender miniature for Skyline Rooftop Mini-Golf.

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
OUTLINE = [[-4.66, -2.82], [-4.34, -4.18], [-3.45, -5.55], [-1.88, -6.39], [0, -6.67], [1.88, -6.39], [3.45, -5.55], [4.34, -4.18], [4.66, -2.82], [4.66, 4.38], [3.86, 6.13], [2.36, 7.88], [-2.36, 7.88], [-3.86, 6.13], [-4.66, 4.38]]
ISLANDS = [[[-1.85, 1.58], [0.55, 0.92], [1.85, 1.24], [1.85, 1.94], [-0.55, 2.6], [-1.85, 2.28]], [[-1.9, -2.38], [0.73, -1.96], [1.9, -2.42], [1.9, -1.68], [0.73, -1.18], [-1.9, -1.64]]]
BUMPERS = [[-2.15, 5.09, 0.48], [2.15, 5.09, 0.48], [-3.42, -0.22, 0.49], [3.42, -0.22, 0.49]]
TEE = [0, 6.66]
CUP = [0, -5.05]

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


def colonnade(side):
    x=side*5.247
    bay=[-2.42,-.24,1.94,4.12]
    box('Slab',x,.85,-.217,.277,1.116,7.37,bevel=.047)
    box('Coping',x,.85,.228,.411,1.142,7.44,bevel=.024)
    box('Trim',x,.85,.273,.318,1.166,7.464)
    for z in bay:
        box('Slab',x,z,.391,.526,.73,.73,bevel=.029)
        lathe('Bronze',x,z,[(.512,.347),(.565,.347),(.632,.278)],16)
        # Tapered limestone shafts with a rhythm of twelve shallow flutes.
        ribs=[]
        for h,rad in ((.611,.251),(1.89,.204)):
            ribs.append([(x+cos(a)*d,z+sin(a)*d,h) for i in range(36)
                         for a,d in [(tau*i/36,rad*(.885 if i%3==1 else 1))]])
        loft('Coping',ribs)
        lathe('Trim',x,z,[(.583,.313),(.649,.304),(.683,.273)],16)
        lathe('Bronze',x,z,[(1.805,.234),(1.892,.248),(1.98,.331)],16)
        lathe('Trim',x,z,[(1.932,.318),(2.021,.363)],16)
        box('Coping',x,z,1.993,2.133,.782,.779,bevel=.023)
        box('Patina',x,z,2.102,2.284,.689,.73)
        box('Trim',x,z,2.236,2.331,.736,.787,bevel=.019)
    for z0,z1 in zip(bay,bay[1:]):
        # Cast arch soffits echo the scalloped crown over the cup.
        z=(z0+z1)/2
        for mat,w,r,thick in [('Girder',.273,.945,.154),('Trim',.296,.958,.036)]:
            rings=[]
            for i in range(17):
                t=pi*i/16
                rings.append([(x+u,z+v*cos(t),2.117+.745*v*sin(t)) for u,v in
                              ((-w,r),(-w,r+thick),(w,r+thick),(w,r))])
            loft(mat,[list(reversed(row)) for row in rings])
        box('Coping',x,z,2.748,3.095,.71,.286,bevel=.021)
        # Gilded keystone boss on both sides of the opening.
        for s in (-1,1):
            rod('Trim',(x+s*.33,z,2.928),(x+s*.407,z,2.928),.103,8)
    box('Coping',x,.85,3.013,3.219,.86,7.53,bevel=.036)
    box('Iron',x,.85,3.198,3.442,.759,7.449)
    box('Trim',x,.85,3.406,3.47,.828,7.525)
    box('Patina',x,.85,3.446,3.549,.922,7.647,bevel=.031)
    for i in range(21):
        z=-2.609+i*.346
        for s in (-1,1):
            mat='Caramel' if i%5==0 else 'Bronze'
            box(mat,x+s*.383,z,3.252,3.381,.041,.132)
    # The paired front bays carry enamel shields with a gold rising sun.
    z=4.12
    box('Iron',x,z+.217,2.214,3.143,.541,.154,bevel=.028)
    box('Girder',x,z+.298,2.255,3.058,.456,.051)
    rod('Trim',(x,z+.308,2.68),(x,z+.363,2.68),.149,14)
    rod('Caramel',(x,z+.351,2.68),(x,z+.38,2.68),.102,14)


def terraces():
    # Return the seating around the far half of the scalloped perimeter.
    # Each tier has its own inset bronze toe and limestone nosing.
    def sweep(mat,profile):
        rows=[[(x,z,h) for x,z in rim(OUTLINE,d)[:9]] for d,h in profile]
        loft(mat,list(zip(*reversed(rows))))
    for level in range(4):
        d=.18+level*.333
        h=.337+level*.235
        sweep('Slab',[(d,-.215+level*.009),(d+.353,-.215+level*.009),(d+.353,h),(d,h)])
        sweep('Coping',[(d-.025,h-.102),(d+.357,h-.102),(d+.357,h+.024),(d-.017,h+.024)])
        sweep('Bronze',[(d-.033,h-.133),(d+.044,h-.133),(d+.044,h-.091),(d-.033,h-.091)])
    sweep('Iron',[(1.418,1.03),(1.655,1.03),(1.655,1.414),(1.418,1.414)])
    sweep('Trim',[(1.383,1.376),(1.683,1.376),(1.683,1.473),(1.383,1.473)])
    for i,(x,z) in enumerate(rim(OUTLINE,1.525)[:9]):
        if i in (3,4,5):continue
        lathe('Bronze',x,z,[(1.391,.123),(1.549,.152),(1.703,.072)],10)
        bead('Caramel',x,z,1.776,.13,10,5)


def portal():
    # Pleated canopy behind a trophy-shaped gold crown and blue enamel.
    for side in (-1,1):
        x=1.91*side
        z=-7.314
        box('Slab',x,z,.465,1.359,.638,.797,angle=.228*side,bevel=.04)
        box('Coping',x,z,1.301,1.521,.731,.858,angle=.228*side,bevel=.029)
        box('Girder',x,z,1.448,2.965,.475,.582,angle=.228*side,bevel=.036)
        box('Bronze',x,z,2.775,3.128,.617,.76,angle=.228*side,bevel=.027)
        for j in (-1,1):
            beam('Trim',(x+.145*j,z+.203,1.481),(x+.145*j,z+.375,2.827),.057)
        lathe('Patina',x,z,[(3.095,.295),(3.193,.273),(3.304,.185),(3.506,.316)],16)
        lathe('Trim',x,z,[(3.476,.351),(3.574,.352)],16)
        bead('Caramel',x,z,3.659,.192,14,7,1.281)
    box('Iron',0,-7.527,1.010,1.781,3.47,.36,bevel=.063)
    box('Trim',0,-7.53,1.725,1.844,3.661,.418,bevel=.02)
    for i in range(17):
        x=(i-8)*.195
        top=4.033-.061*abs(i-8)**1.46
        z=-7.699+.131*x*x
        box('Iron',x,z,1.697,top,.207,.256,angle=.18*x,bevel=.024)
        box('Patina',x,z+.114,1.88,top-.12,.129,.067,angle=.18*x,bevel=.014)
        box('Trim',x,z+.076,top-.113,top+.082,.066,.162,angle=.18*x,bevel=.026)
    # Each ray starts in the central boss and ends in a cut amber stone.
    for i in range(-3,4):
        t=i*pi/9.5
        a=(.62*sin(t),-7.075,1.864+.374*cos(t))
        b=(1.681*sin(t),-7.075,2.032+1.61*cos(t)-.247*(i%2))
        beam('Bronze',a,b,.237,.179)
        beam('Trim',(a[0],-6.997,a[2]),(b[0],-6.997,b[2]),.104,.1)
        bead('Caramel',*b,.106,9,4)
    box('Bronze',0,-7.107,1.658,2.213,2.327,.284,bevel=.065)
    box('Trim',0,-7.097,1.662,1.754,2.491,.336,bevel=.03)
    box('Trim',0,-7.097,2.066,2.182,2.477,.323,bevel=.032)
    for i in range(-3,4):
        x=i*.315
        box('Tile',x,-6.94,1.797,2.033,.237,.129,bevel=.037)
    # A single luminous boss marks the axis of the centre ray.
    rod('Trim',(0,-6.922,1.911),(0,-6.825,1.911),.177,12)
    rod('Caramel',(0,-6.831,1.911),(0,-6.783,1.911),.12,12,.097)
    # Dark sockets at the back tether the metalwork to the pediment.
    for x in (-.947,0,.947):
        beam('Iron',(x,-7.097,1.923),(x,-7.64,1.923),.164)


def bed(poly,seed):
    slab('Rubber',poly,-.032,.167)
    slab('Bronze',rim(poly,-.028),.146,.263)
    mould('Trim',poly,[(-.112,.219),(-.026,.219),(-.026,.294),(-.112,.294)])
    slab('Depth',rim(poly,-.082),.235,.271)
    rng=np.random.default_rng(seed)
    # Rhythmic seasonal plantings tucked behind both playable splays.
    for i in range(12):
        t=(i+.54)/12
        x=poly[0][0]*(1-t)+poly[2][0]*t
        top=np.interp(x,[p[0] for p in poly[:3]],[p[1] for p in poly[:3]])
        bottom=np.interp(x,[p[0] for p in poly[:2:-1]],[p[1] for p in poly[:2:-1]])
        z=(top+bottom)/2+rng.uniform(-.039,.039)
        for j in range(9):
            a=tau*j/9+rng.uniform(-.24,.24)
            d=rng.uniform(.146,.229)
            h=rng.uniform(.136,.335)
            def pt(r,w,v):
                return (x+cos(a)*d*r-sin(a)*w,z+sin(a)*d*r+cos(a)*w,.254+h*v)
            pts=[pt(0,0,0),pt(.49,-.082,.671),pt(.56,0,.784),
                 pt(1.058,0,1),pt(.49,.082,.671)]
            store('Frond' if j%3 else 'Fern',pts,[(0,1,2),(1,3,2),(2,3,4),(2,4,0)],range(4))
        if i%2:
            rod('Fern',(x,z,.258),(x,z,.61),.012,5)
            for k in range(5):
                a=k*tau/5
                leaf=[(x,z,.563),(x+.093*cos(a-.72),z+.093*sin(a-.72),.632),
                      (x+.153*cos(a),z+.153*sin(a),.676),(x+.093*cos(a+.72),z+.093*sin(a+.72),.632)]
                store('Blossom',leaf,[(0,1,2,3)])
            bead('Caramel',x,z,.625,.053,7,3)


def lamps(x,z,r):
    lathe('Rubber',x,z,[(-.016,r),(.17,r),(.21,r-.034)],18)
    lathe('Bronze',x,z,[(.18,r-.093),(.263,r-.04),(.312,r-.039)],18)
    lathe('Patina',x,z,[(.304,r-.084),(.436,.207),(.512,.182),(.624,.295)],18)
    lathe('Trim',x,z,[(.593,.329),(.678,.339)],18)
    bead('Caramel',x,z,.747,.204,14,7,.93)
    for i in range(5):
        a=i*tau/5
        rod('Trim',(x+.29*cos(a),z+.29*sin(a),.645),(x+.351*cos(a),z+.351*sin(a),.907),.069,7,.021)


def architecture():
    for side in (-1,1):
        colonnade(side)
    terraces()
    portal()
    for i,poly in enumerate(ISLANDS):
        bed(poly,332+i)
    for x,z,r in BUMPERS:
        lamps(x,z,r)
    # Leave a ribbon of grass either side of the inlaid tee marker.
    start={name:len(verts) for name,(verts,_,_) in MESH.items()}
    marker(0,7.387,8)
    for name,(verts,_,_) in MESH.items():
        for i in range(start.get(name,0),len(verts)):
            x,y,h=verts[i]
            verts[i]=(.878*x,(y+7.387)*.755-7.387,h)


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

