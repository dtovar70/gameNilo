"""Pelaje, postura y prueba de luz del conejo en el archivo del personaje."""

from math import radians
from pathlib import Path
import runpy
import shutil
import sys

import bpy
from mathutils import Quaternion, Vector
from mathutils.noise import noise_vector

HERE = Path(__file__).resolve().parent
ACTOR = "Conejo · modelo editable"
STAGE = "Conejo · prueba con farola"
POSE_PIVOT = Vector((0., .040, .128))
SIT = Quaternion((1., 0., 0.), radians(-4.6))
UP = Vector((0., 0., 1.))


def smooth(a, b, value):
    t = min(1., max(0., (value-a)/(b-a)))
    return t*t*(3.-2.*t)


def blend(a, b, weight):
    return tuple(left + (right-left)*weight for left,right in zip(a,b))


def resting(point):
    weight = smooth(.034,.132,point.z) * (1. - smooth(-.056,.116,point.y))
    delta = SIT @ (point-POSE_PIVOT) + POSE_PIVOT - point
    haunches = smooth(.012,.099,point.y) * smooth(.052,.139,point.z)
    return point + delta*weight - UP*(.0026*haunches)


def coat(point, tail=False):
    x,y,z = point
    dorsal = smooth(.096,.245,z)
    face = (1. - smooth(-.211,-.127,y)) * smooth(.177,.219,z)
    color = blend((.485,.391,.310),(.405,.324,.256),dorsal*.90)
    color = blend(color,(.511,.425,.342),face*.38)

    paws = (1. - smooth(.018,.060,z)) * .55
    bib = (1. - smooth(-.112,-.024,y)) * (1. - smooth(.141,.205,z)) * (1. - smooth(.036,.077,abs(x)))
    belly = (1. - smooth(.045,.123,z)) * (1. - smooth(.059,.111,abs(x))) * smooth(-.094,.010,y)
    color = blend(color,(.608,.518,.418),max(paws,bib*.81,belly*.78))
    muzzle = (1. - smooth(-.238,-.197,y)) * (1. - smooth(.220,.255,z))
    color = blend(color,(.668,.591,.490),muzzle*.87)
    if tail:
        color = blend(color,(.683,.615,.521),(1. - smooth(.145,.192,z))*.87 + .06)

    # A reflected sample gives both sides the same softly mottled warm coat.
    symmetric = Vector((abs(x),y,z))
    grain = noise_vector(symmetric*93., noise_basis="PERLIN_ORIGINAL")[0]
    blur = noise_vector(symmetric*21., noise_basis="PERLIN_ORIGINAL")[1]
    tint = 1. + .050*grain + .067*blur
    return tuple(min(.93,c*tint) for c in color)


def materials(collection):
    for material in {slot.material for obj in collection.objects for slot in obj.material_slots if slot.material}:
        principled = material.node_tree.nodes.get("Principled BSDF")
        specular = principled.inputs["Specular IOR Level"]
        roughness = principled.inputs["Roughness"]
        specular.default_value = .21
        principled.inputs["Emission Color"].default_value = (0.,0.,0.,1.)
        principled.inputs["Emission Strength"].default_value = 0.
        assert not principled.inputs["Emission Strength"].is_linked
        dye = next((node for node in material.node_tree.nodes if node.type=="MIX_RGB"),None)
        if dye:
            dye.inputs[0].default_value = min(dye.inputs[0].default_value,.245)
        if material.name.startswith("Pelaje"):
            roughness.default_value = .76
            principled.inputs["Sheen Weight"].default_value = .20
            principled.inputs["Sheen Roughness"].default_value = .72
        elif material.name.startswith("Interior de orejas"):
            roughness.default_value = .70
            principled.inputs["Subsurface Weight"].default_value = .115
            principled.inputs["Subsurface Radius"].default_value = (1.,.54,.37)
            principled.inputs["Subsurface Scale"].default_value = .0067
        elif material.name.startswith("Iris"):
            roughness.default_value = .28
            specular.default_value = .175
            principled.inputs["Coat Weight"].default_value = .22
            principled.inputs["Coat Roughness"].default_value = .27
        elif material.name.startswith("Trufa"):
            roughness.default_value = .56
            specular.default_value = .17


def refinish(collection):
    for obj in collection.objects:
        colors = obj.data.color_attributes.get("Pelaje")
        for vertex in obj.data.vertices:
            position = vertex.co.copy()
            if obj.name == "Conejo · cuerpo y patas" or obj.name.startswith("Cola"):
                color = coat(position,obj.name.startswith("Cola"))
                colors.data[vertex.index].color_srgb = (*color,1.)
            elif obj.name.startswith("Pelo corto"):
                color = coat(position,position.y > .174)
                colors.data[vertex.index].color_srgb = (*[min(x*1.11,.85) for x in color],1.)
            elif obj.name.startswith("Oreja"):
                current = colors.data[vertex.index].color_srgb
                internal = 1. - smooth(.237,.352,current[1])
                pink = blend((.469,.360,.291),(.551,.391,.342),internal*.58)
                colors.data[vertex.index].color_srgb = (*blend(tuple(current[:3]),pink,.25),1.)
            vertex.co = resting(position)
        obj.data.update()
    collection.objects["Pelo corto · contorno y cola"].visible_shadow = False
    materials(collection)


