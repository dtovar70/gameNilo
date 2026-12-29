"""Crea el rig editable del conejo desde su archivo de modelo, en Blender."""

from array import array
from math import radians
from pathlib import Path

import bpy
from mathutils import Quaternion, Vector


MODEL = 'Conejo-del-bosque.blend'
OUTPUT = 'Conejo-Rig.blend'
COLLECTION = 'Conejo · modelo editable'
BODY = 'Conejo · cuerpo y patas'
TAIL = 'Cola · pardo arriba y claro abajo'
TAIL_FUR = 'Pelo corto · contorno y cola'
FACE = ('Ojo oscuro · L', 'Ojo oscuro · R', 'Párpados y lagrimales', 'Nariz · trufa y tabique',
        'Línea suave de la boca', 'Bigotes cortos · cinco por lado')
TORSO = ('hips', 'spine', 'chest', 'neck', 'head')


def smooth(start, end, value):
    t = min(1., max(0., (value - start) / (end - start)))
    return t * t * (3. - 2. * t)


def active(obj):
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def ear_center(obj, height, band):
    ring = [v.co for v in obj.data.vertices if abs(v.co.z - height) <= band]
    if not ring:
        raise ValueError(f'Falta sección de oreja en {height}: {obj.name}')
    center = sum(ring, Vector()) / len(ring)
    center.z = height
    return center


def create_skeleton(collection, pieces):
    armature = bpy.data.armatures.new('Conejo · huesos')
    rig = bpy.data.objects.new('Conejo · esqueleto', armature)
    collection.objects.link(rig)
    rig.show_in_front = True
    armature.display_type = 'OCTAHEDRAL'
    active(rig)
    bpy.ops.object.mode_set(mode='EDIT')

    def add(name, head, tail, parent=None, connected=False, deform=True):
        bone = armature.edit_bones.new(name)
        bone.head, bone.tail = head, tail
        if parent:
            bone.parent = armature.edit_bones[parent]
            bone.use_connect = connected
        bone.use_deform = deform
        bone.align_roll(Vector((0., 0., 1.)) if abs(bone.vector.normalized().z) < .82 else Vector((0., -1., 0.)))

    add('root', (0., 0., 0.), (0., -.085, 0.), deform=False)
    add('hips', (0., .093, .141), (0., .035, .155), 'root')
    add('spine', (0., .035, .155), (0., -.046, .167), 'hips', True)
    add('chest', (0., -.046, .167), (0., -.108, .183), 'spine', True)
    add('neck', (0., -.108, .183), (0., -.153, .234), 'chest', True)
    add('head', (0., -.153, .234), (0., -.244, .237), 'neck', True)
    add('tail', (0., .134, .137), (0., .218, .158), 'hips', deform=False)

    for side, sign in (('L', 1), ('R', -1)):
        front = ((sign * .047, -.100, .146), (sign * .052, -.107, .085),
                 (sign * .052, -.135 + sign * .003, .031), (sign * .051, -.178 + sign * .003, .017))
        back = ((sign * .065, .097, .132), (sign * .075, .028, .084),
                (sign * .069, .102 + sign * .003, .033), (sign * .070, -.011 + sign * .004, .019))
        for chain, parent, points in ((('front_leg', 'forearm', 'front_paw'), 'chest', front),
                                        (('back_leg', 'back_shin', 'back_paw'), 'hips', back)):
            for index, label in enumerate(chain):
                name = f'{label}.{side}'
                add(name, points[index], points[index + 1], parent, index > 0)
                parent = name
        ear = pieces[f'Oreja · {side}']
        start = ear_center(ear, .275, .006)
        fold = ear_center(ear, .354, .012)
        tip = ear_center(ear, .431, .007)
        add(f'ear.{side}', start, fold, 'head', deform=False)
        add(f'ear_tip.{side}', fold, tip, f'ear.{side}', True, deform=False)

    bpy.ops.object.mode_set(mode='OBJECT')
    for collection_name, members in (
        ('Cuerpo', ('root', *TORSO, 'tail')),
        ('Patas delanteras', tuple(f'{part}.{side}' for side in ('L', 'R') for part in ('front_leg', 'forearm', 'front_paw'))),
        ('Patas traseras', tuple(f'{part}.{side}' for side in ('L', 'R') for part in ('back_leg', 'back_shin', 'back_paw'))),
        ('Orejas', tuple(f'{part}.{side}' for side in ('L', 'R') for part in ('ear', 'ear_tip'))),
    ):
        group = armature.collections.new(collection_name)
        for name in members:
            group.assign(armature.bones[name])
    for bone in rig.pose.bones:
        bone.rotation_mode = 'QUATERNION'
        if bone.name != 'root':
            bone.lock_scale = (True,) * 3
        if bone.name not in {'root', 'hips'}:
            bone.lock_location = (True,) * 3
    return rig


def normalized(weights, limit=4):
    strongest = sorted(((weight, name) for name, weight in weights.items() if weight > .0002), reverse=True)[:limit]
    scale = sum(weight for weight, _ in strongest)
    return {name: weight / scale for weight, name in strongest}


