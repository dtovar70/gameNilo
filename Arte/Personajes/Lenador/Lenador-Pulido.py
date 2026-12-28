import math
import os
import random
from collections import defaultdict
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector, Matrix, Quaternion
from mathutils.bvhtree import BVHTree
from mathutils.geometry import barycentric_transform


ROOT = Path(r"\\wsl.localhost\Ubuntu\home\dtovar\game 2\Arte\Personajes\Lenador")
OUT = Path(os.environ["TEMP"]) / "Game2-Lenador-Trellis"
OUT.mkdir(exist_ok=True)
HEIGHT = 2.68
TAU = 2 * math.pi
rng = random.Random(9213)
window = bpy.context.window
original = window.scene
scene = bpy.data.scenes.new("Leñador · Acabado de TRELLIS")
window.scene = scene


def group(name):
    c = bpy.data.collections.new(name)
    scene.collection.children.link(c)
    return c


def add(collection, name, data=None, parent=None):
    obj = bpy.data.objects.new(name, data)
    collection.objects.link(obj)
    obj.parent = parent
    return obj


body_group = group("01 · Cuerpo y textura")
face_group = group("02 · Rostro, párpados y pelo")
wear_group = group("03 · Costuras y prótesis")
axe_group = group("04 · Hacha independiente")
review_group = group("05 · Vistas de revisión")
model = add(body_group, "Leñador · TRELLIS pulido")


def rgb(value):
    channels = [int(value[j:j+2], 16)/255 for j in (0,2,4)]
    return tuple(c/12.92 if c <= .04045 else ((c+.055)/1.055)**2.4 for c in channels)+(1.,)


def ease(a,b,x):
    q = max(0.,min(1.,(x-a)/(b-a)))
    return q*q*(3.-2.*q)


def mesh(collection, name, points, faces, mat=None, parent=model):
    data = bpy.data.meshes.new(name)
    data.from_pydata(points, [], faces)
    data.update()
    obj = add(collection, name, data, parent)
    if mat: data.materials.append(mat)
    for p in data.polygons: p.use_smooth = True
    return obj


def sew(collection, name, paths, material, thickness, parent=model):
    data = bpy.data.curves.new(name,"CURVE")
    data.dimensions = "3D"
    data.bevel_depth = thickness
    data.bevel_resolution = 2
    data.resolution_u = 3
    for path in paths:
        spline = data.splines.new("POLY")
        spline.points.add(len(path)-1)
        for p,v in zip(spline.points,path): p.co=(*v,1.)
    data.materials.append(material)
    return add(collection,name,data,parent)


def simple(name,tone,roughness=.78,metal=0.,texture=0.):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color=rgb(tone)
    mat.use_nodes=True
    n=mat.node_tree.nodes
    link=mat.node_tree.links.new
    bs=n.get("Principled BSDF")
    bs.inputs["Base Color"].default_value=rgb(tone)
    bs.inputs["Roughness"].default_value=roughness
    bs.inputs["Metallic"].default_value=metal
    if texture:
        coords=n.new("ShaderNodeTexCoord")
        grain=n.new("ShaderNodeTexNoise")
        grain.inputs["Scale"].default_value=94
        link(coords.outputs["Generated"],grain.inputs["Vector"])
        bump=n.new("ShaderNodeBump")
        bump.inputs["Distance"].default_value=.0004
        bump.inputs["Strength"].default_value=texture
        link(grain.outputs["Fac"],bump.inputs["Height"])
        link(bump.outputs["Normal"],bs.inputs["Normal"])
    return mat


def topo_stats(obj):
    nodes=[set() for _ in obj.data.vertices]
    incidence=defaultdict(int)
    for p in obj.data.polygons:
        for a,b in p.edge_keys:
            incidence[tuple(sorted((a,b)))]+=1
            nodes[a].add(b)
            nodes[b].add(a)
    pending=set(range(len(nodes)))
    components=[]
    while pending:
        root=pending.pop()
        queue=[root]
        total=1
        while queue:
            for idx in nodes[queue.pop()] & pending:
                pending.remove(idx)
                queue.append(idx)
                total+=1
        components.append(total)
    return (sum(k==1 for k in incidence.values()),sum(k>2 for k in incidence.values()),sorted(components,reverse=True))


