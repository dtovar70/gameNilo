using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Animations;
using UnityEngine.Playables;

namespace GameTwo
{
    public sealed class LumberjackEncounter : MonoBehaviour
    {
        enum Stage { Waiting, Chopping, Listening, Chasing, Searching, Striking, Caught, Leaving, Retreating, Finished, Bridge }
        enum Motion { Walk, Run, Chop, Search, Leave, Strike, ChopAlternate }
        enum Cover { Outside, Approach, Ducking, Entering, Turning, Hidden, Exiting }

        [SerializeField] SamaraFlight samara;
        [SerializeField] ForestRefuge refuge;
        [SerializeField] float lookout = 98.60f;

        const float BossScale = 2.05f;
        const float WalkCycleFrames = 46f;
        const float WalkStride = .40f * WalkCycleFrames / 24f * BossScale;
        const float RunStride = 1.85f * 28f / 24f * BossScale;
        const int FirstWalkFrame = 43;
        const int LampReleaseFrame = 53;
        const int LampImpactFrame = 64;
        const int LampStableFrame = 81;
        const float DepartureTurn = (FirstWalkFrame - 1f) / 24f;
        const float DropDelay = (LampReleaseFrame - FirstWalkFrame) / 24f;
        const float DropToImpact = (LampImpactFrame - LampReleaseFrame) / 24f;
        const float StrikeImpact = 18f / 24f;
        const float ChaseSpeed = 2.64f;
        const float SprintChaseSpeed = 6.25f;
        const float RefugeExitDetectionRange = 6.4f;
        const float RunningFootstepRange = 21.5f;
        const float LeaveWalkSpeed = .40f * BossScale * .82f;
        static readonly int[] ChopFrames = { 20, 52, 74 };
        static readonly string[] ClipNames = { "Walk_Cojera", "Run_Cojera", "Chop_Tree", "Search_Sniff",
            "Turn_Leave_DropLamp", "Axe_Strike", "Chop_Tree" };
        static readonly int GrassAtLamp = Shader.PropertyToID("_ForestLanternRest");
        static readonly int BackBounce = Shader.PropertyToID("_ReboteEspalda");
        static readonly int SweaterBounce = Shader.PropertyToID("_ReboteSueter");
        static readonly int ClothFill = Shader.PropertyToID("_LuzTela");
        static readonly Vector2[] RetreatPath = { new(4.25f, 1.30f), new(3.40f, 9.66f),
            new(3.75f, 17.26f), new(5.85f, 22.96f), new(12.0f, 33.16f) };

        Stage stage;
        Cover cover;
        Motion motion, previousMotion;
        Transform actor, visual, root, lampSocket, lamp, flame, strikeSocket, treePivot;
        readonly Transform[] bark = new Transform[3];
        readonly Pose[] lampDrop = new Pose[LampStableFrame - LampReleaseFrame + 1];
        Vector3 modelForward, bindRoot, lastKnown, noise, strikeOffset;
        Vector3 retreatHeading;
        Vector3 lampCorrection, aimDirection = Vector3.right;
        Pose lampReleasePose;
        Vector3 shakeAxis = Vector3.right;
        Quaternion chopFacing, bindRootRotation;
        Light lampLight, pathBeam, edgeLight;
        AudioSource sound;
        AudioClip chopSound, branchSound, landSound;
        ForestAxeChips chips;
        LumberjackGrounding grounding;
        PlayableGraph graph;
        AnimationMixerPlayable mixer;
        AnimationClipPlayable[] clips;
        readonly Dictionary<Material, Material> actorMaterials = new();
        float age, poseTime, previousTime, fade, elapsed, lastPoseTime, exposed, pickupTime, hitFade;
        float lampDropTime, lampRestHeight;
        float shakeTime = 1f;
        int impact, retreatWaypoint;
        bool released, settled, collecting, carried, exitDirectionReady;

        internal bool Carrying => carried;
        internal float Lookout => lookout;
        internal bool IsPursuing => stage is Stage.Chasing or Stage.Striking;
        internal bool BlocksMovement => collecting || cover != Cover.Outside || stage == Stage.Caught;
        internal bool IsInside => cover is Cover.Entering or Cover.Turning or Cover.Hidden;
        internal bool CanHide(LaundryDoll player) => !collecting && stage != Stage.Caught && cover == Cover.Outside &&
            player.Grounded && refuge && refuge.AtEntrance(player.Position);
        internal bool CanTake(LaundryDoll player) => settled && AwayFromLamp && !carried && !collecting && cover == Cover.Outside &&
            player.Grounded && (player.Position - TakePosition).sqrMagnitude < .92f * .92f;
        bool AwayFromLamp => stage == Stage.Finished || stage == Stage.Retreating && !Near(lamp.position, 3.5f);
        internal bool CanExit => cover == Cover.Hidden;
        internal bool Restarted { get; private set; }
        internal float HitFade => hitFade;
        Vector3 TakePosition => lamp.position - Vector3.up * .12f;

