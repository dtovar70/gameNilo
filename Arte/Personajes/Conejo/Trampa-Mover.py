"""Usa la red existente y sincroniza su movimiento con Conejo_Atrapado."""

from math import radians, sin, tau
from pathlib import Path
import runpy

import bpy
from mathutils import Euler, Vector


HERE = Path(__file__).resolve().parent
FORCEJEO = runpy.run_path(str(HERE/'Conejo-Atrapado.py'))
RIG = FORCEJEO['RIG']
PERIOD = FORCEJEO['PERIOD']
pressures = FORCEJEO['pressures']
action_bag = FORCEJEO['action_bag']
write_curve = FORCEJEO['write_curve']
noise = FORCEJEO['noise']
NET_SCENE = '05 · Forcejeo dentro de la red'
REST_SCENE = 'Conejo · revisión de modelo'
ACTOR = 'Conejo · modelo editable'
ANCHOR = Vector((-.13, -.12, 4.88))
NEST = Vector((-.19, -.087, 2.414))
SCALE = 1.20
NET_PARTS = ('Bolsa', 'Nudos', 'Cuerda')
PROPERTY = {'Tensión': 'Tension', 'Presión izquierda': 'Empuje L',
            'Presión derecha': 'Empuje R', 'Vibración de las fibras': 'Vibracion'}


def ease(start, end, x):
    t = min(1., max(0., (x-start)/(end-start)))
    return t*t*(3.-2.*t)


def swing(frame):
    theta = tau * (frame % PERIOD) / PERIOD
    delayed_left, delayed_right = pressures(frame-2.6)
    return Euler(tuple(map(radians, (3.72*sin(theta-.64) + 1.12*(delayed_left+delayed_right-.52),
        4.98*sin(theta-1.26) + 1.14*(delayed_right-delayed_left), 0.))), 'XYZ')


def clone_rabbit(scene, tag, action):
    """Una instancia editable con rig y portador propios. Comparte las mallas y materiales."""
    character = bpy.data.collections.new(f'Conejo · {tag}')
    scene.collection.children.link(character)
    originals = bpy.data.collections[ACTOR]
    copies = {obj.name: obj.copy() for obj in originals.objects}
    for original in originals.objects:
        copy = copies[original.name]
        copy.name = f'{original.name} · {tag}'
        character.objects.link(copy)
        if original.parent:
            copy.parent = copies[original.parent.name]
            copy.matrix_parent_inverse = original.matrix_parent_inverse.copy()
        for mod in copy.modifiers:
            if mod.type == 'ARMATURE':
                mod.object = copies[mod.object.name]
    rig = copies[RIG]
    rig.animation_data_clear()
    state = rig.animation_data_create()
    state.action, state.action_slot = action, action.slots[0]
    rig.location = (0., 0., 0.)
    rig.rotation_mode = 'XYZ'
    rig.rotation_euler = (0., 0., 0.)
    rig.scale = (SCALE,) * 3
    return rig


def net_source():
    for path in (HERE / 'Red-de-captura.blend', HERE.parents[1] / 'Bosque' / 'Red-de-captura.blend'):
        if path.exists():
            return path
    raise FileNotFoundError('Red-de-captura.blend')


def add_net(scene, tag):
    collection = bpy.data.collections.new(f'Red de captura · {tag}')
    scene.collection.children.link(collection)
    with bpy.data.libraries.load(str(net_source()), link=False) as (source, target):
        names = (*NET_PARTS, 'Rama', 'Hojas del borde')
        assert set(names) <= set(source.objects)
        target.objects = list(names)
    pivot = bpy.data.objects.new(f'Anclaje superior · {tag}', None)
    pivot.empty_display_type = 'PLAIN_AXES'
    pivot.empty_display_size = .25
    pivot.location = ANCHOR
    pivot.rotation_mode = 'XYZ'
    collection.objects.link(pivot)
    parts = dict(zip(names, target.objects))
    for part, obj in parts.items():
        obj.name = f'{part} · {tag}'
        collection.objects.link(obj)
        if part in NET_PARTS:
            obj.parent = pivot
            obj.location -= ANCHOR
            keys = obj.data.shape_keys
            keys.animation_data_clear()
            keys.key_blocks['Cerrar'].value = 0.
            keys.key_blocks['Izar'].value = 1.
    return pivot, parts


