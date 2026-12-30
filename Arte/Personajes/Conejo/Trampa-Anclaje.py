"""Ajusta la red del conejo en una copia. Conserva las formas y acciones originales."""

from math import cos, pi, sin, tau
from pathlib import Path
from runpy import run_path
import sys

import bpy
from mathutils import Vector, noise


HERE = Path(__file__).resolve().parent
NET = run_path(str(HERE.parents[1] / 'Bosque' / 'Red-de-captura.py'))
EXPORT = run_path(str(HERE / 'Conejo-Exportar-Unity.py'))
ANCHOR = NET['ANCHOR']
PIN = ANCHOR - Vector((0, .18, 0))
UP = NET['UP']


def smooth(a, b, value):
    return NET['ease']((value-a)/(b-a))


def fit_bag(point, bottom, weight):
    x, y, z = point
    height = max(0., min(1., (z-bottom)/1.52))
    dx, dy = x+.17, y-.014
    belly = sin(pi * height)**.83
    neck = smooth(.52, .98, height)
    hem = 1.-smooth(0., .30, height)
    pressure = 1.+.055*sin(z*12.+y*8.)*belly+.044*cos(x*9.-z*16.)*hem
    # The area supporting the rabbit stays broad. Its front and back sit closer to the fur.
    nx = -.17 + dx*(1.06+.033*belly-.26*neck)*pressure + .063*sin(pi*height)
    ny = .014 + dy*(.76+.15*belly-.19*neck)*pressure
    nz = z+.072*hem+.049*hem*sin(x*9.5+y*4.)-.035*belly*sin(y*5.)
    # Bake a Clouds field into the existing morphs. Mesh topology and rope joins are shared.
    clouds = noise.fractal(point/.28, 1., 2., 3., noise_basis='BLENDER')
    amplitude = .015*(1.-.78*neck)
    displacement = Vector((dx,dy,.25*sin(x*13.+y*8.))).normalized()*amplitude*clouds
    return point.lerp(Vector((nx,ny,nz))+displacement,weight)


def shape_bag(group):
    for name in ('Bolsa','Nudos','Cuerda'):
        keys = group.objects[name].data.shape_keys.key_blocks
        # Reposo conserva el camuflaje. Cerrar, Izar y las formas de forcejeo se combinan en Unity.
        for key, bottom, strength in ((keys['Cerrar'], .027, .57), (keys['Izar'], 2.34, 1.)):
            for index, vertex in enumerate(key.data):
                if name == 'Cuerda' and index < 209:
                    continue
                factor = strength
                if name == 'Cuerda':
                    factor *= 1.-smooth(bottom+1.44,bottom+1.91,vertex.co.z)
                vertex.co = fit_bag(vertex.co, bottom, factor)
        if name != 'Cuerda':
            continue
        # The first 19 rings form the load-bearing rope. Keep every ring and morph aligned.
        for key in tuple(keys)[:3]:
            for i in range(19):
                t = i/18.
                for row in range(11):
                    v = key.data[i*11+row]
                    v.co.z -= .18*(1.-t)
        for key in tuple(keys)[3:]:
            for i in range(209):
                key.data[i].co.z -= .18*(1.-(i//11)/18.)


def anclaje(group):
    mesh_type, tube = NET['Mesh'], NET['tube']
    shader = NET['material']
    stake = mesh_type()
    axis = Vector((.59,.07,.805)).normalized()
    cross = axis.cross(UP).normalized()
    binormal = axis.cross(cross).normalized()
    start = PIN-axis*.113
    stem = [start+axis*u+cross*(.008*sin(u*12.)) for u in (0.,.024,.067,.128,.19,.254,.308,.354)]
    tube(stake,[stem],[.021,.047,.052,.049,.046,.041,.035,.024],(.31,.246,.172),13,3)
    thread=[]
    for i in range(86):
        t=i/85.
        turn=t*tau*2.8
        r=.048-.012*t
        thread.append(start+axis*(.051+t*.246)+(cross*cos(turn)+binormal*sin(turn))*r)
    tube(stake,[thread],[.009+.006*sin(pi*i/85.) for i in range(86)],(.344,.276,.186),8,3)
    cradle = [PIN + Vector((-.02,0.,-.086)),PIN+Vector((-.06,-.043,-.046)),
              PIN+Vector((-.026,-.042,.023)),PIN+Vector((.033,.004,.061))]
    tube(stake,[cradle],[.026,.032,.025,.017],(.33,.27,.184),10,5)
    stake.finish('Gancho tallado',shader('Talla oscura · veta y desgaste',(.045,.028,.015),
                 (.168,.111,.061),.9,.37,15),group)

    upper=mesh_type()
    top=ANCHOR+Vector((.018,.178,.043))
    path=[PIN.lerp(top,i/15.)+Vector((-.021,0,.014))*sin(pi*i/15.) for i in range(16)]
    tube(upper,[path],[.011+.002*sin(i*.8)**2 for i in range(16)],(.27,.235,.179),8,6)
    winding=[PIN+axis*(-.027+.060*i/30.)+(cross*cos(tau*1.53*i/30.)+
             binormal*sin(tau*1.53*i/30.))*.048 for i in range(31)]
    tube(upper,[winding],[.013-.003*i/30. for i in range(31)],(.30,.255,.19),8,7)
    upper.finish('Cuerda superior',shader('Fibra fina en penumbra',(.045,.036,.025),
                 (.135,.112,.083),.89,.23,51),group)


def main(target):
    target.mkdir(parents=True,exist_ok=True)
    source = HERE.parents[1] / 'Bosque' / 'Red-de-captura.blend'
    # Copies the force and opening morphs from the original rescue onto the edit of the forest net.
    EXPORT['export_net'](source, target, finish_net=finish_net)


def finish_net(group, target):
    backup = bpy.data.collections.new('Piezas del rescate_backup')
    bpy.context.scene.collection.children.link(backup)
    backup.hide_viewport = backup.hide_render = True
    for name in ('Bolsa','Nudos','Cuerda'):
        source = group.objects[name]
        clone = source.copy()
        clone.data = source.data.copy()
        clone.name = name + '_rescate_backup'
        backup.objects.link(clone)
    shape_bag(group)
    anclaje(group)
    for ob in tuple(group.objects):
        if ob.name not in ('Bolsa','Nudos','Cuerda'):
            continue
        keys = ob.data.shape_keys
        for frame, close, lift in ((1,0,0),(14,1,0),(27,.26,.74),(38,0,1),(49,0,1)):
            for name,value in (('Cerrar',close),('Izar',lift)):
                key=keys.key_blocks[name]
                key.value = value
                key.keyframe_insert(data_path='value',frame=frame)
        for curve in keys.animation_data.action.layers[0].strips[0].channelbags[0].fcurves:
            for key in curve.keyframe_points:
                key.interpolation = 'BEZIER'
                key.handle_left_type = key.handle_right_type = 'AUTO_CLAMPED'
    scene=bpy.context.scene
    scene.frame_set(38)
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            region=area.spaces.active.region_3d
            region.view_location=(0.,-.16,3.48)
            region.view_distance=6.4
            area.spaces.active.shading.color_type='MATERIAL'
    bpy.ops.wm.save_as_mainfile(filepath=str(target/'Trampa-Rescate-Anclaje.blend'))
    scene.frame_set(1)


if __name__ == '__main__':
    main(Path(sys.argv[sys.argv.index('--')+1]))
