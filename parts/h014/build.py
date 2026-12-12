"""Solarium Diamond

Original course by ~kestrel-workshop under CC-BY-4.0.
Source https://github.com/loopfunder/skyline-golf/pull/36
Restored geometry, ornament and materials by ~loopfunder-team.
Rebuild from a checkout with Blender 5.3
  blender -b --factory-startup --disable-autoexec --offline-mode -t 2 -P parts/h014/build.py
"""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools" / "blender"))
import course_studio as s
import math
from math import atan2, cos, pi, sin, sqrt, tau


LAYOUT = [
]


def terrace(hole):
    # The first eight cushion segments define the original octagonal footprint.
    # Carry the wider front and back of the green on a full-depth slab.
    outer=s.plan(hole)
    s.slab('Slate',s.rim(outer,.336),-.521,-.087)
    s.mould('Iron',outer,[(-.011,-.438),(.479,-.438),(.479,-.18),(.441,-.13),(-.011,-.13)])
    s.mould('Limestone',outer,[(-.008,-.19),(.461,-.19),(.461,.025),(.428,.061),(-.008,.061)])
    s.mould('Gold',outer,[(.425,-.164),(.474,-.164),(.474,-.101),(.425,-.101)])
    s.mould('Iron',outer,[(-.016,-.069),(.052,-.069),(.052,.184),(.019,.184),(-.016,.153)])
    s.mould('Limestone',outer,[(.021,.048),(.25,.048),(.25,.261),(.033,.261),(.021,.235)])
    s.mould('Patina',outer,[(.008,.241),(.259,.241),(.281,.259),(.281,.305),(.008,.305)])
    s.mould('Gold',outer,[(.011,.294),(.058,.294),(.058,.313),(.011,.313)])
    s.mould('Gold',outer,[(.189,.292),(.216,.292),(.216,.309),(.189,.309)])

    # A stitched reference line at the cushion helps read a bank angle.
    s.mould('Ivory',outer,[(-.196,-.004),(-.168,-.004),(-.168,.002),(-.196,.002)])
    s.mould('Gold',outer,[(-.248,-.003),(-.215,-.003),(-.215,.002),(-.248,.002)])
    for i,(a,b) in enumerate(zip(outer,outer[1:]+outer[:1])):
        x1,z1=a
        x2,z2=b
        length=math.hypot(x2-x1,z2-z1)
        angle=atan2(z2-z1,x2-x1)
        for j in range(round(length/1.69)):
            t=(j+.5)/round(length/1.69)
            x=x1+(x2-x1)*t+.119*sin(angle)
            z=z1+(z2-z1)*t-.119*cos(angle)
            s.box('Gold',x,z,.299,.312,.105,.105,angle+pi/4)
        if length<4:
            # The four small citrus planters sit on the parapet ledge.
            x=(x1+x2)/2+.292*sin(angle)
            z=(z1+z2)/2-.292*cos(angle)
            s.box('Limestone',x,z,.011,.359,1.266,.476,angle)
            s.box('Clay',x,z,.321,.559,1.144,.436,angle)
            s.box('Gold',x,z,.514,.609,1.199,.485,angle)
            s.box('Walnut',x,z,.567,.623,1.094,.421,angle)
            for j in range(-2,3):
                u=.208*j
                X,Z=x+u*cos(angle),z+u*sin(angle)
                h=.841+.085*cos(1.3*j)
                s.lathe('Lime' if j%2 else 'Fern',X,Z,[(.594,.102),(.72,.18),(h,.067)],6,False)
                if j%2==0:
                    s.lathe('Rose',X,Z,[(h-.092,.046),(h-.018,.118),(h+.055,.042)],5,False)

        x,z=s.rim(outer,.334)[i]
        s.lathe('Limestone',x,z,[(.023,.141),(.337,.138)],8,False)
        s.lathe('Gold',x,z,[(.317,.143),(.401,.123)],8,False)
        s.lathe('Lamp',x,z,[(.396,.085),(.538,.082)],8,False)
        s.lathe('Patina',x,z,[(.533,.12),(.624,.013)],8,False)

    # Four original bank rails. Layer the bronze reflector face and a raised
    # diamond motif onto the line the physics engine actually reflects from.
    for x1,z1,x2,z2 in hole['walls'][16:]:
        x,z=(x1+x2)/2,(z1+z2)/2
        length=math.hypot(x2-x1,z2-z1)
        angle=atan2(z2-z1,x2-x1)
        def at(u,d,h):
            return x+u*cos(angle)-d*sin(angle),z+u*sin(angle)+d*cos(angle),h
        for mat,h0,h1,width,extra in [('Iron',-.021,.192,.128,.018),('Bronze',.168,.476,.13,.022),
                                      ('Gold',.174,.223,.154,.031),('Patina',.458,.553,.174,.033),
                                      ('Gold',.549,.589,.164,.023)]:
            s.box(mat,x,z,h0,h1,length+extra,width,angle)
        for sign in (-1,1):
            u=sign*(length/2-.09)
            a,b,_=at(u,0,0)
            s.box('Gold',a,b,.037,.624,.13,.183,angle)
            s.box('Lamp',a,b,.602,.682,.128,.114,angle)
            for k in range(3):
                u=sign*(.32+k*.253)
                for side in (-1,1):
                    A=at(u,side*.073,.243)
                    B=at(u-sign*.128,side*.073,.345)
                    C=at(u,side*.073,.443)
                    s.beam('Gold',A,B,.033,.044)
                    s.beam('Gold',B,C,.033,.044)
        for side in (-1,1):
            s.rod('Ink',at(0,side*.043,.35),at(0,side*.106,.35),.153,9)
            s.rod('Gold',at(0,side*.095,.35),at(0,side*.119,.35),.116,4)


