"""Limpieza, simetría y acabado del conejo de revisión. Conserva el archivo anterior."""

from math import radians
from pathlib import Path
import shutil
import sys

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

MODEL = "Conejo-del-bosque.blend"
BODY = "Conejo · cuerpo y patas"
HEAD = Vector((0., -.172, .224))
GROUND = .00035
WELD = .001


def smooth(low, high, value):
    t = max(0., min(1., (value - low) / (high - low)))
    return t * t * (3. - 2. * t)


def head_shape(position):
    strength = (1. - smooth(-.160, -.101, position.y)) * smooth(.142, .188, position.z)
    shape = position - HEAD
    delta = Vector((shape.x * .074, shape.y * .024, shape.z * .055 + .002))
    return position + delta * strength


def clean(obj, distance=WELD, sharp_degrees=66.):
    topology = bmesh.new()
    topology.from_mesh(obj.data)
    start = len(topology.verts)
    if distance:
        bmesh.ops.remove_doubles(topology, verts=list(topology.verts), dist=distance)
    bmesh.ops.recalc_face_normals(topology, faces=list(topology.faces))
    topology.normal_update()
    for face in topology.faces:
        face.smooth = True
    angle = radians(sharp_degrees)
    for edge in topology.edges:
        edge.smooth = edge.is_manifold and edge.calc_face_angle(0.) <= angle
    topology.to_mesh(obj.data)
    obj.data.update()
    count = len(topology.verts)
    topology.free()
    print("CONEJO LIMPIEZA", obj.name, start-count, "vértices unidos", flush=True)


def round_surface(obj, render_level=1):
    rounding = obj.modifiers.new("Redondeado · Catmull–Clark", "SUBSURF")
    rounding.subdivision_type = "CATMULL_CLARK"
    rounding.levels = 1
    rounding.render_levels = render_level
    rounding.show_only_control_edges = True
    return rounding


def change_feet(body):
    for vertex in body.data.vertices:
        position = vertex.co
        side = 1. if position.x >= 0. else -1.
        under_ankle = 1. - smooth(.028, .082, position.z)
        outer = smooth(.019, .041, abs(position.x))
        position.y += .0075 * side * under_ankle * outer


def side_and_foot(position):
    if abs(position.x) < .026:
        return None
    if position.y < -.091:
        return ("L" if position.x>0 else "R", "delantera")
    if position.y > -.065:
        return ("L" if position.x>0 else "R", "trasera")
    return None


def support(body):
    bpy.context.view_layer.update()
    evaluated = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
    data = evaluated.to_mesh()
    feet = {}
    for vertex in data.vertices:
        if vertex.co.z > .032:
            continue
        zone = side_and_foot(vertex.co)
        if zone:
            feet.setdefault(zone, []).append(vertex.co.copy())
    evaluated.to_mesh_clear()
    assert len(feet) == 4 and min(len(points) for points in feet.values()) > 40
    return {zone: min(point.z for point in points) for zone, points in feet.items()}


def level_feet(body):
    for _ in range(2):
        feet = support(body)
        for vertex in body.data.vertices:
            zone = side_and_foot(vertex.co)
            if zone:
                strength = 1. - smooth(.012, .065, vertex.co.z)
                vertex.co.z += (GROUND-feet[zone]) * strength
        body.data.update()
    final = support(body)
    assert all(-.0008 <= y <= .00135 for y in final.values()), final
    print("CONEJO PISADA", {str(k): round(v,5) for k,v in final.items()}, flush=True)


def matched_ears(scene, collection):
    source = scene.objects["Oreja atenta · R"]
    older = scene.objects["Oreja mellada · L"]
    bpy.data.objects.remove(older, do_unlink=True)
    base = Vector((-.034,-.146,.254))
    shift = head_shape(base) - base
    for vertex in source.data.vertices:
        # Endereza el eje manteniendo el ancho y el cuenco de la oreja original.
        t = smooth(.254,.421,vertex.co.z)
        vertex.co.x += .014 * t
        vertex.co.y -= .013 * t
        vertex.co += shift
    source.name = "Oreja · R"
    clean(source, sharp_degrees=72.)
    left = source.copy()
    left.data = source.data.copy()
    left.name = "Oreja · L"
    left.data.name = left.name
    collection.objects.link(left)
    for vertex in left.data.vertices:
        vertex.co.x *= -1.
    clean(left, distance=0., sharp_degrees=72.)
    for obj in (source,left):
        round_surface(obj,render_level=2)
    mirrored = [Vector((-v.co.x,v.co.y,v.co.z)) for v in source.data.vertices]
    error = max((p-q.co).length for p,q in zip(mirrored,left.data.vertices))
    assert error < .00001 and len(mirrored) == len(left.data.vertices)
    print("CONEJO OREJAS", len(mirrored),"pares, diferencia", round(error,7),"m",flush=True)


