using System.IO;
using UnityEditor;
using UnityEditor.Build;
using UnityEditor.Build.Reporting;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;

namespace GameTwo.Editor
{
    [InitializeOnLoad]
    static class LaundryBuild
    {
        const string TitleScenePath = "Assets/Scenes/Portada.unity";
        const string ForestScenePath = "Assets/Scenes/Bosque.unity";
        const string LaundryScenePath = "Assets/Scenes/Lavanderia.unity";

        static LaundryBuild()
        {
            EditorApplication.delayCall += () =>
            {
                if (!EditorApplication.isPlayingOrWillChangePlaymode &&
                    string.IsNullOrEmpty(EditorSceneManager.GetActiveScene().path) &&
                    !EditorSceneManager.GetActiveScene().isDirty)
                    OpenTitle();
            };
        }

        [MenuItem("Game 2/Abrir portada")]
        static void OpenTitle() => OpenScene(TitleScenePath);

        [MenuItem("Game 2/Abrir bosque")]
        static void OpenForest() => OpenScene(ForestScenePath);

        [MenuItem("Game 2/Abrir lavandería")]
        static void OpenLaundry() => OpenScene(LaundryScenePath);

        static void OpenScene(string path)
        {
            if (EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo())
                EditorSceneManager.OpenScene(path);
        }

        [MenuItem("Game 2/Compilar/Windows x64")]
        static void Windows() => Build(BuildTarget.StandaloneWindows64, BuildTargetGroup.Standalone,
            "Builds/Windows/Lavanderia.exe");

        [MenuItem("Game 2/Compilar/Android APK")]
        static void Android()
        {
            if (!InstallCheck(BuildTargetGroup.Android, BuildTarget.Android)) return;
            PlayerSettings.SetScriptingBackend(NamedBuildTarget.Android, ScriptingImplementation.IL2CPP);
            PlayerSettings.Android.targetArchitectures = AndroidArchitecture.ARM64;
            PlayerSettings.Android.minSdkVersion = AndroidSdkVersions.AndroidApiLevel26;
            PlayerSettings.SetUseDefaultGraphicsAPIs(BuildTarget.Android, false);
            PlayerSettings.SetGraphicsAPIs(BuildTarget.Android, new[] { GraphicsDeviceType.OpenGLES3 });
            EditorUserBuildSettings.buildAppBundle = false;
            Build(BuildTarget.Android, BuildTargetGroup.Android, "Builds/Android/Lavanderia.apk");
        }

        static bool InstallCheck(BuildTargetGroup group, BuildTarget target)
        {
            if (BuildPipeline.IsBuildTargetSupported(group, target)) return true;
            EditorUtility.DisplayDialog("Módulo de Unity pendiente",
                "Agrega desde Unity Hub el módulo de compilación para " + target + ".", "Cerrar");
            return false;
        }

        static void Build(BuildTarget target, BuildTargetGroup group, string output)
        {
            if (!InstallCheck(group, target) || !EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) return;
            Directory.CreateDirectory(Path.GetDirectoryName(output));
            BuildReport report = BuildPipeline.BuildPlayer(new BuildPlayerOptions
            {
                scenes = new[] { TitleScenePath, ForestScenePath, LaundryScenePath },
                locationPathName = output,
                target = target,
                targetGroup = group,
                options = BuildOptions.None
            });
            if (report.summary.result == BuildResult.Succeeded)
                EditorUtility.RevealInFinder(output);
            else
                Debug.LogError("Compilación de Game 2 · " + report.summary.result);
        }
    }
}
