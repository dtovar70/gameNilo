"""Crea la red y su claro en una escena nueva. Los recursos de origen se leen solamente."""

import math
import random
import sys
from pathlib import Path

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree


SOURCE = Path(__file__).resolve().parent
X, Z = 11.72, .28
ANCHOR = Vector((.13, 4.88, .12))
LIFT = 2.31
RNG = random.Random(91247)
UP = Vector((0, 1, 0))
TAU = math.tau


def game(x, y, z):
    return Vector((x, y, z))


def coord(point):
    return (-point.x, -point.z, point.y)


def ease(value):
    value = min(1, max(0, value))
    return value * value * (3 - 2 * value)


def material(name, dark, light, roughness, bump, scale):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*light, 1)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    shader = nodes.get('Principled BSDF')
    shader.inputs['Roughness'].default_value = roughness
    noise = nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = scale
    noise.inputs['Detail'].default_value = 3
    ramp = nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position = .19
    ramp.color_ramp.elements[0].color = (*dark, 1)
    ramp.color_ramp.elements[1].position = .76
    ramp.color_ramp.elements[1].color = (*light, 1)
    relief = nodes.new('ShaderNodeBump')
    relief.inputs['Strength'].default_value = bump
    relief.inputs['Distance'].default_value = .039
    links = mat.node_tree.links
    links.new(noise.outputs['Fac'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], shader.inputs['Base Color'])
    links.new(noise.outputs['Fac'], relief.inputs['Height'])
    links.new(relief.outputs['Normal'], shader.inputs['Normal'])
    return mat


class Mesh:
    def __init__(self, deform=False):
        self.rest = []
        self.closed = []
        self.raised = []
        self.faces = []
        self.colors = []
        self.uvs = []
        self.deform = deform

    def vertex(self, point, color, uv, closed=None, raised=None):
        i = len(self.rest)
        self.rest.append(coord(point))
        self.colors.append((*color, 1.))
        self.uvs.append(uv)
        if self.deform:
            self.closed.append(coord(closed))
            self.raised.append(coord(raised))
        return i

    def face(self, *ids):
        self.faces.append(tuple(reversed(ids)))

    def finish(self, name, mat, group, smooth=True):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.rest, [], self.faces)
        mesh.update()
        mesh.materials.append(mat)
        paint = mesh.color_attributes.new(name='Pintura', type='BYTE_COLOR', domain='POINT')
        mesh.color_attributes.active_color = paint
        mesh.color_attributes.render_color_index = 0
        for value, color in zip(paint.data, self.colors):
            value.color_srgb = color
        uv = mesh.uv_layers.new()
        for loop in mesh.loops:
            uv.uv[loop.index].vector = self.uvs[loop.vertex_index]
        for face in mesh.polygons:
            face.use_smooth = smooth
        obj = bpy.data.objects.new(name, mesh)
        group.objects.link(obj)
        if self.deform:
            obj.shape_key_add(name='Reposo')
            for key_name, points in (('Cerrar', self.closed), ('Izar', self.raised)):
                key = obj.shape_key_add(name=key_name)
                key.data.foreach_set('co', [v for point in points for v in point])
                key.value = 0
        return obj


def tube(mesh, poses, widths, tone, sides=8, texture_scale=1):
    phase = RNG.uniform(0, TAU)
    rings = []
    length = 0
    for i, radius in enumerate(widths):
        if i:
            length += (poses[-1][i] - poses[-1][i - 1]).length
        frames = []
        for points in poses:
            direction = (points[min(i + 1, len(points) - 1)] - points[max(0, i - 1)]).normalized()
            axis = direction.cross(UP if abs(direction.y) < .93 else Vector((1, 0, 0))).normalized()
            frames.append((points[i], axis, direction.cross(axis).normalized()))
        row = []
        for j in range(sides):
            a = TAU * j / sides
            ripple = 1 + .095 * math.sin(3 * a + phase + i * .81) + .046 * math.cos(5 * a - i * .52)
            points = [p + radius * ripple * (u * math.cos(a) + v * math.sin(a)) for p, u, v in frames]
            light = .84 + .13 * math.sin(a * 3 + phase) ** 2 + .08 * math.sin(i * 1.8 + a)
            uv = (j / sides, length * texture_scale)
            row.append(mesh.vertex(points[0], tuple(c * light for c in tone), uv, *points[1:]))
        if rings:
            for j in range(sides):
                k = (j + 1) % sides
                mesh.face(rings[-1][j], rings[-1][k], row[k], row[j])
        rings.append(row)
    for ring in (rings[0][::-1], rings[-1]):
        mesh.face(*ring)


