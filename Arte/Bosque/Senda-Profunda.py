"""Alarga el sendero y modela raíces enraizadas, grietas profundas y un rellano continuo."""

from math import cos, pi, radians, sin, tau
from pathlib import Path
from random import Random
from runpy import run_path
import sys

import bmesh
import bpy
from mathutils import Vector


HERE = Path(__file__).resolve().parent
PREVIOUS = run_path(str(HERE / 'Senda-Repisas-y-Caja.py'))
apply_path_soil = run_path(str(HERE / 'Tierra-del-sendero.py'))['aplicar']
Mesh, game, coord, tube, strand, leaf, material, surface_mesh, smooth, rock_wall, rubble, blades = (
    PREVIOUS[key] for key in ('Mesh','game','coord','tube','strand','leaf','material','surface_mesh','smooth','rock_wall','rubble','blades'))
SHIFT = -22.
WAKE_SHIFT = -40.
ARRIVAL_JOIN = -50.12
RIVER_SHIFT = 31.
APPROACH_START, APPROACH_END = 10.2, 11.7
GAPS = tuple((a + SHIFT, b + SHIFT) for a, b in PREVIOUS['GAPS'])
LEDGE, HEIGHT = -23.0, 1.79
TERRACE_DIVISIONS = (71, 46)
YARD = .13
RNG = Random(813920)
FOREGROUND_GRASS = ('Briznas · Hierba del sendero original', 'Briznas · Bordes de las repisas')
FOREGROUND_LEAVES = 'Follaje · Hojarasca del sendero original'


def grade(x, z, original):
    """Conecta el piso existente al oeste y forma un suelo cómodo para la caja."""
    west = original(max(-27.965, x-SHIFT), z)
    if x < -35.8:
        height = west
    octaves = .042*sin(x*.79+z*.68) + .063*sin(x*.38-z*.89) + .065*(z*.18)**2
    if -35.8 <= x < -28:
        begin = smooth(-35.8, -32.2, x)
        end = smooth(-29.50, -28., x)
        middle = west*(1.-begin) + octaves*begin
        height = middle*(1.-end) + original(-27.965, z)*end
    if x >= -28:
        height = original(max(-27.965,x),z)
    pad = smooth(-32.8, -31.3, x)*(1.-smooth(LEDGE+.07, LEDGE+2.2, x))
    pad *= smooth(-3.68,-2.51,z)*(1.-smooth(3.42,4.53,z))
    return height*(1.-pad)+YARD*pad


def color(rgb, gain):
    return tuple(max(0.,min(1.,v*gain)) for v in rgb)


def bend_fissures(obj):
    ends = PREVIOUS['TRENCH_DEPTH']
    for v in obj.data.vertices:
        x,z=-v.co.x,-v.co.y
        if ends[0] <= z <= ends[1]:
            fade=smooth(ends[0],ends[0]+.38,z)*(1.-smooth(ends[1]-.62,ends[1],z))
            for a,b in GAPS:
                side=-1 if abs(x-a)<abs(x-b) else 1
                center=a if side<0 else b
                edge=PREVIOUS['rip_edge'](a,b,side,z)
                v.co.x -= (edge-center)*fade*(1.-smooth(.005,1.86,abs(x-center)))
    obj.data.update()


def approach_origin(x):
    extra = max(0., min(RIVER_SHIFT, (x - APPROACH_START) * RIVER_SHIFT /
                      (APPROACH_END - APPROACH_START + RIVER_SHIFT)))
    return x - extra


def insert_river_approach(terrain):
    mesh = bmesh.new()
    mesh.from_mesh(terrain.data)
    for x in (APPROACH_START, APPROACH_END):
        # Divide the triangles at both ends so neither bank is stretched.
        bmesh.ops.bisect_plane(mesh, geom=[*mesh.verts, *mesh.edges, *mesh.faces],
            plane_co=Vector((-x, 0., 0.)), plane_no=Vector((1., 0., 0.)), dist=.00003)
    for vertex in mesh.verts:
        amount = max(0., min(1., (-vertex.co.x - APPROACH_START) / (APPROACH_END - APPROACH_START)))
        vertex.co.x -= RIVER_SHIFT * amount
    mesh.to_mesh(terrain.data)
    mesh.free()
    terrain.data.update()


