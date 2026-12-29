"""Conejo del bosque para Pesadilla en el parque, en metros y orientado hacia −Y."""

from math import cos, pi, sin, sqrt, tau
from pathlib import Path
from random import Random
import sys

import bpy
from mathutils import Vector
from mathutils.noise import noise_vector

HERE = Path(__file__).resolve().parent
REVIEW = Path(sys.argv[sys.argv.index("--") + 1]) if "--" in sys.argv else None
RNG = Random(13153)
UP = Vector((0, 0, 1))
BROWN = (.347, .277, .224)
SMOKE = (.242, .205, .178)
SAND = (.570, .467, .346)
IVORY = (.649, .565, .450)
WIRE = (.59, .48, .359)


def clamp(value):
    return min(1., max(0., value))


def smooth(a, b, value):
    t = clamp((value-a)/(b-a))
    return t*t*(3.-2.*t)


def mix(a, b, t):
    return tuple(x + (y-x)*t for x,y in zip(a,b))


def variation(p, scale, component=0):
    return noise_vector(Vector(p)*scale, noise_basis="PERLIN_ORIGINAL")[component]*.5+.5


def coat(point, tail=False):
    x,y,z = point
    mottling = variation(point, 29.) * .68 + variation(point, 89., 1) * .32
    color = mix(SMOKE, BROWN, smooth(.22, .78, mottling)*.95)
    color = mix(color, (.454,.363,.278), smooth(.45,.71,mottling)*.72)
    color = mix(color, (.326,.274,.226), smooth(.154,.242,z)*.62)
    belly = (1.-smooth(.059,.14,z)) * (1.-smooth(.076,.111,abs(x))) * smooth(-.137,-.058,y)
    bib = (1.-smooth(.048,.080,abs(x))) * (1.-smooth(.153,.201,z)) * (1.-smooth(-.10,-.016,y))
    jaw = (1.-smooth(.188,.221,z))*(1.-smooth(-.193,-.123,y))*.85
    cheeks = smooth(-.227,-.20,y)*(1.-smooth(-.159,-.108,y))*smooth(.040,.07,abs(x))*.72
    paws = (1.-smooth(.029,.054,z))*.58
    color = mix(color,SAND,max(belly*.82,bib*.88,jaw,cheeks,paws))
    muzzle = (1.-smooth(-.217,-.183,y))*(1.-smooth(.222,.248,z))*.85
    color = mix(color,IVORY,muzzle)
    if tail:
        color = mix(color,IVORY,(1.-smooth(.138,.186,z))*.98 + .02)
    grain = variation((x*1.12,y*.76,z), 157., 2)
    shade = .89 + .24 * grain
    return tuple(clamp(c*shade) for c in color)


def relocate(obj, collection):
    for old in list(obj.users_collection):
        old.objects.unlink(obj)
    collection.objects.link(obj)
    return obj


def mesh(collection, name, vertices, faces, material=None, colors=None):
    data = bpy.data.meshes.new(name)
    data.from_pydata(vertices, [], faces)
    data.update()
    for poly in data.polygons:
        poly.use_smooth = True
    obj = bpy.data.objects.new(name, data)
    collection.objects.link(obj)
    if material:
        data.materials.append(material)
    if colors is not None:
        paint(data, colors)
    return obj


def paint(data, colors):
    attr = data.color_attributes.new(name="Pelaje", type="FLOAT_COLOR", domain="POINT")
    data.color_attributes.active_color = attr
    for item, color in zip(attr.data, colors):
        item.color_srgb = (*color, 1.)


