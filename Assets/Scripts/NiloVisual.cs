using System;
using System.IO;
using UnityEngine;
using UnityEngine.Animations;
using UnityEngine.Playables;
using Object = UnityEngine.Object;

namespace GameTwo
{
    internal sealed class NiloVisual : IDisposable
    {
        internal const int CharacterLayer = 8;
        enum Motion { Idle, Walk, Run, Crouch, Sneak, Air, PickUp, Land, RaiseLantern, WalkLantern, RunLantern, Defeat }

        const string ModelPath = "Nilo/Nilo";
        const float ModelScale = 1.19f;
        const float LandingPlantTime = .11f;
        const double StartingGaitPhase = .24;
        readonly Transform pivot;
        readonly Transform spine, chest;
        readonly PlayableGraph graph;
        readonly AnimationMixerPlayable mixer;
        readonly AnimationClipPlayable[] clips;
        readonly AnimationClipPlayable wake;
        readonly AnimationClipPlayable climb;
        readonly AnimationClipPlayable stonePush;
        readonly AnimationClipPlayable stakePull;
        readonly AnimationClipPlayable stickPickup, stickThrow, stickHold;
        readonly PushArm leftArm, rightArm;
        readonly int climbInput;
        readonly int stonePushInput;
        readonly int stakePullInput;
        readonly int stickPickupInput, stickThrowInput, stickHoldInput;
        readonly float[] pushEntryWeights;
        readonly float[] stakeEntryWeights;
        readonly float[] stickEntryWeights;
        readonly SkinnedMeshRenderer body;
        readonly Mesh regularBody, defeatBody, stickPickupBody, stickHoldBody;
        readonly int stickGripShape;
        readonly int wakeFaceSlot;
        readonly MaterialPropertyBlock closedEyes;
        bool eyesClosed;
        readonly double[] times;
        Motion current;
        bool pickingUp;
        bool carryingLantern;
        bool carryingStick;
        Vector3 stickWristOffset;
        float stickHoldTime;
        float stickHoldAge, stickThrowGrip;
        float stickSupport;
        readonly Quaternion[] stickFingerPose;
        Quaternion stickWristRotation, stickEntryFacing;
        double gaitPhase = StartingGaitPhase;
        float breathPhase;
        float braceWeight;
        Quaternion facing = Quaternion.Euler(0, 106f, 0);
        public Vector3 Facing => facing * Vector3.forward;
        public Transform LanternGrip { get; }
        public float LanternLiftDuration => clips[(int)Motion.RaiseLantern].GetAnimationClip().length;
        public float KnockdownDuration => clips[(int)Motion.Defeat].GetAnimationClip().length;
        public float StonePushDuration => stonePush.IsValid() ? stonePush.GetAnimationClip().length : 0f;
        public bool HasStickActions => stickPickup.IsValid() && stickThrow.IsValid() && rightArm.Wrist;
        public float StickPickupDuration => stickPickup.GetAnimationClip().length;
        public float StickThrowDuration => stickThrow.GetAnimationClip().length;
        public Transform StickHand => rightArm.Wrist;
        internal BottleGrip StickGrip { get; }
        internal float StickHoldBlend => StickTransition(stickHoldAge);

        internal sealed class BottleGrip
        {
            internal readonly Vector3 Position;
            internal readonly Quaternion Rotation;

            internal BottleGrip(byte[] data)
            {
                using var reader = new BinaryReader(new MemoryStream(data));
                Position = new Vector3(reader.ReadSingle(), reader.ReadSingle(), reader.ReadSingle());
                Rotation = new Quaternion(reader.ReadSingle(), reader.ReadSingle(), reader.ReadSingle(), reader.ReadSingle());
            }
        }

        internal static float StickTransition(float seconds) => Mathf.SmoothStep(0f, 1f, Mathf.Clamp01(seconds / .25f));
        internal Vector3 StickPalm => StickHand.TransformPoint(
            rightArm.PalmOffset + rightArm.PalmNormal * .016f);
        public bool PlantingLanding => current == Motion.Land && times[(int)Motion.Land] < LandingPlantTime;

        Quaternion climbEntryFacing;
        readonly float[] climbEntryWeights;
        Quaternion defeatEntryFacing;
        Quaternion pushEntryFacing;
        Quaternion stakeEntryFacing;
        readonly float[] defeatEntryWeights;

        struct PushArm
        {
            public Transform Shoulder, Elbow, Wrist;
            public Vector3 PalmOffset, PalmNormal;
            public Quaternion RestShoulder, RestElbow, RestWrist;
            public (Transform bone, Quaternion rest, float bend)[] FingerJoints;
        }

