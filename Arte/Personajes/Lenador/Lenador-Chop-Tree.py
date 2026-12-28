"""Dos golpes de tala de cadencia irregular para el rig del leñador."""
import math
import random
import runpy
import tempfile
from pathlib import Path

import bpy
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

SOURCE = "Lenador-Trellis-Run-Cojera.blend"
OUTPUT = "Lenador-Trellis-Chop-Tree.blend"
ACTION = "Chop_Tree"
RIG = "Leñador · esqueleto"
BODY = "Leñador · malla depurada"
PERIOD = 70
FPS = 24
DIRECTION = Vector((-.205,-.979,0)).normalized()
SIDE = Vector((.979,-.205,0)).normalized()
UP = Vector((0,0,1))
TRUNK_CENTER = Vector((-.96,-1.89,0.))
HIT_INTERVALS = ((19,30),(51,60))
HIT_HEIGHT = (1.696,1.636)
CHIP_OFFSET = (.004,-.039)

# La primera pausa deja la hoja asentada más tiempo. La segunda retirada empieza antes.
WRIST = (
    (0,(-.863,-.336,1.492),153.,4.),
    (3,(-.919,-.283,1.524),147.,7.),
    (8,(-1.021,-.112,1.838),94.,9.),
    (12,(-1.025,.122,2.300),22.,8.),
    (16,(-.990,.263,2.590),-29.,5.),
    (17,(-.964,.155,2.522),-14.,5.),
    (18,(-.860,-.325,1.960),34.,2.),
    (19,None,71,-4.),
    (20,None,68,-3.),
    (22,None,71,-4.),
    (27,None,71.7,-4.8),
    (28,None,73.2,-5.),
    (29,None,80,-5.),
    (30,None,86,-4.),
    (31,(-.875,-.460,1.470),85.,-3.),
    (34,(-.913,-.430,1.490),131.,2.),
    (36,(-.917,-.295,1.510),147.,6.),
    (41,(-1.105,-.075,1.917),82.,12.),
    (45,(-1.058,.182,2.333),8.,14.),
    (48,(-1.001,.285,2.565),-30.,12.),
    (49,(-.986,.118,2.498),-19.,12.),
    (50,(-.854,-.367,1.940),38.,6.),
    (51,None,75.5,3.),
    (52,None,72.4,3.8),
    (54,None,75.5,3.),
    (57,None,75.7,3.1),
    (58,None,77,3.7),
    (59,None,85,4.1),
    (60,None,95,4.4),
    (61,(-.886,-.477,1.481),101.,5.),
    (65,(-.920,-.439,1.454),145.,6.),
    (68,(-.887,-.354,1.483),154.,4.),
    (70,(-.863,-.336,1.492),153.,4.),
)

DEPTH = (
    ((19,.026),(20,-.018),(21,.004),(22,.025),(23,.021),(26,.021),(27,.014),(28,-.022),(29,-.085),(30,-.152)),
    ((51,.031),(52,-.017),(53,.012),(54,.030),(55,.026),(57,.021),(58,-.019),(59,-.084),(60,-.153)),
)

HIP = (
    (0,(.034,-.014,-.084)),(3,(.048,.011,-.075)),(8,(.073,.048,-.053)),
    (13,(.083,.076,-.054)),(16,(.074,.077,-.058)),(18,(.022,-.053,-.086)),
    (19,(-.029,-.128,-.130)),(20,(-.009,-.118,-.118)),(22,(-.020,-.118,-.112)),
    (27,(-.010,-.111,-.106)),(31,(.016,-.034,-.100)),(36,(.046,.011,-.085)),
    (41,(.059,.069,-.067)),(48,(.069,.093,-.061)),(50,(.011,-.041,-.103)),
    (51,(-.043,-.145,-.142)),(52,(-.025,-.126,-.121)),(54,(-.032,-.139,-.118)),
    (58,(-.025,-.117,-.106)),(62,(.016,-.053,-.094)),(68,(.035,-.012,-.083)),
    (70,(.034,-.014,-.084)),
)

