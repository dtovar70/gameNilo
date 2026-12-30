using System;
using UnityEngine;
using static GameTwo.GameLanguage;
using Move = GameTwo.RabbitAnimation.Move;
using Object = UnityEngine.Object;

namespace GameTwo
{
    internal sealed class ForestRabbitLesson : IDisposable
    {
        enum Stage { Waiting, Running, Lifting, Trapped, Approaching, Rescuing, Thanking, Attentive, Fleeing, Safe }

        const float CueX = -7.08f;
        const float RunStart = .12f;
        const float RunSpeed = 8.4f;
        const float RunBend = -.58f;
        const float NetScale = .85f;
        const float ContactRun = 5f / 24f;
        const float EntryProgress = .889f;
        const float ThankTime = 72f / 24f;
        const float TurnTime = 14f / 24f;
        static readonly int Visibility = Shader.PropertyToID("_Visibility");
        static readonly int Dissolve = Shader.PropertyToID("_Dissolve");
        static readonly Vector3 Entrance = new Vector3(-9.18f, 0f, 4.82f);
        static readonly Vector3 Bed = new Vector3(-.47f, 0f, 1.47f);
        static readonly Vector3 Cover = new Vector3(-7.9f, 0f, 8.1f);
        // Centers of the bottom knot in the resting, closing and lifted shapes of RedRescate.
        static readonly Vector3 RestKnot = new Vector3(.012f, .016f, .018f);
        static readonly Vector3 ClosedKnot = new Vector3(-.046f, .042f, .015f);
        static readonly Vector3 RaisedKnot = new Vector3(.151f, 2.359f, .027f);
        static readonly Vector3 OpeningKnotDelta = new Vector3(-.543f, -.061f, .329f);
        static readonly Vector3 PullHeading = new Vector3(.35f, 0f, .937f).normalized;
        static readonly Vector3 PullSide = Vector3.Cross(Vector3.up, PullHeading);
        static readonly Quaternion PullFacing = Quaternion.LookRotation(PullHeading);
        static readonly Quaternion InNetFacing = Quaternion.Euler(0f, 114f, 0f);
        static readonly float CaptureStart = RunStart + EntryProgress * Vector3.Distance(Entrance, Bed) / RunSpeed;
        static readonly float RunEnd = CaptureStart + ContactRun;
        readonly LaundryDoll doll;
        readonly TrapCapture trap;
        readonly Transform rabbit, pendulum;
        readonly RabbitAnimation animation;
        readonly RabbitRescueMotion motion;
        readonly Vector3 finish, landing, netAnchor, stakeFoot, stance;
        readonly StakePullMotion stakeMotion;
        readonly Transform stake, cordTie;
        readonly Renderer tieWrap;
        readonly Material scenery, pelage, eyes, cordMaterial, upperFiber;
        readonly Renderer[] coat;
        readonly RopeMesh[] ropes;
        readonly MaterialPropertyBlock coatProperties = new MaterialPropertyBlock();
        readonly AudioSource audio;
        readonly AudioClip springSound;
        readonly Light passingLight;
        readonly LineRenderer cord;
        Stage stage;
        float elapsed, age, struggleTime, rescueViewAge;
        float windAge, nextWindLeaf = 1.9f;
        Quaternion runFacing, finalFacing;
        RabbitRescueMotion.NetPose settledNet, releasedNet;

