"""Acabado de lona gastada para la espalda y máscara de luz ambiental para Unity."""

MASK = "Leñador · Luz sobre la espalda"


def smooth(low, high, value):
    t = max(0., min(1., (value - low) / (high - low)))
    return t * t * (3. - 2. * t)


def apply_back_cloth(body):
    mesh = body.data
    paint = mesh.color_attributes["Zonas de acabado"].data
    mask = mesh.color_attributes.new(name=MASK, type="BYTE_COLOR", domain="POINT")
    rear_vertices = 0
    for vertex, color in zip(mesh.vertices, mask.data):
        x, y, z = body.matrix_world @ vertex.co
        inside_coat = smooth(.61, .90, paint[vertex.index].color[0])
        back = smooth(.27, .49, y) * (1. - smooth(.33, .52, abs(x)))
        hems = smooth(1.045, 1.20, z) * (1. - smooth(2.075, 2.257, z))
        strength = inside_coat * back * hems
        rear_vertices += strength > .5
        color.color = (strength, strength, strength, 1.)
    assert rear_vertices > 500, "La máscara debe cubrir el panel de lona de la espalda."

    material = body.data.materials[0].copy()
    material.name = "Leñador · Lona húmeda y espalda gastada"
    mesh.materials[0] = material
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    shader = next(node for node in nodes if node.type == "BSDF_PRINCIPLED")
    original = shader.inputs["Base Color"].links[0].from_socket
    original_normal = shader.inputs["Normal"].links[0].from_socket if shader.inputs["Normal"].is_linked else None
    original_roughness = (shader.inputs["Roughness"].links[0].from_socket
                          if shader.inputs["Roughness"].is_linked else None)
    rest = next(node for node in nodes if node.type == "ATTRIBUTE" and
                node.attribute_name == "Leñador · coordenadas de reposo")

    category = nodes.new("NodeFrame")
    category.label = "Espalda · lona, trama y desgaste"
    category.location = (shader.location.x - 1000., shader.location.y - 850.)

    def node(kind, label, x, y):
        result = nodes.new(kind)
        result.parent = category
        result.label = label
        result.location = (x, y)
        return result

    def ramp(label, signal, stops, x, y):
        tint = node("ShaderNodeValToRGB", label, x, y)
        tint.color_ramp.interpolation = "EASE"
        elements = tint.color_ramp.elements
        elements[0].position, elements[0].color = stops[0]
        elements[1].position, elements[1].color = stops[-1]
        for point, value in stops[1:-1]:
            elements.new(point).color = value
        links.new(signal, tint.inputs[0])
        return tint.outputs[0]

    patch = node("ShaderNodeVertexColor", "Panel trasero de la chaqueta", 470, -580)
    patch.layer_name = MASK
    shapes = node("ShaderNodeTexNoise", "Tintes desvaídos y humedad", 0, 0)
    shapes.inputs["Scale"].default_value = 6.8
    shapes.inputs["Detail"].default_value = 3.1
    shapes.inputs["Roughness"].default_value = .68
    shapes.inputs["Distortion"].default_value = .32
    links.new(rest.outputs["Vector"], shapes.inputs["Vector"])
    canvas = ramp("Marrón gastado y oliva apagado", shapes.outputs["Fac"], (
        (.24, (.045, .027, .016, 1.)),
        (.41, (.088, .058, .033, 1.)),
        (.58, (.160, .111, .061, 1.)),
        (.70, (.185, .150, .093, 1.)),
        (.83, (.116, .130, .072, 1.))), 210, 0)

    crossing = []
    for index, (axis, scale) in enumerate((("X", 14.6), ("Z", 19.2))):
        thread = node("ShaderNodeTexWave", "Hilo horizontal" if index else "Hilo vertical", index * 207, -275)
        thread.bands_direction = axis
        thread.inputs["Scale"].default_value = scale
        thread.inputs["Distortion"].default_value = .72
        thread.inputs["Detail Scale"].default_value = 1.5
        links.new(rest.outputs["Vector"], thread.inputs["Vector"])
        crossing.append(thread.outputs["Fac"])
    weave = node("ShaderNodeMath", "Cruce de la trama", 426, -302)
    weave.operation = "MULTIPLY"
    for index, thread in enumerate(crossing):
        links.new(thread, weave.inputs[index])

    depth = node("ShaderNodeMixRGB", "Conservar pliegues, remiendos y costuras", 485, 0)
    depth.blend_type = "MULTIPLY"
    depth.inputs[0].default_value = .21
    links.new(canvas, depth.inputs[1])
    links.new(original, depth.inputs[2])
    visible_threads = node("ShaderNodeMixRGB", "Variación tenue de los hilos", 688, 0)
    visible_threads.blend_type = "MULTIPLY"
    visible_threads.inputs[0].default_value = .16
    links.new(depth.outputs[0], visible_threads.inputs[1])
    links.new(weave.outputs[0], visible_threads.inputs[2])

    color_layer = node("ShaderNodeMixRGB", "Empalme con la chaqueta original", 880, 0)
    links.new(patch.outputs["Color"], color_layer.inputs[0])
    links.new(original, color_layer.inputs[1])
    links.new(visible_threads.outputs[0], color_layer.inputs[2])
    links.new(color_layer.outputs[0], shader.inputs["Base Color"])

    relief = node("ShaderNodeMath", "Relieve limitado a la espalda", 690, -395)
    relief.operation = "MULTIPLY"
    relief.inputs[1].default_value = .22
    links.new(patch.outputs["Color"], relief.inputs[0])
    bump = node("ShaderNodeBump", "Relieve sutil de la lona", 893, -290)
    bump.inputs["Distance"].default_value = .0055
    links.new(weave.outputs[0], bump.inputs["Height"])
    links.new(relief.outputs[0], bump.inputs["Strength"])
    if original_normal:
        links.new(original_normal, bump.inputs["Normal"])
    links.new(bump.outputs["Normal"], shader.inputs["Normal"])

    rough = node("ShaderNodeMixRGB", "Lona mate, con zonas húmedas", 1098, -430)
    rough.inputs[1].default_value = (shader.inputs["Roughness"].default_value,) * 3 + (1.,)
    rough.inputs[2].default_value = (.83, .83, .83, 1.)
    links.new(patch.outputs["Color"], rough.inputs[0])
    if original_roughness:
        links.new(original_roughness, rough.inputs[1])
    links.new(rough.outputs[0], shader.inputs["Roughness"])
    mesh.color_attributes.active_color = mask
    mesh.color_attributes.render_color_index = list(mesh.color_attributes).index(mask)
    return rear_vertices
