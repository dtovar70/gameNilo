"""Anima el retroceso, el apoyo de la mano y la caída lateral de Nilo."""

import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Quaternion, Vector

ACTION = "Derrota · caída lateral"
FIRST, LAST = 1, 43
UP = Vector((0., 0., 1.))
AXES = (Vector((1., 0., 0.)), Vector((0., 1., 0.)), UP)

# Cadera en metros. La mano derecha entra en contacto antes del hombro.
BODY = (
    (1, (0., .014, .344, 1., -4., 0.)),
    (4, (-.011, .073, .355, -12., -8., -6.)),
    (7, (-.037, .160, .329, -23., -11., -13.)),
    (10, (-.072, .218, .288, -28., -15., -24.)),
    (13, (-.116, .268, .230, -24., -22., -38.)),
    (16, (-.164, .307, .174, -19., -30., -53.)),
    (19, (-.218, .340, .145, -14., -36., -67.)),
    (20, (-.232, .348, .134, -13., -38., -71.)),
    (22, (-.255, .360, .115, -10., -40., -77.)),
    (26, (-.279, .373, .117, -9., -41., -80.)),
    (34, (-.293, .380, .113, -8., -42., -83.)),
    (39, (-.294, .381, .113, -8., -42., -83.)),
    (LAST, (-.294, .381, .113, -8., -42., -83.)),
)

# Tobillo X/Y, altura de la suela, balanceo, giro y apoyo lateral.
BOOTS = {
    "L": (
        (1, (.062, -.014, 0., 0., -3., 0.)),
        (7, (.062, -.014, 0., 0., -3., 0.)),
        (10, (.058, -.007, 0., -7., -3., -5.)),
        (14, (.035, .037, .023, -17., -12., -12.)),
        (18, (.005, .081, .049, -22., -20., -25.)),
        (23, (-.025, .130, .031, -20., -22., -46.)),
        (32, (-.057, .151, .021, -16., -22., -54.)),
        (39, (-.062, .152, .021, -16., -22., -54.)),
        (LAST, (-.062, .152, .021, -16., -22., -54.)),
    ),
    "R": (
        (1, (-.069, .040, 0., 0., 4., 0.)),
        (4, (-.093, .110, .052, 7., 1., 2.)),
        (7, (-.132, .251, 0., 0., -11., 0.)),
        (12, (-.132, .251, 0., 9., -13., -6.)),
        (17, (-.140, .248, 0., 14., -18., -12.)),
        (23, (-.175, .231, .008, 10., -25., -32.)),
        (33, (-.203, .208, .003, 5., -31., -47.)),
        (39, (-.204, .206, .003, 5., -31., -47.)),
        (LAST, (-.204, .206, .003, 5., -31., -47.)),
    ),
}

# Muñeca derecha y dirección de los dedos. El contacto queda fijo en el suelo.
RIGHT_HAND = (
    (1, (-.158, -.077, .435, .14, -.52, -.66)),
    (4, (-.186, -.147, .550, -.13, -.50, .56)),
    (7, (-.264, -.058, .476, -.64, -.45, .03)),
    (10, (-.309, .118, .355, -.70, -.44, -.46)),
    (13, (-.353, .259, .219, -.52, -.65, -.52)),
    (16, (-.392, .382, .083, -.50, -.83, -.18)),
    (19, (-.416, .466, .017, -.59, -.81, -.04)),
    (22, (-.416, .466, .010, -.59, -.81, -.03)),
    (27, (-.477, .468, .011, -.71, -.73, -.09)),
    (36, (-.494, .472, .006, -.73, -.70, -.10)),
    (LAST, (-.494, .472, .006, -.73, -.70, -.10)),
)

# Mano izquierda respecto a la cadera, a salvo de la cara en el retroceso.
LEFT_HAND = (
    (1, (.153, -.077, .111)),
    (4, (.174, -.135, .235)),
    (8, (.240, -.075, .216)),
    (13, (.250, -.012, .148)),
    (19, (.181, -.091, .132)),
    (25, (.141, -.108, .104)),
    (35, (.125, -.108, .080)),
    (LAST, (.125, -.108, .080)),
)

SECONDARY = (
    (1, (0., 0., 0., 0., 0.)),
    (4, (-9., 4., 8., -5., 3.)),
    (7, (-10., 5., -2., -7., 6.)),
    (12, (7., -5., 17., -9., -7.)),
    (17, (12., -9., 14., -5., -10.)),
    (22, (7., -3., 9., -3., 4.)),
    (27, (3., -2., 13., -4., -3.)),
    (36, (1., -2., 10., -3., 0.)),
    (LAST, (1., -2., 10., -3., 0.)),
)


