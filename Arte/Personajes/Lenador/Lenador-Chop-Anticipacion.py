"""Corrige la carga desde el fotograma 60 y prolonga Chop_Tree hasta el 90."""
import math
import runpy
import tempfile
from pathlib import Path

import bpy
from mathutils import Euler, Quaternion, Vector
from mathutils.bvhtree import BVHTree

SOURCE = "Lenador-Trellis-Chop-Tree-Ajustado.blend"
OUTPUT = "Lenador-Trellis-Chop-Tree-Anticipacion.blend"
ACTION = "Chop_Tree"
ARM = ("upper_arm.R","forearm.R","hand.R")
AXE = "Hacha · colocada para revisar el agarre"
BLADE = "Hacha · filo mate con mellas.001"
BODY = "Leñador · malla depurada"
DIRECTION = Vector((-.205,-.979,0)).normalized()
GRIP = Vector((.795,-.178,.925))
Y = Vector((0,1,0))
Z = Vector((0,0,1))

# Retirar la hoja y llevar el mango por fuera del hombro a la carga alta.
LIFT = (
    (60,(-.856,-.304,1.864)),(61,(-.931,-.215,1.937)),
    (62,(-.999,-.122,1.999)),(63,(-1.065,-.035,2.073)),
    (64,(-1.112,.049,2.149)),(65,(-1.134,.122,2.220)),
    (66,(-1.133,.182,2.280)),(67,(-1.113,.234,2.336)),
    (68,(-1.087,.278,2.384)),(69,(-1.057,.315,2.425)),
    (70,(-1.029,.350,2.462)),
)
LIFT_ORIENTATION = ((59,59),(61,61),(63,41),(65,43),(67,45),(69,47),(71,49))

# Tras el último choque, el hacha descansa a un lado y por delante de la cadera.
SETTLE = (
    (84,(-.835,-.284,1.963)),(85,(-.911,-.219,1.902)),
    (86,(-.966,-.166,1.837)),(87,(-1.001,-.132,1.791)),
    (88,(-1.021,-.127,1.762)),(89,(-1.028,-.132,1.746)),
    (90,(-1.031,-.140,1.737)),
)
SETTLE_ORIENTATION = ((83,61),(85,42),(87,40),(90,39))


def sample(action,rig,gait):
    slot = rig.animation_data.action_slot
    bag = gait["action_get_channelbag_for_slot"](action,slot)
    channel = {(fc.data_path,fc.array_index):fc for fc in bag.fcurves}
    rest = {b.name:b.matrix_local.copy() for b in rig.data.bones}
    local = {b.name:rest[b.parent.name].inverted()@rest[b.name] for b in rig.data.bones if b.parent}
    names = {b.name:b.path_from_id("rotation_euler") for b in rig.pose.bones}
    hip = rig.pose.bones["hips"].path_from_id("location")

    def state(frame):
        rotations = {}
        for name,path in names.items():
            if (path,0) in channel:
                rotations[name] = Euler(tuple(channel[path,i].evaluate(frame) for i in range(3))).to_quaternion()
        location = Vector(tuple(channel[hip,i].evaluate(frame) for i in range(3)))
        return rotations,location

    return channel,rest,local,state


def matrices(rig,rest,local,state,gait):
    rotations,location = state
    result = {"root":rest["root"]}
    for b in rig.data.bones:
        if not b.parent:
            continue
        name = b.name
        parent = result[b.parent.name]
        if name in rotations:
            result[name] = gait["compose"](parent,local[name],rotations[name],location if name=="hips" else None)
        else:
            result[name] = parent@local[name]
    return result


def mix(a,b,factor):
    aa,al = a
    bb,bl = b
    return {name:q.slerp(bb[name],factor) for name,q in aa.items()},al.lerp(bl,factor)


def wanted_palm(frame,keys,legacy):
    for (a,old_a),(b,old_b) in zip(keys,keys[1:]):
        if frame<=b:
            q1=legacy[old_a]["hand.R"].to_quaternion()
            q2=legacy[old_b]["hand.R"].to_quaternion()
            return q1.slerp(q2,(frame-a)/(b-a))
    return legacy[keys[-1][1]]["hand.R"].to_quaternion()


