"""Modela la estaca de suelo y el amarre donde termina el cabo del rescate."""

from math import cos, pi, sin, tau
from pathlib import Path
from runpy import run_path
import sys

import bpy


HERE = Path(__file__).resolve().parent
TOOLS = run_path(str(HERE.parents[1] / 'Bosque' / 'Red-de-captura.py'))
game, coord = TOOLS['game'], TOOLS['coord']
Mesh, tube, material = TOOLS['Mesh'], TOOLS['tube'], TOOLS['material']


def wood(group):
    stake = Mesh()
    shaft = [game(.038, -.29, -.032), game(.014, -.18, -.024), game(0, -.08, -.014),
             game(.008, .02, 0), game(.015, .18, -.009), game(.023, .35, -.012),
             game(.033, .48, -.016), game(.04, .57, -.014)]
    widths = [.014, .047, .079, .103, .107, .099, .091, .094]
    tube(stake, [shaft], widths, (.36, .29, .208), 13, 3.)
    # The battered head is offset and broader than the shaft.
    head = [game(.04, .559, -.014), game(.042, .586, -.015), game(.036, .66, -.021),
            game(.018, .692, -.012)]
    tube(stake, [head], [.097, .135, .122, .100], (.425, .346, .255), 12, 3.8)
    for i, angle in enumerate((.55, 2.6, 3.75, 5.12)):
        radius = .089
        dx, dz = cos(angle), sin(angle)
        vein = [game(.02 + dx * radius, .075 + .037*i, -.012 + dz * radius),
                game(.024 + dx * (radius+.012), .25 + .03*i, -.014 + dz * (radius+.012)),
                game(.033 + dx * radius, .43 + .018*i, -.016 + dz * radius)]
        tube(stake, [vein], [.005, .011, .003], (.30, .244, .185), 6)
    finish = material('Madera húmeda · estaca hendida', (.063,.037,.02), (.21,.142,.081), .92, .35, 18)
    stake.finish('Estaca clavada', finish, group)


def hitch(group):
    rope = Mesh()
    for i, y in enumerate((.477,.518,.551)):
        path = []
        for j in range(27):
            t = j/26
            a = tau*t + .18*i
            radius = .106 + .008*sin(a*2. + i)
            path.append(game(.034 + radius*cos(a), y + .012*sin(a+i), -.018 + radius*sin(a)))
        tube(rope, [path], [.015+.003*sin(pi*j/26) for j in range(27)], (.53,.474,.386), 8, 7)
    eye = game(.116,.527,.078)
    # The crossed ends and the attachment point coincide where the cable meets the tie.
    for path in (
        [game(.114,.477,.063),game(.139,.491,.081),eye,game(.120,.559,.064),game(.085,.552,.053)],
        [game(.081,.552,.087),eye,game(.105,.504,.098),game(.088,.465,.096),game(.068,.436,.080)]
    ):
        tube(rope, [path], [.012,.018,.018,.015,.008], (.57,.51,.421), 8, 6)
    fiber = material('Lazada de cuerda húmeda', (.115,.088,.061), (.35,.296,.225), .89, .26, 51)
    rope.finish('Lazada en la estaca', fiber, group)
    marker = bpy.data.objects.new('Ojo del amarre', None)
    # Use a visible axis in the editable Blender file and a transform in Unity.
    marker.empty_display_type = 'PLAIN_AXES'
    marker.empty_display_size = .065
    marker.location = coord(eye)
    group.objects.link(marker)


def main(target):
    scene = bpy.data.scenes.new('Estaca y nudo del rescate')
    bpy.context.window.scene = scene
    group = bpy.data.collections.new('Estaca inferior')
    scene.collection.children.link(group)
    wood(group)
    hitch(group)
    for area in bpy.context.screen.areas:
        if area.type == 'VIEW_3D':
            area.spaces.active.region_3d.view_location = (0, 0, .28)
            area.spaces.active.region_3d.view_distance = 2.3
            area.spaces.active.shading.color_type = 'MATERIAL'
    target.mkdir(parents=True,exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(target / 'Trampa-Estaca.blend'),compress=True)
    bpy.ops.object.select_all(action='DESELECT')
    for obj in group.objects:
        assert not obj.modifiers or obj.type != 'MESH'
        obj.select_set(True)
    bpy.context.view_layer.objects.active = group.objects['Estaca clavada']
    bpy.ops.export_scene.fbx(filepath=str(target/'EstacaCabo.fbx'),use_selection=True,
        object_types={'EMPTY','MESH'},use_mesh_modifiers=True,axis_forward='-Z',axis_up='Y',
        apply_scale_options='FBX_SCALE_UNITS',colors_type='LINEAR',mesh_smooth_type='FACE',
        use_triangles=True,bake_anim=False)


if __name__ == '__main__':
    main(Path(sys.argv[sys.argv.index('--')+1]))
