"""Anima el agradecimiento en una copia del conejo que ya contiene la carrera."""

from math import radians, sin, sqrt, tau
from pathlib import Path

import bpy
from mathutils import Euler, Matrix, Quaternion, Vector


ACTION = 'Conejo_Agradecer'
LAST = 92
RIG = 'Conejo · esqueleto'

# Fotograma, altura/avance de la pelvis en metros, inclinación de pelvis y pecho.
BODY = ((1, 0., 0., 0., 0.), (6, -.002, .001, .4, .8), (13, .0014, .0004, 1.65, -2.6),
        (22, .0032, .001, 3.15, -4.6), (29, .0028, .0003, 2.7, -4.3), (35, .0013, -.002, 1.75, -2.3),
        (42, .0027, .001, 2.9, -4.4), (49, .0017, -.001, 1.85, -2.1), (55, .0026, .001, 2.65, -3.9),
        (65, .0019, -.0004, 2.15, -3.2), (76, .0023, 0., 2.4, -3.6),
        (87, .002, .0005, 2.2, -3.2), (LAST, .002, .0005, 2.2, -3.2))

# Ángulos absolutos de la cabeza: levantar el hocico, ladearse, girar hacia Nilo.
GAZE = ((1, 0., 0., 0.), (6, 2., 0., 2.), (13, -9., 6., 15.), (22, -17., 12., 24.),
        (28, -15.5, 12.5, 23.5), (31, -18., 12.5, 23.5), (36, -5.5, 10., 22.5),
        (42, -17., 11.7, 24.), (45, -15., 11., 23.7), (50, -7., 9.8, 22.8),
        (55, -15.5, 10.9, 23.8), (61, -13., 10.2, 23.4), (70, -13.5, 10., 23.5),
        (83, -13., 9.5, 23.5), (LAST, -13., 9.5, 23.5))

# Inclinación de ambas orejas y variación de la apertura entre ellas.
EARS = ((1, 0., 0.), (7, -3., .4), (13, 2.5, 1.), (22, 12., 2.2), (27, 9.5, 1.8),
        (34, 6., 1.3), (39, 10., 1.9), (45, 3., 1.), (52, 7., 1.5), (58, .8, .6),
        (66, 2.8, .75), (75, 1.6, .5), (84, 1.8, .55), (LAST, 1.8, .55))


def sample(table, frame):
    """Cúbica con tangentes limitadas. Los asentimientos no sobrepasan la pose marcada."""
    if frame <= table[0][0]:
        return table[0][1:]
    if frame >= table[-1][0]:
        return table[-1][1:]
    index = next(i for i in range(len(table) - 1) if frame < table[i + 1][0])
    a, b = table[index:index + 2]
    left = table[index - 1] if index else a
    right = table[index + 2] if index + 2 < len(table) else b
    span = b[0] - a[0]
    u = (frame - a[0]) / span

    def tangent(x, y):
        return 2. * x * y / (x + y) if x * y > 0. else 0.

    result = []
    for col in range(1, len(a)):
        step = (b[col] - a[col]) / span
        incoming = (a[col] - left[col]) / (a[0] - left[0]) if left != a else 0.
        outgoing = (right[col] - b[col]) / (right[0] - b[0]) if right != b else 0.
        result.append((2*u**3 - 3*u*u + 1)*a[col] + (-2*u**3 + 3*u*u)*b[col]
            + (u**3 - 2*u*u + u) * span * tangent(incoming, step)
            + (u**3 - u*u) * span * tangent(step, outgoing))
    return result


