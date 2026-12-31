using System;
using UnityEngine;
using UnityEngine.Rendering;
using static GameTwo.GameLanguage;

namespace GameTwo
{
    internal sealed class ForestTrailNets : MonoBehaviour
    {
        const string Folder = "Claro/";
        const float StoneRadius = .36f, DropEdge = 11.58f;
        const float GrabReach = .33f, GrabSide = .08f, BottleGrip = .112f, BottleNeckRadius = .025f;
        const float GripTime = 18f / 24f, ReleaseTime = 19f / 24f;
        const float BottleRestHeight = .063f;
        const float StoneLane = .38f;
        static readonly Vector3 StoneSpawn = new(5.10f, 0f, 1.28f);
        static readonly Vector3 BottleSpawn = new(24.72f, 0f, -.73f);
        static readonly int NetPlayerCover = Shader.PropertyToID("_NetPlayerCover");
        static readonly int NetObjectiveCover = Shader.PropertyToID("_NetObjectiveCover");

        enum StoneMove { Ready, Braced, Rolling, Caught }
        enum BranchMove { Ready, Approaching, Picking, Carrying, Throwing, Loose, Caught }

        LaundryDoll player;
        RollingStoneNet rollingNet;
        ThrownBranchNet branchNet;
        Rigidbody stone, branch;
        Collider stoneShape, branchShape;
        MeshCollider stoneSurface;
        Vector3[] stoneVertices;
        PhysicsMaterial stoneContact;
        Material ground, rock, bark, grass, fiber, detail, upperLine, dryLeaves, bottleGlass, bottleDetails;
        StoneMove stoneMove;
        BranchMove branchMove;
        Vector3 aim;
        Vector3 restBranch;
        Vector3 pickupContact;
        Vector3 pickupGripPosition, throwGripPosition;
        Quaternion pickupGripRotation, throwGripRotation;
        float pickupSupport;
        float stoneAge, branchAge;
        bool movingBranch;
        (Rigidbody body, Vector3 velocity, Vector3 spin) pausedBody;
        readonly RaycastHit[] sightHits = new RaycastHit[16];
        int sceneryLayer;
        Vector4 playerCover, objectiveCover;

        internal bool BlocksMovement => stoneMove == StoneMove.Braced || rollingNet.HoldingPlayer ||
            branchNet.HoldingPlayer || branchMove is BranchMove.Approaching or BranchMove.Picking or BranchMove.Throwing;
        internal float Fade => Mathf.Max(rollingNet.Fade, branchNet.Fade);
        internal string Hint => stoneMove == StoneMove.Braced
            ? Localize("Empuja la piedra hacia la bajada", "Push the stone downhill") : null;

        internal static ForestTrailNets Create(ForestOpening forest, LaundryDoll player, Mesh leaf, Material leafMaterial)
        {
            var layout = Resources.Load<GameObject>(Folder + "RedesDelSendero");
            var boulder = Resources.Load<GameObject>(Folder + "PiedraRedSendero");
            var bottle = Resources.Load<GameObject>(Folder + "BotellaRedSendero");
            if (!layout || !boulder || !bottle || !player.HasStickActions) return null;

            var section = new GameObject("Senda · Las dos redes");
            section.transform.SetParent(forest.transform, false);
            var puzzles = section.AddComponent<ForestTrailNets>();
            puzzles.Configure(forest, player, layout, boulder, bottle, leaf, leafMaterial);
            return puzzles;
        }

