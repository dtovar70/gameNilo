using System;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace GameTwo
{
    internal static class ForestSceneryCollisions
    {
        const string LayerName = "Entorno sólido";

        static readonly string[] SolidMeshPrefixes =
        {
            "Agarres ·", "Cauce · Peñasco", "Contrafuerte de la escarpa", "Corteza ·",
            "Escalada ·", "Fondo ·", "Musgo ·", "Pared ·", "Paredes ·", "Peña de ribera",
            "Piedras", "Puente · Tronco", "Raíces ·", "Relieve ·", "Suelo ·",
            "Troncos", "Árboles distantes del tramo oeste", "Ramas del tramo oeste"
        };

        internal static void AddTo(Scene scene, Collider crate)
        {
            foreach (var root in scene.GetRootGameObjects())
            {
                foreach (var mesh in root.GetComponentsInChildren<MeshFilter>())
                {
                    if (!IsSolidMesh(mesh.name)) continue;
                    var collision = AddCollider(mesh);
                    // These low stones border the existing four-way crate route.
                    if (crate && collision && mesh.name == "Piedras · Nido de la caja y bordes")
                        Physics.IgnoreCollision(crate, collision);
                }
            }
        }

        static bool IsSolidMesh(string name)
        {
            // The box at the ledge and the trunk below its moss already define these surfaces.
            if (name is "Pared · Escalón de piedra" or "Musgo · Mantos sobre la corteza") return false;
            if (name is "Tierra del tramo oeste" or "Rama") return true;
            return Array.Exists(SolidMeshPrefixes, prefix => name.StartsWith(prefix, StringComparison.Ordinal));
        }

        internal static MeshCollider AddCollider(MeshFilter part)
        {
            if (!part || !part.sharedMesh || !part.TryGetComponent<MeshRenderer>(out var renderer) ||
                !renderer.enabled || part.GetComponent<Collider>() || part.GetComponentInParent<Rigidbody>() ||
                part.GetComponentInParent<ForestRefuge>()) return null;
            if (part.transform.Find("Colisión · " + part.name)) return null;

            int layer = LayerMask.NameToLayer(LayerName);
            var proxy = new GameObject("Colisión · " + part.name);
            proxy.transform.SetParent(part.transform, false);
            proxy.layer = layer >= 0 ? layer : part.gameObject.layer;
            var collider = proxy.AddComponent<MeshCollider>();
            collider.sharedMesh = part.sharedMesh;
            return collider;
        }
    }
}
