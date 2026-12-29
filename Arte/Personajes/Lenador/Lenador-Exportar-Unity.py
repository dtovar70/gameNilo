"""Hornea las acciones, la farola de cinturón y el árbol para Unity."""

from pathlib import Path
import math
import os
import runpy
import bpy
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

CLIPS = (("Walk_Cojera", 47), ("Run_Cojera", 29), ("Chop_Tree", 90),
         ("Search_Sniff", 120), ("Turn_Leave_DropLamp", 120))
TAKE = "LenadorTimeline"
BELT_REST = Vector((.625, .158, 1.077))
BOSS_SCALE = 2.05
RELEASE, LAND, SETTLE = 53, 64, 81
GROUPS = ("01 · Cuerpo y textura", "02 · Rostro, párpados y pelo", "03 · Costuras y prótesis",
          "04 · Hacha independiente", "06 · Esqueleto del leñador")
PREPARED = "Lenador-Trellis-Preparado-Unity.blend"
STRIKE_KEYS = ((1, 37.), (5, 39.), (9, 43.), (13, 47.), (15, 49.), (17, 50.),
               (19, 52.), (21, 53.), (27, 57.), (35, 61.))
CHOP_IMPACTS = (20, 52, 74)


def make_marker(scene, name, location):
    marker = bpy.data.objects.new(name, None)
    scene.collection.objects.link(marker)
    marker.location = location
    return marker


def ease(a, b, frame):
    t = min(1.,max(0.,(frame-a)/(b-a)))
    return t*t*(3.-2.*t)


def belt_pose(hip, hip_rest, frame, cycle=0):
    connection = hip @ (hip_rest.inverted() @ BELT_REST)
    sway = math.sin(math.tau*(frame-1)/cycle) if cycle else math.sin(frame*.22)
    direction = hip.to_quaternion()@hip_rest.to_quaternion().inverted()
    back = direction @ Vector((0.,1.,0.))
    yaw = math.atan2(-back.x,back.y)
    tilt = Quaternion((0.,1.,0.),.06+sway*.055)@Quaternion((1.,0.,0.),sway*.08)
    q = Quaternion((0.,0.,1.),yaw)@tilt
    return Matrix.Translation(connection)@q.to_matrix().to_4x4()


def released_lamp(before, start, frame, support):
    origin, axis, _ = start.decompose()
    movement = origin - before.translation
    away = axis @ Vector((1.,0.,0.))
    flat = Vector((movement.x,movement.y,0.))*.105*24. + away*.17
    turn = away.cross(Vector((0.,0.,1.))).normalized()
    falling = min(1.,(frame-RELEASE)/(LAND-RELEASE))
    resting = ease(LAND,SETTLE,frame)
    rotation = Quaternion(turn,.66*falling+.82*resting)@axis
    floor = -min((rotation@point).z for point in support)/BOSS_SCALE
    start_floor = -min((axis@point).z for point in support)/BOSS_SCALE
    z = floor+(origin.z-start_floor)*(1.-falling*falling)
    if frame>LAND:
        rebound = min(1.,(frame-LAND)/7.)
        z += .050*math.sin(math.pi*rebound)*(1.-resting)
    position = origin+flat*falling+away*.14*resting
    position.z = z
    return Matrix.Translation(position)@rotation.to_matrix().to_4x4()


def belt_loop(scene, rig):
    """Dos tramos de cuero y una hebilla simple fijados al pantalón."""
    verts, faces = [], []
    for center, half in (((.530,.158,1.155),(.015,.036,.071)),
                         ((.575,.158,1.104),(.049,.032,.019)),
                         ((.616,.158,1.083),(.013,.032,.029)),
                         ((.621,.158,1.114),(.015,.042,.014))):
        offset=len(verts)
        verts.extend(tuple(c+h*sign for c,h,sign in zip(center,half,signs)) for signs in
                     ((-1,-1,-1),(-1,1,-1),(1,1,-1),(1,-1,-1),(-1,-1,1),(-1,1,1),(1,1,1),(1,-1,1)))
        faces.extend(tuple(offset+i for i in face) for face in
                     ((0,1,2,3),(4,7,6,5),(0,4,5,1),(3,2,6,7),(1,5,6,2),(0,3,7,4)))
    data = bpy.data.meshes.new("Trabilla de la farola")
    data.from_pydata(verts,[],faces)
    data.update()
    obj=bpy.data.objects.new("TrabillaFarola",data)
    scene.collection.objects.link(obj)
    obj.parent=rig
    group=obj.vertex_groups.new(name="hips")
    group.add(list(range(len(verts))),1.,"REPLACE")
    deform=obj.modifiers.new("Trabilla en el pantalón","ARMATURE")
    deform.object=rig
    leather=bpy.data.materials.new("Cuero de la trabilla")
    leather.diffuse_color=(.093,.059,.035,1.)
    data.materials.append(leather)
    return obj


