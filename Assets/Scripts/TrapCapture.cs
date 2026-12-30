using System;
using UnityEngine;

namespace GameTwo
{
    internal sealed class TrapCapture : MonoBehaviour
    {
        const float CloseTime = .53f;
        const float LiftTime = 1.31f;
        const float ResetTime = 2.55f;
        const float LiftHeight = 2.31f;
        const float PickupHeight = .34f;
        static readonly Vector3 PayloadLift = new Vector3(.19f, LiftHeight, .02f);
        static readonly int Exposure = Shader.PropertyToID("_Exposure");
        MaterialPropertyBlock fiberProperties;

        struct Loom
        {
            public SkinnedMeshRenderer Mesh;
            public int Close, Lift;
        }

        ForestOpening forest;
        LaundryDoll player;
        Transform camouflagedLeaves;
        Loom[] ropes;
        BoxCollider sensor;
        ParticleSystem leaves;
        Light fiberLight;
        Action<Vector3> onSpring;
        Rigidbody caught;
        Transform stagedCatch;
        Vector3 from, center, retry;
        Quaternion solidFacing;
        float elapsed, retryFade;
        bool sprung, holdsPlayer;
        Material fiber, knots;

        internal bool Armed => !sprung;
        internal bool HoldsPlayer => holdsPlayer;
        internal Vector3 Center => transform.position;
        internal float FrameWeight => sprung
            ? Mathf.SmoothStep(0f, 1f, elapsed / .62f) * (holdsPlayer ? 1f : 1f - Ease(1.8f, 2.85f, elapsed))
            : 0f;
        internal float Fade => holdsPlayer ? Ease(1.98f, ResetTime, elapsed) : retryFade;

        internal void Configure(ForestOpening owner, LaundryDoll doll, Transform model, Vector3 restart,
            Mesh leafMesh, Material leafMaterial, Action<Vector3> spring, bool staged = false)
        {
            forest = owner;
            player = doll;
            retry = restart;
            onSpring = spring;
            fiberProperties = new MaterialPropertyBlock();
            camouflagedLeaves = model.Find("Camuflaje");
            ropes = Array.ConvertAll(model.GetComponentsInChildren<SkinnedMeshRenderer>(), renderer =>
            {
                Mesh mesh = renderer.sharedMesh;
                var bounds = mesh.bounds;
                bounds.Encapsulate(new Vector3(0f, 4.95f, 0f));
                renderer.localBounds = bounds;
                return new Loom
                {
                    Mesh = renderer,
                    Close = Array.FindIndex(BlendNames(mesh), name => name.EndsWith("Cerrar", StringComparison.Ordinal)),
                    Lift = Array.FindIndex(BlendNames(mesh), name => name.EndsWith("Izar", StringComparison.Ordinal))
                };
            });
            if (ropes.Length != 3 || Array.Exists(ropes, rope => rope.Close < 0 || rope.Lift < 0))
            {
                var found = Array.ConvertAll(ropes, rope =>
                    rope.Mesh.name + " (" + string.Join(", ", BlendNames(rope.Mesh.sharedMesh)) + ")");
                throw new InvalidOperationException("La red necesita Bolsa, Nudos y Cuerda con las formas Cerrar e Izar. Piezas: " +
                    string.Join(" / ", found));
            }

            var shader = Resources.Load<Shader>("Claro/FibraDeTrampa");
            fiber = new Material(shader);
            knots = new Material(shader);
            knots.SetFloat("_BumpStrength", .34f);
            foreach (Loom rope in ropes)
            {
                rope.Mesh.sharedMaterial = rope.Mesh.name == "Nudos" ? knots : fiber;
                if (staged) rope.Mesh.enabled = rope.Mesh.name == "Cuerda";
            }
            if (!staged)
            {
                sensor = gameObject.AddComponent<BoxCollider>();
                sensor.center = new Vector3(0f, .23f, -.16f);
                sensor.size = new Vector3(2.28f, .68f, 2.75f);
                sensor.isTrigger = true;
                var body = gameObject.AddComponent<Rigidbody>();
                body.useGravity = false;
                body.isKinematic = true;
            }

            var lightObject = new GameObject("Reflejo frío de las fibras");
            lightObject.transform.SetParent(transform, false);
            lightObject.transform.localPosition = new Vector3(.15f, 2.17f, -1.0f);
            fiberLight = lightObject.AddComponent<Light>();
            fiberLight.color = new Color(.60f, .75f, .91f);
            fiberLight.range = 3.6f;
            fiberLight.intensity = 0f;
            fiberLight.shadows = LightShadows.None;

            var holder = new GameObject("Hojas levantadas por la red");
            holder.transform.SetParent(transform, false);
            holder.transform.localPosition = Vector3.up * .10f;
            holder.SetActive(false);
            leaves = holder.AddComponent<ParticleSystem>();
            var main = leaves.main;
            main.playOnAwake = false;
            main.loop = false;
            main.duration = 1.7f;
            main.startLifetime = new ParticleSystem.MinMaxCurve(.52f, 1.26f);
            main.startSize = new ParticleSystem.MinMaxCurve(.092f, .235f);
            main.startRotation = new ParticleSystem.MinMaxCurve(0f, Mathf.PI * 2f);
            main.gravityModifier = .47f;
            main.simulationSpace = ParticleSystemSimulationSpace.World;
            main.maxParticles = 44;
            var emission = leaves.emission;
            emission.enabled = false;
            var shape = leaves.shape;
            shape.enabled = false;
            var turn = leaves.rotationOverLifetime;
            turn.enabled = true;
            turn.z = new ParticleSystem.MinMaxCurve(-5.2f, 5.2f);
            var paper = holder.GetComponent<ParticleSystemRenderer>();
            paper.renderMode = ParticleSystemRenderMode.Mesh;
            paper.mesh = leafMesh;
            paper.sharedMaterial = leafMaterial;
            holder.SetActive(true);
        }

