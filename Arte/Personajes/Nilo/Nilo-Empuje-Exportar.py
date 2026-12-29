"""Hornea el empuje aprobado como un FBX de esqueleto para Unity."""

from pathlib import Path
import sys

import bpy

directory = Path(sys.argv[sys.argv.index("--") + 1])
scene = bpy.context.scene
rig = next(obj for obj in scene.objects if obj.type == "ARMATURE" and obj.animation_data
           and obj.animation_data.action and obj.animation_data.action.name == "Nilo · Empujar piedra")
assert scene.render.fps == 24 and tuple(rig.animation_data.action.frame_range) == (1., 51.)
if bpy.context.mode != "OBJECT":
    bpy.ops.object.mode_set(mode="OBJECT")
bpy.ops.object.select_all(action="DESELECT")
bpy.context.view_layer.objects.active = rig
rig.select_set(True)
rig.name = "NiloRig"
rig.animation_data.use_nla = False
bpy.ops.export_scene.fbx(filepath=str(directory / "NiloEmpuje.fbx"), use_selection=True, object_types={"ARMATURE"},
    axis_forward="-Z", axis_up="Y", apply_scale_options="FBX_SCALE_UNITS", add_leaf_bones=False,
    bake_anim=True, bake_anim_use_nla_strips=False, bake_anim_use_all_actions=False, bake_anim_simplify_factor=0.)
print("EMPUJE: curvatura aprobada exportada; 51 fotogramas a 24 fps.", flush=True)
