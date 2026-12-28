"""Crea el rig FK del leñador en una copia con la geometría facial resuelta."""
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

SOURCE = "Lenador-Trellis-Rostro-Final.blend"
OUTPUT = "Lenador-Trellis-Rig.blend"
BODY = "Leñador · malla depurada"
RIG = "Leñador · esqueleto"
AXE = "Hacha · colocada para revisar el agarre"
FACE = "02 · Rostro, párpados y pelo"
WEAR = "03 · Costuras y prótesis"
BONE_SPECS = (
    ("root", None, (0.,.055,-.500), (0.,.055,-.420), "Centro"),
    ("hips", "root", (.009,.061,-.112), (.009,.061,.018), "Centro"),
    ("spine", "hips", (.009,.061,.018), (.008,.059,.164), "Centro"),
    ("chest", "spine", (.008,.059,.164), (.004,.038,.286), "Centro"),
    ("neck", "chest", (.004,.038,.286), (.004,-.092,.323), "Centro"),
    ("head", "neck", (.004,-.092,.323), (.008,-.111,.484), "Centro"),
    ("shoulder.L", "chest", (.045,.043,.310), (.174,.054,.343), "Brazos"),
    ("upper_arm.L", "shoulder.L", (.174,.054,.343), (.273,.056,.132), "Brazos"),
    ("forearm.L", "upper_arm.L", (.273,.056,.132), (.346,.016,-.023), "Brazos"),
    ("hand.L", "forearm.L", (.346,.016,-.023), (.369,-.016,-.161), "Brazos"),
    ("shoulder.R", "chest", (-.047,.041,.312), (-.173,.048,.349), "Brazos"),
    ("upper_arm.R", "shoulder.R", (-.173,.048,.349), (-.298,.045,.134), "Brazos"),
    ("forearm.R", "upper_arm.R", (-.298,.045,.134), (-.348,-.026,-.020), "Brazos"),
    ("hand.R", "forearm.R", (-.348,-.026,-.020), (-.347,-.077,-.160), "Brazos"),
    ("thigh.L", "hips", (.103,.050,-.109), (.145,.024,-.263), "Piernas"),
    ("shin.L", "thigh.L", (.145,.024,-.263), (.150,.071,-.431), "Piernas"),
    ("foot.L", "shin.L", (.150,.071,-.431), (.161,-.067,-.482), "Piernas"),
    ("thigh.R", "hips", (-.089,.054,-.111), (-.108,.055,-.268), "Piernas"),
    ("shin.R", "thigh.R", (-.108,.055,-.268), (-.110,.109,-.449), "Piernas"),
    ("foot.R", "shin.R", (-.110,.109,-.449), (-.137,.055,-.489), "Piernas"),
)
DEFORM = tuple(spec[0] for spec in BONE_SPECS if spec[0] != "root")
JOINTS = {name: (Vector(head), Vector(tail)) for name, _, head, tail, _ in BONE_SPECS}
UNITS = 1024


def ease(a, b, value):
    t = max(0., min(1., (value-a)/(b-a)))
    return t*t*(3-2*t)


def select_active(active, selected=()):
    for obj in list(bpy.context.selected_objects):
        obj.select_set(False)
    for obj in (active, *selected):
        obj.select_set(True)
    bpy.context.view_layer.objects.active = active


def build_rig(collection, matrix):
    armature = bpy.data.armatures.new(RIG)
    rig = bpy.data.objects.new(RIG, armature)
    collection.objects.link(rig)
    rig.show_in_front = True
    armature.display_type = "OCTAHEDRAL"
    select_active(rig)
    for label in ("Centro", "Brazos", "Piernas"):
        armature.collections.new(label)
    bpy.ops.object.mode_set(mode="EDIT")
    try:
        for name, parent, head, tail, label in BONE_SPECS:
            bone = armature.edit_bones.new(name)
            bone.head = matrix @ Vector(head)
            bone.tail = matrix @ Vector(tail)
            bone.align_roll(Vector((0,-1,0)))
            bone.use_deform = name != "root"
            if parent:
                bone.parent = armature.edit_bones[parent]
                bone.use_connect = (bone.head-bone.parent.tail).length < .00001
    finally:
        bpy.ops.object.mode_set(mode="OBJECT")
    for name, _, _, _, label in BONE_SPECS:
        bone = armature.bones[name]
        armature.collections[label].assign(bone)
        bone.color.palette = {"Centro": "THEME04", "Brazos": "THEME03", "Piernas": "THEME02"}[label]
        rig.pose.bones[name].rotation_mode = "XYZ"
    return rig


