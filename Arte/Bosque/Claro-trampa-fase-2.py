"""Primer claro del bosque: una piedra ya bajó y dejó la red recogida."""

from math import cos, pi, sin, tau
from pathlib import Path
from random import Random

import bmesh
import bpy
from mathutils import Quaternion, Vector
from mathutils.bvhtree import BVHTree

FOLDER = Path(__file__).resolve().parent
RNG = Random(86631)
PARTS = {
    "Pendiente": "Loma_del_rastro",
    "Trampa_Red": "Red_recogida",
    "Anclajes": "Dintel_y_anclajes",
    "Contrapeso_Animado": "Contrapeso_abajo",
    "Tablilla_Sensor": "Tablilla_hundida",
    "Piedra_Empujable": "Piedra_detenida",
}


def point(x, y, z):
    return Vector((-x, -z, y))


def vary(color, low=.83, high=1.16):
    gain = RNG.uniform(low, high)
    return (*[min(.91, c * gain) for c in color], 1.)


class Surface:
    def __init__(self):
        self.vertices = []
        self.faces = []
        self.colors = []

    def patch(self, vertices, color):
        indices = tuple(range(len(self.vertices), len(self.vertices) + len(vertices)))
        self.face(indices)
        self.vertices.extend(vertices)
        self.colors.extend(vary(color) for _ in vertices)

    def face(self, indices):
        self.faces.append(tuple(indices))

    def limb(self, knots, bark, bark_moss):
        rings = []
        around = 14
        for i, (center, radius) in enumerate(knots):
            axis = (knots[min(i + 1, len(knots) - 1)][0] - knots[max(i - 1, 0)][0]).normalized()
            cross = axis.cross(Vector((0, 1, 0))).normalized()
            other = axis.cross(cross)
            row = []
            for spoke in range(around):
                a = spoke * tau / around
                grain = 1. + .14 * cos(5*a + i*.67) + .13 * sin(3*a - i*.34)
                row.append(len(self.vertices))
                self.vertices.append(center + radius * grain * (cross*cos(a) + other*sin(a)))
                self.colors.append(vary(bark_moss if cos(a + i*.35) < -.54 and i < 4 else bark))
            if rings:
                for j in range(around):
                    k = (j+1) % around
                    self.face((rings[-1][j], rings[-1][k], row[k], row[j]))
            rings.append(row)
        self.face(reversed(rings[0]))
        self.face(rings[-1])

    def mesh(self, collection, name, material, smooth=False):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.vertices, [], self.faces)
        mesh.update()
        colors = mesh.color_attributes.new(name="Pintura", type="FLOAT_COLOR", domain="POINT")
        mesh.color_attributes.active_color = colors
        for item, tint in zip(colors.data, self.colors):
            item.color_srgb = tint
        for face in mesh.polygons:
            face.use_smooth = smooth
        mesh.materials.append(material)
        obj = bpy.data.objects.new(name, mesh)
        collection.objects.link(obj)
        return obj


def recover_parts(collection):
    names = list(PARTS) + [key + "_Malla" for key in PARTS]
    with bpy.data.libraries.load(str(FOLDER / "Claro-trampa-fase-1.blend"), link=False) as (available, copied):
        assert set(names).issubset(available.objects)
        copied.objects = list(names)
    parts = dict(zip(names, copied.objects))
    for name, rename in PARTS.items():
        obj, mesh = parts[name], parts[name + "_Malla"]
        collection.objects.link(obj)
        collection.objects.link(mesh)
        mesh.parent = obj
        obj.name = rename
        mesh.name = rename + "_Malla"
    net = parts["Trampa_Red"]
    net.location = point(4.34, 1.99, .055)
    net.scale.z = .235
    net.rotation_euler.y = -.047
    parts["Contrapeso_Animado"].location = point(4.50, 1.09, 1.10)
    plate = parts["Tablilla_Sensor"]
    plate.location = point(3.99, .042, .42)
    plate.rotation_euler.y = .15
    stone = parts["Piedra_Empujable"]
    stone.location = point(3.98, .365, .423)
    stone.rotation_mode = "QUATERNION"
    stone.rotation_quaternion = Quaternion((0.12, 1., .08), 2.25)
    stone.scale = (1.07, .94, 1.04)
    mesh = parts["Piedra_Empujable_Malla"].data
    geometry = bmesh.new()
    geometry.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(geometry, faces=list(geometry.faces))
    geometry.to_mesh(mesh)
    geometry.free()
    bpy.context.view_layer.update()
    return parts["Pendiente_Malla"]