def turn(pitch, yaw, roll):
    return (Quaternion(AXES[2], math.radians(yaw)) @ Quaternion(AXES[1], math.radians(roll))
            @ Quaternion(AXES[0], math.radians(pitch)))


def ease(start, end, frame):
    value = max(0., min(1., (frame - start) / (end - start)))
    return value * value * (3. - 2. * value)


def interpolate(keys, frame):
    def slope(previous, following):
        return 2. * previous * following / (previous + following) if previous * following > 0. else 0.

    for index, ((start, a), (end, b)) in enumerate(zip(keys, keys[1:])):
        if frame > end:
            continue
        t = (frame - start) / (end - start)
        duration = end - start
        previous = keys[index - 1] if index else None
        following = keys[index + 2] if index + 2 < len(keys) else None
        result = []
        for channel, (x, y) in enumerate(zip(a, b)):
            speed = (y - x) / duration
            before = slope((x - previous[1][channel]) / (start - previous[0]), speed) if previous else 0.
            after = slope(speed, (following[1][channel] - y) / (following[0] - end)) if following else 0.
            result.append(x * (2*t**3 - 3*t*t + 1) + y * (3*t*t - 2*t**3) +
                          duration * (before * (t**3 - 2*t*t + t) + after * (t**3 - t*t)))
        return result
    return keys[-1][1]


def dominant_points(body, rig, names, center):
    indices = {group.index for group in body.vertex_groups if any(group.name.startswith(name) for name in names)}
    to_rig = rig.matrix_world.inverted() @ body.matrix_world
    return [to_rig @ vertex.co - center for vertex in body.data.vertices
            if sum(group.weight for group in vertex.groups if group.group in indices) > .83]


class Pose:
    def __init__(self, rig, rotation, hips):
        self.rest = {bone.name: bone.matrix_local.copy() for bone in rig.data.bones}
        self.parents = {bone.name: bone.parent.name for bone in rig.data.bones if bone.parent}
        self.pose = {}
        self.keys = {}
        root = "Raíz"
        # Girar alrededor de la pelvis evita que todo el muñeco pivote sobre un pie.
        displacement = hips - rotation @ self.rest["Cadera"].translation
        self.set_matrix(root, Matrix.Translation(displacement) @ rotation.to_matrix().to_4x4() @ self.rest[root])

    def base(self, name):
        if name not in self.parents:
            return self.rest[name]
        parent = self.parents[name]
        return self.matrix(parent) @ self.rest[parent].inverted() @ self.rest[name]

    def matrix(self, name):
        return self.pose[name] if name in self.pose else self.base(name)

    def set_matrix(self, name, world):
        self.keys[name] = self.base(name).inverted() @ world
        self.pose[name] = world

    def offset(self, name, rotation):
        rest = self.rest[name].to_quaternion()
        local = rest.inverted() @ rotation @ rest
        self.set_matrix(name, self.base(name) @ local.to_matrix().to_4x4())

    def orient(self, name, rotation):
        self.set_matrix(name, Matrix.Translation(self.base(name).translation) @ rotation.to_matrix().to_4x4())

    def aim(self, name, target):
        rest = self.base(name)
        existing = rest.to_quaternion()
        direction = (target - rest.translation).normalized()
        change = (existing @ AXES[1]).rotation_difference(direction)
        self.orient(name, change @ existing)

    def limb(self, upper, lower, extremity, target, guide, end_rotation):
        origin = self.base(upper).translation
        a = (self.rest[lower].translation - self.rest[upper].translation).length
        b = (self.rest[extremity].translation - self.rest[lower].translation).length
        path = target - origin
        distance = max(abs(a - b) + .003, min(path.length, a + b - .004))
        direction = path.normalized()
        target = origin + direction * distance
        bend = guide - direction * guide.dot(direction)
        if bend.length_squared < .0001:
            bend = UP - direction * direction.z
        joint_forward = (a*a - b*b + distance*distance) / (2.*distance)
        joint_side = math.sqrt(max(0., a*a - joint_forward*joint_forward))
        joint = origin + direction * joint_forward + bend.normalized() * joint_side
        self.aim(upper, joint)
        self.aim(lower, target)
        self.orient(extremity, end_rotation)