def seat_eyes(body, parts):
    bpy.context.view_layer.update()
    skull = BVHTree.FromObject(body, bpy.context.evaluated_depsgraph_get())
    forward = Vector((0., 1., 0.))
    vertical = Vector((0., 0., 1.))
    seats = {}
    for side in (-1.,1.):
        center, surface_normal, _, _ = skull.ray_cast(Vector((side*.0435,-.337,.237)), forward, .24)
        assert center is not None
        direction = Vector((side*.56,-.78,.12)).normalized()
        normal = direction.lerp(surface_normal,.30).normalized()
        across = normal.cross(vertical).normalized()
        seats[side] = center, normal, across, across.cross(normal).normalized()

    for obj in parts:
        for vertex in obj.data.vertices:
            side = 1. if vertex.co.x >= 0. else -1.
            old_normal = Vector((side*.758,-.626,.171)).normalized()
            old_x = old_normal.cross(vertical).normalized()
            old_y = old_x.cross(old_normal).normalized()
            local = vertex.co - Vector((side*.0514,-.1940,.236))
            center, normal, across, up = seats[side]
            plane = center + across*local.dot(old_x)*1.07 + up*local.dot(old_y)*1.23
            hit, _, _, _ = skull.ray_cast(plane + normal*.054, -normal, .115)
            assert hit is not None, (obj.name, tuple(plane))
            # Adapt both the lens and lids to the curved surface of the head.
            vertex.co = hit + normal*(.00035 + max(-.0007,local.dot(old_normal))*.81)
        obj.data.update()


def topology_report(body):
    topology = bmesh.new()
    topology.from_mesh(body.data)
    unvisited = set(topology.verts)
    components = 0
    while unvisited:
        components += 1
        queue = [unvisited.pop()]
        for vertex in queue:
            for edge in vertex.link_edges:
                other = edge.other_vert(vertex)
                if other in unvisited:
                    unvisited.remove(other)
                    queue.append(other)
    outside = topology.calc_volume(signed=True)
    open_edges = sum(not edge.is_manifold for edge in topology.edges)
    topology.free()
    assert components == 1 and not open_edges and outside > 0., (components,open_edges,outside)
    print("CONEJO CUERPO", len(body.data.vertices), "vértices base, malla cerrada y orientada hacia fuera", flush=True)


def presentation(scene):
    lens = bpy.data.materials["Iris castaño y córnea"].node_tree.nodes.get("Principled BSDF")
    lens.inputs["Roughness"].default_value = .279
    lens.inputs["Specular IOR Level"].default_value = .145
    lens.inputs["Coat Weight"].default_value = .19
    lens.inputs["Coat Roughness"].default_value = .29
    bpy.data.lights["Principal cálida"].size = .64
    fill = scene.objects["Reflejo frío"]
    fill.location.y = .09
    fill.rotation_euler = (Vector((0.,-.05,.23)) - fill.location).to_track_quat("-Z","Y").to_euler()
    fill.data.energy = 7.8


def review(scene, folder):
    camera = scene.camera
    camera_data = camera.data
    camera_data.ortho_scale = .59
    scene.cycles.samples = 10
    scene.render.resolution_x = 790
    scene.render.resolution_y = 675
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 4
    for obj in bpy.data.collections["Estudio de revisión"].objects:
        obj.hide_set(False)
    for name, location in (
        ("Conejo-frente", (.00,-1.23,.300)),
        ("Conejo-perfil", (1.23,-.018,.300)),
    ):
        camera.location = location
        camera.rotation_euler = (Vector((0.,-.024,.217)) - camera.location).to_track_quat("-Z","Y").to_euler()
        scene.render.filepath = str(folder/(name+".png"))
        bpy.ops.render.render(write_still=True)


def main():
    scene = bpy.context.scene
    input_file = Path(bpy.data.filepath)
    file = input_file.with_name(MODEL)
    raw = file.with_name(file.stem + "_backup.blend")
    assert input_file in (file,raw) and scene.name == "Conejo · revisión de modelo"
    if not raw.exists():
        shutil.copy2(file, raw)

    collection = bpy.data.collections["Conejo · modelo editable"]
    body = scene.objects[BODY]
    tail = scene.objects["Cola · pardo arriba y claro abajo"]
    eye_parts = [obj for obj in collection.objects if obj.name.startswith(("Ojo oscuro", "Párpados"))]
    for obj in list(collection.objects):
        if obj in (body,tail) or obj.name in ("Nariz · trufa y tabique", "Línea suave de la boca",
                                                "Bigotes cortos · cinco por lado", "Pelo corto · contorno y cola"):
            if obj != tail:
                for vertex in obj.data.vertices:
                    vertex.co = head_shape(vertex.co)
        obj.data.update()
    change_feet(body)
    for obj in (body,tail):
        clean(obj)
        round_surface(obj)
    matched_ears(scene,collection)
    level_feet(body)
    seat_eyes(body,eye_parts)
    for obj in collection.objects:
        if obj in (body,tail) or obj.name.startswith("Oreja ·"):
            continue
        # Whiskers, lids and the nose carry details finer than one millimetre.
        clean(obj,distance=0.,sharp_degrees=77.)
    presentation(scene)
    topology_report(body)
    for area in bpy.context.window.screen.areas:
        if area.type == "VIEW_3D":
            area.spaces.active.shading.cavity_type = "WORLD"
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(file),compress=True)
    print("CONEJO PULIDO GUARDADO", file, "respaldo", raw, flush=True)
    if "--" in sys.argv:
        review(scene, Path(sys.argv[sys.argv.index("--")+1]))


if __name__ == "__main__":
    main()