def shape_driver(obj, pivot, name, prop, packed):
    """Guarda solo el delta respecto de la malla izada y lo controla desde el anclaje."""
    keys = obj.data.shape_keys
    rest = keys.key_blocks['Reposo']
    key = obj.shape_key_add(name=name, from_mix=False)
    key.relative_key = rest
    coords = [c for p, d in zip(rest.data, packed) for c in p.co+d]
    key.data.foreach_set('co', coords)
    key.slider_min = -1.
    driver = key.driver_add('value').driver
    driver.type = 'AVERAGE'
    var = driver.variables.new()
    var.name = 'peso'
    var.type = 'SINGLE_PROP'
    var.targets[0].id = pivot
    var.targets[0].data_path = f'["{prop}"]'


def add_tension(pivot, parts):
    for prop in PROPERTY.values():
        pivot[prop] = 0.
        pivot.id_properties_ui(prop).update(min=-1., max=1.)
    for part in NET_PARTS:
        obj = parts[part]
        raised = obj.data.shape_keys.key_blocks['Izar']
        pulses = {name: [] for name in PROPERTY}
        for item in raised.data:
            x, y, z = item.co
            radial = Vector((x+.19, y-.024, 0.))
            low = (1.-ease(2.61, 3.52, z)) * ease(2.29, 2.45, z)
            on_bag = 1. if part != 'Cuerda' else .06
            front = ease(.09, .32, -y) * (1.-ease(2.66, 2.98, z)) * ease(2.37, 2.48, z) * on_bag
            left = front * (1.-ease(.08, .30, abs(x+.10)))
            right = front * (1.-ease(.08, .30, abs(x+.28)))
            h = (1.-ease(3.45, 4.71, z)) * sin(z*32.+x*16.+y*9.)
            pulses['Tensión'].append((-radial*.097+Vector((0., 0., .029)))*(low*on_bag))
            pulses['Presión izquierda'].append(Vector((.028, -.069, .028))*left)
            pulses['Presión derecha'].append(Vector((-.028, -.069, .030))*right)
            pulses['Vibración de las fibras'].append(Vector((.009, -.013, .006))*h)
        for name, data in pulses.items():
            shape_driver(obj, pivot, name, PROPERTY[name], data)


def animate_net(pivot, scene, rig):
    action, bag = action_bag(pivot, 'Trampa_Mover', 'Péndulo, tensión y vibración', True)
    rotations = [swing(f) for f in range(PERIOD+1)]
    pressure = [pressures(f) for f in range(PERIOD+1)]
    for i in range(2):
        write_curve(bag, 'rotation_euler', i, 'Péndulo', [r[i] for r in rotations], True)
    write_curve(bag, '["Empuje L"]', 0, 'Cuerdas', [l for l, r in pressure], True)
    write_curve(bag, '["Empuje R"]', 0, 'Cuerdas', [r for l, r in pressure], True)
    write_curve(bag, '["Tension"]', 0, 'Cuerdas', [.23 - .40*max(l,r) for l,r in pressure], True)
    flicker = [.09*sin(tau*f/PERIOD*17.)*max(.18, max(pressures(f))) for f in range(PERIOD+1)]
    c = write_curve(bag, '["Vibracion"]', 0, 'Cuerdas', flicker, True)
    noise(c, .075, PERIOD+1, 25., 2.5)

    # El conejo acompaña el arco mediante otro objeto, sin vínculo de parentesco a la malla.
    carrier = bpy.data.objects.new('Portador independiente · forcejeo', None)
    carrier.empty_display_size = .13
    carrier.rotation_mode = 'XYZ'
    scene.collection.objects.link(carrier)
    rig.parent = carrier
    rig.location = (0., 0., 0.)
    _, tracks = action_bag(carrier, 'Conejo_Atrapado_Transporte', 'Balanceo del pasajero', True)
    loc = [ANCHOR + q.to_matrix() @ (NEST-ANCHOR) for q in rotations]
    for i in range(3):
        write_curve(tracks, 'location', i, 'Transporte', [p[i] for p in loc], True)
        write_curve(tracks, 'rotation_euler', i, 'Transporte', [q[i] for q in rotations], True)
    return action, carrier


