"""Corrige la entrada y la retirada de las manos en la acción de empujar piedra."""

import math
import runpy
import shutil
from pathlib import Path

import bpy
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

HERE = Path(__file__).resolve().parent
SOURCE = runpy.run_path(str(HERE / "Nilo-Empuje-Piedra.py"))
ACTION = SOURCE["ACTION"]
BONE_AXIS = SOURCE["BONE_AXIS"]
interpolate, ease, joint_guide, swing, make_basis, turn_about = (
    SOURCE[name] for name in ("interpolate", "ease", "joint_guide", "swing", "make_basis", "turn_about")
)

# Distancias desde el hombro, con el eje X hacia el exterior del brazo.
# Los valores del medio forman un arco separado del pecho al liberar la piedra.
READY = (
    (0, (.088, -.033, -.240)),
    (5, (.092, -.062, -.228)),
    (9, (.096, -.106, -.186)),
    (12, (.104, -.165, -.132)),
    (14, (.079, -.203, -.066)),
    (16, (.041, -.214, .014)),
)
RELEASE = (
    (33, (.083, -.123, -.056)),
    (36, (.108, -.108, -.103)),
    (40, (.104, -.085, -.178)),
    (45, (.084, -.058, -.230)),
    (51, (.088, -.038, -.239)),
)


def curves(action):
    return (curve for layer in action.layers for strip in layer.strips for bag in strip.channelbags
            for curve in bag.fcurves)


def fingerprint(action, revised_paths):
    return tuple((fc.data_path, fc.array_index, tuple(
        (tuple(k.co), k.interpolation, k.handle_left_type, k.handle_right_type)
        for k in fc.keyframe_points if fc.data_path not in revised_paths or 17 <= k.co.x <= 32))
        for fc in curves(action) if fc.data_path not in revised_paths or
        any(17 <= k.co.x <= 32 for k in fc.keyframe_points))


def sample(scene, rig):
    frames = {}
    for frame in range(1, 52):
        scene.frame_set(frame)
        bpy.context.view_layer.update()
        frames[frame] = {name: bone.matrix.copy() for name, bone in rig.pose.bones.items()}
    return frames


def revision_amount(side, frame):
    if frame < 17:
        return 1. - (ease(13, 17, frame) if side == "L" else ease(9, 16, frame))
    return ease(33 if side == "L" else 32, 37 if side == "L" else 36, frame)


def arm_pose(side, frame, source, rest, dorsal, blend):
    outward = 1 if side == "L" else -1
    upper, lower, hand = (part + "." + side for part in ("Brazo", "Antebrazo", "Mano"))
    clavicle = "Clavícula." + side
    shoulder, old_elbow, old_wrist = (source[name].translation for name in (upper, lower, hand))
    upper_len = (rest[lower].translation - rest[upper].translation).length
    lower_len = (rest[hand].translation - rest[lower].translation).length
    x, y, z = interpolate(READY if frame < 17 else RELEASE, frame if side == "L" else frame + 1.4)
    wrist_target = shoulder + Vector((outward * x, y - (.021 if side == "R" else 0.), z))
    target = old_wrist.lerp(wrist_target, blend)
    elbow_guide = (old_elbow - shoulder).normalized().lerp(Vector((outward*.79, .58, -.20)), blend)
    elbow, wrist = joint_guide(shoulder, target, upper_len, lower_len, elbow_guide)

    upper_base = source[clavicle] @ rest[clavicle].inverted() @ rest[upper]
    upper_rotation = swing(source[upper].to_quaternion().slerp(upper_base.to_quaternion(), blend), elbow - shoulder)
    lower_rotation = swing(source[lower].to_quaternion().slerp(
        upper_rotation @ rest[upper].to_quaternion().inverted() @ rest[lower].to_quaternion(), blend), wrist - elbow)
    fore_axis = (wrist - elbow).normalized()
    fingers = (fore_axis + Vector((outward * .06, -.21, -.21))).normalized()
    relaxed_hand = (make_basis(fingers, Vector((outward, -.27, 0.))) @ make_basis(BONE_AXIS, dorsal).inverted()).to_quaternion()
    hand_blend = blend * (1. - .70 * ease(11, 16, frame)) if frame < 17 else blend
    hand_rotation = source[hand].to_quaternion().slerp(relaxed_hand, hand_blend)
    neutral = lower_rotation @ rest[lower].to_quaternion().inverted() @ rest[hand].to_quaternion()
    twist = turn_about(neutral @ dorsal, hand_rotation @ dorsal, fore_axis)
    lower_rotation = Quaternion(fore_axis, max(-.54, min(.54, twist)) * blend) @ lower_rotation
    return (
        (upper, upper_base, shoulder, upper_rotation),
        (lower, Matrix.Translation(shoulder) @ upper_rotation.to_matrix().to_4x4() @ rest[upper].inverted() @ rest[lower], elbow, lower_rotation),
        (hand, Matrix.Translation(elbow) @ lower_rotation.to_matrix().to_4x4() @ rest[lower].inverted() @ rest[hand], wrist, hand_rotation),
    )