def repair_touching_fans(obj):
    raw=obj.data
    positions=[v.co.copy() for v in raw.vertices]
    polys=[list(p.vertices) for p in raw.polygons]
    incidents=defaultdict(list)
    neighbors=defaultdict(set)
    for i,face in enumerate(polys):
        for a,b in zip(face,face[1:]+face[:1]):
            incidents[tuple(sorted((a,b)))].append(i)
        for j in face: neighbors[j].add(i)
    extras={v for edge,owners in incidents.items() if len(owners)>2 for v in edge}
    if not extras: return
    for vertex in extras:
        graph=defaultdict(set)
        for edge,owners in incidents.items():
            if vertex in edge and len(owners)==2:
                a,b=owners
                graph[a].add(b); graph[b].add(a)
        pending=set(neighbors[vertex])
        fans=[]
        while pending:
            root=pending.pop()
            queue=[root]
            members=[root]
            while queue:
                for adj in graph[queue.pop()] & pending:
                    pending.remove(adj)
                    queue.append(adj)
                    members.append(adj)
            fans.append(members)
        for fan in fans[1:]:
            idx=len(positions)
            positions.append(positions[vertex].copy())
            for face in fan:
                polys[face]=[idx if v==vertex else v for v in polys[face]]
    patched=bpy.data.meshes.new(raw.name)
    patched.from_pydata(positions,[],polys)
    patched.update()
    for material in raw.materials: patched.materials.append(material)
    for layer in raw.uv_layers:
        copy=patched.uv_layers.new(name=layer.name)
        for a,b in zip(copy.data,layer.data): a.uv=b.uv
    for a,b in zip(patched.polygons,raw.polygons):
        a.material_index=b.material_index
        a.use_smooth=b.use_smooth
    obj.data=patched


def clean_import(imported):
    raw=imported.data
    positions=[]
    remap={}
    indices=[]
    for v in raw.vertices:
        key=tuple(round(x,6) for x in v.co)
        if key not in remap:
            remap[key]=len(positions)
            positions.append(v.co.copy())
        indices.append(remap[key])
    polys=[[indices[i] for i in p.vertices] for p in raw.polygons]
    atlas=[tuple(raw.uv_layers.active.data[i].uv) for i in range(len(raw.loops))]
    actor=mesh(body_group, "Leñador · malla depurada",positions,polys)
    uv=actor.data.uv_layers.new(name="UV TRELLIS")
    for loop,coord in zip(uv.data,atlas): loop.uv=coord
    # Conserva la UV por esquina al separar las dos láminas coincidentes del puño.
    repair_touching_fans(actor)
    obj_stats=topo_stats(actor)
    assert len(obj_stats[2])==2 and obj_stats[:2]==(0,0), obj_stats
    return actor


def color_mix(nodes,link,a,b,factor,mode="MIX"):
    node=nodes.new("ShaderNodeMixRGB")
    node.blend_type=mode
    for index,value in enumerate((factor,a,b)):
        if isinstance(value,(float,int,tuple)):
            node.inputs[index].default_value=value
        else:
            link(value,node.inputs[index])
    return node.outputs[0]


def node_math(nodes,link,mode,*operands):
    node=nodes.new("ShaderNodeMath")
    node.operation=mode
    for slot,value in zip(node.inputs,operands):
        if isinstance(value,(float,int)): slot.default_value=value
        else: link(value,slot)
    return node.outputs[0]


