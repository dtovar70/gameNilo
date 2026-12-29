"""Crea únicamente el paso de las raíces en un archivo de Blender propio.

Coordenadas en metros en el espacio local de Unity, con el origen del módulo
situado en el sendero que lleva al barranco. La piedra y la red conservan
pivotes independientes. El archivo fuente guarda los respaldos; el FBX
contiene exclusivamente la colección visible con la geometría aplicada.
"""
from math import cos, pi, sin, tau
from pathlib import Path
from random import Random

import bpy
from mathutils import Vector

repo = Path(__file__).resolve().parents[2]
rng = Random(58264)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
main = bpy.data.collections.new("Fase_1_Paso_de_raices")
scene.collection.children.link(main)
backup = bpy.data.collections.new("Fase_1_backup")
scene.collection.children.link(backup)
base_tone = (.24, .22, .16)
bark = (.24, .15, .10)
moss = (.20, .28, .12)
rock = (.29, .31, .25)
rope = (.38, .28, .15)
iron = (.25, .14, .08)

material = bpy.data.materials.new("Tierra, corteza y fibras pintadas")
material.diffuse_color = (*base_tone, 1.0)
material.use_nodes = True
nodes = material.node_tree.nodes
links = material.node_tree.links
principled = nodes.get("Principled BSDF")
principled.inputs["Roughness"].default_value = .88
color = nodes.new("ShaderNodeVertexColor")
color.layer_name = "Pintura"
links.new(color.outputs["Color"], principled.inputs["Base Color"])
grain = nodes.new("ShaderNodeTexNoise")
grain.inputs["Scale"].default_value = 38.0
grain.inputs["Detail"].default_value = 2.0
bump = nodes.new("ShaderNodeBump")
bump.inputs["Strength"].default_value = .19
bump.inputs["Distance"].default_value = .04
links.new(grain.outputs["Fac"], bump.inputs["Height"])
links.new(bump.outputs["Normal"], principled.inputs["Normal"])


def coordinate(p):
    return -p[0], -p[2], p[1]


def tint(value, amount):
    return tuple(min(.92, component * amount) for component in value)


def group(name, position=(0, 0, 0)):
    obj = bpy.data.objects.new(name, None)
    main.objects.link(obj)
    obj.location = coordinate(position)
    return obj


class Piece:
    def __init__(self):
        self.points = []
        self.polygons = []
        self.colors = []
        self.smooth = []

    def point(self, p, color):
        index = len(self.points)
        self.points.append(coordinate(p))
        self.colors.append(color)
        return index

    def face(self, indices, smooth=True):
        self.polygons.append(indices)
        self.smooth.append(smooth)

    def mesh(self, parent, name, bevel=0):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.points, [], self.polygons)
        mesh.update()
        paint = mesh.color_attributes.new(name="Pintura", type="FLOAT_COLOR", domain="POINT")
        for i, color in enumerate(self.colors):
            paint.data[i].color_srgb = (*color, 1.0)
        mesh.color_attributes.active_color = paint
        mesh.materials.append(material)
        for poly, smooth in zip(mesh.polygons, self.smooth):
            poly.use_smooth = smooth
        obj = bpy.data.objects.new(name, mesh)
        main.objects.link(obj)
        obj.parent = parent
        if bevel:
            modifier = obj.modifiers.new("Cantos gastados", "BEVEL")
            modifier.width = bevel
            modifier.segments = 2
            normal = obj.modifiers.new("Normales de la madera", "WEIGHTED_NORMAL")
            normal.keep_sharp = True
        return obj

    def rod(self, samples, color, sides=9, relief=.12):
        points = [Vector(p) for p, _ in samples]
        rings = []
        phase = rng.random() * tau
        for j, (center, (_, radius)) in enumerate(zip(points, samples)):
            axis = (points[min(j+1, len(points)-1)] - points[max(0, j-1)]).normalized()
            a = axis.cross(Vector((0, 1, 0))) if abs(axis.y) < .92 else axis.cross(Vector((0, 0, 1)))
            a.normalize()
            b = axis.cross(a)
            row = []
            for i in range(sides):
                angle = tau * i / sides
                rib = 1 + relief * (.64*sin(3*angle + phase+j*.25) + .37*cos(5*angle-j*.48))
                shade = .83 + .23*sin(angle + phase)**2 + .17*rng.random()
                row.append(self.point(center+radius*rib*(cos(angle)*a+sin(angle)*b), tint(color,shade)))
            if rings:
                for i in range(sides):
                    k = (i+1) % sides
                    self.face((rings[-1][i], row[i], row[k], rings[-1][k]))
            rings.append(row)
        self.face(tuple(rings[0]), False)
        self.face(tuple(reversed(rings[-1])), False)

    def plank(self, center, size, color):
        x, y, z = center
        a, b, c = (value*.5 for value in size)
        corners = [self.point((x+sx*a, y+sy*b, z+sz*c), tint(color,rng.uniform(.83,1.16)))
                   for sx,sy,sz in ((-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),
                                    (-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1))]
        for side in ((3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)):
            self.face(tuple(corners[i] for i in side), False)

    def leaf(self, center, width, height, angle, color):
        p = Vector(center)
        lean = Vector((sin(angle), 0, cos(angle)))
        across = Vector((lean.z, 0, -lean.x))
        tip = p + lean*height*.72 + Vector((0,height*.86,0))
        mid = p.lerp(tip,.48)
        i,j,k,l,m = (self.point(q,tint(color,rng.uniform(.78,1.20))) for q in
                     (p,mid-across*width,tip,mid+across*width,mid+Vector((0,height*.07,0))))
        self.face((i,j,m)); self.face((j,k,m)); self.face((k,l,m)); self.face((l,i,m))


