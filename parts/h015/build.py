"""Skybridge Crossing • a playable Blender miniature for Skyline Rooftop Mini-Golf.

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
OUTLINE = [[-3.75, -8.15], [3.75, -8.15], [4.95, -6.95], [4.95, -5.1], [3.95, -4.1], [1.94, -4.1], [1.18, -3.34], [1.18, 3.34], [1.94, 4.1], [3.95, 4.1], [4.95, 5.1], [4.95, 6.95], [3.75, 8.15], [-3.75, 8.15], [-4.95, 6.95], [-4.95, 5.1], [-3.95, 4.1], [-1.94, 4.1], [-1.18, 3.34], [-1.18, -3.34], [-1.94, -4.1], [-3.95, -4.1], [-4.95, -5.1], [-4.95, -6.95]]
ISLANDS = []
BUMPERS = [[-3.36, -5.29, 0.52], [3.36, -5.29, 0.52], [-3.36, 5.29, 0.52], [3.36, 5.29, 0.52]]
TEE = [-2.2, 6.95]
CUP = [1.5, -6.5]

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


def warren_truss(sign):
    # A shallow bowstring above the original rivet line gives a clear
    # follow-camera view through the entire centre of the span.
    x=sign*1.438
    def p(z,h,r=0): return (x+sign*r,z,h)
    def pose(t):
        return p(-3.55+7.1*t,.77+1.39*(4*t*(1-t)))
    beam('Girder',p(-3.71,.343),p(3.71,.343),.187,.208)
    beam('Iron',p(-3.67,.272),p(3.67,.272),.218,.073)
    beam('Trim',p(-3.65,.45),p(3.65,.45),.205,.034)
    # Inner, lower brass rail with a row of slender painted balusters.
    for h in (.53,.69):
        rod('Bronze',p(-3.6,h,-.095),p(3.6,h,-.095),.02,8)
    for k in range(20):
        z=-3.37+k*.353
        beam('Iron',p(z,.438,-.093),p(z,.69,-.093),.023)
    # Continuous laminated top chord. Rolled brass cap straddles the flange.
    profile=[]
    for i in range(25):
        xx,z,h=pose(i/24)
        profile.append([(xx+d,z,h+dh) for d,dh in
                        ((-.105,-.078),(-.105,.078),(-.086,.096),(.086,.096),(.105,.078),(.105,-.078))])
    loft('Girder',profile)
    cap=[]
    for i in range(25):
        xx,z,h=pose(i/24)
        cap.append([(xx+d,z,h+dh) for d,dh in
                    ((-.066,.083),(-.066,.117),(.066,.117),(.066,.083))])
    loft('Trim',cap)
    for i in range(9):
        _,z,h=pose(i/8)
        beam('Iron',p(z,.384),p(z,h),.10,.139)
        if i<8:
            _,mid,high=pose((i+.5)/8)
            for endpoint in (z,z+7.1/8):
                beam('Girder',p(endpoint,.402),p(mid,high),.075,.088)
        for k in (.37,h):
            box('Girder',x,z,k-.11,k+.11,.242,.205,bevel=.019)
            for side in (-1,1):
                rod('Trim',p(z,k,.109*side),p(z,k,.141*side),.051,8)
    # The deck rests on a cast iron skirt, including the shell beside the water.
    beam('Iron',p(-3.76,.043),p(3.76,.043),.261,.35)
    for k in range(8):
        z=-3.10625+.8875*k
        box('Bronze',x+sign*.131,z,-.069,.146,.048,.124)
        box('Caramel',x+sign*.156,z,.036,.086,.023,.076)


def gateway(x,z):
    box('Slab',x,z,-.218,.382,.632,.658,bevel=.037)
    box('Coping',x,z,.28,.50,.673,.697,bevel=.027)
    box('Bronze',x,z,.47,.596,.53,.56,bevel=.018)
    box('Girder',x,z,.557,1.647,.385,.406,bevel=.027)
    for sign in (-1,1):
        box('Iron',x+sign*.19,z,.648,1.532,.02,.187)
        box('Trim',x+sign*.198,z,.675,1.485,.023,.063)
        box('Iron',x,z+sign*.2,.648,1.532,.189,.02)
        box('Trim',x,z+sign*.209,.675,1.485,.064,.02)
    box('Iron',x,z,1.592,1.746,.536,.554,bevel=.021)
    lathe('Bronze',x,z,[(1.714,.226),(1.803,.245),(1.889,.163)],12)
    lathe('Caramel',x,z,[(1.871,.144),(2.016,.202),(2.241,.202)],12)
    for i in range(6):
        a=i*tau/6
        rod('Iron',(x+.155*cos(a),z+.155*sin(a),1.861),
            (x+.213*cos(a),z+.213*sin(a),2.263),.016,6)
    lathe('Patina',x,z,[(2.224,.273),(2.286,.274),(2.447,.077),(2.518,.035)],12,False)
    bead('Trim',x,z,2.53,.059,8,4)


def capstan(x,z,r):
    lathe('Rubber',x,z,[(-.02,r),(.184,r),(.228,r-.046)],24)
    lathe('Coping',x,z,[(.193,.44),(.235,.445),(.304,.38),(.341,.38)],20)
    lathe('Bronze',x,z,[(.302,.318),(.37,.342),(.428,.244),(.61,.237),(.671,.366),(.732,.366)],20)
    lathe('Trim',x,z,[(.691,.378),(.728,.378),(.765,.336)],20)
    lathe('Iron',x,z,[(.746,.301),(.782,.293)],20)
    lathe('Caramel',x,z,[(.774,.158),(.814,.142)],16)
    for i in range(8):
        a=i*tau/8
        lathe('Trim',x+.24*cos(a),z+.24*sin(a),[(.772,.029),(.806,.029)],6,False)
    for y in (.457,.52,.583):
        lathe('Patina',x,z,[(y-.026,.258),(y,.28),(y+.026,.258)],20)


def lily(x,z,scale,a,flower):
    # A heart-shaped split rather than a circular disc at the tip.
    for k in range(3):
        phi=a+k*tau/3
        r=scale*(.84 if k==0 else .62)
        px=x+r*cos(phi)
        pz=z+r*sin(phi)
        outline=[]
        for i in range(15):
            angle=phi+(i+.35)*tau/15
            u=r*(.22 if i==0 else 1)
            outline.append((px+u*cos(angle),pz+u*sin(angle)))
        slab('Fern' if k==0 else 'Frond',outline,-.163-.006*k,-.141+k*.007)
    if flower:
        for i in range(9):
            t=tau*i/9+a
            u,v=cos(t),sin(t)
            def point(d,q,h):
                return (x+scale*(d*u-q*v),z+scale*(d*v+q*u),-.143+scale*h)
            pts=[point(0,0,0),point(.54,-.29,.1),point(.58,0,.23),
                 point(.975,0,.62+.085*(i%3)),point(.54,.29,.10)]
            store('Blossom' if i%3 else 'Ivory',pts,[(0,1,2),(1,3,2),(2,3,4),(2,4,0)],range(4))
        bead('Caramel',x,z,-.108,.064,8,4)


def pools(side):
    x=3.18*side
    box('Slab',x,0,-.219,-.175,3.45,7.946)
    box('Water',x,0,-.187,-.15,3.438,7.938)
    box('Patina',side*4.875,0,-.202,.026,.126,7.98,bevel=.017)
    box('Trim',side*4.875,0,.012,.043,.145,7.968)
    for end in (-1,1):
        box('Patina',x,end*3.946,-.206,.017,3.442,.124)
        box('Bronze',side*4.855,end*3.922,-.213,.092,.219,.215,bevel=.023)
    for index,(u,v,scale) in enumerate([(2.31,-2.31,.304),(3.09,-2.84,.178),(4.0,-.33,.32),
                                        (3.43,.06,.14),(3.76,2.34,.284),(2.42,1.61,.211)]):
        lily(u*side,v*side,scale,index*2.325,index%3!=1)
    for z in (-1.43,1.31):
        for i in range(2):
            ring('Tile',3.24*side,z,-.146,.343+i*.17,.018,.012,16)


def architecture():
    for x,z,r in BUMPERS:
        capstan(x,z,r)
    for side in (-1,1):
        pools(side)
        warren_truss(side)
        for end in (-1,1):
            gateway(side*1.713,end*3.671)
    arrow(0,4.95,-pi/2,.47)
    arrow(0,4.44,-pi/2,.30)
    marker(2.2,6.95,5)
    for z in (-.11,.11):
        box('Ivory',0,z,-.006,.003,1.86,.027)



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