def mixed(weights, name, strength):
    if strength <= 0.:
        return weights
    result = {bone: value * (1. - strength) for bone, value in weights.items()}
    result[name] = result.get(name, 0.) + strength
    return result


def distance_to_bone(point, bone):
    start, direction = bone.head_local, bone.tail_local - bone.head_local
    t = min(1., max(0., (point - start).dot(direction) / direction.length_squared))
    return (point - start - t * direction).length


def body_weights(body, rig):
    active(body)
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.parent_set(type='ARMATURE_AUTO')
    raw = [[(body.vertex_groups[g.group].name, g.weight) for g in vertex.groups] for vertex in body.data.vertices]
    if not any(raw):
        raise RuntimeError('Blender no produjo pesos por calor para el cuerpo.')
    names = [bone.name for bone in rig.data.bones if bone.use_deform]
    bones = {name: rig.data.bones[name] for name in names}
    body.vertex_groups.clear()
    groups = {name: body.vertex_groups.new(name=name) for name in names}
    for vertex, heat in zip(body.data.vertices, raw):
        x, y, z = vertex.co
        side = 'L' if x >= 0. else 'R'
        outer = smooth(.012, .042, abs(x))
        opposite = 'R' if side == 'L' else 'L'
        weights = {name: weight * (1. - outer if name.endswith('.' + opposite) else 1.)
                   for name, weight in heat}
        if sum(weights.values()) < .003:
            candidates = [name for name in names if not name.endswith('.' + opposite)]
            nearest = sorted(candidates, key=lambda name: distance_to_bone(vertex.co, bones[name]))[:3]
            weights = {name: 1. / (distance_to_bone(vertex.co, bones[name]) + .009) ** 3 for name in nearest}
        weights = normalized(weights)
        sole = outer * (1. - smooth(.022, .064, z))
        weights = mixed(weights, f'front_paw.{side}', sole * (1. - smooth(-.097, -.069, y)))
        weights = mixed(weights, f'back_paw.{side}', sole * smooth(-.061, -.028, y))
        face = (1. - smooth(-.184, -.136, y)) * smooth(.145, .188, z)
        crown = smooth(.207, .266, z) * (1. - smooth(-.122, -.078, y))
        weights = normalized(mixed(weights, 'head', max(face, crown)))
        for name, weight in weights.items():
            groups[name].add([vertex.index], weight, 'REPLACE')
    return sum(bool(sample) for sample in raw)


def smooth_transitions(body):
    """Diffuse weights locally at the neck and shoulders, keeping the face and paws seated."""
    neighbors = [[] for _ in body.data.vertices]
    for edge in body.data.edges:
        a, b = edge.vertices
        neighbors[a].append(b)
        neighbors[b].append(a)
    groups = list(body.vertex_groups)
    initial = [{g.group: g.weight for g in v.groups} for v in body.data.vertices]
    regions = []
    for v in body.data.vertices:
        x, y, z = v.co
        nape = smooth(-.196, -.160, y) * (1. - smooth(-.080, -.037, y)) * smooth(.110, .173, z)
        shoulder = smooth(-.163, -.123, y) * (1. - smooth(-.071, -.024, y))
        shoulder *= smooth(.018, .050, abs(x)) * smooth(.075, .132, z) * (1. - smooth(.201, .254, z))
        strength = .80 * max(nape, shoulder)
        if strength > .016 and neighbors[v.index]:
            regions.append((v.index, strength))

    weights = initial
    for _ in range(13):
        smoothed = weights.copy()
        for index, fraction in regions:
            ring = neighbors[index]
            influence = {name: value * (1. - fraction) for name, value in weights[index].items()}
            share = fraction / len(ring)
            for adjacent in ring:
                for name, value in weights[adjacent].items():
                    influence[name] = influence.get(name, 0.) + value * share
            smoothed[index] = influence
        weights = smoothed

    for index, _ in regions:
        for group in initial[index]:
            groups[group].remove([index])
        for group, weight in normalized(weights[index], limit=8).items():
            groups[group].add([index], weight, 'REPLACE')
    return len(regions)


def skin_piece(obj, rig, names, sample):
    world = obj.matrix_world.copy()
    obj.parent = rig
    obj.matrix_world = world
    groups = {name: obj.vertex_groups.new(name=name) for name in names}
    for vertex in obj.data.vertices:
        for name, weight in sample(vertex.co).items():
            if weight > .000001:
                groups[name].add([vertex.index], weight, 'REPLACE')
    armature_modifier(obj, rig)


def armature_modifier(obj, rig):
    modifier = next((item for item in obj.modifiers if item.type == 'ARMATURE'), None)
    if modifier is None:
        modifier = obj.modifiers.new('Deformación · esqueleto del conejo', 'ARMATURE')
    modifier.object = rig
    modifier.use_deform_preserve_volume = True
    obj.modifiers.move(obj.modifiers.find(modifier.name), 0)


