"""Añade la mandíbula al rig del leñador y comprueba sus controles en Pose Mode."""
import math
import tempfile
from collections import defaultdict
from pathlib import Path

import bpy
from mathutils import Vector, geometry
from mathutils.bvhtree import BVHTree

SOURCE = "Lenador-Trellis-Rig.blend"
OUTPUT = "Lenador-Trellis-Rig-Mandibula.blend"
RIG = "Leñador · esqueleto"
BODY = "Leñador · malla depurada"
AXE = "Hacha · colocada para revisar el agarre"
JAW_DETAILS = ("Barba irregular y pelo húmedo muy corto", "Humedad · comisuras", "Cicatriz fina · mejilla")
CHAIN = ("root", "hips", "spine", "chest", "neck", "head")
SCALE = 1024


def ease(a, b, value):
    t = max(0., min(1., (value-a)/(b-a)))
    return t*t*(3-2*t)


def activate(obj):
    if bpy.context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    for current in list(bpy.context.selected_objects):
        current.select_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def add_jaw(rig, body):
    if "jaw" in rig.data.bones:
        assert rig.data.bones["jaw"].parent == rig.data.bones["head"]
        return False
    space = rig.matrix_world.inverted() @ body.matrix_world
    activate(rig)
    bpy.ops.object.mode_set(mode="EDIT")
    try:
        jaw = rig.data.edit_bones.new("jaw")
        jaw.head = space @ Vector((.004,-.122,.368))
        jaw.tail = space @ Vector((.012,-.214,.290))
        jaw.align_roll(space.to_3x3() @ Vector((0,0,-1)))
        jaw.parent = rig.data.edit_bones["head"]
        jaw.use_connect = False
        jaw.use_deform = True
    finally:
        bpy.ops.object.mode_set(mode="OBJECT")
    rig.data.collections["Centro"].assign(rig.data.bones["jaw"])
    rig.data.bones["jaw"].color.palette = "THEME05"
    rig.pose.bones["jaw"].rotation_mode = "XYZ"
    rig.pose.bones["jaw"].lock_location = (True,True,True)
    rig.pose.bones["jaw"].lock_scale = (True,True,True)
    return True


def jaw_mask(point):
    x,y,z = point
    u = max(-1.30,min(1.30,(x-.004)/.024))
    lip = .33025-.0032*u*u+.0011*u+.00028*math.sin(6*u)
    cheek = ease(.026,.053,abs(x-.004))
    edge = .00034+.0068*cheek
    upper_boundary = lip+.0092*cheek
    lower_lip = 1-ease(-edge,edge,z-upper_boundary)
    corner = ease(.012,.024,abs(x-.004))*(1-ease(.0023,.013,abs(z-lip)))
    lower_lip *= 1-.96*corner
    chin = ease(.274,.286,z)
    width = 1-ease(.045,.073,abs(x-.004))
    front = ease(-.119,-.188,y)
    return lower_lip*chin*width*front


def units(weights):
    ranked = sorted(((value,name) for name,value in weights.items() if value>.0001),reverse=True)[:4]
    full = sum(value for value,_ in ranked)
    values = [(round(value*SCALE/full),name) for value,name in ranked]
    first,name = values[0]
    values[0] = (first+SCALE-sum(value for value,_ in values),name)
    return {name:value for value,name in values if value>0}


def deform_weights(obj, rig):
    names = {g.index:g.name for g in obj.vertex_groups if rig.data.bones.get(g.name)}
    return [{names[g.group]:g.weight for g in v.groups if g.group in names and g.weight>0}
            for v in obj.data.vertices]


def write_changes(obj, changes, before):
    remove = defaultdict(list)
    bins = defaultdict(lambda:defaultdict(list))
    for index, weights in changes.items():
        for name in before[index]:
            remove[name].append(index)
        for name,value in weights.items():
            bins[name][value].append(index)
    for name in sorted(set(remove)|set(bins)):
        group = obj.vertex_groups.get(name)
        if group is None:
            group = obj.vertex_groups.new(name=name)
        if remove.get(name):
            group.remove(remove[name])
        for value,indices in bins.get(name,{}).items():
            group.add(indices,value/SCALE,"REPLACE")


def skin_lower_face(body, rig):
    before = deform_weights(body,rig)
    changes = {}
    for v, weights in zip(body.data.vertices,before):
        strength = jaw_mask(v.co)*weights.get("head",0.)
        if strength<.001:
            continue
        result = dict(weights)
        result["head"] -= strength
        result["jaw"] = strength
        new = units(result)
        if new.get("jaw",0)>0:
            changes[v.index] = new
    assert len(changes)>350
    write_changes(body,changes,before)
    after = deform_weights(body,rig)
    assert all(before[v.index] == after[v.index] for v in body.data.vertices if v.index not in changes)
    assert all(1<=len(weights)<=4 and abs(sum(weights.values())-1)<.00001 for weights in after)
    return after, len(changes)


