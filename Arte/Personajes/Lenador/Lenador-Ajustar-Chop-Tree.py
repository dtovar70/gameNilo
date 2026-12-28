"""Amplía el hacha desde el agarre y redistribuye la pose de tala en el brazo derecho."""
import math
import runpy
import tempfile
from pathlib import Path

import bpy
from mathutils import Euler, Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

SOURCE = "Lenador-Trellis-Chop-Tree.blend"
OUTPUT = "Lenador-Trellis-Chop-Tree-Ajustado.blend"
ACTION = "Chop_Tree"
RIG = "Leñador · esqueleto"
BLADE = "Hacha · filo mate con mellas.001"
AXE = "Hacha · colocada para revisar el agarre"
TRUNK = "Tronco de prueba · corteza y base"
SCALE_PROP = "Escala de hacha en tala"
FACTOR = 1.8
PERIOD = 70
DIRECTION = Vector((-.205,-.979,0)).normalized()
BONES = ("upper_arm.R","forearm.R","hand.R")
AXIS_Y = Vector((0,1,0))
GRIP_IN_BLADE = Vector((.795,-.178,.925))
TOOL_NORMAL = Vector((.955,.047,.251)).cross(Vector((.25,.13,-.955))).normalized()
DEPTHS = (
    ((19,.026),(20,-.018),(21,.004),(22,.025),(23,.021),(26,.021),(27,.014),
     (28,-.022),(29,-.085),(30,-.152)),
    ((51,.031),(52,-.017),(53,.012),(54,.030),(55,.026),(57,.021),
     (58,-.019),(59,-.084),(60,-.153)),
)


def sample_curve(values, frame, gait):
    return gait["soft_keys"](values,frame)


def read_action(rig,action,gait):
    slot = rig.animation_data.action_slot
    bag = gait["action_get_channelbag_for_slot"](action,slot)
    curves = {(fc.data_path,fc.array_index):fc for fc in bag.fcurves}
    rest = {b.name:b.matrix_local.copy() for b in rig.data.bones}
    local = {b.name:rest[b.parent.name].inverted()@rest[b.name] for b in rig.data.bones if b.parent}
    pose = []
    for frame in range(1,PERIOD+1):
        matrices = {"root":rest["root"]}
        for bone in rig.data.bones:
            if not bone.parent:
                continue
            parent = matrices[bone.parent.name]
            p = rig.pose.bones[bone.name]
            fcurves = [curves.get((p.path_from_id("rotation_euler"),i)) for i in range(3)]
            angles = [fc.evaluate(frame) if fc else 0. for fc in fcurves]
            location = None
            if bone.name=="hips":
                location = Vector(tuple(curves[(p.path_from_id("location"),i)].evaluate(frame) for i in range(3)))
            matrices[bone.name] = gait["compose"](parent,local[bone.name],Euler(angles).to_quaternion(),location)
        pose.append(matrices)
    return curves,local,pose


def leading_tip(points):
    farthest = max(p.dot(DIRECTION) for p in points)
    edge = [p for p in points if farthest-p.dot(DIRECTION)<.012]
    middle = sum(edge,Vector())/len(edge)
    return middle+DIRECTION*(farthest-middle.dot(DIRECTION))


def transform_tool(old_rot,new_axes,grip,vertices,old_wrist):
    palm = old_rot@new_axes.inverted()
    grip_world = old_wrist+old_rot@grip
    wrist = grip_world-palm@grip
    return palm,wrist,[palm@v for v in vertices]


def tree_depth(tree,offsets,wrist):
    result = -.40
    for p in offsets:
        world = wrist+p
        _,_,_,distance = tree.ray_cast(world-DIRECTION*.32,DIRECTION,.38)
        if distance is not None:
            result = max(result,.32-distance)
    return result


