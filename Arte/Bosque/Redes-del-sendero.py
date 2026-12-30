"""Dos redes camufladas entre el claro del conejo y la subida al río."""

from math import cos, pi, radians, sin, sqrt, tau
from pathlib import Path
from random import Random
from runpy import run_path
import sys

import bpy
from mathutils import Vector, noise


HERE = Path(__file__).resolve().parent
TRAIL = run_path(str(HERE / 'Senda-Profunda.py'))
apply_path_soil = TRAIL['apply_path_soil']
BASE = TRAIL['PREVIOUS']
NET = BASE['TOOLS']
Mesh, game, coord, tube, strand, material, surface, rubble, blades, smooth = (
    BASE.get(k, TRAIL.get(k)) for k in
    ('Mesh', 'game', 'coord', 'tube', 'strand', 'material', 'surface_mesh', 'rubble', 'blades', 'smooth')
)
ROCK_X, LIP, ROCK_Z = 5.10, 11.58, .38
ROCK_SPAWN_Z = 1.28
ROCK_RAMP = (7.88, 14.08, ROCK_Z - 1.38, ROCK_Z + 1.38)
BOTTLE_X, BOTTLE_Z = 24.72, -.73
BOTTLE_LIFT, BOTTLE_TURN = .063, radians(24.)
SITES = ((13.48, .24), (28.48, .24))
SECOND_RAMP = (SITES[1][0] - 1.15, SITES[1][0] + .69, -2.07, 1.76)
RNG = Random(41373)


def zones(ground):
    def rock_run(x, z):
        cross = abs(z - ROCK_Z)
        feather = 1. - smooth(.58, 1.38, cross)
        entry = smooth(7.88, 8.87, x) * (1. - smooth(12.93, 14.08, x))
        crest = .412 - .433 * smooth(LIP, 13.39, x)
        path = max(ground(x, z), crest + .04 * min(cross, .95) ** 2)
        return ground(x, z) + (path - ground(x, z)) * feather * entry + .017

    def second_rise(x, z):
        offset = x - SITES[1][0]
        hill = smooth(-1.15, -.07, offset) * (1. - smooth(.14, .69, offset))
        cross = smooth(-2.07, -1.43, z) * (1. - smooth(.98, 1.76, z))
        feather = smooth(-1.15, -.89, offset) * (1. - smooth(.40, .69, offset))
        return ground(x, z) + (.146 * hill + .010 * feather) * cross

    return rock_run, second_rise


def terrain_height(x, z, bounds, grade):
    x0, x1, z0, z1 = bounds
    edge = min(x - x0, x1 - x, z - z0, z1 - z) + .065 * sin(x * 9.1 + z * 8.3)
    return grade(x, z) - .052 * (1. - smooth(.02, .44, edge))


def litter_surface(ground, grade, bounds):
    x0, x1, z0, z1 = bounds

    def floor(x, z):
        base = ground(x, z)
        if x0 <= x <= x1 and z0 <= z <= z1:
            return max(base, terrain_height(x, z, bounds, grade))
        return base

    return floor


def ground_leaf(mesh, floor, x, z, size, lift, tone):
    height = floor(x, z)
    start = len(mesh.rest)
    NET['leaf'](mesh, x, height + lift, z, size, tone)
    for i in range(start, len(mesh.rest)):
        vx, vz, vy = mesh.rest[i]
        mesh.rest[i] = (vx, vz, vy + floor(-vx, -vz) - height)


