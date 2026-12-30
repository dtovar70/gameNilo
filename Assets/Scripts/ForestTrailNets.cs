using System;
using UnityEngine;
using UnityEngine.Rendering;
using static GameTwo.GameLanguage;

namespace GameTwo
{
    internal sealed class ForestTrailNets : MonoBehaviour
    {
        const string Folder = "Claro/";
        const float StoneRadius = .36f, DropEdge = 11.58f, GrabReach = .31f;
        const float GripTime = 18f / 24f, ReleaseTime = 17f / 24f;
        const float StoneLane = .38f;
        static readonly Vector3 StoneSpawn = new(8.95f, 0f, StoneLane);
        static readonly Vector3 BranchSpawn = new(26.99f, 0f, -.68f);

        enum StoneMove { Ready, Braced, Rolling, Caught }
        enum BranchMove { Ready, Approaching, Picking, Carrying, Throwing, Loose, Caught }

        LaundryDoll player;
        RollingStoneNet rollingNet;
        ThrownBranchNet branchNet;
        Rigidbody stone, branch;
        Collider branchShape;
        MeshCollider stoneSurface;
        Vector3[] stoneVertices;
        PhysicsMaterial stoneContact;
        Material ground, rock, bark, grass, fiber, detail, upperLine, dryLeaves;
        StoneMove stoneMove;
        BranchMove branchMove;
        Vector3 aim;
        Vector3 restBranch;
        Quaternion branchRestRotation;
        float stoneAge, branchAge;
        bool movingBranch;
        (Rigidbody body, Vector3 velocity, Vector3 spin) pausedBody;

        internal bool BlocksMovement => stoneMove == StoneMove.Braced || rollingNet.HoldingPlayer ||
            branchNet.HoldingPlayer || branchMove is BranchMove.Approaching or BranchMove.Picking or BranchMove.Throwing;
        internal float Fade => Mathf.Max(rollingNet.Fade, branchNet.Fade);
        internal string Hint => stoneMove == StoneMove.Braced
            ? Localize("Empuja la piedra hacia la bajada", "Push the stone downhill") : null;

        internal static ForestTrailNets Create(ForestOpening forest, LaundryDoll player, Mesh leaf, Material leafMaterial)
        {
            var layout = Resources.Load<GameObject>(Folder + "RedesDelSendero");
            var boulder = Resources.Load<GameObject>(Folder + "PiedraRedSendero");
            var branch = Resources.Load<GameObject>(Folder + "PaloRedSendero");
            if (!layout || !boulder || !branch || !player.HasStickActions) return null;

            var section = new GameObject("Senda · Las dos redes");
            section.transform.SetParent(forest.transform, false);
            var puzzles = section.AddComponent<ForestTrailNets>();
            puzzles.Configure(forest, player, layout, boulder, branch, leaf, leafMaterial);
            return puzzles;
        }

        void Configure(ForestOpening forest, LaundryDoll doll, GameObject layout, GameObject boulder, GameObject wood,
            Mesh leaf, Material leafMaterial)
        {
            player = doll;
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

            var prop = Instantiate(wood, transform);
            prop.name = "Palo lanzable · Segunda red";
            prop.layer = 2;
            foreach (var part in prop.GetComponentsInChildren<MeshRenderer>()) part.sharedMaterial = bark;
            var stickBox = prop.AddComponent<BoxCollider>();
            stickBox.size = new Vector3(.98f, .126f, .127f);
            branchShape = stickBox;
            branch = prop.AddComponent<Rigidbody>();
            branch.mass = .6f;
            branch.interpolation = RigidbodyInterpolation.Interpolate;
            branchRestRotation = Quaternion.LookRotation(Vector3.right);
            restBranch = RestAt(BranchSpawn.x, BranchSpawn.z, .065f);
            ResetBranch(restBranch);
            branchNet.Branch = branch;
            AddLocalLight("Luz filtrada · Red de la piedra", first + new Vector3(-.77f, 2.09f, -1.65f), .30f);
            AddLocalLight("Luz filtrada · Red de pisada", second + new Vector3(-1.28f, 1.45f, -1.19f), .26f);
            AddLocalLight("Luz filtrada · Palo en la hojarasca", restBranch + new Vector3(.09f, .61f, -.53f), .38f);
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
            float first = Ease(7.08f, 8.32f, player.x) * (1f - Ease(14.20f, 16.15f, player.x));
            float beforeSecond = player.x - branchNet.Origin.x;
            float second = Ease(-3.15f, -1.75f, beforeSecond) * (1f - Ease(.85f, 2.10f, beforeSecond));
            float weight = Mathf.Max(first, second);
            if (weight <= 0f) return;
            float targetX = Mathf.Lerp(trackedX + 1.43f, player.x + .45f, .36f);
            float close = 1f - Ease(11.15f, 12.95f, player.x);
            // Pass in front of the foreground trunk so the push is visible.
            var at = new Vector3(targetX - .14f, floor + Mathf.Lerp(2.96f, 2.12f, close),
                Mathf.Lerp(-7.12f, -4.14f, close));
            var look = new Vector3(targetX + Mathf.Lerp(.91f, .24f, close),
                floor + Mathf.Lerp(1.17f, .76f, close), .21f);
            position = Vector3.Lerp(position, at, weight);
            rotation = Quaternion.Slerp(rotation, Quaternion.LookRotation(look - at), weight);
        }