def flat_hand(rest_axis, dorsal_axis, direction):
    def basis(long, dorsal):
        long = long.normalized()
        across = long.cross(dorsal).normalized()
        dorsal = across.cross(long).normalized()
        return Matrix((across, long, dorsal)).transposed()

    return (basis(direction, UP) @ basis(rest_axis, dorsal_axis).inverted()).to_quaternion()


def animate(rig, body, scene):
    bones = rig.data.bones
    animation = rig.animation_data_create()
    animation.use_nla = False
    action = bpy.data.actions.new(ACTION)
    action.use_fake_user = True
    animation.action = action
    boots = {}
    for side in ("L", "R"):
        pivot = bones["Pie." + side].head_local
        points = dominant_points(body, rig, ("Pie." + side, "Dedos." + side), pivot)
        assert len(points) > 30
        boots[side] = points
    right_wrist = bones["Mano.R"].head_local
    right_points = dominant_points(body, rig, ("Mano.R", "Medio.", "Índice."), right_wrist)
    assert len(right_points) > 20
    long = bones["Mano.R"].tail_local - right_wrist
    across = bones["Índice.Base.R"].head_local - bones["Medio.Base.R"].head_local
    dorsal = long.cross(across)
    written = {}

    for frame in range(FIRST, LAST + 1):
        x, y, z, pitch, yaw, roll = interpolate(BODY, frame)
        orientation = turn(pitch, yaw, roll)
        hips = Vector((x, y, z))
        pose = Pose(rig, orientation, hips)
        recoil, twist, tuck, head_turn, bag = interpolate(SECONDARY, frame)
        pose.offset("Cadera", turn(recoil * .16, twist * -.25, 0.))
        pose.offset("Columna", turn(recoil * .48, twist * .46, -2.))
        pose.offset("Pecho", turn(recoil * .62, twist * .75, -2.))
        pose.offset("Cuello", turn(tuck * .33, head_turn * .42, 3.))
        pose.offset("Cabeza", turn(tuck * .69, head_turn, 5.))
        pose.offset("Mochila", turn(bag, -.36 * bag, bag * .21))
        pose.offset("Clavícula.R", turn(-.27 * recoil, .32 * twist, -4.))
        pose.offset("Clavícula.L", turn(.25 * recoil, -.28 * twist, 2.))

        for side in ("L", "R"):
            x, y, lift, toe, swivel, lean = interpolate(BOOTS[side], frame)
            tilt = turn(toe, swivel, lean)
            z = .004 + lift - min((tilt @ point).z for point in boots[side])
            guide = Vector((.17 if side == "L" else -.24, -1., 0.))
            guide = guide.lerp(Vector((.20, -.56, 1.) if side == "L" else (-.38, -.78, .16)),
                               ease(10., 23., frame))
            pose.limb("Muslo." + side, "Pantorrilla." + side, "Pie." + side, Vector((x, y, z)), guide,
                      tilt @ bones["Pie." + side].matrix_local.to_quaternion())

        local_left = Vector(interpolate(LEFT_HAND, frame))
        left_hand = orientation @ turn(10., -10., 16.) @ bones["Mano.L"].matrix_local.to_quaternion()
        pose.limb("Brazo.L", "Antebrazo.L", "Mano.L", hips + orientation @ local_left,
                  orientation @ Vector((.8, .52, -.32)), left_hand)

        x, y, palm_z, dx, dy, dz = interpolate(RIGHT_HAND, frame)
        plant = ease(12., 19., frame)
        align = flat_hand(long, dorsal, Vector((dx, dy, dz)))
        hand_rest = bones["Mano.R"].matrix_local.to_quaternion()
        turn_hand = (orientation @ turn(-13., 10., -20.)).slerp(align, plant)
        palm_low = min((turn_hand @ point).z for point in right_points)
        wrist_z = palm_z - palm_low * plant
        guide = Vector((-.85, .73, -.30)).lerp(Vector((-.49, -.42, .92)), ease(17., 26., frame))
        pose.limb("Brazo.R", "Antebrazo.R", "Mano.R", Vector((x, y, wrist_z)), guide, turn_hand @ hand_rest)

        relax = ease(23., 36., frame)
        for finger in ("Índice", "Medio"):
            pose.offset(finger + ".Base.R", turn(7. * relax, 0., 0.))
            pose.offset(finger + ".Punta.R", turn(9. * relax, 0., 0.))

        for bone in rig.pose.bones:
            location, rotation, _ = pose.keys.get(bone.name, Matrix.Identity(4)).decompose()
            if bone.name in written:
                rotation.make_compatible(written[bone.name])
            written[bone.name] = rotation.copy()
            bone.rotation_mode = "QUATERNION"
            bone.rotation_quaternion = rotation
            bone.location = location
            bone.scale = (1., 1., 1.)
            bone.keyframe_insert(data_path="rotation_quaternion", frame=frame, group=bone.name)
            if bone.name == "Raíz":
                bone.keyframe_insert(data_path="location", frame=frame, group=bone.name)

    channels = action.layers[0].strips[0].channelbags[0]
    for curve in channels.fcurves:
        for key in curve.keyframe_points:
            key.interpolation = "BEZIER"
            key.handle_left_type = key.handle_right_type = "AUTO_CLAMPED"
    scene.frame_start, scene.frame_end = FIRST, LAST
    scene.render.fps = 24
    scene.use_preview_range = False
    return action