def strand(mesh, a, b, radius, tone, sag, sides=7, count=5):
    phase = RNG.uniform(0, TAU)
    paths = []
    for start, end in zip(a, b):
        direction = end - start
        normal = direction.cross(UP).normalized()
        paths.append([start.lerp(end, t) + math.sin(math.pi * t) *
                      (normal * (sag * math.sin(t * 4 + phase)) - UP * sag * .6)
                      for t in [i / (count - 1) for i in range(count)]])
    tube(mesh, paths, [radius * (1 + .09 * math.sin(i * 2 + phase)) for i in range(count)], tone, sides, 3)


def terrain_surface():
    with bpy.data.libraries.load(str(SOURCE / 'Barranco-del-bosque.blend')) as (available, loaded):
        name = next(name for name in available.objects if name.startswith('Relieve') and 'Riberas' in name)
        loaded.objects = [name]
    obj = loaded.objects[0]
    result = BVHTree.FromPolygons([obj.matrix_world @ v.co for v in obj.data.vertices],
                                  [tuple(p.vertices) for p in obj.data.polygons])
    bpy.data.objects.remove(obj)
    return result


def ground(surface, x, z):
    point, *_ = surface.ray_cast(Vector((-X-x, -Z-z, 6)), Vector((0, 0, -1)), 12)
    if point is None:
        raise ValueError(f'No hay terreno bajo la red en {x:.2f}, {z:.2f}')
    return point.z


def tie_bottom(net, knots, inner_row):
    centers = tuple(sum((node[pose] for node in inner_row), Vector((0, 0, 0))) / len(inner_row)
                    for pose in range(3))
    tips = tuple(p + game(.013, -.016 if i == 0 else -.043, .010) for i, p in enumerate(centers))
    tone = (.57, .535, .46)
    for i in range(0, len(inner_row), 2):
        a = TAU * i / len(inner_row)
        loop = tuple(p + game(.023 * math.cos(a), .002 * math.sin(3 * a), .021 * math.sin(a)) for p in tips)
        strand(net, inner_row[i], loop, .011 + .0018 * math.cos(i * 1.52), tone, .007, 7, 6)

    # Two uneven wraps over the ends of the woven cords make the gathering read as a knot.
    for wrap in range(2):
        angle_offset = wrap * 1.38
        paths = []
        for pose, tip in enumerate(tips):
            path = []
            for i in range(17):
                t = i / 16
                a = t * TAU * 1.22 + angle_offset
                radius = (.034 + .009 * math.sin(t * TAU + wrap)) * (.82 if pose == 0 else 1)
                tilt = math.sin(a + angle_offset) * (.014 if pose == 0 else .023)
                path.append(tip + game(radius * math.cos(a), tilt + .014 * (t - .5),
                                       radius * math.sin(a) + .004 * wrap))
            paths.append(path)
        tube(knots, paths, [.011 + .004 * math.sin(math.pi * i / 16) for i in range(17)],
             (.54 + .023 * wrap, .503 + .015 * wrap, .432), 7, 4)


def packed_net(surface, level, close_bottom=True):
    net, knots, ropes = (Mesh(True) for _ in range(3))
    sides, levels = 26, 9
    rows = []
    for row in range(levels):
        t = row / (levels - 1)
        nodes = []
        for col in range(sides):
            a = TAU * (col + .5 * (row % 2)) / sides + RNG.uniform(-.016, .016)
            spread = .12 + 1.04 * t
            x, z = spread * 1.16 * math.cos(a), spread * .88 * math.sin(a)
            y = ground(surface, x, z) - level
            flat = game(x, y + .013 + .020 * math.sin(a * 5 + row * 1.1) + RNG.uniform(.005, .028), z)
            r = (.12 + .94 * math.sin(math.pi * (.08 + .84 * t)) ** .85) * (1 - .48 * t)
            r *= 1 + .071 * math.sin(a * 3 + t * 6)
            if close_bottom and row < 2:
                r *= (.24, .77)[row]
            shape = game(r * math.cos(a) + .14 * (t - .35),
                         .058 + 1.50 * t + .12 * t ** 3 * math.sin(a - .37),
                         r * .85 * math.sin(a) - .08 * t)
            closed = shape + game(.04 * math.sin(t * 3), -.02, 0)
            raised = shape + game(.10 + .09 * (1 - t), LIFT, .022 * (1 - t))
            nodes.append((flat, closed, raised))
            if row and (row + col) % 3 != 0:
                tint = RNG.choice(((.58,.54,.46), (.52,.49,.426), (.63,.59,.51)))
                coils = []
                for i, p in enumerate(nodes[-1]):
                    coil_radius = (.032 if i else .024) * (1 + .12 * math.sin(a))
                    coils.append([p + game(coil_radius * math.cos(turn * 2.34 + a),
                                           .018 * math.sin(turn * 2.34 + a),
                                           coil_radius * math.sin(turn * 2.34 + a) + turn * .005)
                                  for turn in range(6)])
                tube(knots, coils, [.0115, .017, .018, .016, .012, .008], tint, sides=6, texture_scale=4)
        rows.append(nodes)

    for row, nodes in enumerate(rows):
        for col, node in enumerate(nodes):
            tone = RNG.choice(((.61,.57,.49),(.54,.51,.44),(.65,.61,.53),(.58,.55,.485)))
            if row < levels - 1:
                for other in (col, (col + (1 if row % 2 else -1)) % sides):
                    strand(net, node, rows[row+1][other], RNG.uniform(.011,.0155), tone, RNG.uniform(.012,.031))
            if row in (levels - 1, 0) or (row in (3, 6) and col % 4 != 0):
                strand(net, node, nodes[(col+1) % sides], RNG.uniform(.014,.020), tone, .016, 8)

    # Keep the upper tie in the same place in all three shapes.
    junction = (game(.01, .22, .02), game(.12, 2.13, -.035), game(.18, 4.30, .06))
    paths = []
    for point in junction:
        paths.append([ANCHOR.lerp(point, t) + game(-.12 * math.sin(math.pi*t), 0, .043*math.sin(math.pi*t))
                      for t in [i/18 for i in range(19)]])
    tube(ropes, paths, [.029 + .002 * math.cos(i*.8) for i in range(19)], (.57,.52,.44), 11, 2)
    for col in (1, 7, 13, 19):
        strand(ropes, junction, rows[-1][col], .0185, (.58,.54,.46), .063, 8, 10)
        # Short loose ends around the fixtures.
        tie = tuple(p + game(.07, -.105, .026) for p in rows[-1][col])
        strand(ropes, rows[-1][col], tie, .012, (.58,.51,.42), .015, 6)
    if close_bottom:
        state = RNG.getstate()
        tie_bottom(net, knots, rows[0])
        RNG.setstate(state)
    return net, knots, ropes