        void Configure(ForestOpening forest, LaundryDoll doll, GameObject layout, GameObject boulder, GameObject bottle,
            Mesh leaf, Material leafMaterial)
        {
            player = doll;
            sceneryLayer = LayerMask.GetMask("Entorno sólido");
            ground = ForestMaterial("FOREST_GROUND");
            ground.SetFloat("_Ground", 1f);
            rock = ForestMaterial("FOREST_ROCK");
            rock.SetFloat("_Cull", (float)CullMode.Off);
            bark = ForestMaterial("FOREST_BARK");
            bark.SetFloat("_Bark", .78f);
            grass = ForestMaterial(null);
            grass.SetFloat("_Cull", (float)CullMode.Off);
            grass.SetFloat("_Wind", .48f);
            dryLeaves = ForestMaterial(null);
            dryLeaves.SetFloat("_Cull", (float)CullMode.Off);
            dryLeaves.SetFloat("_LeafLight", .09f);
            fiber = new Material(Resources.Load<Shader>(Folder + "FibraDeTrampa"));
            fiber.SetFloat("_Exposure", .77f);
            detail = new Material(fiber);
            detail.SetFloat("_BumpStrength", .27f);
            upperLine = new Material(fiber);
            upperLine.SetFloat("_Exposure", .23f);
            upperLine.SetFloat("_Coverage", .21f);
            var scene = Instantiate(layout, transform);
            scene.name = "Después del conejo · Rodada y mallas bajo hojas";
            var covers = new Renderer[2];
            foreach (var part in scene.GetComponentsInChildren<MeshRenderer>())
            {
                if (part.name.StartsWith("Paredes")) part.sharedMaterial = rock;
                else if (part.name.StartsWith("Raíces")) part.sharedMaterial = bark;
                else if (part.name.StartsWith("Briznas"))
                {
                    part.sharedMaterial = grass;
                    part.shadowCastingMode = ShadowCastingMode.Off;
                }
                else if (part.name.StartsWith("Camuflaje") || part.name.StartsWith("Hojarasca"))
                {
                    part.sharedMaterial = dryLeaves;
                    part.shadowCastingMode = ShadowCastingMode.Off;
                    if (part.name.StartsWith("Camuflaje"))
                        covers[part.name.EndsWith("1", StringComparison.Ordinal) ? 0 : 1] = part;
                }
                else
                {
                    part.sharedMaterial = ground;
                    if (part.name.StartsWith("Suelo"))
                        part.gameObject.AddComponent<MeshCollider>().sharedMesh = part.GetComponent<MeshFilter>().sharedMesh;
                }
            }

            var firstBag = new System.Collections.Generic.List<SkinnedMeshRenderer>();
            var secondBag = new System.Collections.Generic.List<SkinnedMeshRenderer>();
            foreach (var part in scene.GetComponentsInChildren<SkinnedMeshRenderer>())
            {
                part.sharedMaterial = part.name.EndsWith("Nudos", StringComparison.Ordinal) ? detail :
                    part.name.EndsWith("Cabo superior", StringComparison.Ordinal) ? upperLine : fiber;
                part.skinnedMotionVectors = false;
                if (part.name.StartsWith("Red 1")) firstBag.Add(part);
                if (part.name.StartsWith("Red 2")) secondBag.Add(part);
            }

            rollingNet = CreateNet<RollingStoneNet>("Trampa 1 · Piedra por la bajada");
            branchNet = CreateNet<ThrownBranchNet>("Trampa 2 · Red de pisada");
            Vector3 first = firstBag[0].transform.position;
            Vector3 second = secondBag[0].transform.position;
            Physics.SyncTransforms();
            rollingNet.Configure(forest, doll, first, RestAt(first.x - 2.88f, -.33f), new Vector2(.61f, 2.44f),
                firstBag, covers[0], leaf, leafMaterial);
            branchNet.Configure(forest, doll, second, RestAt(second.x - 1.65f, -.15f), new Vector2(.62f, 2.44f),
                secondBag, covers[1], leaf, leafMaterial);
            AddSideBanks(first);
            AddSideBanks(second);

            var solid = Instantiate(boulder, transform);
            solid.name = "Piedra empujable · Primera red";
            solid.layer = 2;
            foreach (var part in solid.GetComponentsInChildren<MeshRenderer>()) part.sharedMaterial = rock;
            stoneContact = new PhysicsMaterial("Piedra mojada")
            {
                dynamicFriction = .37f, staticFriction = .44f, bounciness = .05f
            };
            var sphere = solid.AddComponent<SphereCollider>();
            sphere.radius = StoneRadius;
            sphere.sharedMaterial = stoneContact;
            stoneShape = sphere;
            stone = solid.AddComponent<Rigidbody>();
            stone.isKinematic = true;
            stone.mass = 13.8f;
            stone.constraints = RigidbodyConstraints.FreezePositionZ | RigidbodyConstraints.FreezeRotationX |
                RigidbodyConstraints.FreezeRotationY;
            var source = solid.GetComponentInChildren<MeshFilter>();
            source.gameObject.layer = 2;
            stoneSurface = source.gameObject.AddComponent<MeshCollider>();
            stoneSurface.sharedMesh = source.sharedMesh;
            Physics.IgnoreCollision(stoneSurface, player.Controller);
            Matrix4x4 toBody = stone.transform.worldToLocalMatrix * source.transform.localToWorldMatrix;
            stoneVertices = source.sharedMesh.vertices;
            for (int i = 0; i < stoneVertices.Length; i++) stoneVertices[i] = toBody.MultiplyPoint3x4(stoneVertices[i]);
            ResetStone();
            rollingNet.Stone = stone;

            var prop = Instantiate(bottle, transform);
            prop.name = "Botella de whisky · Segunda red";
            prop.layer = 2;
            bottleGlass = ForestMaterial("FOREST_BOTTLE_GLASS");
            bottleGlass.SetFloat("_LeafLight", .18f);
            bottleDetails = ForestMaterial(null);
            bottleDetails.SetFloat("_Cull", (float)CullMode.Off);
            bottleDetails.SetFloat("_LeafLight", .18f);
            foreach (var part in prop.GetComponentsInChildren<MeshRenderer>())
                part.sharedMaterial = part.name.EndsWith("Vidrio sucio", StringComparison.Ordinal)
                    ? bottleGlass : bottleDetails;
            var bottleBox = prop.AddComponent<BoxCollider>();
            bottleBox.center = Vector3.right * .017f;
            bottleBox.size = new Vector3(.407f, .119f, .108f);
            branchShape = bottleBox;
            branch = prop.AddComponent<Rigidbody>();
            branch.mass = .46f;
            branch.interpolation = RigidbodyInterpolation.Interpolate;
            restBranch = RestAt(BottleSpawn.x, BottleSpawn.z, BottleRestHeight);
            ResetBranch(restBranch);
            branchNet.Branch = branch;
            AddLocalLight("Luz filtrada · Red de la piedra", first + new Vector3(-.77f, 2.09f, -1.65f), .30f);
            AddLocalLight("Luz filtrada · Red de pisada", second + new Vector3(-1.28f, 1.45f, -1.19f), .26f);
            AddLocalLight("Luz filtrada · Botella en la hojarasca", restBranch + new Vector3(.09f, .61f, -.53f), .29f);
            ForestRootTrap.PlaceExitMarker(transform, new Vector3(second.x + .92f, 0f, 1.85f), bark);
        }

