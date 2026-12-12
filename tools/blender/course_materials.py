"""Brush the fairways, bake Cycles contact light and pack the glTF surfaces."""
import base64
import json
import math
import struct
import tempfile
from math import tau
from pathlib import Path

import bpy
import numpy as np

# Original named surfaces retain their visual role after draw-call batching.
GROUPS={
    'Limestone': 'DressedLimestone WeatheredLimestone weathered_limestone_curb CourtyardLimestone PenthouseLimestone',
    'Slate': 'WeatheredGranite CourtyardBasaltGranite HonedBasalt HonedDarkBasalt RooftopConcrete',
    'Cream': 'WarmTravertineAshlar HonedVeinedMarble',
    'Ink': 'NeroMarquinaMarble SlateDialEnamel',
    'Iron': 'CastIronFlue WroughtIronCharcoal DarkWroughtIron RivetedDarkSteel BrushedDarkSteel dark_iron',
    'Gold': 'AgedBrushedBrass PolishedAgedBrass BrushedDecoBrass GildedBronze polished_bronze',
    'Bronze': 'PatinatedBronze PatinatedDarkBronze ArtDecoBronze AgedBronze',
    'Copper': 'PatinatedCopper BurnishedCopper AgedCopperFlashing',
    'Patina': 'VerdigrisCopper VerdigrisCopperRoof patinated_copper',
    'Glass': 'ArchitecturalSkylightGlass ConservatoryGlass PenthouseSmokedGlass solarium_glass',
    'Reed': 'ConservatoryBevelGlass',
    'Lamp': 'WarmTungstenGlass AtriumWarmSoffit WarmArtDecoSconce LanternGlass',
    'Brick': 'AgedKilnBrick KilnTerracottaBrick',
    'Clinker': 'SootyClinkerBrick',
    'Cedar': 'AgedCedarTimber WarmOiledCedar',
    'Walnut': 'DarkAgedCedar OiledDarkCedar CreosoteTimber AgedWalnutBeam OiledDarkWalnut planter_soil',
    'Redwood': 'WeatheredRedwoodStave',
    'Russet': 'AgedRedwoodStaveAlt',
    'Clay': 'BurntTerracottaClay KilnTerracotta',
    'Tile': 'TuscanBarrelTile',
    'Fern': 'BoxwoodDeep olive_foliage',
    'Lime': 'BoxwoodOlive BoxwoodFoliage',
}
KEYS={name:key for key,names in GROUPS.items() for name in names.split()}


def surface(token):
    return KEYS[token.replace(' ','')]


# Hex sRGB, metalness, roughness, surface family. Glazed panels are
# intentionally opaque to avoid sorting and alpha issues on low-end GPUs.
PALETTE={
    'Croquet':('529c68',0,.98,'turf'),
    'Limestone':('ddc39c',.045,.81,'stone'),
    'Slate':('46515a',.08,.76,'stone'),
    'Cream':('efe0bd',.05,.38,'marble'),
    'Ink':('192e39',.39,.22,'marble'),
    'Depth':('111e27',.03,.81,'stone'),
    'Iron':('384855',.67,.37,'metal'),
    'Gold':('f7bd61',.78,.25,'metal'),
    'Bronze':('99633a',.76,.26,'metal'),
    'Copper':('c17642',.72,.33,'metal'),
    'Patina':('378b7f',.56,.43,'oxide'),
    'Glass':('22596b',.50,.14,'metal'),
    'Reed':('4ea6a1',.32,.18,'metal'),
    'Lamp':('ffe39b',.06,.23,'metal'),
    'Brick':('b45134',.02,.80,'brick'),
    'Clinker':('783f35',.02,.81,'brick'),
    'Cedar':('c57240',.015,.53,'timber'),
    'Walnut':('633524',.025,.57,'timber'),
    'Redwood':('a85834',.025,.60,'timber'),
    'Russet':('87402e',.03,.66,'timber'),
    'Clay':('be5836',.05,.73,'stone'),
    'Tile':('ed8443',.06,.52,'stone'),
    'Fern':('35643c',0,.73,'stone'),
    'Lime':('7aab49',0,.74,'stone'),
    'Ivory':('f9e6be',.07,.52,'stone'),
    'Silk':('e43822',.03,.68,'stone'),
    'Amethyst':('ac75d3',.06,.52,'stone'),
    'Rose':('ec684c',.035,.56,'stone'),
    'Turquoise':('118e97',.29,.22,'metal'),
}

