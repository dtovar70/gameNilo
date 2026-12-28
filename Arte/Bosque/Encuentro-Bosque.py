"""Geometría del refugio y ampliación del árbol que recibe los hachazos."""
import math
import random
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

TAU = math.tau
UP = Vector((0., 0., 1.))


def mesh(scene, name, vertices, faces, color, parent=None, uv=None, smooth=True):
    data = bpy.data.meshes.new(name)
    data.from_pydata(vertices, [], faces)
    data.update()
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    obj.parent = parent
    paint = data.color_attributes.new(name="Color", type="FLOAT_COLOR", domain="POINT")
    for i, p in enumerate(vertices):
        paint.data[i].color = color(i, p) if callable(color) else color
    if uv:
        coords = data.uv_layers.new(name="Superficie")
        for loop in data.loops:
            coords.data[loop.index].uv = uv(vertices[loop.vertex_index])
    for face in data.polygons:
        face.use_smooth = smooth
    return obj


def wood(scene, name, path, radii, rng, parent=None, sides=12):
    vertices, faces = [], []
    points = [Vector(p) for p in path]
    for n, (point, radius) in enumerate(zip(points, radii)):
        tangent = (points[min(n+1, len(points)-1)] - points[max(n-1, 0)]).normalized()
        a = (tangent.cross(Vector((0., 1., 0.))) if abs(tangent.y)<.93 else tangent.cross(UP)).normalized()
        b = tangent.cross(a).normalized()
        for k in range(sides):
            angle = TAU*k/sides
            profile = radius*(1. + .15*math.sin(angle*3.+n*.31) + rng.uniform(-.085,.085))
            vertices.append(point + profile*(math.cos(angle)*a + math.sin(angle)*b))
    faces.append(tuple(reversed(range(sides))))
    for row in range(len(points)-1):
        for col in range(sides):
            a = row*sides+col
            b = row*sides+(col+1)%sides
            faces.append((a,b,b+sides,a+sides))
    faces.append(tuple(range(len(vertices)-sides,len(vertices))))
    return mesh(scene,name,vertices,faces,lambda _,p: (
        .29+rng.random()*.055, .24+rng.random()*.055, .18+rng.random()*.041,1.),
        parent, lambda p:(p.x*.61+p.y*.36,p.z*.56))


def leaves(scene, name, groups, rng, parent):
    vertices, faces, palette = [], [], []
    for center, radii, count in groups:
        center = Vector(center)
        for _ in range(count):
            axis = Vector((rng.gauss(0.,1.),rng.gauss(0.,1.),rng.gauss(-.04,.34))).normalized()
            cross = axis.cross(UP).normalized()
            point = center + Vector((rng.gauss(0., radii[0]),rng.gauss(0., radii[1]),rng.gauss(0., radii[2])))
            length = rng.uniform(.11,.36)
            width = length*rng.uniform(.31,.57)
            idx = len(vertices)
            vertices.extend((point-axis*length, point-cross*width,
                             point+axis*length, point+cross*width, point+UP*width*.33))
            faces.extend((idx+4,idx+k,idx+(k+1)%4) for k in range(4))
            olive = rng.uniform(.74,1.22)
            palette.extend(((.19*olive,.27*olive,.12*olive,1.),)*5)
    return mesh(scene,name,vertices,faces,lambda i,_:palette[i],parent,
                lambda p:(p.x*.4,.9),smooth=False)


