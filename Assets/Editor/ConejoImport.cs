using UnityEditor;

namespace GameTwo
{
    sealed class ConejoImport : AssetPostprocessor
    {
        const string Folder = "Assets/Resources/Conejo/";
        static readonly string[] Names = { "Conejo_Correr", "Conejo_Atrapado", "Conejo_Caida_TrampaRota", "Conejo_Agradecer",
            "Conejo_Atento", "Conejo_Huir" };
        static readonly int[] Frames = { 29, 73, 112, 92, 61, 64 };

        void OnPreprocessModel()
        {
            bool actor = assetPath == Folder + "ConejoAnimado.fbx";
            bool net = assetPath == Folder + "RedRescate.fbx";
            bool stake = assetPath == Folder + "EstacaCabo.fbx";
            if (!actor && !net && !stake) return;
            var model = (ModelImporter)assetImporter;
            model.animationType = stake ? ModelImporterAnimationType.None : ModelImporterAnimationType.Generic;
            model.importAnimation = !stake;
            model.importCameras = false;
            model.importLights = false;
            model.importBlendShapes = net;
            model.materialImportMode = ModelImporterMaterialImportMode.None;
            model.globalScale = 1f;
            model.preserveHierarchy = actor || stake;
            if (!actor) return;

            model.avatarSetup = ModelImporterAvatarSetup.CreateFromThisModel;
            model.optimizeGameObjects = false;
            model.animationCompression = ModelImporterAnimationCompression.Off;
            var clips = new ModelImporterClipAnimation[Names.Length];
            int first = 1;
            for (int i = 0; i < clips.Length; i++)
            {
                clips[i] = new ModelImporterClipAnimation
                {
                    name = Names[i], takeName = "ConejoTimeline",
                    firstFrame = first, lastFrame = first + Frames[i] - 1, loopTime = i < 2 || Names[i] == "Conejo_Atento",
                    lockRootRotation = true, lockRootHeightY = true, lockRootPositionXZ = true,
                    keepOriginalOrientation = true, keepOriginalPositionY = true, keepOriginalPositionXZ = true
                };
                first += Frames[i];
            }
            model.clipAnimations = clips;
        }
    }
}