def surface_material(image):
    mat=simple("Leñador · lona, piel y madera", "595547", .83)
    n=mat.node_tree.nodes
    link=mat.node_tree.links.new
    bs=n.get("Principled BSDF")
    bs.inputs["Specular IOR Level"].default_value=.28
    bs.inputs["Sheen Weight"].default_value=.09
    uv=n.new("ShaderNodeTexCoord")
    color=n.new("ShaderNodeTexImage")
    color.image=image
    color.label="Textura original de TRELLIS"
    link(uv.outputs["UV"],color.inputs["Vector"])
    mask=n.new("ShaderNodeVertexColor")
    mask.layer_name="Zonas de acabado"
    channels=n.new("ShaderNodeSeparateColor")
    link(mask.outputs["Color"],channels.inputs[0])
    low=n.new("ShaderNodeTexNoise")
    low.inputs["Scale"].default_value=10.5
    low.inputs["Detail"].default_value=3.7
    low.inputs["Roughness"].default_value=.72
    link(uv.outputs["Generated"],low.inputs["Vector"])
    fibers=n.new("ShaderNodeTexNoise")
    fibers.inputs["Scale"].default_value=223.
    fibers.inputs["Detail"].default_value=2.3
    link(uv.outputs["Generated"],fibers.inputs["Vector"])
    compressed=n.new("ShaderNodeVectorMath")
    compressed.operation="MULTIPLY"
    compressed.inputs[1].default_value=(11.,10.5,.9)
    link(uv.outputs["Generated"],compressed.inputs[0])
    grain=n.new("ShaderNodeTexNoise")
    grain.inputs["Scale"].default_value=19.
    grain.inputs["Detail"].default_value=2.4
    link(compressed.outputs[0],grain.inputs["Vector"])
    luminance=n.new("ShaderNodeRGBToBW")
    link(color.outputs["Color"],luminance.inputs[0])
    darkness=n.new("ShaderNodeMapRange")
    darkness.inputs["From Min"].default_value=.006
    darkness.inputs["From Max"].default_value=.106
    darkness.inputs["To Min"].default_value=1.
    darkness.inputs["To Max"].default_value=.015
    link(luminance.outputs[0],darkness.inputs[0])
    jacket=color_mix(n,link,rgb("343729"),rgb("696650"),low.outputs["Fac"])
    jacket=color_mix(n,link,jacket,color.outputs["Color"],.11,"ADD")
    complexion=color_mix(n,link,rgb("51413a"),rgb("9a8070"),low.outputs["Fac"])
    oak=color_mix(n,link,rgb("413225"),rgb("8a623e"),grain.outputs["Fac"])
    trousers=color_mix(n,link,rgb("222521"),rgb("474337"),low.outputs["Fac"])
    paint=color.outputs["Color"]
    for add_tone,weight in zip((jacket,complexion,oak,trousers),
                               (channels.outputs[0],channels.outputs[1],channels.outputs[2],mask.outputs["Alpha"])):
        amount=node_math(n,link,"MULTIPLY",weight,darkness.outputs[0])
        paint=color_mix(n,link,paint,add_tone,amount)
    link(paint,bs.inputs["Base Color"])
    roughness=node_math(n,link,"MULTIPLY_ADD",low.outputs["Fac"],.23,.69)
    link(roughness,bs.inputs["Roughness"])
    detail=color_mix(n,link,fibers.outputs["Fac"],grain.outputs["Fac"],channels.outputs[2])
    bump=n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value=.29
    bump.inputs["Distance"].default_value=.002
    link(detail,bump.inputs["Height"])
    link(bump.outputs["Normal"],bs.inputs["Normal"])
    return mat


def atlas_surface(obj):
    obj.data.calc_loop_triangles()
    points=[v.co.copy() for v in obj.data.vertices]
    uv=obj.data.uv_layers.active
    triangles=[tuple(t.vertices) for t in obj.data.loop_triangles]
    mapped=[tuple(Vector((*uv.data[j].uv,0.)) for j in t.loops) for t in obj.data.loop_triangles]
    bvh=BVHTree.FromPolygons(points,triangles,all_triangles=True)
    return bvh,points,triangles,mapped


def shade_finger_cuts(obj, atlas):
    bvh,points,triangles,mapped=atlas
    uv=obj.data.uv_layers.active
    count=0
    vertex_uv={}
    for poly in obj.data.polygons:
        material=obj.data.materials[poly.material_index]
        if not material or not material.name.startswith("Piel entre los dedos"):
            continue
        for j in poly.loop_indices:
            index=obj.data.loops[j].vertex_index
            if index not in vertex_uv:
                closest,_,triangle,_=bvh.find_nearest(obj.data.vertices[index].co)
                a,b,c=triangles[triangle]
                value=barycentric_transform(closest,points[a],points[b],points[c],*mapped[triangle])
                vertex_uv[index]=value.xy
            uv.data[j].uv=vertex_uv[index]
        poly.material_index=0
        count+=1
    return count