def skin_ears(pieces, rig):
    for side in ('L', 'R'):
        base, tip = f'ear.{side}', f'ear_tip.{side}'
        rig.data.bones[base].use_deform = rig.data.bones[tip].use_deform = True

        def weights(point):
            turn = smooth(.272, .309, point.z)
            fold = smooth(.335, .386, point.z)
            return {'head': 1. - turn, base: turn * (1. - fold), tip: turn * fold}

        skin_piece(pieces[f'Oreja · {side}'], rig, ('head', base, tip), weights)


def evaluated_points(obj):
    evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = evaluated.to_mesh()
    flat = array('f', [0.]) * (3 * len(mesh.vertices))
    mesh.vertices.foreach_get('co', flat)
    evaluated.to_mesh_clear()
    return flat


def turn(rig, name, axis, degrees):
    bone = rig.pose.bones[name]
    local_axis = bone.bone.matrix_local.to_3x3().inverted() @ Vector(axis)
    bone.rotation_quaternion = Quaternion(local_axis, radians(degrees))


def test_rig(rig, pieces, rest):
    bpy.context.view_layer.update()
    for name, obj in pieces.items():
        points = evaluated_points(obj)
        assert len(points) == len(rest[name])
        error = max(abs(a - b) for a, b in zip(points, rest[name]))
        assert error < .00001, (name, 'Se movió en reposo', error)
        assert all(abs(sum(g.weight for g in v.groups) - 1.) < .0001 for v in obj.data.vertices), name

    for name, axis, degrees in (('head', (0, 0, 1), 22), ('ear.L', (0, 1, 0), -26),
            ('ear_tip.L', (1, 0, 0), 28), ('front_leg.L', (1, 0, 0), -31), ('forearm.L', (1, 0, 0), 32),
            ('back_leg.R', (1, 0, 0), 22), ('back_shin.R', (1, 0, 0), -28), ('tail', (0, 0, 1), 18)):
        turn(rig, name, axis, degrees)
    bpy.context.view_layer.update()
    for name in (BODY, *FACE, 'Oreja · L', TAIL, TAIL_FUR):
        delta = max(abs(a - b) for a, b in zip(evaluated_points(pieces[name]), rest[name]))
        assert .008 < delta < .18, (name, 'Movimiento fuera del rango esperado', delta)

    rig.pose.bones['root'].location.x = .031
    bpy.context.view_layer.update()
    at = evaluated_points(pieces['Ojo oscuro · L'])[0]
    rig.pose.bones['root'].location.x = 0.
    bpy.context.view_layer.update()
    assert abs(abs(at - evaluated_points(pieces['Ojo oscuro · L'])[0]) - .031) < .00002
    for bone in rig.pose.bones:
        bone.rotation_quaternion = Quaternion()
    bpy.context.view_layer.update()
    print('CONEJO RIG: prueba de cabeza, oreja, patas, cola y raíz completada.', flush=True)


def main():
    source = Path(bpy.data.filepath)
    if source.name != MODEL or bpy.data.armatures:
        raise RuntimeError('Se esperaba el archivo original del conejo sin esqueleto.')
    target = source.with_name(OUTPUT)
    if target.exists():
        raise FileExistsError(f'Ya existe una copia riggeada en {target}.')
    bpy.context.window.scene = bpy.data.scenes['Conejo · revisión de modelo']
    collection = bpy.data.collections[COLLECTION]
    pieces = {obj.name: obj for obj in collection.objects}
    assert set(pieces) == {BODY, TAIL, TAIL_FUR, 'Oreja · L', 'Oreja · R', *FACE}
    assert all(obj.type == 'MESH' and not obj.parent and not obj.vertex_groups for obj in pieces.values())
    rest = {name: evaluated_points(obj) for name, obj in pieces.items()}
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    rig = create_skeleton(collection, pieces)
    heat_vertices = body_weights(pieces[BODY], rig)
    armature_modifier(pieces[BODY], rig)
    transitions = smooth_transitions(pieces[BODY])
    skin_ears(pieces, rig)
    rig.data.bones['tail'].use_deform = True
    for name in (TAIL, TAIL_FUR):
        skin_piece(pieces[name], rig, ('tail',), lambda point: {'tail': 1.})
    for name in FACE:
        skin_piece(pieces[name], rig, ('head',), lambda point: {'head': 1.})
    test_rig(rig, pieces, rest)
    active(rig)
    bpy.ops.object.mode_set(mode='POSE')
    bpy.ops.pose.select_all(action='DESELECT')
    for area in bpy.context.screen.areas:
        if area.type == 'VIEW_3D':
            area.spaces.active.overlay.show_overlays = True
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(target), compress=True)
    print(f'CONEJO RIG GUARDADO: {len(rig.data.bones)} huesos, {len(pieces)} piezas, '
          f'{heat_vertices}/{len(pieces[BODY].data.vertices)} vértices inicializados por calor, '
          f'{transitions} ajustados en las transiciones.', flush=True)


if __name__ == '__main__':
    main()
