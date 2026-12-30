"""Modela la vibración de la cuerda vacía y exporta el ciclo de viento."""

from math import radians, sin, tau
from pathlib import Path
from runpy import run_path
import struct
import sys

import bpy
from mathutils import Euler, Vector, noise


HERE=Path(__file__).resolve().parent
ACT=run_path(str(HERE/'Conejo-Atrapado.py'))
CAPTURE=run_path(str(HERE/'Trampa-Captura.py'))
EXPORT=run_path(str(HERE/'Conejo-Exportar-Unity.py'))
FRAMES=151
FPS=24


def flutter_shapes(group):
    for name in ('Bolsa','Nudos','Cuerda'):
        obj=group.objects[name]
        keys=obj.data.shape_keys.key_blocks
        # Usa el perfil de la red ya izada como coordenadas del desplazamiento de nubes.
        basis=keys['Reposo']
        shape=keys['Izar']
        offsets=[]
        for vertex in shape.data:
            point=vertex.co
            wake=1.-CAPTURE['smooth'](3.26,4.68,point.z)
            nibble=.017 if name!='Cuerda' else .009
            sample=noise.noise_vector(point/.224,noise_basis='BLENDER')
            offsets.append(Vector((sample.x,sample.y,.42*sample.z))*(nibble*wake))
        for name,sign in (('VientoFibras',1.),('VientoInverso',-1.)):
            key=obj.shape_key_add(name=name,from_mix=False)
            key.data.foreach_set('co',[v for p,offset in zip(basis.data,offsets) for v in p.co+sign*offset])


def action(pivot,path):
    _,bag=ACT['action_bag'](pivot,'Trampa_Viento','Ráfaga, demora y regreso',True)
    x,y,fibers=[],[],[]
    for f in range(FRAMES):
        t=tau*f/(FRAMES-1)
        x.append(radians(3.72)*sin(t-.40+.25*sin(t*2.)) + radians(.86)*sin(3.*t+.33))
        y.append(radians(4.63)*sin(t-1.25+.28*sin(t*3.)) + radians(.94)*sin(t*2.-.28))
        fibers.append((.41+.28*sin(t-.70))*sin(t*9.+.84*sin(t*2.)))
    for i,values in enumerate((x,y)):
        curve=ACT['write_curve'](bag,'rotation_euler',i,'Péndulo',values,True)
        ACT['noise'](curve,radians(.19),FRAMES,31.+i*17.,7.2)
    pivot['Viento']=0.
    pulse=ACT['write_curve'](bag,'["Viento"]',0,'Vibración de fibras',fibers,True)
    ACT['noise'](pulse,.12,FRAMES,92.,4.5)
    roll, yaw, flutter=bag.fcurves
    with path.open('wb') as out:
        out.write(struct.pack('<3i',1,FPS,FRAMES))
        for frame in range(1,FRAMES+1):
            rotation=Euler((roll.evaluate(frame),yaw.evaluate(frame),0.))
            out.write(struct.pack('<5f',*EXPORT['rotate'](rotation).values(),flutter.evaluate(frame)))
    for curve in bag.fcurves:
        assert abs(curve.evaluate(1)-curve.evaluate(FRAMES))<.00008


def main(target):
    scene=bpy.context.scene
    group=bpy.data.collections['Red de captura · Senda del bosque']
    flutter_shapes(group)
    scene.frame_set(1)
    EXPORT['export'](list(group.objects),target/'RedRescate.fbx',False)
    pivot=CAPTURE['attach'](group)
    action(pivot,target/'TrampaViento.bytes')
    for name in ('Bolsa','Nudos','Cuerda'):
        keys=group.objects[name].data.shape_keys
        keys.animation_data_clear()
        keys.key_blocks['Cerrar'].value=0.
        keys.key_blocks['Izar'].value=1.
        if 'Apertura' in keys.key_blocks:
            keys.key_blocks['Apertura'].value=.95
        CAPTURE['driver'](keys.key_blocks['VientoFibras'],pivot,'Viento','max(0,pulso)')
        CAPTURE['driver'](keys.key_blocks['VientoInverso'],pivot,'Viento','max(0,-pulso)')
    for name in ('Camuflaje','Rodada'):
        group.objects[name].hide_set(True)
        group.objects[name].hide_render=True
    scene.timeline_markers.clear()
    scene.timeline_markers.new('Red vacía · viento',frame=1)
    scene.timeline_markers.new('Fin del bucle',frame=FRAMES)
    scene.frame_end=FRAMES
    scene.frame_set(32)
    bpy.ops.object.select_all(action='DESELECT')
    pivot.select_set(True)
    bpy.context.view_layer.objects.active=pivot
    bpy.ops.wm.save_as_mainfile(filepath=str(target/'Trampa-Rescate-Viento.blend'),compress=True)


if __name__=='__main__':
    main(Path(sys.argv[sys.argv.index('--')+1]))
