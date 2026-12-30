using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.SceneManagement;

namespace GameTwo
{
    public sealed class ForestOpening : MonoBehaviour
    {
        [SerializeField] Camera view;
        [SerializeField] Light playerLight;
        [SerializeField] Mesh leafMesh;
        [SerializeField] Material leafMaterial;
        [SerializeField] Vector3[] bridgeLeafSources;
        [SerializeField] AnimationClip wakeClip;
        [SerializeField] Texture2D sleepingFace;
        [SerializeField] GameObject dreamFigure;
        [SerializeField] ForestRiverCrossing riverCrossing;
        [SerializeField] ForestClimb rockClimb;
        [SerializeField] LumberjackEncounter lumberjack;
        [SerializeField] bool simulateMobile;

        static readonly Vector3 OriginalStart = new Vector3(-30.45f, .08f, -.15f);
        float WakeShift => ravineTrail ? ravineTrail.WakeShift : 0f;
        Vector3 Start => OriginalStart + Vector3.right * WakeShift;
        // The bridge and encounter shots are authored relative to this point on the main route.
        const float CameraAnchorX = -4.50f;
        const float PathLightLead = 1.65f;
        const float ClearingDepth = 3.85f;
        static readonly int LeftBootContact = Shader.PropertyToID("_ForestLeftBoot");
        static readonly int RightBootContact = Shader.PropertyToID("_ForestRightBoot");
        LaundryDoll doll;
        LaundryHud hud;
        ForestLeaves leaves;
        ForestPrologue prologue;
        ForestServiceChapter serviceChapter;
        ForestRabbitLesson rabbitLesson;
        ForestRavineTrail ravineTrail;
        ForestTrailNets trailNets;
        Vector2 cameraOffset, cameraVelocity;
        Vector3 sidePosition;
        Quaternion sideRotation;
        float sideField, cameraLift, cameraLiftVelocity, lookout, lookoutVelocity;
        float wallView, wallViewVelocity;
        float refugeView, refugeViewVelocity;
        float pursuitView, pursuitViewVelocity;
        float groundHeight, lightFloor, lightFloorVelocity;
        Vector3 lightOffset;
        float lightLead, lightLeadVelocity, lightDepth, lightSide = 1f;
        float climbBeam, climbBeamVelocity, pathSpotAngle, pathLightIntensity;
        Light climbFill;
        Transform leftBoot, rightBoot;
        Vector4 leftPressure, rightPressure;
        bool paused;
        bool reloading;
        ShadowQuality previousShadows;
        int previousFrameRate;

        internal bool CanAdvanceWorld => !paused && !reloading && prologue == null;
        internal Vector3 PlayerPosition => doll.Position;
        internal float RiverOffset => ravineTrail ? ForestRavineTrail.RiverShift : 0f;

