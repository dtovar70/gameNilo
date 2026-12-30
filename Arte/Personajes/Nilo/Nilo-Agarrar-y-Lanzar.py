"""Crea dos acciones nuevas en una copia de revisión del rig de Nilo."""

from math import pi, sin
from pathlib import Path
from runpy import run_path
import sys

import bpy
from mathutils import Matrix, Quaternion, Vector


HERE = Path(__file__).resolve().parent
PUSH = run_path(str(HERE / 'Nilo-Empuje-Piedra.py'))
Arms, Pose, turn, ease, interpolate, dominant_points = (
    PUSH[k] for k in ('Arms', 'Pose', 'turn', 'ease', 'interpolate', 'dominant_points')
)
basis, joint_guide, swing, turn_about = (
    PUSH[k] for k in ('make_basis','joint_guide','swing','turn_about')
)
SCALE, BONE = PUSH['MODEL_SCALE'], PUSH['BONE_AXIS']
GRAB, RELEASE = 19, 18
STANCE = .31
# Pelvis lateral, longitudinal and vertical in model metres, then pitch, twist and lean.
PICK_BODY = (
    (1,(0.,.0,.349,0.,0.,0.)), (6,(.015,.006,.333,10.,-6.,2.)),
    (12,(-.017,-.060,.225,29.,-12.,0.)), (19,(-.044,-.141,.129,43.,-13.,4.)),
    (23,(-.031,-.127,.166,40.,-12.,4.)), (32,(-.016,-.025,.308,12.,-6.,2.)),
    (41,(-.009,.003,.348,4.,-3.,1.))
)
THROW_BODY = (
    (1,PICK_BODY[-1][1]), (7,(.002,.054,.328,0.,-22.,-5.)),
    (13,(-.024,.059,.311,-8.,-43.,-7.)), (15,(-.035,.014,.334,1.,-20.,-3.)),
    (18,(-.015,-.056,.357,17.,24.,4.)), (22,(.006,-.073,.329,25.,38.,7.)),
    (29,(.023,-.037,.320,15.,18.,4.)), (38,(0.,-.005,.349,2.,0.,0.))
)
# Prop position near the right palm and its pitch, yaw and roll through the two actions.
PICK_PROP = (
    (1,(.0,-STANCE/SCALE,.073/SCALE,0.,0.,0.)),
    (GRAB,(.0,-STANCE/SCALE,.073/SCALE,0.,0.,0.)),
    (24,(-.055,-.253,.156,5.,11.,-11.)),
    (32,(-.155,-.198,.322,6.,19.,-29.)),
    (41,(-.190,-.162,.426,4.,22.,-33.))
)
THROW_PROP = (
    (1,PICK_PROP[-1][1]), (6,(-.210,-.092,.467,15.,30.,-41.)),
    (12,(-.253,.049,.697,5.,31.,-58.)), (14,(-.275,.026,.718,12.,23.,-66.)),
    (16,(-.258,-.112,.701,13.,40.,-70.)), (18,(-.204,-.297,.637,12.,54.,-43.)),
    (21,(-.171,-.337,.541,8.,68.,-13.)), (24,(-.144,-.284,.460,8.,82.,4.)),
    (32,(-.162,-.182,.392,6.,90.,13.)), (38,(-.19,-.146,.363,0.,96.,14.))
)


def plant(pose, rig, soles, frame, throwing):
    for side, sign in (('L',1),('R',-1)):
        step = ease(10,18,frame) if throwing and side=='L' else 0.
        settle = ease(26,38,frame) if throwing and side=='R' else 0.
        forward = (.058 if side=='L' else -.038) - .155*step - .045*settle
        toe = turn(-12.*sin(pi*step), sign*8., sign*.8)
        height=.004+.046*sin(pi*step)+.022*sin(pi*settle)-min((toe @ v).z for v in soles[side])
        foot='Pie.'+side
        pose.limb('Muslo.'+side,'Pantorrilla.'+side,foot,Vector((sign*.079,forward,height)),
                  Vector((sign*.14,-1.,.04)),toe @ rig.data.bones[foot].matrix_local.to_quaternion())