def extensions(group, palette):
    terrain=PREVIOUS['linked']('Barranco-del-bosque.blend','Relieve · Riberas y barranco',group)
    ground=PREVIOUS['make_heights'](terrain)
    terrain.name='Relieve readaptado'
    for v in terrain.data.vertices:
        x,z = -v.co.x,-v.co.y
        if -33.<x<-20.6 and -3.69<z<4.54:
            v.co.z=grade(x,z,ground)
    insert_river_approach(terrain)
    def walk(x,z):
        return grade(x,z,ground)
    new,_ = surface_mesh('Suelo · Camino del oeste',
        lambda t,u: game(ARRIVAL_JOIN+22.23*t,walk(ARRIVAL_JOIN+22.23*t,-13.+26.0*u),-13.+26.0*u),
        lambda p: color((.297,.327,.239),.75+.24*sin(p.z*2.7+p.x*.82)**2+.19*RNG.random()),
        group,palette['soil'],(178,82))
    PREVIOUS['split_out'](new,tuple((a,b,*PREVIOUS['TRENCH_DEPTH']) for a,b in GAPS))
    bend_fissures(new)
    return walk, ground


def arrival(group, palette, original, walk):
    west = ARRIVAL_JOIN + WAKE_SHIFT - SHIFT

    def heights(x, z):
        restored = original(max(-27.965, x - WAKE_SHIFT), z)
        join = smooth(ARRIVAL_JOIN - 2.8, ARRIVAL_JOIN, x)
        return restored * (1. - join) + walk(x, z) * join

    def point(t, u):
        x, z = west + (ARRIVAL_JOIN - west) * t, -13. + 26. * u
        return game(x, heights(x, z), z)

    surface_mesh('Suelo · Antes de las grietas', point,
        lambda p: color((.297,.327,.239),.75+.24*sin(p.z*2.7+p.x*.82)**2+.19*RNG.random()),
        group, palette['soil'], (146,82))

    for source, label, key in (
        ('Troncos del sendero', 'Raíces · Troncos del sendero original', 'bark'),
        ('Troncos de fondo', 'Raíces · Troncos de fondo del sendero', 'bark'),
        ('Follaje y ramas', 'Follaje · Dosel del sendero original', 'grass'),
        ('Helechos', 'Briznas · Helechos del sendero original', 'grass'),
        ('Hierba del sendero', 'Briznas · Hierba del sendero original', 'grass'),
        ('Hojas en el suelo', FOREGROUND_LEAVES, 'grass'),
        ('Piedras bajas', 'Piedras · Piedra baja del sendero original', 'rock'),
    ):
        obj = PREVIOUS['linked']('Senda-del-despertar.blend', source, group)
        obj.name = label
        obj.location.x -= WAKE_SHIFT
        obj.data.materials.clear()
        obj.data.materials.append(palette[key])


def fracture_floor(group,palette):
    bottom, spears, hanging, mist=Mesh(),Mesh(),Mesh(),Mesh()
    for a,b in GAPS:
        mid=(a+b)*.5
        old=None
        for i in range(17):
            z=-10.+i*1.14
            y=-6.05-.5*sin(z*.74)+RNG.uniform(-.27,.26)
            row=[]
            for j in range(8):
                x=mid-2.87+j*.77+RNG.uniform(-.134,.13)
                shade=color((.14,.161,.167),RNG.uniform(.71,1.26))
                row.append(bottom.vertex(game(x,y+RNG.uniform(-.30,.33),z),shade,(j*.34,i*.37)))
            if old:
                for j in range(7):
                    bottom.face(old[j+1],old[j],row[j],row[j+1])
            old=row
        for i in range(83):
            x=RNG.uniform(a-1.34,b+1.22)
            z=RNG.uniform(-8.72,6.85)
            h=RNG.uniform(.34,1.68)
            rubble(spears,(x,-6.16+h*.39,z),(RNG.uniform(.16,.59),h,RNG.uniform(.25,.87)))
        for i in range(9):
            side=(-1)**i
            edge=a if side<0 else b
            z=RNG.uniform(-6.5,5.81)
            top=game(edge,-1.02-RNG.uniform(0.,1.23),z)
            points=[top,top+game(-side*.35,-.28,.38),top+game(-side*.59,-.69,.78),
                    top+game(-side*.46,-1.09,1.21)]
            tube(hanging,[points],[.046,.035,.018,.003],(.18,.152,.114),8)
        for i in range(8):
            z=-7.8+1.92*i
            y=-5.0+.44*sin(i*.64)
            coords=[game(a-1.6,y,z),game(b+1.6,y+.23,z+.20),
                    game(b+1.74,y+2.18,z+.35),game(a-1.75,y+2.35,z+.12)]
            uv=((0,0),(1,0),(1,1),(0,1))
            mist.face(*(mist.vertex(v,(.10,.20,.26),t) for v,t in zip(coords,uv)))
    bottom.finish('Piedras · Lecho perdido en la bruma',palette['rock'],group)
    spears.finish('Piedras · Dientes de roca al fondo',palette['rock'],group)
    hanging.finish('Raíces · Siluetas en la grieta',palette['bark'],group)
    mist.finish('Bruma · Fondo oscuro de las grietas',palette['mist'],group,False)