        readonly struct RopeMesh
        {
            readonly SkinnedMeshRenderer renderer;
            readonly int tension, expand, left, right, vibration, counterVibration, opening, flutter, counterFlutter;

            internal RopeMesh(SkinnedMeshRenderer renderer)
            {
                this.renderer = renderer;
                tension = Shape(renderer, "Tension");
                expand = Shape(renderer, "TensionInversa");
                left = Shape(renderer, "EmpujeL");
                right = Shape(renderer, "EmpujeR");
                vibration = Shape(renderer, "Vibracion");
                counterVibration = Shape(renderer, "VibracionInversa");
                opening = Shape(renderer, "Apertura");
                flutter = Shape(renderer, "VientoFibras");
                counterFlutter = Shape(renderer, "VientoInverso");
            }

            static int Shape(SkinnedMeshRenderer mesh, string suffix)
            {
                for (int i = 0; i < mesh.sharedMesh.blendShapeCount; i++)
                    if (mesh.sharedMesh.GetBlendShapeName(i).EndsWith(suffix, StringComparison.Ordinal)) return i;
                return -1;
            }

            internal void Apply(RabbitRescueMotion.NetPose sample)
            {
                Weight(tension, sample.tension);
                Weight(expand, -sample.tension);
                Weight(left, sample.left);
                Weight(right, sample.right);
                Weight(vibration, sample.vibration);
                Weight(counterVibration, -sample.vibration);
                Weight(opening, sample.opening);
                Weight(flutter, sample.flutter);
                Weight(counterFlutter, -sample.flutter);
            }

            void Weight(int index, float amount)
            {
                if (index >= 0) renderer.SetBlendShapeWeight(index, Mathf.Clamp01(amount) * 100f);
            }
        }

        internal bool BlocksMovement => stage == Stage.Approaching || stage == Stage.Rescuing && age < stakeMotion.Duration;

        internal static ForestRabbitLesson Create(ForestOpening forest, LaundryDoll player, Mesh leafMesh, Material leaves)
        {
            var animal = Resources.Load<GameObject>(RabbitAnimation.AssetPath);
            var net = Resources.Load<GameObject>("Conejo/RedRescate");
            var stake = Resources.Load<GameObject>("Conejo/EstacaCabo");
            var curves = Resources.Load<TextAsset>("Conejo/RescateMovimiento");
            var capture = Resources.Load<TextAsset>("Conejo/TrampaCaptura");
            var wind = Resources.Load<TextAsset>("Conejo/TrampaViento");
            var stakeTrack = Resources.Load<TextAsset>("Nilo/NiloTirones");
            if (!animal || !net || !stake || !curves || !capture || !wind || !stakeTrack ||
                !Resources.Load<AnimationClip>("Nilo/LiberarConejo")) return null;
            var data = RabbitRescueMotion.Read(curves.bytes, capture.bytes, wind.bytes);
            return new ForestRabbitLesson(forest, player, leafMesh, leaves, animal, net, stake, data, new StakePullMotion(stakeTrack));
        }

