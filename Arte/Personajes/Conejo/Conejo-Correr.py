"""Anima dos zancadas completas del conejo sobre el rig aprobado, en Blender 5.3."""

from array import array
from math import cos, radians, sin, tau
from pathlib import Path

import bpy
from mathutils import Euler, Matrix, Quaternion, Vector


ACTION = 'Conejo_Correr'
RIG = 'Conejo · esqueleto'
STRIDE = 14.
FRAMES = 28
KEY_STEP = .5

# Cada fila es el fotograma de la zancada, Y y Z del tobillo y el ángulo de la pata.
# El conejo mira hacia -Y. Durante el apoyo los pies retroceden respecto al cuerpo.
FRONT = ((0., -.130, .080, -9.), (1.9, -.153, .130, -19.), (4.0, -.205, .166, -13.),
         (6.0, -.208, .124, -5.), (7.8, -.174, .034, 0.), (9.0, -.146, .033, 0.),
         (10.5, -.104, .0345, 2.), (11.2, -.101, .055, 13.), (12.6, -.112, .077, 3.),
         (14., -.130, .080, -9.))
BACK = ((0., .001, .0345, 0.), (1.55, .067, .036, 0.), (3.05, .137, .044, 7.),
        (4.25, .184, .073, -11.), (5.9, .190, .093, -20.), (8.15, .132, .106, -24.),
        (10.15, .033, .090, -22.), (11.8, -.034, .070, -12.), (13.1, -.031, .041, -5.),
        (14., .001, .0345, 0.))
# Inclinación de la pelvis, flexión del pecho y recorrido de la pelvis hacia delante.
TORSO = ((0., 0., 2., -.006), (1.65, -5., 1., -.017), (3.5, -11., -3., -.006),
         (5.2, -5., 0., .011), (6.55, 7., 3., .019), (7.95, 19., 4., .019),
         (9.15, 16., 3., .008), (10.6, 9., 4., -.009), (12.1, 3., 5., -.013),
         (14., 0., 2., -.006))
LANDING = ((0., 0.), (6.6, 0.), (7.9, .006), (8.9, .0105), (10.2, .003), (11.4, 0.), (14., 0.))


def guide(keys, frame):
    """Interpolación cúbica periódica sin sobrepasar apoyos ni alturas extremas."""
    t = frame % STRIDE
    index = next(i for i in range(len(keys) - 1) if t < keys[i + 1][0])
    start, end = keys[index], keys[index + 1]
    previous = keys[index - 1] if index else (keys[-2][0] - STRIDE, *keys[-2][1:])
    following = keys[index + 2] if index + 2 < len(keys) else (keys[1][0] + STRIDE, *keys[1][1:])
    span = end[0] - start[0]
    u = (t - start[0]) / span

    def tangent(left, right):
        return 2. * left * right / (left + right) if left * right > 0. else 0.

    result = []
    for j in range(1, len(start)):
        delta = (end[j] - start[j]) / span
        incoming = (start[j] - previous[j]) / (start[0] - previous[0])
        outgoing = (following[j] - end[j]) / (following[0] - end[0])
        result.append((2*u**3 - 3*u**2 + 1) * start[j] + (-2*u**3 + 3*u**2) * end[j]
            + (u**3 - 2*u**2 + u) * span * tangent(incoming, delta)
            + (u**3 - u**2) * span * tangent(delta, outgoing))
    return result