        T CreateNet<T>(string name) where T : TrailNet
        {
            var root = new GameObject(name);
            root.transform.SetParent(transform, false);
            return root.AddComponent<T>();
        }

        static Material ForestMaterial(string keyword)
        {
            var material = new Material(Shader.Find("Game 2/Bosque"));
            if (keyword != null) material.EnableKeyword(keyword);
            return material;
        }

        void AddSideBanks(Vector3 at)
        {
            for (int side = -1; side <= 1; side += 2)
            {
                var edge = new GameObject("Colisión · Raíces y muro lateral");
                edge.transform.SetParent(transform, false);
                var box = edge.AddComponent<BoxCollider>();
                float height = side > 0 ? 3.25f : .63f;
                box.size = new Vector3(1.68f, height, 1.76f);
                box.center = at + new Vector3(.02f, height * .5f - .09f, side * 3.11f);
            }
        }

        internal void Frame(Vector3 player, float floor, float trackedX, ref Vector3 position, ref Quaternion rotation)
        {
            float beforeSecond = player.x - branchNet.Origin.x;
            float weight = Ease(-3.15f, -1.75f, beforeSecond) * (1f - Ease(.85f, 2.10f, beforeSecond));
            if (weight <= 0f) return;
            float targetX = Mathf.Lerp(trackedX + 1.43f, player.x + .45f, .36f);
            var at = new Vector3(targetX - .14f, floor + 2.96f, -7.12f);
            var look = new Vector3(targetX + .91f, floor + 1.17f, .21f);
            position = Vector3.Lerp(position, at, weight);
            rotation = Quaternion.Slerp(rotation, Quaternion.LookRotation(look - at), weight);
        }

