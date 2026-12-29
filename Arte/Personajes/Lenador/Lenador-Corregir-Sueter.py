"""Corrige el albedo oscuro y comprueba la topología de la malla del leñador."""

import sys
from pathlib import Path

import bmesh
import bpy

BODY = "Leñador · malla depurada"
BACK_MASK = "Leñador · Luz sobre la espalda"
CLOTH_MASK = "Leñador · Máscara del suéter"
UNITY_MASK = "Leñador · Ropa para Unity"
MERGE_RADIUS = .001
COINCIDENT_RADIUS = .00002


def smooth(low, high, value):
    t = max(0., min(1., (value - low) / (high - low)))
    return t * t * (3. - 2. * t)


def inspect_and_clean(body):
    mesh = body.data
    assert not mesh.shape_keys, "Revisar las claves de forma antes de soldar."
    work = bmesh.new()
    try:
        work.from_mesh(mesh)
        matrix = body.matrix_world
        work.transform(matrix)
        work.normal_update()
        before = sum(not edge.is_manifold for edge in work.edges)
        candidates = bmesh.ops.find_doubles(work, verts=list(work.verts), dist=MERGE_RADIUS)["targetmap"]
        # Un pliegue o dos capas muy juntas también aparecen a 1 mm.
        weld = {source: target for source, target in candidates.items()
                if (source.co - target.co).length <= COINCIDENT_RADIUS}
        work.transform(matrix.inverted())
        if weld:
            bmesh.ops.weld_verts(work, targetmap=weld)
            if sum(not edge.is_manifold for edge in work.edges) > before:
                work.clear()
                work.from_mesh(mesh)
                weld.clear()
        bmesh.ops.recalc_face_normals(work, faces=list(work.faces))
        assert sum(not edge.is_manifold for edge in work.edges) <= before, "La soldadura abre la superficie."
        assert all(not edge.is_manifold or edge.is_contiguous for edge in work.edges)
        assert work.calc_volume(signed=True) > 0., "La superficie debe mirar hacia fuera."
        work.to_mesh(mesh)
        mesh.update()
    finally:
        work.free()

    if mesh.has_custom_normals:
        layer = bpy.context.view_layer
        previous = layer.objects.active
        layer.objects.active = body
        try:
            bpy.ops.mesh.customdata_custom_splitnormals_clear()
        finally:
            layer.objects.active = previous
    print(f"SUETER MALLA {len(candidates)} pares a 1 mm, {len(weld)} coincidentes soldados; {before} aristas abiertas previas", flush=True)


def cloth_weights(body):
    mesh = body.data
    zones = mesh.color_attributes["Zonas de acabado"].data
    back = mesh.color_attributes.get(BACK_MASK)
    cloth = mesh.color_attributes.new(name=CLOTH_MASK, type="FLOAT_COLOR", domain="POINT")
    packed = mesh.color_attributes.new(name=UNITY_MASK, type="BYTE_COLOR", domain="POINT")
    for vertex in mesh.vertices:
        index = vertex.index
        x, y, z = body.matrix_world @ vertex.co
        side = abs(x)
        chest = (1. - smooth(.39, .62, side)) * (1. - smooth(.03, .45, y))
        height = smooth(1.12, 1.34, z) * (1. - smooth(2.04, 2.24, z))
        sleeve = smooth(1.59, 1.90, z) * (1. - smooth(.63, .84, side))
        sleeve *= smooth(.35, .56, side) * (1. - smooth(2.12, 2.31, z))
        paint = zones[index].color
        existing_cloth = smooth(.56, .92, paint[0]) * smooth(1.04, 1.31, z)
        existing_cloth *= 1. - smooth(2.17, 2.36, z)
        fabric = max(chest * height, sleeve, existing_cloth) * (1. - smooth(.16, .62, paint[1]))
        cloth.data[index].color = (fabric, fabric, fabric, 1.)
        rear = back.data[index].color[0] if back is not None else 0.
        packed.data[index].color = (rear, fabric, 0., 1.)
    mesh.color_attributes.active_color = packed
    mesh.color_attributes.render_color_index = list(mesh.color_attributes).index(packed)