def neutral_wrist(basis,wanted,forearm_axis):
    # Reservar la pronación para el antebrazo; el hueso de mano conserva un margen.
    relative = basis.inverted()@wanted
    swing,twist = relative.to_swing_twist("Y")
    if swing.w<0:
        swing.negate()
    if swing.angle>math.radians(36):
        swing = Quaternion(swing.axis,math.radians(36))
    twist = (twist+math.pi)%math.tau-math.pi
    twist = min(math.radians(20),max(-math.radians(20),twist))
    relative = swing@Quaternion(AXIS_Y,twist)
    palm = basis@relative
    bend = (palm@AXIS_Y).angle(forearm_axis)
    if bend>math.radians(42):
        turn = (palm@AXIS_Y).rotation_difference(forearm_axis)
        corrected = Quaternion().slerp(turn,1-math.radians(42)/bend)@palm
        relative = basis.inverted()@corrected
        # El giro de corrección tampoco se convierte en torsión de muñeca.
        swing,twist = relative.to_swing_twist("Y")
        if swing.w<0:
            swing.negate()
        if swing.angle>math.radians(38):
            swing = Quaternion(swing.axis,math.radians(38))
        twist = (twist+math.pi)%math.tau-math.pi
        twist = min(math.radians(22),max(-math.radians(22),twist))
        relative = swing@Quaternion(AXIS_Y,twist)
        palm = basis@relative
    swing,twist = relative.to_swing_twist("Y")
    world_flex = math.degrees((palm@AXIS_Y).angle(forearm_axis))
    flex = math.degrees(min(swing.angle,math.tau-swing.angle))
    torsion = abs(math.degrees((twist+math.pi)%math.tau-math.pi))
    agreement = abs(palm.dot(wanted))
    change = math.degrees(2*math.acos(min(1.,agreement)))
    return relative,palm,world_flex,flex,torsion,change


def natural_wrist(rig,local,gait,pose,palm,wrist,frame):
    upper,forearm,hand = BONES
    basis = pose["shoulder.R"]@local[upper]
    shoulder = basis.translation
    first,second = (rig.data.bones[name].length for name in (upper,forearm))
    direction = wrist-shoulder
    distance = direction.length
    if not abs(first-second)+.012<distance<first+second-.008:
        return None,("alcance",frame,round(distance,4))
    direction.normalize()
    length = (first**2-second**2+distance**2)/(2*distance)
    circle = math.sqrt(max(0.,first**2-length**2))
    palm_axis = palm@AXIS_Y
    projection = -(palm_axis-direction*palm_axis.dot(direction))
    before = pose[forearm].translation
    old = before-shoulder
    old -= direction*old.dot(direction)
    toward = projection.normalized() if projection.length>.001 else old.normalized()
    across = direction.cross(toward).normalized()
    options = []
    for degrees in (0,-18,18,-37,37,-63,63,-96,96,-139,139,180):
        azimuth = math.radians(degrees)
        pole = toward*math.cos(azimuth)+across*math.sin(azimuth)
        elbow = shoulder+direction*length+pole*circle
        arm_axis = (wrist-elbow).normalized()
        upper_turn = gait["aim_local"](basis,elbow)
        elbow_basis = basis@upper_turn.to_matrix().to_4x4()@local[forearm]
        aimed = gait["aim_local"](elbow_basis,wrist)
        for roll in (-83,-57,-30,0,30,57,83):
            forearm_turn = aimed@Quaternion(AXIS_Y,math.radians(roll))
            grip_basis = elbow_basis@forearm_turn.to_matrix().to_4x4()@local[hand]
            hand_turn,actual,bend,flex,twist,change = neutral_wrist(grip_basis.to_quaternion(),palm,arm_axis)
            distance_to_old = (elbow-before).length
            axis_cost = max(0.,bend-43)**2+max(0.,flex-41)**2+max(0.,twist-23)**2
            crossing = max(0.,elbow.x+.330)**2*4700.
            score = axis_cost*15.+change*.82+flex*.15+twist*.13+abs(roll)*.070+distance_to_old*26.+crossing
            options.append((score,elbow,roll,(upper_turn,forearm_turn,hand_turn),bend,flex,twist,actual))
    options.sort(key=lambda x:x[0])
    best = []
    # Conservar orientaciones distintas para limitar cambios bruscos entre fotogramas.
    for option in options:
        if any((option[1]-p[1]).length<.029 and abs(option[2]-p[2])<17 for p in best):
            continue
        best.append(option)
        if len(best)==12:
            break
    return best,None


