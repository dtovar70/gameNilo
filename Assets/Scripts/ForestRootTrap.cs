using System;
using UnityEngine;
using static GameTwo.GameLanguage;

namespace GameTwo
{
    public sealed class ForestRootTrap : MonoBehaviour
    {
        enum State { Ready, Rolling, Released }

        static readonly Vector3 Place = new Vector3(7.08f, .021f, 0f);
        static readonly Vector3 NetRelease = new Vector3(0f, 1.83f, 0f);
        const float RollRadius = .309f;
        const float RetractionTime = .59f;
        ForestOpening forest;
        Transform set, net, counterweight, plate, trailClue;
        Rigidbody stone;
        Collider netBlocker, pressureZone;
        Vector3 start, netRest, weightRest, plateRest;
        Quaternion startRotation, plateRotation;
        Vector3 netScale, heldVelocity, heldSpin;
        AudioSource sound;
        AudioClip pushSound, releaseSound;
        Material surface;
        State state;
        bool physicsPaused;
        float elapsed;

        internal static ForestRootTrap Create(ForestOpening owner)
        {
            var model = Resources.Load<GameObject>("Claro/PasoDeRaices");
            if (!model) return null;
            Transform set = Instantiate(model, Place, Quaternion.identity, owner.transform).transform;
            set.name = "Claro · Paso de las raíces";
            Transform boulder = Find(set, "Piedra_Empujable");
            var puzzle = boulder.gameObject.AddComponent<ForestRootTrap>();
            puzzle.Configure(owner, set);
            return puzzle;
        }

        void Configure(ForestOpening owner, Transform scenery)
        {
            forest = owner;
            set = scenery;
            net = Find(set, "Trampa_Red");
            counterweight = Find(set, "Contrapeso_Animado");
            plate = Find(set, "Tablilla_Sensor");
            netRest = net.position;
            netScale = net.localScale;
            weightRest = counterweight.position;
            plateRest = plate.position;
            plateRotation = plate.rotation;
            start = transform.position;
            startRotation = transform.rotation;

            MeshFilter ramp = Find(set, "Pendiente_Malla").GetComponent<MeshFilter>();
            MeshCollider rampCollider = ramp.gameObject.AddComponent<MeshCollider>();
            rampCollider.sharedMesh = ramp.sharedMesh;
            // These caps follow the two bulky trunk bases at the throat of the path.
            Solid("Pie de la raíz cercana", new Vector3(4.36f, .68f, -1.68f),
                new Vector3(.94f, 1.62f, 1.34f));
            Solid("Pie de la raíz lejana", new Vector3(4.37f, 1.12f, 1.66f),
                new Vector3(.96f, 2.54f, 1.25f));
            netBlocker = Solid("Paso cerrado por la red", new Vector3(4.34f, 1.07f, .035f),
                new Vector3(.19f, 2.62f, 2.06f));
            pressureZone = Solid("Sensor de la tablilla", new Vector3(4.01f, .30f, .425f),
                new Vector3(.16f, .58f, .75f));
            pressureZone.isTrigger = true;

            SphereCollider shape = gameObject.AddComponent<SphereCollider>();
            shape.radius = RollRadius;
            Physics.IgnoreCollision(shape, netBlocker);
            stone = gameObject.AddComponent<Rigidbody>();
            stone.mass = 12f;
            stone.interpolation = RigidbodyInterpolation.Interpolate;
            stone.linearDamping = .11f;
            stone.angularDamping = .065f;
            stone.isKinematic = true;
            // Only the loose stone responds to the plate, independently of the player controller.
            surface = new Material(Resources.Load<Shader>("Claro/CortezaDelClaro"));
            foreach (Renderer part in set.GetComponentsInChildren<Renderer>())
                part.sharedMaterial = surface;

            AddFill(set, "Reflejo frío sobre la piedra", new Vector3(1.19f,1.44f,-1.17f), .84f, 3.35f);
            AddFill(set, "Recorte frío del paso", new Vector3(3.85f,1.72f,-1.24f), .61f, 4.10f);
            PlaceTrailClue(owner.transform);

            var listener = new GameObject("Cuerda y piedra");
            listener.transform.SetParent(set, false);
            sound = listener.AddComponent<AudioSource>();
            sound.playOnAwake = false;
            sound.spatialBlend = .82f;
            sound.minDistance = 1.55f;
            sound.maxDistance = 15f;
            sound.dopplerLevel = 0f;
            pushSound = LaundryAudio.Grain("Piedra contra tierra húmeda", .42f, 638, 375, .39f, 57);
            releaseSound = LaundryAudio.Grain("Red que se recoge", .65f, 721, 1580, .51f, 205);
        }

