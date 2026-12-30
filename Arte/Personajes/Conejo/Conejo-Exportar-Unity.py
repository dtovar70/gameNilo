"""Exporta el conejo animado y la copia de la red del primer claro para Unity."""

from pathlib import Path
import struct
import sys

import bpy
from mathutils import Euler, Matrix, Quaternion, Vector


CLIPS = (('Conejo_Correr', 29), ('Conejo_Atrapado', 73),
         ('Conejo_Caida_TrampaRota', 112), ('Conejo_Agradecer', 92))
AXES = Matrix(((-1.,0.,0.),(0.,0.,1.),(0.,-1.,0.)))
ROOT = 'Conejo · esqueleto'
SHAPES = {'Tensión':'Tension','Presión izquierda':'EmpujeL','Presión derecha':'EmpujeR',
          'Vibración de las fibras':'Vibracion','Fondo abierto · hebras separadas':'Apertura'}


def action_curves(action):
    bag = action.layers[0].strips[0].channelbags[0]
    return {(c.data_path,c.array_index):c for c in bag.fcurves}


def channel(curves, path, size, frame, default):
    return [curves[path,i].evaluate(frame) if (path,i) in curves else default[i] for i in range(size)]


def vector(point):
    return dict(zip(('x','y','z'), (round(value,6) for value in point)))


def rotate(rotation):
    q = (AXES @ rotation.to_matrix() @ AXES.inverted()).to_quaternion()
    return {name:round(getattr(q,name),7) for name in ('x','y','z','w')}


def track(name, frame, count):
    curves = action_curves(bpy.data.actions[name])
    frames = []
    for f in range(frame,frame+count):
        get = lambda path: channel(curves, f'["{path}"]',1,f,(0.,))[0]
        rotation = Euler(channel(curves,'rotation_euler',3,f,(0.,0.,0.)),'XYZ')
        frames.append({'swing':rotate(rotation),'tension':round(get('Tension'),6),
                       'left':round(get('Empuje L'),6),'right':round(get('Empuje R'),6),
                       'vibration':round(get('Vibracion'),6),'opening':round(get('Apertura'),6)})
    return frames


def write_motion(data, target):
    with (target / 'RescateMovimiento.bytes').open('wb') as stream:
        stream.write(struct.pack('<4i', 1, data['fps'], data['impactFrame'], data['loosenFrame']))
        for key in ('anchor', 'nest'):
            stream.write(struct.pack('<3f', *data[key].values()))
        for key in ('struggle', 'opening'):
            poses = data[key]
            stream.write(struct.pack('<i', len(poses)))
            for pose in poses:
                weights = (pose[key] for key in ('tension', 'left', 'right', 'vibration', 'opening'))
                stream.write(struct.pack('<9f', *pose['swing'].values(), *weights))
        stream.write(struct.pack('<i', len(data['fall'])))
        for pose in data['fall']:
            stream.write(struct.pack('<7f', *pose['point'].values(), *pose['turn'].values()))


def export_data(rig,target):
    root = rig.pose.bones['root']
    rest = root.bone.matrix_local.to_quaternion()
    path = root.path_from_id()
    curves = action_curves(bpy.data.actions['Conejo_Caida_TrampaRota'])
    poses=[]
    for f in range(1,113):
        point = rest @ Vector(channel(curves,path+'.location',3,f,(0.,0.,0.))) * 1.20
        turn = rest @ Quaternion(channel(curves,path+'.rotation_quaternion',4,f,(1.,0.,0.,0.))) @ rest.inverted()
        poses.append({'point':vector(AXES@point), 'turn':rotate(turn)})
    data = {'fps':24, 'impactFrame':41, 'loosenFrame':18,
            'anchor':vector(AXES@Vector((-.13,-.12,4.88))),
            'nest':vector(AXES@Vector((-.19,-.087,2.414))),
            'struggle':track('Trampa_Mover',1,73),'opening':track('Trampa_Romper',1,112),'fall':poses}
    write_motion(data, target)


def export(objects,path,animated):
    bpy.ops.object.select_all(action='DESELECT')
    for ob in objects:
        ob.hide_set(False)
        ob.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.export_scene.fbx(filepath=str(path),use_selection=True,object_types={'MESH','ARMATURE'},
        use_mesh_modifiers=False, add_leaf_bones=False, axis_forward='-Z',axis_up='Y',
        apply_scale_options='FBX_SCALE_UNITS',colors_type='LINEAR',prioritize_active_color=True,
        mesh_smooth_type='FACE',use_triangles=True,bake_anim=animated,bake_anim_use_all_actions=False,
        bake_anim_use_nla_strips=False,bake_anim_force_startend_keying=True,bake_anim_simplify_factor=0.)