def color_masks(obj):
    previous=obj.data.color_attributes.get("Zonas de acabado")
    if previous: obj.data.color_attributes.remove(previous)
    mask=obj.data.color_attributes.new(name="Zonas de acabado",type="FLOAT_COLOR",domain="POINT")
    for vertex in obj.data.vertices:
        x,y,z=vertex.co
        side=abs(x)
        back=ease(-.006,.145,y)
        head=ease(.239,.310,z)*(1-ease(.072,.113,side))*(1-ease(.117,.199,y))
        hand=ease(.220,.329,side)*(1-ease(.037,.094,z))*ease(-.285,-.188,z)
        skin=head*.82*ease(-.118,.055,y)+hand*(.44+.43*ease(-.121,.055,y))
        coat=back*ease(-.164,-.071,z)*(1-min(1.,head+hand))*.94
        straps=max(1-ease(.010,.023,abs(z-zi)) for zi in (-.302,-.399))
        wood=ease(.007,.104,y)*ease(.310,.373,-z)*ease(.024,.097,-x)*.94*(1-.78*straps)
        pants=back*(1-ease(-.218,-.098,z))*(1-wood)*.91
        mask.data[vertex.index].color=(coat,min(1.,skin),wood,pants)


def cut_profile(name, side, sections):
    coords=[]
    around=32
    for z,y,width in sections:
        for j in range(around):
            angle=TAU*j/around
            x=side*(.344+.091*math.cos(angle))
            py=y+width*math.sin(angle)+(abs(x)-.344)*.14
            coords.append((x,py,z))
    faces=[tuple(range(around-1,-1,-1))]
    for i in range(len(sections)-1):
        for j in range(around):
            k=(j+1)%around
            faces.append((i*around+j,i*around+k,(i+1)*around+k,(i+1)*around+j))
    faces.append(tuple((len(sections)-1)*around+j for j in range(around)))
    cutter=mesh(body_group,name,coords,faces,None)
    if side<0:
        bm=bmesh.new()
        bm.from_mesh(cutter.data)
        bmesh.ops.reverse_faces(bm,faces=list(bm.faces))
        bm.to_mesh(cutter.data)
        bm.free()
    return cutter


def separate(actor, name, side, sections):
    backup=actor.data.copy()
    operand=cut_profile(name,side,sections)
    operand.data.materials.append(actor.data.materials[1])
    mod=actor.modifiers.new(name,"BOOLEAN")
    mod.operation="DIFFERENCE"
    mod.solver="EXACT"
    mod.material_mode="TRANSFER"
    mod.object=operand
    bpy.context.view_layer.objects.active=actor
    actor.select_set(True)
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(operand,do_unlink=True)
    repair_touching_fans(actor)
    stats=topo_stats(actor)
    if len(stats[2])!=2 or stats[:2]!=(0,0) or sum(stats[2]) < .94*len(backup.vertices) or len(actor.data.vertices)==len(backup.vertices):
        actor.data=backup
        return (name,False,stats)
    bpy.data.meshes.remove(backup)
    return (name,True,stats)


def refine(actor):
    bm=bmesh.new()
    bm.from_mesh(actor.data)
    # Una pasada local conserva bordes de botas, cuello y la silueta de los dedos.
    for _ in range(2):
        changes={}
        for vertex in bm.verts:
            p=vertex.co
            around=[edge.other_vert(vertex).co for edge in vertex.link_edges]
            if not around or not vertex.is_manifold: continue
            mean=sum(around,Vector())/len(around)
            difference=mean-p
            head=ease(.255,.386,p.z)*(1-ease(.07,.16,abs(p.x)))
            hand=ease(.25,.36,abs(p.x))*(1-ease(-.102,.015,p.z))
            factor=.115+.125*head-.05*hand
            if difference.length>.011: difference.normalize();difference*=.011
            changes[vertex]=p+difference*factor
        for v,p in changes.items(): v.co=p
    for f in bm.faces: f.smooth=True
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bm.to_mesh(actor.data)
    bm.free()
    layer=actor.data.attributes.new("crease_edge","FLOAT","EDGE")
    lookup=defaultdict(list)
    for face in actor.data.polygons:
        for edge in face.edge_keys: lookup[tuple(sorted(edge))].append(face.normal)
    for edge,entry in zip(actor.data.edges,layer.data):
        k=tuple(sorted(edge.vertices))
        normals=lookup.get(k,[])
        if len(normals)!=2: continue
        center=sum((actor.data.vertices[i].co for i in edge.vertices),Vector())*.5
        if abs(center.x)<.10 and center.z>.265: continue
        angle=normals[0].angle(normals[1],0)
        edge_zone=.35 if center.z<-.285 or abs(center.x)<.277 else .13
        entry.value=ease(.71,1.36,angle)*edge_zone
    sub=actor.modifiers.new("Suavizado editable · conserva los pliegues","SUBSURF")
    sub.levels=1
    sub.render_levels=1
    sub.uv_smooth="PRESERVE_BOUNDARIES"
    return sub