        internal string ActionLabel(Vector3 player) => CanPush(player)
            ? Localize("Empujar piedra", "Push stone")
            : null;

        internal void FrameCrossing(Vector3 player, ref Vector3 camera, ref Quaternion rotation)
        {
            if (trailClue)
            {
                float approach = Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(-1.24f, .98f, player.x));
                float pastClue = Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(2.85f, 5.55f, player.x));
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

            float intoPass = player.x - Place.x;
            float arrival = Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(3.04f, 4.83f, intoPass));
            float departure = Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(5.82f, 7.17f, intoPass));
            float shift = 3.32f * arrival * (1f - departure);
            if (shift <= .001f) return;
            Vector3 forward = rotation * Vector3.forward;
            float focusDistance = Mathf.Max(3f, Vector3.Dot(player - camera, forward));
            Vector3 focus = camera + forward * focusDistance;
            camera += Vector3.right * shift;
            rotation = Quaternion.LookRotation(focus - camera);
        }

        internal void Advance(Vector3 player, bool grounded, bool use, float dt)
        {
            if (dt <= 0f) return;
            if (use && grounded && CanPush(player))
            {
                elapsed = 0f;
                state = State.Rolling;
                stone.isKinematic = false;
                stone.collisionDetectionMode = CollisionDetectionMode.ContinuousDynamic;
                stone.linearVelocity = new Vector3(1.58f, 0f, 0f);
                Play(pushSound, start);
            }
            elapsed += dt;
            if (state == State.Rolling &&
                (elapsed > 5.4f || stone.position.y < Place.y - .52f || Mathf.Abs(stone.position.z - start.z) > 1.22f))
                ResetStone();
            if (state != State.Released || elapsed - dt >= RetractionTime) return;

            float lift = Mathf.SmoothStep(0f, 1f, Mathf.Clamp01(elapsed / RetractionTime));
            net.position = netRest + NetRelease * lift;
            net.localScale = new Vector3(netScale.x, netScale.y * Mathf.Lerp(1f, .22f, lift), netScale.z);
            counterweight.position = weightRest - Vector3.up * (.78f * lift);
            plate.position = plateRest - Vector3.up * (.029f * lift);
            plate.rotation = Quaternion.AngleAxis(8f * lift, Vector3.forward) * plateRotation;
            if (lift >= .92f && netBlocker.enabled) netBlocker.enabled = false;
        }


        void FixedUpdate()
        {
            if (!forest || !stone || state == State.Ready) return;
            bool paused = !forest.CanAdvanceWorld;
            if (paused == physicsPaused) return;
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

        void OnTriggerEnter(Collider other)
        {
            if (other != pressureZone || state != State.Rolling) return;
            state = State.Released;
            elapsed = 0f;
            stone.linearDamping = 2.38f;
            stone.angularDamping = 1.05f;
            Play(releaseSound, plateRest);
        }

        bool CanPush(Vector3 player)
        {
            Vector3 from = player - start;
            return state == State.Ready && from.x > -1.07f && from.x < .27f && Mathf.Abs(from.y) < 1.1f &&
                new Vector2(from.x, from.z).sqrMagnitude < 1.12f * 1.12f;
        }

        void ResetStone()
        {
            state = State.Ready;
            elapsed = 0f;
            physicsPaused = false;
            stone.collisionDetectionMode = CollisionDetectionMode.Discrete;
            stone.isKinematic = true;
            stone.position = start;
            stone.rotation = startRotation;
        }

        Collider Solid(string name, Vector3 center, Vector3 size)
        {
            var holder = new GameObject(name);
            holder.transform.SetParent(set, false);
            holder.transform.SetPositionAndRotation(Place + center, Quaternion.identity);
            BoxCollider box = holder.AddComponent<BoxCollider>();
            box.size = size;
            return box;
        }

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

            AddFill(trailClue, "Reflejo sobre la tierra removida", new Vector3(1.65f, 1.38f, -.19f), 1.47f, 3.25f);
            AddFill(trailClue, "Recorte de la tablilla y la red", new Vector3(3.77f, 1.64f, -.58f), 1.13f, 3.55f);

            foreach (MeshFilter mesh in trailClue.GetComponentsInChildren<MeshFilter>())
            {
                if (mesh.name == "Loma_del_rastro_Malla" || mesh.name == "Raíces y tronco del primer claro")
                    mesh.gameObject.AddComponent<MeshCollider>().sharedMesh = mesh.sharedMesh;
            }
        }

        static void AddFill(Transform parent, string name, Vector3 point, float intensity, float range)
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