# Per-hole selection of the eighth map and a palette for each lawn.
FEATURE=['oxide','timber','oxide','brick','oxide','timber','marble','brick','marble','oxide','oxide']
TURF=['589657','548b53','469362','5b965b','549f72','539961','498461','6c995c','408761','44915c','44976e']
EMISSION={'Lamp':(.96,.48,.125),'Glass':(.009,.029,.036),'Reed':(.015,.036,.036)}


def assemble(meshes,feature):
    """Batch by surface and project gallery-scale UVs in world coordinates."""
    turf=None
    for key,(verts,polys,soft) in meshes.items():
        mesh=bpy.data.meshes.new(key)
        mesh.from_pydata(verts,[],polys)
        mesh.update()
        obj=bpy.data.objects.new(key,mesh)
        bpy.context.collection.objects.link(obj)
        mat=bpy.data.materials.new(key)
        mat.use_nodes=True
        obj.data.materials.append(mat)
        uv=mesh.uv_layers.new(name='Surface')
        family=PALETTE[key][3]
        if family=='turf':
            x0=min(x for x,y,h in verts)-.08
            x1=max(x for x,y,h in verts)+.08
            y0=min(y for x,y,h in verts)-.08
            y1=max(y for x,y,h in verts)+.08
            turf=obj
        for face in mesh.polygons:
            face.use_smooth=face.index in soft
            axis=max(range(3),key=lambda k: abs(face.normal[k]))
            for idx in face.loop_indices:
                x,y,h=mesh.vertices[mesh.loops[idx].vertex_index].co
                if family=='turf':
                    point=((x-x0)/(x1-x0),(y-y0)/(y1-y0))
                else:
                    u,v=((y,h),(x,h),(x,y))[axis]
                    scale={'stone':1.74,'marble':2.18,'brick':1.55,'timber':1.83}.get(family,2.86)
                    point=(u/scale,v/scale)
                uv.data[idx].uv=point
    return turf


def bake_turf(turf):
    """Bake occlusion in Cycles, then blend into a brushed, striped green."""
    scene=bpy.context.scene
    scene.render.engine='CYCLES'
    scene.cycles.samples=9
    scene.cycles.seed=16
    scene.cycles.use_adaptive_sampling=False
    scene.render.threads_mode='FIXED'
    scene.render.threads=2
    bpy.ops.object.select_all(action='DESELECT')
    turf.select_set(True)
    bpy.context.view_layer.objects.active=turf
    width,height=416,736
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