def arm(arms, pose, idle, side, center, orient, weight, body, recoil):
    names, rotations, a, b, dorsal, pad, sign = arms.rest[side]
    relax, neutral = idle[side]
    # The palm meets the underside of the branch and the wrapped fingers close around it.
    outside = orient @ Vector((.04,-.07,1.))
    finger = orient @ Vector((.10,-1.,-.07))
    grip = (basis(finger,outside) @ basis(BONE,dorsal).inverted()).to_quaternion()
    relaxed = relax + Vector((sign*(.028+recoil*.074),-.051-body*.092+recoil*.073,-.10*body+recoil*.15))
    hand = neutral.slerp(grip, weight)
    palm = center + outside*.048 - hand @ pad
    goal = relaxed.lerp(palm,weight)
    shoulder = pose.base(names[0]).translation
    elbow,wrist = joint_guide(shoulder,goal,a,b,Vector((sign*.88,.26,-.84+recoil*.39)))
    q1 = swing(pose.base(names[0]).to_quaternion(),elbow-shoulder)
    q2 = swing(q1 @ rotations[0].inverted() @ rotations[1],wrist-elbow)
    natural = q2 @ rotations[1].inverted() @ rotations[2]
    axis = (wrist-elbow).normalized()
    axial = max(-1.08,min(1.08,turn_about(natural @ dorsal,hand @ dorsal,axis))) * weight
    q1 = Quaternion((elbow-shoulder).normalized(),axial*.36) @ q1
    q2 = Quaternion(axis,axial) @ q2
    for name,p,q in zip(names,(shoulder,elbow,wrist),(q1,q2,hand)):
        pose.set_matrix(name, Matrix.Translation(p) @ q.to_matrix().to_4x4())
    return wrist+hand @ pad, center + outside*.048


def make_action(scene,rig,body,idle,preview,name,throwing):
    last=THROW_BODY[-1][0] if throwing else PICK_BODY[-1][0]
    keys=THROW_BODY if throwing else PICK_BODY
    prop=THROW_PROP if throwing else PICK_PROP
    clip=bpy.data.actions.new(name)
    clip.use_fake_user=True
    rig.animation_data.action=clip
    arms=Arms(rig,body)
    soles={side:dominant_points(body,rig,('Pie.'+side,'Dedos.'+side),rig.data.bones['Pie.'+side].head_local)
           for side in ('L','R')}
    previous={}
    contact=[]
    for f in range(1,last+1):
        x,y,z,pitch,yaw,roll=interpolate(keys,f)
        pose=Pose(rig,turn(pitch,yaw*.43,roll),Vector((x,y,z)))
        crouch=ease(2,GRAB,f)*(1.-ease(24,41,f)) if not throwing else 0.
        winding=ease(1,13,f)*(1.-ease(14,22,f)) if throwing else 0.
        reach=ease(3,17,f) if not throwing else 1.-ease(22,37,f)
        pose.offset('Columna',turn(7.*crouch+yaw*.09,yaw*.25,roll*.23))
        pose.offset('Pecho',turn(6.*crouch-4.*winding,yaw*.34,roll*.31))
        pose.offset('Cuello',turn(-pitch*.28+7.*crouch,-yaw*.36,1.8*winding))
        pose.offset('Cabeza',turn(-pitch*.57+12.*crouch,-yaw*.31,-3.*winding))
        pose.offset('Mochila',turn(4.2*crouch*sin(f*.3)+yaw*.12,-yaw*.14,-roll*.75))
        plant(pose,rig,soles,f,throwing)
        p=interpolate(prop,f)
        center=Vector(p[:3])
        orientation=turn(*p[3:])
        pad,requested=arm(arms,pose,idle,'R',center,orientation,reach,crouch,winding)
        arm(arms,pose,idle,'L',center,orientation,0.,crouch,winding)
        curl=(1.-ease(RELEASE-1,RELEASE+3,f) if throwing else ease(15,GRAB+2,f))
        for finger in ('Índice','Medio'):
            pose.offset(finger+'.Base.R',turn(25.*curl,0.,-4.*curl))
            pose.offset(finger+'.Punta.R',turn(31.*curl,0.,0.))
        for bone in rig.pose.bones:
            location,rotation,_=pose.keys.get(bone.name,Matrix.Identity(4)).decompose()
            if bone.name in previous:
                rotation.make_compatible(previous[bone.name])
            previous[bone.name]=rotation.copy()
            bone.rotation_mode='QUATERNION'
            bone.rotation_quaternion=rotation
            bone.location=location
            bone.scale=(1.,1.,1.)
            bone.keyframe_insert(data_path='rotation_quaternion',frame=f,group=bone.name)
            if bone.name=='Raíz':
                bone.keyframe_insert(data_path='location',frame=f,group=bone.name)
        if reach>.99 and (f<=RELEASE if throwing else f>=GRAB):
            contact.append((round((pad-requested).length*SCALE,4),f,tuple(round(v,3) for v in pad-requested)))
        if not throwing:
            preview.location=Vector(PICK_PROP[0][1][:3]) if f<GRAB else center+(pad-requested)
            preview.rotation_quaternion=orientation
            preview.keyframe_insert(data_path='location',frame=f)
            preview.keyframe_insert(data_path='rotation_quaternion',frame=f)
    for layer in clip.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for curve in bag.fcurves:
                    for key in curve.keyframe_points:
                        key.interpolation='BEZIER'
                        key.handle_left_type=key.handle_right_type='AUTO_CLAMPED'
    print(name, 'separación máxima palma y palo, metros:', sorted(contact,reverse=True)[:5],flush=True)
    return clip,last


