using System;
using UnityEngine;
using static GameTwo.GameLanguage;

namespace GameTwo
{
    public sealed class ForestRootTrap : MonoBehaviour
    {
        enum State { Ready, Aligning, Braced, Rolling, Spent }

        static readonly Vector3 TrapSite = new Vector3(11.72f, .044f, .28f);
        static readonly Vector3 FormerRootSite = new Vector3(7.08f, .021f, 0f);
        const float StoneStart = 5.83f;
        const float ReleasePoint = 8.48f;
        const float Radius = .309f;
        const float GripDistance = .724f;
        const float LaunchStart = .94f;
        const float StoneYields = 26f / 24f;
        const float StoneHandoff = 32f / 24f;

        ForestOpening forest;
        Transform set, trailClue;
        TrapCapture capture;
        Rigidbody stone;
        Vector3 start, launchPosition, heldVelocity, heldSpin;
        Quaternion startRotation, launchRotation;
        AudioSource sound;
        Light pushLight;
        AudioClip pushSound, releaseSound;
        Material surface;
        State state;
        bool launching, physicsPaused;
        float elapsed, launchTime;

        internal bool BlocksMovement => (capture && capture.HoldsPlayer) || state == State.Aligning ||
            state == State.Braced || launching;
        internal float HitFade => capture ? capture.Fade : 0f;
        internal bool Restarted { get; private set; }

        internal static ForestRootTrap Create(ForestOpening owner, LaundryDoll player, Mesh leafMesh, Material leafMaterial)
        {
            var net = Resources.Load<GameObject>("Claro/RedDeCaptura");
            var earlier = Resources.Load<GameObject>("Claro/PasoDeRaices");
            if (!net || !earlier)
            {
                Debug.LogError("Falta el modelo de la red o la piedra en los recursos del claro.");
                return null;
            }
            Transform set = Instantiate(net, TrapSite, Quaternion.identity, owner.transform).transform;
            set.name = "Claro · Red de captura";
            var puzzle = set.gameObject.AddComponent<ForestRootTrap>();
            puzzle.Configure(owner, player, earlier.transform, leafMesh, leafMaterial);
            return puzzle;
        }