def pigment_material(name, fuzz=.17, roughness=.67, bump=.0009, paint_scale=1.):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    graph = material.node_tree
    nodes, links = graph.nodes, graph.links
    shader = nodes.get("Principled BSDF")
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Specular IOR Level"].default_value = .31
    shader.inputs["Sheen Weight"].default_value = fuzz
    shader.inputs["Sheen Roughness"].default_value = .55
    attr = nodes.new("ShaderNodeVertexColor")
    attr.layer_name = "Pelaje"
    coords = nodes.new("ShaderNodeTexCoord")
    scale = nodes.new("ShaderNodeVectorMath")
    scale.operation = "MULTIPLY"
    scale.inputs[1].default_value = (1.25, .51, 1.38)
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 315.
    noise.inputs["Detail"].default_value = 2.8
    noise.inputs["Roughness"].default_value = .72
    dye=nodes.new("ShaderNodeValToRGB")
    dye.color_ramp.elements[0].position=.11
    dye.color_ramp.elements[0].color=(.57,.48,.421,1.)
    dye.color_ramp.elements[1].position=.89
    dye.color_ramp.elements[1].color=(1.,.966,.909,1.)
    blend = nodes.new("ShaderNodeMixRGB")
    blend.blend_type = "MULTIPLY"
    blend.inputs[0].default_value = .48*paint_scale
    relief = nodes.new("ShaderNodeBump")
    relief.inputs["Strength"].default_value = .26
    relief.inputs["Distance"].default_value = bump
    links.new(coords.outputs["Object"],scale.inputs[0])
    links.new(scale.outputs["Vector"],noise.inputs["Vector"])
    links.new(noise.outputs["Fac"],dye.inputs["Fac"])
    links.new(attr.outputs["Color"],blend.inputs[1])
    links.new(dye.outputs["Color"],blend.inputs[2])
    links.new(blend.outputs["Color"],shader.inputs["Base Color"])
    links.new(noise.outputs["Fac"],relief.inputs["Height"])
    links.new(relief.outputs["Normal"],shader.inputs["Normal"])
    return material


def ellipsoid(collection, name, center, radii, twist=0.):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16, location=center)
    obj = bpy.context.object
    relocate(obj,collection)
    obj.name = name
    obj.scale = radii
    obj.rotation_euler.x = twist
    return obj


def main_shape(collection, material):
    # Tocones estrechos de pata, corvejones fuertes y hocico sin silueta de liebre.
    shapes = [
        ("Caja torácica", (0.,-.039,.148), (.083,.138,.091), -.095),
        ("Grupa", (0.,.071,.153), (.091,.119,.099), .03),
        ("Lomo", (0.,.041,.171), (.080,.118,.082), .09),
        ("Omóplatos", (0.,-.095,.146), (.068,.081,.083), -.26),
        ("Garganta", (0.,-.124,.178), (.057,.079,.066), -.37),
        ("Cráneo", (0.,-.170,.220), (.064,.078,.065), -.17),
        ("Frente", (0.,-.189,.240), (.046,.052,.036), -.34),
        ("Mentón", (0.,-.211,.188), (.043,.047,.031), -.15),
        ("Puente del hocico", (0.,-.225,.216), (.037,.035,.029), .23),
    ]
    for side, stagger in ((-1,.009),(1,-.006)):
        shapes.extend((
            ("Belfo", (side*.018,-.228,.199), (.024,.031,.023), .15),
            ("Raíz de oreja", (side*.035,-.147,.253), (.018,.021,.019), .19),
            ("Muslo", (side*.062,.084,.121), (.052,.077,.092), -.47),
            ("Rodilla", (side*.072,.036,.080), (.037,.063,.038), .25),
            ("Corvejón", (side*.066,.096,.047), (.030,.045,.041), .47),
            ("Pata trasera", (side*.068,.044+stagger,.020), (.029,.072,.020), .022),
            ("Hombro", (side*.043,-.107,.129), (.029,.036,.056), .13),
            ("Codo", (side*.048,-.110,.084), (.020,.028,.039), -.2),
            ("Metacarpo", (side*.049,-.127+stagger,.044), (.016,.025,.043), .42),
            ("Pata delantera", (side*.049,-.153+stagger,.017), (.022,.037,.017), .015),
        ))
    objects=[ellipsoid(collection,*params) for params in shapes]
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active=objects[0]
    bpy.ops.object.join()
    body = bpy.context.object
    body.name = "Conejo · cuerpo y patas"
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    body.data.remesh_voxel_size=.0032
    bpy.ops.object.voxel_remesh()
    smooth_mesh=body.modifiers.new("Transiciones entre hombros, patas y hocico","SMOOTH")
    smooth_mesh.factor=.51
    smooth_mesh.iterations=8
    bpy.ops.object.modifier_apply(modifier=smooth_mesh.name)
    target=max(.38, min(.74, 16000.0/len(body.data.polygons)))
    simplify=body.modifiers.new("Malla de base","DECIMATE")
    simplify.ratio=target
    bpy.ops.object.modifier_apply(modifier=simplify.name)
    body.data.materials.append(material)
    paint(body.data, [coat(v.co) for v in body.data.vertices])
    for face in body.data.polygons:
        face.use_smooth = True
    return body