class Pose:
    def __init__(self, rig):
        self.bones = rig.data.bones
        self.matrix = {}
        self.channels = {}

    def convert(self, name, matrix, invert=False):
        bone = self.bones[name]
        if not bone.parent:
            return bone.convert_local_to_pose(matrix, bone.matrix_local, invert=invert)
        return bone.convert_local_to_pose(matrix, bone.matrix_local, invert=invert,
            parent_matrix=self.matrix[bone.parent.name], parent_matrix_local=bone.parent.matrix_local)

    def basis(self, name, rotation, location=(0., 0., 0.)):
        self.matrix[name] = self.convert(name, Matrix.Translation(location) @ rotation.to_matrix().to_4x4())
        self.channels[(name, 'rotation')] = rotation
        if name == 'hips':
            self.channels[(name, 'location')] = location

    def tilt(self, name, angles, world_location=(0., 0., 0.)):
        rest = self.bones[name].matrix_local.to_quaternion()
        rotation = Euler(tuple(map(radians, angles)), 'XYZ').to_quaternion()
        self.basis(name, rest.inverted() @ rotation @ rest, rest.inverted() @ Vector(world_location))

    def orient(self, name, rotation):
        target = rotation.to_matrix().to_4x4()
        target.translation = self.convert(name, Matrix.Identity(4)).translation
        self.basis(name, self.convert(name, target, invert=True).to_quaternion())

    def aim(self, name, direction):
        rotation = self.convert(name, Matrix.Identity(4)).to_quaternion()
        change = (rotation @ Vector((0., 1., 0.))).rotation_difference(direction.normalized())
        self.orient(name, change @ rotation)

    def hold_paw(self, upper, lower, paw):
        """Resuelve el miembro en su plano de reposo y deja la planta apuntada al suelo."""
        start = self.convert(upper, Matrix.Identity(4)).translation
        support = self.bones[paw].head_local
        direction = support - start
        axis = direction.normalized()
        top, bottom = self.bones[upper].length, self.bones[lower].length
        length = min(top + bottom - .0005, max(abs(top - bottom) + .0005, direction.length))
        rest_bend = self.bones[lower].head_local - self.bones[upper].head_local
        pole = (rest_bend - rest_bend.dot(axis) * axis).normalized()
        along = (top*top + length*length - bottom*bottom) / (2. * length)
        elbow = start + axis * along + pole * max(0., top*top - along*along)**.5
        self.aim(upper, elbow - start)
        self.aim(lower, start + axis * length - elbow)
        self.orient(paw, self.bones[paw].matrix_local.to_quaternion())


def perform(rig, frame):
    pose = Pose(rig)
    lift, shift, pelvis, chest = sample(BODY, frame)
    nose_up, roll, yaw = sample(GAZE, frame)
    pose.basis('root', Quaternion())

    def set_torso(height):
        pose.tilt('hips', (pelvis, 0., 0.), (0., shift, height))
        pose.tilt('spine', (chest * .40, .05 * roll, 0.))
        pose.tilt('chest', (chest * .60, .08 * roll, .09 * yaw))

    set_torso(lift)
    # Limita el alzado por el alcance real de las patas delanteras de este rig.
    corrections = []
    for side in ('L', 'R'):
        upper, lower, paw = f'front_leg.{side}', f'forearm.{side}', f'front_paw.{side}'
        offset = pose.convert(upper, Matrix.Identity(4)).translation - pose.bones[paw].head_local
        available = pose.bones[upper].length + pose.bones[lower].length - .0009
        corrections.append(offset.z - sqrt(max(0., available*available - offset.x*offset.x - offset.y*offset.y)))
    correction = max(0., *corrections)
    if correction > .00001:
        set_torso(lift - correction)
    pose.tilt('neck', (.24 * nose_up, -.14 * roll, .25 * yaw))

    # El ladeo gira alrededor de la línea de la mirada después del giro hacia Nilo.
    gaze = (Quaternion((0., 0., 1.), radians(yaw)) @ Quaternion((1., 0., 0.), radians(nose_up))
            @ Quaternion((0., -1., 0.), radians(roll)))
    pose.orient('head', gaze @ pose.bones['head'].matrix_local.to_quaternion())

    for side, direction, delay in (('L', 1., 0.), ('R', -1., 1.5)):
        pose.hold_paw(f'front_leg.{side}', f'forearm.{side}', f'front_paw.{side}')
        pose.hold_paw(f'back_leg.{side}', f'back_shin.{side}', f'back_paw.{side}')
        nod, spread = sample(EARS, frame - delay)
        accent, _ = sample(EARS, frame - delay - 1.7)
        pose.tilt(f'ear.{side}', (nod, direction * (.85 * spread), direction * spread))
        pose.tilt(f'ear_tip.{side}', (accent * .56 - nod * .15, direction * spread * .52, 0.))

    pulse = min(1., max(0., (frame - 30.) / 27.))
    swing = sin(tau * 4.4 * pulse) * sin(tau * .5 * pulse)**2
    pose.tilt('tail', (2. * swing, 0., 8.5 * swing))
    return pose.channels


