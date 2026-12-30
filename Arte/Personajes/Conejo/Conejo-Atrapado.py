"""Crea el ciclo de forcejeo del conejo. Conserva sus acciones previas."""

from math import cos, radians, sin, sqrt, tau
from pathlib import Path
import runpy

import bpy
from mathutils import Matrix, Quaternion, Vector


HERE = Path(__file__).resolve().parent
TOOLS = runpy.run_path(str(HERE / 'Conejo-Agradecer.py'))
Pose = TOOLS['Pose']
sample = TOOLS['sample']
RIG = TOOLS['RIG']
ACTION = 'Conejo_Atrapado'
PERIOD = 72

# Fases del ciclo: primer vistazo a la izquierda, pausa, segundo vistazo y vuelta al centro.
LOOK = ((0, -8, 3, 0), (6, -11, 3, -11), (12, -8, 5, -23), (20, -8, 4, -23),
        (25, 0, 1, -10), (31, -6, -4, 17), (38, -11, -6, 27), (48, -11, -5, 26),
        (53, -2, -2, 15), (61, -10, 2, -3), (67, -8, 3, 0), (72, -8, 3, 0))


def pulse(frame, center, span, period=PERIOD):
    """Empuje de ida y vuelta con velocidad cero fuera de su ventana."""
    d = (frame - center + period * .5) % period - period * .5
    amount = max(0., 1. - abs(d) / span)
    return amount * amount * (3. - 2. * amount)


def pressures(frame):
    return (pulse(frame, 15, 9) + .69 * pulse(frame, 51, 7),
            .86 * pulse(frame, 31, 8) + .42 * pulse(frame, 57, 5))


def paw(pose, upper, lower, tip, goal, pitch, side, front):
    start = pose.convert(upper, Matrix.Identity(4)).translation
    offset = Vector(goal) - start
    axis = offset.normalized()
    length_a, length_b = pose.bones[upper].length, pose.bones[lower].length
    distance = min(length_a+length_b-.0015, max(abs(length_a-length_b)+.003, offset.length))
    along = (length_a**2 + distance**2 - length_b**2) / (2. * distance)
    pole = Vector((side * .055, .19 if front else -.19, .012))
    pole = (pole - axis * pole.dot(axis)).normalized()
    joint = start + axis * along + pole * sqrt(max(0., length_a**2 - along**2))
    pose.aim(upper, joint-start)
    pose.aim(lower, start + axis*distance-joint)
    pose.orient(tip, Quaternion((1., 0., 0.), radians(pitch)) @ pose.bones[tip].matrix_local.to_quaternion())


def perform(rig, frame):
    frame %= PERIOD
    phase = tau * frame / PERIOD
    left, right = pressures(frame)
    contest = left - right
    crouch = max(left, right)
    turn = 5.8 * sin(phase-.45) + 3.2 * contest
    pose = Pose(rig)
    pose.basis('root', Quaternion())
    pose.tilt('hips', (4.5 + 4. * crouch, 3.8 * sin(phase), turn),
        (.013 * sin(phase) + .009 * contest, .003 + .012 * crouch, .004 - .011 * crouch))
    pose.tilt('spine', (-5. - 3. * crouch, -3. * sin(phase), -7.3 * sin(phase-.35)))
    pose.tilt('chest', (-5. * crouch, -2. * contest, 2.5 * contest))
    pitch, roll, yaw = sample(LOOK, frame)
    pose.tilt('neck', (.35*pitch, -.25*roll, .26*yaw))
    guide = (Quaternion((0., 0., 1.), radians(yaw)) @ Quaternion((1., 0., 0.), radians(pitch))
            @ Quaternion((0., -1., 0.), radians(roll)))
    pose.orient('head', guide @ pose.bones['head'].matrix_local.to_quaternion())

    for side, sign, reach in (('L', 1, left), ('R', -1, right)):
        # La planta delantera sale a empujar y vuelve a recogerse después de cada intento.
        paw(pose, f'front_leg.{side}', f'forearm.{side}', f'front_paw.{side}',
            (sign*(.060+.014*reach), -.142-.066*reach, .056+.079*reach), -15.-24.*reach, sign, True)
        paw(pose, f'back_leg.{side}', f'back_shin.{side}', f'back_paw.{side}',
            (sign*(.071+.008*crouch), .075+.017*cos(phase)*sign, .024+.014*crouch),
            -4.-9.*crouch, sign, False)
        lag = (0 if sign == 1 else 2.)
        flick = 7. * pulse(frame-lag, 10, 2.9) - 8. * pulse(frame-lag, 19, 3.4)
        flick += 8.6 * pulse(frame-lag, 38, 3.5) - 5.8 * pulse(frame-lag, 56, 3.)
        ear = -11. - 8. * crouch + 4.4 * sin(3.*phase-.28*sign) + flick
        pose.tilt(f'ear.{side}', (ear, sign * (3.1 + 2.1*crouch), 3.1*contest))
        pose.tilt(f'ear_tip.{side}', (.40*ear-.7*flick, sign*(2. + 1.8*sin(2.*phase)), 0.))
    pose.tilt('tail', (-3.-4.5*crouch, 0., 4.2*sin(phase+.4)))
    return pose.channels


