"""Enlaza la búsqueda y la caminata coja con la caída de una farola encendida."""
import math
import runpy
from pathlib import Path

import bpy
from bpy_extras.anim_utils import action_get_channelbag_for_slot
from mathutils import Euler, Matrix, Quaternion, Vector

SOURCE = "Lenador-Trellis-Search-Sniff.blend"
OUTPUT = "Lenador-Trellis-Turn-Leave-DropLamp.blend"
ACTION = "Turn_Leave_DropLamp"
RIG = "Leñador · esqueleto"
BODY = "Leñador · malla depurada"
AXE = "Hacha · colocada para revisar el agarre"
LAMP = "Lampara"
FRAMES = 120
PACE_START = 43
RELEASE = 53
SETTLED = 76
YAW = -132.
Z = Vector((0, 0, 1))
Y = Vector((0, 1, 0))
LEFT_GRIP = Vector((-.017, .294, -.009))
HIP_PATH = (
    (1, 0., 0.), (9, -.045, .028), (19, -.21, .063), (23, -.303, .043),
    (32, -.371, .066), (37, -.511, .150), (43, -.70, .27),
)
TURN = ((1, 0.), (8, -7.), (19, -55.), (23, -72.), (32, -100.), (43, YAW))


def yaw(angle):
    return Quaternion(Z, math.radians(angle))


def channels_of(action):
    bag = action_get_channelbag_for_slot(action, action.slots[0])
    return {(curve.data_path, curve.array_index): curve for curve in bag.fcurves}


def read_pose(curves, rig, frame):
    rotations = {}
    for bone in rig.pose.bones:
        path = bone.path_from_id("rotation_euler")
        if (path, 0) in curves:
            angles = [curves[path, i].evaluate(frame) for i in range(3)]
            rotations[bone.name] = Euler(angles, "XYZ").to_quaternion()
        else:
            rotations[bone.name] = Quaternion()
    path = rig.pose.bones["hips"].path_from_id("location")
    return rotations, Vector([curves[path, i].evaluate(frame) for i in range(3)])


def forward_kinematics(rig, rest, local, root, pose, gait):
    rotations, pelvis = pose
    result = {"root": root}
    for bone in rig.data.bones:
        if bone.parent:
            name = bone.name
            result[name] = gait["compose"](result[bone.parent.name], local[name], rotations[name],
                                           pelvis if name == "hips" else None)
    return result


def root_delta(heading, offset, origin):
    return Matrix.Translation(origin + offset) @ yaw(heading).to_matrix().to_4x4() @ Matrix.Translation(-origin)


def foot_path(side, frame, first, last, pivot, gait):
    begin, end = first[side], last[side]
    if side == "R":
        weight = gait["ease"](23, 32, frame)
        return begin.translation.lerp(end.translation, weight) + Z*.018*math.sin(math.pi*weight), \
            begin.to_quaternion().slerp(end.to_quaternion(), weight)
    if frame <= 24:
        weight = gait["ease"](9, 23, frame)
        return begin.translation.lerp(pivot.translation, weight) + Z*.118*math.sin(math.pi*weight), \
            begin.to_quaternion().slerp(pivot.to_quaternion(), weight)
    weight = gait["ease"](29, PACE_START, frame)
    return pivot.translation.lerp(end.translation, weight) + Z*.134*math.sin(math.pi*weight), \
        pivot.to_quaternion().slerp(end.to_quaternion(), weight)


def sole_level(ankle, orientation, rest_q, probes, floor):
    rotation = orientation @ rest_q.inverted()
    lowest = min((rotation @ point).z for point in probes)
    ankle.z = max(ankle.z, floor - lowest)