def ear(collection, side, material):
    dent = side > 0
    verts, faces, colors = [], [], []
    cross, along = 36, 32
    for n in range(along):
        t=n/(along-1)
        # Una oreja escucha hacia delante, la otra queda retrasada con una mella natural.
        x=side*(.034+.025*t+.009*t*t)
        y=-.146+((.071 if dent else .028)*t)+(.009 if not dent else -.012)*sin(pi*t)
        z=.254+(.148 if dent else .167)*t
        shape=(.46+.72*smooth(0.,.52,t))*sqrt(max(.004,1.-t**4))
        width=(.0288 if dent else .0265)*shape
        thickness=.0127*(1.-.53*t)*max(.47,shape)
        for i in range(cross):
            a=tau*i/cross
            lateral=cos(a)
            front=max(0.,sin(a))
            bite=(.0069*(1.-abs((t-.735)/.071))**1.8
                  if dent and abs((t-.735)/.071)<1. else 0.)
            nick=bite*max(0.,side*lateral)**3
            outer=width*lateral-side*nick
            twist=(.21 if dent else -.098)*t
            face_y=-thickness*sin(a) + front**2*.0062*sin(pi*t)
            pos=(x+outer*cos(twist)-face_y*sin(twist),
                 y+outer*sin(twist)+face_y*cos(twist),
                 z+.006*lateral*sin(pi*t))
            dark=coat(pos)
            pigment=smooth(.46,.91,front)*smooth(.11,.27,t)*(1.-smooth(.72,.955,t))
            skin=mix((.313,.205,.184),(.502,.331,.292), variation(pos,63.,1))
            skin=mix(skin,(.49,.37,.31), front*.37)
            rim=smooth(.83,.995,abs(lateral))*(1.-front)*.54
            color=mix(dark,mix(skin,SMOKE,rim),pigment*.88)
            color=mix(color,(.448,.376,.311),rim*.36)
            colors.append(color)
            verts.append(pos)
    for n in range(along-1):
        for j in range(cross):
            k=(j+1)%cross
            faces.append((n*cross+j, (n+1)*cross+j, (n+1)*cross+k, n*cross+k))
    faces.extend((tuple(range(cross)),tuple(range((along-1)*cross+cross-1,(along-1)*cross-1,-1))))
    return mesh(collection,"Oreja mellada · L" if dent else "Oreja atenta · R", verts,faces,material,colors)


def thread(verts, faces, colors, samples, tint, sides=5):
    first=len(verts)
    for i,(center,radius) in enumerate(samples):
        tangent=(samples[min(i+1,len(samples)-1)][0]-samples[max(i-1,0)][0]).normalized()
        axis=tangent.cross(UP).normalized()
        if axis.length<.1:
            axis=tangent.cross(Vector((0,1,0))).normalized()
        other=tangent.cross(axis).normalized()
        for j in range(sides):
            a=tau*j/sides
            verts.append(center+radius*(cos(a)*axis+sin(a)*other))
            colors.append(tint)
    for row in range(len(samples)-1):
        for i in range(sides):
            j=(i+1)%sides
            a=first+row*sides
            faces.append((a+i,a+j,a+sides+j,a+sides+i))