def write_curve(bag, data_path, component, group, values, cyclic):
    curve = bag.fcurves.new(data_path, index=component, group_name=group)
    curve.keyframe_points.add(len(values))
    curve.keyframe_points.foreach_set('co', [x for i, value in enumerate(values, 1) for x in (i, value)])
    for key in curve.keyframe_points:
        key.interpolation = 'BEZIER'
        key.handle_left_type = key.handle_right_type = 'AUTO_CLAMPED'
    curve.update()
    if cyclic:
        mod = curve.modifiers.new('CYCLES')
        mod.mode_before = mod.mode_after = 'REPEAT'
    return curve


def noise(curve, strength, end, phase, scale):
    mod = curve.modifiers.new('NOISE')
    mod.blend_type = 'ADD'
    mod.strength, mod.phase, mod.scale = strength, phase, scale
    mod.use_restricted_range = True
    mod.frame_start, mod.frame_end = 1., float(end)
    mod.blend_in = mod.blend_out = 4.


def action_bag(owner, name, label, cyclic):
    action = bpy.data.actions.new(name)
    action.use_fake_user = True
    action.use_cyclic = cyclic
    slot = action.slots.new('OBJECT', owner.name)
    state = owner.animation_data_create()
    state.action, state.action_slot = action, slot
    layer = action.layers.new(label)
    return action, layer.strips.new(type='KEYFRAME').channelbags.new(slot)


def write_pose(rig, name, label, poses, cyclic, trembling=False, animate_root=False):
    action, bag = action_bag(rig, name, label, cyclic)
    for bone, property_name in poses[0]:
        if bone == 'root' and not animate_root:
            continue
        pb = rig.pose.bones[bone]
        values = [pose[(bone, property_name)] for pose in poses]
        prop = property_name
        if prop == 'rotation' and pb.rotation_mode == 'QUATERNION':
            prop = 'rotation_quaternion'
            for i in range(1, len(values)):
                if values[i-1].dot(values[i]) < 0.:
                    values[i].negate()
        elif prop == 'rotation':
            prop = 'rotation_euler'
            compatible = [values[0].to_euler(pb.rotation_mode)]
            for matrix in values[1:]:
                compatible.append(matrix.to_euler(pb.rotation_mode, compatible[-1]))
            values = compatible
        for i in range(len(values[0])):
            curve = write_curve(bag, pb.path_from_id(prop), i, bone, [v[i] for v in values], cyclic)
            if trembling and i > 0 and prop == 'rotation_quaternion' and bone in {'head', 'hips', 'spine', 'chest'}:
                noise(curve, .005 if bone == 'head' else .0028, len(poses), 7.+i*8.+len(bone), 3.4+i*.3)
    if cyclic:
        assert max(abs(curve.evaluate(1) - curve.evaluate(len(poses))) for curve in bag.fcurves) < .00008
    return action


def main():
    source = Path(bpy.data.filepath)
    output = source.with_name('Conejo-Atrapado.blend')
    if source.name != 'Conejo-Agradecer.blend' or output.exists() or bpy.data.actions.get(ACTION):
        raise RuntimeError('Abre la copia de agradecimiento para crear el forcejeo.')
    scene = bpy.data.scenes['Conejo · revisión de modelo']
    bpy.context.window.scene = scene
    rig = scene.objects[RIG]
    assert rig.parent is None and bpy.data.actions.get('Conejo_Correr') and bpy.data.actions.get('Conejo_Agradecer')
    action = write_pose(rig, ACTION, 'Forcejeo y miradas', [perform(rig, f) for f in range(PERIOD+1)], True, True)
    scene.render.fps, scene.render.fps_base = 24, 1.
    scene.frame_start, scene.frame_end = 1, PERIOD
    scene.frame_set(14)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(output), compress=True)
    print(f'{action.name}: {PERIOD} fotogramas a 24 fps. El rig queda separado de la trampa.', flush=True)


if __name__ == '__main__':
    main()