        void Configure(ForestOpening owner, LaundryDoll player, Transform earlier, Mesh leafMesh, Material leafMaterial)
        {
            forest = owner;
            set = transform;
            surface = new Material(Resources.Load<Shader>("Claro/CortezaDelClaro"));
            foreach (Renderer part in set.GetComponentsInChildren<Renderer>())
                part.sharedMaterial = surface;

            var ramp = set.Find("Rodada").GetComponent<MeshFilter>();
            if (Physics.Raycast(TrapSite + Vector3.up, Vector3.down, out RaycastHit soil, 2f, 1,
                QueryTriggerInteraction.Ignore) && soil.collider.TryGetComponent(out MeshRenderer groundRenderer))
                ramp.GetComponent<MeshRenderer>().sharedMaterial = groundRenderer.sharedMaterial;
            ramp.gameObject.AddComponent<MeshCollider>().sharedMesh = ramp.sharedMesh;

            var oldRoot = Find(earlier, "Raiz_Frente");
            Transform root = Instantiate(oldRoot, set);
            root.position = FormerRootSite + oldRoot.localPosition;
            root.name = "Raíz baja del borde cercano";
            foreach (Renderer part in root.GetComponentsInChildren<Renderer>()) part.sharedMaterial = surface;
            AddRootFoot("Pie de la raíz cercana", new Vector3(11.52f, .44f, -1.73f), new Vector3(1.02f, 1.04f, 1.21f));
            AddRootFoot("Pie de la rama lejana", new Vector3(12.21f, .55f, 1.99f), new Vector3(1.06f, 1.20f, .94f));
            Physics.SyncTransforms();

            Transform rock = Instantiate(Find(earlier, "Piedra_Empujable"), set);
            rock.name = "Piedra_Empujable";
            rock.gameObject.tag = "Throwable";
            rock.gameObject.layer = 2;
            start = new Vector3(StoneStart, GroundAt(StoneStart, TrapSite.z) + Radius + .014f, TrapSite.z);
            startRotation = rock.rotation;
            rock.position = start;
            foreach (Renderer part in rock.GetComponentsInChildren<Renderer>()) part.sharedMaterial = surface;

            SphereCollider collider = rock.gameObject.AddComponent<SphereCollider>();
            collider.radius = Radius;
            Physics.IgnoreCollision(collider, player.Controller);
            stone = rock.gameObject.AddComponent<Rigidbody>();
            stone.mass = 12f;
            stone.interpolation = RigidbodyInterpolation.Interpolate;
            stone.angularDamping = .076f;
            stone.linearDamping = .10f;
            stone.isKinematic = true;

            var listener = new GameObject("Piedra y cuerdas del claro");
            listener.transform.SetParent(set, false);
            sound = listener.AddComponent<AudioSource>();
            sound.playOnAwake = false;
            sound.spatialBlend = .78f;
            sound.minDistance = 1.55f;
            sound.maxDistance = 18f;
            sound.dopplerLevel = 0f;
            pushSound = LaundryAudio.Grain("Piedra contra tierra húmeda", .42f, 638, 375, .39f, 57);
            releaseSound = LaundryAudio.Grain("Tensión de la cuerda y hojas", .65f, 721, 1580, .51f, 205);

            var trigger = new GameObject("Huella de la red");
            trigger.transform.SetParent(set, false);
            capture = trigger.AddComponent<TrapCapture>();
            var retry = new Vector3(4.43f, GroundAt(4.43f, .06f) + .028f, .06f);
            capture.Configure(owner, player, set, retry, leafMesh, leafMaterial, point => Play(releaseSound, point));

            AddFill(set, "Reflejo sobre la rodada", new Vector3(-5.68f, 1.64f, -1.48f), .58f, 3.55f);
            pushLight = AddFill(set, "Luz rasante del empuje", new Vector3(-4.85f, 1.22f, -.74f), 0f, 2.20f);
            pushLight.enabled = false;
            PlaceTrailClue(owner.transform);
            PlaceExitMarker(owner.transform, new Vector3(14.29f, 0f, 1.40f), surface);
        }

        internal string ActionLabel(Vector3 player)
        {
            if (state == State.Braced)
                return AtRelease ? Localize("Lanzar piedra", "Release stone") : Localize("Soltar piedra", "Let go");
            return CanPush(player) ? Localize("Empujar piedra", "Push stone") : null;
        }

        internal string Hint => state == State.Braced && !AtRelease
            ? Localize("Avanza para empujar la piedra", "Move forward to push the stone")
            : null;

        bool AtRelease => stone.position.x >= ReleasePoint - .017f;

        bool CanPush(Vector3 player)
        {
            if (state != State.Ready || !capture.Armed) return false;
            Vector3 offset = player - stone.position;
            return offset.x > -1.24f && offset.x < -.25f && Mathf.Abs(offset.y) < 1.20f &&
                Mathf.Abs(offset.z) < .67f;
        }