def verify(collection):
    check = runpy.run_path(str(HERE/"Conejo-Pulir-Geometria.py"))
    body = collection.objects[check["BODY"]]
    check["level_feet"](body)
    check["topology_report"](body)
    left = collection.objects["Oreja · L"].data.vertices
    right = collection.objects["Oreja · R"].data.vertices
    gap = max((a.co-Vector((-b.co.x,b.co.y,b.co.z))).length for a,b in zip(left,right))
    assert len(left) == len(right) and gap < .00001
    print("CONEJO POSTURA SENTADA: simetría de orejas", round(gap,7), "m; pelaje sin emisión",flush=True)


def aim(obj, target):
    obj.rotation_euler = (Vector(target)-obj.location).to_track_quat("-Z","Y").to_euler()


def add_light(collection, name, kind, point, target, watts, color, size):
    data = bpy.data.lights.new(name,kind)
    lamp = bpy.data.objects.new(name,data)
    collection.objects.link(lamp)
    lamp.location = point
    aim(lamp,target)
    data.energy = watts
    data.color = color
    if kind=="AREA":
        data.shape="DISK"
        data.size=size
    else:
        data.shadow_soft_size=size
        data.spot_size=radians(55.)
        data.spot_blend=.68
    return lamp


def make_stage(collection):
    scene = bpy.data.scenes.new(STAGE)
    scene.unit_settings.system = "METRIC"
    scene.collection.children.link(collection)
    test = bpy.data.collections.new("Soporte de revisión · fuera del bosque")
    scene.collection.children.link(test)

    scene.world = bpy.data.worlds.new("Penumbra fría de revisión")
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (.038,.067,.112,1.)
    bg.inputs["Strength"].default_value = .24

    ground = bpy.data.meshes.new("Plano mate de prueba")
    ground.from_pydata(((-7,-7,-.001),(7,-7,-.001),(7,7,-.001),(-7,7,-.001)),[],[(0,1,2,3)])
    floor = bpy.data.objects.new("Suelo mate · prueba de lectura",ground)
    test.objects.link(floor)
    matte = bpy.data.materials.new("Tierra de revisión · mate")
    matte.use_nodes = True
    bsdf = matte.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (.024,.025,.022,1.)
    bsdf.inputs["Roughness"].default_value = .94
    ground.materials.append(matte)

    add_light(test,"Penumbra lateral", "AREA", (-.61,-.12,.51),(0,-.025,.21),1.45,(.48,.66,1.),.60)
    add_light(test,"Azul detrás de las orejas", "AREA", (.18,.53,.60),(0,-.05,.24),2.25,(.56,.71,1.),.39)
    lantern = add_light(test,"Farola cálida · prueba", "SPOT", (.06,-.64,.42),(0,-.04,.17),3.9,(1.,.79,.53),.086)

    cam_data = bpy.data.cameras.new("Vista lateral a tres cuartos")
    cam = bpy.data.objects.new(cam_data.name,cam_data)
    test.objects.link(cam)
    cam_data.type="ORTHO"
    cam_data.ortho_scale=.94
    cam.location=(1.12,-.99,.38)
    aim(cam,(0.,-.023,.22))
    scene.camera = cam

    scene.view_settings.view_transform="AgX"
    scene.render.engine="CYCLES"
    scene.cycles.samples=10
    scene.cycles.use_denoising=True
    scene.render.threads_mode="FIXED"
    scene.render.threads=4
    scene.render.resolution_x=820
    scene.render.resolution_y=640
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format="PNG"
    return scene,lantern


def main():
    file = Path(bpy.data.filepath)
    assert file.name == "Conejo-del-bosque.blend" and bpy.data.scenes.get(STAGE) is None
    backup = file.with_name("Conejo-del-bosque-pulido_backup.blend")
    if not backup.exists():
        shutil.copy2(file,backup)
    rabbit = bpy.data.collections[ACTOR]
    refinish(rabbit)
    verify(rabbit)
    stage,lantern = make_stage(rabbit)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(file),compress=True)
    print("CONEJO FAROLA GUARDADO", file, "escena aislada y malla compartida", flush=True)
    if "--" in sys.argv:
        folder = Path(sys.argv[sys.argv.index("--")+1])
        for name, active in (("Conejo-farola", True),("Conejo-penumbra",False)):
            lantern.hide_render = not active
            stage.render.filepath = str(folder/(name+".png"))
            bpy.ops.render.render(scene=stage.name,write_still=True)


if __name__=="__main__":
    main()