TORSO = (
    # Cadera (flexión, giro), espalda (flexión), pecho (flexión, giro).
    (0,(3.,0.,4.,4.,-3.)),(3,(2.,-2.,3.,3.,-4.)),
    (8,(-3.,-6.,-2.,-4.,-10.)),(13,(-5.,-8.,-5.,-8.,-15.)),
    (16,(-6.,-9.,-5.,-8.,-19.)),(18,(4.,1.,4.,7.,-2.)),
    (19,(8.,7.,8.,9.,11.)),(20,(7.,5.,7.,7.,7.)),(22,(8.,6.,7.,8.,9.)),
    (27,(7.,5.,6.,8.,8.)),(31,(4.,2.,5.,5.,2.)),(36,(2.,-1.,3.,3.,-4.)),
    (41,(-3.,-6.,-3.,-5.,-12.)),(48,(-6.,-11.,-5.,-9.,-21.)),
    (50,(3.,0.,4.,6.,-3.)),(51,(9.,9.,9.,10.,13.)),(52,(6.,6.,7.,8.,8.)),
    (54,(8.,8.,8.,9.,11.)),(58,(7.,6.,7.,8.,10.)),(62,(5.,3.,5.,5.,3.)),
    (68,(3.,0.,4.,4.,-3.)),(70,(3.,0.,4.,4.,-3.)),
)

LOOK = (
    (0,(-2.,-8.,-6.)),(5,(-3.,2.,-6.)),(12,(-5.,5.,-8.)),(17,(-1.,-5.,-7.)),
    (19,(5.,-9.,-6.)),(22,(3.,-9.,-6.)),(28,(2.,-7.,-5.)),(31,(-3.,-3.,-7.)),
    (34,(-4.,13.,-9.)),(36,(-3.,16.,-7.)),(40,(-3.,4.,-6.)),
    (48,(-5.,5.,-8.)),(51,(5.,-11.,-5.)),(55,(3.,-10.,-5.)),
    (59,(2.,-7.,-7.)),(63,(-4.,-16.,-9.)),(66,(-5.,-20.,-10.)),
    (68,(-3.,-11.,-7.)),(70,(-2.,-8.,-6.)),
)
SHOCK = {19:1.,20:-.62,21:.34,22:-.12,51:1.,52:-.72,53:.29,54:-.13}


def curve(keys,t,gait):
    return gait["cyclical_keys"](keys,t,period=PERIOD)


def vector_curve(rows,t,gait):
    return tuple(curve(tuple((frame,value[i]) for frame,value in rows),t,gait)
                 for i in range(len(rows[0][1])))


def trunk_geometry():
    rng = random.Random(672)
    grooves = [rng.uniform(-.012,.013) for _ in range(64)]
    rings, sides = 34,64
    vertices, faces = [], []
    for i in range(rings):
        z = -.009+3.70*i/(rings-1)
        flare = .133*math.exp(-max(z,0)/.21)
        radius = .348-.019*z+.020*math.sin(1.5*z)+flare
        center = TRUNK_CENTER + Vector((.027*math.sin(1.9*z),.019*math.sin(1.7*z),z))
        for j in range(sides):
            angle = math.tau*j/sides
            radial = Vector((math.cos(angle),math.sin(angle),0))
            grain = grooves[j]*(.80+.20*math.sin(z*2.4+angle))
            grain += .010*math.sin(5*angle+z*.63)+.006*math.sin(13*angle-z*1.7)
            # El relieve permanece irregular también alrededor de la zona de contacto.
            rim = radius+grain
            vertices.append(tuple(center+radial*rim))
    for i in range(rings-1):
        for j in range(sides):
            a=i*sides+j
            b=i*sides+(j+1)%sides
            faces.append((a,b,b+sides,a+sides))
    faces.append(tuple(reversed(range(sides))))
    faces.append(tuple(range((rings-1)*sides,rings*sides)))
    return vertices,faces


def impact_points(tree):
    points = []
    for height,offset in zip(HIT_HEIGHT,CHIP_OFFSET):
        origin = TRUNK_CENTER + Vector((0,0,height))+SIDE*offset-DIRECTION*1.28
        hit,normal,_,_ = tree.ray_cast(origin,DIRECTION,1.40)
        assert hit is not None and normal.dot(DIRECTION)<-.78
        points.append(hit)
    return points


def axe_basis(blade,rig):
    hand = rig.matrix_world@rig.pose.bones["hand.R"].matrix
    to_hand = hand.inverted()@blade.matrix_world
    right = (to_hand.to_3x3()@Vector((.955,.047,.251))).normalized()
    shaft = (to_hand.to_3x3()@Vector((.25,.13,-.955))).normalized()
    shaft = (shaft-right*shaft.dot(right)).normalized()
    axis = Matrix((right,shaft,right.cross(shaft))).transposed().to_quaternion()
    # Puntos del acero en el espacio del hueso de la mano.
    return axis,[to_hand@vertex.co for vertex in blade.data.vertices]


