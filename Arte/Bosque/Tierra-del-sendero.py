"""Material del sendero para la escena de Blender que se esté revisando."""

import bpy


NOMBRE = "Tierra y musgo · Sendero"
SUELOS = {
    "Tierra del tramo oeste",
    "Relieve · Tierra y musgo",
    "Relieve · Riberas y barranco",
    "Relieve readaptado",
    "Suelo · Antes de las grietas",
    "Suelo · Camino del oeste",
    "Musgo · 1 · Partida",
    "Musgo · 1 · Llegada",
    "Musgo · 2 · Partida",
    "Musgo · 2 · Llegada",
    "Musgo · Rellano del bosque",
    "Transición visual · Tierra de la bajada",
    "Suelo · Subida de la red 1",
    "Suelo · Subida de la red 2",
}
TIERRA_OSCURA = (.049, .036, .022, 1.)
TIERRA_HUMEDA = (.095, .076, .043, 1.)
MUSGO = (.088, .093, .048, 1.)


def material_maestro():
    material = bpy.data.materials.get(NOMBRE) or bpy.data.materials.new(NOMBRE)
    material.diffuse_color = TIERRA_HUMEDA
    material.use_nodes = True
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    nodes.clear()

    position = nodes.new("ShaderNodeNewGeometry")
    planar = nodes.new("ShaderNodeVectorMath")
    planar.operation = "MULTIPLY"
    planar.inputs[1].default_value = (1., 1., 0.)
    noise = nodes.new("ShaderNodeTexNoise")
    noise.label = "Manchas de tierra y musgo en coordenadas del mundo"
    noise.inputs["Scale"].default_value = .59
    noise.inputs["Detail"].default_value = 2.
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.interpolation = "EASE"
    for element, at, color in (
        (ramp.color_ramp.elements[0], .25, TIERRA_OSCURA),
        (ramp.color_ramp.elements[1], .77, MUSGO),
        (ramp.color_ramp.elements.new(.52), .52, TIERRA_HUMEDA),
    ):
        element.position, element.color = at, color

    shader = nodes.new("ShaderNodeBsdfPrincipled")
    shader.inputs["Roughness"].default_value = .92
    output = nodes.new("ShaderNodeOutputMaterial")
    for node, location in zip((position, planar, noise, ramp, shader, output),
                              ((0, 0), (210, 0), (430, 0), (680, 0), (960, 0), (1250, 0))):
        node.location = location
    links.new(position.outputs["Position"], planar.inputs[0])
    links.new(planar.outputs["Vector"], noise.inputs["Vector"])
    links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], shader.inputs["Base Color"])
    links.new(shader.outputs["BSDF"], output.inputs["Surface"])
    return material


def aplicar(escena):
    suelos = [obj for obj in escena.objects
              if obj.type == "MESH" and obj.name in SUELOS]
    if not suelos:
        return []

    material = material_maestro()
    for obj in suelos:
        if not obj.material_slots:
            obj.data = obj.data.copy()
            obj.data.materials.append(material)
        for slot in obj.material_slots:
            slot.link = "OBJECT"
            slot.material = material

    return sorted(obj.name for obj in suelos)


if __name__ == "__main__":
    for name in aplicar(bpy.context.scene):
        print(name)
