"""Construye dos saltos y un desnivel con caja usando copias del suelo del bosque."""

from math import cos, pi, radians, sin, tau
from pathlib import Path
from random import Random
from runpy import run_path
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector, noise
from mathutils.bvhtree import BVHTree


HERE = Path(__file__).resolve().parent
TOOLS = run_path(str(HERE / 'Red-de-captura.py'))
Mesh, game, coord, tube, strand, leaf, material = (
    TOOLS[key] for key in ('Mesh', 'game', 'coord', 'tube', 'strand', 'leaf', 'material'))
RNG = Random(63017)

GAPS = ((-25.40, -24.22), (-21.05, -19.81))
TRENCH_DEPTH = (-8.8, 7.15)
LEDGE = -10.58
LEDGE_TOP = 1.79
PAD = .105
BOX_ORIGIN = -14.05
BOX_Z = -.16
BOX_SIZE = (1.01, .907, .89)

REPLACEMENTS = (
    ('Barranco-del-bosque.blend', 'Relieve · Riberas y barranco', 'Relieve recortado'),
    ('Senda-del-despertar.blend', 'Hierba del sendero', 'Hierba recortada'),
    ('Senda-del-despertar.blend', 'Hojas en el suelo', 'Hojarasca recortada'),
    ('Senda-del-despertar.blend', 'Piedras bajas', 'Piedras recortadas'),
    ('Senda-del-despertar.blend', 'Helechos', 'Helechos recortados'),
)


def smooth(a, b, value):
    t = max(0., min(1., (value-a)/(b-a)))
    return t*t*(3.-2.*t)


def color(tone, factor):
    return tuple(max(0., min(1., x*factor)) for x in tone)

def rip_edge(a,b,side,z):
    """Una grieta estrecha en la ruta y quebrada en los flancos."""
    lateral=smooth(.82,3.37,abs(z+.15))
    bend=(.31*sin(z*.81+.71)+.20*sin(z*1.64-.52)+.13*sin(z*2.8))*lateral
    eroded=(.14+.31*sin(z*.68)**2)*lateral
    return (a if side<0 else b)+bend+side*eroded


def linked(file, name, group):
    with bpy.data.libraries.load(str(HERE / file), link=False) as (source, target):
        target.objects = [next(candidate for candidate in source.objects if candidate.startswith(name))]
    obj = target.objects[0]
    group.objects.link(obj)
    assert obj.type == 'MESH'
    return obj


