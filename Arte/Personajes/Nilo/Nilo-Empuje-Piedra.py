"""Acción de revisión a 24 fps, con la piedra del claro y contacto de ambas palmas."""

import math
import runpy
from pathlib import Path

import bpy
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

HERE = Path(__file__).resolve().parent
POSE = runpy.run_path(str(HERE / "Nilo-Derrota.py"))
Pose, turn, ease, interpolate, dominant_points = (
    POSE[name] for name in ("Pose", "turn", "ease", "interpolate", "dominant_points")
)

ACTION = "Nilo · Empujar piedra"
FIRST, LAST = 1, 51
UP = Vector((0, 0, 1))
BONE_AXIS = Vector((0, 1, 0))
FORWARD = Vector((0, -1, 0))
MODEL_SCALE = 1.19
RADIUS = .309 / MODEL_SCALE

# x, profundidad, altura, inclinación y giro de la pelvis.
WEIGHT = (
    (1, (0., .005, .346, 3., 2.)),
    (6, (-.014, .010, .343, 5., -3.)),
    (11, (.016, -.006, .326, 12., -5.)),
    (16, (.013, .015, .309, 20., -4.)),
    (21, (.010, .021, .296, 24., -1.)),
    (25, (.001, .033, .299, 23., 2.)),
    (28, (-.008, .004, .307, 25., 3.)),
    (32, (-.013, -.073, .329, 26., 1.)),
    (36, (-.012, -.101, .335, 19., -2.)),
    (41, (.006, -.116, .338, 11., -1.)),
    (46, (.003, -.113, .343, 5., 1.)),
    (51, (0., -.108, .346, 3., 2.)),
)
ROLL = (
    (1, (0.,)),
    (25, (0.,)),
    (27, (.005,)),
    (30, (.022,)),
    (32, (.055,)),
    (34, (.130,)),
    (37, (.238,)),
    (43, (.489,)),
    (51, (.926,)),
)


def signature(action):
    return tuple((curve.data_path, curve.array_index, tuple(tuple(key.co) for key in curve.keyframe_points))
                 for layer in action.layers for strip in layer.strips
                 for bag in strip.channelbags for curve in bag.fcurves)


def stone_reference(scene):
    source = HERE.parents[1] / "Bosque" / "Claro-trampa-fase-1.blend"
    with bpy.data.libraries.load(str(source), link=False) as (available, destination):
        assert "Piedra_Empujable_Malla" in available.objects
        destination.objects = ["Piedra_Empujable_Malla"]
    stone = destination.objects[0]
    scene.collection.objects.link(stone)
    stone.parent = None
    stone.matrix_world = Matrix.Identity(4)
    stone.name = "Piedra del claro · referencia"
    stone.data.transform(Matrix.Scale(1. / MODEL_SCALE, 4))
    material = bpy.data.materials.new("Piedra húmeda de referencia")
    material.diffuse_color = (.22, .245, .205, 1.)
    stone.data.materials.clear()
    stone.data.materials.append(material)
    mesh = BVHTree.FromPolygons([vertex.co for vertex in stone.data.vertices],
                                [tuple(face.vertices) for face in stone.data.polygons])
    return stone, mesh


def put_stone(stone, frame):
    distance = interpolate(ROLL, frame)[0]
    location = Vector((.008, -.607 - distance, .551 - .144 * distance))
    rotation = Quaternion((1, 0, 0), distance / RADIUS)
    stone.location = location
    stone.rotation_mode = "QUATERNION"
    stone.rotation_quaternion = rotation
    stone.keyframe_insert(data_path="location", frame=frame)
    stone.keyframe_insert(data_path="rotation_quaternion", frame=frame)
    return location, rotation


def make_basis(long, dorsal):
    long = long.normalized()
    across = long.cross(dorsal).normalized()
    return Matrix((across, long, across.cross(long))).transposed()


def joint_guide(origin, target, a, b, guide):
    line = target - origin
    axis = line.normalized()
    distance = min(a + b - .0035, max(abs(a - b) + .004, line.length))
    along = (a * a - b * b + distance * distance) / (2. * distance)
    perpendicular = (guide - axis * guide.dot(axis)).normalized()
    joint = origin + axis * along + perpendicular * math.sqrt(max(0., a*a - along*along))
    return joint, origin + axis * distance


def swing(rotation, direction):
    direction = direction.normalized()
    return (rotation @ BONE_AXIS).rotation_difference(direction) @ rotation


def turn_about(before, after, axis):
    before = before - axis * before.dot(axis)
    after = after - axis * after.dot(axis)
    if min(before.length_squared, after.length_squared) < 1e-8:
        return 0.
    before.normalize()
    after.normalize()
    return math.atan2(axis.dot(before.cross(after)), before.dot(after))


