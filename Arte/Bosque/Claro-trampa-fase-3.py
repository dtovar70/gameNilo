"""Segundo claro editable. La red y el contrapeso se animan en un solo tiempo."""

from pathlib import Path
from math import sin, cos, tau
from random import Random
import runpy
import sys

import bmesh
import bpy
from mathutils import Quaternion, Vector
from mathutils.bvhtree import BVHTree

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
TMP = Path(sys.argv[sys.argv.index("--") + 1])

# Tiempo, hundimiento y cabeceo de la tablilla, subida y pliegue de la red,
# caída y oscilación del contrapeso. El primer fotograma es el impacto.
RELEASE = (
    (1,  0.,    0.,   0.,   1.,   0.,    0.),
    (3, -.030,  9.,   0.,   .99, -.035,  1.3),
    (5, -.037, 11.,   .09,  .97, -.17,   2.8),
    (8, -.029,  8.,   .45,  .82, -.39,   5.2),
    (12,-.029,  8.,  1.08,  .54, -.66,   6.2),
    (17,-.029,  8.,  1.79,  .23, -.86,   4.4),
    (20,-.029,  8.,  1.92,  .17, -.77,  -2.2),
    (24,-.029,  8.,  1.80,  .24, -.81,  -2.9),
    (29,-.029,  8.,  1.84,  .21, -.78,   1.5),
    (34,-.029,  8.,  1.83,  .22, -.78,   0.),
)


def stamp(obj, frame, origin, up, angle=0., axis=(0, 1, 0)):
    obj.rotation_mode = "QUATERNION"
    obj.location = origin + Vector((0., 0., up))
    obj.rotation_quaternion = Quaternion(axis, angle * .0174532925199433)
    obj.keyframe_insert(data_path="location", frame=frame)
    obj.keyframe_insert(data_path="rotation_quaternion", frame=frame)


def shape_footing():
    """Forma un apoyo de suelo justo detrás de la piedra, siguiendo el sendero."""
    obj = bpy.data.objects["Pendiente_Malla"]
    original = obj.data
    columns = 7
    rows = [list(original.vertices[i:i+columns]) for i in range(0,len(original.vertices),columns)]
    edge = [(.04,.057),(.18,.080),(.32,.091),(.47,.097),(.62,.098),(.67,.103),
            (.71,.171),(.77,.322),(.85,.432),(.96,.427)]
    profiles = []
    for x,height in edge:
        i = next(i for i, row in enumerate(rows[1:]) if -row[0].co.x >= x)
        left,right = rows[i:i+2]
        ratio = (x + left[0].co.x) / (left[0].co.x-right[0].co.x)
        crest = left[3].co.z*(1.-ratio)+right[3].co.z*ratio
        profiles.append([(-x, p.y, p.z-crest+height)
                         for p in (a.co.lerp(b.co,ratio) for a,b in zip(left,right))])
    profiles.extend([tuple(v.co) for v in row] for row in rows[3:])
    points=[vertex for row in profiles for vertex in row]
    faces=[]
    for i in range(len(profiles)-1):
        for j in range(columns-1):
            a=i*columns+j
            faces.append((a,a+columns,a+columns+1,a+1))
    ramp=bpy.data.meshes.new("Pendiente con apoyo erosionado")
    ramp.from_pydata(points,[],faces)
    ramp.materials.append(original.materials[0])
    color=ramp.color_attributes.new(name="Pintura",type="FLOAT_COLOR",domain="POINT")
    ramp.color_attributes.active_color=color
    rng=Random(951)
    for i,value in enumerate(color.data):
        palette=(.228,.244,.153) if i%columns in (0,1,5,6) else (.284,.243,.162)
        gain=rng.uniform(.86,1.13)
        value.color_srgb=(*(component*gain for component in palette),1.)
    for poly in ramp.polygons:
        poly.use_smooth=True
    ramp.update()
    obj.data=ramp
    rock = bpy.data.objects["Piedra_Empujable_Malla"].data
    geo = bmesh.new()
    geo.from_mesh(rock)
    bmesh.ops.recalc_face_normals(geo, faces=list(geo.faces))
    geo.to_mesh(rock)
    geo.free()
    paint = rock.color_attributes["Pintura"]
    for vertex in paint.data:
        r,g,b,a = vertex.color_srgb
        vertex.color_srgb = (.81*r,.81*g,.84*b,a)