def sample_clips(scene, rig, axe, lamp):
    frames = {}
    atlas_index = 1
    hip_rest = rig.data.bones["hips"].matrix_local.copy()
    support = [child.matrix_local@v.co for child in lamp.children if child.type=="MESH" for v in child.data.vertices]
    for name, count in CLIPS:
        action = bpy.data.actions[name]
        rig.animation_data.action = action
        rig.animation_data.action_slot = action.slots[0]
        for frame in range(1, count + 1):
            scene.frame_set(frame)
            graph = bpy.context.evaluated_depsgraph_get()
            posed = rig.evaluated_get(graph)
            poses = {bone.name: bone.matrix_basis.copy() for bone in posed.pose.bones}
            shaft = axe.evaluated_get(graph).matrix_basis.copy()
            lantern = belt_pose(posed.pose.bones["hips"].matrix,hip_rest,frame,
                                count-1 if name in {"Walk_Cojera","Run_Cojera"} else 0)
            if name == "Turn_Leave_DropLamp":
                # Quitar el gesto con que la mano la soltaba en la versión anterior.
                weight = ease(44,53,frame)*(1.-ease(53,67,frame))
                for bone_name, angle in (("upper_arm.L",-7.5),("forearm.L",-2.5)):
                    q = poses[bone_name].to_quaternion()
                    rest = rig.data.bones[bone_name].matrix_local.to_quaternion()
                    local_axis = rest.inverted()@Vector((0.,1.,0.))
                    undo = Quaternion(local_axis,math.radians(-angle*weight))
                    poses[bone_name] = Matrix.Translation(poses[bone_name].translation)@(undo@q).to_matrix().to_4x4()
                if frame == RELEASE-1:
                    held = lantern.copy()
                elif frame == RELEASE:
                    start = lantern.copy()
                if frame >= RELEASE:
                    lantern = released_lamp(held,start,frame,support)
            frames[atlas_index + frame - 1] = poses, shaft, lantern, Vector((-.75, -1.88, 1.25))
        print(f"{name}: {atlas_index - 1}–{atlas_index + count - 2} (frames de importación)")
        atlas_index += count
    return frames


def bake_transforms(rig, axe, lamp, frames):
    rig.animation_data_clear()
    axe.animation_data_clear()
    lamp.animation_data_clear()
    lamp.constraints.clear()
    previous = {}

    def transform(item, matrix, frame):
        loc, quat, scale = matrix.decompose()
        if item.name in previous:
            quat.make_compatible(previous[item.name])
        previous[item.name] = quat.copy()
        item.rotation_mode = "QUATERNION"
        item.location, item.rotation_quaternion, item.scale = loc, quat, scale
        for path in ("location", "rotation_quaternion", "scale"):
            item.keyframe_insert(data_path=path, frame=frame)

    hit = make_marker(bpy.context.scene, "ImpactoHachazo", (0., 0., 0.))
    for frame, (pose, shaft, lantern, point) in frames.items():
        for bone in rig.pose.bones:
            transform(bone, pose[bone.name], frame)
        transform(axe, shaft, frame)
        transform(lamp, lantern, frame)
        transform(hit, Matrix.Translation(point), frame)
    return hit


