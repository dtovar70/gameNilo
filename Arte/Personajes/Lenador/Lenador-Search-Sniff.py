"""Crea Search_Sniff como acción independiente a 24 fps desde el archivo de tala."""

import math
import runpy
from pathlib import Path

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree


SOURCE = "Lenador-Trellis-Chop-Tree-Anticipacion.blend"
OUTPUT = "Lenador-Trellis-Search-Sniff.blend"
ACTION = "Search_Sniff"
END = 120
STARE_START, STARE_END = 60, 110
NOSE_PEAKS = (43, 48, 54)
RIG = "Leñador · esqueleto"
BODY = "Leñador · malla depurada"
AXE = "Hacha · colocada para revisar el agarre"
FORWARD = Vector((0., -1., 0.))

# Grados respecto a la dirección neutra. Los intervalos con el mismo ángulo son pausas.
LOOK = (
    (1, -9), (9, -4), (20, -38), (24, -38), (34, 39), (38, 39),
    (42, 27), (49, 23), (55, 26), (STARE_START, 31), (STARE_END, 31),
    (113, 29), (END, -28),
)
SNIFF = (
    (1, 0.), (39, 0.), (41, -.16), (43, 1.), (45, .06), (46, -.04),
    (48, .73), (50, .0), (52, -.12), (54, 1.19), (56, .22), (59, 0.), (END, 0.),
)
SEARCH_LEAN = ((1, 0.), (37, 0.), (42, .7), (53, 1.), (STARE_START, .72),
               (STARE_END, .72), (END, .1))


def pose_at(frame, gait, rig, rest, local, soles):
    ease = gait["ease"]
    smooth = gait["soft_keys"]
    stop = 1. - ease(1, 9, frame)
    step = 1. - ease(1, 7, frame)
    gaze = smooth(LOOK, frame)
    inhale = smooth(SNIFF, frame)
    lean = smooth(SEARCH_LEAN, frame)
    turn = ease(STARE_END, END, frame)
    settle = ease(54, STARE_START, frame)
    torso_yaw = .14*gaze - 8.*turn
    neck_yaw = .27*gaze + 3.*turn
    head_yaw = gaze - torso_yaw - neck_yaw
    chest_pitch = 1.7 + 5.1*lean - 2.5*stop
    # La nariz sube después del ligero avance del pecho.
    angles = {
        "hips": (1.4 + 1.8*stop + 1.2*lean, -3.0*turn, 2.8 + 2.1*stop),
        "spine": (2.9 + 2.2*lean, .25*torso_yaw, 1.15 + .9*stop),
        "chest": (chest_pitch, .75*torso_yaw+3.0*turn, -.45 + 2.0*stop),
        "neck": (-3.4 - 6.8*inhale + 1.2*settle, neck_yaw, -1.3 + .028*gaze),
        "head": (-4.9 - 9.7*inhale + 4.9*settle, head_yaw, -3.3 - .026*gaze),
        "jaw": (.15 + 2.4*max(0., inhale), 0., 0.),
        "shoulder.R": (.8 - 2.1*stop, -1.8, .85),
        "upper_arm.R": (3.2 - 8.0*stop - 2.0*lean, -1.0, -6.5),
        "forearm.R": (-3.9 - 3.2*stop, 1.7, -1.1),
        "hand.R": (-.9 + 1.9*stop, 1.7, -.3),
        "shoulder.L": (1.75 + 1.2*stop, 1.1, 1.6),
        "upper_arm.L": (-1.8 + 5.2*stop, 1.2 + .9*turn, 1.35),
        "forearm.L": (-5.3 + 1.75*stop, .95, 1.1),
        "hand.L": (-.75, 1.4, -1.45),
    }
    # La prótesis fija el apoyo. El pie sano completa el último paso antes de la búsqueda.
    tracks = {
        "L": (-.094 + .062*step, .018, .043*step, 8.*step, -4., 1.-step),
        "R": (.070, -.021, 0., 0., 6., 1.),
    }
    pelvis = Vector((-.035 + .025*stop + .014*turn,
                     .019 + .042*stop - .019*lean, .023 + .025*stop - .017*lean))
    return gait["frame_pose"](frame, rig, rest, local, soles, angles=angles,
                              tracks=tracks, pelvis_shift=pelvis)