def write_action(rig, frames):
    action = bpy.data.actions.new(ACTION)
    action.use_fake_user = True
    action.use_cyclic = False
    slot = action.slots.new('OBJECT', rig.name)
    state = rig.animation_data_create()
    state.action, state.action_slot = action, slot
    bag = action.layers.new('Mirada y agradecimiento').strips.new(type='KEYFRAME').channelbags.new(slot)

    for name, channel in frames[0]:
        if name == 'root':
            continue
        pbone = rig.pose.bones[name]
        values = [frame[(name, channel)] for frame in frames]
        prop = channel
        if channel == 'rotation':
            if pbone.rotation_mode == 'QUATERNION':
                prop = 'rotation_quaternion'
                for index in range(1, len(values)):
                    if values[index - 1].dot(values[index]) < 0.:
                        values[index].negate()
            elif pbone.rotation_mode in {'XYZ', 'XZY', 'YXZ', 'YZX', 'ZXY', 'ZYX'}:
                prop = 'rotation_euler'
                rotation = values[0].to_euler(pbone.rotation_mode)
                compatible = [rotation]
                for value in values[1:]:
                    rotation = value.to_euler(pbone.rotation_mode, rotation)
                    compatible.append(rotation)
                values = compatible
            else:
                raise ValueError(f'Modo de rotación inesperado en {name}: {pbone.rotation_mode}')
        for component in range(len(values[0])):
            curve = bag.fcurves.new(pbone.path_from_id(prop), index=component, group_name=name)
            curve.keyframe_points.add(len(values))
            curve.keyframe_points.foreach_set('co', [value for i, sample in enumerate(values, 1)
                for value in (i, sample[component])])
            for key in curve.keyframe_points:
                key.interpolation = 'BEZIER'
                key.handle_left_type = key.handle_right_type = 'AUTO_CLAMPED'
            curve.update()
    return action


def main():
    source = Path(bpy.data.filepath)
    target = source.with_name('Conejo-Agradecer.blend')
    if source.name != 'Conejo-Correr.blend' or bpy.data.actions.get(ACTION):
        raise RuntimeError('Abre el archivo aprobado de carrera para añadir una acción nueva.')
    if target.exists():
        raise FileExistsError(target)
    scene = bpy.data.scenes['Conejo · revisión de modelo']
    bpy.context.window.scene = scene
    rig = scene.objects[RIG]
    assert rig.type == 'ARMATURE' and rig.parent is None and bpy.data.actions.get('Conejo_Correr')
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')

    action = write_action(rig, [perform(rig, frame) for frame in range(1, LAST + 1)])
    scene.render.fps = 24
    scene.render.fps_base = 1.
    scene.frame_start, scene.frame_end = 1, LAST
    scene.frame_set(22)
    bpy.ops.object.select_all(action='DESELECT')
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='POSE')
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(target), compress=True)
    print(f'{action.name}: {LAST} fotogramas a 24 fps. Archivo guardado con la carrera y el agradecimiento.', flush=True)


if __name__ == '__main__':
    main()