def bind_detail(obj, rig, body, tree, triangles, body_weights):
    previous = obj.matrix_world.copy()
    activate(obj)
    if obj.type=="CURVE":
        bpy.ops.object.convert(target="MESH")
        obj = bpy.context.view_layer.objects.active
    assert obj.type=="MESH"
    obj.parent = rig
    obj.parent_type = "OBJECT"
    obj.parent_bone = ""
    bpy.context.view_layer.update()
    obj.matrix_world = previous
    bpy.context.view_layer.update()
    assert max(abs(obj.matrix_world[i][j]-previous[i][j]) for i in range(4) for j in range(4))<.0001
    mesh_space = body.matrix_world.inverted() @ obj.matrix_world
    changes = {}
    for vertex in obj.data.vertices:
        position = mesh_space @ vertex.co
        hit,_,index,_ = tree.find_nearest(position)
        assert hit is not None
        tri = triangles[index]
        a,b,c = (body.data.vertices[i].co for i in tri)
        barycentric = geometry.barycentric_transform(hit,a,b,c,Vector((1,0,0)),Vector((0,1,0)),Vector((0,0,1)))
        fraction = min(1.,max(0.,sum(max(0.,coefficient)*body_weights[i].get("jaw",0.)
                                      for coefficient,i in zip(barycentric,tri))))
        changes[vertex.index] = units({"head":1-fraction,"jaw":fraction})
    write_changes(obj,changes,[{} for _ in obj.data.vertices])
    mod = obj.modifiers.new("Deformación · cabeza y mandíbula","ARMATURE")
    mod.object = rig
    mod.use_deform_preserve_volume = True


def nearest_vertex(mesh, target, eligible):
    target = Vector(target)
    return min((v for v in mesh.vertices if eligible(v)),key=lambda v:(v.co-target).length_squared).index


def stretch_at(mesh, before, after, select):
    ratios = []
    for edge in mesh.edges:
        a,b = edge.vertices
        if not select((mesh.vertices[a].co+mesh.vertices[b].co)*.5):
            continue
        base = (before[a]-before[b]).length
        if base>.007:
            ratios.append((after[a]-after[b]).length/base)
    ratios.sort()
    assert ratios
    return ratios[int(.95*(len(ratios)-1))]