def far_bank(group,palette,ground):
    shoulders, exposed = Mesh(), Mesh()
    for index,(a,b) in enumerate(GAPS,1):
        def slope(t,u):
            x=a-.48+(b-a+.94)*t
            z=2.45+u*4.94+.16*sin(t*pi*2.)
            distance=smooth(.28,.998,u)
            low=-6.1+sin(t*8.13+u*5.1)*.49
            top=ground(x,z)-.20+.14*sin(t*5.5)
            return game(x,low*(1.-distance)+top*distance,z)
        surface_mesh('Piedras · Talud del fondo '+str(index),slope,
            lambda p: color((.19,.214,.216),RNG.uniform(.69,1.20)),group,palette['rock'],(15,21))
        for i in range(12):
            p=slope(RNG.random(),RNG.uniform(.43,.99))
            rubble(shoulders,p,(RNG.uniform(.27,.84),RNG.uniform(.40,1.21),RNG.uniform(.34,.79)))
        base_x,base_z=(a-.72,5.07) if index==1 else (b+.72,4.65)
        direction=1. if index==1 else -1.
        toe=game(base_x+direction*.38,ground(base_x,base_z),base_z)
        rubble(shoulders,(toe.x,toe.y-1.74,toe.z-.47),(.75,2.93,1.08))
        rubble(shoulders,(toe.x+direction*.19,toe.y-2.04,toe.z+.12),(.58,3.17,.80))
        for j,(dx,dz) in enumerate(((-.94,-.56),(-.71,-1.36),(.24,-1.18),(.59,-.67),(.83,.43),(-.83,.59))):
            dx*=direction
            p=game(base_x,ground(base_x,base_z),base_z)
            end=p+game(dx*1.82,0,dz*1.69)
            lip = a if index==1 else b
            on_face=(end.x-lip)*direction>-.05
            if on_face:
                end.x=lip-direction*.054
            end.y=ground(end.x,end.z)-(.69 if on_face else .075)
            branch=p.lerp(end,.58)
            branch.y=ground(branch.x,branch.z)+.18
            path=[p+game(dx*.20,.69,dz*.15),p+game(dx*.55,.30,dz*.43),branch,end]
            tube(exposed,[path],[.237,.185,.098,.017],color((.294,.239,.174),1.0+.07*sin(j)),9,1.75)
            strand(exposed,(branch,), (end+game(-direction*.24,-.28,.21),),.039,(.263,.216,.167),.069,8,8)
    shoulders.finish('Piedras · Apoyos bajo las raíces',palette['rock'],group)
    exposed.finish('Raíces · Encajadas en roca y tierra',palette['bark'],group)


def tree(wood,foliage,x,z,radius,height,ground,rooted=False):
    center=game(x,ground(x,z)-.09,z)
    side=game(RNG.uniform(-.90,.90),0.,RNG.uniform(-.76,.74))
    path=[center+side*(t**1.42)+game(radius*.17*sin(5.7*t),t*height,radius*.14*sin(t*7.1))
          for t in (0.,.025,.08,.21,.40,.61,.84,1.)]
    scales=(1.62,1.31,1.02,.79,.62,.49,.37,.22) if rooted else (1.39,1.15,1.,.83,.68,.54,.35,.22)
    tone=RNG.choice(((.248,.257,.226),(.302,.278,.224),(.267,.293,.245),(.244,.251,.241)))
    tube(wood,[path],[radius*q for q in scales],tone,16,1.)
    for i in range(7 if rooted else 4):
        angle=tau*i/(7 if rooted else 4)+RNG.uniform(-.23,.23)
        spread=radius*RNG.uniform(2.35,3.37)
        vector=game(cos(angle),0,sin(angle))
        tip=center+vector*spread
        # Las raíces que apuntan hacia una abertura se agarran al canto y caen por la pared.
        near_gap=next(((a,b) for a,b in GAPS if a < tip.x < b and abs(tip.z)<7.1),None)
        if near_gap:
            tip.x=(near_gap[0]-.046) if x<near_gap[0] else (near_gap[1]+.046)
        tip.y=ground(tip.x,tip.z)-(.35 if near_gap else .022)
        middle=center.lerp(tip,.58)
        middle.y=max(middle.y,ground(middle.x,middle.z)+radius*.12)
        points=[center+vector*radius*.31+game(0,radius*.91,0),center+vector*radius*.91+game(0,radius*.42,0),
                middle, tip]
        tube(wood,[points],[radius*.34,radius*.27,radius*.145,.024],color(tone,1.07),10,1.)
        twig=tip+vector*.38+game(0.,0.,RNG.uniform(-.29,.29))
        twig.y=ground(twig.x,twig.z)-(.32 if near_gap else .035)
        strand(wood,(middle,),(twig,),radius*.08,color(tone,.94),.083,7,6)
    for k in range(4):
        angle=tau*(k/4.)+RNG.uniform(-.33,.33)
        drift=game(cos(angle),0.,sin(angle))
        start=path[4+k%2]-game(0,RNG.uniform(.09,.61),0)
        span=radius*RNG.uniform(3.1,6.4)
        end=start+drift*span+game(0,span*RNG.uniform(.58,1.25),0)
        curve=[start,start.lerp(end,.53)-game(0,span*.09,0),end]
        tube(wood,[curve],[radius*.25,radius*.154,.025],tone,8)
        for i in range(32):
            p=end+game(RNG.uniform(-1.65,1.65),RNG.uniform(-.55,.81),RNG.uniform(-1.62,1.62))
            leaf(foliage,p.x,p.y,p.z,RNG.uniform(.23,.74),color((.245,.285,.203),RNG.uniform(.71,1.18)))


