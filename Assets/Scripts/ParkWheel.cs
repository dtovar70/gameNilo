using System;
using System.Collections.Generic;
using UnityEngine;

namespace GameTwo
{
    internal sealed class ParkWheel
    {
        const int RenderLayer = 29;
        const float SecondsPerTurn = 96f;
        const float PosesPerSecond = 16f;

        // Pixel coordinates in the painted backdrop keep the miniature and foreground aligned.
        static readonly Vector2 ArtworkSize = new Vector2(1672f, 941f);
        static readonly Rect Placement = new Rect(937f, 232f, 398f, 444f);

        readonly Dictionary<Material, Material> materials = new Dictionary<Material, Material>();
        readonly Camera camera;
        readonly RenderTexture image;
        readonly Transform rotor;
        readonly Transform[] cabins;
        readonly Quaternion[] cabinRest;
        readonly Quaternion rotorRest;
        readonly Vector3 axle;
        int lastPose = -1;

        public ParkWheel(Transform parent)
        {
            var prefab = Resources.Load<GameObject>("Portada/Noria-Maqueta");
            var shader = Resources.Load<Shader>("Portada/Noria-Luz");
            if (prefab == null || shader == null)
            {
                Debug.LogError("Falta el modelo o el shader de la noria de la portada.");
                return;
            }

            var miniature = UnityEngine.Object.Instantiate(prefab, parent);
            Transform[] rig = miniature.GetComponentsInChildren<Transform>(true);
            rotor = Array.Find(rig, part => part.name == "Rotor");
            Transform direction = Array.Find(rig, part => part.name == "DireccionEje");
            cabins = Array.FindAll(rig, part => part.name.StartsWith("Cabina_", StringComparison.Ordinal));
            if (rotor == null || direction == null || cabins.Length == 0)
            {
                Debug.LogError("El modelo de la noria no contiene el rotor, el eje y las cabinas.");
                return;
            }

            axle = rotor.InverseTransformDirection(direction.position - rotor.position).normalized;
            rotorRest = rotor.localRotation;
            cabinRest = Array.ConvertAll(cabins, cabin => cabin.rotation);
            foreach (Transform part in rig) part.gameObject.layer = RenderLayer;
            foreach (Renderer renderer in miniature.GetComponentsInChildren<Renderer>())
                renderer.sharedMaterials = Array.ConvertAll(renderer.sharedMaterials, material => Shade(material, shader));

            image = new RenderTexture(432, 482, 24, RenderTextureFormat.ARGB32)
            {
                name = "Noria de la portada",
                filterMode = FilterMode.Bilinear,
                antiAliasing = 2
            };
            var view = new GameObject("Cámara de la maqueta");
            view.transform.SetParent(parent, false);
            view.transform.position = new Vector3(3.15f, 2.7f, -10.3f);
            view.transform.LookAt(new Vector3(0, 3.19f, 0));
            camera = view.AddComponent<Camera>();
            camera.enabled = false;
            camera.orthographic = true;
            camera.orthographicSize = 3.5f;
            camera.clearFlags = CameraClearFlags.SolidColor;
            camera.backgroundColor = Color.clear;
            camera.cullingMask = 1 << RenderLayer;
            camera.allowHDR = false;
            camera.targetTexture = image;
        }

        Material Shade(Material source, Shader shader)
        {
            if (materials.TryGetValue(source, out Material shaded)) return shaded;

            shaded = new Material(shader) { color = source.color };
            shaded.SetVector("_ArtworkBounds", new Vector4(Placement.x, Placement.y, Placement.width, Placement.height));
            materials.Add(source, shaded);
            return shaded;
        }

        public void Advance(float seconds)
        {
            if (camera == null) return;

            int pose = Mathf.FloorToInt(seconds * PosesPerSecond);
            if (pose == lastPose) return;
            lastPose = pose;
            float time = pose / PosesPerSecond;
            float angle = Mathf.Repeat(time / SecondsPerTurn, 1f) * 360f;
            rotor.localRotation = rotorRest * Quaternion.AngleAxis(angle, axle);
            Vector3 swingAxis = rotor.TransformDirection(axle);
            for (int i = 0; i < cabins.Length; i++)
            {
                float swing = Mathf.Sin(time * 1.06f + i * .71f) * 2.1f;
                cabins[i].rotation = Quaternion.AngleAxis(swing, swingAxis) * cabinRest[i];
            }
            camera.Render();
        }

        public void Draw(Rect artwork)
        {
            if (image == null) return;

            Vector2 scale = artwork.size / ArtworkSize;
            var display = new Rect(artwork.position + Placement.position * scale, Placement.size * scale);
            GUI.DrawTexture(display, image);
        }

        public void Release()
        {
            if (image != null)
            {
                if (camera != null) camera.targetTexture = null;
                image.Release();
                UnityEngine.Object.Destroy(image);
            }
            foreach (Material material in materials.Values) UnityEngine.Object.Destroy(material);
        }
    }
}
