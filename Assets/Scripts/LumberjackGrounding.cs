using UnityEngine;

namespace GameTwo
{
    internal sealed class LumberjackGrounding
    {
        readonly struct Sole
        {
            readonly Transform ankle;
            readonly Vector3 heel, toe, bottom;

            public Sole(Transform ankle, Transform visual, Vector3 heel, Vector3 toe, Vector3 bottom)
            {
                this.ankle = ankle;
                this.heel = ankle.InverseTransformPoint(visual.TransformPoint(heel));
                this.toe = ankle.InverseTransformPoint(visual.TransformPoint(toe));
                this.bottom = ankle.InverseTransformPoint(visual.TransformPoint(bottom));
            }

            public Vector3 Lowest()
            {
                Vector3 point = ankle.TransformPoint(bottom);
                Vector3 back = ankle.TransformPoint(heel);
                Vector3 front = ankle.TransformPoint(toe);
                if (back.y < point.y) point = back;
                if (front.y < point.y) point = front;
                return point;
            }
        }

        static readonly int LeftId = Shader.PropertyToID("_ForestLumberjackLeftBoot");
        static readonly int RightId = Shader.PropertyToID("_ForestLumberjackRightBoot");
        static readonly int GroundId = Shader.PropertyToID("_ForestLumberjackGround");
        static readonly int FacingId = Shader.PropertyToID("_ForestLumberjackFacing");
        readonly Sole left, right;
        readonly Transform visual;
        float lift, liftVelocity;

        public LumberjackGrounding(Transform visual, Transform leftAnkle, Transform rightAnkle)
        {
            this.visual = visual;
            // Suelas medidas en Blender en el primer fotograma de Walk_Cojera, en espacio del modelo.
            left = new Sole(leftAnkle, visual, new Vector3(.3533f, .0310f, .1825f),
                new Vector3(.2962f, .0347f, -.0140f), new Vector3(.3529f, .0085f, .1588f));
            right = new Sole(rightAnkle, visual, new Vector3(-.2402f, .0290f, .5825f),
                new Vector3(-.3935f, .0224f, .2508f), new Vector3(-.3161f, .0043f, .3459f));
        }

        public void Present(Vector3 center, Vector3 facing, bool plantOnUnevenGround, float visibility, float delta)
        {
            Vector3 nominalLeft = left.Lowest() - Vector3.up * lift;
            Vector3 nominalRight = right.Lowest() - Vector3.up * lift;
            bool hasLeft = ForestRefuge.TryGround(nominalLeft, out RaycastHit groundLeft);
            bool hasRight = ForestRefuge.TryGround(nominalRight, out RaycastHit groundRight);
            float desired = 0f;
            if (plantOnUnevenGround)
            {
                // Solo el pie de apoyo corrige la altura del modelo durante el ciclo.
                bool plantLeft = hasLeft && nominalLeft.y - center.y <= .075f;
                bool plantRight = hasRight && nominalRight.y - center.y <= .075f;
                float raiseLeft = plantLeft ? groundLeft.point.y - nominalLeft.y + .009f : -.16f;
                float raiseRight = plantRight ? groundRight.point.y - nominalRight.y + .009f : -.16f;
                if (plantLeft || plantRight) desired = Mathf.Clamp(Mathf.Max(raiseLeft, raiseRight), -.16f, .16f);
            }
            SetHeight(desired, delta);
            Shader.SetGlobalVector(LeftId, hasLeft ? Contact(groundLeft.point, nominalLeft.y, visibility) : Vector4.zero);
            Shader.SetGlobalVector(RightId, hasRight ? Contact(groundRight.point, nominalRight.y, visibility) : Vector4.zero);
            Shader.SetGlobalVector(GroundId, new Vector4(center.x, center.y, center.z, visibility));
            Shader.SetGlobalVector(FacingId, facing);
        }

        Vector4 Contact(Vector3 point, float animatedHeight, float visibility)
        {
            float gap = animatedHeight + lift - point.y;
            float pressure = (1f - Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(.027f, .18f, gap))) * visibility;
            return new Vector4(point.x, point.y, point.z, pressure);
        }

        void SetHeight(float desired, float delta)
        {
            lift = Mathf.SmoothDamp(lift, desired, ref liftVelocity, .077f, 2.5f, delta);
            visual.localPosition = Vector3.up * lift;
        }

        public void Clear(float delta)
        {
            if (delta > 0f) SetHeight(0f, delta);
            Shader.SetGlobalVector(LeftId, Vector4.zero);
            Shader.SetGlobalVector(RightId, Vector4.zero);
            Shader.SetGlobalVector(GroundId, Vector4.zero);
        }
    }
}
