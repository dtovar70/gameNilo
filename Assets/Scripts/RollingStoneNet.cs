using UnityEngine;

namespace GameTwo
{
    internal sealed class RollingStoneNet : TrailNet
    {
        internal Rigidbody Stone { get; set; }
        internal bool Released { get; set; }

        protected override bool IsSolution(Rigidbody candidate) =>
            Released && candidate == Stone && candidate.linearVelocity.x > .12f;
    }
}