def plant_turn_feet(rig, rest, local, pose, goals, gait):
    rotations, hip_local = pose
    hip_basis = rest["root"] @ local["hips"]
    hip = gait["compose"](rest["root"], local["hips"], rotations["hips"], hip_local)
    lower_by = 0.
    for side, (ankle, _) in goals.items():
        upper, lower = rig.data.bones["thigh."+side], rig.data.bones["shin."+side]
        leg_span = (hip @ local[upper.name]).translation - ankle
        ceiling = math.sqrt(max(.0001, (upper.length+lower.length-.007)**2 - leg_span.xy.length_squared))
        lower_by = max(lower_by, leg_span.z-ceiling)
    hip_local -= hip_basis.to_3x3().inverted() @ (Z*lower_by)
    hip = gait["compose"](rest["root"], local["hips"], rotations["hips"], hip_local)
    for side, (ankle, orientation) in goals.items():
        thigh, shin, foot = "thigh."+side, "shin."+side, "foot."+side
        basis = hip @ local[thigh]
        knee, _ = gait["knee_from_targets"](basis.translation, ankle, rig.data.bones[thigh].length,
                                            rig.data.bones[shin].length, side)
        rotations[thigh] = gait["aim_local"](basis, knee)
        basis = basis @ rotations[thigh].to_matrix().to_4x4() @ local[shin]
        rotations[shin] = gait["aim_local"](basis, ankle)
        basis = basis @ rotations[shin].to_matrix().to_4x4() @ local[foot]
        rotations[foot] = basis.to_quaternion().inverted() @ orientation


def staged_motion(rig, body, gait):
    rest = {bone.name: bone.matrix_local.copy() for bone in rig.data.bones}
    local = {bone.name: rest[bone.parent.name].inverted() @ rest[bone.name]
             for bone in rig.data.bones if bone.parent}
    origin = rest["root"].translation
    soles = {s: gait["sole_probes"](body, rig, "foot."+s)[1] for s in ("L", "R")}
    walking = channels_of(bpy.data.actions["Walk_Cojera"])
    searching = channels_of(bpy.data.actions["Search_Sniff"])
    first_pose = read_pose(searching, rig, 120)
    walk_pose = read_pose(walking, rig, 1)
    first = forward_kinematics(rig, rest, local, rest["root"], first_pose, gait)
    displacement = Vector((HIP_PATH[-1][1], HIP_PATH[-1][2], 0.))
    walk_start = root_delta(YAW, displacement, origin)
    last = forward_kinematics(rig, rest, local, walk_start @ rest["root"], walk_pose, gait)
    first_feet, last_feet = ({side: data["foot."+side] for side in ("L", "R")} for data in (first, last))
    pivot = (yaw(-74.) @ rest["foot.L"].to_quaternion()).to_matrix().to_4x4()
    pivot.translation = Vector((-.298, .036, first_feet["L"].translation.z))
    motion, matrices = {}, {}

    for frame in range(1, FRAMES+1):
        if frame < PACE_START:
            heading = gait["soft_keys"](TURN, frame)
            offset = Vector(tuple(gait["soft_keys"]([(row[0], row[i]) for row in HIP_PATH], frame)
                                  for i in (1,2)) + (0.,))
            world = root_delta(heading, offset, origin)
            weight = gait["ease"](1, PACE_START, frame)
            rotations = {name: q.slerp(walk_pose[0][name], weight) for name, q in first_pose[0].items()}
            pelvis = first_pose[1].lerp(walk_pose[1], weight)
            if frame > 1:
                pelvis += rest["hips"].to_3x3().inverted() @ Vector((0., 0., -.018*math.sin(math.pi*weight)))
                goals = {}
                inverse, undo = world.inverted(), world.to_quaternion().inverted()
                for side in ("L", "R"):
                    ankle, orientation = foot_path(side, frame, first_feet, last_feet, pivot, gait)
                    sole_level(ankle, orientation, rest["foot."+side].to_quaternion(), soles[side], .002)
                    goals[side] = (inverse @ ankle, undo @ orientation)
                plant_turn_feet(rig, rest, local, (rotations, pelvis), goals, gait)
        else:
            step_time = (frame-PACE_START)*.82
            world = Matrix.Translation(yaw(YAW) @ Vector((0, -gait["BELT"]*step_time, 0))) @ walk_start
            rotations, pelvis = read_pose(walking, rig, 1+step_time % gait["PERIOD"])

        # Abre un poco la mano portadora hacia fuera al soltar y retoma su balanceo con retraso.
        release_gesture = gait["ease"](44, RELEASE, frame)*(1.-gait["ease"](RELEASE, 67, frame))
        for name, angle in (("upper_arm.L", -7.5), ("forearm.L", -2.5)):
            rotations[name] = gait["local_turn"]((0., 0., angle*release_gesture), rest[name]) @ rotations[name]

        posed_root = world @ rest["root"]
        root_local = rest["root"].inverted() @ posed_root
        rotations["root"] = root_local.to_quaternion()
        motion[frame] = (rotations, pelvis, root_local.translation.copy())
        matrices[frame] = forward_kinematics(rig, rest, local, posed_root, (rotations, pelvis), gait)
    return motion, matrices


