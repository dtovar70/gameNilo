"""Crea el rescate a dos manos, la animación de la estaca y su exportación."""

from math import degrees, pi, sin
from pathlib import Path
from runpy import run_path
import struct
import sys

import bpy
from mathutils import Matrix, Quaternion, Vector


HERE = Path(__file__).resolve().parent
PUSH = run_path(str(HERE/'Nilo-Empuje-Piedra.py'))
Arms, Pose, turn, ease, interpolate, dominant_points = (
    PUSH[name] for name in ('Arms','Pose','turn','ease','interpolate','dominant_points'))
basis, joint_guide, swing, turn_about = (
    PUSH[name] for name in ('make_basis','joint_guide','swing','turn_about'))
SCALE, BONE = PUSH['MODEL_SCALE'], PUSH['BONE_AXIS']
ACTION = 'Nilo · Liberar al conejo'
LAST, PRY, OPEN = 102, 66, 75
STANCE = .382
AXES = Matrix(((-1.,0.,0.),(0.,0.,1.),(0.,-1.,0.)))
# Pelvis: lateral, profundidad, altura, inclinación, giro, balanceo.
BODY = (
    (1,(0.,.014,.349,3.,0.,0.)), (7,(.002,.010,.343,7.,-2.,-2.)),
    (16,(.009,-.037,.302,23.,-2.,3.)), (23,(.012,-.062,.278,33.,1.,4.)),
    (29,(-.007,-.013,.321,18.,-4.,-5.)), (35,(.003,-.046,.290,26.,1.,-.5)),
    (41,(.010,-.072,.271,35.,4.,4.)), (48,(-.011,-.020,.331,19.,-3.,-6.)),
    (54,(.005,-.045,.290,27.,.5,2.)), (62,(.018,-.066,.260,37.,5.,4.)),
    (67,(.003,-.031,.281,25.,3.,3.)), (71,(-.019,.033,.327,9.,-3.,-4.)),
    (76,(-.021,.075,.368,-9.,-6.,-5.)), (81,(-.019,.079,.357,-7.,-4.,-3.)),
    (88,(.013,.096,.321,17.,4.,4.)), (94,(.011,.081,.337,9.,2.,2.)),
    (102,(.001,.063,.347,3.,0.,0.))
)
# Estaca: desplazamiento en metros, inclinaciones y tensión del cabo.
PEG = (
    (1,(0.,0.,0.,0.,0.,0.,0.)), (19,(0.,0.,0.,0.,0.,0.,.06)),
    (23,(0.,0.,0.,1.,0.,1.,.15)), (29,(.006,.005,0.,-4.,-3.,-5.,.66)),
    (35,(.001,0.,0.,.8,0.,1.,.16)), (41,(0.,0.,0.,1.,.5,4.,.25)),
    (48,(.012,.008,.003,-6.,-5.,-8.,.89)), (54,(.002,0.,0.,1.,-1.,0.,.23)),
    (62,(.002,0.,0.,2.,0.,5.,.32)), (66,(.004,.013,0.,-2.,-2.,-4.,.48)),
    (69,(.014,.044,.053,1.,-4.,-9.,.71)), (72,(.016,.112,.168,5.,-7.,-15.,.89)),
    (75,(.018,.225,.296,3.,-8.,-10.,1.)), (79,(.023,.275,.348,7.,-10.,-9.,.83)),
    (84,(.044,.276,.274,12.,-19.,-16.,0.)), (89,(.097,.305,.157,9.,-22.,-31.,0.)),
    (94,(.136,.319,.098,12.,-27.,-61.,0.)), (98,(.142,.314,.132,10.,-27.,-73.,0.)),
    (102,(.142,.319,.103,15.,-29.,-79.,0.))
)


def peg_pose(frame):
    x, y, z, pitch, yaw, roll, tension = interpolate(PEG, frame)
    return Vector((x,y,z)), turn(pitch,yaw,roll), tension


def reference(scene):
    path = HERE.parent/'Conejo'/'Trampa-Estaca.blend'
    with bpy.data.libraries.load(str(path),link=False) as (available, result):
        names = ('Estaca clavada','Lazada en la estaca')
        assert set(names) <= set(available.objects)
        result.objects = list(names)
    root = bpy.data.objects.new('Estaca · desplazamiento sincronizado',None)
    scene.collection.objects.link(root)
    root.rotation_mode = 'QUATERNION'
    for part in result.objects:
        scene.collection.objects.link(part)
        part.data.transform(Matrix.Scale(1./SCALE,4))
        part.parent = root
    return root