def upper_path(ground,group,palette):
    crown_end=-7.32
    flat_end=-11.38
    def terrace(t,u):
        x=LEDGE+(crown_end-LEDGE)*t
        near=-3.71+.18*sin(t*17.4)+.13*sin(t*29.1)
        far=4.91-.83*smooth(-11.8,-9.8,x)-.63*smooth(-9.83,-7.4,x)
        z=near+(far-near)*u
        fringe=smooth(.66,3.64,abs(z))
        drop=smooth(flat_end,crown_end,x)
        height=HEIGHT*(1.-drop)+(ground(x,z)+.015)*drop
        return game(x,height+fringe*(.083*sin(x*1.16+z*.47)+.071*sin(z*2.2)),z)
    surface_mesh('Musgo · Rellano del bosque',terrace,
        lambda p: color((.386,.431,.263), .84+.23*RNG.random()),group,palette['soil'],TERRACE_DIVISIONS)

    def downhill_edge(t, u):
        start = flat_end - 2.10
        x = start + (crown_end - start) * t
        inner = terrace((x - LEDGE) / (crown_end - LEDGE), .009)
        spread = smooth(0., .35, t) * (1. - smooth(.72, 1., t))
        width = .15 + spread * (2.05 + .21 * sin(x * 2.8))
        z = inner.z - width * u
        floor = ground(x, z)
        rise = inner.y - ground(x, inner.z)
        y = floor + (rise + .012) * (1. - smooth(0., .91, u)) - .045 * smooth(.71, 1., u)
        return game(x, y, z)

    # The skirt blends the visible side of the descent into the original floor.
    surface_mesh('Transición visual · Tierra de la bajada', downhill_edge,
        lambda p: (.297,.327,.239), group, palette['soil'], (36,18), flip=True)

    rock_wall('Pared · Escalón de piedra',[terrace(0.,i/52) for i in range(53)],game(1,0,0),2.44,group,palette['rock'])
    for sign,u in ((-1,0.),(1,1.)):
        rock_wall('Pared · Lateral del rellano '+str(sign),[terrace(i/75,u) for i in range(76)],
                  game(0,0,sign),2.24,group,palette['rock'])
    turf, wood, canopy, stones=Mesh(),Mesh(),Mesh(),Mesh()
    for i in range(4900):
        p=terrace(RNG.random(),RNG.random())
        if RNG.random()<(.68 if abs(p.z)<.77 else .18):
            continue
        blades(turf,p.x,p.y,p.z,RNG.uniform(.065,.245))
    for t,u,radius in ((.20,.91,.58),(.38,.04,.52),(.49,.96,.72),(.70,.88,.54),(.83,.94,.59)):
        p=terrace(t,u)
        def bank(x,z,anchor=p):
            return anchor.y-.03-.16*max(0.,abs(z-anchor.z)-radius*.58)
        tree(wood,canopy,p.x,p.z,radius,RNG.uniform(9.0,13.7),bank,t in (.20,.49))
    for t in (.06,.11,.28,.44,.62,.75):
        for u in (0.,1.):
            p=terrace(t,u)
            p.y-=RNG.uniform(.56,1.38)
            rubble(stones,p,(RNG.uniform(.32,.69),RNG.uniform(.42,.82),RNG.uniform(.35,.69)))
    turf.finish('Briznas · Bosque sobre el desnivel',palette['grass'],group)
    wood.finish('Raíces · Arbolado arraigado del rellano',palette['bark'],group)
    canopy.finish('Follaje · Copas del rellano',palette['grass'],group)
    stones.finish('Piedras · Estratos del rellano',palette['rock'],group)