def eyes(collection, lens_material, fur):
    verts, faces, colors = [], [], []
    for side in (-1,1):
        n=Vector((side*.758,-.626,.171)).normalized()
        x=n.cross(UP).normalized()
        y=x.cross(n).normalized()
        center=Vector((side*.0514,-.1940,.236))
        eye_verts, eye_faces, eye_colors = [center+n*.0061], [], [( .045,.030,.023)]
        rows, around = 14, 40
        for row in range(1,rows+1):
            t=row/rows
            for j in range(around):
                a=tau*j/around
                px=cos(a)*t
                py=sin(a)*t
                depth=.0062*sqrt(max(0., 1.-t*t))
                eye_verts.append(center+x*(px*.0177)+y*(py*.0127)+n*depth)
                radial=sqrt((px+.11)**2+(py-.025)**2)
                brown=(.196+.11*max(0.,sin(a*21.1))*.56,
                       .127+.068*max(0.,sin(17.1*a))*.62,.075+.057*sin(8*a)**2)
                color=mix((.039,.025,.019),brown,smooth(.38,.66,radial))
                color=mix(color,(.057,.038,.028),smooth(.79,1.02,t)*.81)
                eye_colors.append(color)
        for row in range(rows):
            for j in range(around):
                k=(j+1)%around
                if row==0:
                    eye_faces.append((0,1+k,1+j))
                else:
                    a,b=1+(row-1)*around,1+row*around
                    eye_faces.append((a+j,a+k,b+k,b+j))
        # Orient the fan and bands toward the exterior of the eye.
        normal=(eye_verts[eye_faces[0][1]]-eye_verts[0]).cross(eye_verts[eye_faces[0][2]]-eye_verts[0])
        if normal.dot(n)<0:
            eye_faces=[tuple(reversed(face)) for face in eye_faces]
        suffix="L" if side>0 else "R"
        mesh(collection,"Ojo oscuro · "+suffix,eye_verts,eye_faces,lens_material,eye_colors)
        for upper in (-1,1):
            lid=[]
            for j in range(21):
                a=pi*j/20
                path=center+x*cos(a)*.0180+y*sin(a)*.0129*upper-n*.0008
                lid.append((path,.0012+.0014*sin(a) if upper>0 else .001+.0007*sin(a)))
            thread(verts,faces,colors,lid,(.205,.144,.111) if upper>0 else (.331,.25,.194),7)
    mesh(collection,"Párpados y lagrimales",verts,faces,fur,colors)


def nose(collection, nose_mat, dark_mat, whisker_mat):
    center=Vector((0,-.255,.209))
    verts=[center+Vector((-.012,0,.0028)),center+Vector((-.007,-.003,.0073)),
           center+Vector((0,-.005,.006)),center+Vector((.007,-.003,.0073)),
           center+Vector((.012,0,.0028)),center+Vector((.007,-.005,-.004)),
           center+Vector((0,-.008,-.0075)),center+Vector((-.007,-.005,-.004)),
           center+Vector((0,-.009,.0005))]
    colors=[(.296,.19,.168),(.379,.249,.226),(.405,.273,.238),(.369,.242,.208),
            (.29,.186,.164),(.27,.176,.155),(.211,.13,.109),(.26,.17,.143),(.351,.226,.2)]
    faces=[((i+1)%8,i,8) for i in range(8)]
    obj=mesh(collection,"Nariz · trufa y tabique",verts,faces,nose_mat,colors)
    support=obj.modifiers.new("Superficie orgánica","SUBSURF")
    support.levels=2
    support.render_levels=2
    verts,faces,colors=[],[],[]
    for side in (-1,1):
        a=Vector((0.,-.256,.202))
        b=Vector((side*.005,-.254,.192))
        c=Vector((side*.015,-.250,.188))
        d=Vector((side*.023,-.241,.190))
        curve=[]
        for index in range(12):
            t=index/11
            position=a*(1-t)**3 + b*3*(1-t)**2*t + c*3*(1-t)*t*t + d*t**3
            curve.append((position,max(.00014,.00120*sin(pi*t)**.57)))
        thread(verts,faces,colors,curve,(.25,.171,.134),6)
    mesh(collection,"Línea suave de la boca",verts,faces,dark_mat,colors)
    verts,faces,colors=[],[],[]
    for side in (-1,1):
        for i in range(5):
            base=Vector((side*(.024+i*.002),-.240+i*.0025,.204+i*.005))
            direction=Vector((side*(.052+i*.003),-.022+i*.009,-.021+i*.009))
            curve=[]
            for j in range(7):
                t=j/6
                p=base+direction*t + Vector((0,.008,-.013))*t*t
                curve.append((p,max(.00008,.00062*(1-t)**1.1)))
            thread(verts,faces,colors,curve,mix(WIRE,(.38,.30,.235),i*.085))
    mesh(collection,"Bigotes cortos · cinco por lado",verts,faces,whisker_mat,colors)


