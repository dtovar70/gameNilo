using System;
using System.Collections.Generic;
using UnityEngine;

namespace GameTwo
{
    internal abstract class TrailNet : MonoBehaviour
    {
        const float LiftHeight = 2.30f;
        const float RetryTime = 2.22f;
        static readonly int RopeCoverage = Shader.PropertyToID("_Coverage");

        enum State { Armed, Capturing, Cleared }
        readonly List<(SkinnedMeshRenderer mesh, int close, int lift)> shapes = new();
        State state;
        ForestOpening forest;
        LaundryDoll player;
        Rigidbody accepted;
        BoxCollider barrier;
        Renderer leafCover;
        SkinnedMeshRenderer upperRope;
        ParticleSystem scatter;
        Vector3 origin, start, retryPosition;
        Quaternion payloadRotation;
        float elapsed, fadeTail, payloadClearance;
        Vector2 footprint;
        bool uncovered;

        internal bool Cleared => state == State.Cleared;
        internal bool HoldingPlayer => state == State.Capturing;
        internal Vector3 Origin => origin;
        internal float Fade => HoldingPlayer ? Ease(1.70f, RetryTime, elapsed) : fadeTail;

        internal void Configure(ForestOpening forest, LaundryDoll player, Vector3 origin, Vector3 retry,
            Vector2 footprint, IReadOnlyList<SkinnedMeshRenderer> meshes, Renderer cover, Mesh leaf, Material leaves)
        {
            this.forest = forest;
            this.player = player;
            this.origin = origin;
            this.footprint = footprint;
            retryPosition = retry;
            transform.position = origin;
            leafCover = cover;
            foreach (var mesh in meshes)
            {
                Mesh data = mesh.sharedMesh;
                int FindShape(string suffix)
                {
                    for (int i = 0; i < data.blendShapeCount; i++)
                        if (data.GetBlendShapeName(i).EndsWith(suffix, StringComparison.Ordinal)) return i;
                    throw new InvalidOperationException($"Falta la forma {suffix} en {mesh.name}");
                }
                var bounds = mesh.localBounds;
                bounds.Expand(new Vector3(0f, 3f, 0f));
                mesh.localBounds = bounds;
                shapes.Add((mesh, FindShape("Cerrar"), FindShape("Izar")));
                mesh.enabled = mesh.name.EndsWith("Cabo superior", StringComparison.Ordinal);
                if (mesh.enabled) upperRope = mesh;
            }
            if (shapes.Count != 3) throw new InvalidOperationException($"Faltan piezas en {name}");

            var sensor = gameObject.AddComponent<BoxCollider>();
            sensor.center = Vector3.up * .64f;
            sensor.size = new Vector3(2f * footprint.x, 1.46f, 2f * footprint.y);
            sensor.isTrigger = true;

            var block = new GameObject("Colisión · Red cerrando el paso");
            block.transform.SetParent(transform, false);
            barrier = block.AddComponent<BoxCollider>();
            barrier.center = new Vector3(.47f, 1.57f, -.05f);
            barrier.size = new Vector3(.24f, 3.40f, 8.85f);
            if (leaf && leaves) ConfigureScatter(leaf, leaves);
        }

        void ConfigureScatter(Mesh mesh, Material material)
        {
            var holder = new GameObject("Hojas levantadas por el tirón");
            holder.transform.SetParent(transform, false);
            holder.SetActive(false);
            scatter = holder.AddComponent<ParticleSystem>();
            var main = scatter.main;
            main.loop = false;
            main.playOnAwake = false;
            main.duration = 1.65f;
            main.simulationSpace = ParticleSystemSimulationSpace.World;
            main.gravityModifier = .65f;
            main.startLifetime = new ParticleSystem.MinMaxCurve(.48f, 1.1f);
            main.startRotation = new ParticleSystem.MinMaxCurve(0f, Mathf.PI * 2f);
            var emission = scatter.emission;
            emission.enabled = false;
            var shape = scatter.shape;
            shape.enabled = false;
            var rotation = scatter.rotationOverLifetime;
            rotation.enabled = true;
            rotation.z = new ParticleSystem.MinMaxCurve(-5f, 5f);
            var renderer = holder.GetComponent<ParticleSystemRenderer>();
            renderer.renderMode = ParticleSystemRenderMode.Mesh;
            renderer.mesh = mesh;
            renderer.sharedMaterial = material;
            holder.SetActive(true);
        }

