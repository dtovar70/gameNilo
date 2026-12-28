using UnityEditor;
using UnityEngine;

namespace GameTwo
{
    sealed class LenadorImport : AssetPostprocessor
    {
        const string Folder = "Assets/Resources/Lenador/";
        static readonly string[] Names = { "Walk_Cojera", "Run_Cojera", "Chop_Tree", "Search_Sniff", "Turn_Leave_DropLamp", "Axe_Strike" };
        static readonly int[] Frames = { 47, 29, 90, 120, 120, 35 };

        void OnPreprocessModel()
        {
            if (assetPath != Folder + "Lenador.fbx" && assetPath != Folder + "Farola.fbx" && assetPath != Folder + "Refugio.fbx") return;
            var model = (ModelImporter)assetImporter;
            bool actor = assetPath == Folder + "Lenador.fbx";
            model.animationType = actor ? ModelImporterAnimationType.Generic : ModelImporterAnimationType.None;
            model.materialImportMode = ModelImporterMaterialImportMode.ImportStandard;
            model.materialLocation = ModelImporterMaterialLocation.InPrefab;
            model.importAnimation = actor;
            model.importCameras = false;
            model.importLights = false;
            model.bakeAxisConversion = true;
            model.globalScale = .01f;
            model.optimizeGameObjects = false;
            model.preserveHierarchy = true;
            model.animationCompression = ModelImporterAnimationCompression.Off;
            if (!actor) return;
            model.avatarSetup = ModelImporterAvatarSetup.CreateFromThisModel;

            var clips = new ModelImporterClipAnimation[Names.Length];
            int first = 1;
            for (int i = 0; i < clips.Length; i++)
            {
                bool cycle = i < 2;
                clips[i] = new ModelImporterClipAnimation
                {
                    name = Names[i],
                    takeName = "LenadorTimeline",
                    firstFrame = first,
                    lastFrame = first + Frames[i] - 1,
                    loopTime = cycle,
                    lockRootRotation = true,
                    lockRootHeightY = true,
                    lockRootPositionXZ = true,
                    keepOriginalOrientation = true,
                    keepOriginalPositionY = true,
                    keepOriginalPositionXZ = true
                };
                first += Frames[i];
            }
            model.clipAnimations = clips;
        }

        Material OnAssignMaterialModel(Material material, Renderer renderer)
        {
            if (assetPath != Folder + "Lenador.fbx" && assetPath != Folder + "Farola.fbx" && assetPath != Folder + "Refugio.fbx") return null;
            if (material.name == "LenadorCuerpo")
                return AssetDatabase.LoadAssetAtPath<Material>(Folder + "LenadorCuerpo.mat");
            if (renderer.name == "Tala_Hojas" || renderer.name == "Refugio_Hojas")
                return AssetDatabase.LoadAssetAtPath<Material>("Assets/Bosque/Ramas y helechos.mat");
            if (renderer.name == "Tala_MaderaExpuesta")
                return AssetDatabase.LoadAssetAtPath<Material>(Folder + "TalaMaderaExpuesta.mat");
            if (renderer.name == "TroncoDeTala" || renderer.name.StartsWith("Tala_Raiz_"))
                return AssetDatabase.LoadAssetAtPath<Material>(Folder + "TalaCorteza.mat");
            if (renderer.name.StartsWith("Refugio_Roca"))
                return AssetDatabase.LoadAssetAtPath<Material>("Assets/Bosque/Peñas del barranco.mat");
            if (renderer.name.StartsWith("Tala_") || renderer.name.StartsWith("Refugio_"))
                return AssetDatabase.LoadAssetAtPath<Material>("Assets/Bosque/Corteza y raíces.mat");
            if (material.name.StartsWith("Farola") && (material.name.Contains("ámbar") || material.name.Contains("llama")))
                return AssetDatabase.LoadAssetAtPath<Material>(Folder + "FarolaAmbar.mat");
            return null;
        }

        void OnPostprocessMaterial(Material material)
        {
            if (assetPath != Folder + "Lenador.fbx" || !material.name.StartsWith("Hacha")) return;
            bool wood = material.name.Contains("madera");
            bool edge = material.name.Contains("filo");
            material.color = wood ? new Color(.14f, .088f, .052f) :
                edge ? new Color(.31f, .30f, .28f) : new Color(.20f, .18f, .15f);
            material.SetFloat("_Metallic", wood ? 0f : .47f);
            material.SetFloat("_Glossiness", edge ? .28f : .18f);
        }
    }
}
