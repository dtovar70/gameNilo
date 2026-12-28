"""Cierra la perforación junto a la costura de la espalda en la revisión Brazo Libre."""
from collections import Counter
from pathlib import Path

import bmesh
import bpy

SOURCE = "Lenador-Trellis-Brazo-Libre.blend"
OUTPUT = "Lenador-Trellis-Brazo-Libre-Espalda.blend"
BODY = "Leñador · malla depurada"
BACKUP_COLLECTION = "Reserva oculta · reparación de la espalda"
BACKUP = "Leñador · espalda_backup"

# Bordes del orificio en la cara exterior de la chaqueta y en su revés.
RIMS = ((248, 5811, 5810, 251, 249), (149, 148, 146, 147, 234, 163, 5884))
WALL_FACES = (4225, 4226, 4227, 4228, 4148, 4149, 4114, 11603, 4081, 11575, 11628, 11632)
UV_REFERENCE = (4194, 4117)


def edge_keys(rim):
    return {tuple(sorted((a, b))) for a, b in zip(rim, rim[1:] + rim[:1])}


def sample_uv(face, vertices, layer):
    # El atlas tiene varias islas en el borde del orificio. Proyectar cada
    # tapa dentro de un triángulo de tela contiguo evita cruzar esas islas.
    corners = [loop.vert.co for loop in face.loops]
    uvs = [loop[layer].uv.copy() for loop in face.loops]
    origin, first, second = corners
    u = first - origin
    v = second - origin
    determinant = u.x * v.z - u.z * v.x
    weights = {}
    for vertex in vertices:
        p = vertex.co - origin
        a = (p.x * v.z - p.z * v.x) / determinant
        b = (u.x * p.z - u.z * p.x) / determinant
        weights[vertex.index] = (1 - a - b, a, b)

    center = 1 / 3
    minimum = min(min(weight) for weight in weights.values())
    contraction = min(1., (center - .10) / (center - minimum))
    return {
        index: sum((uv * (center + (weight - center) * contraction)
                    for uv, weight in zip(uvs, barycentric)), uvs[0] * 0)
        for index, barycentric in weights.items()
    }


def repair(mesh):
    work = bmesh.new()
    try:
        work.from_mesh(mesh)
        work.verts.ensure_lookup_table()
        work.faces.ensure_lookup_table()
        uv = work.loops.layers.uv.active
        walls = [work.faces[index] for index in WALL_FACES]
        edges = {tuple(sorted(vertex.index for vertex in edge.verts)): edge
                 for face in walls for edge in face.edges}
        uses = Counter(tuple(sorted(vertex.index for vertex in edge.verts))
                       for face in walls for edge in face.edges)
        perimeter = {edge for edge, count in uses.items() if count == 1}
        rims = [edge_keys(rim) for rim in RIMS]
        assert perimeter == rims[0] | rims[1], "La perforación no coincide con la inspección."
        assert all(face.material_index == 0 for face in walls)
        assert all(edge.is_manifold for edge in edges.values())
        uv_positions = [
            sample_uv(work.faces[reference], [work.verts[index] for index in rim], uv)
            for reference, rim in zip(UV_REFERENCE, RIMS)
        ]

        # Equivalente a Shift+N para toda la malla del cuerpo.
        bmesh.ops.recalc_face_normals(work, faces=list(work.faces))
        bmesh.ops.delete(work, geom=walls, context="FACES_ONLY")
        for edge in edges.values():
            if edge.is_wire:
                work.edges.remove(edge)

        caps = []
        for rim_edges, coordinates in zip(rims, uv_positions):
            boundary = [edges[key] for key in sorted(rim_edges)]
            assert all(edge.is_boundary for edge in boundary)
            result = bmesh.ops.holes_fill(work, edges=boundary, sides=0)
            assert len(result["faces"]) == 1
            cap = result["faces"][0]
            cap.material_index = 0
            cap.smooth = True
            for loop in cap.loops:
                loop[uv].uv = coordinates[loop.vert.index]
            caps.append(cap)

        new_faces = bmesh.ops.triangulate(work, faces=caps, ngon_method="EAR_CLIP")["faces"]
        bmesh.ops.recalc_face_normals(work, faces=list(work.faces))
        assert all(edge.is_manifold and edge.is_contiguous for edge in work.edges)
        assert work.calc_volume(signed=True) > 0
        assert len(work.verts) == len(mesh.vertices)
        assert len(new_faces) == 8
        work.to_mesh(mesh)
        mesh.update()
        return len(new_faces)
    finally:
        work.free()


path = Path(bpy.data.filepath)
assert path.name == SOURCE and not bpy.data.is_dirty
destination = path.with_name(OUTPUT)
assert not destination.exists()
scene = bpy.context.scene
body = scene.objects[BODY]
original = body.data
assert body.mode == "OBJECT" and len(original.vertices) == 8751
assert not original.has_custom_normals, "Revisar las normales personalizadas de esta variante."
assert bpy.data.objects.get(BACKUP) is None

# El respaldo es independiente y queda oculto en el viewport y en el render.
reserve = bpy.data.collections.new(BACKUP_COLLECTION)
scene.collection.children.link(reserve)
backup = body.copy()
backup.name = BACKUP
backup.data = original.copy()
backup.data.name = BACKUP
reserve.objects.link(backup)
reserve.hide_viewport = True
reserve.hide_render = True

repaired = original.copy()
triangles = repair(repaired)
assert all(a.co == b.co for a, b in zip(original.vertices, repaired.vertices))
assert repaired.materials[0] == original.materials[0]
body.data = repaired

# Abrir la revisión enfocada en la espalda con la cámara que ya usa el modelo.
review = scene.objects["Trellis · Espalda"]
bpy.context.view_layer.update()
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type == "VIEW_3D":
            region = area.spaces.active.region_3d
            region.view_rotation = review.matrix_world.to_quaternion()
            region.view_location = (0, .29, 1.64)
            region.view_distance = 2.35
            region.view_perspective = "ORTHO"

bpy.ops.wm.save_as_mainfile(filepath=str(destination), compress=True)
result = dict(file=bpy.data.filepath, object=body.name, backup=backup.name,
              tunnel_faces_removed=len(WALL_FACES), replacement_triangles=triangles,
              vertices=len(body.data.vertices), outward_normals=True)
