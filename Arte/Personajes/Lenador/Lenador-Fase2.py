import math
import os
import random
from bisect import bisect_right
from pathlib import Path

import bpy
from mathutils import Vector


TAU = 2.0 * math.pi
rng = random.Random(23061)
out = Path(os.environ["TEMP"]) / "Game2-Lenador"
out.mkdir(exist_ok=True)
window = bpy.context.window
previous = window.scene
scene = bpy.data.scenes.new("Leñador · Fase 2")
window.scene = scene


def group(name):
    collection = bpy.data.collections.new(name)
    scene.collection.children.link(collection)
    return collection


figure = group("01 · Leñador")
face_parts = group("02 · Rostro y manos")
clothes = group("03 · Costuras y herrajes")
axe_parts = group("04 · Hacha")
review = group("05 · Cámaras e iluminación de revisión")


def add(collection, name, data=None, parent=None):
    obj = bpy.data.objects.new(name, data)
    collection.objects.link(obj)
    obj.parent = parent
    return obj


model = add(figure, "Leñador")
axe_root = add(axe_parts, "Hacha del leñador", parent=model)


def color(hexadecimal):
    rgb = [int(hexadecimal[i:i+2], 16) / 255 for i in (0, 2, 4)]
    return tuple(v / 12.92 if v < .04045 else ((v + .055) / 1.055)**2.4 for v in rgb) + (1.,)


def material(name, palette, scale, grain, rough, relief, kind="", metal=0.):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = color(palette[1])
    nodes = mat.node_tree.nodes
    link = mat.node_tree.links.new
    surface = nodes.get("Principled BSDF")
    surface.inputs["Roughness"].default_value = rough
    surface.inputs["Metallic"].default_value = metal
    coordinates = nodes.new("ShaderNodeTexCoord")
    macro = nodes.new("ShaderNodeTexNoise")
    macro.inputs["Scale"].default_value = scale
    macro.inputs["Detail"].default_value = 4.
    macro.inputs["Roughness"].default_value = .70
    link(coordinates.outputs["Object"], macro.inputs["Vector"])
    ramp = nodes.new("ShaderNodeValToRGB")
    for stop, tone in zip((.22,.50,.75),palette):
        entry = ramp.color_ramp.elements.new(stop) if stop == .50 else ramp.color_ramp.elements[0 if stop == .22 else -1]
        entry.position, entry.color = stop, color(tone)
    link(macro.outputs["Fac"], ramp.inputs[0])
    link(ramp.outputs[0], surface.inputs["Base Color"])
    texture = nodes.new("ShaderNodeTexNoise")
    texture.inputs["Scale"].default_value = grain
    texture.inputs["Detail"].default_value = 2.
    link(coordinates.outputs["Object"], texture.inputs["Vector"])
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = relief
    bump.inputs["Distance"].default_value = .0048 if kind == "tela" else .006
    link(texture.outputs["Fac"], bump.inputs["Height"])
    link(bump.outputs[0], surface.inputs["Normal"])

    if kind == "tela":
        weave = nodes.new("ShaderNodeTexWave")
        weave.bands_direction = "DIAGONAL"
        weave.inputs["Scale"].default_value = 95.
        weave.inputs["Distortion"].default_value = 5.2
        weave.inputs["Detail"].default_value = 3.6
        link(coordinates.outputs["UV"], weave.inputs["Vector"])
        thread = nodes.new("ShaderNodeMath")
        thread.operation = "MULTIPLY"
        link(weave.outputs["Color"], thread.inputs[0])
        link(texture.outputs["Fac"], thread.inputs[1])
        link(thread.outputs[0], bump.inputs["Height"])
        surface.inputs["Sheen Weight"].default_value = .19
    elif kind == "madera":
        fibers = nodes.new("ShaderNodeVectorMath")
        fibers.operation = "MULTIPLY"
        fibers.inputs[1].default_value = (19.,21.,1.05)
        link(coordinates.outputs["Object"], fibers.inputs[0])
        link(fibers.outputs[0], macro.inputs["Vector"])
        link(fibers.outputs[0], texture.inputs["Vector"])
    elif kind == "metal":
        rust = nodes.new("ShaderNodeMapRange")
        rust.inputs["From Min"].default_value = .32
        rust.inputs["From Max"].default_value = .69
        rust.inputs["To Min"].default_value = .25
        rust.inputs["To Max"].default_value = .94
        link(macro.outputs["Fac"], rust.inputs[0])
        link(rust.outputs[0], surface.inputs["Metallic"])
    elif kind == "piel":
        surface.inputs["Subsurface Weight"].default_value = .075
        surface.inputs["Subsurface Radius"].default_value = (.35,.19,.15)
        surface.inputs["Subsurface Scale"].default_value = .044
    return mat