for name, side in (("Raiz_Frente",-1),("Raiz_Fondo",1)):
    trunk = group(name)
    piece = Piece()
    if side < 0:
        piece.rod([((4.88,.18,-1.56),.59),((4.50,.59,-1.86),.53),
                   ((3.81,.64,-2.20),.47),((3.16,.54,-2.51),.39),
                   ((2.55,.42,-2.80),.31),((2.18,.40,-3.01),.22)], bark,16,.24)
    else:
        piece.rod([((4.88,.18,1.56),.59),((5.0,.93,1.69),.61),
                   ((5.17,1.72,1.76),.55),((5.13,2.94,1.84),.45),
                   ((5.48,4.38,2.09),.34),((5.61,5.84,2.11),.23),
                   ((5.68,7.21,2.32),.14)], bark,16,.22)
    piece.rod([((5.07,1.12,side*1.63),.55),((4.59,.68,side*1.47),.47),
               ((4.13,.29,side*1.36),.41),((3.35,.21,side*1.47),.31),
               ((2.51,.10,side*1.80),.21),((1.79,.045,side*2.10),.10),
               ((1.27,.025,side*2.33),.022)], bark, 15, .26)
    piece.rod([((4.77,.55,side*1.69),.35),((4.30,.31,side*1.96),.28),
               ((3.97,.17,side*2.43),.19),((3.46,.15,side*2.94),.085),
               ((2.97,.055,side*3.24),.018)], tint(bark,1.13),12,.28)
    if side < 0:
        piece.rod([((4.54,.51,-1.93),.23),((4.41,.72,-1.66),.14),
                   ((4.26,.88,-1.39),.085),((4.29,1.16,-1.27),.022)], bark,11,.21)
    else:
        piece.rod([((5.18,2.95,1.83),.26),((4.66,3.07,1.45),.20),
                   ((4.32,3.02,.88),.14),((4.14,2.81,.34),.065),
                   ((4.01,2.74,.10),.025)], bark,11,.21)
    for i in range(23):
        x = rng.uniform(1.7,5.15)
        z = side*rng.uniform(1.39,2.48)
        y = .09 + .095*max(0,x-2.1)
        piece.leaf((x,y,z),rng.uniform(.05,.16),rng.uniform(.07,.21),rng.random()*tau,moss)
    piece.mesh(trunk,name+"_Malla")

ramp = group("Pendiente")
piece = Piece()
sections = ((.04,.34),(.43,.46),(.78,.47),(1.14,.38),(1.54,.31),(2.04,.245),
            (2.50,.178),(3.02,.116),(3.53,.067),(3.93,.043),(4.25,.043))
