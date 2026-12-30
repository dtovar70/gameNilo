"""Compone la apertura, la caída y el impacto en una escena de revisión del conejo."""

from math import cos, exp, pi, radians, sin, tau
from pathlib import Path
from random import Random
import runpy

import bpy
from mathutils import Euler, Quaternion, Vector


HERE = Path(__file__).resolve().parent
NET = runpy.run_path(str(HERE/'Trampa-Mover.py'))
ACT = NET['FORCEJEO']
Pose, sample = ACT['Pose'], ACT['sample']
ANCHOR, NEST, SCALE = NET['ANCHOR'], NET['NEST'], NET['SCALE']
ease, swing = NET['ease'], NET['swing']
action_bag, curve = ACT['action_bag'], ACT['write_curve']
NAME = 'Conejo_Caida_TrampaRota'
SCENE = '06 · Rotura y rescate'
LAST, BREAK, RELEASE, IMPACT = 112, 18, 24, 41
LAND = Vector((-.27, -.22, 0.))

OPENING = ((1, 0.), (17, 0.), (19, .13), (22, .64), (RELEASE, .92), (27, 1.),
           (32, .92), (39, 1.), (53, .95), (LAST, .95))
POSTURE = ((1, .0, 6., -5., 0.), (24, .004, 8., -4., -7.), (33, .004, 15., 3., 11.),
           (38, .001, 3., 1., 9.), (IMPACT, -.003, 1., .5, 7.), (43, -.013, 1., 4., 8.),
           (45, -.005, 1.4, -.5, 2.), (48, .001, 1.7, -2., -4.), (51, -.002, .3, 1., -1.),
           (57, .0, .6, -.65, -5.), (73, .001, 1.4, -2., -11.), (85, .002, 2.2, -3.2, -14.),
           (103, .002, 2.2, -3.2, -14.), (LAST, .002, 2.2, -3.2, -14.))


def rocking(frame):
    if frame < BREAK:
        return swing(frame-1)
    t = frame-BREAK
    base = swing(BREAK-1)
    recoil = exp(-t*.055)*sin(t*.36)
    stop = 1.-ease(18., 68., frame)
    return Euler((base.x*stop + .053*recoil, base.y*stop - .033*recoil, 0.), 'XYZ')


def position(frame):
    if frame <= RELEASE:
        return ANCHOR + rocking(frame).to_matrix() @ (NEST-ANCHOR)
    if frame < IMPACT:
        u = (frame-RELEASE)/(IMPACT-RELEASE)
        start = ANCHOR + rocking(RELEASE).to_matrix() @ (NEST-ANCHOR)
        point = start.lerp(LAND, u*u*(3.-2.*u))
        point.z = start.z * (1.-u*u)
        return point
    bounce = min(1., max(0., (frame-43.)/7.))
    return LAND + Vector((0., 0., .018*sin(pi*bounce)**1.45))