def build_net(group, palette, variant, site, height_at):
    # Every individual strand keeps its topology through the three poses.
    x, z = site
    ground = height_at(x, z)
    net, knots, ropes = (Mesh(True) for _ in range(3))
    sides, levels = 28, 10
    rows = []
    for row in range(levels):
        t = row / (levels - 1)
        nodes = []
        for col in range(sides):
            a = tau * (col + .5 * (row % 2)) / sides + RNG.uniform(-.015, .015)
            ripple = 1 + .067 * sin(3 * a + t * 7) + .046 * cos(6 * a - t * 11)
            spread = ripple * (.085 + 2.39 * t ** .81)
            depth = .07 + (.78 if variant == 1 else .72) * t
            flat = game(depth * cos(a), .011 + .018 * sin(a * 4 + t * 12) ** 2, spread * sin(a))
            flat.y += height_at(x + flat.x, z + flat.z) - ground
            r = (.10 + .88 * sin(pi * (.053 + .89 * t)) ** .84) * (1. - .24 * t) * ripple
            if row < 2:
                r *= (.41, .85)[row]
            pocket = game(.704 * r * cos(a) + .075 * sin(t * 4),
                          .036 + 1.92 * t + .115 * sin(a + .7) * sin(pi * t), r * sin(a))
            raised = pocket + game(.10 + .066 * (1 - t), 2.30, .058 * (1 - t))
            node = (flat, pocket, raised)
            nodes.append(node)
            if row > 0 and (col + row) % 4 != 0:
                tone = RNG.choice(((.55, .515, .448), (.58, .545, .471), (.47, .444, .381)))
                paths = [[p + game(.034 * cos(a + i * 2.33), .022 * sin(a + i * 2.33),
                                   .034 * sin(a + i * 2.33)) for i in range(6)] for p in node]
                tube(knots, paths, [.012, .018, .018, .017, .013, .009], tone, 6, 3.5)
        rows.append(nodes)

    for row, nodes in enumerate(rows):
        for col, node in enumerate(nodes):
            tone = RNG.choice(((.62, .568, .491), (.55, .506, .435), (.48, .452, .387), (.59, .55, .46)))
            width = RNG.uniform(.0115, .0165)
            if row < levels - 1:
                for other in (col, (col + (1 if row % 2 else -1)) % sides):
                    strand(net, node, rows[row + 1][other], width, tone, RNG.uniform(.013, .029))
            if row in (0, levels - 1) or (row in (3, 6) and col % 3 == 0):
                strand(net, node, nodes[(col + 1) % sides], width * 1.23, tone, .018, 7)
    NET['tie_bottom'](net, knots, rows[0])

    anchor = game(.24, 5.74, -.028)
    sockets = (game(.04, .062, .045), game(.08, 2.27, .06), game(.21, 4.57, .05))
    upper = [[anchor.lerp(point, i / 23) + game(-.13 * sin(pi * i / 23), 0., .047 * sin(pi * i / 23))
              for i in range(24)] for point in sockets]
    tube(ropes, upper, [.023 + .0025 * sin(i * .63) for i in range(24)], (.42, .382, .322), 9, 3.)
    for j in (1, 8, 15, 22):
        strand(ropes, sockets, rows[-1][j], .021, (.57, .512, .426), .046, 8, 10)

    for piece, obj in (('Bolsa', net), ('Nudos', knots), ('Cabo superior', ropes)):
        model = obj.finish(f'Red {variant} · {piece}', palette['rope'], group)
        model.location = coord(game(x, ground, z))
        for key, values in (('Cerrar', (0., 1., .39, 0., 0.)), ('Izar', (0., 0., .61, 1.04, 1.))):
            block = model.data.shape_keys.key_blocks[key]
            block.slider_max = 1.10
            for frame, value in zip((1, 10, 20, 29, 43), values):
                block.value = value
                block.keyframe_insert(data_path='value', frame=frame)
            block.value = 0.
    return ground


def first_net_litter(cover, path, site, floor):
    rng = Random(32719)
    shades = ((.32,.245,.155),(.39,.30,.186),(.45,.345,.215),(.36,.328,.203),(.28,.246,.164))

    def drop(mesh, x, z, size, lift):
        ground_leaf(mesh, floor, x, z, size, lift, rng.choice(shades))

    # Keep the original random sequence for the other trap and surrounding forest.
    leaf_rng = NET['RNG'].getstate()
    try:
        for _ in range(1430):
            angle = rng.uniform(0., tau)
            radius = sqrt(rng.random()) * (1. + .11 * sin(angle * 3.) + .07 * cos(angle * 5.))
            x = site[0] + .91 * cos(angle) * radius
            z = site[1] + 2.49 * sin(angle) * radius
            drop(cover, x, z, rng.uniform(.13, .28), rng.uniform(.014, .048))

        for _ in range(2750):
            x, z = rng.uniform(7.6, 15.7), rng.uniform(-2.55, 3.04)
            across = abs(z - ROCK_Z + .29 * sin(.89 * x))
            edge = smooth(7.6, 9.07, x) * (1. - smooth(14.58, 15.7, x))
            edge *= 1. - smooth(1.02, 2.64, across)
            clumps = .68 + .16 * sin(x * 2.5 + z * 3.2) + .16 * sin(x * 4.2 - z * 3.7)
            if rng.random() > edge * clumps:
                continue
            drop(path, x, z, rng.uniform(.095, .231), rng.uniform(.012, .028))
    finally:
        NET['RNG'].setstate(leaf_rng)