def material(name, color, metallic=0., roughness=.55, glow=0., glass=0.):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1.)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    shader = nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*color, 1.)
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Transmission Weight"].default_value = glass
    shader.inputs["Emission Color"].default_value = (*color, 1.)
    shader.inputs["Emission Strength"].default_value = glow
    if metallic:
        noise = nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 37.
        bump = nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = .2
        bump.inputs["Distance"].default_value = .0014
        mat.node_tree.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        mat.node_tree.links.new(bump.outputs["Normal"], shader.inputs["Normal"])
    return mat


def model_lamp(scene):
    collection = bpy.data.collections.new("08 · Farola del leñador")
    scene.collection.children.link(collection)
    lamp = bpy.data.objects.new(LAMP, None)
    collection.objects.link(lamp)
    lamp.empty_display_size = .1
    lamp.rotation_mode = "XYZ"
    iron = material("Farola · hierro envejecido", (.058, .046, .033), .67, .53)
    brass = material("Farola · latón gastado", (.26, .146, .063), .57, .42)
    amber = material("Farola · vidrio ámbar ahumado", (.82, .29, .049), roughness=.23, glow=.68, glass=.7)
    wick = material("Farola · llama detrás del vidrio", (1., .34, .045), roughness=.35, glow=5.)

    def lathe(name, profile, mat, sectors=32):
        vertices = [(r*math.cos(math.tau*i/sectors), r*math.sin(math.tau*i/sectors), z)
                    for r, z in profile for i in range(sectors)]
        faces = [(j*sectors+i, j*sectors+(i+1)%sectors, (j+1)*sectors+(i+1)%sectors, (j+1)*sectors+i)
                 for j in range(len(profile)-1) for i in range(sectors)]
        faces.extend((tuple(reversed(range(sectors))),
                      tuple(range((len(profile)-1)*sectors, len(profile)*sectors))))
        data = bpy.data.meshes.new(name)
        data.from_pydata(vertices, [], faces)
        data.update()
        obj = bpy.data.objects.new(name, data)
        collection.objects.link(obj)
        obj.parent = lamp
        data.materials.append(mat)
        for face in data.polygons:
            face.use_smooth = len(face.vertices) == 4
        return obj

    def tube(name, points, radius, mat):
        data = bpy.data.curves.new(name, "CURVE")
        data.dimensions = "3D"
        data.bevel_depth = radius
        data.bevel_resolution = 3
        data.use_fill_caps = True
        spline = data.splines.new("BEZIER")
        spline.bezier_points.add(len(points)-1)
        for key, position in zip(spline.bezier_points, points):
            key.co = position
            key.handle_left_type = key.handle_right_type = "AUTO"
        data.materials.append(mat)
        obj = bpy.data.objects.new(name, data)
        collection.objects.link(obj)
        obj.parent = lamp
        return obj

    lathe("Farola · depósito y base", ((.078,-.42),(.107,-.416),(.112,-.400),(.105,-.374),
                                      (.094,-.365),(.097,-.343)), iron)
    lathe("Farola · aro inferior", ((.099,-.366),(.109,-.360),(.108,-.350),(.097,-.345)), brass)
    lathe("Farola · cristal curvado", ((.065,-.35),(.079,-.314),(.083,-.272),(.071,-.219),
                                      (.055,-.183)), amber)
    lathe("Farola · cuerpo de la llama", ((.006,-.327),(.022,-.306),(.018,-.274),(.004,-.25)), wick, 20)
    lathe("Farola · sombrerete", ((.075,-.199),(.095,-.188),(.091,-.170),(.066,-.147),
                                  (.042,-.142),(.044,-.121),(.031,-.112)), iron)
    lathe("Farola · aro superior", ((.075,-.195),(.095,-.193),(.097,-.181),(.084,-.174)), brass)
    for i in range(4):
        angle = math.tau*i/4 + .37
        tube(f"Farola · protector {i+1}", [(rad*math.cos(angle),rad*math.sin(angle),height)
             for rad,height in ((.089,-.359),(.101,-.31),(.103,-.258),(.088,-.204),(.075,-.18))], .007, iron)
    tube("Farola · asa flexible", ((-.071,0,-.174),(-.095,0,-.082),(-.059,0,-.014),
                                  (0,0,0),(.059,0,-.014),(.095,0,-.082),(.071,0,-.174)), .008, brass)
    light_data = bpy.data.lights.new("Farola · luz cálida", "POINT")
    light_data.color = (1., .44, .14)
    light_data.energy = 17.
    light_data.shadow_soft_size = .098
    light = bpy.data.objects.new("Farola · luz cálida", light_data)
    collection.objects.link(light)
    light.parent = lamp
    light.location.z = -.284
    return collection, lamp, light