rows = []
for j,(x,y) in enumerate(sections):
    row = []
    for i,(z,drop) in enumerate(((-.67,-.30),(-.28,-.10),(.02,0),(.39,0),(.77,0),(1.03,-.085),(1.45,-.31))):
        edge = i in (0,1,5,6)
        shade = rng.uniform(.87,1.15)
        color = tint(base_tone if not edge else moss,shade)
        row.append(piece.point((x,y+drop+(rng.uniform(-.06,.04) if edge else 0),
                                 z+rng.uniform(-.045,.045)),color))
    rows.append(row)
for a,b in zip(rows,rows[1:]):
    for i in range(len(a)-1):
        piece.face((a[i], b[i], b[i+1]))
        piece.face((a[i], b[i+1], a[i+1]))
piece.mesh(ramp,"Pendiente_Malla")

anchors = group("Anclajes")
piece = Piece()
piece.rod([((4.31,2.48,-1.27),.093),((4.34,2.56,-.73),.080),
           ((4.34,2.52,.08),.071),((4.34,2.58,.78),.079),((4.35,2.52,1.32),.09)],
          bark,11,.15)
for side in (-1,1):
    z=side*1.01
    piece.rod([((4.34,.13,z),.058),((4.31,.86,z),.055),
               ((4.34,1.78,z),.057),((4.34,2.48,z),.047)], tint(bark,1.14))
    piece.rod([((4.39,.94,side*.99),.065),((4.69,.79,side*1.47),.060),
               ((4.86,.62,side*1.71),.044)], iron,7,.20)
    for n in range(6):
        y=1.85+n*.043
        piece.rod([((4.38,y,z-.092),.019),((4.44,y+.013,z),.018),
                   ((4.38,y+.020,z+.097),.017)], rope,6)
piece.mesh(anchors,"Anclajes_Malla")

net = group("Trampa_Red", (4.34,.10,.045))
piece = Piece()
for k in range(7):
    z0=-.91+k*.285
    samples=[((.074*sin(i*pi/8)*sin((k+1)*.66),.055+i*.272,
               z0+.033*sin(i*.83+k)),.015 if k%2 else .018) for i in range(9)]
    piece.rod(samples,tint(rope,rng.uniform(.80,1.20)),6,.14)
for k in range(8):
    y=.12+k*.276
    samples=[((.064*sin(i*pi/7)+.032*sin(k*.62),y-.086*sin(i*pi/7),
               -.93+i*.267),.017 if k in (0,7) else .014) for i in range(8)]
    piece.rod(samples,tint(rope,rng.uniform(.76,1.14)),6,.15)
for k in range(6):
    for j in range(3):
        z=-.87+k*.293
        y=.29+j*.61
        piece.rod([((.05,y-.035,z-.03),.016),((.084,y,z),.025),
                   ((.05,y+.034,z+.028),.015)], tint(rope,.88),6)
piece.rod([((.03,.048,-.96),.040),((.043,.037,.02),.039),((.036,.064,.95),.039)],
          tint(bark,1.32),8,.12)
piece.mesh(net,"Trampa_Red_Malla")

step = group("Tablilla_Sensor", (3.99,.065,.42))
piece = Piece()
for j in range(4):
    piece.plank((0,.024,-.29+j*.19),(.27,.06,.166),tint(bark,rng.uniform(1.05,1.42)))
piece.rod([((-.11,.045,-.35),.025),((-.11,.040,.38),.025)],iron,8)
piece.mesh(step,"Tablilla_Sensor_Malla",.01)

counterweight = group("Contrapeso_Animado",(4.50,1.88,1.10))
piece = Piece()
piece.plank((0,0,0),(.22,.33,.20),rock)
piece.plank((0,-.10,0),(.25,.069,.22),iron)
piece.rod([((0,.15,0),.023),((.01,.44,.011),.023),((-.018,.74,.009),.022)],rope,7)
piece.mesh(counterweight,"Contrapeso_Animado_Malla",.018)

stone = group("Piedra_Empujable",(.98,.751,.425))
piece = Piece()
stone_tone = (.44,.46,.38)
rings = []
for lat in range(1,11):
    theta = pi*lat/11
    row = []
    for col in range(20):
        a = tau*col/20
        factor = 1 + .087*sin(3*a+theta*3.2) + .045*cos(a*7-theta*4)
        y = .314*cos(theta)*factor
        x = .314*sin(theta)*cos(a)*factor
        z = .305*sin(theta)*sin(a)*factor
        pigment = tint(stone_tone, .87+.17*sin(theta*5+a*4)**2+rng.uniform(0,.14))
        if cos(3*a+theta*1.8) < -.68:
            pigment = tint(moss,1.18)
        row.append(piece.point((x,y,z),pigment))
    rings.append(row)