def rock(scene, name, origin, size, seed, parent):
    rng = random.Random(seed)
    origin, size = Vector(origin), Vector(size)
    vertices, faces = [], []
    horizontal, rings = 16, 8
    spin = rng.uniform(-.3,.3)
    cap = math.pi/(rings+1)
    vertices.append(origin+Vector((-.08*size.x,0.,-size.z)))
    for row in range(1,rings+1):
        a = row*cap
        for col in range(horizontal):
            b = TAU*col/horizontal+spin
            irregular = 1.+.105*math.sin(3.*b+.4*row)+rng.uniform(-.095,.09)
            x = math.cos(b)*math.sin(a)*size.x*irregular
            depth = math.sin(b)*math.sin(a)*size.y*irregular
            z = -math.cos(a)*size.z
            z += .11*math.sin(b+row*.42)*size.z
            vertices.append(origin+Vector((x+.13*z,depth,z)))
    vertices.append(origin+Vector((.11*size.x,.05*size.y,size.z)))
    for col in range(horizontal):
        nxt = (col+1)%horizontal
        faces.append((0,1+nxt,1+col))
        for row in range(rings-1):
            k = 1+row*horizontal
            faces.append((k+col,k+nxt,k+horizontal+nxt,k+horizontal+col))
        top = 1+(rings-1)*horizontal
        faces.append((top+col,top+nxt,len(vertices)-1))

    def paint(_, p):
        moss = min(1.,max(0.,(p.z-origin.z)/size.z+.36))
        pattern = .94+.13*math.sin(p.x*11+p.z*23)+rng.uniform(-.06,.06)
        return (pattern*(.28-.068*moss),pattern*(.32+.017*moss),pattern*(.31-.109*moss),1.)
    return mesh(scene,name,vertices,faces,paint,parent,lambda p:(p.x*.65,p.z*.65+p.y*.2))


def enlarge_tala(scene, trunk):
    """Agrandar hacia atrás conserva la superficie de contacto original del filo."""
    rng = random.Random(7543)
    matrix = trunk.matrix_world.copy()
    inverse = matrix.inverted()
    center_x = -.985
    for vertex in trunk.data.vertices:
        p = matrix@vertex.co
        back = max(0.,min(1.,(-p.y-2.26)/.65))
        p.x = center_x+(p.x-center_x)*(1.+1.7*back)
        p.y -= 1.37*back*back
        high = max(0.,min(1.,(p.z-2.35)/1.35))
        p.z += 5.15*high*high*(3.-2.*high)
        p.x += .29*high*high
        p.y -= .31*high
        vertex.co = inverse@p
    trunk.data.update()
    paint = trunk.data.color_attributes.new(name="Color",type="FLOAT_COLOR",domain="POINT")
    for v in trunk.data.vertices:
        p=matrix@v.co
        moss=max(0.,1.-p.z/2.85)
        paint.data[v.index].color=(.30+rng.random()*.07,.233+.077*moss+rng.random()*.05,.16+.016*moss,1.)

    def local(path):
        return [inverse@Vector(p) for p in path]

    components = []
    for i in range(7):
        a = TAU*i/7 + .22
        dx,dy = math.cos(a),math.sin(a)
        pts = [(center_x+dx*r,-3.23+dy*r,h) for r,h in ((.42,.71),(.89,.37),(1.40,.13),(2.05,.018))]
        components.append(wood(scene,f"Tala_Raiz_{i+1}",local(pts),(.32,.235,.135,.023),rng,trunk,10))
    crown = []
    branches = [
        [(center_x,-3.31,3.91),(-1.76,-3.5,4.70),(-2.79,-3.2,5.12),(-3.48,-2.91,5.3)],
        [(-.83,-3.28,4.78),(.06,-2.82,5.70),(.70,-1.96,6.18),(1.43,-1.58,6.56)],
        [(-.83,-3.51,5.13),(-.92,-4.49,5.88),(-1.30,-5.73,6.15),(-1.69,-6.36,6.85)],
        [(-.8,-3.43,6.10),(-1.93,-3.54,6.58),(-2.91,-3.95,7.32),(-3.5,-4.18,7.64)],
        [(-.62,-3.52,6.57),(.38,-3.91,7.37),(1.63,-3.89,7.83),(2.21,-3.90,8.12)],
        [(-.62,-3.62,7.66),(-.43,-3.83,8.48),(.08,-4.19,9.05),(.30,-4.60,9.55)]
    ]
    for i, branch in enumerate(branches):
        components.append(wood(scene,f"Tala_Rama_{i+1}",local(branch),(.29,.206,.107,.026),rng,trunk))
        for j in (1,2):
            out = Vector(branch[j])
            tip = out+Vector((rng.uniform(-.77,.75),rng.uniform(-.83,.81),rng.uniform(.49,.96)))
            mid = out.lerp(tip,.51)+Vector((.11,.13,.075))
            components.append(wood(scene,f"Tala_Ramilla_{i+1}_{j}",local((out,mid,tip)),(.088,.059,.009),rng,trunk,8))
            crown.append((inverse@tip,(.37,.35,.30),48))
        crown.append((inverse@Vector(branch[-1]),(.72,.46,.35),95))
    components.append(leaves(scene,"Tala_Hojas",crown,rng,trunk))
    return components