        static float Ease(float a, float b, float x) => Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(a, b, x));

        internal void ClearFirstNetSightline(Vector3 camera, Vector3 position, float delta)
        {
            bool withinPuzzle = position.x >= StoneSpawn.x - 1.35f &&
                position.x <= rollingNet.Origin.x + 1.65f;
            Vector3 target = position.x >= rollingNet.Origin.x - 4.10f
                ? rollingNet.Origin + Vector3.up * .76f
                : stone.position + Vector3.up * .12f;
            FadeObstruction(ref playerCover, position + Vector3.up * .68f);
            FadeObstruction(ref objectiveCover, target);
            Shader.SetGlobalVector(NetPlayerCover, playerCover);
            Shader.SetGlobalVector(NetObjectiveCover, objectiveCover);

            void FadeObstruction(ref Vector4 cover, Vector3 focus)
            {
                bool found = false;
                if (withinPuzzle && Mathf.Abs(position.x - focus.x) < 4.7f)
                {
                    Vector3 sight = focus - camera;
                    float nearest = sight.magnitude;
                    int count = Physics.RaycastNonAlloc(camera, sight.normalized, sightHits, nearest,
                        sceneryLayer, QueryTriggerInteraction.Ignore);
                    for (int i = 0; i < count; i++)
                    {
                        var hit = sightHits[i];
                        if (hit.distance >= nearest || hit.point.z > Mathf.Min(position.z, focus.z) - .6f)
                            continue;
                        var renderer = hit.collider.GetComponentInParent<MeshRenderer>();
                        if (!renderer || !renderer.sharedMaterial ||
                            !renderer.sharedMaterial.IsKeywordEnabled("FOREST_BARK"))
                            continue;

                        nearest = hit.distance;
                        found = true;
                        Vector3 center = hit.point + sight.normalized * .32f;
                        cover.x = center.x;
                        cover.y = center.z;
                    }
                }
                cover.w = Mathf.MoveTowards(cover.w, found ? 1f : 0f, 6f * delta);
            }
        }

        void AddLocalLight(string name, Vector3 at, float intensity)
        {
            var light = new GameObject(name).AddComponent<Light>();
            light.transform.SetParent(transform, false);
            light.transform.position = at;
            light.color = new Color(.71f, .81f, .95f);
            light.intensity = intensity;
            light.range = 4.05f;
            light.shadows = LightShadows.None;
        }

        static Vector3 RestAt(float x, float z, float lift = .065f)
        {
            var point = new Vector3(x, 3f, z);
            return Physics.Raycast(point, Vector3.down, out var ground, 5f, 1, QueryTriggerInteraction.Ignore)
                ? ground.point + Vector3.up * lift : new Vector3(x, lift, z);
        }

        bool CanPush(Vector2 input)
        {
            Vector3 diff = player.Position - stone.position;
            return rollingNet.Discovered && diff.x is > -.76f and < -.24f && Mathf.Abs(diff.y) < .73f &&
                player.Presses(stoneShape, input, Vector3.right);
        }

        bool CanTake()
        {
            Vector3 delta = branch.position - player.Position;
            return (branchMove == BranchMove.Ready || branchMove == BranchMove.Loose && branchAge > .85f) &&
                player.Grounded && Mathf.Abs(delta.y) < .39f && delta.sqrMagnitude < 1.20f;
        }

        internal string ActionLabel()
        {
            if (stoneMove == StoneMove.Braced) return null;
            if (CanTake()) return Localize("Recoger botella", "Pick up the bottle");
            if (branchMove == BranchMove.Carrying) return Localize("Lanzar botella", "Throw bottle");
            return null;
        }