def pose_feet(pose, rig, soles, frame):
    for side, sign in (('L',1),('R',-1)):
        brake = ease(71,81,frame) if side=='R' else ease(77,87,frame)
        lift = sin(pi*brake)*(.048 if side=='R' else .036)
        toe = -8.5*sin(pi*brake)
        tilt = turn(toe,sign*5.,sign*.9)
        foot = 'Pie.' + side
        height = .003 + lift - min((tilt @ v).z for v in soles[side])
        y = (.042 if side=='R' else -.028) + (.105 if side=='R' else .064)*brake
        target = Vector((sign*(.084 + .020*brake),y,height))
        pose.limb('Muslo.'+side,'Pantorrilla.'+side,foot,target,Vector((sign*.16,-1.,.02)),
                  tilt @ rig.data.bones[foot].matrix_local.to_quaternion())


def hold(arms, pose, idle, side, frame, position, prop, prop_rotation):
    names, rotations, a, b, dorsal, pad, sign = arms.rest[side]
    upper_name, fore_name, hand_name = names
    grasp = ease(8 if side=='L' else 11,19 if side=='L' else 21,frame) * (1.-ease(85,94,frame))
    height, radius = (.536,.111) if side=='L' else (.603,.123)
    surface = prop + prop_rotation @ (Vector((sign * radius,.028,height))/SCALE)
    normal = prop_rotation @ Vector((sign*.86,.50,.045)).normalized()
    fingers = prop_rotation @ Vector((-sign*.48,-.82,.13))
    desired = (basis(fingers,normal) @ basis(BONE,dorsal).inverted()).to_quaternion()
    start, rest = idle[side]
    reached = ease(5,19,frame) * (1.-ease(88,102,frame))
    rest_target = start + (position-Vector((0.,.014,.349)))*.81 + Vector((sign*.035,-.075,.066))*reached
    orient = rest.slerp(desired,grasp)
    goal = rest_target.lerp(surface + normal*.006 - orient @ pad,grasp)
    shoulder = pose.base(upper_name).translation
    elbow,wrist = joint_guide(shoulder,goal,a,b,Vector((sign*.66,.16,-1.)))
    upper = swing(pose.base(upper_name).to_quaternion(),elbow-shoulder)
    fore = swing(upper @ rotations[0].inverted() @ rotations[1],wrist-elbow)
    fore_axis = (wrist-elbow).normalized()
    natural = fore @ rotations[1].inverted() @ rotations[2]
    twist = max(-.95,min(.95,turn_about(natural @ dorsal,orient @ dorsal,fore_axis)))*grasp
    upper = Quaternion((elbow-shoulder).normalized(),twist*.31) @ upper
    fore = Quaternion(fore_axis,twist) @ fore
    for bone, point, rotation in zip(names,(shoulder,elbow,wrist),(upper,fore,orient)):
        pose.set_matrix(bone,Matrix.Translation(point) @ rotation.to_matrix().to_4x4())
    if grasp>.999:
        return (wrist+orient @ pad-surface).length*SCALE, degrees(fore_axis.angle(orient @ BONE))
    return None


def format_keys(action):
    for layer in action.layers:
        for strip in layer.strips:
            for channels in strip.channelbags:
                for curve in channels.fcurves:
                    for key in curve.keyframe_points:
                        key.interpolation = 'BEZIER'
                        key.handle_left_type = key.handle_right_type = 'AUTO_CLAMPED'