        public NiloVisual(Transform parent, AnimationClip wakeClip, Texture2D sleepingFace, AnimationClip climbClip)
        {
            var model = Resources.Load<GameObject>(ModelPath);
            if (!model) throw new InvalidOperationException("Falta el modelo jugable de Nilo.");
            pivot = new GameObject("Modelo de Nilo").transform;
            pivot.SetParent(parent, false);
            pivot.localScale = Vector3.one * ModelScale;
            pivot.localRotation = facing;
            var instance = Object.Instantiate(model, pivot);
            instance.name = model.name;
            foreach (Renderer renderer in instance.GetComponentsInChildren<Renderer>(true))
                renderer.gameObject.layer = CharacterLayer;
            var skeleton = instance.GetComponentsInChildren<Transform>();
            spine = Array.Find(skeleton, bone => bone.name == "Columna");
            chest = Array.Find(skeleton, bone => bone.name == "Pecho");
            LanternGrip = Array.Find(skeleton, bone => bone.name == "Farola.Anclaje");
            leftArm = FindArm("L");
            rightArm = FindArm("R");
            stickFingerPose = new Quaternion[rightArm.FingerJoints.Length];
            var index = Array.Find(skeleton, bone => bone.name == "Índice.Base.R");
            var middle = Array.Find(skeleton, bone => bone.name == "Medio.Base.R");
            if (index && middle && rightArm.Wrist && leftArm.Wrist)
            {
                Vector3 palm = ((index.position + middle.position) * .5f - rightArm.Wrist.position) * .67f;
                Vector3 normal = Vector3.Cross(palm, index.position - middle.position).normalized;
                rightArm.PalmOffset = rightArm.Wrist.InverseTransformVector(palm);
                rightArm.PalmNormal = rightArm.Wrist.InverseTransformDirection(normal);
                // The left hand is skinned to its wrist without separate finger bones.
                Vector3 acrossBody = pivot.right;
                leftArm.PalmOffset = leftArm.Wrist.InverseTransformVector(Vector3.Reflect(palm, acrossBody));
                leftArm.PalmNormal = leftArm.Wrist.InverseTransformDirection(Vector3.Reflect(normal, acrossBody));
            }
            PushArm FindArm(string side)
            {
                Transform shoulder = Array.Find(skeleton, bone => bone.name == "Brazo." + side);
                Transform elbow = Array.Find(skeleton, bone => bone.name == "Antebrazo." + side);
                Transform wrist = Array.Find(skeleton, bone => bone.name == "Mano." + side);
                var fingers = new System.Collections.Generic.List<(Transform, Quaternion, float)>();
                foreach (var name in new[] { "Índice.Base.", "Índice.Punta.", "Medio.Base.", "Medio.Punta." })
                {
                    Transform joint = Array.Find(skeleton, bone => bone.name == name + side);
                    if (joint) fingers.Add((joint, joint.localRotation, name.Contains(".Base.") ? 8f : 12f));
                }
                return new PushArm
                {
                    Shoulder = shoulder,
                    Elbow = elbow,
                    Wrist = wrist,
                    RestShoulder = shoulder ? shoulder.localRotation : Quaternion.identity,
                    RestElbow = elbow ? elbow.localRotation : Quaternion.identity,
                    RestWrist = wrist ? wrist.localRotation : Quaternion.identity,
                    FingerJoints = fingers.ToArray()
                };
            }
            var animator = instance.GetComponent<Animator>();
            animator.applyRootMotion = false;
            animator.cullingMode = AnimatorCullingMode.AlwaysAnimate;
            body = Array.Find(instance.GetComponentsInChildren<SkinnedMeshRenderer>(), renderer => renderer.name == "Nilo");
            regularBody = body ? body.sharedMesh : null;
            defeatBody = Resources.Load<Mesh>("Nilo/DerrotaBrazo");
            stickPickupBody = Resources.Load<Mesh>("Nilo/NiloPesosRecogida");
            stickHoldBody = Resources.Load<Mesh>("Nilo/NiloManoBotella");
            stickGripShape = stickHoldBody ? stickHoldBody.GetBlendShapeIndex("AgarreBotella") : -1;
            var grip = Resources.Load<TextAsset>("Nilo/AgarreBotella");
            if (body && grip && stickGripShape >= 0 && grip.bytes.Length == 7 * sizeof(float))
                StickGrip = new BottleGrip(grip.bytes);
            if (wakeClip && sleepingFace && body)
            {
                wakeFaceSlot = Array.FindIndex(body.sharedMaterials, material => material && material.name == "NiloBody");
                if (wakeFaceSlot >= 0)
                {
                    closedEyes = new MaterialPropertyBlock();
                    closedEyes.SetTexture("_MainTex", sleepingFace);
                }
            }

            string[] names = { "Idle", "Walk", "Run", "Crouch", "Sneak", "Air", "PickUp", "Land",
                "RaiseLantern", "WalkLantern", "RunLantern", "Derrota" };
            var imported = Resources.LoadAll<AnimationClip>(ModelPath);
            var motions = new AnimationClip[names.Length];
            for (int i = 0; i < names.Length; i++)
            {
                motions[i] = (Motion)i switch
                {
                    Motion.Air => Resources.Load<AnimationClip>("Nilo/Salto"),
                    Motion.Land => Resources.Load<AnimationClip>("Nilo/Aterrizaje"),
                    Motion.Defeat => Resources.Load<AnimationClip>("Nilo/Derrota"),
                    _ => Array.Find(imported, clip => clip.name == names[i])
                };
                if (!motions[i]) throw new InvalidOperationException("Falta la animación de Nilo " + names[i]);
            }

            graph = PlayableGraph.Create("Animación de Nilo");
            graph.SetTimeUpdateMode(DirectorUpdateMode.Manual);
            climbInput = motions.Length + (wakeClip ? 1 : 0);
            stonePushInput = climbInput + (climbClip ? 1 : 0);
            var pushClip = climbClip ? Resources.Load<AnimationClip>("Nilo/EmpujarPiedra") : null;
            var stakeClip = Resources.Load<AnimationClip>("Nilo/LiberarConejo");
            stakePullInput = stonePushInput + (pushClip ? 1 : 0);
            var pickup = Resources.Load<AnimationClip>("Nilo/Nilo_Agarrar");
            var release = Resources.Load<AnimationClip>("Nilo/Nilo_Lanzar");
            var hold = Resources.Load<AnimationClip>("Nilo/Nilo_Sostener");
            stickPickupInput = stakePullInput + (stakeClip ? 1 : 0);
            stickThrowInput = stickPickupInput + (pickup ? 1 : 0);
            stickHoldInput = stickThrowInput + (release ? 1 : 0);
            mixer = AnimationMixerPlayable.Create(graph, stickHoldInput + (hold ? 1 : 0));
            defeatEntryWeights = new float[mixer.GetInputCount()];
            pushEntryWeights = pushClip ? new float[mixer.GetInputCount()] : null;
            stakeEntryWeights = stakeClip ? new float[mixer.GetInputCount()] : null;
            stickEntryWeights = pickup && release ? new float[mixer.GetInputCount()] : null;
            clips = new AnimationClipPlayable[motions.Length];
            times = new double[motions.Length];
            for (int i = 0; i < motions.Length; i++)
            {
                clips[i] = AnimationClipPlayable.Create(graph, motions[i]);
                clips[i].SetApplyFootIK(false);
                clips[i].SetSpeed(0d);
                graph.Connect(clips[i], 0, mixer, i);
            }
            if (wakeClip)
            {
                wake = AnimationClipPlayable.Create(graph, wakeClip);
                wake.SetApplyFootIK(false);
                wake.SetSpeed(0d);
                graph.Connect(wake, 0, mixer, clips.Length);
            }
            if (climbClip)
            {
                climb = AnimationClipPlayable.Create(graph, climbClip);
                climb.SetApplyFootIK(false);
                climb.SetSpeed(0d);
                graph.Connect(climb, 0, mixer, climbInput);
                climbEntryWeights = new float[clips.Length];
            }
            if (pushClip)
            {
                stonePush = AnimationClipPlayable.Create(graph, pushClip);
                stonePush.SetApplyFootIK(false);
                stonePush.SetSpeed(0d);
                graph.Connect(stonePush, 0, mixer, stonePushInput);
            }
            if (stakeClip)
            {
                stakePull = AnimationClipPlayable.Create(graph, stakeClip);
                stakePull.SetApplyFootIK(false);
                stakePull.SetSpeed(0d);
                graph.Connect(stakePull, 0, mixer, stakePullInput);
            }
            if (pickup) stickPickup = CreateAction(pickup, stickPickupInput);
            if (release) stickThrow = CreateAction(release, stickThrowInput);
            if (hold) stickHold = CreateAction(hold, stickHoldInput);
            var output = AnimationPlayableOutput.Create(graph, "Nilo", animator);
            output.SetSourcePlayable(mixer);
            mixer.SetInputWeight((int)Motion.Idle, 1f);
            graph.Play();
            graph.Evaluate(0);
        }

