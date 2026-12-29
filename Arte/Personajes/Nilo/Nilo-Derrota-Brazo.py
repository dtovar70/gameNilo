"""Repara solo el brazo derecho de apoyo en la acción de caída lateral."""

import math
import shutil
import sys
from collections import defaultdict
from pathlib import Path

import bpy
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

ACTION = "Derrota · caída lateral"
ARM = ("Brazo.R", "Antebrazo.R", "Mano.R")
UP = Vector((0., 0., 1.))
LONG = Vector((0., 1., 0.))
ELBOW_LIMIT = math.radians(97.)
WRIST_LIMIT = math.radians(44.)
PALM_GROUPS = {"Mano.R", "Medio.Base.R", "Medio.Punta.R", "Índice.Base.R", "Índice.Punta.R"}
WRONG_GROUPS = {"Cabeza", "Cuello", "Columna", "Cadera", "Clavícula.L"}

# La palma entra más adelante y queda fija durante la recepción del peso.
SUPPORT = (
    (12, -.361, .228, .174),
    (14, -.409, .284, .100),
    (16, -.453, .331, .052),
    (18, -.512, .376, .016),
    (20, -.553, .402, .005),
    (24, -.553, .402, .005),
    (28, -.585, .415, .007),
    (36, -.615, .427, .004),
    (43, -.615, .427, .004),
)


def smooth(value):
    t = max(0., min(1., value))
    return t * t * (3. - 2. * t)


def track(frame):
    for (start, *left), (end, *right) in zip(SUPPORT, SUPPORT[1:]):
        if frame <= end:
            blend = smooth((frame - start) / (end - start))
            return Vector(left).lerp(Vector(right), blend)
    return Vector(SUPPORT[-1][1:])


def collect_weights(obj):
    names = {group.index: group.name for group in obj.vertex_groups}
    return [{names[group.group]: group.weight for group in vertex.groups} for vertex in obj.data.vertices]


def smooth_arm(obj, rig):
    """Equivalente local a Smooth Weights, tres pasadas de .5 entre los tres huesos."""
    matrix = rig.matrix_world.inverted() @ obj.matrix_world
    bind = [matrix @ vertex.co for vertex in obj.data.vertices]
    original = collect_weights(obj)
    totals = [sum(weights.get(name, 0.) for name in ARM) for weights in original]
    elbow = rig.data.bones["Antebrazo.R"].head_local
    wrist = rig.data.bones["Mano.R"].head_local
    region = {}
    neighbours = defaultdict(list)
    changed_groups = 0

    for i, point in enumerate(bind):
        # En el hombro son válidos los pesos del pecho y la clavícula.
        if point.x > -.125 or totals[i] < .53:
            continue
        influence = max(1. - smooth(((point - elbow).length - .036) / .08),
                        1. - smooth(((point - wrist).length - .023) / .049))
        if influence > .015:
            region[i] = influence
    for edge in obj.data.edges:
        a, b = edge.vertices
        neighbours[a].append(b)
        neighbours[b].append(a)

    for i in region:
        # Un peso ajeno al brazo es un error solamente lejos de la unión con el torso.
        if bind[i].x >= -.176 or totals[i] < .78:
            continue
        for name in WRONG_GROUPS & original[i].keys():
            freed = original[i].pop(name)
            if freed <= 0.:
                continue
            obj.vertex_groups[name].remove([i])
            for member in ARM:
                original[i][member] = original[i].get(member, 0.) * (1. + freed / totals[i])
            totals[i] += freed
            changed_groups += 1

    values = [Vector(tuple(weights.get(name, 0.) / max(total, .00001) for name in ARM))
              for weights, total in zip(original, totals)]
    for _ in range(3):
        following = list(values)
        for i, influence in region.items():
            adjacent = [values[j] for j in neighbours[i] if totals[j] >= .53]
            if adjacent:
                mean = sum(adjacent, Vector((0., 0., 0.))) / len(adjacent)
                following[i] = values[i].lerp(mean, .5 * influence)
        values = following

    for i in region:
        normalized = values[i] / sum(values[i]) * totals[i]
        for name, amount in zip(ARM, normalized):
            group = obj.vertex_groups[name]
            if amount > .00001:
                group.add([i], amount, "REPLACE")
            elif name in original[i]:
                group.remove([i])
    print(f"BRAZO PESOS SUAVIZADOS {len(region)} vértices, {changed_groups} asignaciones ajenas retiradas", flush=True)