def rewrite(scene, rig, body, frames):
    arm_reference = SOURCE["Arms"](rig, body).rest
    sides = {side: arm_reference[side][4] for side in ("L", "R")}
    rest = {bone.name: bone.bone.matrix_local.copy() for bone in rig.pose.bones}
    bag = rig.animation_data.action.layers[0].strips[0].channelbag(rig.animation_data.action_slot)
    previous = {name: None for side in sides for name in (part + "." + side for part in ("Brazo", "Antebrazo", "Mano"))}
    for frame in range(1, 52):
        scene.frame_set(frame)
        for side, dorsal in sides.items():
            blend = revision_amount(side, frame)
            names = (part + "." + side for part in ("Brazo", "Antebrazo", "Mano"))
            if not blend:
                for name in names:
                    previous[name] = rig.pose.bones[name].rotation_quaternion.copy()
                continue
            for name, rest_pose, point, rotation in arm_pose(side, frame, frames[frame], rest, dorsal, blend):
                bone = rig.pose.bones[name]
                local = rest_pose.inverted() @ Matrix.Translation(point) @ rotation.to_matrix().to_4x4()
                location, quat, _ = local.decompose()
                reference = previous[name] or bone.rotation_quaternion
                quat.make_compatible(reference)
                previous[name] = quat.copy()
                bone.rotation_quaternion = quat
                bone.keyframe_insert(data_path="rotation_quaternion", frame=frame, group=name)
                if name.startswith("Mano."):
                    # Keep connection to the forearm. The hand target is solved by its parents.
                    assert location.length < .0001, (name, frame, location)
                    bone.location = (0., 0., 0.)
                    bone.keyframe_insert(data_path="location", frame=frame, group=name)
    for name in previous:
        bone = rig.pose.bones[name]
        for prop in ("location", "rotation_quaternion"):
            for fc in bag.fcurves:
                if fc.data_path != bone.path_from_id(prop):
                    continue
                for key in fc.keyframe_points:
                    if prop == "location" or revision_amount(name[-1], key.co.x):
                        key.interpolation = "BEZIER"
                        key.handle_left_type = key.handle_right_type = "AUTO_CLAMPED"
                fc.update()


