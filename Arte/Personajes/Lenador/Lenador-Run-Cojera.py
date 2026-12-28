"""Crea Run_Cojera en una copia del leñador que conserva Walk_Cojera."""
import math
import runpy
import tempfile
from pathlib import Path

import bpy
from mathutils import Vector

SOURCE = "Lenador-Trellis-Walk-Cojera.blend"
OUTPUT = "Lenador-Trellis-Run-Cojera.blend"
ACTION = "Run_Cojera"
PERIOD = 28
FPS = 24
SPEED = 1.85
BELT = SPEED/FPS
LEFT_OFF = 10
RIGHT_LAND = 15
RIGHT_OFF = 23
Z_AXIS = Vector((0,0,1))

LEFT_PLANT = ((0,-10.),(1.8,-5.),(3.5,0.),(6,.8),(8,5.),(10,12.))
LEFT_RECOVER = ((0,12.),(.18,10.),(.38,4.),(.58,-4.),(.86,-12.),(1,-10.))
RIGHT_PLANT = ((0,1.5),(1.5,0.),(4,1.1),(6.2,4.1),(8,10.))
RIGHT_DRAG = ((0,10.),(.17,14.5),(.44,16.5),(.72,12.),(.90,5.),(1,1.5))

HIP_Z = (
    (0,-.076),(1,-.118),(2.5,-.153),(4,-.118),(7,-.043),(10,-.003),
    (12,.019),(14,-.018),(15,-.068),(17,-.135),(19,-.101),(22,-.043),
    (24,-.008),(26,.017),(27,-.018),(28,-.076),
)
HIP_X = (
    (0,.072),(3,.128),(6,.135),(10,.112),(13,.072),(16,.018),
    (19,-.012),(22,.015),(25,.039),(28,.072),
)
HIP_Y = (
    (0,-.035),(2.5,-.007),(5,.004),(10,-.026),(14,-.041),(17,-.020),
    (21,-.006),(25,-.029),(28,-.035),
)
NECK_LOOK = (
    (0,-1.),(2,-5.),(4,-4.),(6,10.),(8,16.),(9,16.5),(11,3.5),
    (14,0.),(16,-6.),(18,-17.),(20,-13.),(22,-4.),(25,5.5),(28,-1.),
)


def left_track(t,gait):
    first = -.446
    if t<=LEFT_OFF:
        return first+BELT*t,0.,0.,gait["soft_keys"](LEFT_PLANT,t),0.,True
    span = PERIOD-LEFT_OFF
    u = (t-LEFT_OFF)/span
    along = gait["hermite"](first+BELT*LEFT_OFF,first,.76*BELT*span,.84*BELT*span,u)
    arc = math.sin(math.pi*u)**2
    height = .109*arc*(1.11-.19*u)
    return along,.052*arc,height,gait["soft_keys"](LEFT_RECOVER,u),-7.2*arc,False


def right_track(t,gait):
    first = -.328
    if RIGHT_LAND<=t<=RIGHT_OFF:
        phase = t-RIGHT_LAND
        return first+BELT*phase,0.,0.,gait["soft_keys"](RIGHT_PLANT,phase),0.,True
    phase = (t-RIGHT_OFF)%PERIOD
    span = PERIOD-RIGHT_OFF+RIGHT_LAND
    u = phase/span
    along = gait["hermite"](first+BELT*(RIGHT_OFF-RIGHT_LAND),first,.36*BELT*span,.48*BELT*span,u)
    arc = math.sin(math.pi*u)**2
    along += .054*math.sin(2*math.pi*u)*arc
    # La puntera roza durante la recuperación, con dos despegues breves.
    relief = .003*arc+.027*gait["peak"](t,26,3.0,period=PERIOD)
    relief += .030*gait["peak"](t,12,3.0,period=PERIOD)
    return along,-.045*arc,relief,gait["soft_keys"](RIGHT_DRAG,u),6.6*arc,False