def main(target):
    if bpy.context.mode!='OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    scene=bpy.context.scene
    rig=next(o for o in scene.objects if o.type=='ARMATURE' and 'Cadera' in o.data.bones and o.visible_get())
    body=scene.objects['Nilo']
    originals={a.name:PUSH['signature'](a) for a in bpy.data.actions}
    backups=bpy.data.collections.new('Rig de referencia_backup')
    scene.collection.children.link(backups)
    for obj in (rig,body):
        copy=obj.copy()
        copy.data=obj.data.copy()
        copy.name=obj.name+'_backup'
        backups.objects.link(copy)
    backups.hide_render=backups.hide_viewport=True
    for name in ('Piedra del claro · referencia','Suelo · revisión del empuje'):
        old=scene.objects.get(name)
        if old:
            old.hide_set(True)
            old.hide_render=True
    source=target/'Redes-del-sendero.blend'
    with bpy.data.libraries.load(str(source),link=False) as (available,loaded):
        loaded.objects=[name for name in available.objects if name == 'Botella · Vidrio sucio']
    preview,=loaded.objects
    preview.name='Botella · Referencia de agarre'
    scene.collection.objects.link(preview)
    preview.rotation_mode='QUATERNION'
    preview.data.transform(Matrix.Scale(1./SCALE,4) @ Matrix.Translation(Vector((.12,0.,0.))))
    track=rig.animation_data
    idle=PUSH['relaxed_arms'](rig,scene)
    assets=[make_action(scene,rig,body,idle,preview,name,throwing) for name,throwing in
            (('Nilo_Agarrar',False),('Nilo_Lanzar',True))]
    assert all(PUSH['signature'](bpy.data.actions[name])==snapshot for name,snapshot in originals.items())
    bpy.ops.object.select_all(action='DESELECT')
    rig.select_set(True)
    bpy.context.view_layer.objects.active=rig
    scene.render.fps=24
    destination=target/'Nilo-Agarrar-y-Lanzar.blend'
    for index,(clip,last) in enumerate(assets):
        track.action=clip
        scene.frame_start,scene.frame_end=1,last
        scene.frame_set(1)
        bpy.ops.export_scene.fbx(filepath=str(target/(clip.name+'.fbx')),use_selection=True,object_types={'ARMATURE'},
            axis_forward='-Z',axis_up='Y',apply_scale_options='FBX_SCALE_UNITS',add_leaf_bones=False,
            bake_anim=True,bake_anim_use_nla_strips=False,bake_anim_use_all_actions=False,bake_anim_simplify_factor=0.)
    track.action=assets[0][0]
    scene.frame_start,scene.frame_end=1,assets[0][1]
    scene.timeline_markers.clear()
    scene.timeline_markers.new('Contacto con la botella',frame=GRAB)
    scene.frame_set(GRAB)
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            view=area.spaces.active
            view.overlay.show_overlays=False
            view.region_3d.view_location=(0.,-.19,.43)
            view.region_3d.view_rotation=Vector((1.34,2.5,1.08)).to_track_quat('Z','Y')
            view.region_3d.view_distance=2.42
    bpy.ops.wm.save_as_mainfile(filepath=str(destination),compress=True)


if __name__=='__main__':
    main(Path(sys.argv[sys.argv.index('--')+1]))