def border(collection, material):
    bark = (.29, .207, .15)
    moss = (.20, .26, .135)
    wood = Surface()
    profiles = [
        ((5.22, -.21, 1.81, .53), (5.18, .49, 1.78, .59), (5.43, 1.50, 1.93, .50),
         (5.19, 2.62, 2.10, .44), (5.33, 3.77, 2.27, .38), (5.06, 5.15, 2.39, .28), (4.75, 7.14, 2.48, .16)),
        ((5.36, .52, 1.77, .43), (4.83, .28, 1.67, .35), (4.13, .16, 1.74, .27),
         (3.35, .09, 1.94, .20), (2.78, .014, 2.20, .071), (2.23, -.043, 2.43, .012)),
        ((5.24, 1.94, 2.0, .30), (4.91, 2.49, 1.61, .24), (4.51, 2.70, 1.12, .181),
         (4.15, 2.62, .68, .11), (3.74, 2.46, .44, .05), (3.42, 2.33, .38, .012)),
        ((4.98, -.08, -1.76, .39), (4.64, .15, -1.16, .34), (4.37, .30, -.94, .27),
         (4.0, .23, -1.22, .18), (3.48, .074, -1.54, .086), (3.03, -.035, -1.69, .011)),
        ((4.64, .26, -1.18, .23), (4.47, .52, -1.11, .18), (4.39, .95, -1.14, .138),
         (4.31, 1.58, -1.22, .105), (4.33, 2.19, -1.28, .051), (4.40, 2.51, -1.33, .022)),
    ]
    for line in profiles:
        wood.limb([(point(x,y,z), radius) for x,y,z,radius in line], bark, moss)
    wood.mesh(collection, "Raíces y tronco del primer claro", material, True)
    leaves = Surface()
    for _ in range(124):
        x = RNG.uniform(.32, 5.64)
        z = RNG.choice((RNG.uniform(-1.53, -.87), RNG.uniform(1.46, 2.38)))
        base = point(x, RNG.uniform(-.018,.033), z)
        length = RNG.uniform(.07,.30)
        width = RNG.uniform(.018,.05)
        angle = RNG.random()*tau
        across = Vector((cos(angle),sin(angle),0.))
        bend = Vector((-sin(angle),cos(angle),.0))
        ridge = base + bend*length*.40 + Vector((0,0,length*.59))
        tip = base + bend*length*.85 + Vector((0,0,length*.78))
        leaves.patch((base,ridge + across*width,tip,ridge - across*width), (.235,.28,.14))
    leaves.mesh(collection, "Hierba de los bordes", material)