def lamp_points(lamp):
    graph = bpy.context.evaluated_depsgraph_get()
    points = []
    for child in lamp.children:
        if child.type not in {"MESH", "CURVE"}:
            continue
        evaluated = child.evaluated_get(graph)
        mesh = evaluated.to_mesh()
        points.extend(child.matrix_local @ vertex.co for vertex in mesh.vertices)
        evaluated.to_mesh_clear()
    return points


def create_channels(bag, owner_path, group, samples, *, discrete=False):
    for axis in range(len(samples[0][1])):
        curve = bag.fcurves.new(owner_path, index=axis, group_name=group)
        curve.keyframe_points.add(len(samples))
        curve.keyframe_points.foreach_set("co", [n for f, values in samples for n in (f, values[axis])])
        for key in curve.keyframe_points:
            key.interpolation = "CONSTANT" if discrete else "BEZIER"
            if not discrete:
                key.handle_left_type = key.handle_right_type = "AUTO_CLAMPED"
        curve.update()


def write_rig(action, strip, rig, motion):
    state = rig.animation_data
    state.action = action
    state.action_slot = action.slots.new("OBJECT", rig.name)
    bag = strip.channelbags.new(state.action_slot)
    for bone in rig.pose.bones:
        samples = []
        for frame, (rotations, _, _) in motion.items():
            q = rotations[bone.name]
            euler = q.to_euler("XYZ", samples[-1][1]) if samples else q.to_euler("XYZ")
            samples.append((frame, euler))
        create_channels(bag, bone.path_from_id("rotation_euler"), bone.name, samples)
    for name, index in (("hips", 1), ("root", 2)):
        bone = rig.pose.bones[name]
        create_channels(bag, bone.path_from_id("location"), name,
                        [(frame, pose[index]) for frame, pose in motion.items()])
    return bag