        static float Ease(float a, float b, float x) => Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(a, b, x));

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

        bool CanPush()
        {
            Vector3 diff = player.Position - stone.position;
            return stoneMove == StoneMove.Ready && player.Grounded && diff.x is > -1.09f and < -.24f &&
                Mathf.Abs(diff.z) < .59f && Mathf.Abs(diff.y) < .73f;
        }

        bool CanTake()
        {
            Vector3 delta = branch.position - player.Position;
            return (branchMove == BranchMove.Ready || branchMove == BranchMove.Loose && branchAge > .85f) &&
                player.Grounded && Mathf.Abs(delta.y) < .39f && delta.sqrMagnitude < 1.20f;
        }

        internal string ActionLabel()
        {
            if (stoneMove == StoneMove.Braced) return Localize("Soltar piedra", "Let go of the stone");
            if (CanPush()) return Localize("Empujar piedra", "Push stone");
            if (CanTake()) return Localize("Recoger palo", "Pick up the branch");
            if (branchMove == BranchMove.Carrying) return Localize("Lanzar palo", "Throw branch");
            return null;
        }

        internal bool Advance(Vector2 input, bool jump, bool use, float delta)
        {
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
                    if (use && CanPush())
                    {
                        stoneMove = StoneMove.Braced;
                        input = Vector2.zero;
                        PushStone(input, delta);
                    }
                    break;
                case StoneMove.Braced:
                    if (jump || use || input.x < -.26f) StopPush();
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
                    if (player.ApproachStake(branch.position - Vector3.right * GrabReach, delta))
                    {
                        player.BeginStickAction(Vector3.right);
                        EnterBranch(BranchMove.Picking);
                    }
                    else if ((branchAge += delta) > 2.35f) EnterBranch(BranchMove.Ready);
                    break;
                case BranchMove.Picking:
                    branchAge += delta;
                    player.SampleStickAction(false, branchAge, delta);
                    if (!movingBranch && branchAge >= GripTime) AttachBranch();
                    if (branchAge >= player.StickPickupDuration)
                    {
                        player.HoldStick();
                        EnterBranch(BranchMove.Carrying);
                    }
                    break;
                case BranchMove.Carrying:
                    if (use && player.Grounded)
                    {
                        aim = player.Facing;
                        Vector3 toward = branchNet.Origin - player.Position;
                        toward.y = 0f;
                        if (!branchNet.Cleared && toward.x > .59f && toward.magnitude < 4.85f &&
                            Vector3.Dot(aim, toward.normalized) > .43f) aim = toward.normalized;
                        player.BeginStickAction(aim);
                        EnterBranch(BranchMove.Throwing);
                    }
                    break;
                case BranchMove.Throwing:
                    branchAge += delta;
                    player.SampleStickAction(true, branchAge, delta);
                    if (movingBranch && branchAge >= ReleaseTime) ThrowBranch();
                    if (branchAge >= player.StickThrowDuration)
                        EnterBranch(branchNet.Cleared ? BranchMove.Caught : BranchMove.Loose);
                    break;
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
            if (shift > 0f)
            {
                Quaternion spin = Quaternion.AngleAxis(-shift / StoneRadius * Mathf.Rad2Deg, Vector3.forward) * stone.rotation;
                PlaceStone(x, spin);
            }
            player.PushRoundedStone(stance + Vector3.right * shift, stone.position, stoneSurface, 1.56f, delta);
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

        void PlaceStone(float x, Quaternion rotation)
        {
            Vector3 up = Quaternion.Inverse(rotation) * Vector3.up;
            float baseY = 0f;
            foreach (Vector3 vertex in stoneVertices) baseY = Mathf.Min(baseY, Vector3.Dot(up, vertex));
            stone.transform.SetPositionAndRotation(RestAt(x, StoneLane, .006f - baseY), rotation);
            Physics.SyncTransforms();
        }

        void EnterBranch(BranchMove next)
        {
            branchMove = next;
            branchAge = 0f;
        }

        void StartPickup()
        {
            Vector3 center = RestAt(branch.position.x, branch.position.z);
            ResetBranch(center);
            EnterBranch(BranchMove.Approaching);
        }

        void AttachBranch()
        {
            Vector3 center = branch.position;
            branchShape.enabled = false;
            branch.interpolation = RigidbodyInterpolation.None;
            branch.transform.SetParent(player.StickHand, true);
            branch.transform.position = center;
            movingBranch = true;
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
            branch.position = at;
            branch.rotation = branchRestRotation;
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
            Destroy(ground);
            Destroy(rock);
            Destroy(bark);
            Destroy(grass);
            Destroy(fiber);
            Destroy(detail);
            Destroy(upperLine);
            Destroy(dryLeaves);
            Destroy(stoneContact);
        }
    }
}