for previous,row in zip(rings,rings[1:]):
    for i in range(20):
        k=(i+1)%20
        piece.face((previous[i],previous[k],row[k],row[i]))
top = piece.point((.012,.319,-.007),tint(stone_tone,1.08))
bottom = piece.point((-.011,-.316,.012),tint(stone_tone,.72))
for col in range(20):
    other=(col+1)%20
    piece.face((top,rings[0][other],rings[0][col]))
    piece.face((bottom,rings[-1][col],rings[-1][other]))
piece.mesh(stone,"Piedra_Empujable_Malla")

foliage = group("Maleza_del_paso")
piece = Piece()
for i in range(211):
    x = rng.uniform(.1,5.63)
    side = -1 if i%2 else 1
    z = side*rng.uniform(1.01,2.9)
    y = .018 if abs(z)>1.06 else max(.02,.43-.121*x)
    h = rng.uniform(.09,.43) * (1.18 if x>3.65 else .91)
    piece.leaf((x,y,z),rng.uniform(.016,.058),h,rng.random()*tau,tint(moss,rng.uniform(.70,1.29)))
for side in (-1,1):
    for j in range(5):
        anchor = (3.72+j*.29,.04,side*(1.02+j*.076))
        for i in range(5):
            piece.leaf(anchor,.093,.31+i*.045,i*1.25,tint(moss,1.11))
for i in range(55):
    x=rng.uniform(.3,5.88)
    z=rng.uniform(-1.35,1.62)
    if 0 < z < .84 and x<4.22:
        continue
    piece.leaf((x,.03,z),rng.uniform(.025,.064),rng.uniform(.036,.105),
               rng.random()*tau, tint(bark,rng.uniform(1.01,1.92)))
piece.mesh(foliage,"Maleza_del_paso_Malla")

# Copias desactivadas y excluidas del FBX.
copies={}
for obj in list(main.objects):
    clone=obj.copy()
    if obj.type=="MESH":
        clone.data=obj.data.copy()
        clone.data.name=obj.data.name+"_backup"
    clone.name=obj.name+"_backup"
    backup.objects.link(clone)
    copies[obj]=clone
for obj,clone in copies.items():
    if obj.parent in copies:
        clone.parent=copies[obj.parent]
backup.hide_render=True
backup.hide_viewport=True

world=bpy.data.worlds.new("Penumbra azul")
world.color=(.08,.11,.15)
scene.world=world
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=="VIEW_3D":
            region=area.spaces.active.region_3d
            region.view_location=Vector(coordinate((3.28,1.16,.39)))
            region.view_rotation=Vector(coordinate((-.21,-.17,1))).to_track_quat("-Z","Y")
            region.view_distance=9.4
            area.spaces.active.shading.color_type="VERTEX"

bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(Path(__file__).with_suffix(".blend")))
bpy.ops.object.select_all(action="DESELECT")
meshes=[obj for obj in main.objects if obj.type=="MESH"]
for obj in meshes:
    obj.select_set(True)
bpy.context.view_layer.objects.active=meshes[0]
bpy.ops.object.convert(target="MESH")
for obj in main.objects:
    obj.select_set(True)
assert all(not obj.modifiers for obj in main.objects if obj.type=="MESH")
output=repo/"Assets"/"Resources"/"Claro"/"PasoDeRaices.fbx"
output.parent.mkdir(parents=True,exist_ok=True)
bpy.ops.export_scene.fbx(filepath=str(output),use_selection=True,object_types={"EMPTY","MESH"},
                         axis_forward="-Z",axis_up="Y",apply_scale_options="FBX_SCALE_UNITS",
                         use_mesh_modifiers=True,use_triangles=True,colors_type="LINEAR",bake_anim=False)
print(f"CLARO FASE 1 {len(main.objects)} objetos visibles; {len(copies)} respaldos; {output}",flush=True)
