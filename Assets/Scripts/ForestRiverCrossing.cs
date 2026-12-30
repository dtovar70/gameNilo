using UnityEngine;

namespace GameTwo
{
    public sealed class ForestRiverCrossing : MonoBehaviour
    {
        [SerializeField] Transform summit;
        [SerializeField] Transform farBank;
        [SerializeField] Transform upperBank;
        [SerializeField] float waterLevel = -13.3f;
        [SerializeField] Vector2 riverSpan = new Vector2(24.65f, 38.4f);

        Transform checkpoint;

        public float ViewWeight(float x)
        {
            x -= transform.position.x;
            float approach = Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(riverSpan.x - 6f, riverSpan.x - 1f, x));
            float exit = Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(riverSpan.y, riverSpan.y + 5f, x));
            return approach * (1f - exit);
        }

        public float ClimbWeight(float x) => Window(x - transform.position.x, riverSpan.x - 18.8f, riverSpan.x - 16.1f,
            riverSpan.x - 7f, riverSpan.x - 4.1f);

        public float RevealWeight(float x) => Window(x - transform.position.x, riverSpan.x - 4.4f, riverSpan.x - 1.65f,
            riverSpan.x + .25f, riverSpan.x + 3.4f);

        public float BridgeWeight(float x) => Window(x - transform.position.x, riverSpan.x - 2.2f, riverSpan.x + .45f,
            riverSpan.y + .95f, riverSpan.y + 4.2f);

        static float Window(float x, float start, float full, float release, float end) =>
            Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(start, full, x)) *
            (1f - Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(release, end, x)));

        public bool TryRecover(Vector3 position, bool grounded, Vector3 start, out Vector3 safePosition)
        {
            if (grounded)
            {
                if (Reached(upperBank, position)) checkpoint = upperBank;
                else if (checkpoint != upperBank || !upperBank)
                {
                    if (Reached(farBank, position)) checkpoint = farBank;
                    else if (!checkpoint && Reached(summit, position)) checkpoint = summit;
                }
            }

            safePosition = checkpoint ? checkpoint.position : start;
            float x = position.x - transform.position.x;
            return position.y < waterLevel - 1.5f ||
                (x > riverSpan.x && x < riverSpan.y && position.y <= waterLevel + .08f);
        }

        static bool Reached(Transform marker, Vector3 position) => marker &&
            position.x >= marker.position.x && position.y >= marker.position.y - .30f;
    }
}
