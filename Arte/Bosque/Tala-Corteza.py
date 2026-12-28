"""Corteza, raíces, heridas y vista editable del árbol de tala."""
import math
import random

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np

TAU = math.tau


def smooth(a, b, x):
    x = min(1., max(0., (x-a)/(b-a)))
    return x*x*(3.-2.*x)


def interp(keys, x):
    for (a, v), (b, w) in zip(keys, keys[1:]):
        if x <= b:
            q = max(0., min(1., (x-a)/(b-a)))
            return v+(w-v)*q
    return keys[-1][1]


def bark_atlas(output):
    """Bitmap periódico con surcos longitudinales interrumpidos y relieve de corteza."""
    rng = np.random.default_rng(14213)
    size = 1024
    y, x = np.mgrid[0:size, 0:size].astype(np.float32)/size

    def grain(px, py, columns, rows):
        grid = rng.random((rows,columns),dtype=np.float32)
        ix, iy = px*columns, py*rows
        nx, ny = np.floor(ix).astype(int), np.floor(iy).astype(int)
        tx, ty = ix-nx, iy-ny
        tx, ty = tx*tx*(3-2*tx), ty*ty*(3-2*ty)
        left = grid[ny%rows,nx%columns]*(1-ty)+grid[(ny+1)%rows,nx%columns]*ty
        right = grid[ny%rows,(nx+1)%columns]*(1-ty)+grid[(ny+1)%rows,(nx+1)%columns]*ty
        return left*(1-tx)+right*tx

    drift = grain(x,y,8,4)
    curved = x+.044*(drift-.5)+.005*np.sin(TAU*y*2)
    ridge = grain(curved,y,38,7)
    breakup = grain(curved,y,75,21)
    splits = np.clip((.465-(ridge*.73+breakup*.27))*8.0,0,1)
    pits = grain(curved,y,150,56)
    pores = grain(curved,y,309,164)
    height = (1-splits)*.54+ridge*.25+pits*.135+pores*.045
    patch = grain(x,y,17,15)
    tone = .50+.42*ridge+.16*pits+.12*pores-.34*splits
    clay = np.array((.355,.279,.218),dtype=np.float32)
    rgb = np.clip(tone[...,None]*clay,0,1)
    wet = np.clip((patch-.58)*.30,0,.10)[...,None]
    rgb = rgb*(1-wet)+wet*np.array((.115,.129,.091))
    dx = (np.roll(height,-1,axis=1)-np.roll(height,1,axis=1))*5.4
    dy = (np.roll(height,-1,axis=0)-np.roll(height,1,axis=0))*5.4
    unit = np.sqrt(dx*dx+dy*dy+1.0)
    normal = np.stack((.5-.5*dx/unit,.5-.5*dy/unit,.5+.5/unit),axis=2)

    textures = []
    # El PNG del atlas conserva valores sRGB; el mapa tangente guarda datos lineales.
    for name, pixels, color_space in (("TalaCorteza",rgb,"sRGB"),("TalaNormal",normal,"Non-Color")):
        image = bpy.data.images.new(name,size,size,alpha=False)
        image.colorspace_settings.name = color_space
        buffer = np.ones((size,size,4),dtype=np.float32)
        buffer[:,:,:3] = pixels
        image.pixels.foreach_set(buffer.ravel())
        image.filepath_raw = str(output/(name+".png"))
        image.file_format = "PNG"
        image.save()
        image.pack()
        textures.append(image)
    return textures


def bark_material(output):
    base, normal = bark_atlas(output)
    material = bpy.data.materials.new("TalaCorteza")
    material.diffuse_color = (.098,.068,.046,1.)
    material.use_nodes = True
    tree = material.node_tree
    shader = tree.nodes.get("Principled BSDF")
    shader.inputs["Roughness"].default_value = .83
    shader.inputs["Specular IOR Level"].default_value = .23
    color = tree.nodes.new("ShaderNodeTexImage")
    color.image = base
    n_image = tree.nodes.new("ShaderNodeTexImage")
    n_image.image = normal
    normal_map = tree.nodes.new("ShaderNodeNormalMap")
    normal_map.inputs["Strength"].default_value = .72
    tree.links.new(color.outputs["Color"],shader.inputs["Base Color"])
    tree.links.new(n_image.outputs["Color"],normal_map.inputs["Color"])
    tree.links.new(normal_map.outputs["Normal"],shader.inputs["Normal"])
    return material