def second_net_litter(site, floor):
    cover, path = Mesh(), Mesh()
    rng = Random(97041)
    shades = ((.31,.245,.167),(.39,.308,.214),(.43,.354,.238),(.35,.345,.228),(.30,.271,.186))
    leaf_rng = NET['RNG'].getstate()
    try:
        for _ in range(4000):
            along = rng.uniform(-5.65, 5.35)
            across = rng.uniform(-3.22, 3.57)
            edge = smooth(-5.65, -3.50, along) * (1. - smooth(3.20, 5.35, along))
            depth = abs(across - .34 * sin(.94 * along + .81))
            edge *= 1. - smooth(1.22, 3.34, depth)
            clumps = (.52 + .15 * sin(along * 1.84 + across * 2.30)
                      + .13 * cos(along * 2.62 - across * 1.85))
            if rng.random() > edge * clumps:
                continue
            footprint = (along / .83) ** 2 + (across / 2.35) ** 2
            lifts = rng.random() < .52 * (1. - smooth(.36, 1., footprint))
            ground_leaf(cover if lifts else path, floor, site[0] + along, site[1] + across,
                        rng.uniform(.093, .233), rng.uniform(.012, .032), rng.choice(shades))
    finally:
        NET['RNG'].setstate(leaf_rng)
    return cover, path


def leaf_cover(group, palette, site, height_at, index):
    leaves, margins = Mesh(), Mesh()
    shades = ((.41,.32,.21),(.32,.29,.205),(.43,.365,.245),(.37,.39,.26),(.46,.39,.267))
    for i in range(760):
        a = RNG.uniform(0., tau)
        radial = sqrt(RNG.random())
        sector = 1. + .14 * sin(a * 3 + index) + .09 * cos(a * 5)
        loose = i >= 598
        spread = (1.36 if loose else 1.) * radial * sector
        x = site[0] + (.89 if index == 1 else .81) * cos(a) * spread
        if index == 2 and x > site[0] + .69:
            continue
        z = site[1] + 2.47 * sin(a) * spread
        lift = RNG.uniform(.037,.096)
        height = height_at(x,z) + (lift * .48 if index == 1 else lift)
        NET['leaf'](margins if loose else leaves,x,height,z,RNG.uniform(.10,.233),RNG.choice(shades))
    if index == 1:
        first_net_litter(leaves, margins, site, height_at)
    else:
        # Keep the original scatter draws above so the woodland and props stay in place.
        leaves, margins = second_net_litter(site, height_at)
    cover=leaves.finish(f'Camuflaje · Red {index}',palette['leaves'],group,False)
    margins.finish(f'Hojarasca · Red {index}',palette['leaves'],group,False)
    for frame,value in ((1,False),(6,True)):
        cover.hide_render=value
        cover.keyframe_insert(data_path='hide_render',frame=frame)
        cover.hide_viewport=value
        cover.keyframe_insert(data_path='hide_viewport',frame=frame)
    cover.hide_render=cover.hide_viewport=False


