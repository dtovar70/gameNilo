"""Crea la caminata coja FK del leñador sobre su rig con mandíbula."""
import math
import tempfile
from pathlib import Path

import bpy
from bpy_extras.anim_utils import action_get_channelbag_for_slot
from mathutils import Matrix, Quaternion, Vector

SOURCE = "Lenador-Trellis-Rig-Mandibula.blend"
OUTPUT = "Lenador-Trellis-Walk-Cojera.blend"
ACTION = "Walk_Cojera"
RIG = "Leñador · esqueleto"
BODY = "Leñador · malla depurada"
FPS = 24
PERIOD = 46
SPEED = .40
BELT = SPEED/FPS
FLOOR = .004
X_AXIS = Vector((1,0,0))
Y_AXIS = Vector((0,1,0))
Z_AXIS = Vector((0,0,1))
Y_BONE = Vector((0,1,0))

# Izquierda de apoyo y zancada, derecha protésica y de arrastre.
LEFT_PLANT_END = 29
RIGHT_TOE_OFF = 5
RIGHT_LAND = 26
LEFT_STANCE = ((0,-9.),(2,-4.),(5,0.),(17,0.),(22,2.),(26,4.5),(29,8.5))
LEFT_SWING = ((0,8.5),(.18,7.),(.38,2.),(.61,-4.),(.87,-10.),(1,-9.))
RIGHT_STANCE = ((0,-2.2),(3,-.5),(7,.1),(18,.55),(22,2.2),(25,4.8))
RIGHT_SWING = ((0,4.8),(.24,5.6),(.49,4.0),(.72,1.6),(.89,-1.1),(1,-2.2))

HIP_Z = (
    (0,-.047),(4,-.065),(9,-.039),(14,-.028),(19,-.034),
    (23,-.056),(26,-.086),(30,-.104),(34,-.095),(39,-.075),
    (43,-.058),(46,-.047),
)
HIP_X = (
    (0,.041),(5,.084),(10,.109),(15,.108),(21,.079),(26,.030),
    (30,.013),(35,.018),(40,.032),(46,.041),
)
HIP_Y = (
    (0,-.005),(6,.012),(12,.018),(20,.002),(26,-.013),
    (31,-.021),(37,-.012),(46,-.005),
)


def lerp(a, b, t):
    return a+(b-a)*t


def ease(a, b, value):
    t = max(0.,min(1.,(value-a)/(b-a)))
    return t*t*(3.-2.*t)


def hermite(a, b, da, db, t):
    return ((2*t**3-3*t*t+1)*a+(t**3-2*t*t+t)*da+
            (-2*t**3+3*t*t)*b+(t**3-t*t)*db)


def soft_keys(keys, t):
    for (a,v),(b,w) in zip(keys,keys[1:]):
        if t<=b:
            return lerp(v,w,ease(a,b,t))
    return keys[-1][1]


def cyclical_keys(keys,t,period=PERIOD):
    extended = ((keys[-2][0]-period,keys[-2][1]),*keys,
                (keys[1][0]+period,keys[1][1]))
    t %= period
    for i in range(1,len(extended)-2):
        a,b,c,d = extended[i-1:i+3]
        if t>c[0]:
            continue
        left = (b[1]-a[1])/(b[0]-a[0])
        middle = (c[1]-b[1])/(c[0]-b[0])
        right = (d[1]-c[1])/(d[0]-c[0])
        begin = 2*left*middle/(left+middle) if left*middle>0 else 0.
        end = 2*middle*right/(middle+right) if middle*right>0 else 0.
        span = c[0]-b[0]
        return hermite(b[1],c[1],begin*span,end*span,(t-b[0])/span)
    raise AssertionError(t)


def osc(t,offset=0,harmonic=1,period=PERIOD):
    return math.cos(math.tau*(t-offset)*harmonic/period)


def peak(t,center,width,period=PERIOD):
    distance = abs((t-center+period/2)%period-period/2)
    if distance>=width:
        return 0.
    return .5+.5*math.cos(math.pi*distance/width)


def q_axis(axis,degrees):
    return Quaternion(axis,math.radians(degrees))


def world_turn(pitch,yaw,lean):
    return q_axis(Z_AXIS,yaw) @ q_axis(Y_AXIS,lean) @ q_axis(X_AXIS,pitch)


def local_turn(degrees, rest):
    pitch,yaw,lean = degrees
    basis = rest.to_quaternion()
    return basis.inverted() @ world_turn(pitch,yaw,lean) @ basis