def animate_lamp(action, strip, lamp, rig, points, poses, floor, gait):
    constraint = lamp.constraints.new("CHILD_OF")
    constraint.name = "Agarre izquierdo hasta soltar"
    constraint.target, constraint.subtarget = rig, "hand.L"
    constraint.inverse_matrix = Matrix.Identity(4)
    release_hand = poses[RELEASE]["hand.L"]
    departing = yaw(YAW) @ Vector((1., .32, 0))
    spin_axis = departing.cross(Z).normalized()
    lamp_motion = {}
    contact = None
    rotation = yaw(YAW)
    contact_angle = 0.
    for frame in range(1, RELEASE+1):
        hand = poses[frame]["hand.L"]
        sway = math.sin(frame*.24)*3.9
        tilt = Quaternion(spin_axis, math.radians(sway))
        orientation = tilt @ yaw(gait["soft_keys"](TURN, min(frame, PACE_START)))
        position = hand @ LEFT_GRIP
        world = Matrix.Translation(position) @ orientation.to_matrix().to_4x4()
        if frame < RELEASE:
            lamp_motion[frame] = hand.inverted() @ world
        else:
            lamp_motion[frame] = world
            rotation = orientation
    origin = release_hand @ LEFT_GRIP
    for frame in range(RELEASE+1, FRAMES+1):
        elapsed = (frame-RELEASE)/24.
        if contact is None:
            angle = math.radians(99.*elapsed)
            orientation = Quaternion(spin_axis, angle) @ rotation
            bottom = min((orientation @ p).z for p in points)
            altitude = origin.z - .16*elapsed - 4.905*elapsed**2
            travel = .43*elapsed
            if altitude+bottom <= floor:
                contact = frame
                contact_angle = angle
                altitude = floor - bottom + .004
        else:
            t = min(1., (frame-contact)/(SETTLED-contact))
            angle = contact_angle + (math.radians(87.)-contact_angle)*gait["ease"](0, 1, t)
            orientation = Quaternion(spin_axis, angle) @ rotation
            bottom = min((orientation @ p).z for p in points)
            bounce = .045*math.sin(math.pi*min(1., t*2.1))*(1.-t)**2
            spread = (contact-RELEASE)/24.
            travel = .43*spread + .106*gait["ease"](0, 1, t)
            altitude = floor - bottom + bounce + .004*(1.-t)
        position = origin + departing*travel
        position.z = altitude
        lamp_motion[frame] = Matrix.Translation(position) @ orientation.to_matrix().to_4x4()

    state = lamp.animation_data_create()
    state.action = action
    state.action_slot = action.slots.new("OBJECT", lamp.name)
    bag = strip.channelbags.new(state.action_slot)
    # Dos tramos de F-Curves comparten un cambio de espacio sin interpolar a través del salto.
    locations, angles = [], []
    for frame, matrix in lamp_motion.items():
        location, quat, _ = matrix.decompose()
        angle = quat.to_euler("XYZ", angles[-1][1]) if angles and frame != RELEASE else quat.to_euler("XYZ")
        locations.append((frame, location))
        angles.append((frame, angle))
    create_channels(bag, "location", "Caída y reposo de la farola", locations)
    create_channels(bag, "rotation_euler", "Caída y reposo de la farola", angles)
    for curve in bag.fcurves:
        curve.keyframe_points[RELEASE-2].interpolation = "CONSTANT"
    create_channels(bag, constraint.path_from_id("influence"), "Sujeción a la mano izquierda",
                    [(1, (1.,)), (RELEASE-1, (1.,)), (RELEASE, (0.,)), (FRAMES, (0.,))], discrete=True)
    return contact


