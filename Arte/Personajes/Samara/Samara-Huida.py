import math
import os
from pathlib import Path

import bpy
from mathutils import Euler, Vector
from mathutils.bvhtree import BVHTree


FPS = 24
LAST = 79
ROUTE = (
    (0.00, 67.80, 2.36), (.36, 69.04, 2.77), (.85, 70.80, 3.86),
    (1.43, 72.06, 6.20), (1.96, 73.45, 8.58), (2.55, 75.30, 10.55),
    (3.25, 76.90, 12.20),
)
PREVIEW_CONTEXT = (
    "Relieve · Senda después de la cornisa",
    "Corteza · Troncos del sendero alto",
    "Fondo · Arboleda de la niebla",
    "Hierba · Hierbas del sendero alto",
    "Hojas · Dosel del bosque alto",
)
SOURCE = Path(bpy.data.filepath)
assert SOURCE.name == "Barranco-del-bosque.blend", SOURCE
BASE = SOURCE.parents[1] / "Personajes" / "Samara" / "Samara-Animada.blend"
OUTPUT = Path(os.environ["TEMP"]) / "Game2-Huida-Samara"
OUTPUT.mkdir(exist_ok=True)
original = bpy.context.window.scene


def ease(a, b, x):
    t = max(0., min(1., (x - a) / (b - a)))
    return t * t * (3. - 2. * t)


def route(time):
    for j in range(len(ROUTE) - 1):
        a, b = ROUTE[j:j + 2]
        if time > b[0] and j + 2 < len(ROUTE):
            continue
        before, after = ROUTE[max(0, j - 1)], ROUTE[min(len(ROUTE) - 1, j + 2)]
        duration = b[0] - a[0]
        t = max(0., min(1., (time - a[0]) / duration))
        p, q = Vector(a[1:]), Vector(b[1:])
        m = (q - Vector(before[1:])) * duration / (b[0] - before[0])
        n = (Vector(after[1:]) - p) * duration / (after[0] - a[0])
        return ((2*t**3 - 3*t*t + 1)*p + (t**3 - 2*t*t + t)*m
                + (-2*t**3 + 3*t*t)*q + (t**3 - t*t)*n)


def add_to(collection, name, data=None):
    obj = bpy.data.objects.new(name, data)
    collection.objects.link(obj)
    return obj


def set_keys(socket, pairs):
    for frame, value in pairs:
        socket.default_value = value
        socket.keyframe_insert(data_path="default_value", frame=frame)


def mist_material(name, body=False):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.surface_render_method = "DITHERED"
    nt = mat.node_tree
    nt.nodes.clear()
    nodes, link = nt.nodes, nt.links.new
    coords = nodes.new("ShaderNodeTexCoord")
    transparent = nodes.new("ShaderNodeBsdfTransparent")
    emission = nodes.new("ShaderNodeEmission")
    mix = nodes.new("ShaderNodeMixShader")
    output = nodes.new("ShaderNodeOutputMaterial")
    noise = nodes.new("ShaderNodeTexNoise")
    fade = nodes.new("ShaderNodeValue")
    fade.label = "Visibilidad"
    emission.inputs["Color"].default_value = (.25, .44, .60, 1)
    emission.inputs["Strength"].default_value = .54 if body else .28
    link(transparent.outputs[0], mix.inputs[1])
    link(emission.outputs[0], mix.inputs[2])
    link(mix.outputs[0], output.inputs["Surface"])
    link(coords.outputs["Generated" if body else "UV"], noise.inputs["Vector"])
    noise.inputs["Scale"].default_value = 7.8 if body else 3.7
    noise.inputs["Detail"].default_value = 2.0

    def math_node(op, a, b):
        node = nodes.new("ShaderNodeMath")
        node.operation = op
        for i, val in enumerate((a,b)):
            if isinstance(val, (int, float)):
                node.inputs[i].default_value = val
            else:
                link(val, node.inputs[i])
        return node.outputs[0]

    if body:
        angle = nodes.new("ShaderNodeLayerWeight")
        angle.inputs["Blend"].default_value = .40
        copy_texture = nodes.new("ShaderNodeTexImage")
        copy_texture.image = next(im for im in bpy.data.images if im.name.startswith("SamaraTextura"))
        link(coords.outputs["UV"], copy_texture.inputs["Vector"])
        base_shade = math_node("ADD", .48, math_node("MULTIPLY", copy_texture.outputs["Color"], .55))
        link(math_node("MULTIPLY", .60, base_shade), emission.inputs["Strength"])
        edge_light = math_node("ADD", .17, math_node("MULTIPLY", angle.outputs["Fresnel"], .34))
        erosion = nodes.new("ShaderNodeValue")
        erosion.label = "Disolución de la figura"
        mask = math_node("GREATER_THAN", noise.outputs["Fac"], erosion.outputs[0])
        set_keys(erosion.outputs[0], ((1,.11),(29,.16),(42,.28),(52,.50),(66,.85),(79,1.)))
        density = math_node("MULTIPLY", edge_light, mask)
        set_keys(fade.outputs[0], ((1,0.),(6,.47),(11,.94),(29,1.),(42,.68),(54,.25),(66,0.)))
    else:
        distance = nodes.new("ShaderNodeVectorMath")
        distance.operation = "DISTANCE"
        link(coords.outputs["UV"], distance.inputs[0])
        distance.inputs[1].default_value = (.5,.5,0.)
        radial = math_node("MAXIMUM", 0., math_node("SUBTRACT", 1., math_node("MULTIPLY", distance.outputs["Value"], 2.)))
        cloud = math_node("ADD", .22, math_node("MULTIPLY", noise.outputs["Fac"], .76))
        density = math_node("MULTIPLY", math_node("POWER", radial, 2.), cloud)
    link(math_node("MULTIPLY", fade.outputs[0], density), mix.inputs[0])
    return mat, fade.outputs[0]