        void Awake()
        {
            doll = new LaundryDoll(transform, wakeClip, sleepingFace, rockClimb ? rockClimb.Animation : null, DepthAt);
            doll.Root.gameObject.tag = "Player";
            if (riverCrossing) ravineTrail = ForestRavineTrail.Create(transform);
            if (ravineTrail)
            {
                var eastEdge = transform.Find("Límite este");
                if (eastEdge) eastEdge.position += Vector3.right * RiverOffset;
                if (lumberjack) lumberjack.MoveEast(RiverOffset);
            }
            doll.Teleport(Start);
            if (rockClimb)
            {
                foreach (Transform bone in doll.Root.GetComponentsInChildren<Transform>(true))
                {
                    if (bone.name == "Pie.L") leftBoot = bone;
                    if (bone.name == "Pie.R") rightBoot = bone;
                }
            }
            sidePosition = view.transform.position;
            sideRotation = view.transform.rotation;
            sideField = view.fieldOfView;
            cameraOffset.x = Start.x - CameraAnchorX;
            Vector3 openingPosition = sidePosition + Vector3.right * cameraOffset.x;
            Quaternion openingRotation = sideRotation;
            FrameExploration(Start, ref openingPosition, ref openingRotation);
            view.transform.SetPositionAndRotation(openingPosition, openingRotation);
            if (playerLight)
            {
                playerLight.transform.position += Vector3.right * WakeShift;
                pathSpotAngle = playerLight.spotAngle;
                pathLightIntensity = playerLight.intensity;
                lightOffset = playerLight.transform.position - new Vector3(Start.x, 0f, Start.z);
                Vector3 beam = playerLight.transform.forward;
                float distanceToGround = beam.y < -.01f ? lightOffset.y / -beam.y : 0f;
                Vector3 floorOffset = lightOffset + beam * distanceToGround;
                lightLead = floorOffset.x;
                lightDepth = floorOffset.z;
                if (rockClimb)
                {
                    climbFill = new GameObject("Reflejo tenue sobre Nilo").AddComponent<Light>();
                    climbFill.transform.SetParent(transform, false);
                    climbFill.type = LightType.Point;
                    climbFill.color = new Color(.76f, .87f, 1f);
                    climbFill.range = 1.65f;
                    climbFill.shadows = LightShadows.None;
                    climbFill.enabled = false;
                }
            }
            hud = new LaundryHud(Application.isMobilePlatform || simulateMobile);
            leaves = new ForestLeaves(transform, leafMesh, leafMaterial, bridgeLeafSources, RiverOffset);
            leaves.Prime(doll.Position);
            previousShadows = QualitySettings.shadows;
            previousFrameRate = Application.targetFrameRate;
            if (Application.isMobilePlatform)
            {
                QualitySettings.shadows = ShadowQuality.Disable;
                Application.targetFrameRate = 30;
            }
            if (wakeClip && dreamFigure)
            {
                Vector3 start = Start;
                if (Physics.Raycast(Start + Vector3.up, Vector3.down, out RaycastHit ground, 2f, 1))
                    start.y = ground.point.y + .008f;
                doll.Teleport(start);
                prologue = new ForestPrologue(view, playerLight, doll, dreamFigure, wakeClip.length);
            }
            if (lumberjack) serviceChapter = new ForestServiceChapter(transform, lumberjack, RiverOffset);
            if (riverCrossing)
            {
                rabbitLesson = ForestRabbitLesson.Create(this, doll, leafMesh, leafMaterial);
                if (ravineTrail) trailNets = ForestTrailNets.Create(this, doll, leafMesh, leafMaterial);
            }
            ForestSceneryCollisions.AddTo(gameObject.scene, ravineTrail ? ravineTrail.CrateCollider : null);
            ApplyPathSoil();
        }

        static readonly System.Collections.Generic.HashSet<string> PathSoils = new(System.StringComparer.Ordinal)
        {
            "Tierra del tramo oeste",
            "Relieve · Tierra y musgo",
            "Relieve · Riberas y barranco",
            "Suelo · Antes de las grietas",
            "Suelo · Camino del oeste",
            "Musgo · 1 · Partida",
            "Musgo · 1 · Llegada",
            "Musgo · 2 · Partida",
            "Musgo · 2 · Llegada",
            "Musgo · Rellano del bosque",
            "Transición visual · Tierra de la bajada",
            "Suelo · Subida de la red 1",
            "Suelo · Subida de la red 2",
        };

        void ApplyPathSoil()
        {
            var material = Resources.Load<Material>("Claro/TierraDelSendero");
            if (!material) return;

            foreach (var root in gameObject.scene.GetRootGameObjects())
            {
                foreach (var renderer in root.GetComponentsInChildren<MeshRenderer>())
                {
                    if (!PathSoils.Contains(renderer.name)) continue;
                    if (renderer.name == "Relieve · Riberas y barranco")
                    {
                        var shore = new MaterialPropertyBlock();
                        renderer.GetPropertyBlock(shore);
                        shore.SetVector("_FinSendero", new Vector4(12.4f + RiverOffset, 16.4f + RiverOffset, 0f, 0f));
                        shore.SetFloat("_LeafLight", renderer.sharedMaterial.GetFloat("_LeafLight"));
                        renderer.SetPropertyBlock(shore);
                    }
                    renderer.sharedMaterial = material;
                }
            }
        }