        internal void FrameCrossing(Vector3 player, ref Vector3 camera, ref Quaternion rotation)
        {
            if (trailClue)
            {
                float approach = Ease(-1.24f, .98f, player.x);
                float pastClue = Ease(2.85f, 5.55f, player.x);
                float weight = approach * (1f - pastClue);
                if (weight > .001f)
                {
                    Vector3 direction = rotation * Vector3.forward;
                    Vector3 normalFocus = camera + direction * Mathf.Max(3f, Vector3.Dot(player - camera, direction));
                    Vector3 evidence = trailClue.TransformPoint(new Vector3(2.56f, .58f, .44f));
                    camera.y += 1.52f * weight;
                    rotation = Quaternion.LookRotation(Vector3.Lerp(normalFocus, evidence, .44f * weight) - camera);
                }
            }

            float nearRoots = Ease(10.00f, 11.16f, player.x) * (1f - Ease(13.20f, 14.21f, player.x));
            Vector3 forward = rotation * Vector3.forward;
            Vector3 focus = camera + forward * Mathf.Max(3f, Vector3.Dot(player - camera, forward));
            camera.x += 2.30f * nearRoots;
            float reveal = capture.FrameWeight * (1f - Ease(13.05f, 15.85f, player.x));
            camera += new Vector3(.35f, .72f, -1.34f) * reveal;
            focus = Vector3.Lerp(focus, capture.Center + new Vector3(.30f, 1.76f, 0f), reveal * .75f);
            rotation = Quaternion.LookRotation(focus - camera);
        }

        internal void Advance(LaundryDoll player, Vector2 input, bool use, float dt)
        {
            Restarted = false;
            if (dt <= 0f) return;
            if (capture.Advance(dt))
            {
                ResetStone();
                Restarted = true;
                return;
            }
            if (capture.HoldsPlayer) return;

            pushLight.enabled = state == State.Braced || launching;
            if (pushLight.enabled)
            {
                pushLight.transform.position = player.Position + new Vector3(.24f,1.06f,-.79f);
                pushLight.intensity = .42f;
            }
            if (launching)
            {
                AdvanceLaunch(player, dt);
                if (state == State.Braced) return;
            }

            switch (state)
            {
                case State.Ready:
                    if (use && player.Grounded && CanPush(player.Position))
                    {
                        Physics.IgnoreCollision(stone.GetComponent<SphereCollider>(), player.Controller);
                        elapsed = 0f;
                        state = State.Aligning;
                    }
                    break;
                case State.Aligning:
                    Align(player, dt);
                    break;
                case State.Braced:
                    if (use && AtRelease) BeginLaunch(player);
                    else if (use || input.x < -.24f || !capture.Armed) CancelPush(player);
                    else PushAlong(player, Mathf.Clamp01(input.x), dt);
                    break;
                case State.Rolling:
                    if (!capture.Armed)
                        state = State.Spent;
                    else if ((elapsed += dt) > 4.2f || stone.position.y < TrapSite.y - .48f ||
                        Mathf.Abs(stone.position.z - TrapSite.z) > 1.45f)
                        ResetStone();
                    break;
            }
        }

        void Align(LaundryDoll player, float dt)
        {
            Vector3 step = GripPoint() - player.Position;
            Vector2 direction = new Vector2(step.x, step.z / .71f);
            if (direction.sqrMagnitude < .033f * .033f && player.Grounded)
            {
                state = State.Braced;
                player.PushBraced(player.Position, stone.position, 0f, dt);
            }
            else if ((elapsed += dt) > 2f) state = State.Ready;
            else player.Move(Vector2.ClampMagnitude(direction * 6.1f, 1f), false, false, false, false, dt);
        }

        void PushAlong(LaundryDoll player, float amount, float dt)
        {
            float available = Mathf.Max(0f, ReleasePoint - stone.position.x);
            float ahead = Mathf.Min(available, amount * .97f * dt);
            Vector3 target = GripPoint() + Vector3.right * ahead;
            float moved = player.PushBraced(target, stone.position + Vector3.right * ahead, .98f, dt);
            float accepted = Mathf.Min(moved, ahead);
            if (accepted <= .0001f) return;
            MoveStone(accepted);
            elapsed += accepted;
            if (elapsed >= .43f)
            {
                elapsed = 0f;
                Play(pushSound, stone.position);
            }
        }

        void BeginLaunch(LaundryDoll player)
        {
            launchPosition = stone.position;
            launchRotation = stone.rotation;
            launchTime = LaunchStart;
            if (player.StonePushDuration <= StoneHandoff) StartRolling();
            else
            {
                launching = true;
                player.BeginStonePush();
            }
        }