def rotate_into(rotation, direction):
    return (rotation @ LONG).rotation_difference(direction) @ rotation


def frame_axes(long, dorsal):
    long = long.normalized()
    across = long.cross(dorsal).normalized()
    return Matrix((across, long, across.cross(long))).transposed()


def signed_turn(before, after, axis):
    return math.atan2(axis.dot(before.cross(after)), before.dot(after))


def solve_arm(shoulder, target, guide, length_upper, length_fore):
    step = target - shoulder
    direction = step.normalized()
    minimum = math.sqrt(length_upper**2 + length_fore**2 +
                        2. * length_upper * length_fore * math.cos(ELBOW_LIMIT))
    distance = min(length_upper + length_fore - .006, max(minimum, step.length))
    reach = shoulder + direction * distance
    axis_length = (length_upper**2 - length_fore**2 + distance**2) / (2. * distance)
    bend_radius = math.sqrt(max(0., length_upper**2 - axis_length**2))
    circle_center = shoulder + direction * axis_length
    bend = (guide - direction * guide.dot(direction)).normalized()
    elbow = circle_center + bend * bend_radius
    if elbow.z < .048:
        projected_up = (UP - direction * direction.z).normalized()
        for factor in (.16, .33, .53, .75, 1.):
            elbow = circle_center + bend.lerp(projected_up, factor).normalized() * bend_radius
            if elbow.z >= .048:
                break
    return elbow, reach


def orient_arm(base, original, rest, shoulder, elbow, wrist, dorsal, plant, phase):
    upper_dir = (elbow - shoulder).normalized()
    fore_dir = (wrist - elbow).normalized()
    upper = rotate_into(original[0].slerp(base, phase), upper_dir)
    fore = rotate_into(upper @ rest[0].inverted() @ rest[1], fore_dir)
    natural = fore @ rest[1].inverted() @ rest[2]
    flat = Vector((fore_dir.x, fore_dir.y, .026)).normalized()
    palm_rotation = (frame_axes(flat, UP) @ frame_axes(LONG, dorsal).inverted()).to_quaternion()
    desired = original[2].slerp(palm_rotation, plant)

    # Repartir la pronación entre brazo y antebrazo antes de limitar la muñeca.
    share = signed_turn(natural @ dorsal, desired @ dorsal, fore_dir)
    share = max(math.radians(-32.), min(math.radians(32.), share))
    upper = Quaternion(upper_dir, share * .28) @ upper
    fore = Quaternion(fore_dir, share) @ fore
    natural = fore @ rest[1].inverted() @ rest[2]
    neutral_bend = (natural @ LONG).angle(fore_dir)
    distance = natural.rotation_difference(desired).angle
    if distance > math.pi:
        distance = 2. * math.pi - distance
    fraction = min(1., max(0., WRIST_LIMIT - neutral_bend) / max(.0001, distance))
    return upper, fore, natural.slerp(desired, fraction)


def action_values(action, slot, exempt=()):
    bag = action.layers[0].strips[0].channelbag(slot)
    return tuple((curve.data_path, curve.array_index, tuple(tuple(key.co) for key in curve.keyframe_points))
                 for curve in bag.fcurves if curve.data_path not in exempt)