def shape_rim(rim, group):
    """Sculpt the guide with Blender's smooth proportional falloff."""
    mesh = bpy.data.meshes.new('Guía del canto')
    mesh.from_pydata([coord(point) for point in rim], [(i, i+1) for i in range(len(rim)-1)], [])
    guide = bpy.data.objects.new(mesh.name, mesh)
    group.objects.link(guide)
    active = bpy.context.view_layer.objects.active
    selected = list(bpy.context.selected_objects)
    settings = bpy.context.scene.tool_settings
    select_mode = tuple(settings.mesh_select_mode)
    settings.mesh_select_mode = (True, False, False)
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active = guide
    guide.select_set(True)
    for x, radius, outward, lift in (
        (-22.42, .79, .34, .13), (-21.55, .50, -.24, -.09), (-20.78, .83, .40, .15),
        (-19.78, .62, -.29, -.10), (-18.91, .93, .37, .11), (-18.06, .52, -.21, -.11),
        (-17.28, .78, .35, .16), (-16.42, .57, -.25, -.09), (-15.60, .74, .32, .11),
        (-14.81, .56, -.18, -.07), (-14.22, .60, .22, .08),
    ):
        index = min(range(len(rim)), key=lambda i: abs(rim[i].x - x))
        for vertex in mesh.vertices:
            vertex.select = vertex.index == index
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.transform.translate(value=coord(game(0., lift, -outward)), orient_type='GLOBAL',
            use_proportional_edit=True, proportional_edit_falloff='SMOOTH', proportional_size=radius,
            use_proportional_connected=True)
        bpy.ops.object.mode_set(mode='OBJECT')
    guides = [game(-v.co.x, v.co.z, -v.co.y) for v in mesh.vertices]
    bpy.data.objects.remove(guide, do_unlink=True)
    bpy.data.meshes.remove(mesh)
    settings.mesh_select_mode = select_mode
    bpy.context.view_layer.objects.active = active
    for obj in selected:
        obj.select_set(True)
    return guides