        void OnTriggerEnter(Collider other) => CheckContact(other);
        void OnTriggerStay(Collider other) => CheckContact(other);

        void CheckContact(Collider other)
        {
            if (!Armed || !forest.CanAdvanceWorld) return;
            if (other == player.Controller && other.CompareTag("Player"))
            {
                if (OverNet(player.Position)) Spring(null);
                return;
            }
            Rigidbody body = other.attachedRigidbody;
            if (body && !body.isKinematic && body.CompareTag("Throwable")) Spring(body);
        }

        bool OverNet(Vector3 feet)
        {
            Vector3 offset = feet - transform.position - sensor.center;
            return offset.y < .19f && offset.y > -.42f &&
                Mathf.Abs(offset.x) <= sensor.size.x * .5f && Mathf.Abs(offset.z) <= sensor.size.z * .5f;
        }

        void Spring(Rigidbody body)
        {
            caught = body;
            holdsPlayer = !body;
            if (body)
            {
                solidFacing = body.rotation;
                body.collisionDetectionMode = CollisionDetectionMode.Discrete;
                body.isKinematic = true;
            }
            else player.BeginNetCapture();
            BeginCapture(body ? body.position : player.Position, body ? PickupHeight : .067f);
        }

        internal void CatchStaged(Transform subject)
        {
            if (!Armed || sensor) return;
            stagedCatch = subject;
            BeginCapture(subject.position, 0f);
        }

        internal void SampleStaged(float close, float lift, float age)
        {
            SetShapes(close,lift);
            camouflagedLeaves.gameObject.SetActive(age < .11f);
            fiberLight.intensity = .36f * close + .84f * Mathf.Clamp01(lift);
        }

        void BeginCapture(Vector3 position, float clearance)
        {
            sprung = true;
            elapsed = 0f;
            from = position;
            center = transform.position + Vector3.up * clearance * transform.lossyScale.y;
            foreach (Loom rope in ropes) rope.Mesh.enabled = true;
            onSpring?.Invoke(transform.position);
            Burst(leaves.transform.position, 35, 1f);
        }

