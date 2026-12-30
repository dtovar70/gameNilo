"""Añade la espera y la huida del conejo como acciones independientes."""

from math import radians, sin, tau
from pathlib import Path
from runpy import run_path
import sys

import bpy
from mathutils import Euler, Quaternion, Vector


HERE=Path(__file__).resolve().parent
EXP=run_path(str(HERE/'Conejo-Exportar-Unity.py'))
ACT=run_path(str(HERE/'Conejo-Atrapado.py'))
NET=run_path(str(HERE/'Trampa-Mover.py'))
WAIT=61
FLEE=64
TURN=15


def smooth(a,b,frame):
    t=max(0.,min(1.,(frame-a)/(b-a)))
    return t*t*(3.-2.*t)


def read_pose(rig, action, frame):
    result={}
    for bone in rig.pose.bones:
        track, mode = bone.path_from_id(), bone.rotation_mode
        result[bone.name,'location']=Vector(EXP['channel'](action,track+'.location',3,frame,(0.,)*3))
        if mode=='QUATERNION':
            turn=Quaternion(EXP['channel'](action,track+'.rotation_quaternion',4,frame,(1.,0.,0.,0.)))
        else:
            turn=Euler(EXP['channel'](action,track+'.rotation_euler',3,frame,(0.,)*3),mode).to_quaternion()
        result[bone.name,'rotation']=turn.normalized()
    return result


def tilt(rig,pose,bone,axis,angle):
    basis=rig.pose.bones[bone].bone.matrix_local.to_quaternion()
    local=basis.inverted() @ Quaternion(axis,radians(angle)) @ basis
    pose[bone,'rotation']=pose[bone,'rotation'] @ local


def breathing(rig,thank,frame):
    phase=tau*(frame-1)/(WAIT-1)
    on=sin(phase/2.)**2
    pose={key:value.copy() for key,value in thank.items()}
    tilt(rig,pose,'chest',(1,0,0),1.45*on*sin(phase*1.65))
    tilt(rig,pose,'head',(0,1,0),1.2*on*sin(phase))
    tilt(rig,pose,'ear.L',(1,0,0),3.5*on*sin(phase*2.38))
    tilt(rig,pose,'ear.R',(1,0,0),2.8*on*sin(phase*3.21+.7))
    tilt(rig,pose,'tail',(0,0,1),1.9*on*sin(phase*4.34))
    return pose


def fleeing(rig,thank,run,frame):
    weight=smooth(1.,TURN,frame)
    # Starts gathering the paws under its body and accelerates on the first hop.
    stride=max(0.,frame-10.)*1.37
    moving=read_pose(rig,run,1.+stride%28.)
    pose={key: (thank[key].slerp(value,weight) if key[1]=='rotation' else thank[key].lerp(value,weight))
          for key,value in moving.items()}
    tilt(rig,pose,'head',(0,0,1),-12.*smooth(1,7,frame)*(1.-smooth(8,17,frame)))
    tilt(rig,pose,'hips',(1,0,0),-3.5*sin(weight*3.14159))
    return pose


def review(thanks,idle,flee):
    scene=bpy.data.scenes.new('07 · Mirada y huida')
    scene.frame_start,scene.frame_end=1,196
    rig=NET['clone_rabbit'](scene,'Despedida',thanks)
    state=rig.animation_data
    state.action=None
    assembly=state.nla_tracks.new()
    assembly.name='Agradece, escucha y se marcha'
    for start,action,length in ((1,thanks,72),(73,idle,60),(133,flee,63)):
        strip=assembly.strips.new(action.name,start,action)
        strip.scale=length/(action.frame_range.y-action.frame_range.x)
        strip.action_slot=action.slots[0]
    carrier=bpy.data.objects.new('Desplazamiento de salida',None)
    scene.collection.objects.link(carrier)
    rig.parent=carrier
    for f,yaw,point in ((1,0.,(0.,0.,0.)),(133,0.,(0.,0.,0.)),(147,1.24,(0.,0.,0.)),
                        (158,1.37,(.64,-.19,0.)),(175,1.57,(2.41,-.54,0.)),(196,1.71,(5.7,-.93,0.))):
        carrier.rotation_euler.z=yaw
        carrier.location=point
        carrier.keyframe_insert(data_path='rotation_euler',frame=f)
        carrier.keyframe_insert(data_path='location',frame=f)
    for curve in carrier.animation_data.action.layers[0].strips[0].channelbags[0].fcurves:
        for key in curve.keyframe_points:
            key.interpolation='BEZIER'
            key.handle_left_type=key.handle_right_type='AUTO_CLAMPED'
    for frame,label in ((1,'Agradece'),(73,'Escucha a Nilo'),(133,'Gira'),(147,'Sale a la sombra')):
        scene.timeline_markers.new(label,frame=frame)
    NET['studio'](scene,'despedida',(1.28,-.22,.44),5.9)
    NET['select_scene'](scene,rig,(.7,0.,.42),5.8)
    scene.frame_set(88)
    return scene


def main(target):
    source=bpy.data.scenes['Conejo · revisión de modelo']
    bpy.context.window.scene=source
    rig=source.objects[EXP['ROOT']]
    thanks=bpy.data.actions['Conejo_Agradecer']
    run=bpy.data.actions['Conejo_Correr']
    final=read_pose(rig,EXP['action_curves'](thanks),92)
    tracks=EXP['action_curves'](run)
    idle=ACT['write_pose'](rig,'Conejo_Atento','Respiración y orejas',
        [breathing(rig,final,f) for f in range(1,WAIT+1)],True)
    flee=ACT['write_pose'](rig,'Conejo_Huir','Giro, apoyo y partida',
        [fleeing(rig,final,tracks,f) for f in range(1,FLEE+1)],False)
    review(thanks,idle,flee)
    bpy.ops.wm.save_as_mainfile(filepath=str(target/'Conejo-Rescate-Salida.blend'),compress=True)
    bpy.context.window.scene=source
    meshes=[ob for ob in bpy.data.collections['Conejo · modelo editable'].objects if ob.type=='MESH']
    EXP['bake_rabbit'](source,rig,meshes,target,(*EXP['CLIPS'],(idle.name,WAIT),(flee.name,FLEE)))


if __name__=='__main__':
    main(Path(sys.argv[sys.argv.index('--')+1]))