def gait(rig, frame):
    bones = rig.data.bones
    world, channels = {}, {}

    def convert(name, matrix, invert=False):
        bone = bones[name]
        parent = {'parent_matrix': world[bone.parent.name], 'parent_matrix_local': bone.parent.matrix_local} if bone.parent else {}
        return bone.convert_local_to_pose(matrix, bone.matrix_local, invert=invert, **parent)

    def set_basis(name, rotation, translation=(0., 0., 0.)):
        world[name] = convert(name, Matrix.Translation(translation) @ rotation.to_matrix().to_4x4())
        if name != 'root':
            channels[(name, 'rotation_quaternion')] = tuple(rotation)

    def tilt(name, x=0., y=0., z=0., translation=(0., 0., 0.), euler=False):
        rest = bones[name].matrix_local.to_quaternion()
        rotation = rest.inverted() @ Euler(tuple(map(radians, (x, y, z))), 'XYZ').to_quaternion() @ rest
        if euler:
            angles = rotation.to_euler('XYZ')
            world[name] = convert(name, angles.to_matrix().to_4x4())
            channels[(name, 'rotation_euler')] = tuple(angles)
        else:
            offset = rest.inverted() @ Vector(translation)
            set_basis(name, rotation, offset)
            if name == 'hips':
                channels[(name, 'location')] = tuple(offset)

    def aim(name, direction):
        prototype = convert(name, Matrix.Identity(4))
        rotation = prototype.to_quaternion()
        alignment = (rotation @ Vector((0., 1., 0.))).rotation_difference(direction.normalized())
        desired = (alignment @ rotation).to_matrix().to_4x4()
        desired.translation = prototype.translation
        set_basis(name, convert(name, desired, invert=True).to_quaternion())

    def limb(names, goal, pole, pitch):
        first, second, paw = names
        start = convert(first, Matrix.Identity(4)).translation
        line = goal - start
        axis = line.normalized()
        upper, lower = bones[first].length, bones[second].length
        extent = min(upper + lower - .003, max(.46 * (upper + lower), line.length))
        bend = (pole - pole.dot(axis) * axis).normalized()
        along = (upper * upper - lower * lower + extent * extent) / (2. * extent)
        joint = start + along * axis + (max(0., upper * upper - along * along) ** .5) * bend
        ankle = start + extent * axis
        aim(first, joint - start)
        aim(second, ankle - joint)
        matrix = (Quaternion((1., 0., 0.), radians(pitch)) @ bones[paw].matrix_local.to_quaternion()).to_matrix().to_4x4()
        matrix.translation = convert(paw, Matrix.Identity(4)).translation
        set_basis(paw, convert(paw, matrix, invert=True).to_quaternion())

    pitch, chest, forward = guide(TORSO, frame)
    beat = tau * (frame - 5.35) / STRIDE
    bob = .009 + .040 * cos(beat) + guide(LANDING, frame)[0]
    sway = sin(tau * frame / FRAMES)
    set_basis('root', Quaternion())
    tilt('hips', pitch, 1.6 * sway, 1.1 * sway, (.004 * sway, forward, bob))
    tilt('spine', .35 * chest - 1.5, -1.2 * sway)
    tilt('chest', .63 * chest - 1., 0., -1.4 * sway)
    tilt('neck', -.36 * pitch - .42 * chest - 3., 0., .8 * sway)
    tilt('head', -.31 * pitch + 1.3 * sin(beat), -.85 * sway, 1.1 * sway)

    for side, sign in (('L', 1.), ('R', -1.)):
        # Una delantera toca medio paso antes que la otra. La precedencia se alterna.
        contact_delay = .51 * sign * cos(tau * (frame - 8.1) / FRAMES)
        y, z, angle = guide(FRONT, frame + contact_delay)
        limb((f'front_leg.{side}', f'forearm.{side}', f'front_paw.{side}'),
             Vector((sign * (.055 + .006 * smooth_air(z)), y, z)), Vector((sign * .026, .20, .008)), angle)
        y, z, angle = guide(BACK, frame)
        limb((f'back_leg.{side}', f'back_shin.{side}', f'back_paw.{side}'),
             Vector((sign * (.070 + .012 * smooth_air(z)), y, z + .001 * sign)), Vector((sign * .053, -.21, .014)), angle)

        behind = tau * (frame - 1.5 - 4.35 + .20 * sign) / STRIDE
        tip_behind = behind - tau * .72 / STRIDE
        tilt(f'ear.{side}', -7. - 10. * cos(behind), sign * (1.5 + 2.3 * sin(behind)),
             sign * 1.3 * cos(behind), euler=True)
        tilt(f'ear_tip.{side}', -5. - 11. * cos(tip_behind), sign * 2. * sin(tip_behind), euler=True)
    tail_behind = tau * (frame - 1.65 - 3.3) / STRIDE
    tilt('tail', 2. + 8. * cos(tail_behind), 0., 2.2 * sway, euler=True)
    return channels


def smooth_air(height):
    return max(0., min(1., (height - .031) / .10))


def ease(start, end, value):
    p = max(0., min(1., (value - start) / (end - start)))
    return p * p * (3. - 2. * p)


def mesh_coordinates(obj):
    mesh = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    coordinates = array('f', [0.]) * (3 * len(mesh.vertices))
    mesh.vertices.foreach_get('co', coordinates)
    return coordinates