def write_action(rig, poses):
    action = bpy.data.actions.new(ACTION)
    action.use_fake_user = True
    animation = rig.animation_data
    animation.action = action
    animation.action_slot = action.slots.new("OBJECT", rig.name)
    bag = action.layers.new("Búsqueda en el bosque").strips.new(type="KEYFRAME").channelbags.new(animation.action_slot)
    previous_angles = {}
    channels = {}
    for frame, (rotations, location, _, _) in poses.items():
        for name, rotation in rotations.items():
            angles = (rotation.to_euler("XYZ", previous_angles[name]) if name in previous_angles
                      else rotation.to_euler("XYZ"))
            previous_angles[name] = angles
            channels.setdefault((name, "rotation_euler"), []).append((frame, angles))
        channels.setdefault(("hips", "location"), []).append((frame, location))

    noise_strength = {"head": .012, "hand.L": .013, "hand.R": .008}
    for (name, property_name), keys in channels.items():
        path = rig.pose.bones[name].path_from_id(property_name)
        for axis in range(3):
            curve = bag.fcurves.new(path, index=axis, group_name=name)
            coordinates = [n for frame, value in keys for n in (frame, value[axis])]
            curve.keyframe_points.add(len(keys))
            curve.keyframe_points.foreach_set("co", coordinates)
            for key in curve.keyframe_points:
                key.interpolation = "BEZIER"
                key.handle_left_type = key.handle_right_type = "AUTO_CLAMPED"
            if name in noise_strength:
                for start, end in ((1, STARE_START), (STARE_END, END)):
                    noise = curve.modifiers.new("NOISE")
                    noise.blend_type = "ADD"
                    noise.strength = noise_strength[name]
                    noise.scale = 6.5 + 1.7*axis
                    noise.offset = 13.1 + 2.4*axis + (5.3 if name == "hand.R" else 0.)
                    noise.use_restricted_range = True
                    noise.frame_start, noise.frame_end = start, end
                    noise.blend_in, noise.blend_out = 3.0, 4.0
            curve.update()

    action.use_frame_range = True
    action.frame_start, action.frame_end = 1, END
    action["Cadencia"] = f"{END} fotogramas a 24 fps"
    action["Escala de hacha en tala"] = 1.
    for label, frame in (("Se detiene", 9), ("Primera mirada", 20), ("Segunda mirada", 34),
                         ("Olfatea 1", 43), ("Olfatea 2", 48), ("Olfatea 3", 54),
                         ("Ve a Nilo", STARE_START), ("Inicia el giro", STARE_END+1)):
        action.pose_markers.new(label).frame = frame
    return action, bag