def bark_contacts(scene, rig, blade, trunk):
    surface = BVHTree.FromPolygons([trunk.matrix_world@v.co for v in trunk.data.vertices],
                                   [tuple(p.vertices) for p in trunk.data.polygons])
    chop = bpy.data.actions["Chop_Tree"]
    rig.animation_data.action = chop
    rig.animation_data.action_slot = chop.slots[0]
    direction = Vector((-.205, -.979, 0)).normalized()
    contacts = []
    for frame in CHOP_IMPACTS:
        scene.frame_set(frame)
        candidates = []
        for vertex in blade.data.vertices:
            world = blade.matrix_world@vertex.co
            point, _, _, distance = surface.ray_cast(world-direction*.28,direction,.38)
            if distance is not None:
                candidates.append((.28-distance, point, vertex.co.copy()))
        depth, point, tip = max(candidates,key=lambda p:p[0])
        assert depth > .008, (frame, depth)
        contacts.append(make_marker(scene, f"ImpactoTala_{frame}", point))
        if frame == 52:
            strike_tip = tip
    return contacts, strike_tip


def sample_strike(source, scene, rig, axe, blade, tip, frames):
    """Baja la trayectoria del golpe y deja las botas plantadas para el hachazo del juego."""
    gait = runpy.run_path(str(source.with_name("Lenador-Walk-Cojera.py")),run_name="lenador_locomotion")
    library = source.with_name("Lenador-Chop-Anticipacion.py")
    helpers = {}
    exec(compile(library.read_text(encoding="utf-8").split("\nsource=Path(bpy.data.filepath)")[0],
                 str(library),"exec"),helpers)
    rest = {b.name:b.matrix_local.copy() for b in rig.data.bones}
    local = {b.name:rest[b.parent.name].inverted()@rest[b.name] for b in rig.data.bones if b.parent}
    start = max(frames)
    for frame in range(1,36):
        for (a,x),(b,y) in zip(STRIKE_KEYS,STRIKE_KEYS[1:]):
            if frame<=b:
                sample = x+(y-x)*(frame-a)/(b-a)
                break
        scene.frame_set(int(sample),subframe=sample-int(sample))
        graph = bpy.context.evaluated_depsgraph_get()
        pose = rig.evaluated_get(graph)
        bones = {b.name:b.matrix_basis.copy() for b in pose.pose.bones}
        rotations = {name:q.to_quaternion() for name,q in bones.items()}
        feet = {name:pose.pose.bones[name].matrix.copy() for name in ("foot.L","foot.R")}
        wrist_to_blade = pose.pose.bones["hand.R"].matrix.inverted() @ blade.matrix_world
        weight = gait["ease"](9,19,frame)*(1.-gait["ease"](22,35,frame))
        for name, change in (("spine",.18),("chest",.13),("head",-.14)):
            axis = rest[name].to_quaternion().inverted() @ Vector((1.,0.,0.))
            rotations[name] = Quaternion(axis,change*weight)@rotations[name]
        hips = bones["hips"].translation + rest["hips"].to_3x3().inverted()@Vector((0.,.022*weight,-.12*weight))
        state = (rotations,hips)
        helpers["plant_legs"](rig,rest,local,state,feet,gait)
        world = helpers["matrices"](rig,rest,local,state,gait)
        if weight > 0.:
            # Acerca el golpe al suelo al agrandar el personaje, conservando el agarre de la muñeca.
            upper_arm = world["upper_arm.R"]
            reach = world["hand.R"] @ wrist_to_blade @ tip - upper_arm.translation
            lower = reach.rotation_difference(reach - Vector((0., 0., .43 * weight)))
            local_axis = upper_arm.to_quaternion().inverted() @ lower.axis
            rotations["upper_arm.R"] @= Quaternion(local_axis, min(lower.angle, math.radians(19.)))
            world = helpers["matrices"](rig,rest,local,state,gait)
        for name, q in rotations.items():
            shift = hips if name=="hips" else bones[name].translation
            bones[name] = Matrix.Translation(shift)@q.to_matrix().to_4x4()
        point = world["hand.R"]@wrist_to_blade@tip
        if frame==19:
            assert .45 < point.z < .72, ("Altura del impacto", tuple(point))
            print("Impacto de persecución",tuple(point))
        lamp = belt_pose(world["hips"],rest["hips"],frame)
        frames[start+frame] = bones,axe.evaluated_get(graph).matrix_basis.copy(),lamp,point


