"""Placa oxidada de servicio, con el mismo cuño de malla en bosque y puesto."""

from math import atan2, cos, hypot, pi, sin, tau
from pathlib import Path
from random import Random

import bpy
from mathutils import Vector
from mathutils.noise import noise_vector

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
RANDOM = Random(4796)
HALF_W, HALF_H = .31, .235
MOUNT = Vector((0., .323, 1.31))


def clamp(x):
    return min(1., max(0., x))


def smooth(x):
    t = clamp(x)
    return t*t*(3.-2.*t)


def mix(a, b, amount):
    return tuple(x+(y-x)*amount for x, y in zip(a,b))


def distance_to_line(x, y, start, end):
    dx, dy = end[0]-start[0], end[1]-start[1]
    t = clamp(((x-start[0])*dx + (y-start[1])*dy) / (dx*dx+dy*dy))
    return hypot(x-start[0]-dx*t, y-start[1]-dy*t)


# Cuño de la cuadrilla: un círculo interrumpido y tres rayos de la misma dirección.
RAYS = (((-.066,-.008),(-.009,-.090)), ((-.035,.045),(.036,-.049)), ((.004,.099),(.084,-.006)))


def stamp_distance(x, y):
    angle = atan2(y,x)
    radial = abs(hypot(x,y)-.141)
    if -.26 < angle < .28 or -2.98 < angle < -2.60:
        radial = 1.
    return min(radial, *(distance_to_line(x,y,a,b) for a,b in RAYS))


def patina(x, y, stamp, edge):
    sample = Vector((x,y,.48))
    cloud = noise_vector(sample*18.)[0]*.50+.50
    grain = noise_vector(sample*118.)[1]*.50+.50
    patch = noise_vector(sample*40.)[2]*.5+.5
    steel = (.252,.249,.219)
    rust = (.495,.269,.154)
    worn = mix(steel, rust, smooth((cloud-.30)*2.2))
    worn = mix(worn, (.315,.342,.205), smooth((cloud+patch-1.1)*2.7) * .51)
    worn = mix(worn, (.465,.405,.295), max(0., edge)*(.58+grain*.20))
    worn = mix(worn, (.222,.158,.104), smooth((.016-stamp)/.009))
    worn = mix(worn, (.695,.578,.392), smooth((.0075-stamp)/.006)*(.72+grain*.20))
    return tuple(min(.90,c*(.81+.29*grain)) for c in worn)


def material(name, strength, distance, roughness, metallic):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    graph = mat.node_tree
    shader = graph.nodes.get("Principled BSDF")
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Metallic"].default_value = metallic
    paint = graph.nodes.new("ShaderNodeVertexColor")
    paint.layer_name = "Pintura"
    noise = graph.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 84
    noise.inputs["Detail"].default_value = 3.
    oxide = graph.nodes.new("ShaderNodeValToRGB")
    oxide.color_ramp.elements[0].position = .24
    oxide.color_ramp.elements[0].color = (.48,.34,.25,1.)
    oxide.color_ramp.elements[1].position = .74
    oxide.color_ramp.elements[1].color = (1.,.94,.84,1.)
    mix_node = graph.nodes.new("ShaderNodeMixRGB")
    mix_node.blend_type = "MULTIPLY"
    mix_node.inputs[0].default_value = .28
    relief = graph.nodes.new("ShaderNodeBump")
    relief.inputs["Strength"].default_value = strength
    relief.inputs["Distance"].default_value = distance
    graph.links.new(paint.outputs["Color"],mix_node.inputs[1])
    graph.links.new(noise.outputs["Fac"],oxide.inputs["Fac"])
    graph.links.new(oxide.outputs["Color"],mix_node.inputs[2])
    graph.links.new(mix_node.outputs["Color"],shader.inputs["Base Color"])
    graph.links.new(noise.outputs["Fac"],relief.inputs["Height"])
    graph.links.new(relief.outputs["Normal"],shader.inputs["Normal"])
    return mat