def near_joint(point, label, before, after, spread):
    a = JOINTS[before+"."+label][0]
    b = JOINTS[after+"."+label][1]
    joint = JOINTS[after+"."+label][0]
    return ease(-spread,spread,(point-joint).dot((b-a).normalized()))


def body_guide(point):
    x,y,z = point
    width = abs(x)
    side = "L" if x>=0 else "R"
    # La mandíbula y la boca pertenecen íntegramente a la cabeza.
    if z>=.265 and y<-.146 and width<.084:
        return {"head": 1.}
    head = ease(.264,.337,z)*(1-ease(.068,.116,width))
    head *= max(1-ease(-.086,.020,y),ease(.346,.439,z))
    neck = ease(.230,.320,z)*(1-ease(.062,.140,width))*(1-ease(-.025,.064,y))
    chest = ease(.092,.249,z)
    spine = ease(-.049,.079,z)
    trunk = 1.-head
    weights = {
        "head": head,
        "neck": trunk*neck,
        "chest": trunk*(1-neck)*chest,
        "spine": trunk*(1-neck)*(1-chest)*spine,
        "hips": trunk*(1-neck)*(1-chest)*(1-spine),
    }

    # El ancho de la unión varía con la altura para separar la manga y el abrigo.
    high_arm = ease(.144,.295,z)
    detached = ease(.035,-.143,z)
    start = .200-.058*high_arm+.041*detached
    arm = ease(start,start+.032+.057*high_arm,width)
    arm *= (1-ease(.401,.454,z))*ease(-.296,-.269,z)
    separated = ease(.214,.231,width)*ease(-.279,-.263,z)*(1-ease(.080,.135,z))
    arm = max(arm,separated)
    if arm:
        upper_start = JOINTS["upper_arm."+side][0]
        shoulder_axis = (JOINTS["upper_arm."+side][1]-upper_start).normalized()
        upper = ease(-.030,.081,(point-upper_start).dot(shoulder_axis))
        elbow = near_joint(point,side,"upper_arm","forearm",.052 if side=="R" else .039)
        wrist = near_joint(point,side,"forearm","hand",.037)
        weights = {name: weight*(1-arm) for name,weight in weights.items()}
        weights["shoulder."+side] = arm*(1-upper)*(1-elbow)
        weights["upper_arm."+side] = arm*upper*(1-elbow)
        weights["forearm."+side] = arm*elbow*(1-wrist)
        weights["hand."+side] = arm*elbow*wrist

    lower = ease(-.104,-.198,z)*(1-arm)
    lower *= 1-.87*ease(.148,.207,y)*(1-ease(-.161,-.209,z))
    if lower:
        across = ease(-.033,.044,x)
        weights = {name: weight*(1-lower) for name,weight in weights.items()}
        for leg, influence in (("L",across),("R",1-across)):
            if influence <= .001:
                continue
            bend = near_joint(point,leg,"thigh","shin",.062 if leg=="L" else .047)
            ankle = JOINTS["foot."+leg][0]
            # La prótesis sigue rígida hasta el arranque del pie.
            foot = ease(ankle.z+.023,ankle.z-.026,z)
            if leg=="L":
                foot = max(foot,.85*ease(.037,-.045,y)*ease(-.362,-.430,z))
            weights["thigh."+leg] = lower*influence*(1-bend)
            weights["shin."+leg] = lower*influence*bend*(1-foot)
            weights["foot."+leg] = lower*influence*bend*foot
    return weights