def actor_pose(rig, frame):
    pose = Pose(rig)
    pose.basis('root', Quaternion())
    height, pelvis, chest, pitch = sample(POSTURE, frame)
    air = ease(24., 30., frame) * (1.-ease(34., 40., frame))
    yaw = 25.*ease(68., 87., frame)
    rattle = ease(51.,55.,frame) * (1.-ease(63.,73.,frame))
    shake = sin((frame-52.)*tau/6.7) * rattle

    def torso(lift):
        pose.tilt('hips', (pelvis, 1.3*air, 0.), (0., 0., lift))
        pose.tilt('spine', (.40*chest, -1.3*air, 1.5*shake))
        pose.tilt('chest', (.60*chest, 0., .08*yaw+1.6*shake))

    torso(height)
    # Antes y después del rebote, la alzada se ajusta al alcance real de las patas.
    if frame >= 39:
        corrections = [0.]
        for side in ('L', 'R'):
            a, b, foot = f'front_leg.{side}', f'forearm.{side}', f'front_paw.{side}'
            vector = pose.convert(a, Quaternion().to_matrix().to_4x4()).translation-pose.bones[foot].head_local
            reach = pose.bones[a].length+pose.bones[b].length-.001
            corrections.append(vector.z-max(0., reach*reach-vector.x*vector.x-vector.y*vector.y)**.5)
        torso(height-max(corrections))
    pose.tilt('neck', (.25*pitch, 3.9*shake, .24*yaw+2.*shake))
    head = (Quaternion((0.,0.,1.), radians(yaw+12.*shake)) @ Quaternion((1.,0.,0.), radians(pitch+4.*shake))
            @ Quaternion((0.,-1.,0.), radians(ease(74.,91.,frame)*6.)))
    pose.orient('head', head @ pose.bones['head'].matrix_local.to_quaternion())

    for side, sign in (('L', 1), ('R', -1)):
        for axes, front in ((('front_leg','forearm','front_paw'), True),
                            (('back_leg','back_shin','back_paw'), False)):
            upper, lower, foot = (f'{part}.{side}' for part in axes)
            if air > .0001:
                target = pose.bones[foot].head_local + Vector((sign*.006*air, (-.043 if front else .031)*air, .066*air))
                ACT['paw'](pose, upper, lower, foot, target, -17.*air, sign, front)
            else:
                pose.hold_paw(upper, lower, foot)
        tick = sin((frame-54.-.8*sign)*tau/6.7)*rattle
        impact = ACT['pulse'](frame, 44., 5., period=500.)
        pose.tilt(f'ear.{side}', (-21.*air-13.*impact+9.*tick, sign*(3.*air+3.5*tick), 4.*tick))
        pose.tilt(f'ear_tip.{side}', (-12.*air-8.*impact+13.*tick, sign*4.*tick, 0.))
    pose.tilt('tail', (-8.*air+3.5*shake, 0., 4.5*shake))

    channels = pose.channels
    blend = ease(20., 39., frame)
    if blend < 1.:
        old = ACT['perform'](rig, frame-1)
        for key, value in channels.items():
            channels[key] = old[key].slerp(value, blend) if key[1]=='rotation' else Vector(old[key]).lerp(Vector(value),blend)
    roll = 7.8*sin(pi*ease(RELEASE, IMPACT, frame))
    if frame <= RELEASE:
        root = rocking(frame).to_quaternion()
    else:
        root = rocking(RELEASE).to_quaternion().slerp(Quaternion(), ease(RELEASE,IMPACT,frame))
        root = root @ Quaternion((.84,.54,0.), radians(roll))
    rest = rig.data.bones['root'].matrix_local.to_quaternion()
    channels[('root','rotation')] = rest.inverted() @ root @ rest
    channels[('root','location')] = tuple(rest.inverted() @ (position(frame)/SCALE))
    return channels


def islands(mesh):
    """Las hebras ya son islas independientes en la malla original de la red."""
    groups = list(range(len(mesh.vertices)))

    def top(i):
        while groups[i] != i:
            groups[i] = groups[groups[i]]
            i = groups[i]
        return i

    for edge in mesh.edges:
        a, b = edge.vertices
        groups[top(a)] = top(b)
    return [top(index) for index in range(len(groups))]


def open_bottom(pivot, parts):
    pivot['Apertura'] = 0.
    pivot.id_properties_ui('Apertura').update(min=0., max=1.)
    center = Vector((-.18, -.015, 0.))
    for part in ('Bolsa','Nudos'):
        obj = parts[part]
        raised = [key.co.copy() for key in obj.data.shape_keys.key_blocks['Izar'].data]
        groups = islands(obj.data)
        normal = {}
        for index, pos in zip(groups, raised):
            radial = Vector((pos.x,pos.y,0.))-center
            normal[index] = normal.get(index,Vector())+radial
        deltas = []
        for group, pos in zip(groups, raised):
            band = 1.-ease(2.57,3.30,pos.z)
            direction = normal[group].normalized()
            if direction.length_squared < .01:
                direction = Vector((1.,0.,0.))
            side = 1. if direction.x >= 0. else -1.
            direction = (direction+Vector((.43*side, 0., 0.))).normalized()
            sag = -.105 + .11*sin(pos.y*9. + side*.8)
            deltas.append((direction*.635+Vector((0.,0.,sag)))*band)
        NET['shape_driver'](obj, pivot, 'Fondo abierto · hebras separadas', 'Apertura', deltas)