        void Update()
        {
            if (reloading) return;
            bool canReplay = wakeClip && dreamFigure;
            bool canInteract = lumberjack && (lumberjack.CanTake(doll) || lumberjack.CanHide(doll) || lumberjack.CanExit) ||
                ExplorationAction() != null;
            hud.Read(paused, canInteract,
                canReplay, prologue == null);
            if (hud.Replay)
            {
                ReplayOpening();
                return;
            }
            if (hud.Pause || (paused && hud.Action))
            {
                paused = !paused;
                if (paused && ravineTrail) ravineTrail.Stop(doll);
                rabbitLesson?.SetPaused(paused);
                trailNets?.SetPaused(paused);
                hud.Clear();
                return;
            }
            if (paused) return;
            if (prologue != null)
            {
                leaves.Advance(doll.Position, doll.Position.y, Time.deltaTime);
                if (prologue.Advance(Time.deltaTime))
                {
                    prologue.Dispose();
                    prologue = null;
                }
                return;
            }
            Advance(hud.Motion, hud.Jump, hud.Quiet, hud.Run, hud.Action, Time.deltaTime);
        }

        void ReplayOpening()
        {
            int index = gameObject.scene.buildIndex;
            if (reloading || index < 0) return;
            reloading = SceneManager.LoadSceneAsync(index, LoadSceneMode.Single) != null;
        }

        static float EaseAlong(float start, float end, float x) =>
            Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(start, end, x));

        float ClearingRoom(float x)
        {
            float lowForest = EaseAlong(-35.30f + WakeShift, -32.20f + WakeShift, x) *
                (1f - EaseAlong(2.95f, 6.72f, x));
            float eastX = x - RiverOffset;
            float highForest = EaseAlong(53.6f, 57.85f, eastX) * (1f - EaseAlong(62.7f, 67.25f, eastX));
            return Mathf.Max(lowForest, highForest);
        }

        Vector2 DepthAt(float x)
        {
            Vector2 path = LaundryDoll.PathDepth;
            // The back edge tapers toward the entrances to the narrow passages.
            path.y = Mathf.Lerp(path.y, ClearingDepth, ClearingRoom(x));
            return path;
        }

        void FrameExploration(Vector3 player, ref Vector3 position, ref Quaternion rotation)
        {
            float x = player.x;
            float opening = 1f - EaseAlong(2.05f, 4.40f, x);
            if (opening > 0f)
            {
                // Shift the viewpoint around the large foreground trunk where the two forest stretches meet.
                float approachingTrunk = EaseAlong(-11.8f, -4.50f, x);
                float pastTrunk = EaseAlong(-4.50f, 2.35f, x);
                float lateralOffset = Mathf.Lerp(3.56f, Mathf.Lerp(8.88f, 3.54f, pastTrunk), approachingTrunk);
                Vector3 widePosition = position + new Vector3(lateralOffset, .51f, -2.89f);
                Vector3 wideFocus = new Vector3(x + 1.72f, widePosition.y - .42f, player.z);
                rotation = Quaternion.Slerp(rotation, Quaternion.LookRotation(wideFocus - widePosition), opening);
                position = Vector3.Lerp(position, widePosition, opening);
            }

            float eastX = x - RiverOffset;
            float upperClearing = EaseAlong(51.6f, 56.1f, eastX) * (1f - EaseAlong(63.5f, 67.4f, eastX));
            position += new Vector3(.65f, .25f, -2.45f) * upperClearing;
            rotation = Quaternion.Slerp(rotation, Quaternion.Euler(5f, 14f, 0f), upperClearing);
        }