def preserve_chest(body):
    """Mantiene el vientre central con el torso y relaja pliegues de flexión."""
    bpy.context.view_layer.update()
    neutral = mesh_coordinates(body)
    groups = body.vertex_groups
    spine, chest = groups['spine'], groups['chest']
    legs = {g.index for g in groups if g.name.startswith(('front_leg.', 'forearm.', 'front_paw.'))}
    for v in body.data.vertices:
        x, y, z = v.co
        damp = (1. - ease(.019, .049, abs(x))) * ease(.030, .065, z) * (1. - ease(.118, .174, z))
        damp *= .84 * ease(-.155, -.098, y) * (1. - ease(-.032, .025, y))
        if damp < .003:
            continue
        source = {g.group: g.weight for g in v.groups}
        transfer = 0.
        for index in legs.intersection(source):
            moved = source[index] * damp
            groups[index].add([v.index], source[index] - moved, 'REPLACE')
            transfer += moved
        front = 1. - ease(-.105, -.035, y)
        spine.add([v.index], source.get(spine.index, 0.) + transfer * (1. - front), 'REPLACE')
        chest.add([v.index], source.get(chest.index, 0.) + transfer * front, 'REPLACE')

    bpy.ops.object.select_all(action='DESELECT')
    body.select_set(True)
    bpy.context.view_layer.objects.active = body
    correction = body.modifiers.new('Volumen del pecho al galopar', 'CORRECTIVE_SMOOTH')
    correction.factor = .56
    correction.iterations = 8
    correction.smooth_type = 'LENGTH_WEIGHTED'
    correction.rest_source = 'BIND'
    correction.use_pin_boundary = True
    armature_index = next(i for i, modifier in enumerate(body.modifiers) if modifier.type == 'ARMATURE')
    body.modifiers.move(body.modifiers.find(correction.name), armature_index + 1)
    bpy.ops.object.correctivesmooth_bind(modifier=correction.name)
    bpy.context.view_layer.update()
    after = mesh_coordinates(body)
    assert len(neutral) == len(after) and max(abs(a - b) for a, b in zip(neutral, after)) < .00003


def create_action(rig, samples):
    animation = rig.animation_data_create()
    action = bpy.data.actions.new(ACTION)
    action.use_fake_user = True
    action.use_cyclic = True
    slot = action.slots.new('OBJECT', rig.name)
    animation.action, animation.action_slot = action, slot
    bag = action.layers.new('Carrera · dos zancadas').strips.new(type='KEYFRAME').channelbags.new(slot)
    for (name, prop), initial in samples[0].items():
        bone = rig.pose.bones[name]
        if prop == 'rotation_euler':
            bone.rotation_mode = 'XYZ'
        path = bone.path_from_id(prop)
        poses = [values[(name, prop)] for values in samples]
        if prop == 'rotation_quaternion':
            continuous = [initial]
            for sample in poses[1:]:
                sign = -1. if sum(a*b for a, b in zip(continuous[-1], sample)) < 0. else 1.
                continuous.append(tuple(sign * value for value in sample))
            poses = continuous
        poses.append(poses[0])
        for component in range(len(initial)):
            curve = bag.fcurves.new(path, index=component, group_name=name)
            curve.keyframe_points.add(len(poses))
            for index, (key, pose) in enumerate(zip(curve.keyframe_points, poses)):
                key.co = (1. + index * KEY_STEP, pose[component])
                key.interpolation = 'BEZIER'
                key.handle_left_type = key.handle_right_type = 'AUTO_CLAMPED'
            curve.update()
            cycles = curve.modifiers.new('CYCLES')
            cycles.mode_before = cycles.mode_after = 'REPEAT'

            if prop == 'rotation_euler' and component in (0, 2):
                noise = curve.modifiers.new('NOISE')
                noise.blend_type = 'ADD'
                noise.strength = .006 if name == 'tail' else .009
                noise.scale = 2.6 + .3 * component
                noise.phase = 11. + 3.1 * len(name) + (2.4 if name.endswith('.L') else 0.)
                # El ruido se apaga suavemente donde se empalman el primer y el último fotograma.
                noise.use_restricted_range = True
                noise.frame_start, noise.frame_end = 1., FRAMES + 1.
                noise.blend_in = noise.blend_out = 2.5
    assert all(abs(c.evaluate(1.) - c.evaluate(FRAMES + 1.)) < .000015 for c in bag.fcurves)
    return action


def main():
    source = Path(bpy.data.filepath)
    if source.name != 'Conejo-Rig.blend' or bpy.data.actions.get(ACTION):
        raise RuntimeError('Abre el rig aprobado del conejo para crear la acción nueva.')
    target = source.with_name('Conejo-Correr.blend')
    if target.exists():
        raise FileExistsError(target)
    scene = bpy.data.scenes['Conejo · revisión de modelo']
    bpy.context.window.scene = scene
    rig = scene.objects[RIG]
    assert rig.type == 'ARMATURE' and rig.parent is None
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    preserve_chest(scene.objects['Conejo · cuerpo y patas'])
    samples = [gait(rig, index * KEY_STEP) for index in range(round(FRAMES / KEY_STEP))]
    action = create_action(rig, samples)
    scene.render.fps = 24
    scene.render.fps_base = 1.
    scene.frame_start, scene.frame_end = 1, FRAMES
    scene.frame_set(7)
    bpy.ops.object.select_all(action='DESELECT')
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='POSE')
    for area in bpy.context.screen.areas:
        if area.type == 'VIEW_3D':
            area.spaces.active.overlay.show_overlays = False
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(target), compress=True)
    print(f'{action.name}: {FRAMES} fotogramas, 24 fps, cierre en el fotograma {FRAMES + 1}.', flush=True)


if __name__ == '__main__':
    main()