def sole_probes(body,rig,foot_name):
    foot_index = body.vertex_groups[foot_name].index
    origin = rig.data.bones[foot_name].head_local
    transform = rig.matrix_world.inverted() @ body.matrix_world
    vertices = [transform@v.co for v in body.data.vertices
                if any(g.group==foot_index and g.weight>=.98 for g in v.groups)]
    minimum = min(p.z for p in vertices)
    sole = [p-origin for p in vertices if p.z<minimum+.055]
    assert len(sole)>25
    heel = max(sole,key=lambda p:p.y)
    toe = min(sole,key=lambda p:p.y)
    return origin.copy(),sole,heel,toe


def left_track(t):
    first = -.226
    if t<=LEFT_PLANT_END:
        return first+BELT*t,0.,0.,soft_keys(LEFT_STANCE,t),0.,True
    duration = PERIOD-LEFT_PLANT_END
    u = (t-LEFT_PLANT_END)/duration
    y = hermite(first+BELT*LEFT_PLANT_END,first,BELT*duration,BELT*duration,u)
    arc = math.sin(math.pi*u)**2
    lift = .077*arc*(1.10-.26*u)
    return y,.036*arc,lift,soft_keys(LEFT_SWING,u),-4.5*arc,False


def right_track(t):
    first = -.204
    if t>=RIGHT_LAND or t<=RIGHT_TOE_OFF:
        phase = (t-RIGHT_LAND)%PERIOD
        return first+BELT*phase,0.,0.,soft_keys(RIGHT_STANCE,phase),0.,True
    duration = RIGHT_LAND-RIGHT_TOE_OFF
    plant = PERIOD-RIGHT_LAND+RIGHT_TOE_OFF
    u = (t-RIGHT_TOE_OFF)/duration
    y = hermite(first+BELT*plant,first,.48*BELT*duration,.48*BELT*duration,u)
    y += .016*math.sin(2*math.pi*u)*math.sin(math.pi*u)**2
    arc = math.sin(math.pi*u)**2
    lift = .003*arc+.009*peak(t,8,3.0)+.006*peak(t,23,3.0)
    return y,-.026*arc,lift,soft_keys(RIGHT_SWING,u),3.6*arc,False


def ankle_goal(rest_quat, probes, track):
    origin,sole,heel,toe = probes
    along,lateral,lift,pitch,yaw,plant = track
    spin = q_axis(Z_AXIS,yaw) @ q_axis(X_AXIS,pitch)
    pivot = heel.lerp(toe,ease(-7.,7.,pitch))
    offset = pivot-spin@pivot
    lowest = min((spin@p).z for p in sole)
    ankle = Vector((origin.x+lateral+offset.x,origin.y+along+offset.y,FLOOR+lift-lowest))
    return ankle,spin@rest_quat,lift,plant


def compose(parent, local_rest, rotation, location=None):
    base = parent @ local_rest
    if location is not None:
        base = base @ Matrix.Translation(location)
    return base @ rotation.to_matrix().to_4x4()


def upper_body(t):
    swing = osc(t,0)
    hips = (2.8+.9*osc(t,4), -3.5*swing+.7*osc(t,7,2), 2.6+1.8*osc(t,10))
    spine = (4.2+1.3*osc(t,27), 1.1*osc(t,1), 1.8+1.45*osc(t,11))
    chest = (3.4+1.25*osc(t,30), 5.8*osc(t,3), 1.1+1.15*osc(t,14))
    heavy = osc(t,3)
    free = osc(t,26)
    look = 15.7*peak(t,13,9)-12.2*peak(t,35,8.4)
    return {
        "hips": hips,
        "spine": spine,
        "chest": chest,
        "neck": (-3.6+.9*osc(t,31), .22*look, -2.8+.85*osc(t,27)),
        "head": (-4.0+1.1*osc(t,8)+1.2*peak(t,29,5), .78*look, -4.1+.9*osc(t,15)),
        "shoulder.R": (1.2-1.5*heavy, -.8*heavy, -.85),
        "upper_arm.R": (1.4-9.0*heavy+.75*osc(t,8,2), .9*osc(t,7), 1.9*osc(t,5)),
        "forearm.R": (-2.7-2.1*osc(t,5), 1.5*osc(t,8), -.9*osc(t,3)),
        "hand.R": (.75+1.8*osc(t,6), 1.1*osc(t,7), -.65*osc(t,8)),
        "shoulder.L": (.9-1.2*osc(t,24), .65*osc(t,20), 1.8),
        "upper_arm.L": (-1.5-4.1*free+2.0*peak(t,17,4.8)-1.6*peak(t,32,4.0),
                          1.6*osc(t,21), -1.0+1.25*osc(t,24,2)),
        "forearm.L": (-3.4-2.4*osc(t,27)+1.5*peak(t,11,4.2), .8*osc(t,33), 1.4*osc(t,18)),
        "hand.L": (-.65+1.8*osc(t,30)+1.25*peak(t,20,3.4), .95*osc(t,19), -.75*osc(t,32)),
    }