def choose_sequence(poses):
    scores = [candidate[0] for candidate in poses[0]]
    states = []
    initial = poses[0][min(range(len(scores)),key=scores.__getitem__)]
    for before,current in zip(poses,poses[1:]):
        links,new_scores = [],[]
        for candidate in current:
            def transition(i):
                old = before[i]
                return scores[i]+(candidate[1]-old[1]).length_squared*110.+((candidate[2]-old[2])/30.)**2*2.8
            parent = min(range(len(scores)),key=transition)
            links.append(parent)
            new_scores.append(candidate[0]+transition(parent))
        states.append(links)
        scores = new_scores
    last = min(range(len(scores)),key=lambda i:scores[i]+(poses[-1][i][1]-initial[1]).length_squared*120.)
    chosen = [poses[-1][last]]
    for frame in range(len(poses)-2,-1,-1):
        last = states[frame][last]
        chosen.append(poses[frame][last])
    return list(reversed(chosen))


def make_baseline(rig,local,gait,old_pose,grip,turn,points):
    tracks,options = [],[]
    for t,pose in enumerate(old_pose):
        hand = pose["hand.R"]
        wanted,wrist,_ = transform_tool(hand.to_quaternion(),turn,grip,points,hand.translation)
        wrist = wrist.lerp(hand.translation,.33)
        wrist.z += .165*(1-gait["ease"](1.52,2.18,wrist.z))
        for _ in range(5):
            candidates,issue = natural_wrist(rig,local,gait,pose,wanted,wrist,t)
            if issue:
                return None,None,issue
            lowest = min((wrist+candidates[0][7]@v).z for v in points)
            if lowest>.093:
                break
            wrist.z += .112-lowest
        options.append(candidates)
        tracks.append((wanted,wrist))
    return tracks,choose_sequence(options),None


def solve_contact(rig,local,gait,body_pose,t,wanted,wrist,surface,depth,points,previous):
    target = (surface+DIRECTION*depth).dot(DIRECTION)
    continuity_pose = previous
    measured = []
    for _ in range(16):
        candidates,issue = natural_wrist(rig,local,gait,body_pose,wanted,wrist,t)
        if issue:
            if measured:
                break
            return None,None,issue
        def continuity(option):
            if continuity_pose is None:
                return option[0]
            return option[0]+(option[1]-continuity_pose[1]).length_squared*190.+((option[2]-continuity_pose[2])/20.)**2
        chosen = min(candidates,key=continuity)
        offsets = [chosen[7]@p for p in points]
        error = target-wrist.dot(DIRECTION)-max(p.dot(DIRECTION) for p in offsets)
        measured.append((abs(error),(chosen[7],wrist.copy(),offsets),chosen))
        if abs(error)<.0016:
            break
        continuity_pose = chosen
        step = min(.065,max(-.065,error*.68))
        wrist += DIRECTION*step
    error,track,chosen = min(measured,key=lambda p:p[0])
    if error>.014:
        return None,None,("asiento",t,round(error,3))
    return track,chosen,None