def build_refuge(output):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = "Refugio entre las peñas"
    root = bpy.data.objects.new("Refugio",None)
    scene.collection.objects.link(root)
    blocks = [
        ((-1.09,-.08,.68),(.68,.88,.86)),
        ((1.05,.01,.72),(.61,.81,.93)),
        ((-.09,.24,1.72),(1.18,.62,.41)),
        ((-.13,1.06,.78),(.88,.43,.84)),
        ((-1.49,.42,.31),(.43,.54,.52)),
        ((1.59,.47,.25),(.45,.43,.38)),
        ((.29,.64,1.99),(.74,.53,.31)),
        ((-.61,-.78,.17),(.26,.30,.33)),
        ((.81,-.75,.13),(.32,.26,.25)),
    ]
    objects = [rock(scene,f"Refugio_Roca_{i+1:02}",center,size,602+i*13,root)
               for i,(center,size) in enumerate(blocks)]
    rng = random.Random(3198)
    tx,ty = -2.39,.63
    trunk = [(tx,ty,-.10),(tx+.07,ty+.03,.45),(tx-.13,ty+.16,1.4),
             (tx-.25,ty+.28,2.64),(tx-.62,ty+.40,4.0),(tx-.53,ty+.48,5.9)]
    objects.append(wood(scene,"Refugio_Arbol",trunk,(.69,.48,.34,.285,.212,.077),rng,root,16))
    for i,(dx,dy) in enumerate(((-.75,.2),(.74,-.58),(.5,.55),(-.37,-.78))):
        pts=[(tx,ty,.51),(tx+dx*.54,ty+dy*.56,.29),(tx+dx,ty+dy,.068),(tx+dx*1.5,ty+dy*1.48,-.04)]
        objects.append(wood(scene,f"Refugio_Raiz_{i+1}",pts,(.25,.225,.1,.026),rng,root,10))
    clumps=[]
    for i, tip in enumerate(((-4.68,.35,4.23),(-1.27,.78,4.9),(-4.02,1.82,5.75),(-2.66,1.13,6.34))):
        begin=Vector(trunk[3 if i<2 else 4])
        tip=Vector(tip)
        path=[begin,begin.lerp(tip,.36)+Vector((.17,-.08,.38)),begin.lerp(tip,.73)+Vector((.15,.08,.11)),tip]
        objects.append(wood(scene,f"Refugio_Rama_{i+1}",path,(.20,.15,.087,.018),rng,root))
        clumps.extend(((tip,(.51,.43,.27),125),(path[2],(.35,.32,.21),63)))
    objects.append(leaves(scene,"Refugio_Hojas",clumps,rng,root))
    for obj in [root,*objects]:
        obj.select_set(True)
    bpy.context.view_layer.objects.active=root
    bpy.ops.wm.save_as_mainfile(filepath=str(output/"Refugio-del-bosque.blend"),compress=True)
    bpy.ops.export_scene.fbx(filepath=str(output.parents[1]/"Assets"/"Resources"/"Lenador"/"Refugio.fbx"),
                             use_selection=True,object_types={"MESH","EMPTY"},axis_forward="-Z",axis_up="Y",
                             apply_unit_scale=True,bake_anim=False,add_leaf_bones=False)


if __name__=="__main__":
    build_refuge(Path(__file__).resolve().parent)