def export(objects, filename, animated, *, standalone=False):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.export_scene.fbx(
        filepath=str(filename), use_selection=True, object_types={"ARMATURE", "MESH", "EMPTY"},
        axis_forward="-Z", axis_up="Y", apply_unit_scale=True, use_mesh_modifiers=True, add_leaf_bones=False,
        bake_space_transform=standalone,
        bake_anim=animated, bake_anim_use_all_actions=False, bake_anim_use_nla_strips=False,
        bake_anim_force_startend_keying=True, bake_anim_simplify_factor=0., prioritize_active_color=True,
        path_mode="COPY" if standalone else "AUTO", embed_textures=standalone,
    )


def export_character_preview(objects, filename):
    """Exporta la pose evaluada del leñador para comprobar la tela con luz neutra."""
    graph = bpy.context.evaluated_depsgraph_get()
    preview = []
    try:
        for original in objects:
            if original.type != "MESH":
                continue
            evaluated = original.evaluated_get(graph)
            mesh = bpy.data.meshes.new_from_object(evaluated, preserve_all_data_layers=True, depsgraph=graph)
            if original.name == "LenadorCuerpo":
                for name in [layer.name for layer in mesh.uv_layers if layer.name != "UV Game"]:
                    mesh.uv_layers.remove(mesh.uv_layers[name])
                game_uv = mesh.uv_layers["UV Game"]
                mesh.uv_layers.active = game_uv
                game_uv.active_render = True
                packed_mask = mesh.color_attributes["Leñador · Ropa para Unity"]
                mesh.color_attributes.active_color = packed_mask
                mesh.color_attributes.render_color_index = list(mesh.color_attributes).index(packed_mask)
            part = bpy.data.objects.new(original.name + " · muestra", mesh)
            bpy.context.scene.collection.objects.link(part)
            part.matrix_world = evaluated.matrix_world.copy()
            preview.append(part)
        assert preview and all(not part.modifiers for part in preview)
        export(preview, filename, False, standalone=True)
    finally:
        for part in preview:
            mesh = part.data
            bpy.data.objects.remove(part, do_unlink=True)
            bpy.data.meshes.remove(mesh)


def bake_body(scene, rig, body, image_path):
    """Conserva el atlas, las correcciones de piel y las capas de color del material."""
    skin = body.data.materials[0]
    skin.name = "LenadorCuerpo"
    nodes = skin.node_tree.nodes
    source_uv = body.data.uv_layers.active.name
    read_atlas = nodes.new("ShaderNodeUVMap")
    read_atlas.uv_map = source_uv
    for node in list(nodes):
        if node.type == "TEX_IMAGE" and not node.inputs["Vector"].is_linked:
            skin.node_tree.links.new(read_atlas.outputs[0], node.inputs["Vector"])
        elif node.type == "TEX_COORD":
            for link in list(node.outputs["UV"].links):
                skin.node_tree.links.new(read_atlas.outputs[0], link.to_socket)
    surface = next(node for node in nodes if node.type == "BSDF_PRINCIPLED")
    output = next(node for node in nodes if node.type == "OUTPUT_MATERIAL")
    color = surface.inputs["Base Color"].links[0].from_socket
    emitter = nodes.new("ShaderNodeEmission")
    skin.node_tree.links.new(color, emitter.inputs["Color"])
    skin.node_tree.links.new(emitter.outputs[0], output.inputs["Surface"])
    image = bpy.data.images.new("LenadorAlbedo", width=2048, height=2048, alpha=False)
    receiver = nodes.new("ShaderNodeTexImage")
    receiver.image = image
    nodes.active = receiver

    rig.data.pose_position = "REST"
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 1
    scene.render.bake.margin = 6
    bpy.ops.object.select_all(action="DESELECT")
    body.select_set(True)
    bpy.context.view_layer.objects.active = body
    # Las reparaciones de Trellis contienen caras con UV antiguas solapadas.
    # El material sigue leyendo su atlas fuente mientras la salida usa islas nuevas.
    output_uv = "UV Game"
    new_uv = body.data.uv_layers.new(name=output_uv, do_init=False)
    body.data.uv_layers.active = new_uv
    new_uv.active_render = True
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(72), island_margin=.0021, area_weight=.15)
    bpy.ops.object.mode_set(mode="OBJECT")
    baked = bpy.ops.object.bake(type="EMIT", uv_layer=output_uv)
    assert "FINISHED" in baked
    image.filepath_raw = str(image_path)
    image.file_format = "PNG"
    image.save()
    rig.data.pose_position = "POSE"
    skin.node_tree.links.new(surface.outputs[0], output.inputs["Surface"])
    skin.node_tree.links.new(receiver.outputs["Color"], surface.inputs["Base Color"])
    body.data.uv_layers.remove(body.data.uv_layers[source_uv])


