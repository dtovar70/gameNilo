using UnityEngine;

namespace GameTwo
{
    internal sealed class ThrownBranchNet : TrailNet
    {
        internal Rigidbody Branch { get; set; }
        internal bool InFlight { get; set; }

        protected override bool IsSolution(Rigidbody candidate) => InFlight && candidate == Branch;
    }
}