def compact(weights):
    ordered = sorted(((value,name) for name,value in weights.items() if value>.0001),reverse=True)[:4]
    assert ordered, "Hay un vértice sin hueso asociado."
    scale = UNITS/sum(weight for weight,_ in ordered)
    values = [(round(weight*scale),name) for weight,name in ordered]
    first, name = values[0]
    values[0] = (first+UNITS-sum(weight for weight,_ in values),name)
    return {name: weight for weight,name in values if weight>0}


def read_weights(obj):
    group_names = {group.index: group.name for group in obj.vertex_groups if group.name in DEFORM}
    return [{group_names[g.group]:g.weight for g in v.groups
             if g.group in group_names and g.weight>.0001} for v in obj.data.vertices]


def write_weights(obj, vertex_weights):
    all_ids = list(range(len(obj.data.vertices)))
    bins = defaultdict(lambda: defaultdict(list))
    for index, weights in enumerate(vertex_weights):
        for name, value in weights.items():
            bins[name][value].append(index)
    for name in DEFORM:
        group = obj.vertex_groups.get(name)
        if group:
            group.remove(all_ids)
        elif name in bins:
            group = obj.vertex_groups.new(name=name)
        for units, vertices in bins.get(name,{}).items():
            group.add(vertices,units/UNITS,"REPLACE")


def weight_body(body, rig):
    world = body.matrix_world.copy()
    original_modifiers = [(modifier,modifier.show_viewport) for modifier in body.modifiers]
    for modifier,_ in original_modifiers:
        modifier.show_viewport = False
    select_active(rig,(body,))
    auto_error = ""
    try:
        bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    except RuntimeError as error:
        auto_error = str(error)
    body.parent = rig
    body.parent_type = "OBJECT"
    bpy.context.view_layer.update()
    body.matrix_world = world
    for modifier in list(body.modifiers):
        if modifier.type=="ARMATURE":
            body.modifiers.remove(modifier)
    for modifier,visible in original_modifiers:
        modifier.show_viewport = visible

    heat = read_weights(body)
    covered = sum(bool(w) for w in heat)
    final = []
    for vertex, automated in zip(body.data.vertices,heat):
        guide = body_guide(vertex.co)
        influence = {name: automated.get(name,0.) for name,amount in guide.items() if amount>.035}
        total = sum(influence.values())
        if total:
            guide = {name: .72*amount+.28*influence.get(name,0.)/total for name,amount in guide.items()}
        final.append(compact(guide))
    write_weights(body,final)
    return covered,auto_error


def apply_rest_geometry(body):
    # La copia de rig incorpora el refinado y el corte. La fuente sigue editable.
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    evaluated = body.evaluated_get(graph)
    baked = bpy.data.meshes.new_from_object(evaluated,preserve_all_data_layers=True,depsgraph=graph)
    baked.name = "Leñador · malla de deformación con boca"
    for modifier in list(body.modifiers):
        body.modifiers.remove(modifier)
    body.data = baked
    assert any(mat and mat.name.startswith("Boca · sombra interior") for mat in baked.materials)
    stored = read_weights(body)
    normalized = []
    for v, weights in zip(baked.vertices,stored):
        guide = body_guide(v.co)
        if guide.get("head")==1.:
            weights = guide
        normalized.append(compact(weights or guide))
    write_weights(body,normalized)
    return normalized


def anchor_procedural_detail(mesh):
    # Conservar el aspecto procedural en las coordenadas previas a la pose.
    name = "Leñador · coordenadas de reposo"
    rest = mesh.attributes.new(name=name,type="FLOAT_VECTOR",domain="POINT")
    rest.data.foreach_set("vector",[value for vertex in mesh.vertices for value in vertex.co])
    base = mesh.materials[0]
    material = base.copy()
    material.name = base.name + " · rig"
    graph = material.node_tree
    targets = [link.to_socket for link in graph.links
               if link.from_node.type=="TEX_COORD" and link.from_socket.name=="Object"]
    assert targets, "No se encontraron las coordenadas del detalle procedural."
    coordinate = graph.nodes.new("ShaderNodeAttribute")
    coordinate.attribute_name = name
    coordinate.label = "Textura anclada a la malla en reposo"
    for socket in targets:
        graph.links.new(coordinate.outputs["Vector"],socket)
    mesh.materials[0] = material


