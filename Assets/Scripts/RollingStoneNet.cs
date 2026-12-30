using UnityEngine;

namespace GameTwo
{
    internal sealed class RollingStoneNet : TrailNet
    {
        internal Rigidbody Stone { get; set; }
        internal bool Released { get; set; }
        internal bool Discovered { get; private set; }

        internal void Discover(Vector3 player)
        {
            Vector3 approach = player - Origin;
            if (Discovered || approach.x < -2.30f || approach.x > 0f ||
                Mathf.Abs(approach.z) > 2.65f || Mathf.Abs(approach.y) > 1.5f)
                return;

            Discovered = true;
            Uncover();
        }

        protected override bool IsSolution(Rigidbody candidate) =>
            Released && candidate == Stone && candidate.linearVelocity.x > .12f;
    }
}