def create():
    source = Path(bpy.data.filepath)
    assert source.name == PREPARED
    output = source.parents[3] / "Assets" / "Resources" / "Lenador"
    output.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    scene.name = TAKE
    rig = scene.objects["Leñador · esqueleto"]
    axe = scene.objects["Hacha · colocada para revisar el agarre"]
    lamp = scene.objects["Lampara"]
    body = scene.objects["Leñador · malla depurada"]
    trunk = scene.objects["Tronco de prueba · corteza y base"]
    trunk.name = "TroncoDeTala"
    assert scene.render.fps == 24 and bpy.context.mode in {"POSE", "OBJECT"}
    if bpy.context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    sweater = runpy.run_path(str(source.with_name("Lenador-Corregir-Sueter.py")))
    sweater["inspect_and_clean"](body)
    objects = {obj for name in GROUPS for obj in scene.collection.children[name].all_objects
               if obj.visible_get() and not obj.hide_render}
    assert all(obj.type != "CURVE" for obj in objects)
    assert all(mod.type == "ARMATURE" for obj in objects for mod in obj.modifiers)
    assert all(not track.mute for track in lamp.animation_data.nla_tracks)
    frames = sample_clips(scene, rig, axe, lamp)
    blade = scene.objects["Hacha · filo mate con mellas.001"]
    contact_markers, strike_tip = bark_contacts(scene, rig, blade, trunk)
    sample_strike(source,scene,rig,axe,blade,strike_tip,frames)
    scenery = runpy.run_path(str(source.parents[2]/"Bosque"/"Encuentro-Bosque.py"))
    tala = runpy.run_path(str(source.parents[2]/"Bosque"/"Tala-Corteza.py"))
    big_tree = tala["create_tree"](scene,trunk,contact_markers,blade,scenery,output)
    cloth = runpy.run_path(str(source.with_name("Lenador-Textura-Espalda.py")))
    print("Lona de espalda:", cloth["apply_back_cloth"](body), "vértices en el panel principal")
    sweater["finish_sweater"](body, clean=False)
    bake_body(scene, rig, body, output / "LenadorAlbedo.png")
    hit_marker = bake_transforms(rig, axe, lamp, frames)
    strap = belt_loop(scene,rig)

    rig.name = "LenadorRig"
    body.name = "LenadorCuerpo"
    axe.name = "Hacha"
    lamp.name = "FarolaAnclaje"
    marker = make_marker(scene, "Direccion", (0., -1., 0.))
    light_origin = make_marker(scene, "Llama", (0., 0., -.284))
    light_origin.parent = lamp
    scene.frame_start, scene.frame_end = 1, max(frames)
    scene.use_preview_range = False
    scene.frame_set(1)
    export([rig, *sorted(objects - {rig}, key=lambda obj: obj.name), lamp, marker, trunk, strap,
            *big_tree, *contact_markers, hit_marker],
           output / "Lenador.fbx", True)
    if preview_path := os.environ.get("LENADOR_FBX_PRUEBA"):
        export_character_preview(sorted(objects, key=lambda obj: obj.name), Path(preview_path))

    fixture = [obj for obj in lamp.children if obj.type == "MESH"]
    assert fixture and not any(obj.modifiers for obj in fixture)
    lamp.animation_data_clear()
    lamp.matrix_world = Matrix.Identity(4)
    lamp.name = "Farola"
    # El anclaje del asa es el origen tanto para la caída como para la mano de Nilo.
    bpy.context.view_layer.update()
    export([lamp, *fixture, light_origin], output / "Farola.fbx", False)
    tala["save_tree_view"](scene,trunk,big_tree,source.parents[2]/"Bosque"/"Arbol-del-lenador.blend")


if __name__ == "__main__":
    create()