def upper_body(t,gait,forearm_bias):
    def cosine(offset,harmonic=1):
        return gait["osc"](t,offset,harmonic,period=PERIOD)

    def hit(center,width):
        return gait["peak"](t,center,width,period=PERIOD)

    stomp = hit(2.6,4.1)
    weak = hit(16.8,3.7)
    rebound = hit(8.5,5.3)
    heavy = cosine(2.5)
    free = cosine(15.8)
    search = gait["cyclical_keys"](NECK_LOOK,t,period=PERIOD)
    return {
        "hips": (6.9+2.1*stomp+1.1*weak, -5.1*cosine(0)+.6*cosine(8,2), 3.1+2.8*cosine(4.7)),
        "spine": (7.7+1.8*stomp-1.0*rebound, 1.5*cosine(2), 2.5+2.0*cosine(5)),
        "chest": (9.2+1.15*stomp+.75*weak-1.1*rebound, 8.0*cosine(2.6), 1.9+1.5*cosine(6.5)),
        "neck": (-2.4+2.2*stomp-1.0*rebound, .47*search, -3.7+.9*cosine(17)),
        "head": (-2.1+2.4*weak+1.0*cosine(3,2), .64*search, -4.6+1.45*cosine(10)),
        "shoulder.R": (-1.4-4.1*heavy+1.1*stomp, -1.5*heavy, -2.5+1.25*cosine(8)),
        "upper_arm.R": (3.6-20.2*heavy+1.6*cosine(8,2), 2.3*cosine(7), 1.4+4.5*cosine(4.6)),
        "forearm.R": (-18.4-7.6*cosine(4)+forearm_bias, 3.8*cosine(6), -2.7-2.6*cosine(4.5)),
        "hand.R": (1.6+5.8*cosine(5), 4.2*cosine(6.5), -2.0+2.6*cosine(7)),
        "shoulder.L": (1.5-2.4*cosine(16)+2.3*stomp, 1.7*cosine(17), 3.4+1.5*cosine(6,2)),
        "upper_arm.L": (-3.2-12.4*free+7.8*hit(9.2,3.1)-5.1*hit(22.5,3.0),
                        3.5*cosine(12), 5.5+4.5*cosine(9,2)+3.1*stomp),
        "forearm.L": (-10.4-8.6*cosine(18)+4.8*hit(4.2,2.9)-6.2*hit(21.5,3.3),
                      3.6*cosine(23), 3.2+3.8*cosine(13,2)),
        "hand.L": (2.1+4.2*cosine(21)+3.9*hit(8.2,2.8), 3.6*cosine(14,2), -3.2+3.7*cosine(24)),
    }


def pose_matrices(rig,rest,local,gait,pose):
    rotations,location,_,_ = pose
    matrices = {"root":rest["root"]}
    for bone in rig.data.bones:
        name = bone.name
        if not bone.parent:
            continue
        parent = matrices[bone.parent.name]
        if name in rotations:
            matrices[name] = gait["compose"](parent,local[name],rotations[name],location if name=="hips" else None)
        else:
            matrices[name] = parent@local[name]
    return matrices


def solve_cycle(rig,rest,local,soles,gait,blade_points):
    # Si la hoja queda demasiado baja, aumenta la flexión de todo el ciclo.
    for bias in (0.,-5.,-10.,-15.,5.,10.):
        poses = []
        toe_clearance = []
        lean = []
        for t in range(PERIOD):
            pelvis = Vector(tuple(gait["cyclical_keys"](curve,t,period=PERIOD) for curve in (HIP_X,HIP_Y,HIP_Z)))
            tracks = {"L":left_track(t,gait),"R":right_track(t,gait)}
            pose = gait["frame_pose"](t,rig,rest,local,soles,
                                      angles=upper_body(t,gait,bias),tracks=tracks,pelvis_shift=pelvis)
            matrices = pose_matrices(rig,rest,local,gait,pose)
            transform = matrices["hand.R"]
            toe_clearance.append(min((transform@p).z for p in blade_points))
            delta = matrices["chest"].to_quaternion()@rest["chest"].to_quaternion().inverted()
            up = delta@Z_AXIS
            lean.append(math.degrees(math.atan2(-up.y,up.z)))
            poses.append(pose)
        if min(toe_clearance)>.027:
            return poses,min(toe_clearance),min(lean),max(lean),bias
    raise AssertionError("El hacha queda demasiado baja durante la carrera.")