        ForestRabbitLesson(ForestOpening forest, LaundryDoll player, Mesh leafMesh, Material leaves,
            GameObject rabbitAsset, GameObject trapAsset, GameObject stakeAsset, RabbitRescueMotion data, StakePullMotion pull)
        {
            doll = player;
            motion = data;
            stakeMotion = pull;
            finish = WithGround(Bed);
            landing = WithGround(finish + NetScale * motion.Fall(motion.FallTime).point);
            var scene = new GameObject("Claro · Rescate del conejo").transform;
            scene.SetParent(forest.transform, false);
            Transform net = Object.Instantiate(trapAsset, finish, Quaternion.identity, scene).transform;
            net.name = "Red furtiva bajo las hojas";
            net.localScale = Vector3.one * NetScale;
            net.Find("Rodada").gameObject.SetActive(false);
            scenery = new Material(Resources.Load<Shader>("Claro/CortezaDelClaro"));
            foreach (Renderer part in net.GetComponentsInChildren<Renderer>())
                part.sharedMaterial = scenery;

            var upperRope = net.Find("Cuerda superior");
            netAnchor = motion.anchor - Vector3.up * (upperRope ? .18f : 0f);
            var fiberShader = Resources.Load<Shader>("Claro/FibraDeTrampa");
            if (upperRope)
            {
                upperFiber = new Material(fiberShader);
                upperFiber.SetFloat("_Exposure", .23f);
                upperRope.GetComponent<Renderer>().sharedMaterial = upperFiber;
            }
            pendulum = new GameObject("Anclaje fijo de la red").transform;
            pendulum.SetParent(net, false);
            pendulum.SetPositionAndRotation(finish + netAnchor * NetScale, Quaternion.identity);
            var cloth = net.GetComponentsInChildren<SkinnedMeshRenderer>();
            ropes = Array.ConvertAll(cloth, renderer =>
            {
                renderer.transform.SetParent(pendulum, true);
                return new RopeMesh(renderer);
            });

            audio = net.gameObject.AddComponent<AudioSource>();
            audio.playOnAwake = false;
            audio.spatialBlend = .83f;
            audio.minDistance = 1.6f;
            audio.maxDistance = 13f;
            springSound = LaundryAudio.Grain("Hojas y cuerda del conejo", .45f, 694, 1830, .39f, 89);
            trap = net.gameObject.AddComponent<TrapCapture>();
            trap.Configure(forest, player, net, finish, leafMesh, leaves, _ => audio.PlayOneShot(springSound), staged: true);

            var holder = new GameObject("Conejo del bosque");
            rabbit = holder.transform;
            rabbit.SetParent(scene, false);
            var animal = Object.Instantiate(rabbitAsset, rabbit, false);
            animal.transform.localScale = Vector3.one * 1.25f;
            animation = new RabbitAnimation(animal);
            var shader = Resources.Load<Shader>("Conejo/PelajeDeBosque");
            pelage = new Material(shader);
            eyes = new Material(shader);
            eyes.SetFloat("_Smoothness", .53f);
            coat = animal.GetComponentsInChildren<Renderer>();
            foreach (Renderer part in coat)
            {
                part.sharedMaterial = part.name.StartsWith("Ojo", StringComparison.Ordinal) ? eyes : pelage;
                if (part is SkinnedMeshRenderer skinned)
                {
                    skinned.updateWhenOffscreen = true;
                    skinned.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
                }
            }
            var visible = new GameObject("Reflejo tenue del conejo");
            visible.transform.SetParent(rabbit, false);
            visible.transform.localPosition = new Vector3(-.09f, .65f, -.55f);
            passingLight = visible.AddComponent<Light>();
            passingLight.color = new Color(.67f, .78f, .93f);
            passingLight.range = 1.33f;
            passingLight.shadows = LightShadows.None;
            passingLight.intensity = 0f;
            holder.SetActive(false);

            cordMaterial = new Material(fiberShader);
            cordMaterial.SetFloat("_Exposure", .64f);
            stakeFoot = WithGround(Bed + new Vector3(-.95f, 0f, -1.24f));
            stake = Object.Instantiate(stakeAsset, stakeFoot, Quaternion.identity, scene).transform;
            stance = WithGround(stakeFoot - PullHeading * stakeMotion.Stance);
            stake.name = "Estaca inferior del rescate";
            stake.Find("Estaca clavada").GetComponent<Renderer>().sharedMaterial = scenery;
            cordTie = stake.Find("Ojo del amarre");
            tieWrap = stake.Find("Lazada en la estaca").GetComponent<Renderer>();
            tieWrap.sharedMaterial = cordMaterial;
            tieWrap.enabled = false;

            cord = new GameObject("Cabo de la red para tirar desde el suelo").AddComponent<LineRenderer>();
            cord.transform.SetParent(scene, false);
            cord.sharedMaterial = cordMaterial;
            cord.useWorldSpace = true;
            cord.positionCount = 9;
            cord.startWidth = .032f;
            cord.endWidth = .029f;
            cord.startColor = cord.endColor = new Color(.56f, .52f, .43f);
            cord.textureMode = LineTextureMode.Tile;
            cord.generateLightingData = true;
            cord.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            cord.enabled = false;
        }

        internal string ActionLabel(Vector3 player) => CanRescue(player)
            ? Localize("Liberar al conejo", "Free the rabbit") : null;