def surroundings(group, palette, original, paths, heights):
    for index, ((x, z), y) in enumerate(zip(SITES, heights), 1):
        rocks, roots, grass = Mesh(), Mesh(), Mesh()
        for side, depth in ((-1, -1.48), (1, 3.13)):
            for i in range(6):
                px = x + RNG.uniform(-.90, .91)
                pz = depth + side * RNG.uniform(.22, 1.01)
                py = original(px, pz)
                height = RNG.uniform(.23, .90)
                width, tall, thickness = RNG.uniform(.53, 1.23), RNG.uniform(.83, 2.01), RNG.uniform(.66, 1.15)
                if side < 0:
                    height *= .29
                    tall *= .44
                rubble(rocks, (px, py + height, pz), (width, tall, thickness))
                blades(grass, px, py, pz, RNG.uniform(.12, .30))
            trunk_z = depth + side * .47
            base_y = original(x + .63, trunk_z)
            if side > 0:
                tube(roots, [[game(x + .73, base_y - .20, trunk_z), game(x + .61, base_y + .78, trunk_z + .11),
                              game(x + .29, y + 2.72, trunk_z - side * .12), game(x + .81, y + 5.63, trunk_z - side * .26),
                              game(x + .55, y + 8.92, trunk_z + side * .30)]],
                     [.68, .53, .46, .34, .21], (.285, .28, .226), 13, 1.1)
            else:
                tube(roots, [[game(x - 1.01, base_y - .06, trunk_z - .37),
                              game(x - .63, base_y + .36, trunk_z - .25), game(x + .12, base_y + .24, trunk_z + .10),
                              game(x + .87, base_y + .19, trunk_z + .06), game(x + 1.39, base_y - .05, trunk_z - .41)]],
                     [.15, .28, .30, .17, .045], (.288, .266, .211), 12, 1.3)
            for j in range(5):
                a = j * tau / 5 + RNG.uniform(-.2, .2)
                tip = game(x + .63 + cos(a) * 1.17, base_y, trunk_z + sin(a) * .94)
                tip.y = original(tip.x, tip.z) - .04
                rootHeight = .62 if side > 0 else .30
                tube(roots, [[game(x+.60, base_y+rootHeight, trunk_z),
                              game(x+.61+.40*cos(a), base_y+rootHeight*.50, trunk_z+.39*sin(a)), tip]],
                     [.25, .162, .019], (.29, .283, .221), 9, 1.3)
            if side > 0:
                tube(roots, [[game(x + .81, y + 5.83, trunk_z - .32), game(x + .58, y + 5.61, z + 1.46),
                              game(x + .24, y + 5.74, z - .028), game(x - .25, y + 6.04, z - 1.15),
                              game(x - .63, y + 6.44, z - 1.87)]],
                     [.33, .255, .179, .112, .032], (.305, .288, .227), 12, 1.15)
        for label, mesh, mat in (('Paredes', rocks, 'rock'), ('Raíces', roots, 'bark'), ('Briznas', grass, 'grass')):
            mesh.finish(f'{label} · Red {index}', palette[mat], group)

    def terrain_piece(t, u, x0, x1, z0, z1, grade):
        x, z = x0 + (x1-x0)*t, z0 + (z1-z0)*u
        # Sink the outer seam into the forest floor where the two meshes meet.
        return game(x, terrain_height(x, z, (x0, x1, z0, z1), grade), z)

    for index, (x0,x1,z0,z1,grade) in enumerate((
        (*ROCK_RAMP, paths[0]),
        (*SECOND_RAMP, paths[1])
    ), 1):
        surface(f'Suelo · Subida de la red {index}', lambda t,u: terrain_piece(t,u,x0,x1,z0,z1,grade),
                lambda p: (.31 + .026*sin(p.x*3+p.z), .32 + .028*cos(p.z*5+p.x), .234+.018*sin(p.z*3)),
                group, palette['soil'], (58, 36))

    tracks = Mesh()
    for side in (-1., 1.):
        rows = []
        for i in range(51):
            x = 8.69 + i * .088
            center = ROCK_Z + side * .241 + .021 * sin(x * 2.3 + side)
            width = (.059 + .022 * sin(i * 1.4)) * smooth(8.66, 9.18, x)
            rows.append([tracks.vertex(game(x, paths[0](x, z) + .007, z),
                         ((.275,.261,.204) if j == 1 else (.36,.354,.267)), (x,z))
                         for j,z in enumerate((center-width,center,center+width))])
        for a,b in zip(rows,rows[1:]):
            for i in range(2):
                tracks.face(a[i],a[i+1],b[i+1],b[i])
    tracks.finish('Surcos · La piedra hacia la bajada', palette['soil'], group, False)


def woodland(group, palette, ground):
    trees, canopy, undergrowth, leaves, stones = (Mesh() for _ in range(5))
    for start, end in ((15.1, 26.7), (30.1, 42.0)):
        for row, depth in enumerate((5.3, 9.4, 14.0)):
            for i in range(8):
                x = start + (end - start) * (i + .35 + RNG.uniform(-.25, .25)) / 8.
                z = depth + RNG.uniform(-1.35, 1.35)
                TRAIL['tree'](trees, canopy, x, z, RNG.uniform(.35, .76),
                              RNG.uniform(10.1, 16.9) + row * .6, ground, row == 0)
        for i in range(1300):
            x, z = RNG.uniform(start, end), RNG.uniform(-5.1, 6.4)
            if abs(z) > .75 or RNG.random() < .18:
                blades(undergrowth, x, ground(x, z), z, RNG.uniform(.076, .29))
            if i % 3 == 0:
                NET['leaf'](leaves, x, ground(x, z) + .018, z, RNG.uniform(.069, .16),
                            RNG.choice(((.34,.28,.20),(.39,.33,.23),(.29,.28,.19))))
        for i in range(13):
            x, z = RNG.uniform(start, end), RNG.choice((-1., 1.)) * RNG.uniform(2.9, 5.4)
            r = RNG.uniform(.18, .59)
            rubble(stones, (x, ground(x, z) + r * .20, z), (r, r * .68, r * 1.2))
    trees.finish('Raíces · Bosque entre las redes y el río', palette['bark'], group)
    canopy.finish('Briznas · Copas del bosque intermedio', palette['grass'], group)
    undergrowth.finish('Briznas · Hierba del bosque intermedio', palette['grass'], group)
    leaves.finish('Hojarasca · Bosque intermedio', palette['leaves'], group, False)
    stones.finish('Paredes · Piedra baja del bosque intermedio', palette['rock'], group)