def new_skin_modifier(obj, rig):
    skin = obj.modifiers.new("Deformación · esqueleto del leñador","ARMATURE")
    skin.object = rig
    skin.use_deform_preserve_volume = True
    return skin


def bone_parent(obj, rig, name):
    world = obj.matrix_world.copy()
    obj.parent = rig
    obj.parent_type = "BONE"
    obj.parent_bone = name
    bpy.context.view_layer.update()
    obj.matrix_world = world
    bpy.context.view_layer.update()
    assert max(abs(obj.matrix_world[i][j]-world[i][j]) for i in range(4) for j in range(4))<.0001


def weights_on_surface(position, surface, triangles, body_weights):
    _,_,index,_ = surface.find_nearest(position)
    assert index is not None
    ids,points = triangles[index]
    a,b,c = points
    ab,ac = b-a,c-a
    aa,bb,ab_ac = ab.dot(ab),ac.dot(ac),ab.dot(ac)
    det = aa*bb-ab_ac*ab_ac
    if det<=1e-16:
        return body_weights[ids[0]]
    d = position-a
    v = (bb*ab.dot(d)-ab_ac*ac.dot(d))/det
    w = (aa*ac.dot(d)-ab_ac*ab.dot(d))/det
    coeff = [max(0,1-v-w),max(0,v),max(0,w)]
    combined = defaultdict(float)
    for vertex, strength in zip(ids,coeff):
        for name, weight in body_weights[vertex].items():
            combined[name] += strength*weight
    return compact(combined)


def fit_details(rig, body, body_weights):
    for obj in bpy.data.collections[FACE].objects:
        bone_parent(obj,rig,"head")

    coordinates = [v.co.copy() for v in body.data.vertices]
    body.data.calc_loop_triangles()
    faces = [tuple(face.vertices) for face in body.data.loop_triangles]
    surface = BVHTree.FromPolygons(coordinates,faces,all_triangles=True)
    triangles = [(indices,tuple(coordinates[i] for i in indices)) for indices in faces]
    to_body = body.matrix_world.inverted()
    for obj in list(bpy.data.collections[WEAR].objects):
        if obj.name.startswith("Prótesis"):
            bone_parent(obj,rig,"shin.R")
            continue
        if obj.type=="CURVE":
            select_active(obj)
            bpy.ops.object.convert(target="MESH")
            obj = bpy.context.view_layer.objects.active
        world = obj.matrix_world.copy()
        obj.parent = rig
        bpy.context.view_layer.update()
        obj.matrix_world = world
        transform = to_body @ world
        weights = [weights_on_surface(transform@v.co,surface,triangles,body_weights) for v in obj.data.vertices]
        write_weights(obj,weights)
        new_skin_modifier(obj,rig)


def verify_pose(rig, body, axe, body_weights):
    graph = bpy.context.evaluated_depsgraph_get()
    rest = body.evaluated_get(graph)
    probe = {
        "hand.L": next(v.index for v in body.data.vertices if body_weights[v.index].get("hand.L")==UNITS and v.co.z<-.148),
        "head": next(v.index for v in body.data.vertices if body_weights[v.index].get("head")==UNITS and v.co.z>.433),
        "foot.L": next(v.index for v in body.data.vertices if body_weights[v.index].get("foot.L")==UNITS and v.co.y<-.047),
    }
    coords = {bone: rest.matrix_world@rest.data.vertices[i].co for bone,i in probe.items()}
    face_piece = bpy.context.scene.objects["Dientes superiores · bordes gastados"]
    eye_piece = bpy.context.scene.objects["Ojo izquierdo · iris bajo el párpado"]
    props = {obj.name:obj.matrix_world.copy() for obj in (axe,face_piece,eye_piece)}
    bone_world = {name:rig.matrix_world@rig.pose.bones[name].matrix for name in ("hand.R","head")}
    movements = (
        ("forearm.L",(-.74,.06,.14)), ("upper_arm.R",(-.38,-.13,-.21)),
        ("forearm.R",(-.48,0,.04)), ("hand.R",(.06,.18,.10)),
        ("head",(.11,.27,-.08)), ("thigh.L",(-.22,0,0)), ("shin.L",(.34,0,0)), ("foot.L",(-.16,0,0)),
    )
    try:
        for name,angles in movements:
            rig.pose.bones[name].rotation_euler = angles
        bpy.context.view_layer.update()
        deformed = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
        for name,idx in probe.items():
            p = deformed.matrix_world @ deformed.data.vertices[idx].co
            assert (p-coords[name]).length > .025
        for name,point in ((axe.name,"hand.R"),(face_piece.name,"head"),(eye_piece.name,"head")):
            movement = rig.matrix_world @ rig.pose.bones[point].matrix @ bone_world[point].inverted()
            actual = bpy.context.scene.objects[name].matrix_world
            expected = movement @ props[name]
            assert max(abs(actual[i][j]-expected[i][j]) for i in range(4) for j in range(4))<.0002
    finally:
        for name,_ in movements:
            rig.pose.bones[name].rotation_euler = (0,0,0)
        bpy.context.view_layer.update()