def tool_rotation(elevation,roll,hand_axes):
    angle = math.radians(elevation)
    shaft = DIRECTION*math.sin(angle)+UP*math.cos(angle)
    edge = DIRECTION*math.cos(angle)-UP*math.sin(angle)
    edge = Quaternion(shaft,math.radians(roll))@edge
    axes = Matrix((edge,shaft,edge.cross(shaft))).transposed()
    return axes.to_quaternion()@hand_axes.inverted()


def bite_position(q,tip_points,surface,depth):
    offsets = [q@p for p in tip_points]
    lead = max(p.dot(DIRECTION) for p in offsets)
    near = [p for p in offsets if lead-p.dot(DIRECTION)<.013]
    tip = sum(near,Vector())/len(near)
    # El punto más adelantado de la hoja fija la profundidad real de la mordida.
    tip += DIRECTION*(lead-tip.dot(DIRECTION))
    return surface+DIRECTION*depth-tip


def wrist_keys(gait,hand_axes,tip_points,contacts):
    generated = []
    for frame,pos,theta,roll in WRIST:
        if pos is None:
            strike = 0 if frame<=HIT_INTERVALS[0][1] else 1
            q = tool_rotation(theta,roll,hand_axes)
            depth = gait["soft_keys"](DEPTH[strike],frame)
            pos = bite_position(q,tip_points,contacts[strike],depth)
        generated.append((frame,tuple(pos)))
    return tuple(generated)


def body_angles(t,gait):
    pitch,turn,spine,chest,twist = vector_curve(TORSO,t,gait)
    dip,yaw,tilt = vector_curve(LOOK,t,gait)
    jolt = SHOCK.get(t,0.)
    listen = gait["peak"](t,34,6,period=PERIOD)+.8*gait["peak"](t,65,6,period=PERIOD)
    open_arm = gait["peak"](t,15,12,period=PERIOD)+.85*gait["peak"](t,46,12,period=PERIOD)
    return {
        "hips": (pitch+.8*jolt,turn+1.1*jolt,2.5+.4*jolt),
        "spine": (spine+.85*jolt,1.2*jolt,1.9),
        "chest": (chest+1.2*jolt,twist+1.7*jolt,1.4),
        "neck": (.46*dip,.49*yaw,.45*tilt),
        "head": (.57*dip+.48*jolt,.54*yaw,.60*tilt),
        "shoulder.R": (-3.6*open_arm,2.1*open_arm,1.5+1.0*jolt),
        "shoulder.L": (1.2+1.6*jolt,-1.5,6.4+2.6*open_arm),
        "upper_arm.L": (.8+12.*open_arm-3.8*listen+2.*jolt,.8-3.5*open_arm,2.4+4.7*open_arm),
        "forearm.L": (-4.3-6.8*open_arm-6.2*listen+.7*jolt,1.8+1.8*jolt,2.6*listen),
        "hand.L": (-1.1+2.7*listen+1.1*jolt,2.2*open_arm,-1.4*listen),
    }


def pose_matrices(rig,rest,local,gait,pose):
    rotations,location,_,_ = pose
    matrices = {"root":rest["root"]}
    for bone in rig.data.bones:
        name = bone.name
        if bone.parent is None:
            continue
        parent = matrices[bone.parent.name]
        if name in rotations:
            matrices[name] = gait["compose"](parent,local[name],rotations[name],location if name=="hips" else None)
        else:
            matrices[name] = parent@local[name]
    return matrices


def solve_arm(rig,local,gait,shoulder,wrist,hand_rotation,frame):
    upper,forearm,hand = ("upper_arm.R","forearm.R","hand.R")
    basis = shoulder@local[upper]
    origin = basis.translation
    first,second = (rig.data.bones[name].length for name in (upper,forearm))
    direction = wrist-origin
    distance = direction.length
    assert abs(first-second)+.012<distance<first+second-.005,(frame,"alcance",round(distance,4))
    direction.normalize()
    palm = hand_rotation@Vector((0,1,0))
    pole = Vector((-.91,.29,-.45))-1.95*palm
    pole = (pole-direction*pole.dot(direction)).normalized()
    length = (first*first-second*second+distance*distance)/(2*distance)
    elbow = origin+direction*length+pole*math.sqrt(max(0.,first*first-length*length))
    upper_turn = gait["aim_local"](basis,elbow)
    elbow_basis = basis@upper_turn.to_matrix().to_4x4()@local[forearm]
    elbow_turn = gait["aim_local"](elbow_basis,wrist)
    hand_basis = elbow_basis@elbow_turn.to_matrix().to_4x4()@local[hand]
    assert (hand_basis.translation-wrist).length<.0001
    hand_turn = hand_basis.to_quaternion().inverted()@hand_rotation
    palm_angle = math.degrees((wrist-elbow).angle(palm))
    return {upper:upper_turn,forearm:elbow_turn,hand:hand_turn},palm_angle