def dirt_track(surface, level):
    mesh = Mesh()
    rows = []
    for i in range(61):
        x = -7.46 + 6.52 * i / 60
        ends = ease((x+7.46)/1.24) * ease((-.94-x)/1.18)
        grade = .58 - .076 * (x+5.83)
        row = []
        for j in range(15):
            z = (j-7) * .148
            native = ground(surface, x, z) - level
            width = ease((1.05-abs(z))/.46)
            groove = -.033 * math.exp(-((z-.017)/.22)**2)
            soil = max(native, grade + groove)
            height = native + (soil-native)*ends*width + .013
            tint = (.30,.335,.265) if abs(z)>.52 else (.33,.326,.253)
            noise = RNG.uniform(.90,1.12)
            row.append(mesh.vertex(game(x,height,z),tuple(c*noise for c in tint),(x*.52,z*.52)))
        rows.append(row)
    for first, second in zip(rows, rows[1:]):
        for i in range(len(first)-1):
            mesh.face(first[i], first[i+1], second[i+1], second[i])
    return mesh


def branch_frame(surface, level):
    bark = Mesh()
    q = lambda x,z: ground(surface,x,z)-level
    trunk = [game(.91, q(.91,2.16)-.12,2.16), game(.87,.68,2.20), game(.66,1.83,2.29),
             game(.45,3.45,2.54), game(.29,5.32,2.69), game(.77,7.14,2.98), game(1.15,9.85,3.45)]
    tone = (.28,.30,.252)
    tube(bark, [trunk], [.84,.61,.46,.385,.32,.258,.14], tone, 18)
    limb = [game(.60,3.89,2.50),game(.48,4.44,1.91),game(.29,4.79,1.17),
            ANCHOR + game(0,.145,0),game(-.29,5.31,-.68),game(-.63,5.57,-1.53)]
    tube(bark, [limb], [.36,.285,.213,.161,.10,.037], (.34,.344,.277), 12)
    for a,b in ((limb[3],game(-.2,5.64,-.88)),(limb[2],game(1.39,5.76,.81)),
                (limb[4],game(-1.28,5.82,-.99)),(trunk[4],game(1.37,6.88,1.49))):
        strand(bark, (a,), (b,), .141, tone, .17, 9, 7)
    for x,z in ((-.68,1.38),(1.38,1.21),(2.46,2.79),(-.65,2.93),(1.03,3.67)):
        root = [game(.87,.31,2.17),game((x+.87)*.5,q((x+.87)*.5,(z+2.17)*.5)+.25,(z+2.17)*.5),
                game(x,q(x,z)+.04,z)]
        tube(bark, [root], [.29,.154,.021], (.30,.322,.254), 11)
    return bark


