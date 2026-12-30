using UnityEditor;

namespace GameTwo
{
    sealed class ForestNetsImport : AssetPostprocessor
    {
        void OnPreprocessModel()
        {
            const string folder = "Assets/Resources/Claro/";
            bool nets = assetPath == folder + "RedesDelSendero.fbx";
            if (!nets && assetPath != folder + "PiedraRedSendero.fbx" &&
                assetPath != folder + "BotellaRedSendero.fbx") return;

            var model = (ModelImporter)assetImporter;
            model.importAnimation = false;
            model.importCameras = false;
            model.importLights = false;
            model.importBlendShapes = nets;
            model.preserveHierarchy = true;
            model.isReadable = assetPath == folder + "PiedraRedSendero.fbx";
            model.materialImportMode = ModelImporterMaterialImportMode.None;
            model.indexFormat = ModelImporterIndexFormat.UInt32;
        }
    }
}