def lantern(x,z,r):
    """Bumpers have caged opal lamps above a striped bronze rebound surface."""
    s.lathe('Iron',x,z,[(-.026,r),(.57,r)],14)
    for h in (.073,.437):
        s.lathe('Gold',x,z,[(h,r+.017),(h+.070,r+.017)],14)
    s.lathe('Patina',x,z,[(.535,r+.012),(.659,r-.07)],14)
    s.lathe('Lamp',x,z,[(.611,.19),(.789,.232),(.938,.146)],12)
    for i in range(6):
        a=tau*i/6
        s.rod('Bronze',(x+.239*cos(a),z+.239*sin(a),.602),
              (x+.177*cos(a),z+.177*sin(a),.958),.021,5)
    s.lathe('Gold',x,z,[(.917,.239),(1.056,.047)],12)
    s.welt('Gold',x,z,.004,r+.153,.029,20)


def foliage(x,z,h,radius,phase):
    # A tier of irregular olive leaves. The dark underside, plump upper crown
    # and paired folds carry the original canopy positions and proportions.
    levels=[]
    for t,rad in ((-.58,.23),(-.29,.86),(.11,1),(.45,.699),(.61,.21)):
        row=[]
        for i in range(10):
            a=tau*i/10+phase+t*.31
            r=radius*rad*(1+.139*sin(a*5+phase+t*2.1))
            row.append((x+cos(a)*r,z+sin(a)*r,h+radius*(t+.05*sin(a*3+phase))))
        levels.append(row)
    s.loft('Fern',levels)
    for j in range(9):
        a=tau*j/9+phase
        def leaf(u,v,k):
            return x+radius*(u*cos(a)-v*sin(a)),z+radius*(u*sin(a)+v*cos(a)),h+k*radius
        verts=[leaf(.13,0,.34),leaf(.69,-.223,.38),leaf(1.142,.024,.239),
               leaf(.638,.218,.387),leaf(.69,0,.635)]
        s.store('Lime' if j%3 else 'Fern',verts,[(0,1,4),(1,2,4),(2,3,4),(3,0,4)])
        if j%2==0:
            X,Z,H=leaf(.876,0,.087)
            s.rod('Walnut',leaf(.684,0,.697),(X,Z,H),.012,4)
            s.bead('Gold' if j%4 else 'Rose',X,Z,H,.095*radius,6,3,1.13)


def olive():
    """Twisted main stem, three scaffold branches and two high sprays."""
    levels=[]
    for h,x,z,r in ((.185,0,0,.24),(.424,0,0,.139),(.971,-.085,.04,.13),
                    (1.44,.056,.014,.10),(1.897,0,0,.142),(2.295,0,0,.071)):
        levels.append([(x+r*cos(tau*i/9+h*.44),z+r*sin(tau*i/9+h*.44),h) for i in range(9)])
    s.loft('Walnut',levels)
    for i,(x,z,h,r) in enumerate(((0,0,2.40,.735),(.45,-.2,2.10,.487),(-.40,.25,2.15,.535),
                                  (.10,.45,2.6,.442),(-.2,-.4,2.7,.446))):
        if i:
            base=(.041,.019,1.31+.175*i)
            joint=(x*.689,z*.689,h-.306)
            s.rod('Walnut',base,joint,.084,7,.055)
            s.rod('Walnut',joint,(x,z,h),.063,6,.041)
        foliage(x,z,h,r,i*1.037)

    # Underplant with overlapping folded, lanceolate leaves.
    for i in range(18):
        a=tau*i/18
        x,z=.987*cos(a),.987*sin(a)
        for j in range(5):
            angle=a+tau*j/5
            def p(u,v,h):
                return x+u*cos(angle)-v*sin(angle),z+u*sin(angle)+v*cos(angle),h
            verts=[p(0,0,.243),p(.157,-.094,.372),p(.411,0,.506+.106*sin(i+j)),
                   p(.157,.094,.372),p(.184,0,.501)]
            s.store('Lime' if (i+j)%2 else 'Fern',verts,[(0,1,4),(1,2,4),(2,3,4),(3,0,4)])