        internal void MoveEast(float distance)
        {
            Vector3 offset = Vector3.right * distance;
            transform.position += offset;
            if (refuge) refuge.transform.position += offset;
            lookout += distance;
        }

        void Start() => PrepareEncounter();

        internal void Advance(LaundryDoll player, Vector2 input, bool step, bool landed, bool quiet, bool run, bool use, float dt)
        {
            Restarted = false;
            if (dt <= 0f || !actor) return;
            if (stage == Stage.Bridge)
            {
                AdvanceCover(player, input, use, dt);
                elapsed += dt;
                PresentLamp(player, dt);
                return;
            }
            bool wasExiting = cover == Cover.Exiting;
            if (stage != Stage.Caught) AdvanceCover(player, input, use, dt);
            if (stage == Stage.Waiting)
            {
                if (player.Position.x < lookout - 19f || player.Position.y < 7.35f) return;
                Enter(Stage.Chopping, Motion.Chop);
                fade = 1f;
            }

            age += dt;
            elapsed += dt;
            fade = Mathf.Min(1f, fade + dt * 5.5f);
            bool fadeAfterFall = stage == Stage.Caught && age > player.KnockdownDuration - .20f;
            hitFade = Mathf.MoveTowards(hitFade, fadeAfterFall ? 1f : 0f, dt * 2.7f);
            lastPoseTime = poseTime;
            Vector3 position = player.Position;
            bool noisy = !IsInside && (landed || step && !quiet);
            float distancePastRefuge = refuge.transform.position.x - 1.65f - position.x;
            bool fleeingPastRefuge = cover == Cover.Outside && distancePastRefuge > 0f && position.y >= 7.35f;
            if (wasExiting && cover == Cover.Outside) NoticeRefugeExit(position);
            bool sawPlayer = CanSee(position);
            switch (stage)
            {
                case Stage.Chopping:
                    AdvanceChopping(position, noisy, run, landed, dt);
                    break;
                case Stage.Listening:
                    TurnTowards(noise - actor.position, 166f, dt);
                    poseTime = Mathf.Min(.72f, poseTime + dt);
                    if (age >= .61f)
                    {
                        lastKnown = noise;
                        Enter(Stage.Chasing, Motion.Run, .08f);
                    }
                    break;
                case Stage.Chasing:
                    float pace = fleeingPastRefuge
                        ? Mathf.SmoothStep(ChaseSpeed, SprintChaseSpeed, Mathf.InverseLerp(0f, 2.4f, distancePastRefuge))
                        : ChaseSpeed;
                    pace *= Mathf.SmoothStep(.42f, 1f, Mathf.Clamp01(age / 1.05f));
                    if (IsInside)
                    {
                        Vector3 watch = refuge.WatchPoint;
                        float remaining = Planar(watch - actor.position).magnitude;
                        float braking = Mathf.SmoothStep(.24f, 1f, Mathf.InverseLerp(.39f, 2.8f, remaining));
                        Move(watch, pace * braking, RunStride, dt);
                        if (Near(watch, .40f)) Enter(Stage.Searching, Motion.Search);
                    }
                    else
                    {
                        if (fleeingPastRefuge || sawPlayer || noisy && Near(position, run ? RunningFootstepRange : 9.2f))
                            lastKnown = position;
                        Move(lastKnown, pace, RunStride, dt);
                        Vector3 towardPlayer = Planar(position - actor.position).normalized;
                        if (sawPlayer && Near(position, strikeOffset.magnitude + .22f) &&
                            Vector3.Dot(Facing, towardPlayer) > .86f)
                            Enter(Stage.Striking, Motion.Strike);
                        else if (!fleeingPastRefuge && (age > 17.5f || position.y < 7.35f ||
                                 !sawPlayer && age > 1.9f && Near(lastKnown, .31f)))
                            Enter(Stage.Searching, Motion.Search);
                    }
                    break;
                case Stage.Searching:
                    if (IsInside && !Near(refuge.WatchPoint, .65f))
                    {
                        Enter(Stage.Chasing, Motion.Run);
                        break;
                    }
                    TurnTowards(refuge.Inside - actor.position, 46f, dt);
                    float inhale = Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(1.40f, 1.68f, poseTime)) *
                        (1f - Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(2.42f, 2.68f, poseTime)));
                    poseTime = Mathf.Min(poseTime + dt * Mathf.Lerp(.74f, .46f, inhale), Length(Motion.Search));
                    if (!IsInside && sawPlayer && Near(position, strikeOffset.magnitude + .10f))
                        Enter(Stage.Striking, Motion.Strike);
                    else if (poseTime >= Length(Motion.Search))
                        Enter(Stage.Leaving, Motion.Leave);
                    break;
                case Stage.Striking:
                    AdvanceStrike(position, fleeingPastRefuge, dt);
                    break;
                case Stage.Caught:
                    poseTime = Mathf.Min(poseTime + dt, Length(Motion.Strike));
                    player.SampleKnockdown(age, dt);
                    if (age >= player.KnockdownDuration + .27f) Retry(player);
                    break;
                case Stage.Leaving:
                    poseTime = Mathf.Min(poseTime + dt, DepartureTurn);
                    break;
                case Stage.Retreating:
                    MoveIntoDarkness(dt);
                    break;
            }