def plant_legs(rig,rest,local,state,feet,gait):
    q,_ = state
    pelvis = matrices(rig,rest,local,state,gait)["hips"]
    for side in ("L","R"):
        thigh,shin,foot = ("thigh."+side,"shin."+side,"foot."+side)
        start = pelvis@local[thigh]
        target = feet[foot]
        knee,_ = gait["knee_from_targets"](start.translation,target.translation,
                                          rig.data.bones[thigh].length,rig.data.bones[shin].length,side)
        q[thigh] = gait["aim_local"](start,knee)
        knee_basis = start@q[thigh].to_matrix().to_4x4()@local[shin]
        q[shin] = gait["aim_local"](knee_basis,target.translation)
        ankle_basis = knee_basis@q[shin].to_matrix().to_4x4()@local[foot]
        q[foot] = ankle_basis.to_quaternion().inverted()@target.to_quaternion()


def pinned(state,world):
    q,_ = state
    return (0.,world["forearm.R"].translation.copy(),0.,tuple(q[name] for name in ARM),0.,0.,0.,
            world["hand.R"].to_quaternion())


def aim_segment(rig,rest,local,gait,helper,state,legacy,route,orientation,feet,lift):
    first,last = (59,71) if lift else (83,None)
    base_ref = 59 if lift else 61
    boundary = state(base_ref)
    options = [[pinned(boundary,legacy[base_ref])]]
    staged = {}
    for frame,coords in route:
        if lift:
            near_release = state(59+min(2.,(frame-59)*.50))
            load = state(frame-22)
            pose = mix(near_release,load,gait["ease"](59,66,frame))
            # Suavizar el giro de pecho en la antesala del golpe sin cambiar los pies.
            turn = 3.3*gait["peak"](frame,69.7,4.2,period=90)
            basis = rest["chest"].to_quaternion()
            adjust = basis.inverted()@Quaternion(Z,math.radians(turn))@basis
            pose[0]["chest"] = adjust@pose[0]["chest"]
        else:
            pose = mix(state(61),state(36),gait["ease"](83,90,frame))
        plant_legs(rig,rest,local,pose,feet,gait)
        ref = matrices(rig,rest,local,pose,gait)
        wrist = Vector(coords)
        want = wanted_palm(frame,orientation,legacy)
        if lift:
            # Inclinar la hoja detrás del hombro antes de enlazar con el descenso.
            backswing = gait["ease"](65,70,frame)*4.2
            want = Quaternion(Vector((1,0,0)),math.radians(-backswing))@want
        candidates,error = helper["natural_wrist"](rig,local,gait,ref,want,wrist,frame)
        assert not error,(frame,error)
        candidates = [option for option in candidates if option[4]<=44 and option[5]<=43 and option[6]<=25]
        assert candidates,("muñeca",frame)
        for i,option in enumerate(candidates):
            # Conservar el codo sobre el lado exterior en la subida.
            cost,elbow,*other = option
            cost += max(0.,elbow.x+.62)**2*125.
            candidates[i]=(cost,elbow,*other)
        options.append(candidates)
        staged[frame]=pose
    if last:
        options.append([pinned(state(49),legacy[49])])
    chosen = helper["choose_sequence"](options)
    for (frame,_),solution in zip(route,chosen[1:]):
        q,_=staged[frame]
        q.update(dict(zip(ARM,solution[3])))
    return staged


def patch_channels(rig,channel,states):
    end=90
    path_lookup={rig.pose.bones[name].path_from_id("rotation_euler"):name for name in states[60][0]}
    hip=rig.pose.bones["hips"].path_from_id("location")
    start_q={name:Euler(tuple(channel[path,i].evaluate(59) for i in range(3)))
             for path,name in path_lookup.items()}
    samples={}
    for frame in range(60,end+1):
        q,_=states[frame]
        angles={name:rotation.to_euler("XYZ",start_q[name]) for name,rotation in q.items()}
        samples[frame]=angles
        start_q=angles

    for (path,axis),curve in channel.items():
        if path not in path_lookup and path!=hip:
            continue
        keys=curve.keyframe_points
        while keys and keys[-1].co.x>=60:
            keys.remove(keys[-1],fast=True)
        keys.add(end-59)
        for frame,key in zip(range(60,end+1),list(keys)[-(end-59):]):
            if path==hip:
                number=states[frame][1][axis]
            else:
                number=samples[frame][path_lookup[path]][axis]
            key.co=(frame,number)
            key.interpolation="BEZIER"
            key.handle_left_type=key.handle_right_type="AUTO_CLAMPED"
        curve.update()


