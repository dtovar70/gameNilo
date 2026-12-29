"""Construye la vía de servicio en metros y conserva sus mecanismos editables."""
import math
import random
from pathlib import Path

import bpy
from mathutils import Vector

repo = Path(__file__).resolve().parents[2]
output = repo / "Assets" / "Resources" / "Capitulo" / "PuestoDeCarga.fbx"
randomizer = random.Random(51943)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

colors = {
    "Roble": (.245, .149, .097), "Tablón oscuro": (.176, .113, .078),
    "Tablón gris": (.234, .224, .182), "Vetas": (.127, .084, .064),
    "Hierro": (.144, .154, .143), "Óxido": (.295, .127, .063),
    "Latón": (.449, .301, .127), "Esmalte": (.456, .408, .258),
    "Piedra": (.202, .224, .207), "Tierra": (.169, .183, .132),
    "Vidrio": (.163, .246, .237), "Hollín": (.080, .098, .093),
    "Tela": (.273, .134, .097), "Pizarra": (.124, .160, .158),
    "Musgo": (.146, .177, .114), "Arboleda": (.102, .142, .132),
    "Pintura gastada": (.260, .135, .108)
}
materials = {}
for label, color in colors.items():
    material = bpy.data.materials.new(label)
    material.diffuse_color = (*color, 1)
    material.use_nodes = True
    bsdf = material.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Roughness"].default_value = .76
    materials[label] = material


def coord(point):
    x, y, z = point
    return Vector((-x, -z, y))


def group(name, location=(0, 0, 0)):
    obj = bpy.data.objects.new(name, None)
    scene.collection.objects.link(obj)
    obj.location = coord(location)
    return obj


def finish(obj, name, parent, mat, bevel):
    obj.name = name
    obj.data.materials.append(materials[mat])
    if bevel > 0:
        edge = obj.modifiers.new("Cantos gastados", "BEVEL")
        edge.width = bevel
        edge.segments = 2
        normal = obj.modifiers.new("Normales ponderadas", "WEIGHTED_NORMAL")
        normal.keep_sharp = True
    obj.parent = parent
    return obj


def box(parent, name, center, size, mat, bevel=.016, tilt=0):
    bpy.ops.mesh.primitive_cube_add(location=coord(center))
    obj = bpy.context.object
    for vertex in obj.data.vertices:
        vertex.co.x *= size[0] * .5
        vertex.co.y *= size[2] * .5
        vertex.co.z *= size[1] * .5
    obj.rotation_euler.y = math.radians(tilt)
    return finish(obj, name, parent, mat, bevel)


def tube(parent, name, start, end, radius, mat, end_radius=None, sides=12):
    a, b = coord(start), coord(end)
    axis = b - a
    bpy.ops.mesh.primitive_cone_add(vertices=sides, radius1=radius,
                                  radius2=radius if end_radius is None else end_radius,
                                  depth=axis.length, location=(a+b)/2)
    obj = bpy.context.object
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = axis.to_track_quat("Z", "Y")
    return finish(obj, name, parent, mat, .008)


def deck_piece(parent, x, y, z, width=2.14):
    box(parent, "Tablón entablonado", (x, y, z), (.31 + randomizer.uniform(-.025,.025), .12, width),
        randomizer.choice(("Roble", "Tablón oscuro", "Tablón gris")), .017, randomizer.uniform(-1.1,1.1))
    for side in (-1, 1):
        for inset in (.13,.20):
            tube(parent, "Remache incrustado", (x-.05,y+.06,z+side*(width/2-inset)),
                 (x-.05,y+.075,z+side*(width/2-inset)), .019,"Hierro",sides=6)


ground = group("Terraplen")
# La última sección se solapa con el sendero a su altura original.
for low, high, center, width in ((1.25,7.83,0,4.85),(12.51,39.8,0,4.85)):
    box(ground, "Piso transitable", ((low+high)/2,-.19,center), (high-low,.38,width), "Tierra", .022)