def studio(scene, tag, aim, distance):
    """Encuadre de revisión independiente del bosque de Unity."""
    world = bpy.data.worlds.new(f'Penumbra · {tag}')
    world.color = (.075,.105,.148)
    world.use_nodes = True
    world.node_tree.nodes.get('Background').inputs['Color'].default_value = (.088,.139,.205,1.)
    world.node_tree.nodes.get('Background').inputs['Strength'].default_value = .34
    scene.world = world
    scene.render.fps, scene.render.fps_base = 24, 1.
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = 520, 570, 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.engine = 'BLENDER_WORKBENCH'
    shade = scene.display.shading
    shade.light = 'STUDIO'; shade.studio_light = 'paint.sl'; shade.color_type = 'VERTEX'
    shade.show_specular_highlight = False; shade.background_type = 'WORLD'; shade.show_cavity = True
    shade.cavity_type = 'WORLD'; shade.cavity_valley_factor = .44; shade.cavity_ridge_factor = .44

    camera = bpy.data.objects.new(f'Cámara · {tag}', bpy.data.cameras.new(tag))
    scene.collection.objects.link(camera)
    camera.data.type = 'ORTHO'; camera.data.ortho_scale = distance
    camera.location = Vector(aim) + Vector((3.5, -7.2, 1.18))
    camera.rotation_euler = (Vector(aim)-camera.location).to_track_quat('-Z','Y').to_euler()
    scene.camera = camera

    ground = bpy.data.meshes.new(f'Suelo de revisión · {tag}')
    ground.from_pydata([(-200,-200,-.018),(200,-200,-.018),(200,200,-.018),(-200,200,-.018)], [], [(0,1,2,3)])
    color = ground.color_attributes.new(name='Pintura', type='BYTE_COLOR', domain='POINT')
    for point in color.data:
        point.color_srgb = (.187,.205,.208,1.)
    ground.color_attributes.active_color = color
    scene.collection.objects.link(bpy.data.objects.new(ground.name, ground))
    return camera


def select_scene(scene, obj, focus, distance=4.7):
    bpy.context.window.scene = scene
    scene.frame_set(1)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    for area in bpy.context.screen.areas:
        if area.type == 'VIEW_3D':
            space = area.spaces.active
            space.shading.type, space.shading.color_type = 'SOLID', 'VERTEX'
            space.overlay.show_overlays = False
            view = space.region_3d
            view.view_location = Vector(focus)
            view.view_rotation = Vector((3.5,-7.2,1.18)).to_track_quat('Z','Y')
            view.view_distance = distance


def main():
    source = Path(bpy.data.filepath)
    target = source.with_name('Conejo-Trampa-Mover.blend')
    if source.name != 'Conejo-Atrapado.blend' or target.exists():
        raise RuntimeError('Abre la copia del conejo atrapado para sincronizar la red.')
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    scene = bpy.data.scenes.new(NET_SCENE)
    scene.frame_start, scene.frame_end = 1, PERIOD
    rig = clone_rabbit(scene, 'Forcejeo', bpy.data.actions['Conejo_Atrapado'])
    pivot, parts = add_net(scene, 'Forcejeo')
    add_tension(pivot, parts)
    action, carrier = animate_net(pivot, scene, rig)
    studio(scene, 'forcejeo', (-.16,-.08,3.48), 3.31)
    for name, frame in (('Empuje izquierdo',16),('Empuje derecho',32),('El conejo vuelve a empujar',52)):
        scene.timeline_markers.new(name, frame=frame)
    select_scene(scene, rig, (-.16,-.08,3.38))
    bpy.context.view_layer.update()
    assert rig.parent == carrier and carrier.parent is None and pivot.parent is None
    assert (pivot.matrix_world.translation-ANCHOR).length < .000001
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(target), compress=True)
    print(f'{action.name}: red y conejo sincronizados, {PERIOD} fotogramas de ciclo.', flush=True)


if __name__ == '__main__':
    main()