def verify(scene, rig, body):
    group_names = {g.index: g.name for g in body.vertex_groups}
    weights = [{group_names[g.group]: g.weight for g in vertex.groups} for vertex in body.data.vertices]
    def weight(row, names):
        return sum(row.get(name, 0.) for name in names)
    torso_weight = [weight(row, ("Pecho", "Columna", "Cadera", "Mochila")) for row in weights]
    torso_faces = [tuple(poly.vertices) for poly in body.data.polygons if min(torso_weight[i] for i in poly.vertices) > .60]
    hand_points = {}
    for side in ("L", "R"):
        groups = {name for name in group_names.values() if name.endswith("." + side)
                  and name.startswith(("Mano.", "Índice.", "Medio."))}
        hand_points[side] = [i for i, row in enumerate(weights) if weight(row, groups) >= .65]
        assert len(hand_points[side]) > 100
        assert all(abs(sum(weights[i].values()) - 1.) < .001 for i in hand_points[side])
    depsgraph = bpy.context.evaluated_depsgraph_get()
    worst = {side: (0., 0) for side in hand_points}
    crossed = []
    stone = scene.objects["Piedra del claro · referencia"]
    rock = BVHTree.FromPolygons([v.co for v in stone.data.vertices], [tuple(p.vertices) for p in stone.data.polygons])
    rock_penetration = 0.
    for sample_index in range(103):
        frame = sample_index / 2
        scene.frame_set(int(frame), subframe=frame % 1)
        displayed = body.evaluated_get(depsgraph)
        mesh = displayed.to_mesh()
        world = displayed.matrix_world
        coordinates = [world @ vertex.co for vertex in mesh.vertices]
        torso = BVHTree.FromPolygons(coordinates, torso_faces)
        to_rock = stone.matrix_world.inverted()
        midline = rig.pose.bones["Cadera"].head.x
        for side, indices in hand_points.items():
            for i in indices:
                point = coordinates[i]
                hit, normal, _, distance = torso.find_nearest(point, .095)
                if hit is not None and (point - hit).dot(normal) < 0:
                    # The sweater is open along seams. Confirm a negative distance with opposing rays.
                    enclosing = all(torso.ray_cast(point, direction, .22)[0] is not None for direction in
                                    (Vector((1., 0., 0.)), Vector((-1., 0., 0.)),
                                     Vector((0., 1., 0.)), Vector((0., -1., 0.))))
                    if enclosing and distance > worst[side][0]:
                        worst[side] = distance, frame
                stone_point = to_rock @ point
                contact, normal, _, distance = rock.find_nearest(stone_point, .025)
                if contact is not None and (stone_point - contact).dot(normal) * normal.dot(contact) < 0:
                    rock_penetration = max(rock_penetration, distance)
            # The reach can converge near the center. Idle and recovery stay on their own side.
            if frame < 10 or frame > 36:
                sign = 1 if side == "L" else -1
                clearance = sign * (rig.pose.bones["Mano." + side].head.x - midline)
                if clearance < .025:
                    crossed.append((side, frame, round(clearance, 3)))
        displayed.to_mesh_clear()
    print("MANOS VERIFICADAS 103 muestras; penetración estimada torso", worst,
          "roca", round(rock_penetration, 4), "cruces laterales", crossed, flush=True)
    assert not crossed, crossed
    assert all(distance < .010 for distance, _ in worst.values()), worst
    assert rock_penetration < .009, rock_penetration


def main():
    scene = bpy.context.scene
    body = scene.objects["Nilo"]
    rig = next(obj for obj in scene.objects if obj.type == "ARMATURE" and obj.animation_data
               and obj.animation_data.action and obj.animation_data.action.name == ACTION)
    clip = rig.animation_data.action
    assert [m.type for m in body.modifiers] == ["ARMATURE"] and body.modifiers[0].object == rig
    assert not any(b.constraints for b in rig.pose.bones if b.name.startswith(("Brazo.", "Antebrazo.", "Mano.")))
    revised = {b.path_from_id(prop) for b in rig.pose.bones if b.name.startswith(("Brazo.", "Antebrazo.", "Mano."))
               for prop in ("rotation_quaternion", "location")}
    before = {action.name: fingerprint(action, revised if action == clip else ()) for action in bpy.data.actions}
    file = Path(bpy.data.filepath)
    assert file.name == "Nilo-Empuje-Piedra.blend"
    rewrite(scene, rig, body, sample(scene, rig))
    assert all(fingerprint(action, revised if action == clip else ()) == before[action.name] for action in bpy.data.actions)
    verify(scene, rig, body)
    scene.frame_set(42)
    backup = file.with_name(file.stem + "_backup.blend")
    if not backup.exists():
        shutil.copy2(file, backup)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(file), compress=True)
    print("MANOS GUARDADAS", file, "acciones adicionales preservadas", len(before) - 1, flush=True)


if __name__ == "__main__":
    main()