        bool CanRescue(Vector3 player)
        {
            Vector3 distance = player - cordTie.position;
            return stage == Stage.Trapped && doll.Grounded && Mathf.Abs(distance.y) < 1.2f &&
                distance.x * distance.x + distance.z * distance.z <= 1.26f * 1.26f;
        }

        internal void Advance(Vector3 player, bool use, float delta)
        {
            if (stage == Stage.Waiting)
            {
                if (player.x < CueX) return;
                Enter(Stage.Running);
            }
            if (stage is Stage.Thanking or Stage.Attentive or Stage.Fleeing or Stage.Safe)
                StepWind(player, delta);
            if (stage is Stage.Approaching or Stage.Rescuing) rescueViewAge += delta;
            elapsed += delta;
            float lastAge = age;
            age += delta;
            switch (stage)
            {
                case Stage.Running:
                    if (elapsed < RunStart) return;
                    StepRun(EntryProgress * Mathf.InverseLerp(RunStart, CaptureStart, elapsed));
                    if (elapsed < CaptureStart) return;
                    runFacing = rabbit.rotation;
                    trap.CatchStaged(rabbit);
                    Enter(Stage.Lifting);
                    StepCapture();
                    break;
                case Stage.Lifting:
                    StepCapture();
                    if (age < motion.CaptureTime) return;
                    settledNet = motion.Capture(motion.CaptureTime);
                    struggleTime = age;
                    Enter(Stage.Trapped);
                    break;
                case Stage.Trapped:
                    StepTrapped(delta, Ease(0f, .45f, age), 0f);
                    if (use && CanRescue(player))
                    {
                        rescueViewAge = 0f;
                        Enter(Stage.Approaching);
                    }
                    break;
                case Stage.Approaching:
                    StepTrapped(delta, 1f, 0f);
                    if (doll.ApproachStake(stance, delta))
                    {
                        doll.BeginStakePull(PullHeading);
                        Enter(Stage.Rescuing);
                    }
                    else if (age > 2.15f) Enter(Stage.Trapped);
                    break;
                case Stage.Rescuing:
                    float tension = StepStake(lastAge);
                    if (age < stakeMotion.Pry)
                    {
                        StepTrapped(delta, 1f, tension);
                        return;
                    }
                    float releaseTime = ReleaseClock(age);
                    StepRescue(ReleaseClock(lastAge), releaseTime, tension);
                    if (releaseTime < motion.FallTime) return;
                    releasedNet = motion.Opening(motion.FallTime);
                    Vector3 face = player - landing;
                    face.y = 0f;
                    finalFacing = face.sqrMagnitude > .04f ? Quaternion.LookRotation(face) * Quaternion.Euler(0, -23.5f, 0) : InNetFacing;
                    Enter(Stage.Thanking);
                    break;
                case Stage.Thanking:
                    float blend = Ease(0f, .36f, age);
                    rabbit.SetPositionAndRotation(landing, Quaternion.Slerp(InNetFacing, finalFacing, Ease(.05f, .81f, age)));
                    animation.Blend(Move.Fall, motion.FallTime, Move.Thank, age * animation.Duration(Move.Thank) / ThankTime, blend);
                    passingLight.intensity = Mathf.Lerp(.34f, .22f, Ease(1.25f, ThankTime, age));
                    if (age >= ThankTime) Enter(Stage.Attentive);
                    break;
                case Stage.Attentive:
                    animation.Sample(Move.Attentive, age);
                    if (age >= animation.Duration(Move.Attentive)) Enter(Stage.Fleeing);
                    break;
                case Stage.Fleeing:
                    StepDeparture();
                    if (age >= animation.Duration(Move.Flee))
                    {
                        rabbit.gameObject.SetActive(false);
                        Enter(Stage.Safe);
                    }
                    break;
            }
        }