def ring_geometry(name, rows, u_scale, v_coords):
    count = len(rows[0])
    vertices = [v for row in rows for v in row]
    faces = []
    tex = []
    for j in range(len(rows)-1):
        for i in range(count):
            left,right = i/count*u_scale,(i+1)/count*u_scale
            k = (i+1)%count
            faces.append((j*count+i,j*count+k,(j+1)*count+k,(j+1)*count+i))
            tex.append(((left,v_coords[j]),(right,v_coords[j]),(right,v_coords[j+1]),(left,v_coords[j+1])))
    faces.extend((tuple(reversed(range(count))),tuple(range(len(vertices)-count,len(vertices)))))
    tex.extend([tuple((.5+.34*math.cos(TAU*i/count),.5+.34*math.sin(TAU*i/count))
                      for i in range(count))]*2)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices,[],faces)
    mesh.update()
    uvs = mesh.uv_layers.new(name="Corteza")
    for p in mesh.polygons:
        p.use_smooth = len(p.vertices)==4
        for loop, coord in zip(p.loop_indices,tex[p.index]):
            uvs.data[loop].uv = coord
    return mesh


def main_stem(original, transform):
    inv = transform.inverted()
    heights = sorted(set([-.23, -.10, 0., .085, .17, .26, .36, .47, .59, .71, .86, 1.02, 1.17, 1.32,
        *(1.43+i*.029 for i in range(23)), 2.20, 2.38, 2.65, 2.95, 3.32, 3.70,
        *(4.+i*.275 for i in range(22))]))
    flares = ((.18,.46),(.91,.51),(1.82,.54),(2.66,.44),(3.46,.50),(4.40,.66),(5.45,.59))
    rows=[]
    for z in heights:
        row=[]
        for i in range(112):
            a=TAU*i/112
            ripple = .026*math.sin(13*a+z*.74)+.014*math.sin(27.*a-z*.51)+.049*math.sin(4.*a+z*.64)
            # Encajes anchos en la base que se pierden en la fibra del tronco.
            width = .17+.07*math.exp(-z*z)
            buttress = sum(r*math.exp(-(math.atan2(math.sin(a-p),math.cos(a-p))/width)**2)
                           for p,r in flares) * (1-smooth(-.13,1.33,z))
            wide = interp(((-.25,1.15),(.15,.89),(.80,.74),(2.15,.69),(4.8,.52),(7.3,.37),(10.,.11)),z)
            deep = interp(((-.25,1.30),(.31,1.16),(1.27,1.04),(2.25,.98),(4.5,.76),(8.,.46),(10.,.11)),z)
            cx = -.965+.28*smooth(2.05,9.8,z)+.054*math.sin(z*1.2)
            cy = -3.16-.38*smooth(2.1,8.65,z)+.065*math.sin(z*1.12)
            x = cx + math.cos(a)*(wide+ripple+buttress)
            y = cy + math.sin(a)*(deep+ripple+buttress)
            if math.sin(a) > .48 and 1.16 < z < 2.30:
                point,*_ = original.ray_cast(Vector((x,-.5,z)),Vector((0.,-1.,0.)),3.)
                if point:
                    weight = smooth(1.16,1.48,z)*(1-smooth(1.98,2.26,z))
                    weight *= smooth(-1.32,-1.08,x)*(1-smooth(-.71,-.55,x))
                    y = y+(point.y-y)*weight
            row.append(inv@Vector((x,y,z)))
        rows.append(row)
    return ring_geometry("Tronco unido a las raíces",rows,3.75,[z/1.83 for z in heights]),flares


def root_ends(scene, trunk, flares, material):
    rng = random.Random(9281)
    inv = trunk.matrix_world.inverted()
    out=[]
    for index,(a,weight) in enumerate(flares):
        extent = rng.uniform(1.95,2.96)
        rows=[]
        for i in range(29):
            t=i/28.
            angle=a+.18*math.sin(t*1.8+index*.6)*t
            radial=Vector((math.cos(angle),math.sin(angle),0.))
            across=Vector((-radial.y,radial.x,0.))
            p=Vector((-.965,-3.16,.27))+radial*(.60+extent*t**1.16)
            p.z = -.14 + (.47+weight*.40)*(1-t)**2.25 + .044*math.sin(t*TAU+index)*math.sin(math.pi*t)
            width=(.32+weight*.35)*(1-t)**.98+.008
            height = (.35+weight*.29)*(1-t)**1.59 + .009
            row=[]
            for k in range(20):
                q=TAU*k/20
                surface = 1.+ .067*math.sin(q*5+2.6*t)+.058*math.sin(q*9-1.7*t)
                row.append(inv@(p+across*math.cos(q)*width*surface+Vector((0.,0.,math.sin(q)*height*surface))))
            rows.append(row)
        root=bpy.data.objects.new(f"Tala_Raiz_{index+1:02}",ring_geometry("Fibra de raíz",rows,1.12,
                            [i/28.*extent/1.54 for i in range(29)]))
        scene.collection.objects.link(root)
        root.parent=trunk
        root.data.materials.append(material)
        out.append(root)
    return out