        internal bool Advance(Vector2 input, bool jump, bool use, float delta)
        {
            rollingNet.Discover(player.Position);
            if (rollingNet.Advance(delta) || branchNet.Advance(delta))
            {
                if (!rollingNet.Cleared) ResetStone();
                if (!branchNet.Cleared) ResetBranch(restBranch);
                return true;
            }
            if (rollingNet.HoldingPlayer || branchNet.HoldingPlayer) return false;

            switch (stoneMove)
            {
                case StoneMove.Ready:
                    if (!jump && !BlocksMovement && CanPush(input))
                    {
                        stoneMove = StoneMove.Braced;
                        PushStone(input, delta);
                    }
                    break;
                case StoneMove.Braced:
                    if (jump || input.x <= .12f) StopPush();
                    else PushStone(input, delta);
                    break;
                case StoneMove.Rolling:
                    if (rollingNet.Cleared) stoneMove = StoneMove.Caught;
                    else if ((stoneAge += delta) > 4.75f || stone.position.y < -1.3f) ResetStone();
                    break;
            }
            if (stoneMove == StoneMove.Braced) return false;

            switch (branchMove)
            {
                case BranchMove.Ready:
                    if (use && CanTake()) StartPickup();
                    break;
                case BranchMove.Approaching:
                    if (player.ApproachStake(BottleNeck() + new Vector3(-GrabReach, 0f, GrabSide), delta))
                    {
                        float floor = RestAt(player.Position.x, player.Position.z, .006f).y;
                        float bottleFloor = branch.position.y - BottleRestHeight;
                        pickupSupport = Mathf.Clamp(Mathf.Lerp(floor, bottleFloor, .5f) - player.Position.y,
                            -.14f, .10f);
                        player.BeginStickAction(Vector3.right);
                        EnterBranch(BranchMove.Picking);
                    }
                    else if ((branchAge += delta) > 2.35f) EnterBranch(BranchMove.Ready);
                    break;
                case BranchMove.Picking:
                {
                    branchAge += delta;
                    bool contact = !movingBranch && branchAge >= GripTime;
                    float sampleTime = contact ? GripTime : branchAge;
                    player.SampleStickAction(false, sampleTime, delta, pickupSupport);
                    if (!movingBranch)
                    {
                        pickupContact = BottleNeck() + Vector3.up * BottleNeckRadius;
                        player.AlignStickPickup(pickupContact, Ease(12f / 24f, GripTime, sampleTime));
                        if (contact) AttachBranch();
                    }
                    else
                    {
                        float keepContact = 1f - Ease(GripTime + .085f, GripTime + .27f, branchAge);
                        player.AlignStickPickup(pickupContact, keepContact);
                    }
                    if (branchAge >= player.StickPickupDuration)
                    {
                        player.HoldStick();
                        EnterBranch(BranchMove.Carrying);
                    }
                    break;
                }
                case BranchMove.Carrying:
                    var grip = player.StickGrip;
                    if (grip != null)
                        BlendBottleGrip(pickupGripPosition, pickupGripRotation, grip.Position, grip.Rotation, player.StickHoldBlend);
                    if (use && player.Grounded)
                    {
                        aim = player.Facing;
                        Vector3 toward = branchNet.Origin - player.Position;
                        toward.y = 0f;
                        if (!branchNet.Cleared && toward.x > .59f && toward.magnitude < 4.85f &&
                            Vector3.Dot(aim, toward.normalized) > .43f) aim = toward.normalized;
                        throwGripPosition = branch.transform.localPosition;
                        throwGripRotation = branch.transform.localRotation;
                        player.BeginStickAction(aim);
                        EnterBranch(BranchMove.Throwing);
                    }
                    break;
                case BranchMove.Throwing:
                {
                    branchAge += delta;
                    bool release = movingBranch && branchAge >= ReleaseTime;
                    player.SampleStickAction(true, release ? ReleaseTime : branchAge, delta);
                    if (movingBranch && player.StickGrip != null)
                        BlendBottleGrip(throwGripPosition, throwGripRotation, pickupGripPosition, pickupGripRotation,
                            NiloVisual.StickTransition(branchAge));
                    if (release) ThrowBranch();
                    if (branchAge >= player.StickThrowDuration)
                        EnterBranch(branchNet.Cleared ? BranchMove.Caught : BranchMove.Loose);
                    break;
                }
                case BranchMove.Loose:
                    branchAge += delta;
                    if (branchNet.Cleared) EnterBranch(BranchMove.Caught);
                    else if (use && CanTake()) StartPickup();
                    else if (branch.position.y < -1.55f || (branch.position - restBranch).sqrMagnitude > 91f ||
                             branchAge > 3.4f && (branch.position.x >= branchNet.Origin.x - .63f || Mathf.Abs(branch.position.z) > 2.76f))
                        ResetBranch(restBranch);
                    break;
            }
            return false;
        }