def tufts(collection, bodies, material):
    verts,faces,colors=[],[],[]
    for obj,count,tail in bodies:
        candidates=[]
        for poly in obj.data.polygons:
            p=poly.center
            n=poly.normal
            if (tail or .165 < p.z < .263 and p.y > -.14) and n.z>-.55:
                candidates.append(poly)
        if not candidates:
            continue
        for poly in RNG.choices(candidates, weights=[p.area for p in candidates], k=count):
            a,b=(obj.data.vertices[i].co for i in poly.vertices[:2])
            center=poly.center.lerp(a,RNG.uniform(0,.29)).lerp(b,RNG.uniform(0,.34))
            normal=poly.normal
            direction=Vector((center.x*.22,.77,-.45 if center.z<.18 else -.03))
            flow=(direction-normal*normal.dot(direction)).normalized()
            if tail:
                flow = (center - Vector((0,.188,.123))).normalized()
            length=RNG.uniform(.0017,.0045) * (1.56 if tail else 1.)
            gain=RNG.uniform(.92,1.16)
            tint=tuple(clamp(c*gain) for c in coat(center,tail))
            thread(verts,faces,colors,(
                (center-normal*.00095, RNG.uniform(.00042,.00091)),
                (center+normal*length*.31+flow*length*.29, .00048),
                (center+normal*length*.52+flow*length*.89, .00006)),tint,4)
    return mesh(collection,"Pelo corto · contorno y cola",verts,faces,material,colors)


def point_at(obj,target):
    obj.rotation_euler = (Vector(target)-obj.location).to_track_quat("-Z","Y").to_euler()


def studio(scene,collection):
    world=bpy.data.worlds.new("Sombra azul grisácea")
    scene.world=world
    world.use_nodes=True
    bg=world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value=(.046,.066,.082,1)
    bg.inputs["Strength"].default_value=.39
    surface=bpy.data.materials.new("Suelo de revisión")
    surface.diffuse_color=(.032,.040,.044,1)
    surface.use_nodes=True
    base=surface.node_tree.nodes.get("Principled BSDF")
    base.inputs["Base Color"].default_value=(.034,.043,.049,1)
    base.inputs["Roughness"].default_value=.91
    mesh(collection,"Suelo de estudio",[(-200,-200,-.001),(200,-200,-.001),(200,200,-.001),(-200,200,-.001)],
         [(0,1,2,3)],surface)

    for name,where,target,power,color,size in (
        ("Principal cálida", (0.10,-.65,.68),(0,-.055,.20),14,(1.,.79,.65),.57),
        ("Reflejo frío", (-.48,-.12,.37),(0,-.05,.23),7,(.61,.76,1.),.49),
        ("Recorte de orejas", (.29,.51,.64),(0,.01,.23),17,(.63,.77,1.),.55),
    ):
        data=bpy.data.lights.new(name,"AREA")
        data.energy, data.color, data.shape, data.size=power,color,"DISK",size
        lamp=bpy.data.objects.new(name,data)
        collection.objects.link(lamp)
        lamp.location=where
        point_at(lamp,target)
    cam_data=bpy.data.cameras.new("Retrato a tres cuartos")
    cam=bpy.data.objects.new(cam_data.name,cam_data)
    collection.objects.link(cam)
    cam_data.type="ORTHO"
    cam_data.ortho_scale=.63
    cam.location=Vector((.83,-1.02,.45))
    point_at(cam,(0,-.023,.226))
    scene.camera=cam
    scene.view_settings.view_transform="AgX"
    scene.render.engine="CYCLES"
    scene.cycles.samples=18
    scene.cycles.use_denoising=True
    scene.render.threads_mode="FIXED"
    scene.render.threads=5
    scene.render.resolution_x=900
    scene.render.resolution_y=750
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format="PNG"
    return cam