        void AdvanceLaunch(LaundryDoll player, float dt)
        {
            float previous = launchTime;
            launchTime = Mathf.Min(player.StonePushDuration, launchTime + dt);
            player.SampleStonePush(launchTime, player.Position, stone.position,
                1f - Ease(StoneHandoff - .1f, StoneHandoff + .16f, launchTime));
            if (state == State.Braced)
            {
                float travel = .104f * Ease(StoneYields - 1f / 24f, StoneHandoff, launchTime);
                float x = launchPosition.x + travel;
                stone.position = new Vector3(x, GroundAt(x, TrapSite.z) + Radius + .014f, TrapSite.z);
                stone.rotation = Quaternion.AngleAxis(-travel * Mathf.Rad2Deg / Radius, Vector3.forward) * launchRotation;
                if (previous < StoneYields && launchTime >= StoneYields) Play(pushSound, stone.position);
                if (launchTime >= StoneHandoff) StartRolling();
            }
            if (launchTime >= player.StonePushDuration) launching = false;
        }

        void StartRolling()
        {
            elapsed = 0f;
            state = State.Rolling;
            stone.isKinematic = false;
            stone.collisionDetectionMode = CollisionDetectionMode.ContinuousDynamic;
            stone.linearVelocity = new Vector3(2.43f, -.08f, 0f);
            stone.angularVelocity = Vector3.back * (2.43f / Radius);
        }

        void MoveStone(float travel)
        {
            float x = stone.position.x + travel;
            stone.position = new Vector3(x, GroundAt(x, TrapSite.z) + Radius + .014f, TrapSite.z);
            stone.rotation = Quaternion.AngleAxis(-travel * Mathf.Rad2Deg / Radius, Vector3.forward) * stone.rotation;
        }

        Vector3 GripPoint() => stone.position - new Vector3(GripDistance, 0f, .008f);

        float GroundAt(float x, float z)
        {
            return Physics.Raycast(new Vector3(x, 2.3f, z), Vector3.down, out RaycastHit hit, 3f, 1,
                QueryTriggerInteraction.Ignore) ? hit.point.y : TrapSite.y;
        }

        internal void CancelPush(LaundryDoll player)
        {
            if (state == State.Aligning || state == State.Braced) state = State.Ready;
            launching = false;
            player.EndBracedPush();
        }

        void FixedUpdate()
        {
            if (!forest || !stone) return;
            bool paused = !forest.CanAdvanceWorld;
            capture.SetPaused(paused);
            if (state != State.Rolling || paused == physicsPaused || capture.Contains(stone)) return;
            physicsPaused = paused;
            if (paused)
            {
                heldVelocity = stone.linearVelocity;
                heldSpin = stone.angularVelocity;
                stone.collisionDetectionMode = CollisionDetectionMode.Discrete;
                stone.isKinematic = true;
            }
            else
            {
                stone.isKinematic = false;
                stone.collisionDetectionMode = CollisionDetectionMode.ContinuousDynamic;
                stone.linearVelocity = heldVelocity;
                stone.angularVelocity = heldSpin;
            }
        }

        void ResetStone()
        {
            state = State.Ready;
            launching = false;
            elapsed = 0f;
            physicsPaused = false;
            stone.collisionDetectionMode = CollisionDetectionMode.Discrete;
            stone.isKinematic = true;
            stone.position = start;
            stone.rotation = startRotation;
        }

        void AddRootFoot(string label, Vector3 point, Vector3 size)
        {
            var root = new GameObject(label);
            root.transform.SetParent(set, false);
            root.transform.position = point;
            root.AddComponent<BoxCollider>().size = size;
        }

        static float Ease(float start, float finish, float t) =>
            Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(start, finish, t));