        void StepTrapped(float delta, float settle, float pull)
        {
            struggleTime += delta;
            var sway = RabbitRescueMotion.NetPose.Blend(settledNet, motion.Struggle(struggleTime), settle);
            sway.swing = Quaternion.AngleAxis(3.6f * pull, PullSide) * sway.swing;
            sway.tension += .19f * pull;
            ApplyNet(sway);
            rabbit.SetPositionAndRotation(CapturedPoint(sway.swing), sway.swing * InNetFacing);
            UpdateCord(sway, 1f, pull);
            animation.Sample(Move.Trapped, struggleTime);
        }

        float StepStake(float previous)
        {
            var pose = stakeMotion.At(age);
            if (previous < stakeMotion.Duration)
            {
                stake.SetPositionAndRotation(stakeFoot + PullFacing * pose.offset,
                    PullFacing * pose.rotation * Quaternion.Inverse(PullFacing));
                doll.SampleStakePull(age);
            }
            if (previous < 27f / 24f && age >= 27f / 24f ||
                previous < 46f / 24f && age >= 46f / 24f)
                audio.PlayOneShot(springSound, .27f + .16f * pose.tension);
            return pose.tension;
        }

        float ReleaseClock(float seconds) =>
            motion.LoosenTime * Mathf.InverseLerp(stakeMotion.Pry, stakeMotion.Open, seconds) +
            Mathf.Max(0f, seconds - stakeMotion.Open);

        void Enter(Stage next)
        {
            stage = next;
            age = 0f;
        }

        void StepRun(float progress)
        {
            float curve = progress * Mathf.PI;
            Vector3 path = Vector3.Lerp(Entrance, Bed, progress) + Vector3.forward * (Mathf.Sin(curve) * RunBend);
            Vector3 direction = Bed - Entrance + Vector3.forward * (Mathf.Cos(curve) * RunBend * Mathf.PI);
            rabbit.SetPositionAndRotation(WithGround(path), Quaternion.LookRotation(direction));
            if (!rabbit.gameObject.activeSelf) rabbit.gameObject.SetActive(true);
            float intoClearing = Ease(.035f, .42f, progress);
            SetCoat(Mathf.Lerp(.10f, 1f, intoClearing));
            passingLight.intensity = .31f * intoClearing;
            animation.Sample(Move.Run, (elapsed - RunStart) * 1.91f);
        }

        void SetCoat(float amount, float hidden = 0f)
        {
            coatProperties.SetFloat(Visibility,amount);
            coatProperties.SetFloat(Dissolve,hidden);
            foreach (Renderer part in coat) part.SetPropertyBlock(coatProperties);
        }

        void StepCapture()
        {
            var sample = motion.Capture(age);
            trap.SampleStaged(sample.close,sample.lift,age);
            ApplyNet(sample);
            UpdateCord(sample, sample.lift, 0f);
            if (age <= ContactRun)
            {
                StepRun(Mathf.Lerp(EntryProgress, 1f, age / ContactRun));
                runFacing = rabbit.rotation;
                return;
            }
            float stretch = Ease(.04f,.31f,sample.lift);
            float carry = Ease(ContactRun,ContactRun + .18f,age);
            Vector3 momentum = runFacing * Vector3.forward * (.14f * carry * (1f - stretch));
            Vector3 weight = finish + new Vector3(motion.nest.x * carry, .11f * sample.close +
                motion.nest.y * sample.lift, motion.nest.z * carry) * NetScale + momentum;
            Quaternion swing = Quaternion.Slerp(Quaternion.identity,sample.swing,stretch);
            rabbit.SetPositionAndRotation(pendulum.position + swing * (weight - pendulum.position),
                swing * Quaternion.Slerp(runFacing,InNetFacing,Ease(.25f,1.26f,age)));
            animation.Blend(Move.Run, (elapsed - RunStart) * 1.91f, Move.Trapped, age,
                Ease(ContactRun + 2f / 24f, .62f, age));
            passingLight.intensity = Mathf.Lerp(.31f,.24f,Ease(.18f,1.22f,age));
        }