def organic_finish(actor, tree):
    skin=simple("Párpados · piel curtida", "67453f", .80, texture=.15)
    crease=simple("Pliegues de párpados · sombra seca","524038",.88)
    eye=simple("Ojos · ámbar apagado y esclerótica mate", "7c7161", .46)
    nt=eye.node_tree
    tone=nt.nodes.new("ShaderNodeVertexColor")
    tone.layer_name="Pigmento ocular"
    nt.links.new(tone.outputs["Color"],nt.nodes.get("Principled BSDF").inputs["Base Color"])
    hair=simple("Vello gris ceniza · barba y sienes","51443e",.92)
    hair_light=simple("Canas dispersas","928578",.85)

    def front(x,z):
        p,_,_,_=tree.ray_cast(Vector((x,-.81,z)),Vector((0,1,0)),1.18)
        assert p is not None,(x,z)
        return p.y

    for side,cx,cz,radius,high,low,tilt in (
        ("derecho",-.0360,.3910,.0150,.0015,.0031,-.13),
        ("izquierdo",.0324,.3885,.0133,.0011,.0028,.080),
    ):
        rows,cols=8,28
        y0=front(cx,cz)
        vertices,polys,paint=[],[],[]
        for row in range(rows+1):
            v=row/rows
            for j in range(cols+1):
                u=2*j/cols-1
                lid=max(.036,math.sqrt(max(0,1-u*u)))
                x=cx+radius*u
                z=cz+tilt*radius*u+(-low+(high+low)*v)*lid
                y=min(y0-.0009*lid,front(x,z)-.00062)
                vertices.append((x,y,z))
                distance=math.hypot(x-cx+.0011,(z-cz-.00015)*1.02)
                base=Vector(rgb("7e7064")[:3])
                hazel=Vector(rgb("574b36")[:3])
                pupil=Vector(rgb("221d17")[:3])
                shade=Vector(rgb("79605a")[:3])
                pigment=base.lerp(hazel,1-ease(.0037,.0057,distance))
                pigment=pigment.lerp(pupil,1-ease(.0013,.0026,distance))
                pigment=pigment.lerp(shade,.29*abs(u)**3)
                paint.append((*pigment*(1-.43*v),1.))
        for k in range(rows):
            for j in range(cols):
                a=k*(cols+1)+j
                polys.append((a,a+1,a+cols+2,a+cols+1))
        eyeball=mesh(face_group,"Ojo "+side+" · iris bajo el párpado",vertices,polys,eye)
        attr=eyeball.data.color_attributes.new(name="Pigmento ocular",type="FLOAT_COLOR",domain="POINT")
        for sample,color in zip(attr.data,paint): sample.color=color
        edge=vertices[-(cols+1):]
        strips=[]
        for i,(x,y,z) in enumerate(edge):
            taper=math.sin(math.pi*i/cols)**.57
            outside=z+.00055+.00168*taper
            strips.extend([(x,y-.0004*taper,z),(x,front(x,outside)-.00025,outside)])
        faces=[(j*2,j*2+2,j*2+3,j*2+1) for j in range(cols)]
        mesh(face_group,"Párpado superior "+side,strips,faces,skin)
        upper=[(x,min(y-.00025,front(x,z)-.0004),z+.00075) for x,y,z in edge[3:-3]]
        sew(face_group,"Pliegue superior · "+side,[upper],crease,.00034)
    paths,gray=[],[]
    for j in range(157):
        x=rng.uniform(-.057,.063)
        z=rng.uniform(.284,.3425)
        if abs(x)<.025 and z>.315: continue
        if abs(x-.005)*(1.65 if z<.29 else 1.)>.056: continue
        y=front(x,z)
        if y>-.101: continue
        length=rng.uniform(.0013,.0038)
        paths.append([(x,y-.00008,z),(x+.00017,y-.00060,z-length*.48),
                      (x+.00042,y-.00063,z-length)])
    for i in range(104):
        x=rng.uniform(-.068,.073)
        y=rng.uniform(-.129,-.023)
        p,normal,_,_=tree.ray_cast(Vector((x,y,.65)),Vector((0,0,-1)),.29)
        if p is None or p.z<.458 or p.z>.506: continue
        if abs(x-.003)<.037 and y<-.077: continue
        length=rng.uniform(.004,.011)
        q=p+normal*.00005
        d=Vector((.21 if x>0 else -.39,.91,.16)).normalized()
        line=[tuple(q),tuple(q+d*.43*length+normal*.0019),
              tuple(q+d*length+normal*rng.uniform(.0005,.0018))]
        (gray if i%6==1 else paths).append(line)
    sew(face_group,"Barba irregular y pelo húmedo muy corto",paths,hair,.00029)
    sew(face_group,"Canas aisladas en las sienes",gray,hair_light,.00025)