def solve(rig,local,gait,old_pose,grip,tool_axis,blade_points,trunk_points,faces):
    results,failures = [],[]
    for angle in (30,39,48,57,66):
        turn = Quaternion(tool_axis,math.radians(angle))
        points = [grip+FACTOR*(turn@(p-grip)) for p in blade_points]
        baseline,poses,issue = make_baseline(rig,local,gait,old_pose,grip,turn,points)
        if issue:
            failures.append((angle,issue))
            continue
        tracks = [(pose[7],data[1],[pose[7]@p for p in points]) for data,pose in zip(baseline,poses)]
        shifts,initial_tips = [],[]
        for t in (19,51):
            old = old_pose[t]["hand.R"]
            _,wrist,offsets = tracks[t]
            revised = wrist+leading_tip(offsets)
            shifts.append(revised-leading_tip([old@p for p in blade_points]))
            initial_tips.append(revised)
        average = sum(shifts,Vector())/len(shifts)
        sideways = Vector((.979,-.205,0)).normalized()
        transfer = DIRECTION*(average.dot(DIRECTION)-.015)+sideways*average.dot(sideways)*.70
        tree = BVHTree.FromPolygons([v+transfer for v in trunk_points],faces)
        contact = []
        for tip in initial_tips:
            hit,n,_,_ = tree.ray_cast(tip-DIRECTION*.62,DIRECTION,.95)
            if hit is None or n.dot(DIRECTION)>-.55:
                break
            contact.append(hit)
        if len(contact)!=2:
            failures.append((angle,"ubicación del tronco"))
            continue

        for i,timing in enumerate(DEPTHS):
            start,end=timing[0][0],timing[-1][0]
            impact_palm = tracks[start][0]
            impact_old = old_pose[start]["hand.R"].to_quaternion()
            for t in range(start,end+1):
                body_change = old_pose[t]["hand.R"].to_quaternion()@impact_old.inverted()
                wanted = Quaternion().slerp(body_change,.46)@impact_palm
                offsets = [wanted@p for p in points]
                depth = sample_curve(timing,t,gait)
                wrist = contact[i]+DIRECTION*depth-leading_tip(offsets)
                previous = poses[max(0,t-1)]
                track,solution,issue = solve_contact(rig,local,gait,old_pose[t],t,wanted,wrist,
                                                      contact[i],depth,points,previous)
                if issue:
                    break
                tracks[t],poses[t] = track,solution
            if issue:
                break
        if issue:
            failures.append((angle,issue))
            continue

        for t,(palm,wrist,offsets) in enumerate(tracks):
            if any(timing[0][0]<=t<=timing[-1][0] for timing in DEPTHS):
                continue
            for _ in range(3):
                penetration = tree_depth(tree,offsets,wrist)
                if penetration<=-.015:
                    break
                wrist -= DIRECTION*(penetration+.024)
                options,issue = natural_wrist(rig,local,gait,old_pose[t],palm,wrist,t)
                if issue:
                    break
                old = poses[t]
                solution = min(options,key=lambda e:e[0]+(e[1]-old[1]).length_squared*90.)
                offsets = [solution[7]@p for p in points]
                palm = solution[7]
                tracks[t],poses[t] = (palm,wrist,offsets),solution
            if issue:
                break
        if issue:
            failures.append((angle,issue))
            continue

        world = max(p[4] for p in poses)
        local_flex = max(p[5] for p in poses)
        twist = max(p[6] for p in poses)
        on_floor = min((wrist+v).z for palm,wrist,offsets in tracks for v in offsets)
        chop_depth = [tree_depth(tree,tracks[t][2],tracks[t][1]) for t in (19,51)]
        penalty = 18*max(0.,world-44.)+10*max(0.,local_flex-44.)+8*max(0.,twist-27.)
        objective = penalty+sum(p[0] for p in poses)/len(poses)+max(0.,.09-on_floor)*440.
        results.append((objective,angle,turn,tracks,transfer,contact,poses,
                        [world,local_flex,twist],on_floor,chop_depth))
    assert results,failures
    chosen = min(results,key=lambda x:x[0])
    metrics = [[i[1],*[round(a,1) for a in i[7]],round(i[8],3)] for i in results]
    return chosen,metrics,failures