shot = bpy.data.scenes.new("Samara · Huida entre los árboles")
shot.render.engine = "BLENDER_EEVEE"
shot.render.fps = FPS
shot.frame_start, shot.frame_end = 1, LAST
shot.render.resolution_x, shot.render.resolution_y = 1280, 720
shot.render.resolution_percentage = 100
shot.view_settings.view_transform = "AgX"
shot.world = bpy.data.worlds.new("Noche azul · Vista de Samara")
shot.world.use_nodes = True
background = shot.world.node_tree.nodes.get("Background")
background.inputs[0].default_value = (.016,.030,.058,1.)
background.inputs[1].default_value = .52
forest = bpy.data.collections.new("Bosque alto · Contexto de la vista")
cast = bpy.data.collections.new("Samara · Huida")
air = bpy.data.collections.new("Bruma y cámara · Vista de Samara")
for c in (forest, cast, air):
    shot.collection.children.link(c)
for name in PREVIEW_CONTEXT:
    forest.objects.link(original.objects[name])

with bpy.data.libraries.load(str(BASE), link=False) as (available, take):
    assert all(name in available.objects for name in ("SamaraRig", "Samara"))
    assert "Run" in available.actions
    take.objects = ["SamaraRig", "Samara"]
    take.actions = ["Run"]
rig, mesh = take.objects
base_run, = take.actions
assert mesh.parent == rig and len(mesh.data.vertices) == 6735
cast.objects.link(rig)
cast.objects.link(mesh)
mesh.data = mesh.data.copy()
mesh.data.materials.clear()
mesh.data.materials.append(mist_material("Samara · Velo azul", body=True)[0])
anchor = add_to(cast, "HuidaSamara")
rig.parent = anchor
rig.animation_data_clear()