def repair_albedo(body):
    mesh = body.data
    material = mesh.materials[0].copy()
    mesh.materials[0] = material
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    shader = next(node for node in nodes if node.type == "BSDF_PRINCIPLED")
    output = next(node for node in nodes if node.type == "OUTPUT_MATERIAL" and node.is_active_output)
    if not output.inputs["Surface"].is_linked or output.inputs["Surface"].links[0].from_node != shader:
        links.new(shader.outputs["BSDF"], output.inputs["Surface"])
    for link in list(shader.inputs["Alpha"].links):
        links.remove(link)
    shader.inputs["Alpha"].default_value = 1.
    original = shader.inputs["Base Color"].links[0].from_socket

    panel = nodes.new("NodeFrame")
    panel.label = "Suéter · recuperación de zonas oscuras del atlas"
    panel.location = (shader.location.x - 980., shader.location.y - 800.)

    def make(kind, label, x, y):
        node = nodes.new(kind)
        node.parent = panel
        node.label = label
        node.location = (x, y)
        return node

    tone = make("ShaderNodeRGBToBW", "Luminancia del color original", 0, 0)
    links.new(original, tone.inputs[0])
    shadow = make("ShaderNodeMapRange", "Recuperar solo colores casi negros", 200, 0)
    shadow.interpolation_type = "SMOOTHSTEP"
    for socket, value in (("From Min", .008), ("From Max", .066), ("To Min", 1.), ("To Max", 0.)):
        shadow.inputs[socket].default_value = value
    links.new(tone.outputs[0], shadow.inputs["Value"])
    cloth = make("ShaderNodeVertexColor", "Tela del torso y mangas", 200, -270)
    cloth.layer_name = CLOTH_MASK
    amount = make("ShaderNodeMath", "Oscuridad dentro del suéter", 410, 0)
    amount.operation = "MULTIPLY"
    links.new(shadow.outputs["Result"], amount.inputs[0])
    links.new(cloth.outputs["Color"], amount.inputs[1])

    yarn = make("ShaderNodeTexNoise", "Variación de la lana", 0, -500)
    yarn.inputs["Scale"].default_value = 17.
    yarn.inputs["Detail"].default_value = 3.
    wool = make("ShaderNodeValToRGB", "Oliva y marrón de la tela", 230, -500)
    wool.color_ramp.elements[0].color = (.033, .026, .017, 1.)
    wool.color_ramp.elements[1].color = (.108, .086, .052, 1.)
    links.new(yarn.outputs["Fac"], wool.inputs[0])
    mix = make("ShaderNodeMixRGB", "Reponer el color conservando el desgaste", 630, 0)
    links.new(amount.outputs[0], mix.inputs[0])
    links.new(original, mix.inputs[1])
    links.new(wool.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], shader.inputs["Base Color"])


def finish_sweater(body, *, clean=True):
    if clean:
        inspect_and_clean(body)
    cloth_weights(body)
    repair_albedo(body)


if __name__ == "__main__":
    assert "--" in sys.argv, "Indica la ruta de la copia .blend después de --."
    destination, = sys.argv[sys.argv.index("--") + 1:]
    path = Path(destination)
    assert path.suffix == ".blend" and not path.exists(), "Usa una ruta de revisión libre."
    body = bpy.context.scene.objects[BODY]
    original = body.data
    body.data = original.copy()
    finish_sweater(body)
    for screen in bpy.data.screens:
        if screen.name == "Layout":
            for area in screen.areas:
                if area.type == "VIEW_3D":
                    area.spaces.active.shading.show_backface_culling = True
    bpy.ops.wm.save_as_mainfile(filepath=str(path), compress=True, copy=True)