        void StepRescue(float previous, float releaseTime, float pull)
        {
            float blend = Ease(0f, .52f, releaseTime);
            var moving = motion.Struggle(struggleTime + releaseTime);
            moving.swing = Quaternion.AngleAxis(3.6f * pull, PullSide) * moving.swing;
            moving.tension += .19f * pull;
            var shape = RabbitRescueMotion.NetPose.Blend(moving, motion.Opening(releaseTime), blend);
            shape.opening *= Ease(motion.LoosenTime, motion.LoosenTime + .16f, releaseTime);
            ApplyNet(shape);
            var flight = motion.Fall(releaseTime);
            Vector3 displacedEnd = finish + motion.Fall(motion.FallTime).point * NetScale;
            Vector3 point = finish + flight.point * NetScale + (landing - displacedEnd) * Ease(.91f, motion.ImpactTime, releaseTime);
            rabbit.SetPositionAndRotation(Vector3.Lerp(CapturedPoint(moving.swing), point, blend),
                Quaternion.Slerp(moving.swing, flight.turn, blend) * InNetFacing);
            animation.Blend(Move.Trapped, struggleTime + releaseTime, Move.Fall, releaseTime, blend);
            passingLight.intensity = Mathf.Lerp(.24f, .34f, Ease(.70f, 1.9f, releaseTime));
            if (releaseTime < motion.LoosenTime) UpdateCord(shape, 1f, pull);
            else if (previous < motion.LoosenTime)
            {
                cord.enabled = false;
                audio.PlayOneShot(springSound, .63f);
            }
            if (releaseTime >= motion.ImpactTime && previous < motion.ImpactTime) trap.BurstStagedLanding(landing);
        }

        void StepDeparture()
        {
            float progress = Mathf.InverseLerp(TurnTime,animation.Duration(Move.Flee),age);
            float t = progress * (1f - .21f * (1f - progress) * (1f - progress));
            Vector3 middle = landing + new Vector3(-3.35f,0f,.73f);
            Vector3 side = Vector3.Lerp(landing,middle,t);
            Vector3 back = Vector3.Lerp(middle,Cover,t);
            Vector3 direction = back - side;
            direction.y = 0f;
            Quaternion facing = Quaternion.LookRotation(direction);
            rabbit.SetPositionAndRotation(WithGround(Vector3.Lerp(side,back,t)),
                Quaternion.Slerp(finalFacing,facing,Ease(0f,TurnTime,age)));
            animation.Sample(Move.Flee,age);
            float light = 1f - Ease(.52f,.995f,progress);
            SetCoat(Mathf.Lerp(.25f,1f,light), Ease(.77f,.995f,progress));
            passingLight.intensity = .22f * (1f - Ease(.02f,.56f,progress));
        }

        void StepWind(Vector3 player, float delta)
        {
            windAge += delta;
            if (Mathf.Abs(player.x - finish.x) > 16f) return;
            RabbitRescueMotion.NetPose breeze = motion.Wind(windAge);
            breeze.opening = releasedNet.opening;
            ApplyNet(RabbitRescueMotion.NetPose.Blend(releasedNet, breeze, Ease(0f, 1.17f, windAge)));
            if (windAge < nextWindLeaf) return;

            float drift = Mathf.Sin(windAge * 1.18f);
            Vector3 origin = finish + new Vector3(.53f * drift, 2.1f + .31f * drift, -.27f);
            trap.DriftStaged(origin, new Vector3(.33f + .16f * drift, -.04f, .13f));
            nextWindLeaf = windAge + Mathf.Lerp(2.8f, 5.3f, .5f + .5f * drift);
        }

        Vector3 CapturedPoint(Quaternion swing) => pendulum.position + swing * ((motion.nest - netAnchor) * NetScale);

        void ApplyNet(RabbitRescueMotion.NetPose sample)
        {
            pendulum.rotation = sample.swing;
            foreach (var rope in ropes) rope.Apply(sample);
        }