def rolling_track(collection):
    """La tierra barrida por la piedra conserva hojas a los lados."""
    art = runpy.run_path(str(HERE / "Claro-trampa-fase-2.py"))
    surface, point = art["Surface"], art["point"]
    ramp = bpy.data.objects["Pendiente_Malla"]
    ground = BVHTree.FromPolygons([v.co for v in ramp.data.vertices], [tuple(p.vertices) for p in ramp.data.polygons])
    rng = Random(12063)

    def ground_at(x, z, offset):
        position, _, _, _ = ground.ray_cast(point(x, 1.20, z), Vector((0, 0, -1)))
        if position is None:
            raise ValueError((x,z))
        return position + Vector((0, 0, offset))

    signs = surface()
    rows = []
    for i in range(48):
        x = .81 + 3.08*i/47
        central = .431 + .021*sin(i*.42)+.012*cos(i*.22)
        across = (-.32,-.245,-.168,0.,.167,.27,.34)
        colors = ((.27,.235,.154),(.345,.278,.174),(.245,.19,.122),(.268,.212,.142),
                  (.228,.178,.111),(.349,.284,.179),(.258,.22,.143))
        row = []
        for lateral,color in zip(across, colors):
            row.append(len(signs.vertices))
            signs.vertices.append(ground_at(x,central+lateral+rng.uniform(-.019,.017),.0055))
            signs.colors.append(art["vary"](color,.88,1.11))
        if rows:
            for j in range(len(row)-1):
                signs.face((rows[-1][j],row[j],row[j+1],rows[-1][j+1]))
        rows.append(row)
    mat=ramp.data.materials[0]
    signs.mesh(collection,"Tierra reciente junto a la piedra",mat,True)

    leaves = surface()
    for i in range(145):
        x = rng.uniform(.58,4.12)
        z = rng.choice((rng.uniform(-.24,.10),rng.uniform(.76,.94)))
        angle, length = rng.random()*tau, rng.uniform(.025,.095)
        base = ground_at(x,z,.011)
        long = Vector((cos(angle),sin(angle),0.))*length
        wide = Vector((-sin(angle),cos(angle),0.))*length*.31
        middle = base + long*.48
        leaves.patch((base,middle-wide,base+long+Vector((0,0,.015)),middle+wide),
                     rng.choice(((.33,.217,.112),(.37,.312,.18),(.283,.232,.119),(.42,.312,.169))))
    leaves.mesh(collection,"Hojarasca en los márgenes del surco",mat)


def release():
    net = bpy.data.objects["Trampa_Red"]
    weight = bpy.data.objects["Contrapeso_Animado"]
    plate = bpy.data.objects["Tablilla_Sensor"]
    net_at, weight_at, plate_at = (part.location.copy() for part in (net, weight, plate))

    for frame, dip, lever, up, pleat, drop, swing in RELEASE:
        stamp(plate, frame, plate_at, dip, lever)
        stamp(weight, frame, weight_at, drop, swing, (1, 0, 0))
        stamp(net, frame, net_at, up, -.53 * swing, (1, 0, 0))
        net.scale.z = pleat
        net.keyframe_insert(data_path="scale", frame=frame)

    for part in (net, weight, plate):
        action = part.animation_data.action
        for layer in action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for curve in bag.fcurves:
                        for key in curve.keyframe_points:
                            key.interpolation = "BEZIER"
                            key.handle_left_type = key.handle_right_type = "AUTO_CLAMPED"


def backup(collection, scene):
    hidden = bpy.data.collections.new("Fase_3_backup")
    scene.collection.children.link(hidden)
    copies = {}
    for obj in collection.objects:
        clone = obj.copy()
        clone.name = obj.name + "_fase3_backup"
        if clone.type == "MESH":
            clone.data = obj.data.copy()
            clone.data.name = obj.data.name + "_fase3_backup"
        hidden.objects.link(clone)
        copies[obj] = clone
    for obj, clone in copies.items():
        clone.parent = copies.get(obj.parent)
    hidden.hide_render = hidden.hide_viewport = True


def export(collection, path, animated):
    for obj in collection.objects:
        obj.select_set(True)
    bpy.ops.export_scene.fbx(filepath=str(path), use_selection=True, object_types={"EMPTY", "MESH"},
        axis_forward="-Z", axis_up="Y", apply_scale_options="FBX_SCALE_UNITS",
        use_mesh_modifiers=True, use_triangles=True, colors_type="LINEAR", bake_anim=animated,
        bake_anim_use_nla_strips=False, bake_anim_use_all_actions=False,
        bake_anim_force_startend_keying=True, bake_anim_simplify_factor=0.)


def main():
    bpy.ops.wm.open_mainfile(filepath=str(HERE / "Claro-trampa-fase-1.blend"))
    scene = bpy.context.scene
    collection = bpy.data.collections["Fase_1_Paso_de_raices"]
    collection.name = "Segundo claro · Aplicar la regla"
    shape_footing()
    rolling_track(collection)
    release()
    scene.render.fps = 24
    scene.frame_start, scene.frame_end = 1, RELEASE[-1][0]
    for name, frame in (("La piedra alcanza la tablilla",1), ("El peso cae",5), ("Paso libre",17), ("La cuerda se asienta",34)):
        scene.timeline_markers.new(name, frame=frame)
    scene.frame_set(1)
    backup(collection, scene)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(HERE / "Claro-trampa-fase-3.blend"), compress=True)

    bpy.ops.object.select_all(action="DESELECT")
    models = [obj for obj in collection.objects if obj.type == "MESH"]
    for obj in models:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = models[0]
    bpy.ops.object.convert(target="MESH")
    assert all(not obj.modifiers for obj in models)
    export(collection, REPO / "Assets" / "Resources" / "Claro" / "PasoDeRaices.fbx", False)
    export(collection, TMP / "RedAnimada.fbx", True)
    print("FASE 3: segundo claro exportado; 34 fotogramas a 24 fps; geometría aplicada.", flush=True)


if __name__ == "__main__":
    main()
