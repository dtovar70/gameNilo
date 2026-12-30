"""Anima el tirón y el balanceo de captura sobre una copia editable de la red."""

from math import exp, pi, radians, sin, tau
from pathlib import Path
from runpy import run_path
import struct
import sys

import bpy
from mathutils import Euler


HERE = Path(__file__).resolve().parent
ACT = run_path(str(HERE/'Conejo-Atrapado.py'))
EXPORT = run_path(str(HERE/'Conejo-Exportar-Unity.py'))
ANCHOR = (-.13, -.12, 4.70)
LAST = 45
FPS = 24
# Marco, cierre, izado. El exceso breve tras tensarse se recupera antes del forcejeo.
SHAPE = ((1,0.,0.),(4,.08,0.),(6,.34,.005),(8,.92,.042),(10,.96,.110),
         (12,.92,.060),(15,.70,.240),(21,.28,.706),(26,.04,.986),
         (29,0.,1.038),(34,0.,.984),(38,0.,1.007),(45,0.,1.))


def smooth(a,b,v):
    t=max(0.,min(1.,(v-a)/(b-a)))
    return t*t*(3.-2.*t)


def keyed(bag,path,label,frames):
    curve=bag.fcurves.new(path,group_name=label)
    for frame,value in frames:
        key=curve.keyframe_points.insert(frame,value)
        key.interpolation='BEZIER'
        key.handle_left_type=key.handle_right_type='AUTO_CLAMPED'
    curve.update()
    return curve


def attach(group):
    pivot=bpy.data.objects.new('Péndulo · captura del conejo',None)
    group.objects.link(pivot)
    pivot.location=ANCHOR
    pivot.rotation_mode='XYZ'
    bpy.context.view_layer.update()
    for name in ('Bolsa','Nudos','Cuerda'):
        obj=group.objects[name]
        world=obj.matrix_world.copy()
        obj.parent=pivot
        obj.matrix_world=world
    return pivot


def animate(pivot):
    _,bag=ACT['action_bag'](pivot,'Trampa_Captura','Cierre, tirón y amortiguación',False)
    for i,name in ((1,'Cerrar'),(2,'Izar')):
        pivot[name]=0.
        keyed(bag,f'["{name}"]','Volumen',[(row[0],row[i]) for row in SHAPE])
    rocking=[[],[]]
    for frame in range(1,LAST+1):
        t=max(0.,(frame-6)/FPS)
        force=smooth(6,13,frame)*exp(-1.62*t)
        rocking[0].append(radians(4.9)*force*sin(tau*t*1.51+.49))
        rocking[1].append(radians(8.2)*force*sin(tau*t*1.36+.16))
    for i,values in enumerate(rocking):
        curve=ACT['write_curve'](bag,'rotation_euler',i,'Péndulo amortiguado',values,False)
        ACT['noise'](curve,radians(.25),LAST,11.+5.*i,2.4)
    pivot['Vibracion']=0.
    vibration=[.25*sin((f-6)*2.1)*smooth(6,9,f)*exp(-max(0.,f-9)*.21) for f in range(1,LAST+1)]
    rumble=ACT['write_curve'](bag,'["Vibracion"]',0,'Cuerda',vibration,False)
    ACT['noise'](rumble,.041,LAST,17.,1.9)
    return bag


def driver(key,pivot,prop,expression=None):
    rule=key.driver_add('value').driver
    rule.type='AVERAGE' if expression is None else 'SCRIPTED'
    var=rule.variables.new()
    var.name='pulso'
    var.type='SINGLE_PROP'
    var.targets[0].id=pivot
    var.targets[0].data_path=f'["{prop}"]'
    if expression:
        rule.expression=expression


def main(target):
    scene=bpy.context.scene
    group=bpy.data.collections['Red de captura · Senda del bosque']
    pivot=attach(group)
    action=animate(pivot)
    curves={(c.data_path,c.array_index):c for c in action.fcurves}
    with (target/'TrampaCaptura.bytes').open('wb') as output:
        output.write(struct.pack('<3i',1,FPS,LAST))
        for frame in range(1,LAST+1):
            def read(name, axis=0):
                return curves[name,axis].evaluate(frame)
            rotation=Euler([read('rotation_euler',0),read('rotation_euler',1),0.])
            output.write(struct.pack('<7f',*EXPORT['rotate'](rotation).values(),
                read('["Cerrar"]'),read('["Izar"]'),read('["Vibracion"]')))
    for name in ('Bolsa','Nudos','Cuerda'):
        keys=group.objects[name].data.shape_keys
        keys.animation_data_clear()
        keys.key_blocks['Izar'].slider_max=1.08
        for field in ('Cerrar','Izar'):
            driver(keys.key_blocks[field],pivot,field)
        driver(keys.key_blocks['Vibracion'],pivot,'Vibracion','max(0,pulso)')
        driver(keys.key_blocks['VibracionInversa'],pivot,'Vibracion','max(0,-pulso)')
    for frame,label in ((1,'Pisa la red'),(6,'Termina la zancada'),(10,'Primer tirón'),
                        (29,'Rebote'),(45,'Forcejeo')):
        scene.timeline_markers.new(label,frame=frame)
    scene.frame_start,scene.frame_end=1,LAST
    scene.frame_set(29)
    bpy.ops.object.select_all(action='DESELECT')
    pivot.select_set(True)
    bpy.context.view_layer.objects.active=pivot
    bpy.ops.wm.save_as_mainfile(filepath=str(target/'Trampa-Rescate-Captura.blend'),compress=True)


if __name__=='__main__':
    main(Path(sys.argv[sys.argv.index('--')+1]))