def verify(scene, rig, lamp, light, points, poses, floor, contact):
    assert RELEASE < contact < SETTLED
    assert scene.objects[AXE].parent_bone == "hand.R"
    grips, positions, floors = {}, {}, {}
    for frame in (1, 9, 23, 32, 43, RELEASE-2, RELEASE-1, RELEASE, RELEASE+1, contact, SETTLED, 95, FRAMES):
        scene.frame_set(frame)
        hand = rig.pose.bones["hand.L"].matrix
        matrix = lamp.matrix_world.copy()
        positions[frame] = matrix.translation.copy()
        floors[frame] = min((matrix @ p).z for p in points)
        if frame <= RELEASE:
            grips[frame] = (matrix.translation - hand @ LEFT_GRIP).length
        if frame >= SETTLED:
            assert light.data.energy > 0.
        for bone in ("foot.L", "foot.R"):
            assert (rig.pose.bones[bone].head - poses[frame][bone].translation).length < .001
    assert max(grips.values()) < .002, grips
    assert min(floors.values()) > floor-.006, floors
    assert (positions[RELEASE]-positions[RELEASE-1]).length < .17
    assert (positions[FRAMES]-positions[SETTLED]).length < .0001
    travel = (poses[FRAMES]["root"].translation - poses[PACE_START]["root"].translation).length
    return dict(release=RELEASE, contact=contact, settled=SETTLED, walk_m=round(travel,2),
                max_grip_error_mm=round(max(grips.values())*1000,2))


def create():
    source = Path(bpy.data.filepath)
    output = source.with_name(OUTPUT)
    assert source.name == SOURCE and not output.exists() and ACTION not in bpy.data.actions
    assert LAMP not in bpy.data.objects
    scene, window = bpy.context.scene, bpy.context.window
    assert scene.render.fps / scene.render.fps_base == 24
    rig, body = scene.objects[RIG], scene.objects[BODY]
    floor = min(v[2] for v in scene.objects["Suelo neutro de revisión"].bound_box)
    gait = runpy.run_path(str(source.with_name("Lenador-Walk-Cojera.py")), run_name="lenador_locomotion")
    motion, poses = staged_motion(rig, body, gait)

    if window.screen.is_animation_playing:
        bpy.ops.screen.animation_cancel(restore_frame=False)
    old_frame = scene.frame_current
    state = rig.animation_data
    old_action, old_slot = state.action, state.action_slot
    old_hashes = {x.name: bytes(x.deep_hash) for x in bpy.data.actions}
    collection = None
    action = bpy.data.actions.new(ACTION)
    try:
        action.use_fake_user = True
        strip = action.layers.new("Giro y abandono de la farola").strips.new(type="KEYFRAME")
        write_rig(action, strip, rig, motion)
        collection, lamp, light = model_lamp(scene)
        bpy.context.view_layer.update()
        points = lamp_points(lamp)
        contact = animate_lamp(action, strip, lamp, rig, points, poses, floor, gait)
        report = verify(scene, rig, lamp, light, points, poses, floor, contact)
        assert all(bytes(bpy.data.actions[name].deep_hash) == value for name, value in old_hashes.items())
    except Exception:
        state.action, state.action_slot = old_action, old_slot
        if collection:
            for item in list(collection.objects):
                bpy.data.objects.remove(item, do_unlink=True)
            bpy.data.collections.remove(collection)
        bpy.data.actions.remove(action)
        scene.frame_set(old_frame)
        raise

    action.use_frame_range = True
    action.frame_start, action.frame_end = 1, FRAMES
    action["Cadencia"] = "120 fotogramas a 24 fps"
    action["Suelta de la farola"] = RELEASE
    for label, frame in (("Sale de la búsqueda", 1), ("Apoya el pie de giro", 23),
                         ("Retoma Walk_Cojera", PACE_START), ("Suelta la farola", RELEASE),
                         ("Primer contacto", contact), ("Farola queda encendida", SETTLED)):
        action.pose_markers.new(label).frame = frame

    scene.frame_start = scene.frame_preview_start = 1
    scene.frame_end = scene.frame_preview_end = FRAMES
    scene.use_preview_range = True
    scene.frame_set(RELEASE)
    assert bpy.context.mode == "POSE" and window.workspace.name == "Layout"
    bpy.ops.wm.save_as_mainfile(filepath=str(output), compress=True)
    return dict(file=bpy.data.filepath, action=ACTION, lamp=lamp.name, fps=24, frames=FRAMES, **report)


result = create()