def landform(parent, low, high, phase):
    """Conecta el piso con estratos irregulares y deja abierta la ranura del puente."""
    columns = math.ceil((high-low)/.95)+1
    rows = [(-6.4,-9.8),(-5.85,-5.9),(-5.4,-3.45),(-4.8,-2.01),(-4.23,-.81),(-3.25,-.34),
            (-2.20,-.045),(0,-.052),(2.23,-.050),(4.1,-.30),(6.5,-.52),(8.5,-.30),(12.5,-.72)]
    vertices=[]
    for index in range(columns):
        x=low+(high-low)*index/(columns-1)
        for row,(depth,elevation) in enumerate(rows):
            amplitude = .035 if 6 <= row <= 8 else .27+.25*min(1,abs(elevation)/4)
            z=depth+amplitude*math.sin(x*.69+row*1.14+phase)
            y=elevation+amplitude*(.66*math.sin(x*1.09+row)+.28*math.sin(x*.34-row*2.41))
            vertices.append(coord((x,y,z)))
    faces=[]
    for x in range(columns-1):
        for row in range(len(rows)-1):
            a=x*len(rows)+row
            b=a+len(rows)
            if (x+row)%2:
                faces.extend(((a,b,b+1),(a,b+1,a+1)))
            else:
                faces.extend(((a,b,a+1),(b,b+1,a+1)))
    # Cierra la pared al borde en ambos tramos para que se lea la profundidad desde el paso.
    for x_index in (0,columns-1):
        offset=x_index*len(rows)
        for row in range(6,len(rows)-1):
            a,b=offset+row,offset+row+1
            base=len(vertices)
            for reference in (a,b):
                point=vertices[reference].copy()
                point.z=-9.9+math.sin(row*1.4)*.36
                vertices.append(point)
            faces.append((a,b,base+1,base) if x_index==0 else (a,base,base+1,b))
    mesh=bpy.data.meshes.new("Estratos de la orilla")
    mesh.from_pydata(vertices,[],faces)
    mesh.update()
    obj=bpy.data.objects.new("Corte estratificado del terraplén",mesh)
    scene.collection.objects.link(obj)
    obj.parent=parent
    names=("Pizarra","Piedra","Tierra","Musgo")
    for name in names:
        mesh.materials.append(materials[name])
    for poly in mesh.polygons:
        if len(poly.vertices)>3:
            poly.material_index=0
            continue
        row = (poly.index//2)%(len(rows)-1)
        poly.material_index=randomizer.choices((0,1,2,3),((5,5,0,1) if row<5 else (1,2,8,3)))[0]
        poly.use_smooth=row>5


landform(ground,-.8,7.78,0)
landform(ground,12.51,46.2,1.5)

woods = group("BosqueDeFondo")
for index in range(19):
    x = -.6+index*2.54+randomizer.uniform(-1.0,.8)
    z = randomizer.choice((7.4,10.45,13.1,16.9,20.3))+randomizer.uniform(-1.1,1.92)
    height = randomizer.uniform(6.9,13.2)
    radius = randomizer.uniform(.22,.56)
    bend = randomizer.uniform(-.85,.80)
    tube(woods,"Tronco bajo",(x,-.63,z),(x+bend*.48,height*.55,z+.25),
         radius,"Arboleda",radius*.60,10)
    tube(woods,"Copa perdida entre la niebla",(x+bend*.48,height*.55-.07,z+.25),
         (x+bend,height,z+.43),radius*.61,"Arboleda",radius*.13,9)
    side=(-1)**index
    tube(woods,"Rama seca",(x+bend*.33,height*.42,z+.22),(x+side*1.53,height*.60,z-.30),
         radius*.33,"Arboleda",radius*.045,8)
    tube(woods,"Horquilla",(x+side*.92,height*.52,z-.14),(x+side*1.51,height*.78,z-.25),
         radius*.14,"Arboleda",.017,7)

frame = group("Bastidor")
for x in (7.72,12.42):
    for z in (.14,2.21):
        tube(frame,"Pie de caballete",(x,-5.6,z+.22),(x,.62,z),.21,"Roble",.145,9)
    tube(frame,"Travesaño del caballete",(x,-1.25,.03),(x,-1.25,2.43),.14,"Tablón oscuro")
tube(frame,"Tirante hasta la ribera",(7.69,-2.8,2.1),(12.39,-.4,2.1),.11,"Tablón gris")
for i in range(16):
    deck_piece(frame, 7.54 + i * .34, -.071, -1.50, 1.56)
for x in (7.9,9.9,12.28):
    box(frame,"Poste del pasadizo",(x,.50,-.74),(.16,1.02,.19),"Roble")
    box(frame,"Poste del pasadizo",(x,.50,-2.24),(.16,1.02,.19),"Roble")
box(frame,"Viga baja del pasadizo",(8.09,1.16,-1.50),(.58,.23,1.69),"Tablón oscuro",.035)
box(frame,"Baranda del tablero",(10.08,.34,2.37),(4.79,.60,.12),"Tablón gris",.038)
for i in range(16):
    x=8.45+i*.277
    top=randomizer.uniform(.92,1.34)
    box(frame,"Listón junto al pasadizo",(x,top*.50,-.55),(.245,top,.095),
        randomizer.choice(("Roble","Tablón oscuro","Tablón gris")),.013,randomizer.uniform(-6,6))
box(frame,"Fleje de guardas",(10.48,.47,-.62),(4.64,.13,.10),"Hierro",.017,-1)

hinge = group("TableroBasculante", (12.51, 0, 1.03))
for i in range(14):
    deck_piece(hinge, -.20 - i*.332, -.071, .09)
for z in (-.58,.66):
    box(hinge,"Larguero",(-2.38,-.21,z),(4.74,.23,.17),"Roble",.025)
tube(hinge,"Eje de la plataforma",(0,-.12,-1.13),(0,-.12,1.17),.12,"Hierro")

bell = group("Campana", (6.76, 0, -.82))
box(bell,"Pie de la campana",(0,.72,0),(.19,1.64,.20),"Roble",.025,4)
tube(bell,"Soporte curvado",(0,1.43,0),(.30,1.44,0),.064,"Hierro")
tube(bell,"Campana de latón",(.30,1.10,0),(.30,1.42,0),.185,"Latón",.083,20)
tube(bell,"Badajo",(.30,1.04,0),(.30,1.27,0),.030,"Hierro",sides=8)

lever = group("MandoPuente",(13.36,0,-1.21))
box(lever,"Base remachada",(0,.28,0),(.36,.56,.32),"Hierro",.04)
panel = group("PalancaPuente", (0,.53,0))
panel.parent = lever
tube(panel,"Vástago",(0,0,0),(-.18,.38,0),.035,"Hierro")
tube(panel,"Empuñadura",(-.18,.38,-.08),(-.18,.38,.08),.066,"Óxido")
box(lever,"Chapa con flecha",(0,.44,-.17),(.28,.16,.016),"Esmalte",.01)

rail = group("Rieles")
for lane in (.61,1.23):
    tube(rail,"Carril principal",(18.43,.045,lane),(30.7,.045,lane),.034,"Hierro",sides=8)
    tube(rail,"Desvío muerto",(22.2,.055,lane),(26.73,.055,lane+.86),.031,"Óxido",sides=8)
for i in range(25):
    x = 18.6+i*.49
    box(rail,"Traviesa enterrada",(x,-.012,.91),(.19,.15,1.10),"Tablón gris",.016,randomizer.uniform(-4,4))

cart = group("Vagoneta",(20.72,0,.91))
for x in (-.46,.46):
    tube(cart,"Eje",(x,.19,-.42),(x,.19,.42),.058,"Hierro")
    for z in (-.41,.41):
        tube(cart,"Rueda",(x,.17,z-.055),(x,.17,z+.055),.153,"Hierro",sides=18)
box(cart,"Fondo de la caja",(0,.36,0),(1.24,.14,.83),"Tablón gris",.035)
for z in (-.40,.40):
    for row in range(3):
        box(cart,"Costado áspero",(0,.43+row*.13,z),(1.27,.119,.10),"Roble",.016,(-1)**row)
    for x in (-.45,.44):
        box(cart,"Abrazadera",(x,.57,z*1.15),(.085,.41,.033),"Óxido",.013)
for x in (-.59,.59):
    box(cart,"Testero",(x,.56,0),(.09,.38,.80),"Tablón oscuro",.027)
tube(cart,"Brazo del freno",(-.41,.54,-.44),(-.69,.86,-.44),.032,"Hierro")

post = group("Desvio",(22.78,0,-.39))
box(post,"Pedestal",(0,.28,0),(.30,.56,.23),"Hierro")
tube(post,"Manija",(.02,.45,0),(.24,.77,0),.034,"Óxido")
box(post,"Chapa del desvío",(0,.38,-.128),(.22,.20,.021),"Esmalte",.012)

gate_fixed = group("EntradaServicio",(30.06,0,0))
for z in (-2.1,2.1):
    box(gate_fixed,"Pilar de granito",(0,1.47,z),(.74,3.0,.65),"Piedra",.066,randomizer.uniform(-2,2))
    box(gate_fixed,"Remate del pilar",(0,3.03,z),(.90,.25,.80),"Piedra",.045)
tube(gate_fixed,"Dintel descentrado",(0,3.11,-2.5),(0,3.23,2.5),.11,"Hierro",sides=9)
for z in (-2.28,2.28):
    tube(gate_fixed,"Cerco",(0,1.05,z),(0,2.46,z),.075,"Hierro")
gate = group("Rastrillo",(30.06,0,0))
for i in range(19):
    z = -1.96+i*.219
    tube(gate,"Barrote",(0,.09,z),(0,2.87+(i%3)*.04,z),.036,"Hierro",sides=8)
    tube(gate,"Punta", (0,2.82,z),(0,3.02+(i%3)*.04,z),.07,"Óxido",.008,5)
for y in (.17,1.19,2.57):
    box(gate,"Faja del rastrillo",(0,y,0),(.085,.10,4.13),"Óxido")
crank = group("Manivela",(28.76,0,-1.20))
box(crank,"Cárter de manivela",(0,.45,0),(.33,.90,.38),"Hierro",.036)
for index in range(8):
    angle = index*math.tau/8
    tube(crank,"Radios de manivela",(0,.83,-.21),(.27*math.cos(angle),.83+.27*math.sin(angle),-.21),.025,"Óxido")
    following = angle+math.tau/8
    tube(crank,"Aro de manivela",(.27*math.cos(angle),.83+.27*math.sin(angle),-.21),
         (.27*math.cos(following),.83+.27*math.sin(following),-.21),.035,"Hierro")

booth = group("PuestoRadio",(16.37,0,1.92))
ticket = group("Taquilla",(34.10,0,2.30))
for cabin in (booth,ticket):
    for index in range(9):
        x=-.79+index*.197
        box(cabin,"Tablas traseras",(x,1.06,.62),(.187,2.15,.115),randomizer.choice(("Roble","Tablón gris","Tablón oscuro")),.019)
        box(cabin,"Faldón bajo la ventana",(x,.44,-.56),(.186,.89,.14),"Tablón oscuro",.019)
    for x in (-.84,.84):
        box(cabin,"Jamba inclinada",(x,1.04,-.56),(.15,2.13,.18),"Roble",.024,2)
        box(cabin,"Paño lateral",(x,1.10,0),(.12,2.15,1.20),"Tablón gris",.027)
    for index in range(8):
        box(cabin,"Chapa de cubierta",(-.89+index*.25,2.19,0),(.32,.115,1.60),"Hierro",.025,randomizer.uniform(-4,4))
    box(cabin,"Mostrador",(0,.94,-.60),(1.78,.11,.32),"Roble",.027)
    box(cabin,"Cristal de la cabina",(.48,1.45,-.51),(.46,.94,.025),"Vidrio",.005,3)
box(booth,"Radio de pared",(0,1.16,-.59),(.43,.27,.24),"Hollín",.027)
for i in range(7):
    box(booth,"Rejilla del altavoz",(-.15+i*.025,1.17,-.715),(.010,.10,.01),"Hierro",.001)
tube(booth,"Antena",(.15,1.26,-.63),(.27,1.65,-.63),.015,"Hierro",sides=8)
for x in (32.0,36.9,39.1):
    box(ground,"Macetero descascarado",(x,.25,2.15),(1.08,.60,.63),"Piedra",.045)

park = group("GaleriaAbandonada")
for x,z in ((33.7,7.6),(42.3,5.8)):
    for side in (-1,1):
        tube(park,"Columna del pabellón",(x+side*1.51,-.26,z-1.2),(x+side*1.48,2.56,z-1.2),
             .11,"Hierro",.097,12)
        box(park,"Persiana cerrada",(x+side*.70,1.02,z-.96),(1.32,2.1,.16),"Tablón oscuro",.024)
    for index in range(12):
        band=index*.30-1.65
        box(park,"Rayas gastadas de la marquesina",(x+band,2.50,z-1.20),(.29,.10,1.35),
            "Pintura gastada" if index%2==0 else "Tablón gris",.015,randomizer.uniform(-3,3))
    tube(park,"Cumbrera",(x-1.85,2.81,z-.5),(x+1.79,2.86,z-.5),.091,"Hierro")
    tube(park,"Travesaño",(x-1.84,2.39,z-1.86),(x+1.84,2.39,z-1.86),.066,"Hierro")
for i in range(18):
    z=-2.37+i*.28
    box(park,"Guarda cerrada del paseo",(37.52,.59,z),(.10,1.20+(i%4)*.06,.22),
        "Tablón oscuro" if i%2 else "Tablón gris",.019,randomizer.uniform(-5,5))
for y in (.24,.97):
    box(park,"Viga del cierre del paseo",(37.58,y,0),(.21,.11,5.10),"Roble")

scene.world = bpy.data.worlds.new("Luz azul de revisión")
scene.world.color = (.11,.14,.20)
bpy.ops.object.select_all(action="DESELECT")
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(Path(__file__).with_suffix(".blend")))
# Aplica todos los modificadores a la vez. El archivo editable ya se guardó.
bpy.ops.object.select_all(action="DESELECT")
meshes_to_bake = [obj for obj in scene.objects if obj.type == "MESH"]
for obj in meshes_to_bake:
    obj.select_set(True)
bpy.context.view_layer.objects.active = meshes_to_bake[0]
bpy.ops.object.convert(target="MESH")
# Une el resultado por mecanismo para reducir los renderers y mantener los pivotes.
for parent in [item for item in scene.objects if item.type == "EMPTY"]:
    meshes = [child for child in parent.children if child.type == "MESH"]
    if not meshes:
        continue
    bpy.ops.object.select_all(action="DESELECT")
    for obj in meshes:
        obj.select_set(True)
    bpy.context.view_layer.objects.active=meshes[0]
    bpy.ops.object.join()
    bpy.context.object.name=parent.name+"_Malla"
assert not any(obj.modifiers for obj in scene.objects if obj.type=="MESH")
output.parent.mkdir(parents=True,exist_ok=True)
bpy.ops.export_scene.fbx(filepath=str(output), object_types={"EMPTY","MESH"}, use_mesh_modifiers=True,
                         axis_forward="-Z",axis_up="Y",apply_scale_options="FBX_SCALE_UNITS",
                         mesh_smooth_type="FACE",use_triangles=True,bake_anim=False)
print("PUESTO EXPORTADO",len(scene.objects),flush=True)