def axe_scars(scene, trunk, contacts):
    graph = BVHTree.FromPolygons([trunk.matrix_world@v.co for v in trunk.data.vertices],
                                 [tuple(p.vertices) for p in trunk.data.polygons])
    inv=trunk.matrix_world.inverted()
    vertices, faces = [], []
    rng=random.Random(173)
    for mark in (contacts[0],contacts[1]):
        origin=mark.location
        for i in range(5):
            length = rng.uniform(.055,.16)
            ox=origin.x+rng.uniform(-.082,.091)
            oz=origin.z+rng.uniform(-.083,.051)
            shape=((-length,.012),(-.031,-.017),(length,-.010),(.031,.031),(-.029,.041))
            patch=[]
            for x,z in shape:
                hit, n, _, _=graph.ray_cast(Vector((ox+x,-.6,oz+z+x*.13)),Vector((0.,-1.,0.)),3.)
                if hit:
                    patch.append(inv@(hit+n*.008))
            if len(patch)==len(shape):
                idx=len(vertices)
                vertices.extend(patch)
                # Al proyectarse sobre la corteza, la marca deja de ser plana.
                faces.extend((idx+a,idx+b,idx+c) for a,b,c in ((0,1,4),(1,2,3),(1,3,4)))
    data=bpy.data.meshes.new("Cortes rasgados del hacha")
    data.from_pydata(vertices,[],faces)
    data.update()
    wound=bpy.data.objects.new("Tala_MaderaExpuesta",data)
    scene.collection.objects.link(wound)
    wound.parent=trunk
    material=bpy.data.materials.new("Madera húmeda en los cortes")
    material.diffuse_color=(.165,.089,.042,1.)
    data.materials.append(material)
    return wound


def create_tree(scene, trunk, contacts, blade, scenery, output):
    old_world = trunk.matrix_world.copy()
    original=BVHTree.FromPolygons([old_world@v.co for v in trunk.data.vertices],
                                  [tuple(p.vertices) for p in trunk.data.polygons])
    children=scenery["enlarge_tala"](scene,trunk)
    branches=[]
    for obj in children:
        if obj.name.startswith("Tala_Raiz_"):
            bpy.data.objects.remove(obj,do_unlink=True)
        else:
            branches.append(obj)
    trunk.data, flares = main_stem(original,old_world)
    bark=bark_material(output)
    trunk.data.materials.append(bark)
    new_roots=root_ends(scene,trunk,flares,bark)
    wound=axe_scars(scene,trunk,contacts)
    wound.data.update()
    # Reubicar los emisores en la corteza final y comprobar el contacto del filo.
    tree=BVHTree.FromPolygons([old_world@v.co for v in trunk.data.vertices],
                              [tuple(p.vertices) for p in trunk.data.polygons])
    direction=Vector((-.205,-.979,0)).normalized()
    for frame, marker in zip((20,52,74),contacts):
        scene.frame_set(frame)
        candidates=[]
        for v in blade.data.vertices:
            p=blade.matrix_world@v.co
            target,_,_,d=tree.ray_cast(p-direction*.28,direction,.38)
            if d is not None:
                candidates.append((.28-d,target))
        depth,point=max(candidates,key=lambda item:item[0])
        assert .005<depth<.065,(frame,depth)
        marker.location=point
        print("Tala verificada",frame,round(depth*1000,1),"mm")
    return branches+new_roots+[wound]


def save_tree_view(scene, trunk, tree_objects, path):
    collection=bpy.data.collections.new("Árbol del leñador")
    scene.collection.children.link(collection)
    for obj in [trunk,*tree_objects]:
        collection.objects.link(obj)
        for old in list(obj.users_collection):
            if old!=collection:
                old.objects.unlink(obj)
    # Se elimina el montaje ajeno al árbol sólo de esta copia de edición.
    for obj in list(scene.objects):
        if obj not in collection.objects[:]:
            bpy.data.objects.remove(obj,do_unlink=True)
    camera_data=bpy.data.cameras.new("Plano de corteza y raíces")
    camera=bpy.data.objects.new(camera_data.name,camera_data)
    scene.collection.objects.link(camera)
    camera.location=(4.4,3.1,4.1)
    camera.rotation_euler=(Vector((-.94,-3.04,2.55))-camera.location).to_track_quat("-Z","Y").to_euler()
    camera_data.lens=43
    scene.camera=camera
    light_data=bpy.data.lights.new("Luz oblicua de revisión",type="AREA")
    light_data.energy=970
    light_data.shape="DISK"
    light_data.size=4.
    light=bpy.data.objects.new(light_data.name,light_data)
    scene.collection.objects.link(light)
    light.location=(-2.1,.14,4.85)
    light.rotation_euler=(Vector((-1.,-3.,1.46))-light.location).to_track_quat("-Z","Y").to_euler()
    for obj in scene.objects:
        obj.select_set(False)
    trunk.select_set(True)
    bpy.context.view_layer.objects.active=trunk
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=="VIEW_3D":
                space=area.spaces.active
                space.shading.type="SOLID"
                space.shading.color_type="TEXTURE"
                space.region_3d.view_location=Vector((-.96,-3.15,3.2))
                space.region_3d.view_distance=10.2
                space.region_3d.view_rotation=Vector((3.8,5.0,2.0)).to_track_quat("Z","Y")
    bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True)