        void PushStone(Vector2 input, float delta)
        {
            Vector3 contact = stone.position;
            Vector3 stance = contact - Vector3.right * .62f;
            Vector3 offset = player.Position - stance;
            offset.y = 0f;
            float shift = offset.sqrMagnitude < .038f
                ? Mathf.Min(DropEdge - contact.x, Mathf.Clamp01(input.x) * .98f * delta) : 0f;
            shift = Mathf.Max(0f, shift);
            float x = contact.x + shift;
            Vector3 travel = new Vector3(shift, 0f, StoneDepth(x) - contact.z);
            if (shift > 0f)
            {
                Quaternion spin = Quaternion.AngleAxis(-shift / StoneRadius * Mathf.Rad2Deg, Vector3.forward) * stone.rotation;
                PlaceStone(x, spin);
            }
            player.PushRoundedStone(stance + travel, stone.position, stoneSurface, 1.56f, delta);
            if (x < DropEdge - .008f) return;

            player.EndBracedPush();
            stoneMove = StoneMove.Rolling;
            stoneAge = 0f;
            rollingNet.Released = true;
            stoneSurface.enabled = false;
            stone.isKinematic = false;
            stone.interpolation = RigidbodyInterpolation.Interpolate;
            stone.collisionDetectionMode = CollisionDetectionMode.ContinuousDynamic;
            stone.linearVelocity = Vector3.right * 1.47f;
            stone.angularVelocity = Vector3.back * (1.47f / StoneRadius);
        }

        void StopPush()
        {
            if (stoneMove != StoneMove.Braced) return;
            stoneMove = StoneMove.Ready;
            player.EndBracedPush();
        }

        void ResetStone()
        {
            StopPush();
            rollingNet.Released = false;
            stone.collisionDetectionMode = CollisionDetectionMode.Discrete;
            stone.isKinematic = true;
            stone.interpolation = RigidbodyInterpolation.None;
            stoneSurface.enabled = true;
            PlaceStone(StoneSpawn.x, Quaternion.identity);
            stoneMove = StoneMove.Ready;
        }

        static float StoneDepth(float x) => Mathf.Lerp(StoneSpawn.z, StoneLane, Ease(5.60f, 8.55f, x));

        void PlaceStone(float x, Quaternion rotation)
        {
            Vector3 up = Quaternion.Inverse(rotation) * Vector3.up;
            float baseY = 0f;
            foreach (Vector3 vertex in stoneVertices) baseY = Mathf.Min(baseY, Vector3.Dot(up, vertex));
            stone.transform.SetPositionAndRotation(RestAt(x, StoneDepth(x), .006f - baseY), rotation);
            Physics.SyncTransforms();
        }

        void EnterBranch(BranchMove next)
        {
            branchMove = next;
            branchAge = 0f;
        }

        void StartPickup()
        {
            Vector3 center = RestAt(branch.position.x, branch.position.z, BottleRestHeight);
            ResetBranch(center);
            EnterBranch(BranchMove.Approaching);
        }

        Vector3 BottleNeck() => branch.transform.TransformPoint(Vector3.right * BottleGrip);