def mesh(collection, name, coords, faces, colors, mat, smooth_faces=False):
    data = bpy.data.meshes.new(name)
    data.from_pydata(coords,[],faces)
    data.update()
    for face in data.polygons:
        face.use_smooth = smooth_faces
    tint = data.color_attributes.new(name="Pintura", type="FLOAT_COLOR", domain="POINT")
    data.color_attributes.active_color = tint
    for item, color in zip(tint.data,colors):
        item.color_srgb = (*color, 1.)
    data.materials.append(mat)
    obj = bpy.data.objects.new(name,data)
    collection.objects.link(obj)
    return obj


def steel_sheet(collection, mat):
    width, height = 162, 120
    coords, faces, colors = [], [], []
    motif = []
    for i in range(height+1):
        v = -1.+2.*i/height
        for j in range(width+1):
            u = -1.+2.*j/width
            corner = max(0.,abs(u)-.75)*max(0.,abs(v)-.71)*.072
            x = u*(HALF_W-corner) + .004*sin(10*v) - .015*smooth((v-.80)*8.)*smooth((u-.80)*8.)
            z = v*(HALF_H-corner) + .006*sin(8*u+.6) - .018*smooth((u+.98)*7.)*smooth((-v-.74)*8.)
            stamp = stamp_distance(x,z)
            edge = smooth((max(abs(u),abs(v))-.93)/.07)
            groove = .0072*smooth((.015-stamp)/.010)
            dents = .005*sin(12*x+18*z) + .0024*cos(26*x-13*z)
            coords.append((x, -.012 + dents + groove + edge*.007, z))
            colors.append(patina(x,z,stamp,edge))
            if i and j:
                n=len(coords)-1
                face=(n-width-2,n-width-1,n,n-1)
                faces.append(face)
                if stamp < .019:
                    motif.append(face)
    rim = (list(range(width+1)) + [n*(width+1)+width for n in range(1,height+1)] +
           list(range(height*(width+1)+width-1,height*(width+1)-1,-1)) +
           [n*(width+1) for n in range(height-1,0,-1)])
    back = []
    for i in rim:
        x,_,z=coords[i]
        back.append(len(coords))
        coords.append((x,.013,z))
        colors.append((.32,.208,.127))
    for a,b,c,d in zip(rim,rim[1:]+rim[:1],back,back[1:]+back[:1]):
        faces.append((b,a,c,d))
    faces.append(tuple(reversed(back)))
    coords = [(-x,-y,z) for x,y,z in coords]
    # La malla de la zona estampada es reutilizable y forma parte de la misma placa.
    indices = sorted({i for face in motif for i in face})
    remap = {number: i for i,number in enumerate(indices)}
    detail = mesh(collection,"Simbolo_Placa",[coords[i] for i in indices],
                  [tuple(remap[i] for i in face) for face in motif],[colors[i] for i in indices],mat,True)
    # The two surfaces meet at the edges of the stamp without overlapping polygons.
    cut = set(motif)
    body_faces = [face for face in faces if face not in cut]
    used = sorted({i for face in body_faces for i in face})
    remap = {number: i for i,number in enumerate(used)}
    sheet = mesh(collection,"Placa oxidada",[coords[i] for i in used],
                 [tuple(remap[i] for i in face) for face in body_faces],[colors[i] for i in used],mat,True)
    detail.parent = sheet
    return sheet


def nail(collection, x, z, index, mat):
    points, shades = [], []
    for radius, y in ((.024,-.006),(.025,-.019),(.017,-.028),(.006,-.030)):
        for i in range(12):
            angle = tau*i/12 + index*.42
            points.append((x+radius*cos(angle),y+.002*sin(2*angle),z+radius*sin(angle)))
            shade = RANDOM.uniform(.80,1.12)
            shades.append((.405*shade,.305*shade,.224*shade))
    faces = []
    for row in range(3):
        for i in range(12):
            nxt=(i+1)%12
            faces.append((12*row+i,12*row+nxt,12*(row+1)+nxt,12*(row+1)+i))
    faces.append(tuple(range(36,48)))
    obj = mesh(collection,f"Remache mellado {index}",[(-x,-y,z) for x,y,z in points],faces,shades,mat)
    bevel = obj.modifiers.new("Golpes en los bordes","BEVEL")
    bevel.width = .0016
    bevel.segments = 2
    return obj