        void UpdateCord(RabbitRescueMotion.NetPose sample, float lift, float pull)
        {
            Vector3 bagKnot = RestKnot + (ClosedKnot - RestKnot) * sample.close + (RaisedKnot - RestKnot) * lift +
                OpeningKnotDelta * sample.opening;
            Vector3 knot = pendulum.TransformPoint(bagKnot - netAnchor);
            Vector3 tie = cordTie.position;
            Vector3 sag = (Vector3.back * (.05f + .11f * lift) +
                Vector3.up * Mathf.Lerp(.11f, -.12f, Mathf.Clamp01(lift))) * (1f - .87f * pull);
            for (int i = 0; i < cord.positionCount; i++)
            {
                float t = (float)i / (cord.positionCount - 1);
                cord.SetPosition(i, Vector3.Lerp(knot, tie, t) + sag * Mathf.Sin(t * Mathf.PI));
            }
            tieWrap.enabled = cord.enabled = true;
        }

        internal void Frame(Vector3 player, ref Vector3 camera, ref Quaternion rotation)
        {
            float attention = Ease(.03f, .43f, elapsed) * (1f - Ease(RunEnd + 1.67f, RunEnd + 3.28f, elapsed)) *
                (1f - Ease(1.95f, 3.56f, player.x));
            bool watchingRescue = stage == Stage.Rescuing || stage == Stage.Thanking;
            if (watchingRescue)
            {
                float timing = stage == Stage.Thanking ? 1f - Ease(2.02f, ThankTime, age) : Ease(0f, .42f, age);
                attention = timing * (1f - Ease(2.40f, 4.15f, Mathf.Abs(player.x - finish.x)));
            }
            if (attention > 0f)
            {
                Vector3 forward = rotation * Vector3.forward;
                Vector3 focus = camera + forward * Mathf.Max(3f, Vector3.Dot(player - camera, forward));
                float lift = Ease(RunEnd, RunEnd + 1.31f, elapsed);
                Vector3 sceneFocus = watchingRescue ? rabbit.position + new Vector3(-.43f, .38f, -.16f) :
                    finish + new Vector3(Mathf.Lerp(-2.14f, -.91f, lift), Mathf.Lerp(.60f, 1.47f, lift), -.21f);
                camera += new Vector3(.55f, .43f, -.62f) * attention;
                rotation = Quaternion.LookRotation(Vector3.Lerp(focus, sceneFocus, .67f * attention) - camera);
            }
            if (stage is Stage.Approaching or Stage.Rescuing)
            {
                float entry = Ease(0f, .69f, rescueViewAge);
                float exit = stage == Stage.Rescuing ? 1f - Ease(stakeMotion.Open + .24f, stakeMotion.Open + 1.16f, age) : 1f;
                if (stage == Stage.Approaching) exit *= 1f - Ease(1.7f, 2.15f, age);
                Vector3 behind = stakeFoot - PullHeading * 4.7f + PullSide * 2.38f + Vector3.up * 1.75f;
                Vector3 target = Vector3.Lerp(stakeFoot + Vector3.up * .89f, rabbit.position, .46f);
                camera = Vector3.Lerp(camera, behind, entry * exit);
                rotation = Quaternion.Slerp(rotation, Quaternion.LookRotation(target - behind), entry * exit);
            }
        }

        internal void SetPaused(bool paused) => trap.SetPaused(paused);

        static Vector3 WithGround(Vector3 point)
        {
            if (Physics.Raycast(point + Vector3.up * 2.8f, Vector3.down, out RaycastHit hit,
                5f, 1, QueryTriggerInteraction.Ignore))
                point.y = hit.point.y;
            return point;
        }

        static float Ease(float start, float end, float value) =>
            Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(start, end, value));

        public void Dispose()
        {
            animation.Dispose();
            Object.Destroy(scenery);
            Object.Destroy(pelage);
            Object.Destroy(eyes);
            Object.Destroy(cordMaterial);
            if (upperFiber) Object.Destroy(upperFiber);
            Object.Destroy(springSound);
        }
    }
}