def animate(scene, rig, body, peg):
    arms = Arms(rig,body)
    idle = PUSH['relaxed_arms'](rig,scene)
    clip = bpy.data.actions.new(ACTION)
    clip.use_fake_user = True
    rig.animation_data.action = clip
    soles = {side: dominant_points(body,rig,('Pie.'+side,'Dedos.'+side),rig.data.bones['Pie.'+side].head_local)
             for side in ('L','R')}
    previous={}
    measures={'L':[],'R':[]}
    for frame in range(1,LAST+1):
        x,y,z,pitch,yaw,roll = interpolate(BODY,frame)
        height = Vector((x,y,z))
        pose = Pose(rig,turn(pitch,yaw,roll),height)
        shift, q, tension = peg_pose(frame)
        prop = (shift + Vector((0.,-STANCE,0.))) / SCALE
        peg.location, peg.rotation_quaternion = prop,q
        peg.keyframe_insert(data_path='location',frame=frame)
        peg.keyframe_insert(data_path='rotation_quaternion',frame=frame)
        pose.offset('Columna',turn(tension*6.,-tension*2.5,0.))
        pose.offset('Pecho',turn(2.1-tension*4.,tension*3.,-tension*1.7))
        pose.offset('Cuello',turn(-pitch*.39+2.*tension,1.5*tension,0.))
        pose.offset('Cabeza',turn(-pitch*.52+3.*tension,-2.*tension,-2.8*tension))
        pose.offset('Mochila',turn(-3.4*sin(frame*.36)*ease(19,27,frame)*(1.-ease(83,96,frame)),0.,tension*2.))
        pose_feet(pose,rig,soles,frame)
        for side in ('L','R'):
            sample = hold(arms,pose,idle,side,frame,height,prop,q)
            if sample:
                measures[side].append((frame,*sample))
        curl = ease(12,21,frame)*(1.-ease(85,94,frame))
        for finger in ('Índice','Medio'):
            pose.offset(finger+'.Base.R',turn(13.*curl,0.,-3.*curl))
            pose.offset(finger+'.Punta.R',turn(19.*curl,0.,0.))
        for bone in rig.pose.bones:
            location, rotation, _ = pose.keys.get(bone.name,Matrix.Identity(4)).decompose()
            if bone.name in previous:
                rotation.make_compatible(previous[bone.name])
            previous[bone.name]=rotation.copy()
            bone.rotation_mode='QUATERNION'
            bone.rotation_quaternion=rotation
            bone.location=location
            bone.scale=(1.,1.,1.)
            bone.keyframe_insert(data_path='rotation_quaternion',frame=frame,group=bone.name)
            if bone.name=='Raíz':
                bone.keyframe_insert(data_path='location',frame=frame,group=bone.name)
    for track in (clip,peg.animation_data.action):
        format_keys(track)
    for side, frames in measures.items():
        print('PALMA',side,'contactos',len(frames),'distancia',max(frames,key=lambda f:f[1]),
              'muñeca',max(frames,key=lambda f:f[2]),flush=True)
    return clip


def main(target):
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    scene = bpy.context.scene
    rig = next(o for o in scene.objects if o.type=='ARMATURE' and 'Cadera' in o.data.bones and o.visible_get())
    old = {clip.name:PUSH['signature'](clip) for clip in bpy.data.actions}
    for name in ('Piedra del claro · referencia','Suelo · revisión del empuje'):
        item = scene.objects.get(name)
        if item:
            item.hide_set(True)
            item.hide_render=True
    floor = scene.objects.get('Suelo · caída de Nilo')
    if floor:
        floor.hide_set(False)
        floor.hide_render=False
    peg = reference(scene)
    animate(scene,rig,scene.objects['Nilo'],peg)
    assert all(PUSH['signature'](bpy.data.actions[name])==snapshot for name,snapshot in old.items())
    scene.render.fps=24
    scene.frame_start,scene.frame_end=1,LAST
    scene.timeline_markers.clear()
    for f,label in ((21,'Ambas manos'),(29,'Primer tirón'),(48,'Segundo tirón'),(69,'Cede la estaca'),
                    (OPEN,'Tercer tirón · abre la red'),(94,'Suelta la estaca')):
        scene.timeline_markers.new(label,frame=f)
    scene.frame_set(OPEN)
    bpy.ops.object.select_all(action='DESELECT')
    rig.select_set(True)
    bpy.context.view_layer.objects.active=rig
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            view = area.spaces.active
            view.overlay.show_overlays=False
            view.region_3d.view_location=(0.,-.18,.45)
            view.region_3d.view_rotation=Vector((1.05,2.8,1.12)).to_track_quat('Z','Y')
            view.region_3d.view_distance=2.28
    target.mkdir(parents=True,exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(target/'Nilo-Liberar-Conejo.blend'),compress=True)
    with (target/'NiloTirones.bytes').open('wb') as output:
        output.write(struct.pack('<2if3i',1,24,STANCE,LAST,PRY,OPEN))
        for f in range(1,LAST+1):
            shift, q, tension = peg_pose(f)
            q = (AXES @ q.to_matrix() @ AXES.inverted()).to_quaternion()
            output.write(struct.pack('<8f',*(AXES @ shift),q.x,q.y,q.z,q.w,tension))
    rig.name='NiloRig'
    bpy.ops.export_scene.fbx(filepath=str(target/'NiloRescate.fbx'),use_selection=True,object_types={'ARMATURE'},
        axis_forward='-Z',axis_up='Y',apply_scale_options='FBX_SCALE_UNITS',add_leaf_bones=False,
        bake_anim=True,bake_anim_use_nla_strips=False,bake_anim_use_all_actions=False,bake_anim_simplify_factor=0.)


if __name__=='__main__':
    main(Path(sys.argv[sys.argv.index('--')+1]))