def leaf(mesh, x, y, z, radius, tone):
    angle = RNG.uniform(0, TAU)
    axis = game(math.cos(angle), RNG.uniform(-.17,.20), math.sin(angle))
    right = game(-axis.z, 0, axis.x)
    point = game(x,y,z)
    ids = []
    for a,b,h in ((-.57,0,0),(-.21,-.38,.09),(.20,-.32,.06),(.58,0,0),(.12,.34,.10),(-.27,.30,.054)):
        color = tuple(c * RNG.uniform(.83,1.05) for c in tone)
        ids.append(mesh.vertex(point + radius*(a*axis + b*right + h*UP),color,(a+.57,b+.38)))
    rib = mesh.vertex(point+UP*radius*.12,tone,(.50,.38))
    for i in range(len(ids)):
        mesh.face(rib,ids[i],ids[(i+1)%len(ids)])


def camouflage(surface, level):
    cover, edges = Mesh(), Mesh()
    colors = ((.41,.32,.21),(.32,.29,.205),(.43,.365,.245),(.37,.39,.26),(.46,.39,.267))
    for i in range(335):
        angle = RNG.uniform(0,TAU)
        r = math.sqrt(RNG.random()) * (1.06 if i < 228 else 1.74)
        x,z = 1.24*r*math.cos(angle),.96*r*math.sin(angle)
        y = ground(surface,x,z)-level + RNG.uniform(.045,.093)
        leaf(cover if i < 228 else edges,x,y,z,RNG.uniform(.082,.208),RNG.choice(colors))
    return cover, edges


def main(out):
    surface = terrain_surface()
    level = ground(surface, 0, 0)
    scene = bpy.context.scene
    for obj in list(scene.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    scene.render.fps = 24
    scene.frame_end = 49
    group = bpy.data.collections.new('Red de captura · Senda del bosque')
    scene.collection.children.link(group)
    backup = bpy.data.collections.new('Red de captura_backup')
    scene.collection.children.link(backup)
    fiber = material('Fibra húmeda y mate',(.16,.137,.107),(.41,.375,.297),.86,.20,63)
    ties = material('Nudos gastados',(.14,.12,.092),(.37,.342,.28),.88,.34,82)
    bark = material('Rama y raíces húmedas',(.061,.056,.041),(.211,.224,.160),.91,.26,14)
    dirt = material('Tierra hundida de la rodada',(.055,.057,.039),(.144,.146,.109),.89,.24,39)
    dry = material('Hojarasca seca',(.101,.071,.039),(.234,.179,.104),.91,.12,31)
    net, knots, rope = packed_net(surface,level)
    cover, edges = camouflage(surface,level)
    result = [net.finish('Bolsa',fiber,group),knots.finish('Nudos',ties,group),
              rope.finish('Cuerda',fiber,group),branch_frame(surface,level).finish('Rama',bark,group),
              dirt_track(surface,level).finish('Rodada',dirt,group),
              cover.finish('Camuflaje',dry,group,False),edges.finish('Hojas del borde',dry,group,False)]
    for obj in result:
        clone = obj.copy()
        clone.data = obj.data.copy()
        clone.name = obj.name+'_backup'
        backup.objects.link(clone)
    backup.hide_render = True
    backup.hide_viewport = True
    # Vista previa en Blender. Unity controla estas formas desde el disparador.
    for obj in result[:3]:
        for frame, shut, lift in ((1,0,0),(7,.24,0),(15,1,0),(22,.79,.21),(30,.27,.73),(38,0,1),(49,0,1)):
            for key, value in (('Cerrar',shut),('Izar',lift)):
                shape = obj.data.shape_keys.key_blocks[key]
                shape.value = value
                shape.keyframe_insert(data_path='value',frame=frame,group='Recoger la red')
    scene.frame_set(1)
    for obj in result:
        assert not obj.modifiers, obj.name
        assert obj.type == 'MESH', obj.name
        obj.select_set(True)
    bpy.context.view_layer.objects.active = result[0]
    for area in bpy.context.screen.areas:
        if area.type == 'VIEW_3D':
            area.spaces.active.region_3d.view_location = Vector((.60,-.18,2.17))
            area.spaces.active.region_3d.view_distance = 12.
            area.spaces.active.shading.color_type = 'MATERIAL'
    out.mkdir(parents=True,exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(out / 'Red-de-captura.blend'))
    bpy.ops.export_scene.fbx(filepath=str(out/'RedDeCaptura.fbx'), use_selection=True, object_types={'MESH'},
        use_mesh_modifiers=False, axis_forward='-Z', axis_up='Y', apply_scale_options='FBX_SCALE_UNITS',
        colors_type='LINEAR', mesh_smooth_type='FACE', use_triangles=True, bake_anim=False)
    print(f'RED suelo={level:.4f} m | PIEZAS ' + ', '.join(f'{o.name}={len(o.data.vertices)}' for o in result))


if __name__ == '__main__':
    if '--' not in sys.argv:
        raise SystemExit('Indica el directorio de salida después de --')
    main(Path(sys.argv[sys.argv.index('--')+1]))