            if (shakeTime < 1f) PresentTree(dt);
            if (graph.IsValid())
            {
                Sample();
                if (stage == Stage.Leaving && poseTime >= DepartureTurn) StartRetreat();
                if (stage == Stage.Striking && lastPoseTime < StrikeImpact && poseTime >= StrikeImpact)
                    CheckStrike(player);
            }
            if (stage is Stage.Chasing or Stage.Searching or Stage.Leaving or Stage.Retreating or Stage.Striking)
            {
                float visibility = 1f - Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(5f, 17.5f, actor.position.z));
                grounding.Present(actor.position, Facing, stage == Stage.Retreating, visibility, dt);
            }
            else grounding.Clear(dt);
            AdvanceLampDrop(dt);

            if (use && !quiet && CanTake(player) && player.LanternGrip)
            {
                collecting = true;
                pickupTime = 0f;
                player.BeginLanternLift(TakePosition);
            }
            if (collecting) AdvancePickup(player, dt);
            PresentLamp(player, dt);
        }

        void NoticeRefugeExit(Vector3 position)
        {
            if (stage is not (Stage.Chasing or Stage.Searching or Stage.Leaving or Stage.Retreating) ||
                !Near(position, RefugeExitDetectionRange)) return;
            lastKnown = position;
            if (stage == Stage.Chasing) return;
            edgeLight.intensity = .84f;
            Enter(Stage.Chasing, Motion.Run);
        }

        void AdvanceCover(LaundryDoll player, Vector2 input, bool use, float dt)
        {
            if (cover == Cover.Outside && CanHide(player) &&
                (use || input.y > .25f && refuge.AtOpening(player.Position)))
            {
                cover = Cover.Approach;
                exitDirectionReady = false;
            }

            switch (cover)
            {
                case Cover.Approach:
                    Vector3 approach = refuge.ApproachPoint(player.Position);
                    if (player.MoveInCover(approach, false, dt) && approach == refuge.Mouth) cover = Cover.Ducking;
                    break;
                case Cover.Ducking:
                    if (player.HoldCrouched(refuge.Inward, dt)) cover = Cover.Entering;
                    break;
                case Cover.Entering:
                    if (player.MoveInCover(refuge.Inside, true, dt)) cover = Cover.Turning;
                    break;
                case Cover.Turning:
                    if (player.TurnCrouched(-refuge.Inward, dt)) cover = Cover.Hidden;
                    break;
                case Cover.Hidden:
                    exitDirectionReady |= input.y > -.30f;
                    if (use || exitDirectionReady && input.y < -.60f) cover = Cover.Exiting;
                    else player.HoldCrouched(-refuge.Inward, dt);
                    break;
                case Cover.Exiting:
                    if (player.MoveInCover(refuge.Outside, true, dt)) cover = Cover.Outside;
                    break;
            }
        }

        void AdvanceChopping(Vector3 point, bool noisy, bool run, bool landed, float dt)
        {
            poseTime = Mathf.Min(poseTime + dt, Length(motion));
            if (impact < ChopFrames.Length && poseTime >= (ChopFrames[impact] - 1f) / 24f)
            {
                Vector3 contact = bark[impact++].position;
                shakeAxis = Vector3.Cross(Vector3.up, Planar(contact - actor.position)).normalized;
                shakeTime = 0f;
                Sound(chopSound, contact, .85f);
                chips.Scatter(contact, -Facing);
            }

            if (point.x >= lookout && (!samara || samara.Completed))
            {
                exposed += dt;
                float radius = landed || run ? 12.2f : 10.25f;
                if (noisy && Near(point, radius) || exposed >= .68f)
                {
                    noise = point;
                    Sound(branchSound, point, .64f);
                    Enter(Stage.Listening, Motion.Search, .11f);
                    return;
                }
            }
            else exposed = 0f;

            if (poseTime >= Length(motion))
            {
                impact = 0;
                Enter(Stage.Chopping, motion == Motion.Chop ? Motion.ChopAlternate : Motion.Chop);
            }
        }

        void PresentTree(float dt)
        {
            shakeTime = Mathf.Min(1f, shakeTime + dt);
            float decay = Mathf.Exp(-3.7f * shakeTime) * (1f - Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(.73f, 1f, shakeTime)));
            float angle = 1.20f * Mathf.Sin(shakeTime * 15.2f) * decay;
            treePivot.rotation = Quaternion.AngleAxis(angle, shakeAxis);
        }

        void AdvanceStrike(Vector3 player, bool fleeingPastRefuge, float dt)
        {
            poseTime = Mathf.Min(poseTime + dt, Length(Motion.Strike));
            float aimLead = fleeingPastRefuge ? .07f : .12f;
            if (!IsInside && poseTime < StrikeImpact - aimLead)
            {
                Vector3 toPlayer = Planar(player - actor.position);
                if (toPlayer.sqrMagnitude > .04f)
                {
                    Quaternion aim = Quaternion.LookRotation(toPlayer) * Quaternion.Inverse(Quaternion.LookRotation(strikeOffset));
                    actor.rotation = Quaternion.RotateTowards(actor.rotation, aim, 190f * dt);
                    Vector3 target = player - toPlayer.normalized * strikeOffset.magnitude;
                    float approachSpeed = fleeingPastRefuge ? SprintChaseSpeed : 1.83f;
                    Vector3 p = Vector3.MoveTowards(actor.position,
                        actor.position + Planar(target - actor.position), approachSpeed * dt);
                    actor.position = ForestRefuge.GroundAt(p);
                }
            }
            if (poseTime >= Length(Motion.Strike) && !IsInside && (fleeingPastRefuge || CanSee(player)))
            {
                lastKnown = player;
                Enter(Stage.Chasing, Motion.Run, .19f);
            }
            else if (poseTime >= Length(Motion.Strike)) Enter(Stage.Searching, Motion.Search);
        }

        void CheckStrike(LaundryDoll player)
        {
            Vector3 chest = player.Position + Vector3.up * .94f;
            Sound(chopSound, strikeSocket.position, .68f);
            if (IsInside || (strikeSocket.position - chest).sqrMagnitude > .86f * .86f ||
                Physics.Linecast(actor.position + Vector3.up * 1.5f, chest, 1, QueryTriggerInteraction.Ignore))
                return;
            player.BeginKnockdown(actor.position);
            Enter(Stage.Caught, Motion.Strike, StrikeImpact);
        }

        void Retry(LaundryDoll player)
        {
            player.Teleport(refuge.Checkpoint);
            cover = Cover.Outside;
            actor.SetPositionAndRotation(ForestRefuge.GroundAt(transform.position), chopFacing);
            exposed = 0f;
            impact = 0;
            Restarted = true;
            Enter(Stage.Chopping, Motion.Chop);
            fade = 1f;
        }

        void AdvancePickup(LaundryDoll player, float dt)
        {
            pickupTime += dt;
            player.SampleLanternLift(pickupTime, dt);
            if (!carried && pickupTime >= player.LanternLiftDuration * .50f)
            {
                Sound(landSound, lamp.position, .24f);
                lamp.SetParent(player.LanternGrip, false);
                lamp.localPosition = Vector3.zero;
                lamp.localScale = Vector3.one * .76f;
                player.CarryLantern();
                carried = true;
            }
            if (pickupTime >= player.LanternLiftDuration) collecting = false;
        }

        void PresentLamp(LaundryDoll player, float dt)
        {
            float pulse = 1f + .044f * Mathf.Sin(elapsed * 8.2f) + .021f * Mathf.Sin(elapsed * 14.7f);
            lampLight.enabled = !carried;
            pathBeam.enabled = carried;
            if (carried)
            {
                lamp.rotation = Quaternion.LookRotation(player.Facing);
                Vector3 forward = Planar(player.Facing).normalized;
                aimDirection = Vector3.Slerp(aimDirection, forward, 1f - Mathf.Exp(-9f * dt));
                Vector3 beamStart = player.Position + Vector3.up * .81f + aimDirection * .23f;
                pathBeam.transform.SetPositionAndRotation(beamStart,
                    Quaternion.LookRotation(aimDirection * 3.65f - Vector3.up * .91f));
                pathBeam.intensity = 2.65f * pulse;
            }
            else
            {
                lampLight.transform.position = flame.position + Vector3.up * (settled ? .15f : 0f);
                lampLight.intensity = (settled ? 1.47f : .54f) * pulse;
                lampLight.range = settled ? 3.1f : 1.9f;
            }
            if (settled)
                Shader.SetGlobalVector(GrassAtLamp, new Vector4(lamp.position.x, lamp.position.y, lamp.position.z,
                    carried ? 0f : 1f));
        }

        void PrepareEncounter()
        {
            const string path = "Lenador/Lenador";
            var model = Resources.Load<GameObject>(path);
            var lantern = Resources.Load<GameObject>("Lenador/Farola");
            actor = new GameObject("Leñador").transform;
            actor.SetParent(transform, false);
            visual = Instantiate(model, actor).transform;
            visual.localScale = Vector3.one * BossScale;
            Transform marker = Find(visual, "Direccion");
            root = Find(visual, "root");
            lampSocket = Find(visual, "FarolaAnclaje");
            strikeSocket = Find(visual, "ImpactoHachazo");
            modelForward = Planar(visual.InverseTransformPoint(marker.position)).normalized;
            bindRoot = actor.InverseTransformPoint(root.position);
            bindRootRotation = Quaternion.Inverse(actor.rotation) * root.rotation;
            chopFacing = Face(Vector3.forward);
            actor.SetPositionAndRotation(ForestRefuge.GroundAt(transform.position), chopFacing);
            Transform trunk = Find(visual, "TroncoDeTala");
            treePivot = new GameObject("Apoyo del árbol de tala").transform;
            treePivot.SetParent(transform, false);
            treePivot.position = ForestRefuge.GroundAt(new Vector3(trunk.position.x, actor.position.y, trunk.position.z));
            trunk.SetParent(treePivot, true);
            ForestSceneryCollisions.AddCollider(trunk.GetComponent<MeshFilter>());
            for (int i = 0; i < bark.Length; i++)
            {
                bark[i] = Find(visual, "ImpactoTala_" + ChopFrames[i]);
                bark[i].SetParent(trunk, true);
            }
            chips = new ForestAxeChips(transform);
            PrepareRetreatMaterials();

            lamp = Instantiate(lantern, transform).transform;
            lamp.name = "Farola encendida";
            flame = Find(lamp, "Llama");
            lampLight = AddLight("Luz de la farola en el suelo", flame, LightType.Point, new Color(1f, .62f, .32f));
            lampLight.intensity = .54f;
            lampLight.range = 1.9f;
            pathBeam = AddLight("Haz de la farola por el sendero", transform, LightType.Spot, new Color(1f, .79f, .53f));
            pathBeam.range = 8.5f;
            pathBeam.spotAngle = 57f;
            pathBeam.innerSpotAngle = 23f;
            pathBeam.cullingMask &= ~(1 << NiloVisual.CharacterLayer);
            pathBeam.enabled = false;
            edgeLight = AddLight("Recorte frío del leñador", actor, LightType.Point, new Color(.40f, .62f, .84f));
            edgeLight.transform.localPosition = new Vector3(-1.60f, 4.60f, -.98f);
            edgeLight.range = 7.6f;
            edgeLight.intensity = .84f;

            var animator = visual.GetComponentInChildren<Animator>();
            if (!animator) animator = visual.gameObject.AddComponent<Animator>();
            animator.applyRootMotion = false;
            animator.cullingMode = AnimatorCullingMode.AlwaysAnimate;
            graph = PlayableGraph.Create("Acciones del leñador");
            graph.SetTimeUpdateMode(DirectorUpdateMode.Manual);
            clips = new AnimationClipPlayable[ClipNames.Length];
            mixer = AnimationMixerPlayable.Create(graph, clips.Length);
            var imported = Resources.LoadAll<AnimationClip>(path);
            for (int i = 0; i < clips.Length; i++)
            {
                AnimationClip clip = Array.Find(imported, item => item.name == ClipNames[i]);
                if (!clip) throw new InvalidOperationException("Falta la acción del leñador " + ClipNames[i]);
                clips[i] = AnimationClipPlayable.Create(graph, clip);
                clips[i].SetApplyFootIK(false);
                clips[i].SetSpeed(0d);
                graph.Connect(clips[i], 0, mixer, i);
            }
            AnimationPlayableOutput.Create(graph, "Leñador", animator).SetSourcePlayable(mixer);
            graph.Play();
            Enter(Stage.Waiting, Motion.Walk);
            fade = 1f;
            Sample();
            grounding = new LumberjackGrounding(visual, Find(visual, "foot.L"), Find(visual, "foot.R"));
            RecordLampDrop();
            Enter(Stage.Striking, Motion.Strike, StrikeImpact);
            fade = 1f;
            Sample();
            strikeOffset = Planar(actor.InverseTransformPoint(strikeSocket.position));

            sound = new GameObject("Sonidos del leñador").AddComponent<AudioSource>();
            sound.transform.SetParent(transform, false);
            sound.spatialBlend = 1f;
            sound.minDistance = 2.2f;
            sound.maxDistance = 24f;
            sound.dopplerLevel = 0f;
            chopSound = LaundryAudio.Grain("Golpe en madera", .33f, 561, 310, .28f, 88);
            branchSound = LaundryAudio.Grain("Rama seca", .23f, 219, 1150, .18f, 0);
            landSound = LaundryAudio.Grain("Farola contra tierra", .33f, 811, 1320, .26f, 485);
            Enter(Stage.Waiting, Motion.Chop);
            fade = 1f;
            Sample();
            lamp.SetPositionAndRotation(lampSocket.position, lampSocket.rotation);
        }

        static Light AddLight(string label, Transform parent, LightType type, Color color)
        {
            var light = new GameObject(label).AddComponent<Light>();
            light.transform.SetParent(parent, false);
            light.type = type;
            light.color = color;
            light.shadows = LightShadows.None;
            return light;
        }

        void RecordLampDrop()
        {
            // Separa la caída animada en Blender de la pista que controla los pasos del leñador.
            Enter(Stage.Leaving, Motion.Leave);
            fade = 1f;
            Pose origin = default;
            for (int i = 0; i < lampDrop.Length; i++)
            {
                poseTime = (LampReleaseFrame + i - 1f) / 24f;
                Sample();
                if (i == 0) origin = new Pose(lampSocket.position, lampSocket.rotation);
                Quaternion inverse = Quaternion.Inverse(origin.rotation);
                lampDrop[i] = new Pose(inverse * (lampSocket.position - origin.position), inverse * lampSocket.rotation);
            }
            lampRestHeight = lampSocket.position.y - actor.position.y;
        }

        void AdvanceLampDrop(float dt)
        {
            if (settled) return;
            if (!released)
            {
                lamp.SetPositionAndRotation(lampSocket.position, lampSocket.rotation);
                if (stage != Stage.Retreating || age < DropDelay) return;
                released = true;
                lampReleasePose = new Pose(lamp.position, lamp.rotation);
                Vector3 end = lamp.position + lamp.rotation * lampDrop[^1].position;
                Vector3 ground = ForestRefuge.GroundAt(new Vector3(end.x, actor.position.y,
                    Mathf.Clamp(end.z, -1.65f, .85f)));
                lampCorrection = ground + Vector3.up * lampRestHeight - end;
                return;
            }

            float previous = lampDropTime;
            lampDropTime += dt;
            float frame = Mathf.Min(lampDropTime * 24f, lampDrop.Length - 1f);
            int first = Mathf.Min((int)frame, lampDrop.Length - 2);
            Pose from = lampDrop[first], to = lampDrop[first + 1];
            Vector3 offset = Vector3.Lerp(from.position, to.position, frame - first);
            Quaternion turn = Quaternion.Slerp(from.rotation, to.rotation, frame - first);
            float groundBlend = Mathf.SmoothStep(0f, 1f, Mathf.Clamp01(lampDropTime / DropToImpact));
            lamp.SetPositionAndRotation(lampReleasePose.position + lampReleasePose.rotation * offset + lampCorrection * groundBlend,
                lampReleasePose.rotation * turn);
            if (previous < DropToImpact && lampDropTime >= DropToImpact) Sound(landSound, lamp.position, .8f);
            settled = frame >= lampDrop.Length - 1f;
        }

        void StartRetreat()
        {
            Quaternion authored = root.rotation * Quaternion.Inverse(bindRootRotation);
            retreatHeading = Planar(authored * modelForward).normalized;
            Quaternion endFacing = Face(retreatHeading);
            actor.SetPositionAndRotation(root.position - endFacing * bindRoot, endFacing);
            retreatWaypoint = 0;
            Enter(Stage.Retreating, Motion.Walk);
            fade = 1f;
            Sample();
        }

        void PrepareRetreatMaterials()
        {
            Shader shader = Resources.Load<Shader>("Lenador/FiguraEnPenumbra");
            foreach (Renderer part in visual.GetComponentsInChildren<Renderer>(true))
            {
                Material[] materials = part.sharedMaterials;
                for (int i = 0; i < materials.Length; i++)
                {
                    Material source = materials[i];
                    if (!source) continue;
                    if (!actorMaterials.TryGetValue(source, out Material copy))
                    {
                        copy = new Material(source) { shader = shader };
                        if (source.name == "LenadorCuerpo")
                        {
                            copy.SetFloat(BackBounce, .235f);
                            copy.SetFloat(SweaterBounce, .18f);
                            copy.SetFloat(ClothFill, .045f);
                        }
                        else if (source.name.StartsWith("Parche trasero", StringComparison.Ordinal))
                            copy.SetFloat(ClothFill, .17f);
                        actorMaterials.Add(source, copy);
                    }
                    materials[i] = copy;
                }
                part.sharedMaterials = materials;
            }
        }

        void MoveIntoDarkness(float dt)
        {
            Vector2 offset = RetreatPath[retreatWaypoint];
            Vector3 target = refuge.transform.TransformPoint(new Vector3(offset.x, 0f, offset.y));
            // La salida ya está en Walk cuando la farola cae.
            Vector3 desiredHeading = Planar(target - actor.position).normalized;
            float turnRate = Mathf.SmoothStep(0f, .96f, Mathf.Clamp01(age / .68f));
            retreatHeading = Vector3.RotateTowards(retreatHeading, desiredHeading, turnRate * dt, 0f);
            actor.rotation = Face(retreatHeading);
            float speed = Mathf.Lerp(LeaveWalkSpeed, .96f, Mathf.SmoothStep(0f, 1f, Mathf.Clamp01(age / 6.5f)));
            StepOnGround(actor.position + retreatHeading * (speed * dt), WalkStride, dt);
            float ambient = Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(2.4f, 12.0f, actor.position.z));
            edgeLight.intensity = .84f * (1f - ambient);
            if (!Near(target, 1.08f)) return;
            if (++retreatWaypoint < RetreatPath.Length) return;
            actor.gameObject.SetActive(false);
            stage = Stage.Finished;
        }

        internal bool BeginBridge(Vector3 post)
        {
            if (!carried || stage is not (Stage.Retreating or Stage.Finished)) return false;
            actor.gameObject.SetActive(true);
            actor.SetPositionAndRotation(ForestRefuge.GroundAt(post), Face(Vector3.left));
            edgeLight.intensity = .51f;
            Enter(Stage.Bridge, Motion.Search, .15f);
            fade = 1f;
            Sample();
            return true;
        }

        internal Vector3 BridgePosition => actor.position;

        internal bool ApproachBridge(Vector3 target, bool running, float dt)
        {
            Motion gait = running ? Motion.Run : Motion.Walk;
            if (motion != gait) Enter(Stage.Bridge, gait);
            Move(target, running ? 2.92f : 1.24f, running ? RunStride : WalkStride, dt);
            SampleBridge(dt);
            return Near(target, .16f);
        }

        internal void ListenOnBridge(Vector3 target, float dt)
        {
            if (motion != Motion.Search) Enter(Stage.Bridge, Motion.Search, .2f);
            TurnTowards(target - actor.position, 62f, dt);
            poseTime = Mathf.Min(poseTime + dt * .68f, Length(motion));
            SampleBridge(dt);
        }

        internal bool AttackOnBridge(Vector3 target, float dt)
        {
            if (motion != Motion.Strike) Enter(Stage.Bridge, Motion.Strike);
            float before = poseTime;
            if (before < StrikeImpact) TurnTowards(target - actor.position, 220f, dt);
            poseTime = Mathf.Min(poseTime + dt, Length(motion));
            SampleBridge(dt);
            return before < StrikeImpact && poseTime >= StrikeImpact;
        }

        internal bool BridgeAttackEnded => motion == Motion.Strike && poseTime >= Length(motion);

        internal void FallFromBridge(Vector3 origin, Quaternion facing, float seconds, float dt)
        {
            if (motion != Motion.Strike) Enter(Stage.Bridge, Motion.Strike, .17f);
            float fall = seconds * seconds;
            actor.SetPositionAndRotation(origin + new Vector3(.32f * seconds, -5.4f * fall, .45f * seconds),
                Quaternion.AngleAxis(-Mathf.Min(94f, 92f * fall), Vector3.forward) * facing);
            edgeLight.intensity = .51f * Mathf.Clamp01(1f - seconds);
            poseTime = Mathf.Min(.40f + seconds * .48f, Length(motion));
            SampleBridge(dt);
            if (seconds > 1.43f) actor.gameObject.SetActive(false);
        }

        internal Quaternion BridgeFacing => actor.rotation;

        void SampleBridge(float dt)
        {
            fade = Mathf.Min(1f, fade + dt * 6f);
            Sample();
        }

        void Move(Vector3 target, float speed, float stride, float delta)
        {
            Vector3 direction = Planar(target - actor.position);
            if (direction.sqrMagnitude < .003f) return;
            TurnTowards(direction, 152f, delta);
            float aligned = Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(.20f, .86f, Vector3.Dot(Facing, direction.normalized)));
            Vector3 origin = actor.position;
            Vector3 point = Vector3.MoveTowards(origin, origin + direction, speed * aligned * delta);
            StepOnGround(point, stride, delta);
        }

        void StepOnGround(Vector3 point, float stride, float delta)
        {
            Vector3 origin = actor.position;
            Vector3 ground = ForestRefuge.GroundAt(point);
            if (Mathf.Abs(ground.y - origin.y) > .40f) return;
            ground.y = Mathf.MoveTowards(origin.y, ground.y, 1.6f * delta);
            actor.position = ground;
            float distance = Planar(ground - origin).magnitude;
            poseTime = Mathf.Repeat(poseTime + distance * Length(motion) / stride, Length(motion));
        }

        bool CanSee(Vector3 player)
        {
            if (IsInside || player.y < 7.35f) return false;
            Vector3 separation = Planar(player - actor.position);
            return separation.sqrMagnitude < 11.2f * 11.2f && Vector3.Dot(Facing, separation.normalized) > .31f &&
                !Physics.Linecast(actor.position + Vector3.up * 3.45f, player + Vector3.up * .83f, 1, QueryTriggerInteraction.Ignore);
        }

        bool Near(Vector3 position, float distance) => Planar(position - actor.position).sqrMagnitude < distance * distance;
        Vector3 Facing => actor.rotation * modelForward;
        Quaternion Face(Vector3 direction) => Quaternion.LookRotation(direction) *
            Quaternion.Inverse(Quaternion.LookRotation(modelForward));
        void TurnTowards(Vector3 direction, float speed, float dt)
        {
            direction = Planar(direction);
            if (direction.sqrMagnitude > .0001f)
                actor.rotation = Quaternion.RotateTowards(actor.rotation, Face(direction), speed * dt);
        }

        static Vector3 Planar(Vector3 point) => new Vector3(point.x, 0f, point.z);

        void Enter(Stage next, Motion clip, float time = 0f)
        {
            previousMotion = motion;
            previousTime = poseTime;
            motion = clip;
            poseTime = time;
            fade = 0f;
            age = 0f;
            stage = next;
        }

        void Sample()
        {
            float weight = previousMotion == motion ? 1f : Mathf.SmoothStep(0f, 1f, fade);
            for (int i = 0; i < clips.Length; i++)
                mixer.SetInputWeight(i, i == (int)motion ? weight : i == (int)previousMotion ? 1f - weight : 0f);
            clips[(int)previousMotion].SetTime(previousTime);
            clips[(int)motion].SetTime(poseTime);
            graph.Evaluate(0f);
        }

        float Length(Motion clip) => clips[(int)clip].GetAnimationClip().length;
        static Transform Find(Transform source, string name) =>
            Array.Find(source.GetComponentsInChildren<Transform>(true), item => item.name == name);

        void Sound(AudioClip clip, Vector3 position, float volume)
        {
            sound.transform.position = position;
            sound.PlayOneShot(clip, volume);
        }

        void OnDestroy()
        {
            Shader.SetGlobalVector(GrassAtLamp, Vector4.zero);
            grounding?.Clear(0f);
            if (graph.IsValid()) graph.Destroy();
            foreach (Material material in actorMaterials.Values) Destroy(material);
            chips?.Dispose();
            if (chopSound) Destroy(chopSound);
            if (branchSound) Destroy(branchSound);
            if (landSound) Destroy(landSound);
        }
    }
}