        AnimationClipPlayable CreateAction(AnimationClip source, int input)
        {
            var clip = AnimationClipPlayable.Create(graph, source);
            clip.SetApplyFootIK(false);
            clip.SetSpeed(0d);
            graph.Connect(clip, 0, mixer, input);
            return clip;
        }

        public void SampleWake(float seconds)
        {
            SetEyesClosed(seconds < 1.10f);
            SetPoseInput(clips.Length);
            wake.SetTime(seconds);
            graph.Evaluate(0f);
        }

        void SetEyesClosed(bool closed)
        {
            if (closedEyes != null && eyesClosed != closed)
            {
                body.SetPropertyBlock(closed ? closedEyes : null, wakeFaceSlot);
                eyesClosed = closed;
            }
        }

        public void FinishWake()
        {
            SetPoseInput((int)Motion.Idle);
            clips[(int)Motion.Idle].SetTime(0d);
            graph.Evaluate(0f);
        }

        public void BeginClimb()
        {
            climbEntryFacing = pivot.localRotation;
            for (int i = 0; i < clips.Length; i++) climbEntryWeights[i] = mixer.GetInputWeight(i);
        }

        public void SampleClimb(float seconds, float blend)
        {
            facing = Quaternion.Euler(0f, 90f, 0f);
            pivot.localRotation = Quaternion.Slerp(climbEntryFacing, facing, blend);
            for (int i = 0; i < clips.Length; i++) mixer.SetInputWeight(i, climbEntryWeights[i] * (1f - blend));
            mixer.SetInputWeight(climbInput, blend);
            climb.SetTime(seconds);
            graph.Evaluate(0f);
        }

        void SetPoseInput(int index)
        {
            for (int i = 0; i < mixer.GetInputCount(); i++)
                mixer.SetInputWeight(i, i == index ? 1f : 0f);
        }