class Arms:
    def __init__(self, rig, body):
        rest = rig.data.bones
        right = rest["Mano.R"]
        right_dorsal = (right.tail_local - right.head_local).cross(
            rest["Índice.Base.R"].head_local - rest["Medio.Base.R"].head_local).normalized()
        self.rest = {}
        for side, sign in (("L", 1), ("R", -1)):
            hand = rest["Mano." + side]
            dorsal = right_dorsal.copy()
            if side == "L":
                dorsal.x *= -1
            dorsal = hand.matrix_local.to_quaternion().inverted() @ dorsal
            palm = dominant_points(body, rig, ("Mano." + side,), hand.head_local)
            palm = [hand.matrix_local.to_quaternion().inverted() @ p for p in palm]
            middle = [p for p in palm if .029 < p.y < .058]
            assert len(middle) >= 8, (side, len(middle))
            middle.sort(key=lambda p: p.dot(dorsal))
            pressure_points = middle[:max(5, len(middle)//4)]
            pad = sum(pressure_points, Vector((0,0,0))) / len(pressure_points)
            names = tuple(part + "." + side for part in ("Brazo","Antebrazo","Mano"))
            rotations = tuple(rest[name].matrix_local.to_quaternion() for name in names)
            a = (rest[names[1]].head_local - rest[names[0]].head_local).length
            b = (rest[names[2]].head_local - rest[names[1]].head_local).length
            self.rest[side] = names, rotations, a, b, dorsal, pad, sign

    def pose(self, pose, side, position, orientation, stone, rock, frame, idle):
        names, rotations, a, b, dorsal, pad, sign = self.rest[side]
        upper_name, fore_name, hand_name = names
        contact_in = (10, 17) if side == "L" else (12, 19)
        contact_out = (33, 42) if side == "L" else (32, 40)
        contact = ease(*contact_in, frame) * (1. - ease(*contact_out, frame))

        center, stone_rotation = stone
        x = sign * (.086 if side == "L" else .095)
        target_z = (.642 if side == "L" else .625) - .125 * min(.13, interpolate(ROLL, frame)[0])
        start = stone_rotation.inverted() @ (Vector((x, center.y + .68, target_z)) - center)
        direction = stone_rotation.inverted() @ FORWARD
        hit, normal, _, _ = rock.ray_cast(start, direction, 1.2)
        if hit is None:
            # Once the hands have released, the rolling stone can move out of their reach.
            hit, normal = Vector((x,.22,.04)), Vector((sign*.45,.85,.26))
        surface = center + stone_rotation @ hit
        outside = stone_rotation @ normal
        if outside.y < 0.:
            outside.negate()
        fingers = Vector((sign*.23, -.24, 1.))
        toward = (fingers - outside * fingers.dot(outside)).normalized()
        hand_rotation = (make_basis(toward, outside) @ make_basis(BONE_AXIS, dorsal).inverted()).to_quaternion()

        idle_wrist, idle_rotation = idle[side]
        idle_wrist = position + orientation @ (idle_wrist - Vector((0., .01, .355)))
        idle_rotation = orientation @ idle_rotation
        anticipation = ease(5, contact_in[1], frame) * (1. - ease(30, 46, frame))
        idle_wrist += Vector((sign * .033, -.086, .09)) * anticipation
        final_rotation = idle_rotation.slerp(hand_rotation, contact)
        contact_wrist = surface + outside * .010 - final_rotation @ pad
        target = idle_wrist.lerp(contact_wrist, contact)

        shoulder = pose.base(upper_name).translation
        guide = Vector((sign*.38,.10,-1.0))
        elbow, wrist = joint_guide(shoulder, target, a, b, guide)
        upper = swing(pose.base(upper_name).to_quaternion(), elbow - shoulder)
        fore = swing(upper @ rotations[0].inverted() @ rotations[1], wrist - elbow)
        axis = (wrist - elbow).normalized()
        natural = fore @ rotations[1].inverted() @ rotations[2]
        twist = max(-.92, min(.92, turn_about(natural @ dorsal, final_rotation @ dorsal, axis))) * contact
        upper = Quaternion((elbow-shoulder).normalized(), twist*.27) @ upper
        fore = Quaternion(axis, twist) @ fore
        for name, point, rotation in zip(names, (shoulder, elbow, wrist), (upper, fore, final_rotation)):
            pose.set_matrix(name, Matrix.Translation(point) @ rotation.to_matrix().to_4x4())
        if contact >= .995:
            error = (wrist + final_rotation @ pad - (surface + outside*.010)).length
            angle = math.degrees(axis.angle(final_rotation @ BONE_AXIS))
            flexion = math.degrees((elbow - shoulder).angle(wrist - elbow))
            return error, angle, flexion
        return None


def relaxed_arms(rig, scene):
    track = rig.animation_data
    track.use_nla = False
    track.action = bpy.data.actions["Nilo · Reposo"]
    if track.action.slots:
        track.action_slot = track.action.slots[0]
    scene.frame_set(int(track.action.frame_range[0] + 3))
    return {side: (rig.pose.bones["Mano." + side].head.copy(),
                   rig.pose.bones["Mano." + side].matrix.to_quaternion()) for side in ("L", "R")}


def pose_boots(pose, rig, soles, frame):
    for side, sign in (("L",1),("R",-1)):
        if side == "L":
            step = ease(4, 12, frame)
            after = ease(40, 49, frame)
            pos = -.010 - .128 * step + .016 * after
            lift = math.sin(math.pi*step)*.041 + math.sin(math.pi*after)*.026
            toe = -11. * math.sin(math.pi*step)
        else:
            shift = ease(39, 48, frame)
            pos = .025 - .105 * shift
            peeling = ease(24,31,frame) * (1. - ease(34,42,frame))
            lift = .014*peeling + .034*math.sin(math.pi*shift)
            toe = 13. * peeling
        swivel = -6. if side == "L" else 5.
        tilt = turn(toe, swivel, sign * 2.)
        height = .003 + lift - min((tilt @ point).z for point in soles[side])
        boot = "Pie." + side
        target = Vector((sign*.071,pos,height))
        pose.limb("Muslo." + side, "Pantorrilla." + side, boot, target,
                  Vector((sign*.14,-1.,.032)), tilt @ rig.data.bones[boot].matrix_local.to_quaternion())


def animate(scene, rig, body, stone, mesh):
    arms = Arms(rig, body)
    idle = relaxed_arms(rig, scene)
    track = rig.animation_data
    clip = bpy.data.actions.new(ACTION)
    clip.use_fake_user = True
    track.action = clip
    soles = {side: dominant_points(body, rig, ("Pie." + side, "Dedos." + side),
                                  rig.data.bones["Pie." + side].head_local) for side in ("L","R")}
    assert min(map(len, soles.values())) > 20
    quaternions = {}
    measures = {"L": [], "R": []}

    for frame in range(FIRST, LAST + 1):
        x, y, z, pitch, yaw = interpolate(WEIGHT, frame)
        hips = Vector((x,y,z))
        orientation = turn(pitch, yaw, -1.2)
        pose = Pose(rig, orientation, hips)
        tension = ease(8,22,frame) * (1.-ease(31,45,frame))
        breathe = .70 * math.sin(frame * .18) * (1.-tension)
        pose.offset("Columna", turn(4.8*tension + breathe, -1.2*tension, 1.5*tension))
        pose.offset("Pecho", turn(5.5*tension, 1.8*tension, -2.0*tension))
        pose.offset("Cuello", turn(-.53*pitch - 2.*tension, -1.4*tension, 0.))
        pose.offset("Cabeza", turn(-.40*pitch + 2.*tension, 2.2*tension, 2.0*tension))
        pose.offset("Mochila", turn(-4.3*ease(23,30,frame)*(1.-ease(32,42,frame)), 0., -.4))
        pose.offset("Clavícula.L", turn(5.2*tension, -18.*tension, 0.))
        pose.offset("Clavícula.R", turn(4.6*tension, 12.*tension, 0.))
        pose_boots(pose, rig, soles, frame)
        boulder = put_stone(stone, frame)
        for side in ("L","R"):
            measurement = arms.pose(pose, side, hips, orientation, boulder, mesh, frame, idle)
            if measurement:
                measures[side].append((frame,*measurement))
        for finger in ("Índice", "Medio"):
            pose.offset(finger + ".Base.R", turn(4.6*tension, .0, -.2))
            pose.offset(finger + ".Punta.R", turn(6.4*tension, .0, -.2))

        for bone in rig.pose.bones:
            location, rotation, _ = pose.keys.get(bone.name, Matrix.Identity(4)).decompose()
            if bone.name in quaternions:
                rotation.make_compatible(quaternions[bone.name])
            quaternions[bone.name] = rotation.copy()
            bone.rotation_mode = "QUATERNION"
            bone.rotation_quaternion = rotation
            bone.location = location
            bone.scale = (1., 1., 1.)
            bone.keyframe_insert(data_path="rotation_quaternion", frame=frame, group=bone.name)
            if bone.name == "Raíz":
                bone.keyframe_insert(data_path="location", frame=frame, group=bone.name)

    for action in (clip, stone.animation_data.action):
        for channelbag in action.layers[0].strips[0].channelbags:
            for curve in channelbag.fcurves:
                for key in curve.keyframe_points:
                    key.interpolation = "BEZIER"
                    key.handle_left_type = key.handle_right_type = "AUTO_CLAMPED"
    for side, samples in measures.items():
        worst = max(samples, key=lambda row: row[1])
        print("EMPUJE MANO", side, "apoyos",len(samples),"error m",round(worst[1],4),"en",worst[0],
              "muñeca máxima",round(max(row[2] for row in samples),1),
              "flexión máxima",round(max(row[3] for row in samples),1),flush=True)
    return clip


def preview_floor(scene):
    original = scene.objects.get("Suelo · caída de Nilo")
    if original:
        original.hide_set(True)
        original.hide_render = True
    stations = ((.86,-.005),(.21,-.005),(-.242,-.005),(-.373,.075),(-.467,.198),(-.578,.289),
                (-.70,.272),(-.93,.232),(-1.25,.184),(-1.67,.116),(-2.05,.072))
    points = [(side*.84,y,z) for y,z in stations for side in (-1.,1.)]
    faces = [(i,i+2,i+3,i+1) for i in range(0,len(points)-2,2)]
    data = bpy.data.meshes.new("Suelo y borde de la pendiente")
    data.from_pydata(points,[],faces)
    data.update()
    floor = bpy.data.objects.new("Suelo · revisión del empuje",data)
    scene.collection.objects.link(floor)
    material = bpy.data.materials.new("Tierra · referencia")
    material.diffuse_color = (.105,.113,.103,1.)
    data.materials.append(material)


def prepare(scene, rig):
    preview_floor(scene)
    scene.frame_start, scene.frame_end = FIRST, LAST
    scene.render.fps = 24
    scene.use_preview_range = False
    for marker in list(scene.timeline_markers):
        scene.timeline_markers.remove(marker)
    for name, frame in (("Afirmar el pie", 8), ("Primera palma", 17), ("Dos manos", 19),
                        ("Cargar el peso", 24), ("La piedra cede", 27),
                        ("Soltar", 33), ("Recuperar el equilibrio", 44)):
        scene.timeline_markers.new(name,frame=frame)
    window = bpy.context.window
    window.workspace = bpy.data.workspaces["Layout"]
    layer = window.view_layer
    for item in list(bpy.context.selected_objects):
        item.select_set(False)
    rig.hide_set(False)
    rig.select_set(True)
    layer.objects.active = rig
    bpy.ops.object.mode_set(mode="POSE")
    for body in layer.objects:
        if body.type == "MESH":
            for mat in body.data.materials:
                if mat and mat.node_tree:
                    images = [node for node in mat.node_tree.nodes if node.type=="TEX_IMAGE" and node.image]
                    if images:
                        mat.node_tree.nodes.active = images[0]
    for area in window.screen.areas:
        if area.type == "DOPESHEET_EDITOR":
            area.spaces.active.mode = "ACTION"
            region = next((item for item in area.regions if item.type == "WINDOW"), None)
            if region:
                with bpy.context.temp_override(window=window, area=area, region=region):
                    if bpy.ops.action.view_all.poll():
                        bpy.ops.action.view_all()
        elif area.type == "VIEW_3D":
            view = area.spaces.active
            view.overlay.show_overlays = False
            view.shading.type = "SOLID"
            view.shading.color_type = "TEXTURE"
            view.shading.light = "STUDIO"
            view.shading.studio_light = "paint.sl"
            view.region_3d.view_perspective = "ORTHO"
            view.region_3d.view_location = Vector((0,-.38,.55))
            view.region_3d.view_rotation = Vector((2.25,-.73,.91)).to_track_quat("Z","Y")
            view.region_3d.view_distance = 2.36
    scene.frame_set(25)
    layer.update()


def create():
    if bpy.context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    scene = bpy.context.scene
    rig = next(obj for obj in scene.objects if obj.type == "ARMATURE" and "Cadera" in obj.data.bones and obj.visible_get())
    body = scene.objects["Nilo"]
    previous = {clip.name: signature(clip) for clip in bpy.data.actions}
    assert ACTION not in previous
    stone, mesh = stone_reference(scene)
    clip = animate(scene, rig, body, stone, mesh)
    assert all(signature(bpy.data.actions[name]) == data for name,data in previous.items())
    prepare(scene, rig)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(HERE / "Nilo-Empuje-Piedra.blend"), compress=True)
    print("EMPUJE GUARDADO", clip.name, tuple(clip.frame_range), "acciones conservadas", len(previous), flush=True)


if __name__ == "__main__":
    create()