def rocky_camera_rim(route, details):
    """Visual overhang on the camera side of the box ledge."""
    top = route.objects['Musgo · Rellano del bosque']
    wall = route.objects['Pared · Lateral del rellano -1']
    grass = route.objects['Briznas · Bosque sobre el desnivel']
    # The first vertex of each terrace row is the original edge facing the camera.
    row_size = TERRACE_DIVISIONS[1] + 1
    rim = [game(-v.co.x, v.co.z, -v.co.y) for v in list(top.data.vertices)[::row_size]
           if -v.co.x <= -13.06]
    sculpted = shape_rim(rim, details)
    cap, cliff, loose, tufts = Mesh(), Mesh(), Mesh(), Mesh()
    relief = Random(51943)
    weights = []
    edge_vertices = set()
    for i, (base, guide) in enumerate(zip(rim, sculpted)):
        x = base.x
        fade = smooth(LEDGE, LEDGE+.57, x) * (1.-smooth(-14.67, -13.20, x))
        lip = base + game(0., fade*(guide.y-base.y+.024), -.008 + fade*(guide.z-base.z-.265))
        cap_row = []
        for u in (0., .42, 1.):
            p = base.lerp(lip,u)
            cap_row.append(cap.vertex(p,(.386,.431,.263),(p.x*.42,p.z*.42)))

        depths = (0., .025, .24, .45, .70, .96, 1.27, 1.61, 1.94, 2.29)
        wall_row = []
        for j, depth in enumerate(depths):
            # Strata swell toward the camera and tuck in toward the roots.
            ledges = (.12*sin(10.5*depth + .53*sin(x*2.1)) + .11*sin(x*2.8+depth*3.4))
            ridges = (.15*sin(x*1.91+depth*.65) + .09*sin(x*4.8-depth*2.1))
            shelf = 0. if j == 0 else .18 + .43*smooth(.02,.86,depth) + ledges + ridges*smooth(.03,.58,depth)
            retreat = .53*smooth(1.05,2.29,depth) + .47*(1.-fade)*smooth(.02,.83,depth)
            z = lip.z - shelf*fade + retreat
            y = lip.y - depth + fade*.09*sin(depth*7.3+x*1.62)*smooth(.04,.42,depth)
            p = game(x, y, z)
            shade = .93 + .14*sin(x*2.1 + depth*3.8) + .09*sin(depth*16.1) + relief.uniform(-.06,.06)
            shade *= .42 + .58*fade
            stone = color((.390,.416,.378) if j<3 else (.334,.365,.354), shade)
            wall_row.append(cliff.vertex(p,stone,(x*.73,depth*.79)))
            weights.append(fade * (0. if j == 0 else .12 if j == 1 else 1.))
            if j == 1 and fade > .10:
                edge_vertices.add(wall_row[-1])
        if i:
            for j in range(len(cap_row)-1):
                cap.face(cap_before[j+1],cap_before[j],cap_row[j],cap_row[j+1])
            for j in range(len(wall_row)-1):
                cliff.face(wall_before[j],wall_row[j],wall_row[j+1],wall_before[j+1])
        cap_before, wall_before = cap_row, wall_row

        if fade < .30:
            continue
        if i % 3 != 1:
            for _ in range(relief.randint(2,5)):
                p = lip+game(relief.uniform(-.075,.075),-.017,relief.uniform(-.14,.095))
                blades(tufts,p.x,p.y,p.z,relief.uniform(.14,.30))
        if i % 4 == 2:
            p = base.lerp(lip,relief.uniform(.65,.92))
            rubble(loose,p+game(0.,-.034,-.035),(relief.uniform(.14,.26),relief.uniform(.13,.28),relief.uniform(.10,.24)))
        if i in (4, 8, 13, 19, 23, 29, 35):
            p = lip+game(.018,-relief.uniform(.37,.84),-relief.uniform(.17,.30))
            rubble(loose,p,(relief.uniform(.38,.62),relief.uniform(.43,.81),relief.uniform(.31,.52)))

    cap.finish('Tierra · Canto del rellano',top.active_material,details)
    face = cliff.finish('Roca · Pared del canto',wall.active_material,details)
    loose.finish('Roca · Salientes y piedras sueltas',wall.active_material,details)
    tufts.finish('Briznas · Matas al borde del rellano',grass.active_material,details)

    edge_weight = face.data.attributes.new('bevel_weight_edge','FLOAT','EDGE')
    for edge in face.data.edges:
        if all(vertex in edge_vertices for vertex in edge.vertices):
            edge_weight.data[edge.index].value = 1.
    bevel = face.modifiers.new('Redondeo del canto','BEVEL')
    bevel.limit_method = 'WEIGHT'
    bevel.width = .075
    bevel.segments = 3
    mask = face.vertex_groups.new(name='Relieve de la pared y del canto')
    for i, weight in enumerate(weights):
        if weight > 0.:
            mask.add([i],weight,'REPLACE')
    clouds = bpy.data.textures.new('Nubes · Capas de la pared frontal',type='CLOUDS')
    clouds.noise_scale = .49
    clouds.noise_depth = 2
    displace = face.modifiers.new('Nubes sobre roca y canto','DISPLACE')
    displace.texture = clouds
    displace.texture_coords = 'GLOBAL'
    displace.vertex_group = mask.name
    displace.strength = .28


def thicken_terrace_grass(route, details):
    floor = PREVIOUS['make_heights'](route.objects['Musgo · Rellano del bosque'])
    grass = route.objects['Briznas · Bosque sobre el desnivel']
    rng = Random(72604)
    tufts = Mesh()
    x_start, x_end = -22.64, -14.58

    # Fill both sides of the footpath, with more cover on the side facing the camera.
    for z_start, z_end, density in ((-3.29, -.90, .79), (.65, 3.17, .55)):
        for column in range(23):
            for row in range(8):
                x = x_start + (x_end-x_start)*(column+rng.uniform(.18,.82))/23
                z = z_start + (z_end-z_start)*(row+rng.uniform(.16,.84))/8
                fade = smooth(x_start,x_start+.86,x) * (1.-smooth(x_end-1.12,x_end,x))
                patch = .74 + .23*sin(x*1.68+z*1.31)**2
                if rng.random() > density*fade*patch:
                    continue

                height = rng.uniform(.14,.27)
                radius = rng.uniform(.105,.225)
                for _ in range(rng.randint(4,7)):
                    angle = rng.uniform(0.,tau)
                    spacing = radius*rng.random()**.5
                    px, pz = x+cos(angle)*spacing, z+sin(angle)*spacing
                    if not (x_start <= px <= x_end and z_start <= pz <= z_end):
                        continue
                    blades(tufts,px,floor(px,pz),pz,height*rng.uniform(.72,1.18),rng)
    return tufts.finish('Briznas · Matas del claro alto',grass.active_material,details)