        public void BeginStonePush()
        {
            EndBracedPush();
            pushEntryFacing = pivot.localRotation;
            facing = Quaternion.Euler(0f, 90f, 0f);
            for (int i = 0; i < pushEntryWeights.Length; i++)
                pushEntryWeights[i] = mixer.GetInputWeight(i);
        }

        public void SampleStonePush(float seconds, Vector3 supportOffset)
        {
            float blend = Mathf.SmoothStep(0f, 1f, Mathf.Clamp01(seconds / .23f));
            float recover = Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(StonePushDuration - .25f, StonePushDuration, seconds));
            pivot.localRotation = Quaternion.Slerp(pushEntryFacing, facing, blend);
            pivot.localPosition = supportOffset * (blend * (1f - recover));
            for (int i = 0; i < pushEntryWeights.Length; i++)
                mixer.SetInputWeight(i, i == stonePushInput ? blend : pushEntryWeights[i] * (1f - blend));
            stonePush.SetTime(Mathf.Min(seconds, StonePushDuration));
            graph.Evaluate(0f);
        }

        public void SampleBracedPush(Vector3 stone, float delta)
        {
            braceWeight = Mathf.MoveTowards(braceWeight, 1f, delta * 6f);
            if (spine) spine.rotation = Quaternion.AngleAxis(23f * braceWeight, pivot.right) * spine.rotation;
            if (chest) chest.rotation = Quaternion.AngleAxis(6f * braceWeight, pivot.right) * chest.rotation;
            HoldStoneContact(stone, braceWeight);
        }

        public void EndBracedPush() => braceWeight = 0f;

        public void SampleCratePush(Vector3 contact, Vector3 direction, float delta)
        {
            LeanIntoPush(direction, delta);
            HoldStoneContact(contact, braceWeight, direction);
        }

        void LeanIntoPush(Vector3 direction, float delta)
        {
            LookToward(direction);
            pivot.localRotation = Quaternion.Slerp(pivot.localRotation, facing, 1f - Mathf.Exp(-20f * delta));
            braceWeight = Mathf.MoveTowards(braceWeight, 1f, delta * 6f);
            if (spine) spine.rotation = Quaternion.AngleAxis(23f * braceWeight, pivot.right) * spine.rotation;
            if (chest) chest.rotation = Quaternion.AngleAxis(6f * braceWeight, pivot.right) * chest.rotation;
        }

        public void SampleRoundedStonePush(Vector3 stone, Collider surface, float delta)
        {
            LeanIntoPush(Vector3.right, delta);
            PutPalmOnStone(leftArm);
            PutPalmOnStone(rightArm);

            void PutPalmOnStone(PushArm arm)
            {
                if (!arm.Wrist || !arm.Shoulder || !arm.Elbow || arm.PalmOffset == Vector3.zero) return;

                float side = Mathf.Sign(arm.Shoulder.position.z - pivot.position.z);
                Vector3 sample = stone + new Vector3(-.83f, .225f, side * .14f);
                if (!surface.Raycast(new Ray(sample, Vector3.right), out var hit, 1.10f)) return;

                Transform wrist = arm.Wrist;
                Vector3 normal = Vector3.Slerp((hit.point - stone).normalized, hit.normal, .35f);
                Vector3 fingers = Vector3.ProjectOnPlane(Vector3.up + Vector3.forward * (.12f * side), normal);
                Quaternion flat = Quaternion.LookRotation(fingers, normal) *
                    Quaternion.Inverse(Quaternion.LookRotation(arm.PalmOffset, arm.PalmNormal));
                Quaternion desired = Quaternion.Slerp(wrist.rotation, flat, braceWeight);
                Vector3 pad = hit.point + normal * .015f;
                Vector3 offset = wrist.InverseTransformDirection(wrist.TransformVector(arm.PalmOffset));
                Vector3 start = wrist.position;
                Vector3 guide = -fingers.normalized + Vector3.down * .32f + Vector3.forward * (side * .32f);
                Quaternion shoulderStart = Quaternion.Slerp(arm.Shoulder.localRotation, arm.RestShoulder, braceWeight);
                Quaternion elbowStart = Quaternion.Slerp(arm.Elbow.localRotation, arm.RestElbow, braceWeight);
                Quaternion supported = desired;
                for (int pass = 0; pass < 2; pass++)
                {
                    arm.Shoulder.localRotation = shoulderStart;
                    arm.Elbow.localRotation = elbowStart;
                    PlaceWrist(arm, Vector3.Lerp(start, pad - supported * offset, braceWeight), guide);

                    // Share the roll across the arm, then use the limited wrist pose to place the pad.
                    Vector3 upper = (arm.Elbow.position - arm.Shoulder.position).normalized;
                    Vector3 forearm = (wrist.position - arm.Elbow.position).normalized;
                    Quaternion neutral = arm.Elbow.rotation * arm.RestWrist;
                    float roll = Vector3.SignedAngle(Vector3.ProjectOnPlane(neutral * arm.PalmNormal, forearm),
                        Vector3.ProjectOnPlane(desired * arm.PalmNormal, forearm), forearm);
                    roll = Mathf.Clamp(roll, -110f, 110f) * braceWeight;
                    Quaternion turnedElbow = Quaternion.AngleAxis(roll, forearm) * arm.Elbow.rotation;
                    arm.Shoulder.rotation = Quaternion.AngleAxis(roll * .28f, upper) * arm.Shoulder.rotation;
                    arm.Elbow.rotation = turnedElbow;
                    supported = Quaternion.RotateTowards(turnedElbow * arm.RestWrist, desired, 42f);
                    wrist.rotation = supported;
                }

                Vector3 curlAxis = wrist.TransformDirection(Vector3.Cross(arm.PalmOffset, arm.PalmNormal).normalized);
                foreach (var (bone, rest, bend) in arm.FingerJoints)
                {
                    bone.localRotation = Quaternion.Slerp(bone.localRotation, rest, braceWeight);
                    bone.rotation = Quaternion.AngleAxis(-bend * braceWeight, curlAxis) * bone.rotation;
                }
            }
        }