def worn_details(tree):
    def project(x,z,back):
        p,_,_,_=tree.ray_cast(Vector((x,.72 if back else -.72,z)),
                             Vector((0,-1 if back else 1,0)),1.17)
        return p.y if p is not None else None
    thread=simple("Hilo mate de lona","88806a",.90)
    seam=simple("Costura vieja del abrigo","4c4b39",.91,texture=.16)
    cloth=simple("Parche trasero · arpillera húmeda","665944",.94,texture=.42)
    leather=simple("Correas de prótesis · cuero viejo","4a3326",.85,texture=.30)
    iron=simple("Remaches de prótesis · hierro ennegrecido","696255",.54,.40,texture=.28)

    line=[]
    for j in range(58):
        z=-.099+.40*j/57
        x=.013+.026*math.sin(5.3*z)-.006*math.sin(19*z)
        y=project(x,z,True)
        if y is not None: line.append((x,y+.00075,z))
    sew(wear_group,"Costura central de la espalda",[line],seam,.00085)
    for px,pz,sx,sz,rotation in ((-.071,.188,.035,.029,-.38),(.108,.035,.031,.043,.15)):
        samples=10
        vertices=[]
        for j in range(samples+1):
            for k in range(samples+1):
                v,u=2*j/samples-1,2*k/samples-1
                dx=u*sx*(1+.08*math.sin(9*v))
                dz=v*sz*(1+.065*math.sin(12*u))
                x=px+dx*math.cos(rotation)-dz*math.sin(rotation)
                z=pz+dx*math.sin(rotation)+dz*math.cos(rotation)
                y=project(x,z,True)
                assert y is not None
                vertices.append((x,y+.0012,z))
        faces=[]
        for j in range(samples):
            for k in range(samples):
                a=j*(samples+1)+k
                faces.append((a,a+samples+1,a+samples+2,a+1))
        patch=mesh(wear_group,"Parche posterior con borde deshilachado",vertices,faces,cloth)
        thick=patch.modifiers.new("Grosor de la sarga", "SOLIDIFY")
        thick.thickness=.00072
        stitches=[]
        for boundary in (vertices[:samples+1],vertices[-(samples+1):],vertices[::samples+1],vertices[samples::samples+1]):
            for i in range(1,len(boundary)-1):
                q=Vector(boundary[i])
                tangent=(Vector(boundary[i+1])-Vector(boundary[i-1])).normalized()
                cross=Vector((tangent.z,0,-tangent.x))
                stitches.append([tuple(q-.0010*cross+Vector((0,.0012,0))),
                                 tuple(q+.0013*cross+.0009*tangent+Vector((0,.0013,0)))])
        sew(wear_group,"Puntadas irregulares de los parches",stitches,thread,.00037)

    for j,(z,center) in enumerate(((-.294,-.130),(-.400,-.128)),1):
        outlines=[]
        for offset in (-.008,.007):
            line=[]
            for k in range(19):
                x=center-.029+.058*k/18
                zz=z+offset+.0028*math.sin(4*k/18)
                y=project(x,zz,False)
                if y is not None and -.005<y<.145: line.append((x,y-.0013,zz))
            if len(line)>3: outlines.append(line)
        sew(wear_group,f"Prótesis · bordes de la correa {j}",outlines,leather,.00115)
        rivets=[]
        for x in (center-.018,center+.021):
            y=project(x,z-.0006,False)
            if y is None or y<-.005 or y>.145: continue
            for i in range(13):
                a=i*TAU/12
                rivets.append((x+.0026*math.cos(a),y-.002,z+.0023*math.sin(a)))
            mesh(wear_group,f"Prótesis · remache de la correa {j}",
                 rivets,[(0,i,i+1) for i in range(1,12)],iron)
            rivets=[]