def worn_trunk(collection, mat):
    coords, colors, faces = [], [], []
    rows = [
        (-.11,.46,.015,.075),(.04,.394,.01,.064),(.25,.32,.014,.045),
        (.66,.266,-.025,.015),(1.03,.272,-.019,-.015),(1.48,.268,.011,-.011),
        (1.77,.256,.038,.018),(2.02,.231,.062,.039),(2.24,.19,.075,.052)
    ]
    around = 42
    for j,(h,r,x,y) in enumerate(rows):
        for i in range(around):
            a=tau*i/around
            flute=.112*sin(6*a+.17*j)+.073*cos(11*a-.22*j)+.034*sin(17*a)
            peak=(.17*sin(5*a)+.09*cos(9*a)) if j==len(rows)-1 else 0.
            coords.append((x+r*(1.+flute)*cos(a), y+r*(1.+flute)*sin(a), h+peak))
            tint=mix((.324,.237,.175),(.209,.267,.139),
                     smooth((cos(3*a+j*.44)+.53)*.53)*smooth(1.-h*.45))
            colors.append(tuple(c * (.81+.29*RANDOM.random()) for c in tint))
    for row in range(len(rows)-1):
        for i in range(around):
            nxt=(i+1)%around
            faces.append((row*around+i,row*around+nxt,(row+1)*around+nxt,(row+1)*around+i))
    faces.extend((tuple(range(around-1,-1,-1)),tuple(range(around*(len(rows)-1),around*len(rows)))))
    mesh(collection,"Tronco partido · salida del claro",coords,faces,colors,mat,True)


def backup(scene, objects):
    folder = bpy.data.collections.new("Placa_de_servicio_backup")
    scene.collection.children.link(folder)
    copies = {}
    for obj in objects:
        clone = obj.copy()
        clone.name = obj.name+"_backup"
        clone.data = obj.data.copy()
        clone.data.name = obj.data.name+"_backup"
        folder.objects.link(clone)
        copies[obj]=clone
    for obj, clone in copies.items():
        clone.parent=copies.get(obj.parent)
    folder.hide_render=folder.hide_viewport=True


def export(collection, output):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in collection.objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = list(collection.objects)[0]
    bpy.ops.object.convert(target="MESH")
    assert all(not obj.modifiers for obj in collection.objects)
    bpy.ops.export_scene.fbx(filepath=str(output),use_selection=True,object_types={"MESH"},
        axis_forward="-Z",axis_up="Y",apply_scale_options="FBX_SCALE_UNITS",
        use_mesh_modifiers=True,use_triangles=True,colors_type="LINEAR",bake_anim=False)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    sign=bpy.data.collections.new("Placa y cuño reutilizable")
    trunk=bpy.data.collections.new("Soporte de la salida")
    scene.collection.children.link(sign)
    scene.collection.children.link(trunk)
    steel=material("Hierro con óxido y verdín",.34,.039,.83,.22)
    bark=material("Corteza húmeda",.21,.053,.91,0.)
    sheet=steel_sheet(sign,steel)
    for i,(x,z) in enumerate(((-.245,.170),(.253,.168),(-.235,-.168),(.248,-.166))):
        nail(sign,x,z,i+1,steel).parent=sheet
    sheet.location=MOUNT
    worn_trunk(trunk,bark)
    backup(scene,[*sign.objects,*trunk.objects])
    scene.world=bpy.data.worlds.new("Penumbra del bosque")
    scene.world.color=(.08,.11,.15)
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=="VIEW_3D":
                area.spaces.active.shading.color_type="VERTEX"
                area.spaces.active.overlay.show_overlays=False
                area.spaces.active.region_3d.view_location=Vector((0.,.27,1.30))
                area.spaces.active.region_3d.view_rotation=Vector((.28,1.,.21)).to_track_quat("Z","Y")
                area.spaces.active.region_3d.view_distance=2.04
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(HERE/"Placa-de-servicio.blend"),compress=True)
    sheet.location=(0.,0.,0.)
    export(sign,REPO/"Assets"/"Resources"/"Claro"/"PlacaDeServicio.fbx")
    export(trunk,REPO/"Assets"/"Resources"/"Claro"/"TroncoMarcado.fbx")
    print("PLACA EXPORTADA: cuño, remaches, pátina y soporte; versiones de respaldo ocultas.",flush=True)


if __name__=="__main__":
    main()