def break_action(pivot):
    action, bag = action_bag(pivot, 'Trampa_Romper', 'Costura, apertura y retroceso', False)
    frame = range(1,LAST+1)
    for axis in range(2):
        curve(bag,'rotation_euler',axis,'Péndulo',[rocking(f)[axis] for f in frame],False)
    curve(bag,'["Apertura"]',0,'Apertura',[sample(OPENING,f)[0] for f in frame],False)
    for prop, side in (('Empuje L',0),('Empuje R',1)):
        curve(bag,f'["{prop}"]',0,'Tensión',[ACT['pressures'](f-1)[side]*(1.-ease(17.,25.,f)) for f in frame],False)
    curve(bag,'["Tension"]',0,'Tensión',[.20-.42*ease(18.,24.,f)+.22*ease(27.,36.,f) for f in frame],False)
    curve(bag,'["Vibracion"]',0,'Cuerdas',
        [sin((f-17.)*1.2)*ease(17.,20.,f)*(1.-ease(23.,40.,f))*.32 for f in frame],False)
    return action


def impact_leaves(scene, material):
    rng = Random(3047)
    collection = bpy.data.collections.new('Hojarasca · impacto de aterrizaje')
    scene.collection.children.link(collection)
    action = bpy.data.actions.new('Hojas_Impacto_Conejo')
    action.use_fake_user = True
    tracks = action.layers.new('Hojas levantadas al tocar el suelo').strips.new(type='KEYFRAME')
    for index in range(18):
        length = rng.uniform(.075,.155)
        mesh = bpy.data.meshes.new(f'Hoja doblada {index+1:02}')
        outline = [(-.54,0,0),(-.18,-.29,.054),(.18,-.22,.015),(.55,0,-.115),(.16,.28,.021),(-.20,.31,.088)]
        mesh.from_pydata([tuple(length*x for x in p) for p in (*outline,(0.,0.,.121))],[],
            [(6,i,(i+1)%6) for i in range(6)])
        mesh.materials.append(material)
        paint = mesh.color_attributes.new(name='Pintura',type='BYTE_COLOR',domain='POINT')
        tone = rng.choice(((.43,.32,.196),(.50,.398,.25),(.32,.29,.202),(.50,.48,.30)))
        for point in paint.data:
            point.color_srgb = (*(c*rng.uniform(.85,1.04) for c in tone),1.)
        mesh.color_attributes.active_color = paint
        ob = bpy.data.objects.new(mesh.name,mesh)
        collection.objects.link(ob)
        ob.rotation_mode = 'XYZ'
        slot = action.slots.new('OBJECT',ob.name)
        state = ob.animation_data_create()
        state.action,state.action_slot = action,slot
        bag = tracks.channelbags.new(slot)
        angle = index*2.399963+rng.uniform(-.32,.32)
        outward = Vector((cos(angle),sin(angle),0.))
        origin = LAND+outward*rng.uniform(.095,.235)
        vx, vz, drag = rng.uniform(.40,.95), rng.uniform(.85,2.05), rng.uniform(3.7,5.1)
        flight = 2.*vz/drag
        turn = Vector((rng.uniform(-6.,6.),rng.uniform(-4.,4.),rng.uniform(-7.,7.)))
        rest_angle = Vector((rng.uniform(-.3,.3),rng.uniform(-.26,.26),rng.uniform(0.,tau)))
        start = IMPACT + rng.choice((0,0,1,2,3))
        travel, roll, visibility = [], [], []
        for f in range(1,LAST+1):
            seconds = min(flight,max(0.,(f-start)/24.))
            float_up = max(0.,vz*seconds-.5*drag*seconds*seconds)
            travel.append(origin+outward*(vx*(1.-exp(-2.4*seconds))/2.4)+Vector((0.,0.,.019+float_up)))
            roll.append(rest_angle+turn*(seconds-seconds*seconds/(2.*flight)))
            visibility.append(0. if f < start else 1.)
        for i in range(3):
            curve(bag,'location',i,'Trayectoria',[v[i] for v in travel],False)
            curve(bag,'rotation_euler',i,'Trayectoria',[v[i] for v in roll],False)
            hide = curve(bag,'scale',i,'Salida',visibility,False)
            for key in hide.keyframe_points:
                key.interpolation = 'CONSTANT'