def old_whisky_bottle(group, glass_material, paper_material):
    glass, details = Mesh(), Mesh()
    # Sample only these fixed counts so the woodland scatter keeps its seed.
    stains = tuple(RNG.uniform(.72,1.16) for _ in range(11))
    seams = tuple(NET['RNG'].uniform(-.03,.03) for _ in range(12))
    sections = (
        (-.185,.045,.040,.55),(-.175,.055,.048,.53),(-.154,.056,.050,.51),
        (-.104,.056,.051,.51),(-.050,.057,.051,.51),(.015,.058,.051,.51),
        (.056,.056,.050,.54),(.083,.047,.041,.62),(.111,.026,.024,.87),
        (.128,.022,.020,1.),(.170,.022,.020,1.),(.178,.027,.025,1.),
        (.188,.027,.025,1.),(.193,.023,.021,1.),
    )
    rings = []
    for i,(x,ry,rz,shape) in enumerate(sections):
        ring = []
        for j in range(12):
            a = tau*j/12
            y,z = cos(a),sin(a)
            grime = stains[(i+3*j)%len(stains)] + seams[j]
            tone = (.397,.275,.163) if i>1 else (.294,.225,.153)
            if (2*i+j)%9 in (0,1):
                tone = (.355,.321,.267)
            ring.append(glass.vertex(game(x,ry*abs(y)**shape*(1 if y>=0 else -1),
                rz*abs(z)**shape*(1 if z>=0 else -1)),tuple(c*grime for c in tone),(j/12,x*4.2)))
        if rings:
            for j in range(12):
                k=(j+1)%12
                glass.face(rings[-1][j],rings[-1][k],ring[k],ring[j])
        rings.append(ring)
    glass.face(*rings[0][::-1])
    glass.face(*rings[-1])
    glass.finish('Botella · Vidrio sucio',glass_material,group)

    rows=[]
    for i,x in enumerate((-.146,-.116,-.078,-.031,.011,.049,.064)):
        row=[]
        for j,angle in enumerate((-1.62,-1.23,-.79,-.40,0.,.38,.58)):
            y,z=cos(angle),sin(angle)
            nick = .005*sin(i*1.8+j*2.2) if i in (0,6) or j in (0,6) else 0.
            p=game(x+nick,.060*abs(y)**.51*(1 if y>=0 else -1),.054*abs(z)**.51*(1 if z>=0 else -1))
            shade=stains[(i+2*j)%len(stains)]
            tone=(.59,.49,.34) if 0<i<6 and 0<j<6 else (.40,.32,.24)
            row.append(details.vertex(p,tuple(c*shade for c in tone),(i/6.,j/6.)))
        if rows:
            for j in range(6):
                details.face(rows[-1][j],rows[-1][j+1],row[j+1],row[j])
        rows.append(row)

    letters=(
        ((0,1),(.15,0),(.5,.54),(.85,0),(1,1)),
        ((0,1),(0,0),None,(0,.51),(1,.51),None,(1,1),(1,0)),
        ((.50,0),(.50,1)),
        ((.98,.99),(0,.99),(0,.52),(1,.52),(1,.01),(0,.01)),
        ((0,0),(0,1),None,(1,1),(0,.45),(1,0)),
        ((0,1),(.5,.51),(1,1),None,(.5,.51),(.5,0)),
    )
    for i,strokes in enumerate(letters):
        for a,b in zip(strokes,strokes[1:]):
            if a is None or b is None:
                continue
            u=game(-.126+i*.027+a[0]*.016,.062,-.017+a[1]*.030)
            v=game(-.126+i*.027+b[0]*.016,.062,-.017+b[1]*.030)
            edge=game(v.z-u.z,0.,u.x-v.x).normalized()*.00115
            details.face(*(details.vertex(p,(.215,.158,.103),(0.,0.)) for p in
                (u-edge,u+edge,v+edge,v-edge)))

    # Cork above the rolled rim.
    cork=[]
    for i,(x,radius) in enumerate(((.187,.019),(.202,.020),(.219,.018))):
        row=[]
        for j in range(12):
            a=tau*j/12.
            chip=.0025*seams[j]*18 if i==2 else 0.
            point=game(x+chip,radius*cos(a),radius*sin(a))
            color=tuple(c*stains[j%len(stains)] for c in (.431,.312,.181))
            row.append(details.vertex(point,color,(j/12.,i*.25)))
        if cork:
            for j in range(12):
                k=(j+1)%12
                details.face(cork[-1][j],cork[-1][k],row[k],row[j])
        cork.append(row)
    details.face(*cork[-1])
    details.finish('Botella · Etiqueta gastada y corcho',paper_material,group)