def anchor_strap(actor):
    data=actor.data
    graph=[set() for _ in data.vertices]
    for edge in data.edges:
        a,b=edge.vertices
        graph[a].add(b)
        graph[b].add(a)
    pending=set(range(len(graph)))
    islands=[]
    while pending:
        root=pending.pop()
        island=[root]
        queue=[root]
        while queue:
            for adjacent in graph[queue.pop()] & pending:
                pending.remove(adjacent)
                queue.append(adjacent)
                island.append(adjacent)
        islands.append(island)
    strap=min(islands,key=len)
    assert len(strap)==31,"No se reconoció el cordón original de la prótesis."
    loose=set(strap)
    mesh_shell=BVHTree.FromPolygons([v.co.copy() for v in data.vertices],
                                  [tuple(p.vertices) for p in data.polygons if p.vertices[0] not in loose])
    tip=max((data.vertices[i].co.copy() for i in strap),key=lambda v:v.z)
    probe=Vector((tip.x-.008,-.70,-.292))
    hit,_,_,_=mesh_shell.ray_cast(probe,Vector((0,1,0)),1.2)
    assert hit is not None and .004<hit.y<.14,"No se encontró la cara exterior de la correa."
    seated=hit+Vector((0,.0021,0))
    offset=seated-tip
    for i in strap:
        data.vertices[i].co+=offset
    data.update()
    return tuple(round(v,4) for v in seated)


def place_axe():
    file=ROOT/"Lenador-Fase2.blend"
    with bpy.data.libraries.load(str(file),link=False) as (available, take):
        names=[n for n in available.objects if n=="Hacha del leñador" or n.startswith("Hacha ·")]
        assert len(names)>=4,names
        take.objects=names
    for obj in take.objects: axe_group.objects.link(obj)
    root=next(obj for obj in take.objects if obj.name.startswith("Hacha del leñador"))
    source=Vector((-.268,-.146,.952)).normalized()
    target=Vector((.130,.569,.812)).normalized()
    turn=source.rotation_difference(target)
    a=turn@Vector((1,0,0))
    a=(a-target*target.dot(a)).normalized()
    visible=Vector((-1,0,0))
    visible=(visible-target*target.dot(visible)).normalized()
    twist=math.atan2(target.dot(a.cross(visible)),a.dot(visible))
    orientation=Quaternion(target,twist)@turn
    grip=Vector((-.298*HEIGHT,-.079*HEIGHT,(-.135+.50)*HEIGHT))
    root.parent=None
    root.matrix_world=Matrix.Translation(grip)@orientation.to_matrix().to_4x4()@Matrix.Scale(.95,4)@Matrix.Translation(-Vector((.795,-.178,.925)))
    root.name="Hacha · colocada para revisar el agarre"
    return root


def aim(obj,position,target):
    obj.location=position
    obj.rotation_euler=(Vector(target)-obj.location).to_track_quat("-Z","Y").to_euler()


def setup_review():
    plane=mesh(review_group,"Suelo neutro de revisión",[(-200,-200,-.007),(200,-200,-.007),
        (200,200,-.007),(-200,200,-.007)],[(0,1,2,3)],simple("Suelo mate de revisión","303638"),None)
    plane.data.polygons[0].use_smooth=False
    def frame(name,pos,focus,scale):
        obj=add(review_group,name,bpy.data.cameras.new(name))
        aim(obj,pos,focus)
        obj.data.type="ORTHO"
        obj.data.ortho_scale=scale
        return obj
    frame("Trellis · Con hacha",(-4.7,-7.4,2.72),(-.135,0,1.35),3.16)
    frame("Trellis · Cuerpo",(1.52,-7.65,2.5),(.013,0,1.35),3.08)
    frame("Trellis · Espalda",(1.44,7.5,2.54),(0,.03,1.35),3.07)
    frame("Trellis · Rostro",(.18,-6,2.315),(.005,-.31,2.294),.82)
    frame("Trellis · Dedos",(-5,-1.95,1.10),(-.89,-.15,.899),.72)
    frame("Trellis · Prótesis",(-1,-5,.58),(-.38,.215,.30),.91)
    scene.camera=scene.objects["Trellis · Con hacha"]
    def light(name,pos,look,power,size,color_value):
        obj=add(review_group,name,bpy.data.lights.new(name,"AREA"))
        aim(obj,pos,look)
        obj.data.energy=power
        obj.data.size=size
        obj.data.color=color_value
    light("Principal suave",(-3.7,-5.2,5.4),(0,0,1.49),590.,4.4,(.98,.93,.86))
    light("Relleno de recorte",(3.9,1.6,5.4),(0,0,1.5),610.,3.3,(.56,.72,1.0))
    light("Rebote frontal",(3.2,-4.2,2.1),(0,-.23,1.72),120.,3.5,(.91,.92,1.0))
    light("Rebote de espalda",(-2.0,4.7,3.8),(0,.2,1.48),225.,4.15,(.89,.85,.74))
    scene.world=bpy.data.worlds.new("Fondo · revisión de materiales")
    scene.world.use_nodes=True
    world=scene.world.node_tree.nodes.get("Background")
    world.inputs["Color"].default_value=(.19,.23,.27,1.)
    world.inputs["Strength"].default_value=.29
    scene.render.engine="BLENDER_EEVEE"
    scene.render.resolution_x=980
    scene.render.resolution_y=980
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format="JPEG"
    scene.render.image_settings.quality=94
    scene.view_settings.view_transform="AgX"