skin = material("Piel · ceniza, manchas y poros", ("484441","817971","ada493"),19.,158.,.76,.21,"piel")
skin_dark = material("Piel · sombra de cuencas y nudillos", ("282727","554b45","75665d"),23.,145.,.82,.13,"piel")
lips = material("Labios y párpados · tierra gris", ("383231","67534a","8a7366"),28.,160.,.77,.17,"piel")
hair = material("Pelo mojado · pardo ceniza", ("161619","313034","4e4943"),34.,170.,.56,.24,"madera")
iris = material("Iris · ámbar ahumado", ("242927","51483a","a49f71"),36.,105.,.35,.10)
sclera = material("Ojo · almendra turbia", ("463d33","9d9380","b9b2a1"),15.,150.,.31,.04)
pupil = material("Pupila · negro profundo", ("080809","0d0d0e","161617"),23.,83.,.23,.03)
coat = material("Lona húmeda · oliva oscuro", ("24281e","454635","696450"),8.,103.,.87,.46,"tela")
coat_dark = material("Lona gastada · cantos y forro", ("171914","33352b","525040"),11.,116.,.90,.43,"tela")
patch = material("Parche raído · sarga marrón", ("211e19","454035","6f604b"),10.,103.,.89,.43,"tela")
flannel = material("Camisa · franela apagada", ("29211d","4e3730","6b4a39"),16.,130.,.88,.31,"tela")
pants = material("Pantalón · dril ennegrecido", ("171c1c","353932","514f3f"),8.,109.,.87,.43,"tela")
leather = material("Cuero · costras de barro y humedad", ("161717","302619","55432c"),8.,117.,.77,.56)
rubber = material("Suela · goma y tierra adherida", ("111313","24241f","413a2b"),15.,156.,.85,.50)
thread = material("Puntadas · cáñamo sucio", ("332a20","665844","84735b"),21.,140.,.93,.36)
iron = material("Hacha · acero ennegrecido y óxido", ("4d3329","4e5151","8a9293"),28.,146.,.60,.37,"metal",.80)
edge = material("Hacha · filo mellado y pulido", ("424647","858b87","aeb9bb"),38.,195.,.38,.23,"metal",.88)
wood = material("Hacha · madera oscura agrietada", ("211b17","443224","70513a"),7.,44.,.77,.42,"madera")
raw_nails = material("Uñas · opacas y desgastadas", ("383230","6b5e4a","99876f"),19.,151.,.70,.21)


def mesh_obj(collection, name, points, faces, mat, parent=model, smooth=True):
    data = bpy.data.meshes.new(name)
    data.from_pydata(points, [], faces)
    data.update()
    obj = add(collection, name, data, parent)
    data.materials.append(mat)
    for poly in data.polygons:
        poly.use_smooth = smooth
    return obj


def cloud_shell(obj, scale, strength, level=1):
    sub = obj.modifiers.new("Subdivisión de escultura", "SUBSURF")
    sub.levels = sub.render_levels = level
    tex = bpy.data.textures.new(obj.name + " · piel de superficie", type="CLOUDS")
    tex.noise_scale = scale
    tex.noise_depth = 2
    displacement = obj.modifiers.new("Irregularidad de la superficie", "DISPLACE")
    displacement.texture, displacement.strength, displacement.mid_level = tex, strength, .5
    return obj


def smooth_range(a,b,x):
    t = max(0.,min(1.,(x-a)/(b-a)))
    return t*t*(3.-2.*t)