def split_out(obj, boxes):
    """Recorta sólo los rectángulos designados. Conserva las capas UV y color del bosque."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    world = obj.matrix_world.copy()
    local = world.inverted()
    for xmin, xmax, zmin, zmax in boxes:
        for direction, location in ((0,-xmin), (0,-xmax), (1,-zmin), (1,-zmax)):
            axis = [0.,0.,0.]
            axis[direction] = 1.
            normal = world.to_3x3().transposed() @ Vector(axis)
            point = local @ Vector([location if index == direction else 0. for index in range(3)])
            bmesh.ops.bisect_plane(bm, geom=[*bm.verts,*bm.edges,*bm.faces], dist=.00003,
                plane_co=point, plane_no=normal)
        delete=[]
        for face in bm.faces:
            p = world @ face.calc_center_median()
            if xmin < -p.x < xmax and zmin < -p.y < zmax:
                delete.append(face)
        bmesh.ops.delete(bm,geom=delete,context='FACES')
    bm.to_mesh(obj.data)
    obj.data.update()
    bm.free()


def make_heights(obj):
    positions = [obj.matrix_world @ v.co for v in obj.data.vertices]
    bvh=BVHTree.FromPolygons(positions,[tuple(p.vertices) for p in obj.data.polygons])
    def ground(x,z):
        point,*_ = bvh.ray_cast(coord(game(x,6.,z)),Vector((0.,0.,-1.)),9.)
        if point is None:
            raise ValueError(f'Falta el suelo de la senda en {x:.3f}, {z:.3f}')
        return point.z
    return ground


def cut_scene(group):
    cuts=tuple((a,b,*TRENCH_DEPTH) for a,b in GAPS)
    surface=None
    for file,source,output in REPLACEMENTS:
        obj=linked(file,source,group)
        obj.name=output
        if source.startswith('Relieve'):
            surface=make_heights(obj)
        special = () if source.startswith('Relieve') else ((-14.85,-7.46,-1.16,1.16),)
        split_out(obj,(*cuts,*special))
        # Los triángulos que se conservaron acompañan el contorno de la roca.
        world=obj.matrix_world.copy()
        to_local=world.inverted()
        for vertex in obj.data.vertices:
            p=world @ vertex.co
            x,z=-p.x,-p.y
            if TRENCH_DEPTH[0]<=z<=TRENCH_DEPTH[1]:
                for a,b in GAPS:
                    side=-1 if abs(x-a)<abs(x-b) else 1
                    edge=a if side<0 else b
                    weight=1.-smooth(.005,1.86,abs(x-edge))
                    end_fade=smooth(TRENCH_DEPTH[0],TRENCH_DEPTH[0]+.38,z)*(1.-smooth(TRENCH_DEPTH[1]-.62,TRENCH_DEPTH[1],z))
                    p.x-=weight*end_fade*(rip_edge(a,b,side,z)-edge)
                vertex.co=to_local @ p
        obj.data.update()
    return surface


def face_block(mesh, location, size, tone, grain='x', battered=0.):
    """Prisma de carpintería con cambios pequeños en las esquinas y UV longitudinales."""
    center = Vector(location)
    dx, dy, dz = (v*.5 for v in size)
    corners = ((-dx,-dy,-dz),(dx,-dy,-dz),(dx,dy,-dz),(-dx,dy,-dz),
               (-dx,-dy,dz),(dx,-dy,dz),(dx,dy,dz),(-dx,dy,dz))
    rim=[]
    for x,y,z in corners:
        p=center+Vector((x,y,z))
        for axis in range(3):
            p[axis]+=RNG.uniform(-battered,battered)
        uv=(p.y*1.75+p.z*1.72,p.x*1.58) if grain=='x' else (p.x*1.63+p.z*1.52,p.y*1.59)
        rim.append(mesh.vertex(p,color(tone,RNG.uniform(.83,1.13)),uv))
    for a,b,c,d in ((0,1,2,3),(4,7,6,5),(0,4,5,1),(3,2,6,7),(0,3,7,4),(1,5,6,2)):
        mesh.face(rim[d],rim[c],rim[b],rim[a])


def blades(mesh,x,y,z,h,rng=RNG):
    direction=rng.random()*tau
    forward=game(cos(direction),0,sin(direction))
    across=game(-forward.z,0,forward.x)
    stem=game(x,y-.012,z)
    width=rng.uniform(.009,.026)
    palette=((.35,.414,.228),(.397,.451,.253),(.277,.354,.201),(.469,.456,.251),(.318,.383,.206))
    tone=rng.choice(palette)
    rows=[]
    for step,taper in ((0.,.64),(.33,1.),(.70,.61)):
        spine=stem+game(0,h*step,0)+forward*(h*step**1.65*.50)
        rows.append([mesh.vertex(spine+s*across*width*taper,color(tone,.66+.34*step),(u,step))
            for s,u in ((-1,0),(1,1))])
    tip=mesh.vertex(stem+game(0,h*.96,0)+forward*(h*.52),tone,(.5,1.))
    for a,b in zip(rows,rows[1:]):
        mesh.face(a[0],b[0],b[1],a[1])
    mesh.face(rows[-1][0],tip,rows[-1][1])


def surface_mesh(label, xz, color_at, group, mat, spacing, flip=False):
    mesh, samples = Mesh(), []
    steps_x,steps_z=spacing
    for i in range(steps_x+1):
        row=[]
        for j in range(steps_z+1):
            point=xz(i/steps_x,j/steps_z)
            row.append(mesh.vertex(point,color_at(point),(point.x*.42,point.z*.42)))
            samples.append(point)
        if i:
            for j in range(steps_z):
                ids=(prev[j],prev[j+1],row[j+1],row[j])
                mesh.face(*(ids[::-1] if flip else ids))
        prev=row
    return mesh.finish(label,mat,group),samples


def rock_wall(label, rim, normal, depth, group, mat):
    stone=Mesh()
    steps=(0.,.07,.17,.28,.44,.68,1.)
    for row,t in enumerate(steps):
        indices=[]
        for i,p in enumerate(rim):
            vein=.074*sin(i*.76+11*t)+.11*sin(i*.36-row*.90)
            scatter=noise.noise_vector(Vector(coord(p))/.64)
            lean=(.28*min(1,t*7.)+.35*t+vein)*sin(pi*t/1.85)
            change=game(normal.x*lean,-depth*t+.16*t*sin(i*.52-row),normal.z*lean)
            change+=game(scatter.x,.14*scatter.z,scatter.y)*(.04+.17*t)
            shade=color(RNG.choice(((.355,.391,.376),(.285,.320,.318),(.390,.407,.380),(.336,.362,.347))),
                        .99-.30*t)
            if row<2 and RNG.random()>.41:
                shade=tuple(x*.58+y*.42 for x,y in zip(shade,(.30,.37,.21)))
            indices.append(stone.vertex(p+change,shade,(i*.21,t*depth*.7)))
        if row:
            for j in range(len(rim)-1):
                ids=(old[j],old[j+1],indices[j+1],indices[j])
                stone.face(*(ids[::-1] if normal.x>0. or normal.z>0. else ids))
        old=indices
    wall=stone.finish(label,mat,group)
    cloud=bpy.data.textures.new('Nubes · fractura de la roca',type='CLOUDS')
    cloud.noise_scale=.47
    cloud.noise_depth=2
    mask=wall.vertex_groups.new(name='Fractura en las paredes')
    n=len(rim)
    for i,t in enumerate(steps):
        mask.add(list(range(n*i,n*(i+1))),smooth(0.,.25,t),'REPLACE')
    modifier=wall.modifiers.new('Nubes de la pared','DISPLACE')
    modifier.texture=cloud
    modifier.vertex_group=mask.name
    modifier.strength=.22
    modifier.texture_coords='GLOBAL'
    return wall


def rubble(mesh, position, size):
    main=game(*position)
    tone=(.315,.347,.322)
    rings=[]
    for k,(height,radius) in enumerate(((-.62,.45),(-.2,1.),(.38,.82),(.61,.40))):
        row=[]
        for j in range(7):
            phase=tau*j/7.+k*.19
            f=RNG.uniform(.81,1.17)*radius
            p=main+game(size[0]*cos(phase)*f,size[1]*(height+RNG.uniform(-.15,.14)),size[2]*sin(phase)*f)
            row.append(mesh.vertex(p,color(tone,RNG.uniform(.8,1.25)),(p.x,p.z)))
        if k:
            for j in range(7):
                mesh.face(rings[-1][j],rings[-1][(j+1)%7],row[(j+1)%7],row[j])
        rings.append(row)
    mesh.face(*rings[-1])


def build_gaps(ground, group, materials):
    soil, rock, green, bark, mist = (materials[k] for k in ('soil','rock','grass','bark','mist'))
    grass, roots, chips, vapor = Mesh(), Mesh(), Mesh(), Mesh()
    for number,(a,b) in enumerate(GAPS,1):
        # Arrival on the second gap is slightly lower than takeoff.
        left_heights=(.105,.147)
        right_heights=(.167,.113)
        depth=5.1+.85*number
        for side,edge in ((-1.,a),(1.,b)):
            tag=f'{number} · '+('Partida' if side<0 else 'Llegada')
            length=1.65 if side<0 else 1.85
            cap=left_heights[number-1] if side<0 else right_heights[number-1]
            def top_point(t,u):
                z=-8.78+15.86*u
                lip=rip_edge(a,b,side,z)
                end_fade=smooth(TRENCH_DEPTH[0],TRENCH_DEPTH[0]+.38,z)*(1.-smooth(TRENCH_DEPTH[1]-.62,TRENCH_DEPTH[1],z))
                lip=edge+(lip-edge)*end_fade
                width=length+.37*sin(z*1.08+side)*smooth(.10,.89,t)
                x=lip+side*t*width
                at_edge=cap+.043*sin(z*.64)+.11*smooth(2.35,6.8,abs(z))
                join=smooth(.02,.96,t)
                return game(x,at_edge*(1.-join)+ground(x,z)*join+.013-.041*smooth(.64,1.,t),z)
            def top_paint(p):
                verge=.52+.26*sin(p.z*1.42+p.x*.91)**2
                close=1.-smooth(.27,1.04,abs(p.x-rip_edge(a,b,side,p.z)))
                tone=tuple(x+(y-x)*close for x,y in zip((.303,.335,.254),(.421,.452,.284)))
                return color(tone,verge+.33*RNG.random())
            deck,_=surface_mesh('Musgo · '+tag,top_point,top_paint,group,soil,(12,46),flip=side<0)
            deck['piso_transitable']=True
            border=[top_point(0.,j/54) for j in range(55)]
            rock_wall('Pared · '+tag,border,game(side,0,0),depth,group,rock)
            for j in range(2130):
                t=RNG.random()
                u=RNG.random()
                p=top_point(t,u)
                if RNG.random()<.15+.55*t or abs(p.z)>.98 and RNG.random()<.20:
                    continue
                h=RNG.uniform(.075,.29)*(1. if abs(p.z)>.67 else .71)
                blades(grass,p.x,p.y,p.z,h)
            for j in range(19):
                p=top_point(0.,RNG.uniform(.08,.93))
                distance=RNG.uniform(.32,1.58)
                bend=RNG.uniform(.22,.64)
                path=[p+game(-side*.046,0,0),p+game(-side*.086,-distance*.33,bend*.22),
                      p+game(-side*.08,-distance*.68,bend),p+game(side*.02,-distance,bend*1.1)]
                tube(roots,[path],[.034,.029,.016,.006],(.298,.233,.158),7)
                if j%3==0:
                    strand(roots,(path[1],),(path[2]+game(side*.12,-.54,-.31),),.014,(.262,.211,.153),.055)
            for j in range(17):
                p=top_point(0.,RNG.uniform(.05,.96)) + game(side*RNG.uniform(.16,.55),-RNG.uniform(.57,depth),0)
                rubble(chips,p,(RNG.uniform(.19,.45),RNG.uniform(.35,.86),RNG.uniform(.32,.92)))
            for z in (-6.20,-3.22,1.52,3.12,5.58):
                p=top_point(0.,(z+8.78)/15.86)
                wedge=p+game(side*.048,-RNG.uniform(.32,.84),0.)
                rubble(chips,wedge,(RNG.uniform(.30,.52),RNG.uniform(.44,.74),RNG.uniform(.46,.88)))
        floor = []
        for z in (-8.35,-4.2,0.,3.8,6.87):
            floor.append((a-.95,z,b+1.05))
        for i,(left,z,right) in enumerate(floor):
            pair=[chips.vertex(game(x,-depth+.2*sin(z*.8+x),z),(.215,.242,.246),(float(j),i*.3))
                  for j,x in enumerate((left,right))]
            if i:
                chips.face(old[1],old[0],pair[0],pair[1])
            old=pair
        for j in range(4):
            z=-3.85+j*2.73
            y=-3.7-.55*sin(j*1.6+number)
            points=(game(a-1.34,y,z),game(b+1.32,y,z+.36),
                    game(b+1.43,y+2.14,z+.44),game(a-1.23,y+2.31,z+.12))
            ids=[vapor.vertex(p,(.26,.44,.49),uv) for p,uv in zip(points,((0,0),(1,0),(1,1),(0,1)))]
            vapor.face(*ids)
    grass.finish('Briznas · Bordes de las repisas',green,group)
    roots.finish('Raíces · Fisuras de las repisas',bark,group)
    chips.finish('Piedras · Fondo y paredes',rock,group)
    vapor.finish('Bruma · Bajo las repisas',mist,group,False)


def build_ledge(ground, group, materials):
    soil, rock, green, bark = (materials[k] for k in ('soil','rock','grass','bark'))
    apron, verge = Mesh(), Mesh()
    def crown(t,u):
        high_edge=4.21-.76*smooth(.28,.58,t)
        rock_edge=(.22*sin(t*8.2)+.13*sin(t*20.))*smooth(.49,.95,abs(2*u-1))*(1.-.66*u)
        z=-3.05+(high_edge+3.05)*u+rock_edge
        x=LEDGE+3.26*t+.13*sin(z*1.77)*smooth(.72,2.8,abs(z))*(1.-smooth(.17,.52,t))
        y=LEDGE_TOP*(1.-smooth(.26,1.0,t))+(ground(x,z)+.015)*smooth(.26,1.,t)
        lateral=smooth(.7,3.7,abs(z))
        irregular=.064*sin(t*17.5+z*.88)+.077*sin(t*8.61-z*.48)
        return game(x,y+irregular*lateral,z)
    def slip(t,u):
        x=-15.32+(LEDGE+15.32)*t
        border=abs(2*u-1)
        z=-1.05+1.93*u+.14*sin(x*2.6)*smooth(.67,1.,border)
        fade=smooth(-15.31,-14.72,x)
        side=1.-smooth(.60,.98,abs(z-BOX_Z))
        return game(x,ground(x,z)+(PAD-ground(x,z))*fade*side+.014-.036*smooth(.76,1.,border),z)
    surface_mesh('Musgo · Repisa de la caja',crown,lambda p:color((.435,.473,.285),RNG.uniform(.78,1.10)),
                 group,soil,(24,42))
    surface_mesh('Suelo · Rodada de la caja',slip,lambda p:color((.281,.273,.220),RNG.uniform(.84,1.13)),
                 group,soil,(28,10))
    rock_wall('Pared · Frente del desnivel',[crown(0.,j/43) for j in range(44)],game(1,0,0),2.32,group,rock)
    for side,u in ((-1.,0.),(1.,1.)):
        rock_wall('Pared · Costado '+str(int(side)),[crown(j/22,u) for j in range(23)],
                  game(0,0,side),1.95,group,rock)
    for i in range(1620):
        point=crown(RNG.random(),RNG.random())
        if RNG.random() > .53 or abs(point.z)<.62 and RNG.random()<.61:
            continue
        blades(verge,point.x,point.y,point.z,RNG.uniform(.07,.26))
    verge.finish('Briznas · Salida de la caja',green,group)
    # Granular shallow wheel tracks, scattered grit and worn wood marks.
    for i in range(72):
        t=i/71.
        x=-14.62+(LEDGE+14.62-.17)*t
        for side in (-1.,1.):
            z=BOX_Z+side*(.333+.063*sin(6*t)+RNG.uniform(-.018,.019))
            p=game(x,PAD+.02,z)
            ids=[apron.vertex(p+game(dx,0,dz),color((.204,.191,.15),RNG.uniform(.85,1.08)),(t,.5))
                 for dx,dz in ((-.11,-.033),(.10,-.047),(.125,.037),(-.10,.041))]
            apron.face(*ids)
    apron.finish('Huellas · Dos surcos hacia la repisa',soil,group,False)
    toes, vines=Mesh(),Mesh()
    for t,size in ((.15,(.54,.68,.48)),(.36,(.62,.63,.40)),(.51,(.51,.40,.42)),
                   (.69,(.44,.37,.40)),(.83,(.38,.21,.33))):
        flank=crown(t,0.)+game(.025,-size[1]*.71,.058)
        rubble(toes,flank,size)
    for i in range(22):
        p=crown(0.,RNG.random())
        if (p.z < -1.65 or p.z > 1.15):
            rubble(toes,(p.x+RNG.uniform(-.07,.31),RNG.uniform(-.02,.56),p.z),
                   (RNG.uniform(.16,.47),RNG.uniform(.17,.56),RNG.uniform(.23,.65)))
        if i%2==0:
            q=p+game(-.08,-.46,RNG.uniform(-.25,.39))
            strand(vines,(p,), (q+game(.06,-.63,.39),),RNG.uniform(.018,.033),(.292,.222,.147),.12,7,8)
    toes.finish('Piedras · Base de la repisa',rock,group)
    vines.finish('Raíces · Frente del desnivel',bark,group)


def make_crate(group, materials):
    frame, boards, iron, mud = Mesh(), Mesh(), Mesh(), Mesh()
    for side in (-1,1):
        for j in range(5):
            y=.105+j*.163+RNG.uniform(-.012,.012)
            width=.904 if not (side==1 and j==2) else .512
            tone=RNG.choice(((.425,.328,.224),(.361,.289,.205),(.474,.372,.260),(.399,.324,.256)))
            face_block(boards,(side*(.904-width)*.21,y,side*.416),(width,.144,.062),tone,battered=.009)
            face_block(boards,(side*.472,y,.002),(.056,.142,.78),color(tone,.96),grain='z',battered=.008)
        for end in (-1,1):
            face_block(frame,(side*.422,.456,end*.351),(.132,.897,.129),(.304,.228,.157),grain='y',battered=.008)
        for level in (.126,.758):
            face_block(frame,(0.,level,side*.449),(.966,.098,.044),(.405,.305,.191),battered=.008)
        for j in range(6):
            z=-.354+.143*j
            if side<0:
                face_block(boards,(0.,.847,z),(.953,.083,.127),(.439,.343,.231),battered=.008)
            if j in (0,5):
                face_block(frame,(side*.364,.889,z),(.196,.032,.17),(.339,.261,.196),battered=.006)
    # L-shaped corner irons wrap both adjacent boards.
    for x in (-1.,1.):
        for z in (-1.,1.):
            for y in (.178,.671):
                tone=(.276+RNG.uniform(0.,.07),.186+RNG.uniform(0.,.10),.139+RNG.uniform(0.,.08))
                face_block(iron,(x*.456,y,z*.469),(.184,.160,.028),tone,battered=.007)
                face_block(iron,(x*.522,y,z*.410),(.028,.160,.135),color(tone,.87),battered=.008)
                for offset in (-.046,.045):
                    p=game(x*.45,y+offset,z*.486)
                    tube(iron,[[p-game(0,0,z*.013),p,p+game(0,0,z*.012)]],
                         [.015,.022,.011],(.343,.255,.212),8,8.)
            for j in range(21):
                y=RNG.uniform(.026,.155)
                p=game(x*RNG.uniform(.09,.49),y,z*(.443+.012*sin(j)))
                ids=[mud.vertex(p+game(dx,dy,dz),color((.252,.304,.177),RNG.uniform(.76,1.11)),uv)
                     for dx,dy,dz,uv in ((-.021,-.016,0,(0,0)),(.034,-.011,0,(1,0)),(.022,.039,z*.014,(1,1)),(-.017,.038,z*.011,(0,1)))]
                mud.face(*ids)
    for label,mesh,key,width in (('Listones',boards,'wood',.014),('Travesaños',frame,'wood',.010),
                                 ('Herrajes oxidados',iron,'iron',.006),('Barro con musgo',mud,'soil',0.)):
        obj=mesh.finish(label,materials[key],group)
        if width:
            mod=obj.modifiers.new('Aristas desgastadas','BEVEL')
            mod.width=width
            mod.segments=2
            mod.limit_method='ANGLE'
            mod.angle_limit=radians(33.)
    # All geometry is around (0,0,0), at the centre of the base.
    return group


def export_group(group, target):
    view=bpy.context.view_layer
    temporary=bpy.data.collections.new('Mallas evaluadas de exportación')
    bpy.context.scene.collection.children.link(temporary)
    clones=[]
    for original in group.objects:
        obj=original.copy()
        obj.data=original.data.copy()
        temporary.objects.link(obj)
        clones.append((original.name,obj))
        bpy.ops.object.select_all(action='DESELECT')
        obj.select_set(True)
        view.objects.active=obj
        for modifier in tuple(obj.modifiers):
            bpy.ops.object.modifier_apply(modifier=modifier.name)
        assert not obj.modifiers
    # Set the FBX's exported names without creating duplicates in the editable file.
    for original in tuple(group.objects):
        original.name += ' · original'
    for name,obj in clones:
        obj.name=name
    bpy.ops.object.select_all(action='DESELECT')
    for _,obj in clones:
        obj.select_set(True)
    bpy.ops.export_scene.fbx(filepath=str(target),use_selection=True,object_types={'MESH'},
        use_mesh_modifiers=False,axis_forward='-Z',axis_up='Y',apply_scale_options='FBX_SCALE_UNITS',
        colors_type='LINEAR',prioritize_active_color=True,mesh_smooth_type='FACE',use_triangles=True,bake_anim=False)
    for _,obj in clones:
        bpy.data.objects.remove(obj,do_unlink=True)
    bpy.data.collections.remove(temporary)
    for original in group.objects:
        original.name=original.name.removesuffix(' · original')


def main(target):
    scene=bpy.data.scenes.new('Dos saltos y la repisa de la caja')
    bpy.context.window.scene=scene
    route=bpy.data.collections.new('Sendas, repisas y paredes')
    crate=bpy.data.collections.new('Caja empujable · Pivote en la base')
    backup=bpy.data.collections.new('Piezas de la senda_backup')
    for group in (route,crate,backup):
        scene.collection.children.link(group)
    surf={
        'soil':material('Tierra húmeda con musgo',(.07,.074,.043),(.223,.267,.119),.92,.23,17),
        'rock':material('Roca húmeda estratificada',(.065,.086,.084),(.208,.258,.255),.87,.42,8),
        'grass':material('Hierba verde del borde',(.076,.105,.046),(.21,.29,.118),.89,.14,27),
        'bark':material('Raíces y fibras viejas',(.063,.039,.025),(.17,.116,.064),.92,.31,15),
        'wood':material('Madera mojada · veta y nudos',(.082,.046,.023),(.30,.185,.086),.87,.28,32),
        'iron':material('Hierro picado · óxido',(.064,.045,.037),(.27,.140,.080),.86,.33,41),
        'mist':material('Bruma azul de la grieta',(.035,.065,.087),(.067,.164,.20),1.,0.,6),
    }
    # Stretch one of the noise coordinates along the grain of each wood part.
    nodes=surf['wood'].node_tree.nodes
    mapping=nodes.new('ShaderNodeMapping')
    mapping.inputs['Scale'].default_value=(3.5, .32, 5.)
    uv=nodes.new('ShaderNodeTexCoord')
    links=surf['wood'].node_tree.links
    links.new(uv.outputs['UV'],mapping.inputs['Vector'])
    links.new(mapping.outputs['Vector'],next(n for n in nodes if n.type=='TEX_NOISE').inputs['Vector'])
    ground=cut_scene(route)
    build_gaps(ground,route,surf)
    build_ledge(ground,route,surf)
    make_crate(crate,surf)
    for obj in (*route.objects,*crate.objects):
        if not obj.name.endswith('recortado') and not obj.name.endswith('recortada') and hasattr(obj.data,'set_sharp_from_angle'):
            obj.data.set_sharp_from_angle(angle=radians(51))
        save=obj.copy()
        save.data=obj.data.copy()
        save.name=obj.name+'_backup'
        backup.objects.link(save)
    backup.hide_render=backup.hide_viewport=True
    target.mkdir(parents=True,exist_ok=True)
    export_group(route,target/'RepisasDelBosque.fbx')
    export_group(crate,target/'CajaDelBosque.fbx')
    for obj in crate.objects:
        obj.location+=Vector(coord(game(BOX_ORIGIN,PAD,BOX_Z)))
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            view=area.spaces.active
            view.shading.color_type='VERTEX'
            view.region_3d.view_location=coord(game(-18.,.24,.18))
            view.region_3d.view_rotation=Vector((.26,-1.3,.71)).to_track_quat('Z','Y')
            view.region_3d.view_distance=18.
    bpy.ops.wm.save_as_mainfile(filepath=str(target/'Senda-Repisas-y-Caja.blend'),compress=True)


if __name__=='__main__':
    main(Path(sys.argv[sys.argv.index('--')+1]))