source = Path(bpy.data.filepath)
output = source.with_name(OUTPUT)
scene = bpy.context.scene
assert source.name == SOURCE and not output.exists()
assert all(obj.type!="ARMATURE" for obj in scene.objects)
body = scene.objects[BODY]
assert tuple(mod.type for mod in body.modifiers)==("SUBSURF","BOOLEAN")
assert body.mode=="OBJECT" and len(body.data.vertices)==8751
assert body.modifiers[-1].object is not None
axe = scene.objects[AXE]
assert not axe.parent
rest_matrix = body.matrix_world.copy()
if bpy.data.is_dirty:
    checkpoint = Path(tempfile.mkdtemp(prefix="Lenador-antes-del-rig-")) / source.name
    bpy.ops.wm.save_as_mainfile(filepath=str(checkpoint),copy=True,relative_remap=False,compress=True)

# El archivo de origen conserva sus modificadores, curvas y copias de respaldo.
collection = bpy.data.collections.new("06 · Esqueleto del leñador")
scene.collection.children.link(collection)
rig = build_rig(collection,rest_matrix)
covered, error = weight_body(body,rig)
body_weights = apply_rest_geometry(body)
edge_use = Counter(tuple(sorted(e)) for p in body.data.polygons for e in p.edge_keys)
assert set(edge_use.values())=={2}
assert max(abs(body.matrix_world[i][j]-rest_matrix[i][j]) for i in range(4) for j in range(4))<.0001
anchor_procedural_detail(body.data)
assert all(
    not any(name.split(".")[0] in {"shoulder","upper_arm","forearm","hand"} for name in weights)
    for vertex, weights in zip(body.data.vertices,body_weights)
    if vertex.co.z < -.298
)
assert all(
    set(weights).issubset({"forearm.L","hand.L"} if vertex.co.x>0 else {"forearm.R","hand.R"})
    for vertex, weights in zip(body.data.vertices,body_weights)
    if -.263 <= vertex.co.z <= -.080 and abs(vertex.co.x) >= .235
)
new_skin_modifier(body,rig)
fit_details(rig,body,body_weights)
bone_parent(axe,rig,"hand.R")
verify_pose(rig,body,axe,body_weights)

# Dejar el rig seleccionado, en reposo y visible dentro del cuerpo.
select_active(rig)
review = scene.objects["Trellis · Cuerpo"]
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type!="VIEW_3D":
            continue
        space = area.spaces.active
        space.region_3d.view_location = (0,.02,1.34)
        space.region_3d.view_rotation = review.matrix_world.to_quaternion()
        space.region_3d.view_distance = 4.1
        space.region_3d.view_perspective = "ORTHO"
        space.shading.type = "SOLID"
        space.shading.color_type = "MATERIAL"
        space.overlay.show_overlays = True
        area.tag_redraw()

bpy.ops.wm.save_as_mainfile(filepath=str(output),compress=True)
result = dict(file=bpy.data.filepath, armature=rig.name, bones=len(rig.data.bones),
              weighted_vertices=len(body.data.vertices), heat_covered_base_vertices=covered,
              heat_warning=error, axe_bone=axe.parent_bone, test_pose_restored=True)