        void AttachBranch()
        {
            branchShape.enabled = false;
            branch.interpolation = RigidbodyInterpolation.None;
            branch.transform.SetParent(player.StickHand, true);
            pickupGripPosition = branch.transform.localPosition;
            pickupGripRotation = branch.transform.localRotation;
            movingBranch = true;
        }

        void BlendBottleGrip(Vector3 from, Quaternion fromRotation, Vector3 to, Quaternion toRotation, float weight)
        {
            branch.transform.SetLocalPositionAndRotation(Vector3.Lerp(from, to, weight),
                Quaternion.Slerp(fromRotation, toRotation, weight));
        }

        void ThrowBranch()
        {
            Vector3 release = branch.transform.position;
            Quaternion rotation = branch.transform.rotation;
            branch.transform.SetParent(transform, true);
            branch.position = release;
            branch.rotation = rotation;
            branchShape.enabled = true;
            branch.interpolation = RigidbodyInterpolation.Interpolate;
            branch.isKinematic = false;
            branch.collisionDetectionMode = CollisionDetectionMode.ContinuousDynamic;
            movingBranch = false;
            branchNet.InFlight = true;

            Vector3 target = branchNet.Origin + new Vector3(.04f, .46f, 0f);
            Vector3 flat = Vector3.ProjectOnPlane(target - release, Vector3.up);
            float dist = flat.magnitude;
            if (dist < 4.85f && flat.x > .23f && Vector3.Dot(aim, flat.normalized) > .88f)
            {
                float time = Mathf.Clamp(dist / 6.9f, .24f, .72f);
                branch.linearVelocity = (target - release) / time - Physics.gravity * (.5f * time);
            }
            else branch.linearVelocity = aim * 6.9f + Vector3.up * 2.05f;
            branch.angularVelocity = new Vector3(.89f, 7.4f, -2.2f);
        }

        void ResetBranch(Vector3 at)
        {
            branchNet.InFlight = false;
            if (movingBranch) branch.transform.SetParent(transform, true);
            movingBranch = false;
            branch.collisionDetectionMode = CollisionDetectionMode.Discrete;
            branch.isKinematic = true;
            branchShape.enabled = true;
            Physics.IgnoreCollision(player.Controller, branchShape);
            branch.position = at;
            branch.rotation = Quaternion.Euler(0f, -24f, 0f);
            player.ReleaseStickPose();
            EnterBranch(BranchMove.Ready);
        }

        internal void Recover()
        {
            StopPush();
            if (stoneMove == StoneMove.Rolling && !rollingNet.Cleared) ResetStone();
            if (!branchNet.Cleared) ResetBranch(restBranch);
        }

        internal void SetPaused(bool paused)
        {
            rollingNet.SetPaused(paused);
            branchNet.SetPaused(paused);
            if (paused)
            {
                Rigidbody moving = stoneMove == StoneMove.Rolling ? stone :
                    branchNet.InFlight ? branch : null;
                if (!moving || moving.isKinematic) return;
                pausedBody = (moving, moving.linearVelocity, moving.angularVelocity);
                moving.collisionDetectionMode = CollisionDetectionMode.Discrete;
                moving.isKinematic = true;
            }
            else if (pausedBody.body)
            {
                var (body, velocity, spin) = pausedBody;
                body.isKinematic = false;
                body.collisionDetectionMode = CollisionDetectionMode.ContinuousDynamic;
                body.linearVelocity = velocity;
                body.angularVelocity = spin;
                pausedBody = default;
            }
        }

        void OnDestroy()
        {
            Shader.SetGlobalVector(NetPlayerCover, Vector4.zero);
            Shader.SetGlobalVector(NetObjectiveCover, Vector4.zero);
            Destroy(ground);
            Destroy(rock);
            Destroy(bark);
            Destroy(grass);
            Destroy(fiber);
            Destroy(detail);
            Destroy(upperLine);
            Destroy(dryLeaves);
            Destroy(bottleGlass);
            Destroy(bottleDetails);
            Destroy(stoneContact);
        }
    }
}