def knee_from_targets(hip,ankle,upper,lower,side):
    direction = ankle-hip
    distance = direction.length
    assert abs(upper-lower)<distance<upper+lower-.0003,(side,distance,upper+lower)
    direction.normalize()
    preferred = Vector((.20 if side=="L" else -.16,-1,0))
    guide = (preferred-direction*preferred.dot(direction)).normalized()
    along = (upper*upper-lower*lower+distance*distance)/(2*distance)
    up = math.sqrt(max(0.,upper*upper-along*along))
    knee = hip+direction*along+guide*up
    bend = math.degrees((knee-hip).angle(ankle-knee))
    return knee,bend


def aim_local(base, target):
    orientation = base.to_quaternion()
    desired = (target-base.translation).normalized()
    swing = (orientation@Y_BONE).rotation_difference(desired)
    return orientation.inverted() @ swing @ orientation


def frame_pose(t,rig,rest,local,soles,*,angles=None,tracks=None,pelvis_shift=None):
    if angles is None:
        angles = upper_body(t)
    if tracks is None:
        tracks = {"L":left_track(t),"R":right_track(t)}
    if pelvis_shift is None:
        pelvis_shift = Vector((cyclical_keys(HIP_X,t),cyclical_keys(HIP_Y,t),cyclical_keys(HIP_Z,t)))
    else:
        pelvis_shift = pelvis_shift.copy()
    rotations = {name:local_turn(values,rest[name]) for name,values in angles.items()}
    targets = {side:ankle_goal(rest["foot."+side].to_quaternion(),soles[side],tracks[side]) for side in ("L","R")}
    pelvis_local = rest["hips"].to_3x3().inverted() @ pelvis_shift
    pelvis = compose(rest["root"],local["hips"],rotations["hips"],pelvis_local)

    # El último milímetro de extensión nunca lo absorbe la malla.
    correction = 0.
    for side in ("L","R"):
        thigh,shin = "thigh."+side,"shin."+side
        lengths = (rig.data.bones[thigh].length,rig.data.bones[shin].length)
        hip = (pelvis@local[thigh]).translation
        offset = hip-targets[side][0]
        horizontal = offset.x**2+offset.y**2
        ceiling = math.sqrt(max(.0001,(sum(lengths)-.005)**2-horizontal))
        correction = max(correction,offset.z-ceiling)
    if correction:
        pelvis_shift.z -= correction+.0001
        pelvis_local = rest["hips"].to_3x3().inverted() @ pelvis_shift
        pelvis = compose(rest["root"],local["hips"],rotations["hips"],pelvis_local)

    bends = {}
    for side in ("L","R"):
        thigh,shin,foot = ("thigh."+side,"shin."+side,"foot."+side)
        ankle,foot_rotation,_,_ = targets[side]
        hip_basis = pelvis@local[thigh]
        knee,bend = knee_from_targets(hip_basis.translation,ankle,rig.data.bones[thigh].length,
                                      rig.data.bones[shin].length,side)
        bends[side] = bend
        rotations[thigh] = aim_local(hip_basis,knee)
        thigh_pose = hip_basis@rotations[thigh].to_matrix().to_4x4()
        knee_basis = thigh_pose@local[shin]
        rotations[shin] = aim_local(knee_basis,ankle)
        shin_pose = knee_basis@rotations[shin].to_matrix().to_4x4()
        ankle_basis = shin_pose@local[foot]
        assert (ankle_basis.translation-ankle).length<.0001
        rotations[foot] = ankle_basis.to_quaternion().inverted()@foot_rotation
    return rotations,pelvis_local,bends,correction