def solarium(hole):
    island=[(row[0],row[1]) for row in hole['walls'][8:16]]
    s.slab('Slate',island,-.063,.182)
    s.slab('Walnut',s.rim(island,-.143),.154,.253)
    s.mould('Limestone',island,[(-.18,.081),(0,.081),(0,.329),(-.18,.329)])
    s.mould('Gold',island,[(-.185,.302),(.025,.302),(.025,.383),(-.185,.383)])
    s.mould('Patina',island,[(-.133,.345),(-.02,.345),(-.02,.398),(-.133,.398)])
    olive()

    # Four columns maintain the original 1.25 m radius and the 4.2 m gallery.
    corners=[]
    for i in range(4):
        angle=pi/4+pi*i/2
        x,z=1.25*cos(angle),1.25*sin(angle)
        corners.append((x,z))
        s.lathe('Limestone',x,z,[(.204,.184),(.657,.159),(.761,.114)],8,False)
        s.lathe('Patina',x,z,[(.683,.096),(3.837,.083)],10)
        s.lathe('Gold',x,z,[(.581,.181),(.739,.187),(.87,.083)],10)
        s.lathe('Gold',x,z,[(3.64,.093),(3.821,.213),(4.21,.152)],10,False)
        for h in (1.021,3.461):
            s.lathe('Gold',x,z,[(h,.108),(h+.108,.116)],10)
        for j in range(4):
            a=pi*j/2
            X,Z=x+.083*cos(a),z+.083*sin(a)
            s.rod('Gold',(X,Z,.769),(X,Z,3.76),.013,4)
    for a,b in zip(corners,corners[1:]+corners[:1]):
        def pos(t,h):
            return a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t,h
        s.beam('Patina',pos(-.04,4.134),pos(1.04,4.134),.123,.091)
        arc=[pos(i/10,3.064+.96*sin(pi*i/10)**.64) for i in range(11)]
        for p,q in zip(arc,arc[1:]):
            s.beam('Gold',p,q,.054,.062)
        for j in range(5):
            t=(j+.5)/5
            s.rod('Iron',pos(t,3.038+.96*sin(pi*t)**.64),pos(t,4.18),.027,5)
        s.rod('Gold',pos(.5,3.641),pos(.5,4.152),.029,6)
        X,Z,_=pos(.5,0)
        s.lathe('Lamp',X,Z,[(3.432,.05),(3.543,.154),(3.723,.061)],8,False)

    # The diamond lantern has eight independently cut panes with staggered
    # amber lozenges, standing seams and a vented bronze finial.
    for h,r,w,d,key in ((4.19,1.436,.182,.141,'Iron'),(4.247,1.464,.17,.089,'Gold'),
                         (4.369,1.495,.207,.135,'Patina')):
        s.ring(key,0,0,h,r,w,d,16)
    for i in range(8):
        a,b=tau*i/8,tau*(i+1)/8
        def glass(t,k,raise_by=0):
            r=1.486-1.32*k+raise_by
            return (r*((1-t)*cos(a)+t*cos(b)),r*((1-t)*sin(a)+t*sin(b)),4.296+2.24*k)
        s.store('Glass' if i%2 else 'Reed',[glass(0,0),glass(1,0),glass(1,1),glass(0,1)],[(0,1,2,3)])
        s.rod('Gold',glass(0,0,.007),glass(0,1,.007),.043,6)
        for k in (.157,.701):
            s.beam('Patina',glass(0,k,.012),glass(1,k,.012),.044,.06)
        shape=[glass(t,k,.017) for t,k in ((.5,.225),(.824,.392),(.5,.631),(.176,.392))]
        s.store('Turquoise' if i%2 else 'Lamp',shape,[(0,1,2,3)])
        for p,q in zip(shape,shape[1:]+shape[:1]):
            s.beam('Gold',p,q,.022,.056)
    s.lathe('Bronze',0,0,[(6.396,.238),(6.524,.32),(6.604,.17)],12)
    s.lathe('Lamp',0,0,[(6.59,.144),(6.867,.134)],8,False)
    s.lathe('Gold',0,0,[(6.841,.211),(6.978,.113),(7.236,.017)],12)


def details(hole):
    terrace(hole)
    for x,z,r in hole['bumpers']:
        lantern(x,z,r)
    solarium(hole)


def main():
    out = HERE / "hole.gltf"
    if "--out" in sys.argv:
        out = Path(sys.argv[sys.argv.index("--out") + 1]).resolve()
    s.finish(HERE, out, "~kestrel-workshop", 36, details, layout_data=LAYOUT)


if __name__ == "__main__":
    main()