def woods_between(ground,group,palette):
    wood,leaves,floor,stone,paths=Mesh(),Mesh(),Mesh(),Mesh(),Mesh()
    for x,z,r,h,anchor in ((GAPS[0][0]-.72,5.07,.92,15.6,True),
                           (GAPS[1][1]+.72,4.65,.68,13.9,True),
                           (-38.48,-3.92,.64,12.4,True),(-35.10,4.65,.54,12.7,False),
                           (-32.09,4.49,.53,13.4,False),(-29.82,4.61,.81,15.5,True),
                           (-26.52,5.44,.63,13.5,False)):
        tree(wood,leaves,x,z,r,h,ground,anchor)
    for i in range(21):
        x=-49.5+i*1.07+RNG.uniform(-.49,.72)
        z=RNG.uniform(7.6,13.1)
        tree(wood,leaves,x,z,RNG.uniform(.36,.72),RNG.uniform(8.9,14.8),ground)
    for i in range(4250):
        x=RNG.uniform(-50.0,-23.1)
        z=RNG.uniform(-4.75,5.75)
        if any(PREVIOUS['rip_edge'](a,b,-1,z)-.13 < x < PREVIOUS['rip_edge'](a,b,1,z)+.13 for a,b in GAPS):
            continue
        if abs(z)<.95 and RNG.random()<.56: continue
        if -31.2<x<-23.2 and -1.8<z<3.35 and RNG.random()<.76: continue
        blades(floor,x,ground(x,z),z,RNG.uniform(.065,.255))
    for x,z,r in ((-30.22,1.40,.62),(-29.63,1.26,.43),(-28.95,1.04,.26),(-28.63,3.77,.43),
                  (-35.81,-1.99,.46),(-39.71,2.75,.46),(-24.29,3.54,.40)):
        rubble(stone,(x,ground(x,z)+r*.19,z),(r,r*.81,r*.85))
    for i in range(85):
        t=i/84
        x=-30.38+7.15*t
        z=2.37*(1.-smooth(.10,.79,t))-.16*smooth(.17,.85,t)
        for side in (-1.,1.):
            base=z+side*.31+.056*sin(x*3.2)
            corners=((-.071,-.029),(.078,-.026),(.064,.032),(-.09,.023))
            ids=[paths.vertex(game(x+dx,ground(x+dx,base+dz)+.018,base+dz),
                 color((.208,.201,.166),RNG.uniform(.86,1.20)),(t,dz)) for dx,dz in corners]
            paths.face(*ids[::-1])
    wood.finish('Raíces · Árboles de la grieta y del claro',palette['bark'],group)
    leaves.finish('Follaje · Dosel del tramo largo',palette['grass'],group)
    floor.finish('Briznas · Sotobosque del camino largo',palette['grass'],group)
    stone.finish('Piedras · Nido de la caja y bordes',palette['rock'],group)
    paths.finish('Huellas · Surcos de la caja guardada',palette['soil'],group,False)