def loft(collection, name, sections, mat, around=40, folds=0., deform=None, parent=model):
    points = []
    bottom, top = sections[0][0], sections[-1][0]
    for ring, (z,x,y,rx,ry) in enumerate(sections):
        for side in range(around):
            angle = TAU*side/around
            profile = 1. + folds*(.54*math.sin(6*angle+12*z)+.28*math.cos(11*angle-7*z)+.18*math.sin(18*angle+24*z))
            v = Vector((x+rx*profile*math.cos(angle),y+ry*profile*math.sin(angle),z))
            if deform:
                v = deform(v,angle)
            points.append(tuple(v))
    faces = [tuple(reversed(range(around)))]
    for ring in range(len(sections)-1):
        for side in range(around):
            next_side = (side+1)%around
            faces.append((ring*around+side,ring*around+next_side,(ring+1)*around+next_side,(ring+1)*around+side))
    faces.append(tuple((len(sections)-1)*around+i for i in range(around)))
    obj = mesh_obj(collection,name,points,faces,mat,parent)
    uv = obj.data.uv_layers.new()
    for face in obj.data.polygons:
        seam = any(obj.data.loops[j].vertex_index%around == around-1 for j in face.loop_indices)
        for j in face.loop_indices:
            index = obj.data.loops[j].vertex_index
            side = index % around
            u = 1. if side == 0 and seam else side/around
            uv.data[j].uv = (u, (sections[index//around][0]-bottom)/(top-bottom))
    return obj


def tube(collection,name,steps,mat,sides=10,parent=model,smooth=True):
    points = []
    centers = [Vector(step[0]) for step in steps]
    old_cross = None
    for i, (path, radius, oval) in enumerate(steps):
        direction = (centers[min(len(steps)-1,i+1)]-centers[max(0,i-1)]).normalized()
        ref = old_cross if old_cross else Vector((0,1,0))
        cross = ref-direction*ref.dot(direction)
        if cross.length < .1:
            cross = Vector((1,0,0))-direction*direction.x
        cross.normalize()
        old_cross = cross
        up = direction.cross(cross)
        points.extend(tuple(Vector(path)+radius*(math.cos(TAU*j/sides)*cross+oval*math.sin(TAU*j/sides)*up)) for j in range(sides))
    faces = [tuple(reversed(range(sides)))]
    for i in range(len(steps)-1):
        for j in range(sides):
            k = (j+1)%sides
            faces.append((i*sides+j,i*sides+k,(i+1)*sides+k,(i+1)*sides+j))
    faces.append(tuple((len(steps)-1)*sides+j for j in range(sides)))
    obj=mesh_obj(collection,name,points,faces,mat,parent,smooth)
    uv=obj.data.uv_layers.new()
    for loop in obj.data.loops:
        i,j=divmod(loop.vertex_index,sides)
        uv.data[loop.index].uv=(j/sides,i/(len(steps)-1))
    return obj


def lines(collection,name,paths,mat,width,parent=model):
    curve=bpy.data.curves.new(name,"CURVE")
    curve.dimensions="3D"
    curve.resolution_u=3
    curve.bevel_depth=width
    curve.bevel_resolution=2
    for path in paths:
        spline=curve.splines.new("POLY")
        spline.points.add(len(path)-1)
        for point, coordinate in zip(spline.points,path):
            point.co=(*coordinate,1.)
    obj=add(collection,name,curve,parent)
    curve.materials.append(mat)
    return obj


def oval(collection,name,position,scale,mat,parent=model):
    x,y,z=position
    sx,sy,sz=scale
    profile=[(z+sz*math.sin(a),x,y,max(.0003,sx*math.cos(a)),max(.0003,sy*math.cos(a)))
             for a in (-math.pi/2,-1.32,-1.00,-.66,-.33,0,.33,.66,1.00,1.32,math.pi/2)]
    return loft(collection,name,profile,mat,around=22,parent=parent)


def sculpt_skin(collection,name,sections,detail=None):
    return cloud_shell(loft(collection,name,sections,skin,44,.015,detail),.054,.008)


def garment(name,sections,material,folds=.08,detail=None):
    return cloud_shell(loft(figure,name,sections,material,42,folds,detail),.102,.016)


jacket_profile=[
    (1.22,.00,.020,.24,.15),(1.27,.01,.022,.33,.21),(1.35,.01,.036,.35,.222),
    (1.47,.00,.050,.338,.224),(1.58,-.025,.068,.33,.246),(1.73,-.043,.074,.359,.251),
    (1.89,-.056,.039,.417,.260),(2.00,-.057,-.023,.456,.254),(2.13,-.069,-.063,.407,.250),
    (2.22,-.089,-.094,.308,.213),(2.30,-.125,-.136,.166,.155),(2.325,-.127,-.151,.133,.136),
]


def coat_fold(p,a):
    hem=(1.-smooth_range(1.245,1.40,p.z))*(.025*math.sin(17*a)+.028*math.cos(9*a+.8))
    shoulder=smooth_range(1.79,2.12,p.z)*(1.-smooth_range(2.17,2.33,p.z))
    p.z += hem + .041*math.cos(a)*shoulder
    return p


torso=garment("Abrigo · torso encorvado y dobladillo rasgado",jacket_profile,coat,.13,coat_fold)
sculpt_skin(figure,"Cuello ladeado",[
    (2.13,-.11,-.125,.109,.100),(2.18,-.125,-.155,.132,.113),(2.25,-.154,-.208,.121,.100),
    (2.34,-.170,-.240,.106,.111),(2.405,-.176,-.232,.104,.112),(2.44,-.176,-.226,.072,.082),
])
sleeve_r=[
    (.96,.777,-.074,.071,.085),(1.00,.767,-.057,.102,.115),(1.11,.734,-.031,.126,.136),
    (1.24,.683,-.006,.149,.152),(1.39,.654,.037,.122,.130),(1.56,.629,.080,.143,.157),
    (1.74,.575,.047,.161,.166),(1.94,.517,-.010,.178,.172),(2.05,.445,-.058,.171,.160),
    (2.13,.355,-.068,.107,.110),
]
sleeve_l=[
    (1.241,-.558,-.200,.059,.072),(1.29,-.566,-.187,.086,.098),(1.43,-.587,-.139,.099,.104),
    (1.56,-.592,-.058,.079,.091),(1.68,-.586,-.011,.094,.110),(1.82,-.565,-.016,.108,.116),
    (1.95,-.512,-.047,.123,.119),(2.031,-.406,-.063,.083,.084),
]
garment("Manga derecha · larga y vencida",sleeve_r,coat,.115)
garment("Manga izquierda · hombro caído",sleeve_l,coat_dark,.13)
garment("Puño derecho descosido",sleeve_r[:3],coat_dark,.12)
garment("Puño izquierdo vuelto",sleeve_l[:3],patch,.09)

garment("Pernera izquierda · rodilla adelantada",[
    (.20,-.365,.046,.106,.124),(.274,-.354,.049,.121,.133),(.390,-.326,.032,.133,.132),
    (.54,-.312,-.014,.144,.145),(.69,-.283,-.081,.163,.142),(.78,-.257,-.099,.167,.143),
    (.93,-.226,-.026,.176,.165),(1.10,-.201,.043,.179,.186),(1.30,-.165,.064,.194,.190),
    (1.42,-.158,.058,.146,.143),
],pants,.16)
garment("Pernera derecha · pierna cargada hacia atrás",[
    (.20,.344,.129,.104,.108),(.32,.338,.135,.121,.129),(.45,.312,.142,.139,.135),
    (.60,.286,.145,.136,.138),(.75,.267,.168,.163,.154),(.90,.232,.153,.156,.159),
    (1.04,.202,.099,.175,.176),(1.23,.173,.073,.191,.185),(1.42,.151,.052,.167,.171),
],pants,.145)


def boot(name,x,y,sx,long):
    profile = [
        (.018,x,y-.098,.121*sx,.217*long),(.028,x,y-.103,.133*sx,.227*long),
        (.071,x,y-.104,.132*sx,.224*long),(.091,x,y-.105,.123*sx,.216*long),
        (.132,x,y-.094,.116*sx,.205*long),(.176,x,y-.027,.112*sx,.155*long),
        (.235,x,y+.024,.101*sx,.131*long),(.303,x,y+.029,.105*sx,.124*long),
        (.323,x,y+.033,.106*sx,.118*long),(.340,x,y+.042,.097*sx,.109*long),
    ]
    cloud_shell(loft(figure,name,profile,leather,36,.043),.084,.008)
    loft(clothes,name+" · suela delaminada",profile[:4],rubber,36,.057)
    paths=[]
    for i in range(6):
        z=.142+i*.024
        front=y-.216+i*.021
        paths.append([(x-.064,z1,z) for z1 in [front]]+[(x,front-.022,z+.015),(x+.061,front,z+.022)])
        oval(clothes,name+f" · ojal {i+1}",(x+.068,front+.006,z+.026),(.010,.010,.009),iron)
    lines(clothes,name+" · cordones",paths,thread,.0041)


boot("Bota izquierda · cuero vencido",-.36,.020,.96,1.00)
boot("Bota derecha · puntera raspada",.346,.105,1.04,1.08)


head_profile=[
    (2.229,-.128,-.258,.040,.055),(2.255,-.126,-.259,.084,.086),
    (2.287,-.134,-.253,.117,.104),(2.324,-.143,-.252,.126,.126),
    (2.361,-.147,-.249,.144,.147),(2.399,-.150,-.245,.155,.161),
    (2.437,-.158,-.237,.164,.173),(2.477,-.166,-.226,.171,.179),
    (2.517,-.174,-.220,.165,.182),(2.557,-.182,-.212,.167,.180),
    (2.597,-.187,-.204,.170,.175),(2.637,-.193,-.196,.165,.162),
    (2.680,-.198,-.186,.145,.142),(2.719,-.205,-.181,.102,.102),
    (2.748,-.214,-.178,.051,.057),(2.761,-.218,-.180,.014,.014),
]
EYES=((- .251,2.553,.033,.014),(-.115,2.522,.024,.010))


def sample(profile,z):
    index=max(0,min(len(profile)-2,bisect_right([section[0] for section in profile],z)-1))
    a,b=profile[index:index+2]
    f=max(0.,min(1.,(z-a[0])/(b[0]-a[0])))
    return tuple(p+(q-p)*f for p,q in zip(a[1:],b[1:]))


def bump(x,z,cx,cz,sx,sz):
    return math.exp(-((x-cx)/sx)**2-((z-cz)/sz)**2)


def face_relief(x,z):
    depth=0.
    for i,(ex,ez,width,height) in enumerate(EYES):
        depth += (.044 if i==0 else .035)*bump(x,z,ex,ez,.046,.031)
        depth -= .055*bump(x,z,ex-.007,ez+.024,.051,.019)
        depth -= .019*bump(x,z,ex+(.018 if i else -.016),ez-.041,.062,.025)
    depth -= .065*bump(x,z,-.168,2.493,.021,.064)
    depth -= .079*bump(x,z,-.146,2.439,.032,.025)
    depth -= .024*bump(x,z,-.122,2.429,.032,.021)
    depth -= .030*bump(x,z,-.210,2.342,.060,.039)
    depth -= .025*bump(x,z,-.105,2.377,.039,.026)
    depth += .016*bump(x,z,-.164,2.356,.076,.008)
    depth -= .010*bump(x,z,-.155,2.342,.058,.014)
    return depth


def shape_face(p,a):
    front=max(0.,-math.sin(a))**3
    p.y+=front*face_relief(p.x,p.z)
    p.x+=.015*math.sin(6.8*p.z+.4)*max(0.,math.cos(a))
    return p


def on_face(x,z):
    cx,cy,rx,ry=sample(head_profile,z)
    front=math.sqrt(max(0.,1.-((x-cx)/rx)**2))
    return cy-ry*front+front**3*face_relief(x,z)


head=sculpt_skin(face_parts,"Cabeza esculpida · mandíbula desviada y nariz torcida",head_profile,shape_face)
head_material=skin.copy()
head_material.name="Rostro · manchas en cuencas, mejillas y barba"
head.data.materials[0]=head_material
pigment=head.data.color_attributes.new(name="Pigmento",type="FLOAT_COLOR",domain="POINT")
for index, vertex in enumerate(head.data.vertices):
    x,y,z=vertex.co
    cx,cy,rx,ry=sample(head_profile,z)
    front=smooth_range(0.,.076,cy-y)
    circles=sum(bump(x,z,ex,ez-.006,.054,.044) for ex,ez,_,_ in EYES)
    beard_area=bump(x,z,-.151,2.312,.095,.062)
    nostrils=bump(x,z,-.177,2.421,.009,.005)+bump(x,z,-.130,2.422,.007,.005)
    cheek=bump(x,z,-.265,2.454,.069,.065)
    shade=min(.76,front*(.39*circles+.30*beard_area+.57*nostrils))
    pigment.data[index].color=(max(.17,1.-shade-.02*cheek),
                               max(.15,1.-1.08*shade-.14*cheek),
                               max(.16,1.-.83*shade-.17*cheek),1.)
nodes=head_material.node_tree.nodes
link=head_material.node_tree.links.new
shader=nodes.get("Principled BSDF")
original_tone=shader.inputs["Base Color"].links[0].from_socket
tint=nodes.new("ShaderNodeVertexColor")
tint.layer_name="Pigmento"
blend=nodes.new("ShaderNodeMixRGB")
blend.blend_type="MULTIPLY"
blend.inputs["Fac"].default_value=1.
link(original_tone,blend.inputs[1])
link(tint.outputs["Color"],blend.inputs[2])
link(blend.outputs[0],shader.inputs["Base Color"])
for i,(x,z,width,height) in enumerate(EYES):
    size=width/.035
    eye_y=on_face(x,z)+.001
    oval(face_parts,f"Ojo {i+1} · córnea hundida",(x,eye_y,z),(width,.013,height*1.05),sclera)
    oval(face_parts,f"Ojo {i+1} · iris apagado",(x-.002,eye_y-.011,z+.0003),(.010*size,.003,.012*size),iris)
    oval(face_parts,f"Ojo {i+1} · pupila",(x-.002,eye_y-.014,z+.0004),(.0047*size,.002,.0071*size),pupil)
    for sign in (-1,1):
        path=[]
        for j in range(17):
            a=math.pi*j/16
            px=x+width*1.12*math.cos(a)
            pz=z+sign*(height if sign>0 else height*.77)*math.sin(a)+.16*(px-x)
            py=min(on_face(px,pz)-.0012,eye_y-.007+.006*abs(math.cos(a)))
            path.append((px,py,pz))
        lines(face_parts,f"Ojo {i+1} · borde {sign}",[path],lips,.0033 if sign>0 else .0024)
    brow=[]
    for j in range(24):
        fraction=rng.random()
        bx=x-width*1.30+2.60*width*fraction
        bz=z+.025+.010*math.sin(math.pi*fraction)+rng.uniform(-.006,.005)
        by=on_face(bx,bz)-.004
        brow.append([(bx,by,bz),(bx+.005,by-.004,bz+.006),(bx+.010,by+.001,bz+.008)])
    lines(face_parts,f"Ceja {i+1} · pelo irregular",brow,hair,.00091)

mouth=[]
for i in range(27):
    q=i/26
    x=-.231+.136*q
    z=2.345+.018*q+.0025*math.sin(13*q)
    mouth.append((x,on_face(x,z)-.002,z))
lines(face_parts,"Surco de la boca torcida",[mouth],skin_dark,.0026)
lipline=[(x,y-.001,z-.0038*math.sin(math.pi*i/26)) for i,(x,y,z) in enumerate(mouth)]
lines(face_parts,"Labio inferior irregular",[lipline[4:-4]],lips,.0021)

for side in (-1,1):
    x=-.168+side*.157
    z=2.44+(.012 if side<0 else -.031)
    def ear_shape(p, angle):
        dent=math.exp(-((p.x-x-side*.014)/.014)**2-((p.z-z-.008)/.022)**2)
        p.y += .016*dent*max(0.,-math.sin(angle))**2
        return p

    sculpt_skin(face_parts,f"Oreja {'izquierda' if side<0 else 'derecha'}",[
        (z-.043,x,-.221,.008,.017),(z-.025,x+side*.021,-.215,.023,.024),
        (z+.008,x+side*.023,-.207,.025,.029),(z+.038,x+side*.014,-.203,.021,.026),
        (z+.055,x+side*.001,-.205,.009,.014),
    ],ear_shape)

def scalp(angle,t,offset=0.):
    front=max(0.,-math.sin(angle))
    back=max(0.,math.sin(angle))
    edge_z=2.60+.102*front-.157*back+.017*math.sin(3*angle+.6)+.011*math.cos(9*angle)
    z=edge_z+(2.761-edge_z)*t
    x,y,rx,ry=sample(head_profile,z)
    swell=.011+.008*math.sin(math.pi*t)+offset
    return ((x+(rx+swell)*math.cos(angle)),(y+(ry+swell)*math.sin(angle)),z+.005*t)


scalp_resolution=88
scalp_rows=13
points=[scalp(TAU*i/scalp_resolution,j/(scalp_rows-1))
        for j in range(scalp_rows) for i in range(scalp_resolution)]
faces=[]
for j in range(scalp_rows-1):
    for i in range(scalp_resolution):
        before=j*scalp_resolution+i
        after=j*scalp_resolution+(i+1)%scalp_resolution
        faces.append((before,after,after+scalp_resolution,before+scalp_resolution))
faces.append(tuple(range(len(points)-scalp_resolution,len(points))))
scalp_mesh=mesh_obj(face_parts,"Pelo · nacimiento irregular y entradas",points,faces,hair)
cloud_shell(scalp_mesh,.031,.005)
for i in range(46):
    angle=TAU*i/46+rng.uniform(-.06,.04)
    steps=[]
    for j in range(7):
        f=j/6
        t=.86-f*rng.uniform(.70,.76)
        position=scalp(angle+.46*f,t,.003+.005*math.sin(math.pi*f))
        width=(.003+.009*math.sin(math.pi*f))*(1.-.27*f)
        steps.append((position,width,.52))
    tube(face_parts,f"Mecha corta peinada {i+1:02d}",steps,hair,8)
hair_regions=[]
for i in range(22):
    a=.06+(math.pi-.12)*i/21
    v=Vector((-.203+.105*math.cos(a),-.196+.108*math.sin(a),2.721-.014*rng.random()))
    lower=Vector((-.186+.153*math.cos(a),-.209+.143*math.sin(a),2.47+rng.uniform(-.071,.097)))
    mid=v.lerp(lower,.53)+Vector((.016*math.cos(a),.019*math.sin(a),.046))
    hair_regions.append(tube(face_parts,f"Mechón húmedo {i+1:02d}",[
        (v,.013,.73),(v.lerp(mid,.66),.029,.57),(mid,.024,.55),
        (mid.lerp(lower,.59),.014,.38),(lower,.001,.29)
    ],hair,11))
tufts=[]
for i in range(320):
    x=rng.uniform(-.26,-.053)
    z=rng.uniform(2.270,2.434)
    distance=abs((x+.154)/.116)
    if z>2.341 and distance<.71:
        continue
    if abs(x-sample(head_profile,z)[0])>sample(head_profile,z)[2]*.91:
        continue
    y=on_face(x,z)-.001
    tufts.append([(x,y,z),(x+.001,y-.002,z-.003),(x+.003,y-.002,z-rng.uniform(.006,.012))])
lines(face_parts,"Barba húmeda rala y desigual",tufts,hair,.00051)


def hand(side):
    large=side>0
    palm=Vector((.777,-.102,.910) if large else (-.550,-.240,1.198))
    hand_scale=1.29 if large else .87
    center=loft(face_parts,"Palma derecha que cierra el mango" if large else "Palma izquierda caída",[
        (palm.z-.080*hand_scale,palm.x+side*.006,palm.y-.006,.050*hand_scale,.038*hand_scale),
        (palm.z-.055*hand_scale,palm.x+side*.008,palm.y-.010,.064*hand_scale,.044*hand_scale),
        (palm.z+.017*hand_scale,palm.x,palm.y,.063*hand_scale,.048*hand_scale),
        (palm.z+.058*hand_scale,palm.x-side*.008,palm.y+.026,.048*hand_scale,.038*hand_scale),
        (palm.z+.084*hand_scale,palm.x-side*.012,palm.y+.037,.044*hand_scale,.035*hand_scale),
    ],skin,36,.041)
    cloud_shell(center,.055,.007)
    for i,length in enumerate((.106,.128,.117,.089)):
        root=palm+Vector(((i-1.5)*.031*hand_scale,-.015,-.062*hand_scale))
        last=root+Vector((side*.018*(i/3),-.066 if large else -.035,-length*.58 if large else -length))*hand_scale
        middle=root.lerp(last,.52)+Vector((.006,-.014,-.031 if large else -.013))*hand_scale
        tube(face_parts,f"Mano {'R' if large else 'L'} · dedo {i+1}",[
            (root,.018*hand_scale,1.14),(root.lerp(middle,.63),.0183*hand_scale,1.08),
            (middle,.014*hand_scale,1.09),(middle.lerp(last,.67),.012*hand_scale,1.08),
            (last,.006*hand_scale,1.0)
        ],skin,14)
        oval(face_parts,"Uña desgastada",(last.x,last.y-.008*hand_scale,last.z+.011*hand_scale),
             (.009*hand_scale,.003*hand_scale,.014*hand_scale),raw_nails)
    x,y,z=palm
    tube(face_parts,f"Mano {'R' if large else 'L'} · pulgar",
         [((x-side*.048,y-.007,z+.021),.022*hand_scale,1.02),
          ((x-side*.075,y-.038,z-.002),.020*hand_scale,1.08),
          ((x-side*.063,y-.068,z-.027),.016*hand_scale,1.07),
          ((x-side*.037,y-.082,z-.035),.010*hand_scale,1.)],skin,15)


hand(-1)
hand(1)


def jacket_front(x,z,tuck=0.):
    cx,cy,rx,ry=sample(jacket_profile,z)
    return cy-ry*math.sqrt(max(.04,1.-((x-cx)/rx)**2))-.010+tuck


def panel(name,outline,mat,depth=.021):
    x=sum(p[0] for p in outline)/len(outline)
    z=sum(p[1] for p in outline)/len(outline)
    vertices=[(x,jacket_front(x,z)-depth,z)]
    vertices.extend((x,jacket_front(x,z)-depth,z) for x,z in outline)
    n=len(outline)
    obj=mesh_obj(clothes,name,vertices,[(0,1+i,1+(i+1)%n) for i in range(n)],mat)
    solid=obj.modifiers.new("Canto visible de la tela","SOLIDIFY")
    solid.thickness=.010
    bevel=obj.modifiers.new("Pliegue suave del borde","BEVEL")
    bevel.width,bevel.segments=.006,2
    border=[(x,jacket_front(x,z)-depth-.002,z) for x,z in outline]
    lines(clothes,name+" · costura", [border+[border[0]]], thread,.0023)


panel("Camisa de franela asomando entre las solapas",[
    (-.194,2.270),(-.055,2.248),(.104,2.138),(.094,1.895),(.009,1.650),(-.172,1.748),(-.246,2.087)
],flannel,.016)
panel("Solapa izquierda caída",[
    (-.226,2.295),(-.328,2.203),(-.318,2.044),(-.220,1.850),(-.194,1.727),
    (-.123,1.917),(-.203,2.051),(-.143,2.187),
],coat_dark,.033)
panel("Solapa derecha doblada",[
    (-.049,2.258),(.144,2.204),(.214,2.090),(.172,1.987),(.214,1.929),
    (.089,1.814),(.058,1.965),(.108,2.033),(.034,2.116),
],coat_dark,.034)
panel("Bolsillo izquierdo fláccido",[
    (-.315,1.728),(-.175,1.719),(-.164,1.587),(-.202,1.532),(-.321,1.526),(-.345,1.619)
],patch,.021)
panel("Parche cosido en el pecho",[
    (.211,1.915),(.289,1.940),(.326,1.874),(.289,1.794),(.203,1.807),(.179,1.862),
],patch,.018)
panel("Borde roto de la chaqueta",[
    (.110,1.463),(.248,1.490),(.294,1.392),(.308,1.295),(.272,1.328),
    (.222,1.263),(.189,1.315),(.143,1.292),(.114,1.353),
],coat_dark,.023)

for i in range(5):
    z=1.443+i*.120
    x=-.052+.014*math.sin(i*.9)
    y=jacket_front(x,z)-.025
    oval(clothes,"Cierre oxidado del abrigo",(x,y,z),(.021,.010,.019),iron)
    lines(clothes,"Hilo suelto del cierre",[[(x-.007,y-.009,z-.004),(x+.008,y-.012,z+.004)]],thread,.0018)

strap=[(-.274,2.217),(-.219,2.105),(-.158,1.973),(-.073,1.828),(.017,1.676),(.118,1.495),(.196,1.372)]
panel("Correa · cuero cuarteado",strap+[ (x+.051,z+.016) for x,z in reversed(strap)],leather,.050)
panel("Pasador de hierro de la correa",[
    (-.055,1.892),(-.004,1.899),(.032,1.819),(-.026,1.805),
],iron,.066)
stitches=[]
for i in range(23):
    x=-.314+.0036*i
    z=1.723+.004*math.sin(i*.7)
    y=jacket_front(x,z)-.028
    stitches.append([(x,y,z),(x+.010,y-.001,z-.006)])
lines(clothes,"Bolsillo · puntadas irregulares",stitches,thread,.0023)
loose=[]
for i in range(31):
    angle=rng.uniform(0.,TAU)
    x=.011+.307*math.cos(angle)
    y=.022+.194*math.sin(angle)
    z=1.273+rng.uniform(-.006,.042)
    loose.append([(x,y,z),(x+.008*math.cos(angle),y+.008*math.sin(angle),z-.020),
                  (x+.011*math.cos(angle),y+.013*math.sin(angle),z-rng.uniform(.029,.062))])
lines(clothes,"Hilos rotos en el dobladillo",loose,thread,.0018)


handle=[
    ((.667,-.289,1.295),.022,.73),((.696,-.265,1.248),.029,.80),
    ((.734,-.229,1.117),.027,.79),((.774,-.195,.997),.029,.82),
    ((.804,-.178,.885),.030,.82),((.836,-.179,.767),.027,.79),
    ((.882,-.174,.604),.033,.81),((.931,-.165,.430),.035,.76),
    ((.970,-.148,.298),.038,.75),((.979,-.140,.266),.029,.78),
]
shaft=tube(axe_parts,"Hacha · mango curvo de madera ennegrecida",handle,wood,22,axe_root)
cloud_shell(shaft,.111,.007)
head_origin=Vector((.954,-.158,.381))
lengthwise=Vector((.25,.13,-.955)).normalized()
outward=Vector((.955,.047,.251)).normalized()
plane_normal=outward.cross(lengthwise).normalized()


def blade_point(u,v,n):
    return tuple(head_origin+u*outward+v*lengthwise+n*plane_normal)


def plate(name,outline,thickness,mat):
    count=len(outline)
    vertices=[blade_point(u,v,n) for n in (-thickness/2,thickness/2) for u,v in outline]
    faces=[tuple(reversed(range(count))),tuple(range(count,2*count))]
    faces.extend((i,(i+1)%count,(i+1)%count+count,i+count) for i in range(count))
    obj=mesh_obj(axe_parts,name,vertices,faces,mat,axe_root,False)
    bevel=obj.modifiers.new("Forja irregular · aristas gastadas","BEVEL")
    bevel.width,bevel.segments=.0075,3
    obj.modifiers.new("Normales ponderadas del acero","WEIGHTED_NORMAL")
    return obj


plate("Hacha · cabeza asimétrica forjada",[
    (-.135,-.069),(-.129,.070),(-.038,.092),(.029,.087),(.099,.110),
    (.178,.165),(.263,.190),(.288,.157),(.314,.094),(.316,.022),(.315,-.035),
    (.306,-.098),(.286,-.150),(.250,-.173),(.171,-.129),(.077,-.097),(-.046,-.081)
],.088,iron)
plate("Hacha · filo mate con mellas",[
    (.250,-.176),(.283,-.152),(.304,-.101),(.311,-.073),(.306,-.066),
    (.314,-.054),(.320,-.009),(.319,.042),(.311,.101),(.305,.118),(.300,.123),
    (.290,.153),(.264,.192),(.239,.185),(.260,.139),(.277,.091),(.284,.035),
    (.280,-.006),(.278,-.063),(.264,-.112),(.235,-.164),
],.046,edge)
scratches=[]
for side in (-1,1):
    for i in range(17):
        u=rng.uniform(.056,.242)
        v=rng.uniform(-.091,.096)
        scratches.append([blade_point(u,v,side*.0445),blade_point(u+.019,v+.014,side*.0445),
                          blade_point(u+.039,v+.023,side*.0445)])
lines(axe_parts,"Hacha · rayas finas de uso",scratches,edge,.00064,axe_root)

floor=material("Suelo de prueba · arcilla fría",("202727","384243","414846"),2.6,24.,.94,.16)
mesh_obj(review,"Suelo de revisión",[(-200,-200,-.009),(200,-200,-.009),(200,200,-.009),(-200,200,-.009)],
         [(0,1,2,3)],floor,None,False)


def aim(obj,position,target):
    obj.location=position
    obj.rotation_euler=(Vector(target)-obj.location).to_track_quat("-Z","Y").to_euler()


def camera(name,position,target,scale):
    obj=add(review,name,bpy.data.cameras.new(name))
    aim(obj,position,target)
    obj.data.type="ORTHO"
    obj.data.ortho_scale=scale
    return obj


def lamp(name,position,target,power,diameter,tint):
    obj=add(review,name,bpy.data.lights.new(name,"AREA"))
    aim(obj,position,target)
    obj.data.energy=power
    obj.data.shape="DISK"
    obj.data.size=diameter
    obj.data.color=tint


camera_main=camera("Cámara · Cuerpo entero",(4.1,-7.2,2.91),(.07,-.04,1.39),3.32)
camera("Cámara · Rostro",(.45,-4.92,2.86),(-.156,-.235,2.42),.91)
camera("Cámara · Perfil",(-6.4,-3.6,2.55),(.028,.015,1.37),3.30)
lamp("Luz · Lateral difusa",(-3.8,-5.3,6.0),(-.05,0,1.39),535.,4.2,(.90,.94,1.))
lamp("Luz · Recorte frío",(3.3,2.5,4.8),(.06,0,1.48),805.,3.0,(.39,.62,.91))
lamp("Luz · Reflejo bajo",(3.9,-3.0,2.26),(.4,-.05,1.28),92.,3.7,(.96,.75,.55))
scene.camera=camera_main
scene.world=bpy.data.worlds.new("Mundo · Fondo de revisión")
scene.world.use_nodes=True
world=scene.world.node_tree.nodes.get("Background")
world.inputs[0].default_value=(.12,.16,.20,1.)
world.inputs[1].default_value=.19
scene.render.engine="BLENDER_EEVEE"
scene.render.resolution_x=1024
scene.render.resolution_y=1024
scene.render.resolution_percentage=100
scene.render.image_settings.file_format="JPEG"
scene.render.image_settings.quality=94
scene.view_settings.view_transform="AgX"
scene.render.fps=24

try:
    bpy.context.view_layer.update()
    assert len([o for o in scene.objects if o.type=="MESH"]) > 60
    assert len([m for o in scene.objects for m in o.modifiers if m.type=="DISPLACE"]) >= 10
    assert all(o.parent in (None,model,axe_root) for o in scene.objects)
    bpy.data.libraries.write(str(out/"Lenador-Fase2-Maqueta.blend"),{scene},fake_user=True,compress=True)
    result=dict(file=str(out/"Lenador-Fase2-Maqueta.blend"), scene=scene.name,
                meshes=sum(o.type=="MESH" for o in scene.objects),
                control_groups=[c.name for c in scene.collection.children],
                curve_objects=sum(o.type=="CURVE" for o in scene.objects))
finally:
    window.scene=previous