        void ScatterLeaves()
        {
            if (!scatter) return;
            scatter.Play();
            for (int i = 0; i < 47; i++)
            {
                float angle = i * 2.399963f;
                float radius = Mathf.Sqrt((i + .5f) / 47f);
                Vector3 outward = new Vector3(Mathf.Cos(angle), 0f, Mathf.Sin(angle));
                scatter.Emit(new ParticleSystem.EmitParams
                {
                    position = origin + new Vector3(.72f * outward.x, .10f, 1.85f * outward.z) * radius,
                    velocity = outward * Mathf.Lerp(.58f, 2.16f, radius) + Vector3.up * (1.46f + 1.14f * Mathf.Sin(i * .71f)),
                    startSize = .09f + .12f * radius
                }, 1);
            }
        }

        protected abstract bool IsSolution(Rigidbody candidate);

        protected void Uncover()
        {
            if (uncovered || state != State.Armed) return;
            uncovered = true;
            if (leafCover) leafCover.enabled = false;
            foreach (var shape in shapes) shape.mesh.enabled = true;
            ScatterLeaves();
        }

        void OnTriggerEnter(Collider other) => Check(other);
        void OnTriggerStay(Collider other) => Check(other);

        void Check(Collider other)
        {
            if (state != State.Armed || !forest.CanAdvanceWorld) return;
            var body = other.attachedRigidbody;
            if (body && !body.isKinematic && IsSolution(body)) Spring(body);
        }

        void Spring(Rigidbody body)
        {
            accepted = body;
            elapsed = 0f;
            start = body ? body.position : player.Position;
            state = body ? State.Cleared : State.Capturing;
            if (leafCover) leafCover.enabled = false;
            ScatterLeaves();
            foreach (var shape in shapes) shape.mesh.enabled = true;
            if (upperRope)
            {
                var block = new MaterialPropertyBlock();
                block.SetFloat(RopeCoverage, 1f);
                upperRope.SetPropertyBlock(block);
            }
            if (body)
            {
                body.linearVelocity = Vector3.zero;
                body.angularVelocity = Vector3.zero;
                body.collisionDetectionMode = CollisionDetectionMode.Discrete;
                body.isKinematic = true;
                payloadRotation = body.rotation;
                var collider = body.GetComponent<Collider>();
                payloadClearance = Mathf.Clamp(collider.bounds.extents.y + .07f, .16f, .43f);
                collider.enabled = false;
            }
            else player.BeginNetCapture();
        }

        internal bool Advance(float delta)
        {
            fadeTail = Mathf.MoveTowards(fadeTail, 0f, delta * 2.75f);
            if (state == State.Armed)
            {
                Vector3 at = player.Position - origin;
                if (Mathf.Abs(at.x) <= footprint.x + .12f &&
                    Mathf.Abs(at.z) <= footprint.y + .25f && at.y > -.45f && at.y < 1.47f)
                    Spring(null);
                return false;
            }
            if (state == State.Cleared && elapsed >= 1.85f) return false;

            elapsed += delta;
            float close = Ease(.015f, .39f, elapsed);
            float lift = Ease(.25f, 1.04f, elapsed);
            float rebound = elapsed > .99f ? .051f * Mathf.Sin((elapsed - .99f) * 22f) *
                Mathf.Exp(-(elapsed - .99f) * 5.2f) : 0f;
            foreach (var shape in shapes)
            {
                shape.mesh.SetBlendShapeWeight(shape.close, 100f * close * (1f - lift));
                shape.mesh.SetBlendShapeWeight(shape.lift, 100f * (lift + rebound));
            }

            float clearance = accepted ? payloadClearance : .14f;
            Vector3 inBag = origin + new Vector3(.15f, clearance + LiftHeight * (lift + rebound), 0f);
            Vector3 position = Vector3.Lerp(start, inBag, close);
            if (accepted)
            {
                accepted.position = position;
                accepted.rotation = Quaternion.AngleAxis(26f * close - 14f * lift, Vector3.forward) * payloadRotation;
                if (lift >= .81f) barrier.enabled = false;
                return false;
            }

            player.SampleNetCapture(position, delta);
            if (elapsed < RetryTime) return false;

            player.Teleport(retryPosition);
            state = State.Armed;
            elapsed = 0f;
            fadeTail = 1f;
            foreach (var shape in shapes)
            {
                shape.mesh.SetBlendShapeWeight(shape.close, 0f);
                shape.mesh.SetBlendShapeWeight(shape.lift, 0f);
                shape.mesh.enabled = uncovered || shape.mesh.name.EndsWith("Cabo superior", StringComparison.Ordinal);
            }
            if (leafCover) leafCover.enabled = !uncovered;
            if (upperRope) upperRope.SetPropertyBlock(null);
            return true;
        }

        internal void SetPaused(bool paused)
        {
            if (!scatter) return;
            if (paused && scatter.isPlaying) scatter.Pause();
            else if (!paused && scatter.isPaused) scatter.Play();
        }

        static float Ease(float a, float b, float time) => Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(a, b, time));
    }
}