def protect_axe(scene,axe):
    keep = bpy.data.collections.new("Reserva oculta · hacha anterior_backup")
    scene.collection.children.link(keep)
    previous = axe.copy()
    previous.name = "Hacha original_backup"
    keep.objects.link(previous)
    for obj in axe.children:
        backup = obj.copy()
        backup.name = obj.name+"_backup"
        if obj.data:
            backup.data = obj.data.copy()
        keep.objects.link(backup)
        backup.parent = previous
    keep.hide_viewport = True
    keep.hide_render = True


def write_action(curves,rig,poses):
    eulers = {}
    for i,pose in enumerate(poses):
        if i==0:
            for name,q in zip(BONES,pose[3]):
                eulers[name] = [q.to_euler("XYZ")]
            continue
        for name,q in zip(BONES,pose[3]):
            eulers[name].append(q.to_euler("XYZ",eulers[name][-1]))
    for name in BONES:
        eulers[name].append(eulers[name][0].copy())
        path = rig.pose.bones[name].path_from_id("rotation_euler")
        for i in range(3):
            curve = curves[(path,i)]
            keys = curve.keyframe_points
            assert len(keys)==PERIOD+1
            for t,key in enumerate(keys):
                assert abs(key.co.x-(1+t))<.001
                key.co.y = eulers[name][t][i]
                key.interpolation = "BEZIER"
                key.handle_left_type = "AUTO_CLAMPED"
                key.handle_right_type = "AUTO_CLAMPED"
            curve.update()


def axe_driver(obj,rig,path,index,before,after):
    fc = obj.driver_add(path,index)
    driver = fc.driver
    driver.type = "SCRIPTED"
    active = driver.variables.new()
    active.name = "size"
    active.type = "SINGLE_PROP"
    target = active.targets[0]
    target.id = rig
    target.data_path = f'animation_data.action["{SCALE_PROP}"]'
    target.use_fallback_value = True
    target.fallback_value = 1.
    # La dependencia temporal refresca la escala al cambiar de acción y reproducirla.
    driver.expression = f"{before:.10f}+({after-before:.10f})*(size-1)/{FACTOR-1:.6f}+0*frame"
    assert driver.is_simple_expression


def apply_axe(axe,rig,action,hand_world,grip,turn):
    old = axe.matrix_basis.copy()
    root_to_hand = hand_world.inverted()@axe.matrix_world
    bridge = root_to_hand@old.inverted()
    deformation = (Matrix.Translation(grip)@turn.to_matrix().to_4x4()@
                   Matrix.Scale(FACTOR,4)@Matrix.Translation(-grip))
    large = bridge.inverted()@deformation@root_to_hand
    a,qa,sa = old.decompose()
    b,qb,sb = large.decompose()
    if qa.dot(qb)<0:
        qb.negate()
    axe.rotation_mode = "QUATERNION"
    axe.location,axe.rotation_quaternion,axe.scale = a,qa,sa
    action[SCALE_PROP] = FACTOR
    for path,old_values,new_values in (("location",a,b),("rotation_quaternion",qa,qb),("scale",sa,sb)):
        for i,pair in enumerate(zip(old_values,new_values)):
            axe_driver(axe,rig,path,i,*pair)