        internal bool Advance(float dt)
        {
            retryFade = Mathf.MoveTowards(retryFade, 0f, dt * 2.55f);
            if (Armed && sensor && OverNet(player.Position)) Spring(null);
            if (Armed) return false;

            elapsed += dt;
            float close = Ease(.03f, CloseTime, elapsed);
            float lift = Ease(CloseTime - .04f, LiftTime, elapsed);
            SetShapes(close * (1f - lift), lift);
            camouflagedLeaves.gameObject.SetActive(elapsed < .11f);
            fiberLight.intensity = .48f * close + .36f * lift;

            Vector3 payload = Vector3.Lerp(from, center, close) + PayloadLift * (lift * transform.lossyScale.y);
            if (holdsPlayer)
            {
                player.SampleNetCapture(payload, dt);
                if (elapsed < ResetTime) return false;
                player.Teleport(retry);
                ResetTrap();
                retryFade = 1f;
                return true;
            }
            if (caught && elapsed < LiftTime + .08f)
            {
                caught.position = payload;
                caught.rotation = Quaternion.AngleAxis(-68f * close + 19f * lift, Vector3.forward) * solidFacing;
            }
            return false;
        }

        internal bool Contains(Rigidbody body) => caught == body;

        internal void SetPaused(bool paused)
        {
            if (paused && leaves.isPlaying) leaves.Pause();
            else if (!paused && leaves.isPaused) leaves.Play();
        }

        void ResetTrap()
        {
            elapsed = 0f;
            sprung = false;
            holdsPlayer = false;
            caught = null;
            stagedCatch = null;
            fiberLight.intensity = 0f;
            camouflagedLeaves.gameObject.SetActive(true);
            leaves.Stop(true, ParticleSystemStopBehavior.StopEmittingAndClear);
            SetShapes(0f, 0f);
        }

        void SetShapes(float close, float lift)
        {
            foreach (Loom rope in ropes)
            {
                rope.Mesh.SetBlendShapeWeight(rope.Close, close * 100f);
                rope.Mesh.SetBlendShapeWeight(rope.Lift, lift * 100f);
                fiberProperties.SetFloat(Exposure, Mathf.Lerp(.25f, 1f, close + lift));
                rope.Mesh.SetPropertyBlock(fiberProperties);
            }
        }

        internal void BurstStagedLanding(Vector3 landing)
        {
            if (stagedCatch) Burst(landing + Vector3.up * .04f, 22, .66f);
        }

        internal void DriftStaged(Vector3 origin, Vector3 velocity)
        {
            if (!leaves.isPlaying) leaves.Play();
            leaves.Emit(new ParticleSystem.EmitParams
            {
                position = origin, velocity = velocity, startSize = .079f, startLifetime = 1.2f
            }, 1);
        }

        void Burst(Vector3 origin, int count, float strength)
        {
            leaves.Play();
            for (int i = 0; i < count; i++)
            {
                float angle = i * 2.399963f;
                Vector3 away = new Vector3(Mathf.Cos(angle), 0f, Mathf.Sin(angle));
                var leaf = new ParticleSystem.EmitParams
                {
                    position = origin + away * (strength * Mathf.Lerp(.18f, 1.1f, (i * 11 % 35) / 34f)),
                    velocity = (away * Mathf.Lerp(.33f, 1.46f, (i * 17 % 35) / 34f) +
                        Vector3.up * Mathf.Lerp(.77f, 2.29f, (i * 19 % 35) / 34f)) * strength
                };
                leaves.Emit(leaf, 1);
            }
        }

        static string[] BlendNames(Mesh mesh)
        {
            var names = new string[mesh.blendShapeCount];
            for (int i = 0; i < names.Length; i++) names[i] = mesh.GetBlendShapeName(i);
            return names;
        }

        static float Ease(float start, float finish, float time) =>
            Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(start, finish, time));

        void OnDestroy()
        {
            if (fiber) Destroy(fiber);
            if (knots) Destroy(knots);
        }
    }
}