def prepare_review(rig, scene):
    layer = bpy.context.view_layer
    for obj in list(bpy.context.selected_objects):
        obj.select_set(False)
    rig.hide_set(False)
    rig.select_set(True)
    layer.objects.active = rig
    for marker in list(scene.timeline_markers):
        scene.timeline_markers.remove(marker)
    for name, frame in (("Impacto", 1), ("Paso atrás", 7), ("Busca apoyo", 13),
                        ("Palma al suelo", 21), ("Caída de costado", 22), ("Reposo", 36)):
        scene.timeline_markers.new(name, frame=frame)

    # Plano de revisión ajustado al origen del rig. Los props de escalada quedan fuera.
    mesh = bpy.data.meshes.new("Superficie de apoyo")
    mesh.from_pydata([(-3., -3., -.002), (3., -3., -.002),
                     (3., 3., -.002), (-3., 3., -.002)], [], [(0, 1, 2, 3)])
    floor = bpy.data.objects.new("Suelo · caída de Nilo", mesh)
    scene.collection.objects.link(floor)
    floor.matrix_world = rig.matrix_world.copy()
    material = bpy.data.materials.new("Suelo de revisión · gris humo")
    material.diffuse_color = (.095, .116, .126, 1.)
    mesh.materials.append(material)

    center = rig.matrix_world @ Vector((-.27, .28, .42))
    window = bpy.context.window
    window.workspace = bpy.data.workspaces["Layout"]
    for area in window.screen.areas:
        if area.type == "DOPESHEET_EDITOR":
            area.spaces.active.mode = "ACTION"
        if area.type != "VIEW_3D":
            continue
        view = area.spaces.active
        view.overlay.show_overlays = False
        view.shading.type = "SOLID"
        view.shading.color_type = "TEXTURE"
        view.shading.light = "STUDIO"
        view.shading.studio_light = "paint.sl"
        view.region_3d.view_perspective = "ORTHO"
        view.region_3d.view_location = center
        view.region_3d.view_rotation = Vector((2.2, -3.7, 1.55)).to_track_quat("Z", "Y")
        view.region_3d.view_distance = 2.65
    scene.frame_set(FIRST)
    layer.update()
    return floor


def export_fbx(rig, filename):
    bpy.ops.object.select_all(action="DESELECT")
    rig.name = "NiloRig"
    rig.parent = None
    rig.matrix_world = Matrix.Identity(4)
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.export_scene.fbx(filepath=str(filename), use_selection=True, object_types={"ARMATURE"},
                             axis_forward="-Z", axis_up="Y", add_leaf_bones=False,
                             apply_scale_options="FBX_SCALE_UNITS",
                             bake_anim=True, bake_anim_use_nla_strips=False,
                             bake_anim_use_all_actions=False, bake_anim_simplify_factor=0.)


def create():
    destination = Path(sys.argv[sys.argv.index("--") + 1])
    destination.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    if bpy.context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    rig = next(obj for obj in scene.objects if obj.type == "ARMATURE" and "Cabeza" in obj.data.bones and obj.visible_get())
    body = scene.objects["Nilo"]
    assert any(mod.type == "ARMATURE" and mod.object == rig for mod in body.modifiers)
    assert not bpy.data.actions.get(ACTION)
    animate(rig, body, scene)
    prepare_review(rig, scene)
    bpy.ops.wm.save_as_mainfile(filepath=str(destination / "Nilo-Derrota.blend"), compress=True, copy=True)
    export_fbx(rig, destination / "Nilo-Derrota.fbx")
    print(f"NILO DERROTA {LAST - FIRST + 1} poses a 24 fps", flush=True)


if __name__ == "__main__":
    create()