def check_motion(scene, rig, body, axe, action, bag):
    def rotation(bone_name):
        bone = rig.pose.bones[bone_name]
        return bone.matrix.to_quaternion() @ bone.bone.matrix_local.to_quaternion().inverted()

    mesh = body.data
    mesh.calc_loop_triangles()
    grip_group = body.vertex_groups["hand.R"].index
    grip_vertices = {v.index for v in mesh.vertices if any(g.group == grip_group and g.weight > .55 for g in v.groups)}
    triangles = [tuple(tri.vertices) for tri in mesh.loop_triangles if grip_vertices.isdisjoint(tri.vertices)]
    parts = [obj for obj in axe.children if obj.type == "MESH"]
    axe_faces = {obj.name: [tuple(poly.vertices) for poly in obj.data.polygons] for obj in parts}
    floor_z = scene.objects["Suelo neutro de revisión"].matrix_world.translation.z
    sockets = {}
    planted = {}
    gazes = {}
    wrists = []
    clearances = []
    overlaps = []

    frames = sorted(set(range(1, END+1, 2)) |
                    {20, 34, 41, 45, 46, 50, 52, 56, STARE_START, STARE_END, END, *NOSE_PEAKS})
    for frame in frames:
        scene.frame_set(frame)
        graph = bpy.context.evaluated_depsgraph_get()
        bone = rig.pose.bones["hand.R"]
        forearm = rig.pose.bones["forearm.R"]
        wrists.append(math.degrees((bone.tail-bone.head).angle(forearm.tail-forearm.head)))
        assert abs(axe.evaluated_get(graph).scale.x / scene.objects["Hacha original_backup"].scale.x - 1.) < .0001
        if frame == 1:
            sockets["axe"] = bone.matrix.inverted() @ axe.matrix_world
        relative = bone.matrix.inverted() @ axe.matrix_world
        assert max(abs(relative[row][col]-sockets["axe"][row][col]) for row in range(4) for col in range(4)) < .00002

        look = rotation("head") @ FORWARD
        gazes[frame] = (math.degrees(math.atan2(look.x, -look.y)), math.degrees(math.asin(look.z)))
        if frame >= 7:
            planted[frame] = [rig.pose.bones["foot."+side].head.copy() for side in ("L", "R")]
        posed = body.evaluated_get(graph)
        figure = BVHTree.FromPolygons([posed.matrix_world @ vert.co for vert in posed.data.vertices], triangles,
                                       all_triangles=True)
        for part in parts:
            transform = part.evaluated_get(graph).matrix_world
            points = [transform @ vert.co for vert in part.data.vertices]
            tool = BVHTree.FromPolygons(points, axe_faces[part.name])
            if figure.overlap(tool):
                overlaps.append((frame, part.name))
            clearances.append(min(p.z for p in points) - floor_z)

    assert -45. <= gazes[20][0] <= -30. and 30. <= gazes[34][0] <= 45., gazes
    for before, peak, after in ((41, 43, 45), (46, 48, 50), (52, 54, 56)):
        assert gazes[peak][1] - max(gazes[before][1], gazes[after][1]) >= 7., (before, peak, after)
    hold = max(abs(curve.evaluate(STARE_START)-curve.evaluate(frame))
               for curve in bag.fcurves for frame in range(STARE_START, STARE_END+1))
    assert hold < .00002, hold
    drift = max((v[i]-planted[7][i]).length for v in planted.values() for i in range(2))
    assert drift < .001 and max(wrists) < 35. and min(clearances) > .025, (drift, max(wrists), min(clearances))
    assert not overlaps, overlaps[:25]
    assert tuple(action.frame_range) == (1., float(END))
    return dict(scans_degrees=[round(gazes[20][0], 1), round(gazes[34][0], 1)],
                sniff_peaks=list(NOSE_PEAKS), still_seconds=round((STARE_END-STARE_START)/24, 2),
                sole_drift_mm=round(drift*1000, 2), max_wrist_degrees=round(max(wrists), 1),
                axe_floor_clearance_mm=round(min(clearances)*1000))


def create():
    source = Path(bpy.data.filepath)
    destination = source.with_name(OUTPUT)
    assert source.name == SOURCE and not destination.exists() and ACTION not in bpy.data.actions
    scene = bpy.context.scene
    window = bpy.context.window
    rig, body, axe = (scene.objects[name] for name in (RIG, BODY, AXE))
    assert scene.render.fps / scene.render.fps_base == 24
    assert axe.parent == rig and axe.parent_bone == "hand.R"
    assert all(bone.rotation_mode == "XYZ" for bone in rig.pose.bones)
    gait = runpy.run_path(str(source.with_name("Lenador-Walk-Cojera.py")), run_name="lenador_locomotion")
    rest = {bone.name: bone.matrix_local.copy() for bone in rig.data.bones}
    local = {bone.name: rest[bone.parent.name].inverted()@rest[bone.name]
             for bone in rig.data.bones if bone.parent}
    soles = {side: gait["sole_probes"](body, rig, "foot."+side) for side in ("L", "R")}
    poses = {frame: pose_at(frame, gait, rig, rest, local, soles) for frame in range(1, END+1)}
    old_hashes = {action.name: bytes(action.deep_hash) for action in bpy.data.actions}
    old_action = rig.animation_data.action
    old_slot = rig.animation_data.action_slot
    old_frame = scene.frame_current
    if window.screen.is_animation_playing:
        bpy.ops.screen.animation_cancel(restore_frame=False)

    try:
        action, bag = write_action(rig, poses)
        report = check_motion(scene, rig, body, axe, action, bag)
        assert all(bytes(bpy.data.actions[name].deep_hash) == value for name, value in old_hashes.items())
    except Exception:
        rig.animation_data.action = old_action
        rig.animation_data.action_slot = old_slot
        scene.frame_set(old_frame)
        action = bpy.data.actions.get(ACTION)
        if action:
            bpy.data.actions.remove(action)
        raise

    scene.frame_start = scene.frame_preview_start = 1
    scene.frame_end = scene.frame_preview_end = END
    scene.use_preview_range = True
    scene.frame_set(STARE_START)
    assert window.workspace.name == "Layout" and bpy.context.mode == "POSE"
    bpy.ops.wm.save_as_mainfile(filepath=str(destination), compress=True)
    return dict(file=bpy.data.filepath, action=ACTION, frame_range=[1, END], fps=24, **report)


result = create()