        void Advance(Vector2 input, bool jump, bool quiet, bool run, bool use, float delta)
        {
            bool wasGrounded = doll.Grounded;
            bool climbing = rockClimb && rockClimb.Advance(doll, input, jump, quiet, delta);
            bool chapterControlsMovement = serviceChapter?.BlocksMovement ?? false;
            bool pullingRabbitCord = rabbitLesson?.BlocksMovement == true;
            bool trailNetControlsMovement = trailNets && trailNets.BlocksMovement;
            bool canMove = !climbing && !chapterControlsMovement && !pullingRabbitCord &&
                !(lumberjack && lumberjack.BlocksMovement);
            bool walking = canMove && !trailNetControlsMovement;
            bool pushingCrate = walking && !jump && ravineTrail && ravineTrail.TryPush(doll, input, delta);
            if (ravineTrail && !pushingCrate) ravineTrail.Stop(doll);
            bool step = walking && !pushingCrate && doll.Move(input, jump, quiet, run, false, delta);
            Vector3 safePosition = Start;
            bool recovering = ravineTrail && ravineTrail.Recover(doll.Position, out safePosition);
            if (!recovering)
                recovering = riverCrossing
                    ? riverCrossing.TryRecover(doll.Position, !climbing && doll.Grounded, Start, out safePosition)
                    : doll.Position.y < -4f;
            if (recovering)
            {
                if (ravineTrail) ravineTrail.Stop(doll);
                if (trailNets) trailNets.Recover();
                doll.Teleport(safePosition);
            }
            if (trailNets && !recovering && trailNets.Advance(canMove && !pushingCrate ? input : Vector2.zero,
                jump, use, delta))
            {
                recovering = true;
                hud.Clear();
            }
            if (lumberjack)
            {
                lumberjack.Advance(doll, input, step && !recovering, !wasGrounded && doll.Grounded && !recovering,
                    quiet, run, use && !climbing && !recovering, delta);
                if (lumberjack.Restarted)
                {
                    recovering = true;
                    hud.Clear();
                }
            }
            if (serviceChapter != null)
                serviceChapter.Advance(doll, walking && !jump && !pushingCrate && !recovering ? input : Vector2.zero,
                    use && !climbing && !recovering && !lumberjack.BlocksMovement, delta);
            Vector3 position = doll.Position;
            rabbitLesson?.Advance(position, use && !climbing && !recovering && !chapterControlsMovement &&
                !trailNetControlsMovement && !(lumberjack && lumberjack.BlocksMovement), delta);
            if (doll.Grounded || climbing || recovering) groundHeight = position.y;
            float eastX = position.x - RiverOffset;
            bool canPressGrass = !climbing && doll.Grounded && eastX > 43.24f && position.y > 7.35f;
            UpdateGrassFoot(leftBoot, LeftBootContact, ref leftPressure, canPressGrass, delta);
            UpdateGrassFoot(rightBoot, RightBootContact, ref rightPressure, canPressGrass, delta);
            bool atWall = rockClimb && (rockClimb.Attached || rockClimb.CanGrab(doll));
            wallView = recovering ? 0f : Mathf.SmoothDamp(wallView, atWall ? 1f : 0f, ref wallViewVelocity,
                .44f, Mathf.Infinity, delta);
            if (recovering) wallViewVelocity = 0f;
            if (recovering)
            {
                lightFloor = groundHeight;
                lightFloorVelocity = 0f;
                climbBeam = climbBeamVelocity = 0f;
            }
            if (playerLight)
            {
                float facingSide = doll.Facing.x;
                // Depth movement does not swing the beam into the backdrop.
                if (Mathf.Abs(facingSide) > .20f) lightSide = Mathf.Sign(facingSide);
                if (delta > 0f)
                {
                    lightLead = Mathf.SmoothDamp(lightLead, lightSide * PathLightLead, ref lightLeadVelocity,
                        .24f, Mathf.Infinity, delta);
                    lightOffset.x = Mathf.Lerp(lightOffset.x, 0f, 1f - Mathf.Exp(-6f * delta));
                    lightFloor = Mathf.SmoothDamp(lightFloor, groundHeight, ref lightFloorVelocity,
                        .20f, Mathf.Infinity, delta);
                    climbBeam = Mathf.SmoothDamp(climbBeam, rockClimb && rockClimb.Attached ? 1f : 0f,
                        ref climbBeamVelocity, .24f, Mathf.Infinity, delta);
                }
                Vector3 floor = new Vector3(position.x, lightFloor, position.z);
                Vector3 origin = floor + Vector3.Lerp(lightOffset, new Vector3(-1.18f, 1.20f, -2.25f), wallView);
                Vector3 routeAim = Vector3.Lerp(new Vector3(lightLead, 0f, lightDepth),
                    new Vector3(.45f, 1.05f, 0f), wallView);
                Vector3 aim = floor + Vector3.Lerp(routeAim, new Vector3(.36f, 1.27f, 0f), climbBeam);
                playerLight.transform.SetPositionAndRotation(origin, Quaternion.LookRotation(aim - origin));
                playerLight.spotAngle = Mathf.Lerp(pathSpotAngle, 65f, climbBeam);
                float pathIntensity = pathLightIntensity * (lumberjack && lumberjack.Carrying ? .19f :
                    lumberjack && lumberjack.IsInside ? .16f : 1f);
                playerLight.intensity = Mathf.Lerp(pathIntensity, pathIntensity * .50f, climbBeam);
                if (climbFill)
                {
                    climbFill.transform.position = position + new Vector3(-.40f, .79f, -.60f);
                    climbFill.intensity = .91f * climbBeam;
                    climbFill.enabled = climbBeam > .015f;
                }
            }
            leaves.Advance(position, groundHeight, delta);
            float depthFollow = Mathf.Lerp(.38f, .60f, ClearingRoom(position.x));
            Vector2 target = new Vector2(Mathf.Max(Start.x, position.x - .40f) - CameraAnchorX,
                (position.z - Start.z) * depthFollow);
            float targetLift = Mathf.Max(0f, groundHeight - .23f) * .87f;
            float targetLookout = riverCrossing ? riverCrossing.ViewWeight(position.x) : 0f;
            if (recovering)
            {
                cameraOffset = target;
                cameraLift = targetLift;
                lookout = targetLookout;
                refugeView = refugeViewVelocity = 0f;
                pursuitView = pursuitViewVelocity = 0f;
                cameraVelocity = Vector2.zero;
                cameraLiftVelocity = lookoutVelocity = 0f;
            }
            else if (delta > 0f)
            {
                cameraOffset = Vector2.SmoothDamp(cameraOffset, target, ref cameraVelocity, .48f, Mathf.Infinity, delta);
                cameraLift = Mathf.SmoothDamp(cameraLift, targetLift, ref cameraLiftVelocity, .46f, Mathf.Infinity, delta);
                lookout = Mathf.SmoothDamp(lookout, targetLookout, ref lookoutVelocity, .65f, Mathf.Infinity, delta);
                refugeView = Mathf.SmoothDamp(refugeView, lumberjack && lumberjack.IsInside ? 1f : 0f,
                    ref refugeViewVelocity, .57f, Mathf.Infinity, delta);
                bool danger = lumberjack && lumberjack.IsPursuing && !lumberjack.IsInside || serviceChapter?.Danger == true;
                pursuitView = Mathf.SmoothDamp(pursuitView, danger ? 1f : 0f,
                    ref pursuitViewVelocity, .42f, Mathf.Infinity, delta);
            }
            float climb = riverCrossing ? riverCrossing.ClimbWeight(position.x) : 0f;
            float reveal = riverCrossing ? riverCrossing.RevealWeight(position.x) : 0f;
            float bridge = riverCrossing ? riverCrossing.BridgeWeight(position.x) : 0f;
            Vector3 cameraPosition = sidePosition + new Vector3(cameraOffset.x + 1.9f * climb + 1.35f * reveal,
                cameraLift + .64f * reveal, cameraOffset.y + 4.6f * climb - .65f * lookout);
            Vector3 bridgePosition = new Vector3(CameraAnchorX + cameraOffset.x + .96f,
                sidePosition.y + cameraLift + 2.55f, sidePosition.z - 4.4f + cameraOffset.y);
            Quaternion approachRotation = sideRotation * Quaternion.Euler(16f * lookout + 2f * reveal, 0f, 0f);
            Vector3 pathView = Vector3.Lerp(cameraPosition, bridgePosition, bridge);
            Quaternion pathRotation = Quaternion.Slerp(approachRotation, Quaternion.Euler(32f, 0f, 0f), bridge);
            Vector3 wallPosition = new Vector3(CameraAnchorX + cameraOffset.x - 3.28f, sidePosition.y + cameraLift * 1.14f - .22f,
                sidePosition.z + cameraOffset.y + 1.12f);
            Quaternion wallRotation = Quaternion.LookRotation(new Vector3(4.15f, .37f, 6.74f));
            float upperView = Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(48.8f, 54f, eastX));
            float encounterView = lumberjack ? Mathf.SmoothStep(0f, 1f,
                Mathf.InverseLerp(lumberjack.Lookout - 7f, lumberjack.Lookout + .15f, position.x)) : 0f;
            Vector3 upperPosition = new Vector3(CameraAnchorX + cameraOffset.x - 2.05f,
                sidePosition.y + cameraLift + 1.40f, sidePosition.z + cameraOffset.y - .90f);
            upperPosition.x += encounterView * 1.5f;
            upperPosition.z -= encounterView * .45f;
            upperPosition += new Vector3(.50f, 1.16f, -3.0f) * refugeView;
            Quaternion upperRotation = Quaternion.Euler(7f - 3f * refugeView, 18f + 7f * encounterView, 0f);
            upperPosition += upperRotation * new Vector3(0f, .60f, -4.65f) * pursuitView;
            float chapterReveal = serviceChapter?.Reveal ?? 0f;
            upperPosition += new Vector3(.42f, 1.20f, -2.24f) * chapterReveal;
            upperRotation = Quaternion.Slerp(upperRotation, Quaternion.Euler(-2.6f, 26f, 0f), chapterReveal);
            Vector3 stagedPosition = Vector3.Lerp(Vector3.Lerp(pathView, wallPosition, wallView), upperPosition, upperView);
            Quaternion stagedRotation = Quaternion.Slerp(Quaternion.Slerp(pathRotation, wallRotation, wallView), upperRotation, upperView);
            FrameExploration(position, ref stagedPosition, ref stagedRotation);
            if (ravineTrail) ravineTrail.Frame(position, ref stagedPosition, ref stagedRotation);
            if (trailNets)
                trailNets.Frame(position, groundHeight, CameraAnchorX + cameraOffset.x, ref stagedPosition, ref stagedRotation);
            rabbitLesson?.Frame(position, ref stagedPosition, ref stagedRotation);
            if (trailNets) trailNets.ClearFirstNetSightline(stagedPosition, position, delta);
            view.transform.SetPositionAndRotation(stagedPosition, stagedRotation);
            float pathField = Mathf.Lerp(Mathf.Lerp(Mathf.Lerp(sideField, 57f, climb), 48f, lookout), 62f, bridge);
            view.fieldOfView = Mathf.Lerp(Mathf.Lerp(pathField, 46f, wallView), 48f + 5f * refugeView + 3f * pursuitView, upperView);
        }

        static void UpdateGrassFoot(Transform boot, int property, ref Vector4 pressure, bool grounded, float delta)
        {
            if (!boot) return;
            float target = 0f;
            if (grounded && Physics.Raycast(boot.position + Vector3.up * .06f, Vector3.down,
                out RaycastHit surface, .40f, 1, QueryTriggerInteraction.Ignore) && surface.normal.y > .55f)
            {
                // The imported foot bone sits about 17 cm above the sole at rest.
                float ankleHeight = boot.position.y - surface.point.y;
                target = 1f - Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(.165f, .22f, ankleHeight));
                if (target > .24f)
                {
                    pressure.x = surface.point.x;
                    pressure.y = surface.point.y;
                    pressure.z = surface.point.z;
                }
            }
            pressure.w = Mathf.MoveTowards(pressure.w, target, delta * (target > pressure.w ? 21f : 3.2f));
            Shader.SetGlobalVector(property, pressure);
        }

        void OnGUI()
        {
            prologue?.DrawFade();
            if (prologue == null || paused)
                hud?.DrawExploration(paused, wakeClip && dreamFigure, rockClimb && rockClimb.CanGrab(doll),
                    rockClimb && rockClimb.Attached, lumberjack && lumberjack.CanTake(doll),
                    lumberjack && lumberjack.CanHide(doll), lumberjack && lumberjack.CanExit,
                    ExplorationAction(),
                    prologue == null ? trailNets?.Hint ?? serviceChapter?.Caption(doll.Position) : null);
            float blackout = Mathf.Max(lumberjack ? lumberjack.HitFade : 0f, serviceChapter?.HitFade ?? 0f);
            if (trailNets) blackout = Mathf.Max(blackout, trailNets.Fade);
            if (blackout > 0f && Event.current.type == EventType.Repaint)
            {
                Color previous = GUI.color;
                GUI.color = new Color(0f, 0f, 0f, blackout);
                GUI.DrawTexture(new Rect(0f, 0f, Screen.width, Screen.height), Texture2D.whiteTexture);
                GUI.color = previous;
            }
        }

        string ExplorationAction() => trailNets?.ActionLabel() ?? rabbitLesson?.ActionLabel(doll.Position) ??
            serviceChapter?.ActionLabel(doll.Position);

        void OnDestroy()
        {
            prologue?.Dispose();
            serviceChapter?.Dispose();
            rabbitLesson?.Dispose();
            Shader.SetGlobalVector(LeftBootContact, Vector4.zero);
            Shader.SetGlobalVector(RightBootContact, Vector4.zero);
            if (Application.isMobilePlatform)
            {
                QualitySettings.shadows = previousShadows;
                Application.targetFrameRate = previousFrameRate;
            }
            hud?.Release();
            doll?.Dispose();
        }
    }

    internal sealed class ForestLeaves
    {
        sealed class Leaf
        {
            public Transform Body;
            public Vector3 Origin;
            public float Age, Phase, Speed, Landed, Scale;
        }

        readonly Leaf[] pool = new Leaf[32];
        readonly System.Random random = new System.Random(1327);
        readonly Vector3[] bridgeSources;
        readonly float riverOffset;
        float next = .65f;

        public ForestLeaves(Transform parent, Mesh mesh, Material material, Vector3[] bridgeSources, float riverOffset)
        {
            this.riverOffset = riverOffset;
            this.bridgeSources = bridgeSources == null ? System.Array.Empty<Vector3>() :
                System.Array.ConvertAll(bridgeSources, source => source + Vector3.right * riverOffset);
            var group = new GameObject("Hojas que caen").transform;
            group.SetParent(parent, false);
            for (int i = 0; i < pool.Length; i++)
            {
                var body = new GameObject("Hoja");
                body.transform.SetParent(group, false);
                body.AddComponent<MeshFilter>().sharedMesh = mesh;
                var renderer = body.AddComponent<MeshRenderer>();
                renderer.sharedMaterial = material;
                renderer.shadowCastingMode = ShadowCastingMode.Off;
                renderer.receiveShadows = false;
                body.SetActive(false);
                pool[i] = new Leaf { Body = body.transform };
            }
        }

        float Range(float from, float to) => from + (to - from) * (float)random.NextDouble();

        public void Prime(Vector3 player)
        {
            Spawn(player + new Vector3(.39f, 2.47f, .55f));
            Spawn(player + new Vector3(2.58f, 2.74f, 2.18f));
            Spawn(player + new Vector3(-1.37f, 1.91f, 2.65f));
            Spawn(player + new Vector3(1.22f, 1.15f, 2.13f));
        }

        void Spawn(Vector3 point)
        {
            foreach (Leaf leaf in pool)
            {
                if (leaf.Body.gameObject.activeSelf) continue;
                leaf.Origin = point;
                leaf.Speed = Range(.34f, .54f);
                leaf.Scale = Range(.81f, 1.32f);
                leaf.Phase = Range(0f, Mathf.PI * 2f);
                leaf.Age = leaf.Landed = 0f;
                leaf.Body.SetPositionAndRotation(point, Quaternion.Euler(27f, leaf.Phase * 57.3f, 19f));
                leaf.Body.localScale = Vector3.one * leaf.Scale;
                leaf.Body.gameObject.SetActive(true);
                break;
            }
        }

        bool FindBridgeSource(Vector3 player, out Vector3 source)
        {
            source = default;
            if (bridgeSources.Length == 0 || player.y < 2.1f || player.y > 4.6f) return false;
            int start = random.Next(bridgeSources.Length);
            for (int i = 0; i < bridgeSources.Length; i++)
            {
                Vector3 branch = bridgeSources[(start + i) % bridgeSources.Length];
                if (Mathf.Abs(branch.x - player.x) > 5.5f) continue;
                source = branch + new Vector3(Range(-.24f, .24f), Range(-.04f, .17f), Range(-.23f, .23f));
                return true;
            }
            return false;
        }

        public void Advance(Vector3 player, float floorHeight, float delta)
        {
            next -= delta;
            if (next <= 0f)
            {
                if (FindBridgeSource(player, out Vector3 source))
                {
                    Spawn(source);
                    next = Range(.27f, .52f);
                }
                else if (player.x >= 74f + riverOffset && player.x <= 116f + riverOffset && floorHeight > 7.35f)
                {
                    float depth = random.NextDouble() < .57 ? Range(-2.75f, 2.15f) : Range(2.1f, 6.8f);
                    Spawn(new Vector3(player.x + Range(-3.8f, 7.3f), floorHeight + Range(1.85f, 4.45f), depth));
                    next = Range(.37f, .68f);
                }
                else
                {
                    Spawn(new Vector3(player.x + Range(-2.8f, 5.1f), floorHeight + Range(2.7f, 4.6f), Range(-1.55f, 6.2f)));
                    next = Range(.74f, 1.22f);
                }
            }
            foreach (Leaf leaf in pool)
            {
                if (!leaf.Body.gameObject.activeSelf) continue;
                if (leaf.Landed > 0f)
                {
                    leaf.Landed += delta;
                    leaf.Body.localScale = Vector3.one * (leaf.Scale * Mathf.Clamp01(7f - leaf.Landed));
                    if (leaf.Landed >= 7f) leaf.Body.gameObject.SetActive(false);
                    continue;
                }
                leaf.Age += delta;
                float wave = leaf.Phase + leaf.Age * 1.9f;
                Vector3 point = leaf.Origin + new Vector3(
                    leaf.Age * .21f + (Mathf.Sin(wave) - Mathf.Sin(leaf.Phase)) * .22f,
                    -leaf.Age * leaf.Speed + (Mathf.Cos(wave) - Mathf.Cos(leaf.Phase)) * .029f,
                    (Mathf.Sin(wave * .7f) - Mathf.Sin(leaf.Phase * .7f)) * .27f);
                float previousY = leaf.Body.position.y;
                Vector3 traceStart = new Vector3(point.x, previousY + .04f, point.z);
                if (point.y <= previousY && Physics.Raycast(traceStart, Vector3.down,
                    out RaycastHit hit, previousY - point.y + .063f, 1, QueryTriggerInteraction.Ignore))
                {
                    leaf.Landed = delta;
                    leaf.Body.SetPositionAndRotation(hit.point + hit.normal * .018f,
                        Quaternion.FromToRotation(Vector3.up, hit.normal) * Quaternion.Euler(0f, wave * 32f, 0f));
                }
                else if (leaf.Age > 18f) leaf.Body.gameObject.SetActive(false);
                else leaf.Body.SetPositionAndRotation(point, Quaternion.Euler(39f * Mathf.Sin(wave),
                    wave * 38f, 45f * Mathf.Cos(wave * .77f)));
            }
        }
    }
}