def new_action(rig,poses,*,name=ACTION,speed=SPEED,noise_strength=None,key_all=False,loop=True):
    period = len(poses)
    if noise_strength is None:
        noise_strength = {"head":.014,"hand.L":.011,"hand.R":.011}
    action = bpy.data.actions.new(name)
    action.use_fake_user = True
    animation = rig.animation_data_create()
    animation.action = action
    animation.action_slot = action.slots.new("OBJECT",rig.name)
    preceding = {}
    for t in range(period+1):
        rotations,location,_,_ = poses[t%period]
        frame = 1+t
        hip = rig.pose.bones["hips"]
        hip.location = location
        hip.keyframe_insert("location",frame=frame,group="hips")
        for name,rotation in rotations.items():
            if not key_all and t%2 and name not in ("hips","thigh.L","shin.L","foot.L","thigh.R","shin.R","foot.R"):
                continue
            bone = rig.pose.bones[name]
            bone.rotation_mode = "XYZ"
            euler = rotation.to_euler("XYZ",preceding[name]) if name in preceding else rotation.to_euler("XYZ")
            bone.rotation_euler = euler
            bone.keyframe_insert("rotation_euler",frame=frame,group=name)
            preceding[name] = euler

    channelbag = action_get_channelbag_for_slot(action,animation.action_slot)
    assert channelbag and len(channelbag.fcurves)>50
    for curve in channelbag.fcurves:
        for key in curve.keyframe_points:
            key.interpolation = "BEZIER"
            key.handle_left_type = "AUTO_CLAMPED"
            key.handle_right_type = "AUTO_CLAMPED"
        if loop:
            cycles = curve.modifiers.new("CYCLES")
            cycles.mode_before = "REPEAT"
            cycles.mode_after = "REPEAT"
        strength = next((value for bone,value in noise_strength.items()
                         if ('"' + bone + '"') in curve.data_path),None)
        if strength is not None:
            noise = curve.modifiers.new("NOISE")
            noise.blend_type = "ADD"
            noise.scale = 6.3+curve.array_index*1.7
            noise.strength = strength
            noise.offset = 11.7+curve.array_index*2.3+(5 if "hand.R" in curve.data_path else 0)
            # El ruido se desvanece antes de la unión para conservar el bucle.
            noise.use_restricted_range = True
            noise.frame_start = 1
            noise.frame_end = period+1
            noise.blend_in = 4
            noise.blend_out = 4
        curve.update()
        assert abs(curve.evaluate(1)-curve.evaluate(period+1))<.00004,curve.data_path

    action.use_frame_range = True
    action.frame_start = 1
    action.frame_end = period+1
    action.use_cyclic = loop
    action["Cadencia"] = f"{period} fotogramas a {FPS} fps"
    action["Velocidad de referencia m/s"] = speed
    return action,len(channelbag.fcurves)


def create_walk():
    source = Path(bpy.data.filepath)
    destination = source.with_name(OUTPUT)
    assert source.name==SOURCE and not destination.exists()
    assert bpy.data.actions.get(ACTION) is None
    scene = bpy.context.scene
    rig = scene.objects[RIG]
    body = scene.objects[BODY]
    axe = scene.objects["Hacha · colocada para revisar el agarre"]
    assert axe.parent==rig and axe.parent_bone=="hand.R"
    assert rig.data.bones["jaw"].parent.name=="head"
    assert rig.matrix_world.is_identity
    existing_actions = tuple(bpy.data.actions)

    rest = {bone.name:bone.matrix_local.copy() for bone in rig.data.bones}
    local = {bone.name:rest[bone.parent.name].inverted()@rest[bone.name]
             for bone in rig.data.bones if bone.parent}
    soles = {side:sole_probes(body,rig,"foot."+side) for side in ("L","R")}
    poses = [frame_pose(t,rig,rest,local,soles) for t in range(PERIOD)]
    good_bend = max(poses[t][2]["L"] for t in range(LEFT_PLANT_END+1,PERIOD))
    drag_bend = max(poses[t][2]["R"] for t in range(RIGHT_TOE_OFF+1,RIGHT_LAND))
    assert drag_bend+8<good_bend<78,(good_bend,drag_bend)
    assert max(p[3] for p in poses)<.045

    if bpy.data.is_dirty:
        checkpoint = Path(tempfile.mkdtemp(prefix="Lenador-antes-de-Walk-Cojera-")) / source.name
        bpy.ops.wm.save_as_mainfile(filepath=str(checkpoint),copy=True,relative_remap=False,compress=True)
    action, control_curves = new_action(rig,poses)
    assert all(a in tuple(bpy.data.actions) for a in existing_actions)
    scene.render.fps = FPS
    scene.render.fps_base = 1
    scene.frame_start = 1
    scene.frame_end = PERIOD
    scene.use_preview_range = True
    scene.frame_preview_start = 1
    scene.frame_preview_end = PERIOD
    scene.frame_set(1)
    assert rig.animation_data.action==action and bpy.context.mode=="POSE"

    bpy.ops.wm.save_as_mainfile(filepath=str(destination),compress=True)
    return dict(file=bpy.data.filepath,action=action.name,frames=PERIOD,keys_end=PERIOD+1,
                  fps=FPS,curves=control_curves,good_swing_knee_deg=round(good_bend,1),
                  dragged_swing_knee_deg=round(drag_bend,1),in_place=True,pace_m_s=SPEED)


if __name__ != "lenador_locomotion":
    result = create_walk()