def curve_signature(action,gait):
    signature = []
    for slot in action.slots:
        bag = gait["action_get_channelbag_for_slot"](action,slot)
        if bag is None:
            continue
        for curve in bag.fcurves:
            keys = tuple((tuple(k.co),tuple(k.handle_left),tuple(k.handle_right),k.interpolation,
                          k.handle_left_type,k.handle_right_type) for k in curve.keyframe_points)
            modifiers = tuple((m.type,m.mute,m.influence,m.frame_start,m.frame_end,
                               getattr(m,"strength",None),getattr(m,"scale",None))
                              for m in curve.modifiers)
            signature.append((curve.data_path,curve.array_index,keys,modifiers))
    return bytes(action.deep_hash),tuple(signature)


source = Path(bpy.data.filepath)
destination = source.with_name(OUTPUT)
assert source.name==SOURCE and not destination.exists()
assert bpy.data.actions.get(ACTION) is None
gait = runpy.run_path(str(source.with_name("Lenador-Walk-Cojera.py")),run_name="lenador_locomotion")
scene = bpy.context.scene
rig = scene.objects["Leñador · esqueleto"]
body = scene.objects["Leñador · malla depurada"]
axe = scene.objects["Hacha · colocada para revisar el agarre"]
blade = scene.objects["Hacha · filo mate con mellas.001"]
assert rig.matrix_world.is_identity and axe.parent==rig and axe.parent_bone=="hand.R"
walk = bpy.data.actions["Walk_Cojera"]
before_walk = curve_signature(walk,gait)
before_actions = tuple(bpy.data.actions)

rest = {bone.name:bone.matrix_local.copy() for bone in rig.data.bones}
local = {bone.name:rest[bone.parent.name].inverted()@rest[bone.name]
         for bone in rig.data.bones if bone.parent}
soles = {side:gait["sole_probes"](body,rig,"foot."+side) for side in ("L","R")}
bpy.context.view_layer.update()
hand_to_blade = (rig.matrix_world@rig.pose.bones["hand.R"].matrix).inverted()@blade.matrix_world
blade_points = [hand_to_blade@v.co for v in blade.data.vertices]
poses,blade_ground,lean_min,lean_max,bias = solve_cycle(rig,rest,local,soles,gait,blade_points)
good_bend = max(poses[t][2]["L"] for t in range(LEFT_OFF+1,PERIOD))
drag_bend = max(poses[t][2]["R"] for t in (*range(RIGHT_OFF+1,PERIOD),*range(RIGHT_LAND)))
assert drag_bend+11<good_bend<110,(good_bend,drag_bend)
assert 20.<=lean_min<lean_max<=30.,(lean_min,lean_max)
assert max(p[3] for p in poses)<.095

if bpy.data.is_dirty:
    checkpoint = Path(tempfile.mkdtemp(prefix="Lenador-antes-de-Run-Cojera-")) / source.name
    bpy.ops.wm.save_as_mainfile(filepath=str(checkpoint),copy=True,relative_remap=False,compress=True)
window = bpy.context.window
if window.screen.is_animation_playing:
    bpy.ops.screen.animation_cancel(restore_frame=False)

noise = {"head":.016,"neck":.012,"shoulder.L":.017,"shoulder.R":.013}
run,curve_count = gait["new_action"](rig,poses,name=ACTION,speed=SPEED,noise_strength=noise,key_all=True)
assert all(action in tuple(bpy.data.actions) for action in before_actions)
assert curve_signature(walk,gait)==before_walk
scene.render.fps = FPS
scene.render.fps_base = 1
scene.frame_start = 1
scene.frame_end = PERIOD
scene.use_preview_range = True
scene.frame_preview_start = 1
scene.frame_preview_end = PERIOD
scene.frame_set(1)
assert rig.animation_data.action==run

bpy.ops.wm.save_as_mainfile(filepath=str(destination),compress=True)
result = dict(file=bpy.data.filepath,actions=[action.name for action in bpy.data.actions],active=run.name,
              frames=PERIOD,keys_end=PERIOD+1,fps=FPS,curves=curve_count,
              torso_lean_range_deg=[round(lean_min,1),round(lean_max,1)],
              good_knee_deg=round(good_bend,1),drag_knee_deg=round(drag_bend,1),
              blade_clearance_m=round(blade_ground,3),forearm_bias_deg=bias,speed_m_s=SPEED)