def replace_arm(scene, rig, body, action):
    bones = rig.pose.bones
    rest = [bones[name].bone.matrix_local.copy() for name in ARM]
    rest_rot = [matrix.to_quaternion() for matrix in rest]
    a = (rest[1].translation - rest[0].translation).length
    b = (rest[2].translation - rest[1].translation).length
    hand_bone = bones[ARM[2]].bone
    fingers = bones["Índice.Base.R"].bone.head_local - bones["Medio.Base.R"].bone.head_local
    dorsal = rest_rot[2].inverted() @ (hand_bone.tail_local - hand_bone.head_local).cross(fingers).normalized()
    weights = collect_weights(body)
    skin_to_hand = rest[2].inverted() @ rig.matrix_world.inverted() @ body.matrix_world
    palm = [skin_to_hand @ body.data.vertices[i].co for i, row in enumerate(weights)
            if sum(row.get(name, 0.) for name in PALM_GROUPS) >= .77]
    assert len(palm) > 35

    first, last = (round(frame) for frame in action.frame_range)
    original = {}
    for frame in range(first, last + 1):
        scene.frame_set(frame)
        original[frame] = ([bones[name].matrix.to_quaternion() for name in ARM], bones[ARM[2]].head.copy())

    previous = {}
    for frame in range(first, last + 1):
        scene.frame_set(frame)
        shoulder_parent = bones[ARM[0]].parent.matrix.copy()
        base = shoulder_parent @ bones[ARM[0]].parent.bone.matrix_local.inverted() @ rest[0]
        shoulder = base.translation
        angles, position = original[frame]
        phase = smooth((frame - 6.) / 10.)
        plant = smooth((frame - 13.) / 6.)
        support = track(frame)
        position = position.copy()
        position.x -= .067 * smooth((frame - 3.) / 3.) * (1. - smooth((frame - 9.) / 5.))
        wrist = position.lerp(support, smooth((frame - 11.) / 5.))
        guide = Vector((-.99, .43, -.22)).lerp(Vector((-.94, .08, .22)), phase)
        for _ in range(5):
            elbow, reach = solve_arm(shoulder, wrist, guide, a, b)
            rotations = orient_arm(base.to_quaternion(), angles, rest_rot, shoulder, elbow, reach, dorsal, plant, phase)
            if plant > 0.:
                hand_low = min((rotations[2] @ point).z for point in palm)
                desired_z = position.z * (1. - plant) + (support.z - hand_low) * plant
                wrist.z += (desired_z - wrist.z) * .84
        elbow, reach = solve_arm(shoulder, wrist, guide, a, b)
        rotations = orient_arm(base.to_quaternion(), angles, rest_rot, shoulder, elbow, reach, dorsal, plant, phase)

        matrices = [Matrix.Translation(point) @ rotation.to_matrix().to_4x4()
                    for point, rotation in zip((shoulder, elbow, reach), rotations)]
        for i, name in enumerate(ARM):
            parent = shoulder_parent if i == 0 else matrices[i - 1]
            bone = bones[name]
            without_rotation = parent @ bone.parent.bone.matrix_local.inverted() @ rest[i]
            rotation = (without_rotation.to_quaternion().inverted() @ rotations[i]).normalized()
            if name in previous:
                rotation.make_compatible(previous[name])
            previous[name] = rotation.copy()
            bone.rotation_quaternion = rotation
            bone.keyframe_insert(data_path="rotation_quaternion", frame=frame, group=name)


def verify_motion(scene, rig, body, frames):
    weights = collect_weights(body)
    rest = [rig.matrix_world.inverted() @ body.matrix_world @ vertex.co for vertex in body.data.vertices]
    arm = {i for i, row in enumerate(weights) if rest[i].x < -.141 and
           sum(row.get(name, 0.) for name in set(ARM) | PALM_GROUPS) > .72}
    torso = {i for i, row in enumerate(weights) if sum(row.get(g, 0.) for g in ("Pecho", "Columna", "Cadera")) > .74}
    palm = {i for i in arm if sum(weights[i].get(name, 0.) for name in PALM_GROUPS) > .76}
    body.data.calc_loop_triangles()
    parts = [[tuple(triangle.vertices) for triangle in body.data.loop_triangles
              if all(i in region for i in triangle.vertices)] for region in (arm, torso)]
    flex_max, wrist_max, floor_min = 0., 0., 1.
    impacts, crossings = [], []
    for frame in frames:
        whole = math.floor(frame)
        scene.frame_set(whole, subframe=frame - whole)
        graph = bpy.context.evaluated_depsgraph_get()
        upper, fore, hand = [rig.evaluated_get(graph).pose.bones[name] for name in ARM]
        a = fore.head - upper.head
        b = hand.head - fore.head
        flex_max = max(flex_max, math.degrees(a.angle(b)))
        wrist_max = max(wrist_max, math.degrees(b.angle(hand.tail - hand.head)))
        obj = body.evaluated_get(graph)
        mesh = obj.to_mesh()
        points = [obj.matrix_world @ vertex.co for vertex in mesh.vertices]
        obj.to_mesh_clear()
        floor_min = min(floor_min, min(points[i].z for i in arm))
        if 20 <= frame <= 25:
            impacts.append(min(points[i].z for i in palm))
        first, second = (BVHTree.FromPolygons(points, triangles, all_triangles=True) for triangles in parts)
        overlap = first.overlap(second)
        if overlap:
            crossings.append((frame, len(overlap)))
    print(f"BRAZO VERIFICACIÓN codo {flex_max:.2f}°, muñeca {wrist_max:.2f}°, "
          f"altura mínima {floor_min:.4f} m, palma {min(impacts):.4f}–{max(impacts):.4f} m, "
          f"cruces con torso {crossings}", flush=True)
    assert flex_max <= 98. and wrist_max <= 45.
    assert floor_min >= -.004 and min(impacts) >= -.004 and max(impacts) <= .026
    assert not crossings, "La malla del brazo se cruza con el torso."