def open_view(props):
    for obj in props.objects:
        obj.hide_set(True)
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type!="VIEW_3D":
                continue
            space=area.spaces.active
            view=space.region_3d
            view.view_perspective="ORTHO"
            view.view_location=Vector((0,-.020,.220))
            view.view_rotation=Vector((.80,-1.02,.22)).to_track_quat("Z","Y")
            view.view_distance=.86
            space.clip_start=.002
            space.overlay.show_overlays=False
            space.shading.type="SOLID"
            space.shading.color_type="VERTEX"
            space.shading.light="STUDIO"
            space.shading.studio_light="paint.sl"
            space.shading.show_cavity=True
            space.shading.cavity_type="BOTH"


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.name="Conejo · revisión de modelo"
    scene.unit_settings.system="METRIC"
    scene.render.fps=24
    character=bpy.data.collections.new("Conejo · modelo editable")
    props=bpy.data.collections.new("Estudio de revisión")
    scene.collection.children.link(character)
    scene.collection.children.link(props)
    fur=pigment_material("Pelaje de bosque · pardo y gris")
    skin=pigment_material("Interior de orejas · rosa desaturado",.07,.72,.0006)
    cornea=pigment_material("Iris castaño y córnea",0.,.25,.00004,.08)
    cornea.node_tree.nodes.get("Principled BSDF").inputs["Coat Weight"].default_value=.29
    moist=pigment_material("Trufa húmeda",0.,.41,.0003,.65)
    details=pigment_material("Pelaje fino",.12,.71,.00035,.8)
    body=main_shape(character,fur)
    tail=ellipsoid(character,"Cola · pardo arriba y claro abajo",(0,.167,.143),(.041,.062,.043),.41)
    bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
    tail.data.materials.append(fur)
    paint(tail.data,[coat(vertex.co,True) for vertex in tail.data.vertices])
    for face in tail.data.polygons:
        face.use_smooth=True
    for side in (-1,1):
        ear(character,side,skin)
    eyes(character,cornea,details)
    nose(character,moist,details,details)
    hairs=tufts(character,((body,138,False),(tail,120,True)),details)
    camera=studio(scene,props)
    open_view(props)
    bpy.ops.object.select_all(action="DESELECT")
    body.select_set(True)
    bpy.context.view_layer.objects.active=body
    scene.frame_set(1)
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(HERE/"Conejo-del-bosque.blend"),compress=True)
    print("CONEJO GUARDADO",len(body.data.vertices),"vértices de cuerpo",len(hairs.data.vertices),"vértices de contorno",
          "altura",max(v.co.z for o in character.objects if o.name.startswith("Oreja") for v in o.data.vertices),flush=True)
    if REVIEW:
        for obj in props.objects:
            obj.hide_set(False)
        scene.render.filepath=str(REVIEW/"Conejo-revision.png")
        bpy.ops.render.render(write_still=True)
        camera.location=(1.02,-.32,.37)
        point_at(camera,(0,-.028,.224))
        scene.render.filepath=str(REVIEW/"Conejo-perfil.png")
        bpy.ops.render.render(write_still=True)


if __name__=="__main__":
    main()
