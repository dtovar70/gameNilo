using UnityEngine;

namespace GameTwo
{
    public sealed class ForestClimb : MonoBehaviour
    {
        [SerializeField] AnimationClip animationClip;
        [SerializeField] AnimationCurve forward;
        [SerializeField] AnimationCurve height;
        [SerializeField] AnimationCurve depth;
        [SerializeField] float gripTime;
        [SerializeField] float ledgeTime;

        Vector3 entryOffset;
        float time;
        bool releasing;

        public AnimationClip Animation => animationClip;
        internal bool Attached { get; private set; }

        Vector3 At(float seconds) => transform.TransformPoint(forward.Evaluate(seconds), height.Evaluate(seconds),
            depth.Evaluate(seconds));

        internal bool CanGrab(LaundryDoll doll)
        {
            if (!animationClip || Attached || !doll.Grounded) return false;
            Vector3 offset = doll.Position - At(0f);
            return offset.x >= -.43f && offset.x <= .48f &&
                Mathf.Abs(offset.y) < .24f && Mathf.Abs(offset.z) < .68f;
        }

        internal bool Advance(LaundryDoll doll, Vector2 motion, bool jump, bool quiet, float delta)
        {
            if (!Attached)
            {
                if (quiet || (!jump && motion.y < .42f) || !CanGrab(doll)) return false;
                time = 0f;
                releasing = false;
                entryOffset = doll.Position - At(0f);
                Attached = true;
                doll.BeginClimb();
            }
            else if (jump && time >= gripTime && time < ledgeTime)
            {
                doll.EndClimb(doll.Position + Vector3.left * .25f);
                Attached = false;
                return true;
            }

            float movement = Mathf.Abs(motion.y) > .28f ? motion.y : 0f;
            if (time < gripTime) movement = releasing && movement <= 0f ? -1f : 1f;
            else if (time >= ledgeTime) movement = 1f;
            releasing = movement < 0f;
            time = Mathf.Clamp(time + movement * delta, 0f, animationClip.length);
            float alignment = Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(0f, .28f, time));
            doll.SampleClimb(At(time) + entryOffset * (1f - alignment), time, alignment);
            if ((time <= 0f && releasing) || time >= animationClip.length)
            {
                doll.EndClimb(doll.Position);
                Attached = false;
            }
            return true;
        }
    }
}