def textures(ao,number,feature):
    rng=np.random.default_rng(2811+number)
    def rgb(*args):
        return np.stack(args,axis=2)
    h,w=ao.shape
    x,y=np.meshgrid(np.arange(w)/w,np.arange(h)/h)
    tuft=grains(h,w,57,109,rng)
    blade=rng.random((h,w))-.5+.35*tuft
    rise=[1.62,1.07,-2.17,1.87,-.97,1.89,2.06,-2.81,.89,1.91,-2.75][number-4]
    pitch=7.13+.39*(number%4)
    stripe=np.tanh(5*np.sin(tau*(y*pitch+x*rise+.018*tuft)))
    field=(.948+.075*stripe+.171*blade+.049*grains(h,w,18,35,rng))*(.45+.55*ao)
    yield 'Bentgrass and contact shading',rgb(.732*field,.942*field,.792*field),92
    yield 'Fine turf nap',normal_map(blade,.265),78
    yield 'Turf roughness',rgb(.62+.38*ao,.93+.09*blade,np.ones_like(ao)),81
    h=w=256
    x,y=np.meshgrid(np.arange(w)/w,np.arange(h)/h)
    large=grains(h,w,6,6,rng)
    chips=grains(h,w,29,27,rng)
    pits=rng.random((h,w))-.5
    cuts=grains(h,w,4,196,rng)
    wear=.838+.091*large+.084*chips+.071*pits+.057*cuts
    oxide=np.clip(-.35-large*.67-chips*.23,0,1)
    yield 'Hand rubbed bronze',rgb(wear-.29*oxide,wear+.042*oxide,wear+.13*oxide),90
    stone=.9+large*.032+chips*.061+pits*.135
    strata=np.clip((np.sin(23*(y+.025*large+.024*chips))-.75)*.31,0,.19)
    yield 'Sawn mineral',rgb(stone-strata,stone-.021-strata,stone-.015-strata*.9),90
    yield 'Weathering',rgb(.92+.07*chips,.85+.087*large+.045*chips+.17*pits,.95-.5*oxide),86
    yield 'Fine relief',normal_map(.51*cuts+chips*.3+pits*.29,.29),83
    if feature=='oxide':
        film=np.clip(large+chips*.4-.18,0,1)
        yield 'Copper bloom',rgb(wear-.31*film,wear+.12*film,wear+.16*film),92
    if feature=='marble':
        vein=np.exp(-abs(np.sin((x+2*y)*tau+.83*large+.23*chips))*12)
        p=.957-.23*vein+.047*large+.049*pits
        yield 'Bookmatched veining',rgb(p,p-.012,p-.024),92
    if feature=='brick':
        yb=8*y+.013*chips
        xb=4*x+.5*(np.floor(yb)%2)+.009*chips
        joint=(np.minimum((yb%1)*.5,xb%1)<.028)
        tone=.88+.12*np.sin(np.floor(xb)*5.3+np.floor(yb)*2.6)+.08*chips+.094*pits
        yield 'Running bond',rgb(*[np.where(joint,m,tone) for m in (.45,.58,.66)]),96
    if feature=='timber':
        yy=y+.013*large+.006*grains(h,w,4,12,rng)
        fibres=.9+.073*np.sin(yy*tau*27)+.14*cuts+.086*chips+.051*pits
        yield 'Rift sawn wood',rgb(fibres,fibres-.021,fibres-.052),90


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


def export_scene(meshes,number,folder,out,credit):
    feature=FEATURE[number-4]
    turf=assemble(meshes,feature)
    ao=bake_turf(turf)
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
        for i,(name,pixels,quality) in enumerate(textures(ao,number,feature)):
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
        color,m,r,family=PALETTE[key]
        if family=='turf':
            color=TURF[number-4]
        linear=[round(((u/255+.055)/1.055)**2.4,6) for u in bytes.fromhex(color)]
        idx=7 if family==feature else (0 if family=='turf' else (3 if family in ('metal','oxide') else 4))
        mat['pbrMetallicRoughness']=dict(baseColorFactor=[*linear,1],metallicFactor=m,
            roughnessFactor=r,baseColorTexture=dict(index=idx),
            metallicRoughnessTexture=dict(index=2 if idx==0 else 5))
        mat['normalTexture']=dict(index=1 if idx==0 else 6,
                                  scale=.82 if idx==0 else (.24 if family in ('metal','oxide') else .76))
        mat['doubleSided']=key in {'Silk','Ivory','Lime','Fern','Rose','Amethyst'}
        if key in EMISSION:
            mat['emissiveFactor']=EMISSION[key]
    doc['asset']['copyright']=credit
    payload=json.dumps(doc,separators=(',',':'),ensure_ascii=False)+'\n'
    limit=8000 if number<9 else 14000
    triangles=sum(len(f)-2 for v,faces,s in meshes.values() for f in faces)
    assert triangles<=limit and len(meshes)<=24,(number,triangles,len(meshes))
    out.write_text(payload,encoding='utf-8')
    print('Exported',out,out.stat().st_size,'bytes')