def build_frames(gait,rig,body,tip_points,axes,contacts,tree):
    rest = {b.name:b.matrix_local.copy() for b in rig.data.bones}
    local = {b.name:rest[b.parent.name].inverted()@rest[b.name] for b in rig.data.bones if b.parent}
    soles = {side:gait["sole_probes"](body,rig,"foot."+side) for side in ("L","R")}
    tracks = {"L":(-.235,.051,0.,0.,-7.,True),"R":(.149,-.046,0.,0.,8.5,True)}
    free_path = wrist_keys(gait,axes,tip_points,contacts)
    tilt = tuple((f,theta) for f,_,theta,_ in WRIST)
    roll = tuple((f,v) for f,_,_,v in WRIST)
    poses, angles = [], []
    hit_depths = []
    minimum_clearance = math.inf
    for t in range(PERIOD):
        grip_rotation = tool_rotation(curve(tilt,t,gait),curve(roll,t,gait),axes)
        planted = next((i for i,(a,b) in enumerate(HIT_INTERVALS) if a<=t<=b),None)
        if planted is not None:
            depth = gait["soft_keys"](DEPTH[planted],t)
            wrist = bite_position(grip_rotation,tip_points,contacts[planted],depth)
        else:
            wrist = Vector(vector_curve(free_path,t,gait))
        pose = gait["frame_pose"](t,rig,rest,local,soles,angles=body_angles(t,gait),tracks=tracks,
                                  pelvis_shift=Vector(vector_curve(HIP,t,gait)))
        rotation = pose[0]
        shoulder = pose_matrices(rig,rest,local,gait,pose)["shoulder.R"]
        hand,angle = solve_arm(rig,local,gait,shoulder,wrist,grip_rotation,t)
        rotation.update(hand)
        rotation["jaw"] = Quaternion((1,0,0),math.radians(.70*gait["peak"](t,34,4.6,period=PERIOD)
                                                         +.95*gait["peak"](t,65,4,period=PERIOD)))
        world_tip = [wrist+grip_rotation@p for p in tip_points]
        minimum_clearance = min(minimum_clearance,min(p.z for p in world_tip))
        if t in (HIT_INTERVALS[0][0],HIT_INTERVALS[1][0]):
            plane = contacts[planted]
            hit_depths.append(max((point-plane).dot(DIRECTION) for point in world_tip))
        if planted is None:
            # Evitar contacto prematuro al levantar o retirar la hoja.
            for tip in world_tip:
                hit,_,_,distance = tree.ray_cast(tip-DIRECTION*.24,DIRECTION,.25)
                if hit is not None:
                    assert distance>.237,(t,"contacto prematuro de la hoja",distance)
        angles.append(angle)
        poses.append(pose)
    assert minimum_clearance>.04 and max(p[3] for p in poses)<.075
    assert all(.018<=depth<=.038 for depth in hit_depths) and max(angles)<77
    return poses,hit_depths,minimum_clearance,max(angles)


def bark_material():
    material = bpy.data.materials.new("Corteza de revisión · pardo húmedo")
    material.use_nodes = True
    material.diffuse_color = (.166,.116,.079,1)
    graph = material.node_tree
    shader = graph.nodes["Principled BSDF"]
    shader.inputs["Roughness"].default_value = .85
    coords = graph.nodes.new("ShaderNodeTexCoord")
    stretch = graph.nodes.new("ShaderNodeVectorMath")
    stretch.operation = "MULTIPLY"
    stretch.inputs[1].default_value = (2.7,2.7,.15)
    graph.links.new(coords.outputs["Object"],stretch.inputs[0])
    cuts = graph.nodes.new("ShaderNodeTexNoise")
    cuts.inputs["Scale"].default_value = 16.
    cuts.inputs["Detail"].default_value = 4.5
    cuts.inputs["Roughness"].default_value = .70
    graph.links.new(stretch.outputs[0],cuts.inputs["Vector"])
    ramp = graph.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = .25
    ramp.color_ramp.elements[0].color = (.043,.037,.027,1)
    ramp.color_ramp.elements[1].position = .78
    ramp.color_ramp.elements[1].color = (.222,.150,.091,1)
    graph.links.new(cuts.outputs["Fac"],ramp.inputs[0])
    graph.links.new(ramp.outputs["Color"],shader.inputs["Base Color"])
    bump = graph.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = .68
    bump.inputs["Distance"].default_value = .035
    graph.links.new(cuts.outputs["Fac"],bump.inputs["Height"])
    graph.links.new(bump.outputs["Normal"],shader.inputs["Normal"])
    return material