def trail(collection, material, ramp):
    transform = ramp.matrix_world
    mesh = ramp.data
    ground = BVHTree.FromPolygons([transform @ vertex.co for vertex in mesh.vertices],
                                   [tuple(face.vertices) for face in mesh.polygons])

    def on_slope(x, z, extra):
        location, _, _, _ = ground.ray_cast(point(x, 1.75, z), Vector((0, 0, -1)))
        assert location is not None, (x, z)
        return location + Vector((0, 0, extra))

    furrow = Surface()
    edges = []
    for i in range(38):
        fraction = i / 37
        x = .54 + 3.38*fraction
        z = .46 - .081*sin(fraction*pi) + .019*sin(i*.61)
        half_width = .182 + .030*sin(i*.79) + RNG.uniform(-.022,.023)
        across = (-1.36, -1.05, -.82, -.38, .04, .43, .81, 1.08, 1.36)
        tints = ((.30,.268,.18),(.48,.380,.253),(.23,.175,.114),(.254,.204,.144),(.305,.232,.158),
                 (.273,.21,.134),(.221,.176,.113),(.455,.361,.239),(.298,.260,.174))
        row = []
        for n, (q, tint) in enumerate(zip(across,tints)):
            position = on_slope(x, z+q*half_width,.003+.004*sin(n*pi/8)**2)
            row.append(len(furrow.vertices))
            furrow.vertices.append(position)
            furrow.colors.append(vary(tint,.88,1.15))
        if edges:
            for k in range(len(row)-1):
                furrow.face((edges[-1][k], row[k], row[k+1], edges[-1][k+1]))
        edges.append(row)
    furrow.mesh(collection,"Surco de tierra removida",material,True)

    detritus = Surface()
    for i in range(133):
        x = RNG.uniform(.51,4.14)
        z = .43 + RNG.choice((-1.,1.))*RNG.uniform(.222,.49)
        base = on_slope(x,z,.013)
        length = RNG.uniform(.027,.106)
        angle = RNG.uniform(-.65,.65) if i%4 else RNG.random()*tau
        long = Vector((cos(angle),sin(angle),0.))*length
        wide = Vector((-sin(angle),cos(angle),0.))*length*RNG.uniform(.18,.36)
        tip = base+long+Vector((0,0,RNG.uniform(.006,.025)))
        middle = base+long*.51
        brown = RNG.choice(((.44,.288,.147),(.345,.231,.135),(.47,.377,.21),(.27,.267,.15)))
        detritus.patch((base,middle-wide,tip,middle+wide),brown)
    for _ in range(12):
        x,z = RNG.uniform(3.75,4.14), RNG.uniform(.023,.84)
        base = on_slope(x,z,.025)
        detritus.patch((base,base+Vector((.075,-.017,.008)),base+Vector((.128,.013,.021)),
                        base+Vector((.036,.032,.016))), (.365,.234,.126))
    detritus.mesh(collection,"Hojas apartadas y astillas en la llegada",material)


def preview(scene):
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                view = area.spaces.active
                view.shading.color_type = "VERTEX"
                view.overlay.show_overlays = False
                view.region_3d.view_location = point(2.84,.96,.50)
                view.region_3d.view_rotation = point(-.20,.36,-1.).to_track_quat("Z","Y")
                view.region_3d.view_distance = 8.6
    scene.world = bpy.data.worlds.new("Penumbra del primer claro")
    scene.world.color = (.075,.10,.135)


def save_and_export(scene, collection):
    backup = bpy.data.collections.new("Primer_claro_backup")
    scene.collection.children.link(backup)
    copies = {}
    for obj in collection.objects:
        clone = obj.copy()
        clone.name = obj.name + "_backup"
        if clone.type == "MESH":
            clone.data = obj.data.copy()
            clone.data.name = obj.data.name + "_backup"
        backup.objects.link(clone)
        copies[obj] = clone
    for obj, clone in copies.items():
        clone.parent = copies.get(obj.parent)
    backup.hide_viewport = backup.hide_render = True
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(FOLDER / "Claro-trampa-fase-2.blend"), compress=True)
    bpy.ops.object.select_all(action="DESELECT")
    meshes = [obj for obj in collection.objects if obj.type == "MESH"]
    for obj in meshes:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.convert(target="MESH")
    for obj in collection.objects:
        obj.select_set(True)
    assert all(not obj.modifiers for obj in collection.objects if obj.type == "MESH")
    output = FOLDER.parents[1] / "Assets" / "Resources" / "Claro" / "RastroDeLaTrampa.fbx"
    bpy.ops.export_scene.fbx(filepath=str(output),use_selection=True,object_types={"EMPTY","MESH"},
                             axis_forward="-Z",axis_up="Y",apply_scale_options="FBX_SCALE_UNITS",
                             use_mesh_modifiers=True,use_triangles=True,colors_type="LINEAR",bake_anim=False)
    print("PRIMER CLARO GUARDADO", len(meshes), "mallas", len(copies), "respaldos", output, flush=True)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    collection = bpy.data.collections.new("Primer claro · Rastro de la trampa")
    scene.collection.children.link(collection)
    ramp = recover_parts(collection)
    material = ramp.data.materials[0]
    border(collection,material)
    trail(collection,material,ramp)
    preview(scene)
    save_and_export(scene,collection)


if __name__ == "__main__":
    main()