if __name__ != "lenador_chop_kinematics":
    source = Path(bpy.data.filepath)
    output = source.with_name(OUTPUT)
    assert source.name==SOURCE and not output.exists()
    gait = runpy.run_path(str(source.with_name("Lenador-Walk-Cojera.py")),run_name="lenador_locomotion")
    window = bpy.context.window
    scene = window.scene
    rig = scene.objects[RIG]
    chop = rig.animation_data.action
    axe = scene.objects[AXE]
    blade = scene.objects[BLADE]
    trunk = scene.objects[TRUNK]
    assert chop.name==ACTION and axe.parent==rig and axe.parent_bone=="hand.R"
    assert not axe.animation_data or not axe.animation_data.drivers
    curves,local,old_pose = read_action(rig,chop,gait)
    bpy.context.view_layer.update()
    hand_world = rig.matrix_world@rig.pose.bones["hand.R"].matrix
    blade_to_hand = hand_world.inverted()@blade.matrix_world
    grip = blade_to_hand@GRIP_IN_BLADE
    tool_axis = (blade_to_hand.to_3x3()@TOOL_NORMAL).normalized()
    blade_points = [blade_to_hand@v.co for v in blade.data.vertices]
    trunk_points = [trunk.matrix_world@v.co for v in trunk.data.vertices]
    trunk_faces = [tuple(p.vertices) for p in trunk.data.polygons]
    selected,metrics,failures = solve(rig,local,gait,old_pose,grip,tool_axis,blade_points,trunk_points,trunk_faces)
    _,grip_angle,turn,tracks,transfer,contacts,poses,angles,ground,depths = selected
    report = dict(grip_angle_deg=grip_angle,
                  flex_forearm_deg=round(angles[0],1),flex_local_deg=round(angles[1],1),
                  wrist_twist_deg=round(angles[2],1),blade_floor_m=round(ground,3),
                  bite_mm=[round(d*1000,1) for d in depths],tree_shift_m=round(transfer.length,3))

    if globals().get("REVIEW_ONLY",False):
        result = dict(candidates=metrics,failures=failures,**report)
    else:
        assert angles[0]<=45. and angles[1]<=45. and angles[2]<=30.
        assert ground>.045 and all(d>.008 for d in depths)
        if window.screen.is_animation_playing:
            bpy.ops.screen.animation_cancel(restore_frame=False)
        if bpy.data.is_dirty:
            checkpoint = Path(tempfile.mkdtemp(prefix="Lenador-antes-de-ajustar-Chop-"))/source.name
            bpy.ops.wm.save_as_mainfile(filepath=str(checkpoint),copy=True,relative_remap=False,compress=True)
        previous_actions = {a.name:bytes(a.deep_hash) for a in bpy.data.actions if a!=chop}
        backup = chop.copy()
        backup.name = ACTION+"_backup"
        backup.use_fake_user = True
        protect_axe(scene,axe)
        base_scale = axe.matrix_basis.to_scale().x
        apply_axe(axe,rig,chop,hand_world,grip,turn)
        write_action(curves,rig,poses)
        trunk.location += transfer
        marker = scene.objects.get("Contacto de la hoja · altura de prueba")
        if marker:
            marker.location = contacts[0]
        assert all(bytes(bpy.data.actions[name].deep_hash)==value for name,value in previous_actions.items())
        for frame in (1,20,52,71):
            scene.frame_set(frame)
            graph = bpy.context.evaluated_depsgraph_get()
            assert abs(axe.evaluated_get(graph).scale.x-base_scale*FACTOR)<.0001
            actual = blade.evaluated_get(graph).matrix_world@GRIP_IN_BLADE
            expected = (rig.matrix_world@rig.pose.bones["hand.R"].matrix)@grip
            assert (actual-expected).length<.0002,(frame,"agarre",actual,expected)
        animation = rig.animation_data
        chop_slot = animation.action_slot
        for index,name in enumerate(("Walk_Cojera","Run_Cojera"),2):
            animation.action = bpy.data.actions[name]
            animation.action_slot = animation.action.slots[0]
            scene.frame_set(index)
            graph = bpy.context.evaluated_depsgraph_get()
            assert abs(axe.evaluated_get(graph).scale.x-base_scale)<.0001,name
        animation.action = chop
        animation.action_slot = chop_slot
        scene.frame_set(1)
        assert rig.animation_data.action==chop
        bpy.ops.wm.save_as_mainfile(filepath=str(output),compress=True)
        result = dict(file=bpy.data.filepath,backup=backup.name,scale=FACTOR,**report)
