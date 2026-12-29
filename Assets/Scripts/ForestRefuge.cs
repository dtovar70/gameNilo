using UnityEngine;

namespace GameTwo
{
    public sealed class ForestRefuge : MonoBehaviour
    {
        internal Vector3 Inward => transform.forward;
        internal Vector3 Mouth => GroundAt(transform.position - Inward * 1.10f);
        internal Vector3 Inside => GroundAt(transform.position + Inward * .35f);
        internal Vector3 Outside => GroundAt(transform.position - Inward * 1.39f);
        internal Vector3 WatchPoint => GroundAt(transform.position + new Vector3(.85f, 0f, -2.05f));
        internal Vector3 Checkpoint => GroundAt(transform.position + new Vector3(-2.65f, 0f, -1.35f));

        void Awake()
        {
            var model = Resources.Load<GameObject>("Lenador/Refugio");
            Instantiate(model, transform, false).name = "Peñas, raíces y hueco";
            StoneCollider("Pared izquierda", new Vector3(-1.12f, .61f, -.04f), new Vector3(1.01f, 1.39f, 1.26f));
            StoneCollider("Pared derecha", new Vector3(1.08f, .62f, .04f), new Vector3(.92f, 1.42f, 1.22f));
            StoneCollider("Techo bajo", new Vector3(0f, 1.51f, .14f), new Vector3(1.56f, .50f, 1.02f));
            StoneCollider("Fondo", new Vector3(0f, .61f, .92f), new Vector3(1.47f, 1.40f, .34f));
        }

        void StoneCollider(string name, Vector3 center, Vector3 size)
        {
            var stone = new GameObject(name);
            stone.transform.SetParent(transform, false);
            var collider = stone.AddComponent<BoxCollider>();
            collider.center = center;
            collider.size = size;
        }

        internal bool AtEntrance(Vector3 point)
        {
            Vector3 local = transform.InverseTransformPoint(point);
            return Mathf.Abs(local.x) < 1.01f && Mathf.Abs(local.y) < .60f && local.z > -1.85f && local.z < -.49f;
        }

        internal bool AtOpening(Vector3 point)
        {
            Vector3 local = transform.InverseTransformPoint(point);
            return Mathf.Abs(local.x) < .40f && local.z > -1.34f && local.z < -.28f && Mathf.Abs(local.y) < .6f;
        }

        internal Vector3 ApproachPoint(Vector3 point)
        {
            Vector3 local = transform.InverseTransformPoint(point);
            // Clear the sides of the opening before steering inward from either rock.
            return Mathf.Abs(local.x) > .35f && local.z > -1.06f
                ? GroundAt(transform.TransformPoint(new Vector3(local.x, 0f, -1.10f)))
                : Mouth;
        }

        internal static Vector3 GroundAt(Vector3 point)
        {
            if (TryGround(point, out RaycastHit hit))
                point.y = hit.point.y + .013f;
            return point;
        }

        internal static bool TryGround(Vector3 point, out RaycastHit hit) =>
            Physics.Raycast(point + Vector3.up * .53f, Vector3.down, out hit,
                1.35f, 1, QueryTriggerInteraction.Ignore) && hit.normal.y > .5f;
    }
}