def export_review(scene, rig, filename):
    if bpy.context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    objects = [rig] + [obj for obj in scene.objects if obj.type == "MESH" and obj.visible_get() and not obj.hide_render and
                       any(mod.type == "ARMATURE" and mod.object == rig for mod in obj.modifiers)]
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        for mod in list(obj.modifiers):
            if mod.type != "ARMATURE":
                bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.context.view_layer.objects.active = rig
    rig.name = "NiloRig"
    bpy.ops.export_scene.fbx(filepath=str(filename), use_selection=True, object_types={"MESH", "ARMATURE"},
                             axis_forward="-Z", axis_up="Y", apply_scale_options="FBX_SCALE_UNITS",
                             use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=True,
                             bake_anim_use_nla_strips=False, bake_anim_use_all_actions=False,
                             bake_anim_simplify_factor=0., path_mode="COPY", embed_textures=True)


def create():
    folder = Path(sys.argv[sys.argv.index("--") + 1])
    folder.mkdir(parents=True, exist_ok=True)
    source = Path(bpy.data.filepath)
    backup = folder / "Nilo-Derrota_backup.blend"
    if not backup.exists():
        shutil.copy2(source, backup)
    scene = bpy.context.scene
    body = scene.objects["Nilo"]
    rig = next(obj for obj in scene.objects if obj.type == "ARMATURE" and obj.animation_data
               and obj.animation_data.action and obj.animation_data.action.name == ACTION)
    animation = rig.animation_data
    action, slot = animation.action, animation.action_slot
    paths = {rig.pose.bones[name].path_from_id("rotation_quaternion") for name in ARM}
    original_action = action_values(action, slot, paths)
    other_actions = {item.name: action_values(item, item.slots[0]) for item in bpy.data.actions
                     if item != action and len(item.slots) == 1}
    original_weights = collect_weights(body)
    body.data = body.data.copy()
    smooth_arm(body, rig)
    replace_arm(scene, rig, body, action)
    assert original_action == action_values(action, slot, paths)
    assert all(before == action_values(bpy.data.actions[name], bpy.data.actions[name].slots[0])
               for name, before in other_actions.items())
    changed = sum(a != b for a, b in zip(original_weights, collect_weights(body)))
    print(f"BRAZO CONSERVACIÓN {changed} vértices cambiados; {len(other_actions)} acciones intactas", flush=True)
    verify_motion(scene, rig, body, (frame * .5 for frame in range(2, 87)))

    bpy.context.window.workspace = bpy.data.workspaces["Layout"]
    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="POSE")
    bpy.ops.pose.select_all(action="DESELECT")
    scene.frame_set(20)
    bpy.ops.wm.save_as_mainfile(filepath=str(folder / "Nilo-Derrota-Brazo.blend"), compress=True, copy=True)
    if "--sin-fbx" not in sys.argv:
        export_review(scene, rig, folder / "Nilo-Derrota-Brazo.fbx")


if __name__ == "__main__":
    create()