        void PlaceTrailClue(Transform parent)
        {
            var model = Resources.Load<GameObject>("Claro/RastroDeLaTrampa");
            if (!model) return;

            Vector3 origin = new Vector3(.73f, .016f, 2.62f);
            Vector3 sample = origin + new Vector3(2.20f, 1.08f, 0f);
            if (Physics.Raycast(sample, Vector3.down, out RaycastHit ground, 1.6f, 1, QueryTriggerInteraction.Ignore))
                origin.y = ground.point.y + .012f;

            trailClue = Instantiate(model, origin, Quaternion.identity, parent).transform;
            trailClue.name = "Primer claro · Rastro de la trampa";
            trailClue.localScale = new Vector3(.91f, .93f, .81f);
            foreach (Renderer part in trailClue.GetComponentsInChildren<Renderer>())
                part.sharedMaterial = surface;

            Transform oldNet = Find(trailClue, "Red_recogida");
            if (oldNet) oldNet.gameObject.SetActive(false);

            AddFill(trailClue, "Reflejo sobre la tierra removida", new Vector3(1.65f, 1.38f, -.19f), 1.47f, 3.25f);
            AddFill(trailClue, "Recorte de las marcas antiguas", new Vector3(3.77f, 1.64f, -.58f), 1.13f, 3.55f);

            foreach (MeshFilter mesh in trailClue.GetComponentsInChildren<MeshFilter>())
            {
                if (mesh.name == "Loma_del_rastro_Malla" || mesh.name == "Raíces y tronco del primer claro")
                    mesh.gameObject.AddComponent<MeshCollider>().sharedMesh = mesh.sharedMesh;
            }
        }

        internal static void PlaceExitMarker(Transform parent, Vector3 position, Material surface)
        {
            var model = Resources.Load<GameObject>("Claro/TroncoMarcado");
            if (!model) return;

            if (Physics.Raycast(position + Vector3.up * 2.4f, Vector3.down, out RaycastHit ground,
                4f, 1, QueryTriggerInteraction.Ignore))
                position.y = ground.point.y;
            Transform tree = new GameObject("Salida del segundo claro · Marca de servicio").transform;
            tree.SetParent(parent, false);
            tree.SetPositionAndRotation(position, Quaternion.Euler(0f, 7f, 0f));
            Instantiate(model, tree, false);
            foreach (Renderer part in tree.GetComponentsInChildren<Renderer>())
                part.sharedMaterial = surface;
            BoxCollider stem = tree.gameObject.AddComponent<BoxCollider>();
            stem.center = new Vector3(0f, 1.08f, .01f);
            stem.size = new Vector3(.47f, 2.16f, .48f);

            ForestServicePlate.Place(tree, new Vector3(.01f, 1.31f, -.321f), Quaternion.Euler(-3f, -13f, -5f), 1.08f);
            AddFill(tree, "Reflejo tenue sobre el cuño", new Vector3(-.44f, 1.74f, -.97f), 1.32f, 2.85f);
        }

        static Light AddFill(Transform parent, string name, Vector3 point, float intensity, float range)
        {
            var holder = new GameObject(name);
            holder.transform.SetParent(parent, false);
            holder.transform.localPosition = point;
            Light light = holder.AddComponent<Light>();
            light.type = LightType.Point;
            light.color = new Color(.57f, .72f, .88f);
            light.range = range;
            light.intensity = intensity;
            light.shadows = LightShadows.None;
            return light;
        }

        void Play(AudioClip clip, Vector3 point)
        {
            sound.transform.position = point;
            sound.PlayOneShot(clip);
        }

        void OnDestroy()
        {
            if (surface) Destroy(surface);
            if (pushSound) Destroy(pushSound);
            if (releaseSound) Destroy(releaseSound);
        }

        static Transform Find(Transform root, string name) =>
            Array.Find(root.GetComponentsInChildren<Transform>(true), part => part.name == name);
    }
}