def validate(rig,scene,body,axe,blade,trunk):
    mesh=body.data
    mesh.calc_loop_triangles()
    # Superficie de cabeza, pecho y espalda. La mano del agarre queda fuera de esta prueba.
    protected = []
    for tri in mesh.loop_triangles:
        p = sum((mesh.vertices[i].co for i in tri.vertices),Vector())/3
        if ((p.z>.264 and abs(p.x)<.104 and p.y<-.095)
            or (p.z>-.075 and abs(p.x)<.151 and p.y>-.15)):
            protected.append(tuple(tri.vertices))
    used=sorted({i for face in protected for i in face})
    indices={i:j for j,i in enumerate(used)}
    faces=[tuple(indices[i] for i in f) for f in protected]
    world_tree=BVHTree.FromPolygons([trunk.matrix_world@v.co for v in trunk.data.vertices],
                                    [tuple(p.vertices) for p in trunk.data.polygons])
    parts=[blade,scene.objects["Hacha · cabeza asimétrica forjada.001"],
           scene.objects["Hacha · mango curvo de madera ennegrecida.001"]]
    polygons={obj.name:[tuple(p.vertices) for p in obj.data.polygons] for obj in parts}
    grip_reference=None
    maximum=0.
    hit=None
    raised=None
    collisions=[]
    early_tree=[]
    low_clearance=math.inf
    for half in range(81):
        frame=50+half//2
        subframe=(half%2)*.5
        scene.frame_set(frame,subframe=subframe)
        graph=bpy.context.evaluated_depsgraph_get()
        h=rig.pose.bones["hand.R"]
        low=rig.pose.bones["forearm.R"]
        m=rig.matrix_world@h.matrix
        wrist_axis=(m.to_quaternion()@Y).normalized()
        forearm_axis=(rig.matrix_world.to_3x3()@(low.tail-low.head)).normalized()
        angle=math.degrees(wrist_axis.angle(forearm_axis))
        maximum=max(angle,maximum)
        a=axe.evaluated_get(graph)
        assert abs(a.scale.x/scene.objects["Hacha original_backup"].scale.x-1.8)<.00015
        blade_eval=blade.evaluated_get(graph)
        attachment=m.inverted()@blade_eval.matrix_world@GRIP
        if grip_reference is None:
            grip_reference=attachment
        assert (attachment-grip_reference).length<.00015
        if 60<=frame<=73:
            figure=body.evaluated_get(graph)
            torso=BVHTree.FromPolygons([figure.matrix_world@figure.data.vertices[i].co for i in used],faces,
                                        all_triangles=True)
            for part in parts:
                part_world=part.evaluated_get(graph).matrix_world
                points=[part_world@v.co for v in part.data.vertices]
                tool=BVHTree.FromPolygons(points,polygons[part.name])
                if torso.overlap(tool):
                    collisions.append((frame+subframe,part.name))
                if 62<=frame<=72 and world_tree.overlap(tool):
                    early_tree.append((frame+subframe,part.name))
                low_clearance=min(low_clearance,min(p.z for p in points))
        if frame==70 and not subframe:
            points=[blade_eval.matrix_world@v.co for v in blade.data.vertices]
            center=sum(points,Vector())/len(points)
            head=rig.pose.bones["head"]
            raised=(center.z-head.head.z,center.y-head.head.y,center.z)
        if frame==74 and not subframe:
            depths=[]
            for v in blade.data.vertices:
                world=blade_eval.matrix_world@v.co
                _,_,_,distance=world_tree.ray_cast(world-DIRECTION*.28,DIRECTION,.38)
                if distance is not None:
                    depths.append(.28-distance)
            hit=max(depths,default=-.1)

    assert not collisions,collisions
    assert not early_tree,early_tree
    assert low_clearance>.035,low_clearance
    assert maximum<=45.55,maximum
    assert hit is not None and .008<hit<.065,hit
    assert raised is not None and raised[0]>.58 and raised[1]>.13,raised
    return dict(max_palm_deg=round(maximum,1),impact_mm=round(hit*1000,1),
                blade_above_head_m=round(raised[0],2),blade_behind_head_m=round(raised[1],2),
                blade_center_z=round(raised[2],2))