try:
    bpy.context.window.scene = shot
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    new_bones = {}
    for side, sign in (("L", 1), ("R", -1)):
        for part, parent, start, end in (
            ("Pelo", "Cabeza", (.065,.015,.892), (.106,.096,.804)),
            ("Suéter", "Cadera", (.083,.024,.494), (.106,.066,.390)),
        ):
            name = f"{part}.Huida.{side}"
            bone = rig.data.edit_bones.new(name)
            bone.parent = rig.data.edit_bones[parent]
            bone.head = (sign * start[0], start[1], start[2])
            bone.tail = (sign * end[0], end[1], end[2])
            new_bones[name] = None
    bpy.ops.object.mode_set(mode="OBJECT")
    new_bones = {name: mesh.vertex_groups.new(name=name).index for name in new_bones}

    for v in mesh.data.vertices:
        x,y,z = v.co
        side = "L" if x > 0. else "R"
        hair = .88 * ease(.026,.101,y) * ease(.752,.799,z) * (1.-ease(.914,.996,z))
        hem = .78 * ease(.055,.122,abs(x)) * ease(.009,.083,y) * ease(.353,.385,z) * (1.-ease(.436,.505,z))
        groups = [(g.group, g.weight) for g in v.groups]
        for part, strength, parents in (("Pelo",hair,("Cabeza",)), ("Suéter",hem,("Cadera","Columna","Pecho"))):
            if strength < .001:
                continue
            move = 0.
            for index, weight in groups:
                group = mesh.vertex_groups[index]
                if group.name in parents:
                    move += weight * strength
                    group.add([v.index], weight * (1. - strength), "REPLACE")
            if move > .001:
                name = f"{part}.Huida.{side}"
                mesh.vertex_groups[new_bones[name]].add([v.index], move, "REPLACE")

    graph = bpy.context.evaluated_depsgraph_get()
    floor = BVHTree.FromObject(original.objects[PREVIEW_CONTEXT[0]], graph)
    rig.animation_data_create().action = base_run
    rig.animation_data.action_slot = base_run.slots[0]
    bones = list(rig.pose.bones)
    samples = []
    for frame in range(1, LAST + 1):
        t = (frame - 1) / FPS
        phase = (1.4 + 34.3*t + .78*math.sin(3.8*t)) % 20
        sample = 1 + phase
        shot.frame_set(int(sample), subframe=sample % 1)
        samples.append([bone.matrix_basis.decompose() for bone in bones])
    rig.animation_data.action = None
    base_run.use_fake_user = True
    rig.rotation_mode = "XYZ"
    previous_quaternion = {}
    positions = []
    for frame, poses in enumerate(samples, 1):
        t = (frame - 1) / FPS
        px,pz = route(t)
        heading = route(t+.012) - route(t-.012)
        hit = floor.ray_cast(Vector((-px,-pz,20)), Vector((0,0,-1)), 22.)[0]
        assert hit is not None, (frame,px,pz)
        rig.location = (-px,-pz,hit.z+.012)
        rig.rotation_euler.z = math.atan2(-heading.x, heading.y)
        positions.append(rig.location.copy())
        rig.keyframe_insert(data_path="location", frame=frame, group="Trayectoria")
        rig.keyframe_insert(data_path="rotation_euler", frame=frame, group="Trayectoria")
        glance = (1.-ease(.10,.58,t)) * ease(0.,.16,t)
        stride = 2.*math.pi*(t*1.72+.039*math.sin(3.8*t))
        for bone, (loc, quat, scale) in zip(bones, poses):
            side = 1 if bone.name.endswith(".L") else -1
            extra = (0.,0.,0.)
            if bone.name == "Columna":
                extra = (.083+.016*math.sin(stride), .026*math.sin(stride-.4), 0.)
            elif bone.name == "Pecho":
                extra = (.041, .064*math.sin(stride-.66), .029*math.cos(stride))
            elif bone.name == "Cabeza":
                extra = (-.045+.036*math.sin(stride-.78), .35*glance, -.045*math.sin(stride-.53))
            elif bone.name in ("Antebrazo.L","Antebrazo.R"):
                extra = (.09+.06*math.sin(stride+side*1.6), 0., side*.036)
            elif bone.name.startswith("Pelo.Huida."):
                extra = (.08+.115*math.sin(stride + side*.8 - 1.14), side*.06, side*.08*math.cos(stride - .65))
            elif bone.name.startswith("Suéter.Huida."):
                extra = (.14+.12*math.sin(stride + side*1.2 - .86), 0., side*.095*math.sin(stride - 1.4))
            rotation = quat @ Euler(extra,"XYZ").to_quaternion()
            if bone.name in previous_quaternion:
                rotation.make_compatible(previous_quaternion[bone.name])
            previous_quaternion[bone.name] = rotation.copy()
            bone.rotation_mode = "QUATERNION"
            bone.location, bone.rotation_quaternion, bone.scale = loc, rotation, scale
            for channel in ("location", "rotation_quaternion", "scale"):
                bone.keyframe_insert(data_path=channel, frame=frame, group=bone.name)

    rig.animation_data.action.name = "Huida de Samara"
    shot.frame_set(1)
    # Las copias destinadas a Unity llevan la geometría aplicada y conservan el skin.
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = mesh
    mesh.select_set(True)
    for modifier in tuple(mesh.modifiers):
        if modifier.type != "ARMATURE":
            bpy.ops.object.modifier_apply(modifier=modifier.name)
    assert all(m.type == "ARMATURE" for m in mesh.modifiers)
    anchor.select_set(True)
    rig.select_set(True)
    bpy.ops.export_scene.fbx(
        filepath=str(OUTPUT/"Samara-Huida.fbx"), use_selection=True,
        object_types={"ARMATURE","MESH","EMPTY"}, axis_forward="-Z", axis_up="Y",
        apply_unit_scale=True, use_mesh_modifiers=True, add_leaf_bones=False,
        bake_anim=True, bake_anim_use_all_actions=False, bake_anim_use_nla_strips=False,
        bake_anim_force_startend_keying=True, bake_anim_simplify_factor=0.,
    )

    cam = add_to(air, "Cámara · Vista a la huida", bpy.data.cameras.new("Plano lateral de Samara"))
    cam.data.lens_unit = "FOV"
    cam.data.angle = math.radians(76.)
    shot.camera = cam
    for frame in (1, 26, 53, LAST):
        t = (frame - 1) / FPS
        cam.location = (-65.3-.72*t, 8.82, 10.20)
        direction = Vector((-3.17,-9.74,-.86))
        cam.rotation_euler = direction.to_track_quat("-Z","Y").to_euler()
        cam.keyframe_insert(data_path="location", frame=frame)
        cam.keyframe_insert(data_path="rotation_euler", frame=frame)
    key = add_to(air, "Ambiente azul · Vista solamente", bpy.data.lights.new("Ambiente del bosque", "AREA"))
    key.location = (-72.3,4.3,17.2)
    key.rotation_euler = Vector((.4,-.85,-.9)).to_track_quat("-Z","Y").to_euler()
    key.data.energy, key.data.size, key.data.color = 1400., 14., (.27,.48,.76)

    card = bpy.data.meshes.new("Bruma · Plano para las partículas")
    card.from_pydata([(-1,-1,0),(1,-1,0),(1,1,0),(-1,1,0)],[],[(0,1,2,3)])
    uv = card.uv_layers.new()
    for loop, coord in zip(uv.data, ((0,0),(1,0),(1,1),(0,1))):
        loop.uv = coord
    for i in range(10):
        birth = 8 + i*4
        puff = add_to(air, f"Velo rasante · {i+1:02d}", card.copy())
        material, alpha = mist_material(f"Bruma tenue · {i+1:02d}")
        puff.data.materials.append(material)
        p = positions[birth-1] + Vector((.13,.09,.43+.12*math.sin(i*2.3)))
        puff.rotation_euler = (Vector((-66.,8.8,10.2))-p).to_track_quat("Z","Y").to_euler()
        for frame, amount in ((birth,0.), (birth+7,.091), (birth+29,0.)):
            age = (frame-birth)/FPS
            puff.location = p+age*Vector((.34,.43,.18))
            puff.scale = (.26+age*.32,.14+age*.19,1.)
            puff.keyframe_insert(data_path="location", frame=frame)
            puff.keyframe_insert(data_path="scale", frame=frame)
            set_keys(alpha, ((frame,amount),))
    shot.timeline_markers.new("Cruza el claro", frame=19)
    shot.timeline_markers.new("Se deshace entre los troncos", frame=47)
    shot.frame_set(26)
    for area in bpy.context.screen.areas:
        if area.type == "VIEW_3D":
            area.spaces.active.region_3d.view_perspective = "CAMERA"
    bpy.data.libraries.write(str(OUTPUT/"Samara-Huida.blend"), {shot}, fake_user=True, compress=True)
    result = dict(scene=shot.name, frames=LAST, vertices=len(mesh.data.vertices), bones=len(bones),
                  created=[obj.name for obj in cast.objects]+[obj.name for obj in air.objects],
                  file=str(OUTPUT/"Samara-Huida.blend"), fbx=str(OUTPUT/"Samara-Huida.fbx"))
finally:
    bpy.context.window.scene = original