try:
    bpy.ops.import_scene.gltf(filepath=str(ROOT/"glb"/"lenador_trellis.glb"))
    selected_source=[obj for obj in scene.objects if obj.type=="MESH" and obj.parent!=model]
    assert len(selected_source)==1
    imported=selected_source[0]
    assert len(imported.data.polygons)==16368
    source_mat=imported.data.materials[0]
    image=next(node.image for node in source_mat.node_tree.nodes if node.type=="TEX_IMAGE" and node.image)
    image.name="Leñador · atlas original TRELLIS"
    if not image.packed_file: image.pack()
    actor=clean_import(imported)
    atlas=atlas_surface(actor)
    collection_import=[obj for obj in scene.objects if obj not in (actor,model)]
    for obj in collection_import:
        bpy.data.objects.remove(obj,do_unlink=True)
    actor.data.materials.append(surface_material(image))
    actor.data.materials.append(simple("Piel entre los dedos","79594a",.81,texture=.33))
    cuts=[
        ("Mano derecha · índice", -1, [(-.259,-.098,.003),(-.231,-.096,.0056),(-.212,-.096,.0039),(-.182,-.095,.0032),(-.164,-.097,.0031),(-.149,-.095,.00055)]),
        ("Mano derecha · medio", -1, [(-.264,-.073,.00198),(-.234,-.070,.00330),(-.216,-.074,.002772),(-.186,-.075,.00198),(-.16425,-.075,.001848),(-.157,-.078,.000297)]),
        ("Mano derecha · anular", -1, [(-.260,-.020,.003),(-.225,-.019,.0042),(-.200,-.021,.0035),(-.173,-.023,.0031),(-.151,-.024,.00045)]),
        ("Mano izquierda · medio", 1, [(-.254,-.060,.0028),(-.232,-.057,.0040),(-.199,-.061,.0038),(-.174,-.064,.0025),(-.150,-.067,.00048)]),
        ("Mano izquierda · anular", 1, [(-.246,-.024,.0026),(-.212,-.022,.0034),(-.182,-.021,.0035),(-.160,-.022,.00048)]),
    ]
    cut_reports=[separate(actor,*cut) for cut in cuts]
    refine(actor)
    anchor_strap(actor)
    cut_faces=shade_finger_cuts(actor,atlas)
    color_masks(actor)
    bpy.context.view_layer.update()
    tree=BVHTree.FromObject(actor,bpy.context.evaluated_depsgraph_get())
    organic_finish(actor,tree)
    worn_details(tree)
    model.scale=(HEIGHT,)*3
    model.location.z=.5*HEIGHT
    place_axe()
    setup_review()
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active=actor
    actor.select_set(True)
    stats=topo_stats(actor)
    assert stats[:2] == (0,0) and image.packed_file is not None
    bpy.data.libraries.write(str(OUT/"Lenador-Trellis-Maqueta.blend"),{scene},fake_user=True,compress=True)
    result=dict(file=str(OUT/"Lenador-Trellis-Maqueta.blend"),mesh=actor.name,
                vertices=len(actor.data.vertices),faces=len(actor.data.polygons),topology=stats,
                joints=cut_reports,texture=list(image.size),retouched_faces=cut_faces,scene=scene.name)
finally:
    window.scene=original
