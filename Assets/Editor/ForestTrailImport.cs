using UnityEditor;

namespace GameTwo
{
    sealed class ForestTrailImport : AssetPostprocessor
    {
        void OnPreprocessModel()
        {
            bool route = assetPath == "Assets/Resources/Claro/RepisasDelBosque.fbx";
            if (!route && assetPath != "Assets/Resources/Claro/BordeRocosoRellano.fbx" &&
                assetPath != "Assets/Resources/Claro/CajaDelBosque.fbx") return;

            var importer = (ModelImporter)assetImporter;
            importer.importAnimation = false;
            importer.importCameras = false;
            importer.importLights = false;
            importer.materialImportMode = ModelImporterMaterialImportMode.None;
            importer.preserveHierarchy = true;
            if (route) importer.indexFormat = ModelImporterIndexFormat.UInt32;
        }
    }
}