        public void HoldStoneContact(Vector3 stone, float weight) => HoldStoneContact(stone, weight, Vector3.right);

        void HoldStoneContact(Vector3 stone, float weight, Vector3 forward)
        {
            if (weight <= 0f) return;
            Vector3 side = Vector3.Cross(Vector3.up, forward);
            PlacePalm(leftArm);
            PlacePalm(rightArm);

            void PlacePalm(PushArm arm)
            {
                if (!arm.Shoulder || !arm.Elbow || !arm.Wrist) return;
                Vector3 shoulder = arm.Shoulder.position;
                float sign = Mathf.Sign(Vector3.Dot(shoulder - pivot.position, side));
                Vector3 target = stone - forward * .265f + Vector3.up * .199f + sign * side * .133f;
                PlaceWrist(arm, Vector3.Lerp(arm.Wrist.position, target, weight), Vector3.down + side * (.44f * sign));
            }
        }

        static void PlaceWrist(PushArm arm, Vector3 target, Vector3 guide)
        {
            Vector3 shoulder = arm.Shoulder.position;
            Vector3 reach = target - shoulder;
            float a = Vector3.Distance(shoulder, arm.Elbow.position);
            float b = Vector3.Distance(arm.Elbow.position, arm.Wrist.position);
            float length = Mathf.Clamp(reach.magnitude, Mathf.Abs(a - b) + .01f, a + b - .012f);
            Vector3 direction = reach.normalized;
            Vector3 bend = Vector3.ProjectOnPlane(guide, direction).normalized;
            float along = (a * a - b * b + length * length) / (2f * length);
            Vector3 elbow = shoulder + direction * along + bend * Mathf.Sqrt(Mathf.Max(0f, a * a - along * along));
            arm.Shoulder.rotation = Quaternion.FromToRotation(arm.Elbow.position - shoulder, elbow - shoulder) *
                arm.Shoulder.rotation;
            arm.Elbow.rotation = Quaternion.FromToRotation(arm.Wrist.position - arm.Elbow.position,
                shoulder + direction * length - arm.Elbow.position) * arm.Elbow.rotation;
        }

        public void BeginStickAction(Vector3 toward)
        {
            stickThrowGrip = carryingStick ? StickHoldBlend : 0f;
            carryingStick = false;
            stickEntryFacing = pivot.localRotation;
            LookToward(toward);
            for (int i = 0; i < stickEntryWeights.Length; i++)
                stickEntryWeights[i] = mixer.GetInputWeight(i);
        }