def bottle_materials():
    return (
        material('Vidrio ámbar con tierra',(.071,.041,.021),(.33,.21,.104),.64,.21,19),
        material('Papel húmedo y corcho',(.127,.093,.052),(.47,.36,.22),.92,.12,32),
    )


def props(scene, palette):
    stone = bpy.data.collections.new('Piedra empujable')
    bottle = bpy.data.collections.new('Botella lanzable')
    for group in (stone,bottle):
        scene.collection.children.link(group)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4, radius=1.)
    mesh = bpy.context.object
    mesh.name = 'Piedra · Pivote central'
    stone.objects.link(mesh)
    for group in tuple(mesh.users_collection):
        if group != stone:
            group.objects.unlink(mesh)
    colors = mesh.data.color_attributes.new(name='Pintura',type='BYTE_COLOR',domain='POINT')
    for v,c in zip(mesh.data.vertices, colors.data):
        x,z,h = v.co
        n = noise.fractal(v.co*2.1, 1.1, 2., 3)
        v.co = (x*(.395+.052*n), z*(.366+.057*n), h*(.356+.049*n))
        moss = smooth(-.17,.53,h+n*.55)
        c.color_srgb = (.367-.062*moss+.04*n,.395-.021*moss+.04*n,.364-.11*moss+.05*n,1.)
    mesh.data.materials.append(palette['rock'])
    for face in mesh.data.polygons:
        face.use_smooth=True
    cloud=bpy.data.textures.new('CLOUDS · superficie porosa de la piedra', type='CLOUDS')
    cloud.noise_scale=.135
    modifier=mesh.modifiers.new('Erosión y veta de la piedra','DISPLACE')
    modifier.strength=.022
    modifier.texture=cloud

    old_whisky_bottle(bottle,palette['glass'],palette['paper'])
    return stone,bottle


def export(group, target):
    scene=bpy.context.scene
    temp=bpy.data.collections.new('Mallas evaluadas para Unity')
    scene.collection.children.link(temp)
    originals=[(obj,obj.name) for obj in group.objects]
    bpy.ops.object.select_all(action='DESELECT')
    for original,name in originals:
        clone=original.copy()
        clone.data=original.data.copy()
        original.name=name+' · editable'
        clone.name=name
        temp.objects.link(clone)
        if clone.data.shape_keys:
            clone.data.shape_keys.animation_data_clear()
            for key in clone.data.shape_keys.key_blocks:
                key.value=0.
        clone.select_set(True)
        bpy.context.view_layer.objects.active=clone
        for mod in tuple(clone.modifiers):
            bpy.ops.object.modifier_apply(modifier=mod.name)
        assert not clone.modifiers
    bpy.ops.export_scene.fbx(filepath=str(target),use_selection=True,object_types={'MESH'},
        use_mesh_modifiers=False,axis_forward='-Z',axis_up='Y',apply_scale_options='FBX_SCALE_UNITS',
        colors_type='LINEAR',prioritize_active_color=True,mesh_smooth_type='FACE',use_triangles=True,bake_anim=False)
    for clone in list(temp.objects):
        bpy.data.objects.remove(clone,do_unlink=True)
    bpy.data.collections.remove(temp)
    for obj,name in originals:
        obj.name=name