source=Path(bpy.data.filepath)
asset_folder=Path(globals().get("ANTICIPATION_ASSET_FOLDER",source.parent))
destination=asset_folder/OUTPUT
assert source.name==SOURCE and not destination.exists()
gait=runpy.run_path(str(asset_folder/"Lenador-Walk-Cojera.py"),run_name="lenador_locomotion")
helper=runpy.run_path(str(asset_folder/"Lenador-Ajustar-Chop-Tree.py"),run_name="lenador_chop_kinematics")
window=bpy.context.window
scene=window.scene
rig=scene.objects["Leñador · esqueleto"]
action=rig.animation_data.action
body=scene.objects[BODY]
axe,blade,trunk=(scene.objects[key] for key in (AXE,BLADE,"Tronco de prueba · corteza y base"))
assert action.name==ACTION and tuple(action.frame_range)==(1.,71.)
assert axe.parent==rig and axe.parent_bone=="hand.R"
old={a.name:bytes(a.deep_hash) for a in bpy.data.actions if a!=action}
channel,rest,local,state=sample(action,rig,gait)
legacy={frame:matrices(rig,rest,local,state(frame),gait) for frame in range(1,72)}
feet={side:legacy[59][side] for side in ("foot.L","foot.R")}
extension=aim_segment(rig,rest,local,gait,helper,state,legacy,LIFT,LIFT_ORIENTATION,feet,lift=True)
extension.update({f:state(f-22) for f in range(71,84)})
extension.update(aim_segment(rig,rest,local,gait,helper,state,legacy,SETTLE,SETTLE_ORIENTATION,
                             feet,lift=False))
assert sorted(extension)==list(range(60,91))

if globals().get("ANTICIPATION_REVIEW_ONLY",False):
    drawn=matrices(rig,rest,local,extension[70],gait)
    result=dict(wrist=list(drawn["hand.R"].translation),elbow=list(drawn["forearm.R"].translation),
                setup_frames=[59,71],impact=74,review=[50,90])
else:
    if window.screen.is_animation_playing:
        bpy.ops.screen.animation_cancel(restore_frame=False)
    if bpy.data.is_dirty:
        checkpoint=Path(tempfile.mkdtemp(prefix="Lenador-antes-de-anticipacion-"))/source.name
        bpy.ops.wm.save_as_mainfile(filepath=str(checkpoint),copy=True,relative_remap=False,compress=True)
    backup=action.copy()
    backup.name="Chop_Tree_antes_de_anticipacion_backup"
    backup.use_fake_user=True
    patch_channels(rig,channel,extension)
    action.frame_end=90
    action["Impactos"]="20, 52 y 74"
    action["Cadencia"]="90 fotogramas a 24 fps"
    action.pose_markers.new("Carga alta").frame=70
    action.pose_markers.new("Impacto 3").frame=74
    action.pose_markers.new("Retirada 3").frame=81
    scene.frame_end=90
    scene.use_preview_range=True
    scene.frame_preview_start=50
    scene.frame_preview_end=90
    report=validate(rig,scene,body,axe,blade,trunk)
    assert all(bytes(bpy.data.actions[name].deep_hash)==value for name,value in old.items())
    scene.frame_set(70)
    assert window.workspace.name=="Layout" and bpy.context.mode=="POSE"
    bpy.ops.wm.save_as_mainfile(filepath=str(destination),compress=True)
    result=dict(file=bpy.data.filepath,action=ACTION,backup=backup.name,impacts=[20,52,74],
                loading=[59,71],review_range=[50,90],**report)