        public void SampleStickAction(bool throwing, float seconds, float support)
        {
            if (!throwing && body && stickPickupBody && body.sharedMesh == regularBody)
                body.sharedMesh = stickPickupBody;
            float blend = StickTransition(seconds);
            pivot.localRotation = Quaternion.Slerp(stickEntryFacing, facing, blend);
            int input = throwing ? stickThrowInput : stickPickupInput;
            for (int i = 0; i < stickEntryWeights.Length; i++)
                mixer.SetInputWeight(i, Mathf.Lerp(stickEntryWeights[i], i == input ? 1f : 0f, blend));
            var clip = throwing ? stickThrow : stickPickup;
            float length = clip.GetAnimationClip().length;
            float upright = Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(length - .57f, length - .12f, seconds));
            SetStickSupport(throwing ? 0f : support * blend * (1f - upright));
            clip.SetTime(Mathf.Min(seconds, length));
            graph.Evaluate(0f);
            if (throwing)
            {
                ApplyStickGrip((1f - blend) * (StickGrip == null ? 1f :
                    stickThrowGrip * (1f - stickEntryWeights[stickHoldInput])));
                SetStickGripShape(stickThrowGrip * (1f - blend));
            }
        }

        public void AlignStickPickup(Vector3 contact, float weight)
        {
            if (weight <= 0f || rightArm.PalmOffset == Vector3.zero) return;
            var wrist = rightArm.Wrist;
            Quaternion rotation = wrist.rotation;
            Vector3 target = wrist.position + contact - StickPalm;
            Vector3 bend = rightArm.Elbow.position - rightArm.Shoulder.position;
            PlaceWrist(rightArm, Vector3.Lerp(wrist.position, target, weight), bend);
            wrist.rotation = rotation;
        }

        public void HoldStick()
        {
            RestoreStickBody();
            stickHoldTime = 0f;
            stickHoldAge = 0f;
            if (stickHold.IsValid())
            {
                if (StickGrip != null)
                    for (int i = 0; i < stickEntryWeights.Length; i++) stickEntryWeights[i] = mixer.GetInputWeight(i);
                SetPoseInput(stickHoldInput);
                stickHold.SetTime(0d);
                graph.Evaluate(0f);
            }
            stickWristOffset = pivot.InverseTransformVector(rightArm.Wrist.position - rightArm.Shoulder.position);
            stickWristRotation = Quaternion.Inverse(pivot.rotation) * rightArm.Wrist.rotation;
            for (int i = 0; i < stickFingerPose.Length; i++)
                stickFingerPose[i] = rightArm.FingerJoints[i].bone.localRotation;
            if (StickGrip != null && stickHold.IsValid())
            {
                for (int i = 0; i < stickEntryWeights.Length; i++) mixer.SetInputWeight(i, stickEntryWeights[i]);
                graph.Evaluate(0f);
            }
            carryingStick = true;
        }

        void ApplyStickGrip(float weight)
        {
            if (weight <= .001f) return;
            var wrist = rightArm.Wrist;
            Vector3 target = rightArm.Shoulder.position + pivot.TransformVector(stickWristOffset);
            Quaternion rotation = Quaternion.Slerp(wrist.rotation, pivot.rotation * stickWristRotation, weight);
            PlaceWrist(rightArm, Vector3.Lerp(wrist.position, target, weight), Vector3.down + pivot.right * .46f);
            wrist.rotation = rotation;
            for (int i = 0; i < stickFingerPose.Length; i++)
            {
                var finger = rightArm.FingerJoints[i].bone;
                finger.localRotation = Quaternion.Slerp(finger.localRotation, stickFingerPose[i], weight);
            }
        }

        public void ReleaseStickPose()
        {
            carryingStick = false;
            RestoreStickBody();
        }

        void RestoreStickBody()
        {
            SetStickSupport(0f);
            if (body && stickPickupBody && body.sharedMesh == stickPickupBody) body.sharedMesh = regularBody;
            SetStickGripShape(0f);
        }

        void SetStickGripShape(float weight)
        {
            if (StickGrip == null) return;
            if (weight <= 0f)
            {
                if (body.sharedMesh == stickHoldBody) body.sharedMesh = regularBody;
                return;
            }
            if (body.sharedMesh == regularBody) body.sharedMesh = stickHoldBody;
            if (body.sharedMesh == stickHoldBody) body.SetBlendShapeWeight(stickGripShape, 100f * weight);
        }

        void SetStickSupport(float support)
        {
            pivot.localPosition += Vector3.up * (support - stickSupport);
            stickSupport = support;
        }

        public void PickUp(Vector3 toward)
        {
            LookToward(toward);
            pickingUp = true;
            times[(int)Motion.PickUp] = 0d;
        }

        public void BeginStakePull(Vector3 toward)
        {
            if (!stakePull.IsValid()) return;
            stakeEntryFacing = pivot.localRotation;
            LookToward(toward);
            for (int i = 0; i < stakeEntryWeights.Length; i++)
                stakeEntryWeights[i] = mixer.GetInputWeight(i);
        }

        public void SampleStakePull(float seconds)
        {
            if (!stakePull.IsValid()) return;
            float blend = Mathf.SmoothStep(0f, 1f, Mathf.Clamp01(seconds / .36f));
            pivot.localRotation = Quaternion.Slerp(stakeEntryFacing, facing, blend);
            for (int i = 0; i < stakeEntryWeights.Length; i++)
                mixer.SetInputWeight(i, i == stakePullInput ? blend : stakeEntryWeights[i] * (1f - blend));
            stakePull.SetTime(Mathf.Min(seconds, stakePull.GetAnimationClip().length));
            graph.Evaluate(0f);
        }

        public void BeginLanternLift(Vector3 toward)
        {
            LookToward(toward);
            current = Motion.RaiseLantern;
            times[(int)current] = 0d;
        }

        public void SampleLanternLift(float seconds, float delta)
        {
            pivot.localRotation = Quaternion.Slerp(pivot.localRotation, facing, 1f - Mathf.Exp(-14f * delta));
            int input = (int)Motion.RaiseLantern;
            float blend = 1f - Mathf.Exp(-24f * delta);
            for (int i = 0; i < mixer.GetInputCount(); i++)
                mixer.SetInputWeight(i, Mathf.Lerp(mixer.GetInputWeight(i), i == input ? 1f : 0f, blend));
            clips[input].SetTime(Mathf.Min(seconds, LanternLiftDuration));
            graph.Evaluate(0f);
        }

        public void CarryLantern() => carryingLantern = true;

        public void BeginKnockdown(Vector3 toward)
        {
            defeatEntryFacing = pivot.localRotation;
            LookToward(toward);
            if (body && defeatBody) body.sharedMesh = defeatBody;
            for (int i = 0; i < defeatEntryWeights.Length; i++)
                defeatEntryWeights[i] = mixer.GetInputWeight(i);
            current = Motion.Defeat;
        }

        public void SampleKnockdown(float seconds)
        {
            int input = (int)Motion.Defeat;
            float blend = Mathf.SmoothStep(0f, 1f, Mathf.Clamp01(seconds / .12f));
            float turn = Mathf.SmoothStep(0f, 1f, Mathf.Clamp01(seconds / .19f));
            pivot.localRotation = Quaternion.Slerp(defeatEntryFacing, facing, turn);
            for (int i = 0; i < defeatEntryWeights.Length; i++)
                mixer.SetInputWeight(i, Mathf.Lerp(defeatEntryWeights[i], i == input ? 1f : 0f, blend));
            clips[input].SetTime(Mathf.Min(seconds, KnockdownDuration));
            SetEyesClosed(seconds >= .84f);
            graph.Evaluate(0f);
        }

        public void Reset()
        {
            EndBracedPush();
            ReleaseStickPose();
            pickingUp = false;
            gaitPhase = StartingGaitPhase;
            pivot.localPosition = Vector3.zero;
            pivot.localRotation = facing;
            if (current == Motion.Defeat || stonePush.IsValid() && mixer.GetInputWeight(stonePushInput) > .001f ||
                stakePull.IsValid() && mixer.GetInputWeight(stakePullInput) > .001f ||
                stickPickup.IsValid() && mixer.GetInputWeight(stickPickupInput) > .001f ||
                stickThrow.IsValid() && mixer.GetInputWeight(stickThrowInput) > .001f ||
                stickHold.IsValid() && mixer.GetInputWeight(stickHoldInput) > .001f)
            {
                current = Motion.Idle;
                if (body) body.sharedMesh = regularBody;
                SetEyesClosed(false);
                SetPoseInput((int)Motion.Idle);
                times[(int)Motion.Idle] = 0d;
                clips[(int)Motion.Idle].SetTime(0d);
                graph.Evaluate(0f);
            }
            if (current == Motion.Land) current = Motion.Idle;
        }

        public bool HoldCrouched(Vector3 direction, float dt)
        {
            LookToward(direction);
            Update(Vector2.zero, Vector3.zero, true, false, 0f, true, false, true, dt);
            int crouch = (int)Motion.Crouch;
            return times[crouch] >= clips[crouch].GetAnimationClip().length &&
                Quaternion.Angle(pivot.localRotation, facing) < 7f;
        }

        public bool TurnCrouched(Vector3 direction, float dt)
        {
            LookToward(direction);
            Quaternion before = pivot.localRotation;
            pivot.localRotation = Quaternion.RotateTowards(before, facing, 380f * dt);
            // Foot travel around the body during a turn drives the same stepping cycle as sneaking.
            float arc = Quaternion.Angle(before, pivot.localRotation) * Mathf.Deg2Rad * .105f;
            Animate(arc, true, false, 0f, true, false, false, dt);
            return Quaternion.Angle(pivot.localRotation, facing) < 1f;
        }

        public bool Update(Vector2 input, Vector3 displacement, bool grounded, bool landed, float airPhase,
            bool quiet, bool sprint, bool hidden, float dt)
        {
            float distance = displacement.magnitude;
            if (dt > 0f && distance / dt > .10f)
                LookToward(displacement / dt);
            else if (input.sqrMagnitude > .015f)
                LookToward(new Vector3(input.x, 0f, input.y * .71f));
            pivot.localRotation = Quaternion.Slerp(pivot.localRotation, facing, 1f - Mathf.Exp(-13f * dt));
            return Animate(distance, grounded, landed, airPhase, quiet, sprint, hidden, dt);
        }

        bool Animate(float distance, bool grounded, bool landed, float airPhase, bool quiet, bool sprint,
            bool hidden, float dt)
        {
            bool moving = dt > 0f && distance / dt > .10f;
            int pickupIndex = (int)Motion.PickUp;
            if (!grounded || moving || quiet || hidden || times[pickupIndex] >= clips[pickupIndex].GetAnimationClip().length)
                pickingUp = false;

            Motion next;
            if (hidden) next = Motion.Crouch;
            else if (!grounded) next = Motion.Air;
            else if (landed || PlantingLanding || (current == Motion.Land && !moving &&
                times[(int)Motion.Land] < clips[(int)Motion.Land].GetAnimationClip().length))
                next = Motion.Land;
            else if (quiet) next = moving ? Motion.Sneak : Motion.Crouch;
            else if (pickingUp) next = Motion.PickUp;
            else if (moving) next = carryingLantern
                ? (sprint ? Motion.RunLantern : Motion.WalkLantern)
                : (sprint ? Motion.Run : Motion.Walk);
            else next = carryingLantern ? Motion.RaiseLantern : Motion.Idle;

            if (landed) gaitPhase = StartingGaitPhase;
            bool steppingOutOfLanding = GaitDistance(next) > 0 && mixer.GetInputWeight((int)Motion.Land) > .03f;
            if (next != current)
            {
                if (next == Motion.Crouch && current == Motion.Sneak)
                    times[(int)next] = clips[(int)next].GetAnimationClip().length;
                else if (next == Motion.Crouch || next == Motion.PickUp || next == Motion.Land)
                    times[(int)next] = 0d;
                current = next;
            }

            double cycleDistance = GaitDistance(current);
            bool step = false;
            if (cycleDistance > 0)
            {
                // The Blender clips move a planted ankle back by this distance per cycle.
                // Advancing by actual travel keeps that ankle over the same spot on the ground.
                double nextPhase = gaitPhase + distance / (cycleDistance * ModelScale);
                step = Math.Floor(nextPhase * 2) != Math.Floor(gaitPhase * 2);
                gaitPhase = nextPhase % 1;
            }

            float blendRate = steppingOutOfLanding ? 52f : current == Motion.Air || current == Motion.Land ? 30f : 17f;
            float blend = 1f - Mathf.Exp(-blendRate * dt);
            if (carryingStick && StickGrip != null && StickHoldBlend < 1f)
            {
                float previous = StickHoldBlend;
                stickHoldAge += dt;
                blend = (StickHoldBlend - previous) / (1f - previous);
            }
            if (climb.IsValid()) mixer.SetInputWeight(climbInput, Mathf.Lerp(mixer.GetInputWeight(climbInput), 0f, blend));
            if (stonePush.IsValid())
                mixer.SetInputWeight(stonePushInput, Mathf.Lerp(mixer.GetInputWeight(stonePushInput), 0f, blend));
            if (stakePull.IsValid())
                mixer.SetInputWeight(stakePullInput, Mathf.Lerp(mixer.GetInputWeight(stakePullInput), 0f, blend));
            if (stickPickup.IsValid())
                mixer.SetInputWeight(stickPickupInput, Mathf.Lerp(mixer.GetInputWeight(stickPickupInput), 0f, blend));
            if (stickThrow.IsValid())
                mixer.SetInputWeight(stickThrowInput, Mathf.Lerp(mixer.GetInputWeight(stickThrowInput), 0f, blend));
            bool holdIdle = stickHold.IsValid() && carryingStick && current == Motion.Idle;
            float holdWeight = 0f;
            if (stickHold.IsValid())
            {
                holdWeight = Mathf.Lerp(mixer.GetInputWeight(stickHoldInput), holdIdle ? 1f : 0f, blend);
                mixer.SetInputWeight(stickHoldInput, holdWeight);
                if (holdIdle)
                {
                    stickHoldTime = Mathf.Repeat(stickHoldTime + dt, stickHold.GetAnimationClip().length);
                    stickHold.SetTime(stickHoldTime);
                }
            }
            for (int i = 0; i < clips.Length; i++)
            {
                var motion = (Motion)i;
                float weight = Mathf.Lerp(mixer.GetInputWeight(i), current == motion && !holdIdle ? 1f : 0f, blend);
                mixer.SetInputWeight(i, weight);
                if (weight < .0001f) continue;

                double length = clips[i].GetAnimationClip().length;
                if (GaitDistance(motion) > 0)
                    times[i] = gaitPhase * length;
                else if (motion == Motion.RaiseLantern)
                    times[i] = length;
                else if (motion == Motion.Air)
                    times[i] = !grounded ? airPhase * length : landed ? length : times[i];
                else if (motion == Motion.Crouch || motion == Motion.PickUp || motion == Motion.Land)
                    times[i] = Math.Min(times[i] + dt * (motion == Motion.Crouch ? 2.6f : 1f), length);
                else
                    times[i] = (times[i] + dt) % length;
                clips[i].SetTime(times[i]);
            }
            graph.Evaluate(0f);
            ApplyBreathing(dt);
            if (carryingStick)
            {
                if (!holdIdle || StickGrip == null)
                    ApplyStickGrip((1f - holdWeight) * (StickGrip == null ? 1f : StickHoldBlend));
                SetStickGripShape(StickHoldBlend);
            }
            return step;
        }

        void ApplyBreathing(float dt)
        {
            if (dt <= 0f) return;
            breathPhase = Mathf.Repeat(breathPhase + dt / 3.5f, 1f);
            float locomotion = mixer.GetInputWeight((int)Motion.Walk) + mixer.GetInputWeight((int)Motion.Run) +
                mixer.GetInputWeight((int)Motion.WalkLantern) + mixer.GetInputWeight((int)Motion.RunLantern);
            if (locomotion < .0001f || !spine || !chest) return;

            // Sample a separate clock so the chest does not reset with each stride.
            float breath = Mathf.Sin(2f * Mathf.PI * breathPhase) * locomotion;
            Vector3 sideways = pivot.right;
            spine.rotation = Quaternion.AngleAxis(.38f * breath, sideways) * spine.rotation;
            chest.rotation = Quaternion.AngleAxis(.67f * breath, sideways) * chest.rotation;
        }

        static double GaitDistance(Motion motion) => motion switch
        {
            Motion.Walk or Motion.WalkLantern => .64,
            Motion.Run or Motion.RunLantern => .95,
            Motion.Sneak => .47,
            _ => 0
        };

        void LookToward(Vector3 toward)
        {
            toward.y = 0;
            if (toward.sqrMagnitude > .0025f)
                facing = Quaternion.LookRotation(toward);
        }

        public void Dispose()
        {
            if (graph.IsValid()) graph.Destroy();
        }
    }
}