def add_review_trunk(scene,verts,faces):
    c = bpy.data.collections.new("07 · Tronco de prueba de Chop_Tree")
    scene.collection.children.link(c)
    data = bpy.data.meshes.new("Tronco de prueba · corteza y base")
    data.from_pydata(verts,[],faces)
    data.materials.append(bark_material())
    for polygon in data.polygons:
        polygon.use_smooth = len(polygon.vertices)==4
    obj = bpy.data.objects.new(data.name,data)
    c.objects.link(obj)
    label = bpy.data.objects.new("Contacto de la hoja · altura de prueba",None)
    label.empty_display_type = "PLAIN_AXES"
    label.empty_display_size = .075
    c.objects.link(label)
    return label


source = Path(bpy.data.filepath)
destination = source.with_name(OUTPUT)
assert source.name==SOURCE and not destination.exists()
assert bpy.data.actions.get(ACTION) is None
gait = runpy.run_path(str(source.with_name("Lenador-Walk-Cojera.py")),run_name="lenador_locomotion")
scene = bpy.context.scene
rig = scene.objects[RIG]
body = scene.objects[BODY]
blade = scene.objects["Hacha · filo mate con mellas.001"]
axe = scene.objects["Hacha · colocada para revisar el agarre"]
assert rig.matrix_world.is_identity and axe.parent==rig and axe.parent_bone=="hand.R"
old_actions = {a.name:bytes(a.deep_hash) for a in bpy.data.actions}
assert {"Walk_Cojera","Run_Cojera"}.issubset(old_actions)

trunk_vertices,trunk_faces = trunk_geometry()
tree = BVHTree.FromPolygons(trunk_vertices,trunk_faces)
contacts = impact_points(tree)
bpy.context.view_layer.update()
axes,tip_points = axe_basis(blade,rig)
poses,depths,clearance,max_wrist = build_frames(gait,rig,body,tip_points,axes,contacts,tree)

if globals().get("CHOP_PREVIEW_ONLY",False):
    result = dict(impact_depth_mm=[round(d*1000,1) for d in depths],
                  blade_floor_cm=round(clearance*100,1),wrist_flexion_max=round(max_wrist,1))
else:
    window = bpy.context.window
    if window.screen.is_animation_playing:
        bpy.ops.screen.animation_cancel(restore_frame=False)
    if bpy.data.is_dirty:
        checkpoint = Path(tempfile.mkdtemp(prefix="Lenador-antes-de-Chop-Tree-")) / source.name
        bpy.ops.wm.save_as_mainfile(filepath=str(checkpoint),copy=True,relative_remap=False,compress=True)
    action,curves = gait["new_action"](rig,poses,name=ACTION,speed=0.,noise_strength={},key_all=True,loop=False)
    assert all(bytes(bpy.data.actions[name].deep_hash)==value for name,value in old_actions.items())
    assert not action.use_cyclic
    action["Impactos"] = "20 y 52"
    action["Referencia de contacto"] = "Tronco de prueba separado del esqueleto"
    for i,(start,end) in enumerate(HIT_INTERVALS,1):
        action.pose_markers.new(f"Impacto {i}").frame = start+1
        action.pose_markers.new(f"Retirada {i}").frame = end-1
    marker = add_review_trunk(scene,trunk_vertices,trunk_faces)
    marker.location = contacts[0]
    scene.render.fps = FPS
    scene.render.fps_base = 1
    scene.frame_start = 1
    scene.frame_end = PERIOD
    scene.use_preview_range = True
    scene.frame_preview_start = 1
    scene.frame_preview_end = PERIOD
    scene.frame_set(1)
    for area in window.screen.areas:
        if area.type=="VIEW_3D":
            space = area.spaces.active
            focus = Vector((-.39,-.80,1.84))
            observer = Vector((-6.4,-.50,2.73))
            space.region_3d.view_location = focus
            space.region_3d.view_rotation = (focus-observer).to_track_quat("-Z","Y")
            space.region_3d.view_distance = 5.
            space.region_3d.view_perspective = "ORTHO"
            space.overlay.show_overlays = False
            area.tag_redraw()
    bpy.ops.wm.save_as_mainfile(filepath=str(destination),compress=True)
    result = dict(file=bpy.data.filepath,actions=[a.name for a in bpy.data.actions],active=action.name,
                  frames=PERIOD,keys_end=PERIOD+1,fps=FPS,curves=curves,impacts=[20,52],
                  depth_mm=[round(d*1000,1) for d in depths],blade_floor_cm=round(clearance*100,1),
                  wrist_flexion_max=round(max_wrist,1))