def camera_follow(camera):
    for f,z,scale in ((1,3.42,3.46),(18,3.36,3.46),(24,3.08,3.91),(30,2.46,3.79),
            (35,1.52,2.96),(39,.67,2.02),(44,.37,1.45),(54,.31,1.24),(LAST,.31,1.24)):
        look = Vector((-.205,-.15,z))
        # Al bajar, rodea la raíz del primer plano para dejar libres las patas y las hojas.
        offset = Vector((3.3,-7.35,1.02)).lerp(Vector((5.78,-5.84,2.21)),ease(32.,46.,f))
        camera.location = look+offset
        camera.rotation_euler = (look-camera.location).to_track_quat('-Z','Y').to_euler()
        camera.data.ortho_scale = scale
        camera.keyframe_insert(data_path='location',frame=f)
        camera.keyframe_insert(data_path='rotation_euler',frame=f)
        camera.data.keyframe_insert(data_path='ortho_scale',frame=f)
    for owner in (camera,camera.data):
        data = owner.animation_data
        for layer in data.action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for channel in bag.fcurves:
                        for key in channel.keyframe_points:
                            key.handle_left_type = key.handle_right_type = 'AUTO_CLAMPED'


def main():
    source = Path(bpy.data.filepath)
    target = source.with_name('Conejo-Rescate.blend')
    if source.name != 'Conejo-Trampa-Mover.blend' or target.exists():
        raise RuntimeError('Abre la copia con la red sincronizada para crear el rescate.')
    scene = bpy.data.scenes.new(SCENE)
    scene.frame_start, scene.frame_end = 1, LAST
    rig = NET['clone_rabbit'](scene, 'Rescate', bpy.data.actions['Conejo_Atrapado'])
    actor = ACT['write_pose'](rig, NAME, 'Caída, aterrizaje y recuperación',
        [actor_pose(rig, f) for f in range(1,LAST+1)], False, animate_root=True)
    pivot, parts = NET['add_net'](scene, 'Rescate')
    NET['add_tension'](pivot,parts)
    open_bottom(pivot,parts)
    break_action(pivot)
    impact_leaves(scene,parts['Hojas del borde'].data.materials[0])
    camera = NET['studio'](scene, 'rescate', (-.18,-.15,3.42), 3.46)
    scene.objects['Suelo de revisión · rescate'].location.z = .018
    camera_follow(camera)
    for f, event in ((BREAK,'Rotura'),(RELEASE,'Caída'),(IMPACT,'Impacto · hojas'),(54,'Sacudida'),(83,'Mira a Nilo')):
        scene.timeline_markers.new(event,frame=f)
    NET['select_scene'](scene, rig, (-.18,-.15,3.42), 4.9)
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            area.spaces.active.region_3d.view_perspective = 'CAMERA'
    assert rig.parent is None and actor.name==NAME
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)
    print(f'{NAME}: {LAST} fotogramas, apertura {BREAK}, caída {RELEASE}, impacto {IMPACT}.',flush=True)


if __name__=='__main__':
    main()