def main(target):
    root = bpy.context.scene
    root.name = 'Bosque · Redes obligatorias'
    for obj in list(root.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    ground_group=bpy.data.collections.new('Referencia temporal de altura')
    root.collection.children.link(ground_group)
    terrain=BASE['linked']('Barranco-del-bosque.blend','Relieve · Riberas y barranco',ground_group)
    bpy.context.view_layer.update()
    source=BASE['make_heights'](terrain)
    def original(x, z):
        return source(TRAIL['approach_origin'](x), z)
    paths=zones(original)
    floors = tuple(litter_surface(original, path, bounds)
                   for path, bounds in zip(paths, (ROCK_RAMP, SECOND_RAMP)))

    layout=bpy.data.collections.new('Dos pasos cerrados · piedra y palo')
    root.collection.children.link(layout)
    palette={
        'rope': material('Fibra usada, húmeda y mate',(.057,.045,.031),(.288,.234,.168),.88,.24,36),
        'rock': material('Roca del bosque',(.037,.048,.041),(.218,.247,.206),.89,.32,13),
        'soil': material('Barro oscuro y surcos',(.054,.064,.035),(.228,.250,.134),.92,.24,21),
        'bark': material('Corteza húmeda y partidas',(.046,.033,.020),(.200,.154,.100),.88,.33,17),
        'grass': material('Hierba de sombra',(.038,.056,.027),(.206,.265,.124),.9,.23,20),
        'leaves': material('Hojarasca del claro del conejo',(.091,.062,.032),(.33,.245,.144),.91,.13,22),
    }
    heights=[build_net(layout,palette,i,site,grade) for i,(site,grade) in enumerate(zip(SITES,paths),1)]
    surroundings(layout,palette,original,paths,heights)
    for i,(site,floor) in enumerate(zip(SITES,floors),1):
        leaf_cover(layout,palette,site,floor,i)
    palette['glass'], palette['paper'] = bottle_materials()
    stone,bottle=props(root,palette)
    woodland(layout,palette,original)
    for label,x,z,grade in (('Piedra',ROCK_X,ROCK_SPAWN_Z,paths[0]),('Labio',LIP,ROCK_Z,paths[0]),
                            ('Botella',BOTTLE_X,BOTTLE_Z,original)):
        print(label, x,z,grade(x,z),flush=True)
    print('Bolsas',heights,flush=True)
    bpy.data.objects.remove(terrain,do_unlink=True)
    bpy.data.collections.remove(ground_group)
    root.render.fps=24
    root.frame_start,root.frame_end=1,43
    for f,label in ((1,'Armadas'),(10,'Cierre'),(20,'Tirón de la cuerda'),(29,'Rebote'),(43,'Paso libre')):
        root.timeline_markers.new(label,frame=f)
    root.frame_set(1)
    copies=bpy.data.collections.new('Redes del sendero_backup')
    root.collection.children.link(copies)
    for group in (layout,stone,bottle):
        for obj in group.objects:
            copy=obj.copy()
            copy.data=obj.data.copy()
            copy.name=obj.name+'_backup'
            copies.objects.link(copy)
    copies.hide_render=copies.hide_viewport=True
    apply_path_soil(root)
    target.mkdir(parents=True,exist_ok=True)
    for group, filename in ((layout,'RedesDelSendero'),(stone,'PiedraRedSendero'),(bottle,'BotellaRedSendero')):
        export(group,target/(filename+'.fbx'))
    # Prop origins stay centred for export. Offsets below are only for the editable composition.
    next(iter(stone.objects)).location=coord(game(ROCK_X,paths[0](ROCK_X,ROCK_SPAWN_Z)+.366,ROCK_SPAWN_Z))
    for part in bottle.objects:
        part.location=coord(game(BOTTLE_X,original(BOTTLE_X,BOTTLE_Z)+BOTTLE_LIFT,BOTTLE_Z))
        part.rotation_euler.z=BOTTLE_TURN
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            view=area.spaces.active
            view.shading.color_type='VERTEX'
            view.region_3d.view_location=coord(game(23.3,1.8,.69))
            view.region_3d.view_rotation=Vector((.62,-1.4,.62)).to_track_quat('Z','Y')
            view.region_3d.view_distance=38.
    bpy.ops.wm.save_as_mainfile(filepath=str(target/'Redes-del-sendero.blend'),compress=True)


if __name__=='__main__':
    main(Path(sys.argv[sys.argv.index('--')+1]))