def bake_rabbit(scene,rig,meshes,target,clips=CLIPS):
    current_modes = {bone.name:bone.rotation_mode for bone in rig.pose.bones}
    samples={}
    offset=1
    for title,num in clips:
        source=action_curves(bpy.data.actions[title])
        for bone in rig.pose.bones:
            mode=current_modes[bone.name]
            path=bone.path_from_id()
            values=samples.setdefault(bone.name,[])
            for frame in range(1,num+1):
                if mode=='QUATERNION':
                    q=Quaternion(channel(source,path+'.rotation_quaternion',4,frame,(1.,0.,0.,0.)))
                else:
                    q=Euler(channel(source,path+'.rotation_euler',3,frame,(0.,0.,0.)),mode).to_quaternion()
                p=channel(source,path+'.location',3,frame,(0.,0.,0.))
                if bone.name=='root':
                    # La trayectoria se adapta al suelo real en Unity, aparte del gesto de las patas.
                    q,p=Quaternion(),(0.,0.,0.)
                if values and q.dot(values[-1][1])<0:
                    q.negate()
                values.append((p,q.normalized()))
        print(f'{title}: {offset}–{offset+num-1} en la importación',flush=True)
        offset+=num

    rig.animation_data_clear()
    bpy.ops.object.select_all(action='DESELECT')
    rig.data.pose_position='REST'
    for mesh in meshes:
        if mesh.data.users > 1:
            mesh.data = mesh.data.copy()
        bpy.context.view_layer.objects.active=mesh
        mesh.select_set(True)
        # Aplica la geometría en reposo. Conserva el esqueleto y los pesos para animación.
        for mod in list(mesh.modifiers):
            if mod.type!='ARMATURE':
                bpy.ops.object.modifier_apply(modifier=mod.name)
        mesh.select_set(False)
        assert all(m.type=='ARMATURE' for m in mesh.modifiers)
        assert mesh.data.color_attributes.active_color
    rig.data.pose_position='POSE'
    action=bpy.data.actions.new('ConejoTimeline')
    slot=action.slots.new('OBJECT',rig.name)
    animation=rig.animation_data_create()
    animation.action,animation.action_slot=action,slot
    bag=action.layers.new('Acciones').strips.new(type='KEYFRAME').channelbags.new(slot)
    for bone in rig.pose.bones:
        bone.rotation_mode='QUATERNION'
        bone.matrix_basis=Matrix.Identity(4)
        for index,prop in enumerate(('location','rotation_quaternion')):
            for component in range(3+index):
                curve=bag.fcurves.new(bone.path_from_id(prop),index=component,group_name=bone.name)
                points=[value for f,p in enumerate(samples[bone.name],1) for value in (f,p[index][component])]
                curve.keyframe_points.add(len(points)//2)
                curve.keyframe_points.foreach_set('co',points)
                for key in curve.keyframe_points:
                    key.interpolation='LINEAR'
                curve.update()
    scene.name = 'ConejoTimeline'
    scene.frame_start,scene.frame_end=1,offset-1
    scene.frame_set(1)
    export([rig,*meshes],target/'ConejoAnimado.fbx',True)


def export_net(source,target,finish_net=None):
    review=bpy.data.scenes['06 · Rotura y rescate']
    source_shapes={}
    for name in ('Bolsa','Nudos','Cuerda'):
        ob=review.objects[f'{name} · Rescate']
        values=ob.data.shape_keys.key_blocks
        source_shapes[name]={SHAPES[b.name]:[v.co.copy() for v in b.data] for b in values if b.name in SHAPES}
    bpy.ops.wm.open_mainfile(filepath=str(source))
    scene=bpy.context.scene
    if bpy.context.object and bpy.context.object.mode!='OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    collection=bpy.data.collections['Red de captura · Senda del bosque']
    for ob in collection.objects:
        assert not ob.modifiers
        if ob.name not in source_shapes:
            continue
        keys=ob.data.shape_keys
        keys.animation_data_clear()
        for b in keys.key_blocks:
            b.value=0.
        basis=keys.key_blocks['Reposo']
        for name,points in source_shapes[ob.name].items():
            assert len(points)==len(basis.data)
            key=ob.shape_key_add(name=name,from_mix=False)
            key.data.foreach_set('co',[value for p in points for value in p])
            if name in {'Tension','Vibracion'}:
                opposite=ob.shape_key_add(name=name+'Inversa',from_mix=False)
                opposite.data.foreach_set('co',[value for b,p in zip(basis.data,points) for value in 2.*b.co-p])
    if finish_net:
        finish_net(collection, target)
    export(list(collection.objects),target/'RedRescate.fbx',False)


def main():
    output, net_source=map(Path,sys.argv[sys.argv.index('--')+1:])
    output.mkdir(parents=True,exist_ok=True)
    scene=bpy.data.scenes['Conejo · revisión de modelo']
    bpy.context.window.scene=scene
    rig=scene.objects[ROOT]
    if bpy.context.object and bpy.context.object.mode!='OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    meshes=[ob for ob in bpy.data.collections['Conejo · modelo editable'].objects if ob.type=='MESH']
    export_data(rig,output)
    bake_rabbit(scene,rig,meshes,output)
    export_net(net_source,output)


if __name__=='__main__':
    main()