def ground_foreground_vegetation(group, names):
    terrain_vertices, terrain_faces = [], []
    for obj in group.objects:
        if not obj.name.startswith(('Suelo · ', 'Musgo · ')):
            continue
        offset = len(terrain_vertices)
        terrain_vertices.extend(obj.matrix_world @ vertex.co for vertex in obj.data.vertices)
        terrain_faces.extend(tuple(offset + index for index in face.vertices) for face in obj.data.polygons)
    terrain = PREVIOUS['BVHTree'].FromPolygons(terrain_vertices, terrain_faces)
    downward = Vector((0., 0., -1.))

    def ground_at(x, y):
        hit, *_ = terrain.ray_cast(Vector((x, y, 3.)), downward, 6.)
        return hit

    for name in names:
        obj = group.objects[name]
        is_leaf_litter = name == FOREGROUND_LEAVES
        mesh = obj.data
        world = obj.matrix_world.copy()
        to_local = world.to_3x3().inverted()
        neighbors = [[] for _ in mesh.vertices]
        for edge in mesh.edges:
            a, b = edge.vertices
            neighbors[a].append(b)
            neighbors[b].append(a)

        unvisited = set(range(len(mesh.vertices)))
        while unvisited:
            plant = [unvisited.pop()]
            for vertex in plant:
                for next_vertex in neighbors[vertex]:
                    if next_vertex in unvisited:
                        unvisited.remove(next_vertex)
                        plant.append(next_vertex)

            points = [world @ mesh.vertices[index].co for index in plant]
            if is_leaf_litter:
                center = sum(points, Vector((0., 0., 0.))) / len(points)
                if not (39. <= center.x <= 54.7 and .75 <= center.y <= 8.4):
                    continue
                # Use the closest point on the whole leaf so it rests on uneven ground.
                gaps = []
                for point in points:
                    hit = ground_at(point.x, point.y)
                    if hit is not None:
                        gaps.append(point.z - hit.z)
                gap = min(gaps, default=0.)
                if gap > .025:
                    adjustment = to_local @ Vector((0., 0., .006 - gap))
                    for index in plant:
                        mesh.vertices[index].co += adjustment
                continue

            bottom = min(point.z for point in points)
            stems = [point for point in points if point.z <= bottom + .006]
            base = sum(stems, Vector((0., 0., 0.))) / len(stems)
            if not (39. <= base.x <= 54.7 and .75 <= base.y <= 8.4):
                continue

            hit = ground_at(base.x, base.y)
            if hit is None:
                # A few blades straddle the cut. Seat them just inside the nearest bank.
                for distance in (.035, .07, .13, .21):
                    hits = [ground_at(base.x + side * distance, base.y) for side in (-1., 1.)]
                    hit = next((point for point in hits if point is not None), None)
                    if hit is not None:
                        break
            if hit is None:
                continue

            horizontal = hit.x - base.x
            sink = min(0., hit.z - .021 - bottom)
            if not horizontal and bottom <= hit.z + .005:
                continue
            adjustment = to_local @ Vector((horizontal, 0., sink))
            for index in plant:
                mesh.vertices[index].co += adjustment
        mesh.update()


def main(target):
    scene=bpy.data.scenes.new('Bosque profundo · grietas, caja y rellano')
    bpy.context.window.scene=scene
    route=bpy.data.collections.new('Senda y repisas del bosque profundo')
    backups=bpy.data.collections.new('Senda profunda_backup')
    scene.collection.children.link(route)
    scene.collection.children.link(backups)
    palette={
        'soil':material('Tierra mezclada con musgo',(.061,.071,.040),(.238,.271,.137),.92,.24,18),
        'rock':material('Roca fría y húmeda',(.034,.049,.050),(.171,.221,.225),.87,.44,9),
        'grass':material('Hierba del rellano',(.071,.098,.045),(.21,.269,.116),.89,.12,24),
        'bark':material('Corteza · raíces y vetas',(.051,.038,.024),(.177,.133,.085),.91,.32,15),
        'mist':material('Niebla del fondo',(.015,.026,.036),(.061,.102,.125),1.,0.,6),
    }
    ground, original=extensions(route,palette)
    PREVIOUS['build_gaps'].__globals__['GAPS']=GAPS
    PREVIOUS['build_gaps'](ground,route,palette)
    fracture_floor(route,palette)
    far_bank(route,palette,ground)
    woods_between(ground,route,palette)
    upper_path(ground,route,palette)
    arrival(route,palette,original,ground)
    bpy.context.view_layer.update()
    ground_foreground_vegetation(route, (*FOREGROUND_GRASS, FOREGROUND_LEAVES))
    for obj in route.objects:
        if obj.name!='Relieve readaptado' and hasattr(obj.data,'set_sharp_from_angle'):
            obj.data.set_sharp_from_angle(angle=radians(53))
        copy=obj.copy()
        copy.data=obj.data.copy()
        copy.name=obj.name+'_backup'
        backups.objects.link(copy)
    backups.hide_render=backups.hide_viewport=True
    apply_path_soil(scene)
    target.mkdir(parents=True,exist_ok=True)
    PREVIOUS['export_group'](route,target/'RepisasDelBosque.fbx')
    details = bpy.data.collections.new('Borde rocoso · Lado de la cámara')
    scene.collection.children.link(details)
    rocky_camera_rim(route, details)
    thicken_terrace_grass(route, details)
    PREVIOUS['export_group'](details,target/'BordeRocosoRellano.fbx')
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            view=area.spaces.active
            view.shading.color_type='VERTEX'
            view.region_3d.view_location=coord(game(-48.,.1,0.))
            view.region_3d.view_rotation=Vector((.29,-1.4,.78)).to_track_quat('Z','Y')
            view.region_3d.view_distance=43.
    bpy.ops.wm.save_as_mainfile(filepath=str(target/'Senda-Profunda.blend'),compress=True)


if __name__=='__main__':
    main(Path(sys.argv[sys.argv.index('--')+1]))
