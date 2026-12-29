using UnityEngine;

namespace GameTwo
{
    internal static class ForestServicePlate
    {
        internal static void Place(Transform parent, Vector3 location, Quaternion rotation, float scale)
        {
            var model = Resources.Load<GameObject>("Claro/PlacaDeServicio");
            var finish = Resources.Load<Material>("Claro/PatinaPlaca");
            if (!model || !finish) return;

            Transform plaque = new GameObject("Placa de servicio").transform;
            plaque.SetParent(parent, false);
            plaque.SetLocalPositionAndRotation(location, rotation);
            plaque.localScale = Vector3.one * scale;
            Object.Instantiate(model, plaque, false);
            foreach (Renderer piece in plaque.GetComponentsInChildren<Renderer>())
                piece.sharedMaterial = finish;
        }
    }
}