def check_in_pose_mode(rig, body, scene, weights):
    activate(rig)
    bpy.ops.object.mode_set(mode="POSE")
    assert bpy.context.mode=="POSE"
    channels = rig.pose.bones
    matrix_before = {name:channels[name].matrix_basis.copy()
                     for name in ("hips","jaw","upper_arm.L","thigh.R")}
    mesh = body.data
    number = len(mesh.vertices)
    lower = nearest_vertex(mesh,(.004,-.226,.3288),lambda v: weights[v.index].get("jaw",0.)>.93)
    upper = nearest_vertex(mesh,(.004,-.227,.332),lambda v: weights[v.index].get("head",0.)>.999)
    hand = nearest_vertex(mesh,(.356,-.035,-.152),lambda v: weights[v.index].get("hand.L",0.)>.999)
    boot_r = nearest_vertex(mesh,(-.114,.097,-.480),lambda v: weights[v.index].get("foot.R",0.)>.999)
    boot_l = nearest_vertex(mesh,(.147,-.042,-.481),lambda v: weights[v.index].get("foot.L",0.)>.999)
    def vertices():
        bpy.context.view_layer.update()
        posed = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
        assert len(posed.data.vertices)==number
        return [posed.matrix_world@v.co for v in posed.data.vertices]

    original = vertices()
    props = {name:scene.objects[name].matrix_world.copy() for name in (
        AXE, "Dientes superiores · bordes gastados", "Prótesis · remache de la correa 1"
    )}
    anchors = {name:(rig.matrix_world@channels[name].matrix).translation.copy()
               for name in ("root","hips","head","thigh.R","hand.R","foot.L")}
    bpy.context.view_layer.update()
    try:
        up = Vector((0,0,.100))
        basis = (rig.matrix_world@rig.data.bones["hips"].matrix_local).to_3x3()
        local_motion = basis.inverted() @ up
        assert local_motion.y>.099 and abs(local_motion.x)+abs(local_motion.z)<.0001
        channels["hips"].location += local_motion
        bpy.context.view_layer.update()
        for name, position in anchors.items():
            delta = (rig.matrix_world@channels[name].matrix).translation-position
            expected = Vector() if name=="root" else up
            assert (delta-expected).length<.0001
        assert (scene.objects[AXE].matrix_world.translation-props[AXE].translation-up).length<.0001
        channels["hips"].matrix_basis = matrix_before["hips"]

        channels["jaw"].rotation_euler.x += math.radians(4)
        jaw_pose = vertices()
        jaw_drop = original[lower].z-jaw_pose[lower].z
        assert .008<jaw_drop<.037
        assert (jaw_pose[upper]-original[upper]).length<.0001
        upper_teeth = scene.objects["Dientes superiores · bordes gastados"]
        assert (upper_teeth.matrix_world.translation-props[upper_teeth.name].translation).length<.0001
        channels["jaw"].matrix_basis = matrix_before["jaw"]

        channels["upper_arm.L"].rotation_euler = tuple(map(math.radians,(-34, 4, 16)))
        arm_pose = vertices()
        assert (arm_pose[hand]-original[hand]).length>.10
        assert (arm_pose[boot_l]-original[boot_l]).length<.0001
        assert (arm_pose[boot_r]-original[boot_r]).length<.0001
        arm_stretch = stretch_at(mesh,original,arm_pose,lambda p:.110<p.x<.270 and .188<p.z<.410)
        channels["upper_arm.L"].matrix_basis = matrix_before["upper_arm.L"]

        channels["thigh.R"].rotation_euler = tuple(map(math.radians,(-27, 5, -8)))
        thigh_pose = vertices()
        assert (thigh_pose[boot_r]-original[boot_r]).length>.07
        assert (thigh_pose[boot_l]-original[boot_l]).length<.0001
        assert (thigh_pose[hand]-original[hand]).length<.0001
        prosthesis = scene.objects["Prótesis · remache de la correa 1"]
        assert (prosthesis.matrix_world.translation-props[prosthesis.name].translation).length>.04
        thigh_stretch = stretch_at(mesh,original,thigh_pose,lambda p:-.195<p.x<-.035 and -.277<p.z<-.075)
    finally:
        for name,basis in matrix_before.items():
            channels[name].matrix_basis = basis
        bpy.context.view_layer.update()

    assert (scene.objects[AXE].matrix_world.translation-props[AXE].translation).length<.0001
    return dict(hips_test_m=.100, jaw_drop_mm=round(jaw_drop*1000,1),
                arm_stretch_p95=round(arm_stretch,3), thigh_stretch_p95=round(thigh_stretch,3))


source = Path(bpy.data.filepath)
destination = Path(globals().get("RIG_REVIEW_OUTPUT",source.with_name(OUTPUT)))
assert source.name==SOURCE and not destination.exists()
scene = bpy.context.scene
rig = scene.objects[RIG]
body = scene.objects[BODY]
axe = scene.objects[AXE]
assert rig.type=="ARMATURE"
assert axe.parent==rig and axe.parent_type=="BONE" and axe.parent_bone=="hand.R"
assert all(b.matrix_basis.is_identity for b in rig.pose.bones), "Abrir el rig en su pose de reposo."
assert rig.data.bones["root"].parent is None
for parent,child in zip(CHAIN,CHAIN[1:]):
    bone = rig.data.bones[child]
    assert bone.parent.name==parent
    assert bone.use_connect==(child!="hips")
    if bone.use_connect:
        assert (bone.head_local-bone.parent.tail_local).length<.00001

# Guardar también los cambios de sesión si el archivo aún no se había guardado.
if bpy.data.is_dirty:
    checkpoint = Path(tempfile.mkdtemp(prefix="Lenador-antes-de-mandibula-")) / source.name
    bpy.ops.wm.save_as_mainfile(filepath=str(checkpoint),copy=True,relative_remap=False,compress=True)

created = add_jaw(rig,body)
if created:
    weights, painted = skin_lower_face(body,rig)
    mesh = body.data
    mesh.calc_loop_triangles()
    triangles = [tuple(tri.vertices) for tri in mesh.loop_triangles]
    surface = BVHTree.FromPolygons([v.co for v in mesh.vertices],triangles,all_triangles=True)
    for name in JAW_DETAILS:
        bind_detail(scene.objects[name],rig,body,surface,triangles,weights)
else:
    weights = deform_weights(body,rig)
    painted = sum("jaw" in v for v in weights)
    assert painted>0

report = check_in_pose_mode(rig,body,scene,weights)
for bone in rig.pose.bones:
    bone.select = False
rig.data.bones.active = rig.data.bones["jaw"]
rig.pose.bones["jaw"].select = True
bpy.ops.wm.save_as_mainfile(filepath=str(destination),compress=True)
result = dict(file=bpy.data.filepath,bones=len(rig.data.bones),jaw_created=created,
              jaw_vertices=painted,axe_bone=axe.parent_bone,mode=bpy.context.mode,
              chain=list(CHAIN),**report)
