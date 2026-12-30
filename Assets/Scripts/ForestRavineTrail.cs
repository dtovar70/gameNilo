using UnityEngine;
using UnityEngine.Rendering;
using static GameTwo.GameLanguage;

namespace GameTwo
{
    internal sealed class ForestRavineTrail : MonoBehaviour
    {
        internal const float WestShift = -22f;
        internal const float RiverShift = 31f;
        const float Ledge = -23f;
        const float LedgeHeight = 1.79f;
        const float CrateWidth = 1.102f;
        const float CrateHeight = .907f;
        const float CrateDepth = .966f;
        const float PushSpeed = 1.12f;
        static readonly Vector3 StartCrate = new Vector3(-28.96f, .159f, 2.33f);
        static readonly Vector3 FirstTakeoff = new Vector3(-26.24f + WestShift, .14f, -.15f);
        static readonly Vector3 SecondTakeoff = new Vector3(-21.98f + WestShift, .15f, -.15f);

        Rigidbody crate;
        Material soil, rock, grass, bark, wood, iron, haze;
        PhysicsMaterial crateContact;
        Vector3 pushDirection;
        internal bool Gripped { get; private set; }
        internal Collider CrateCollider => crate.GetComponent<BoxCollider>();
        internal float WakeShift { get; private set; } = WestShift;

        internal static ForestRavineTrail Create(Transform forest)
        {
            var routeAsset = Resources.Load<GameObject>("Claro/RepisasDelBosque");
            var crateAsset = Resources.Load<GameObject>("Claro/CajaDelBosque");
            if (!routeAsset || !crateAsset) return null;

            var section = new GameObject("Senda · Dos saltos y caja de la repisa");
            section.transform.SetParent(forest, true);
            var lesson = section.AddComponent<ForestRavineTrail>();
            lesson.Configure(routeAsset, crateAsset);
            return lesson;
        }

        void Configure(GameObject routeAsset, GameObject crateAsset)
        {
            var forestShader = Shader.Find("Game 2/Bosque");
            soil = new Material(forestShader);
            soil.EnableKeyword("FOREST_GROUND");
            soil.SetFloat("_Ground", .76f);
            soil.SetFloat("_LeafLight", .15f);
            rock = new Material(forestShader);
            rock.EnableKeyword("FOREST_ROCK");
            rock.SetFloat("_Cull", (float)CullMode.Off);
            grass = new Material(forestShader);
            grass.SetFloat("_Cull", (float)CullMode.Off);
            grass.SetFloat("_LeafLight", .25f);
            grass.SetFloat("_Wind", .57f);
            bark = new Material(forestShader);
            bark.EnableKeyword("FOREST_BARK");
            bark.SetFloat("_Bark", .68f);
            wood = new Material(bark);
            wood.SetFloat("_Bark", .87f);
            iron = new Material(Resources.Load<Shader>("Claro/CortezaDelClaro"));
            haze = new Material(Shader.Find("Game 2/Bruma del bosque"));
            haze.SetColor("_Color", new Color(.038f, .091f, .129f, .36f));

            var route = Instantiate(routeAsset, transform);
            route.name = "Bosque profundo · Grietas y rellano";
            if (route.transform.Find("Suelo · Antes de las grietas")) WakeShift = -40f;
            var bank = GameObject.Find("Barranco del bosque").transform;
            var terrain = bank.Find("Relieve · Riberas y barranco");
            var adjusted = route.transform.Find("Relieve readaptado").GetComponent<MeshFilter>();
            terrain.GetComponent<MeshFilter>().sharedMesh = adjusted.sharedMesh;
            terrain.GetComponent<MeshCollider>().sharedMesh = adjusted.sharedMesh;
            adjusted.gameObject.SetActive(false);
            Vector3 originalTerrainPosition = terrain.position;
            bank.position += Vector3.right * RiverShift;
            // The exported terrain already spans both sides of the inserted path.
            terrain.position = originalTerrainPosition;
            ExtendWakeForest();

            foreach (MeshRenderer part in route.GetComponentsInChildren<MeshRenderer>())
            {
                if (part.name.StartsWith("Bruma"))
                {
                    part.sharedMaterial = haze;
                    part.shadowCastingMode = ShadowCastingMode.Off;
                }
                else if (part.name.StartsWith("Briznas") || part.name.StartsWith("Follaje"))
                {
                    part.sharedMaterial = grass;
                    part.shadowCastingMode = ShadowCastingMode.Off;
                }
                else if (part.name.StartsWith("Raíces"))
                    part.sharedMaterial = bark;
                else if (part.name.StartsWith("Pared") || part.name.StartsWith("Piedras"))
                    part.sharedMaterial = rock;
                else
                {
                    part.sharedMaterial = soil;
                    if (part.name.StartsWith("Musgo") || part.name.StartsWith("Suelo"))
                        part.gameObject.AddComponent<MeshCollider>().sharedMesh = part.GetComponent<MeshFilter>().sharedMesh;
                }
            }

            var wall = new GameObject("Colisión · Frente del desnivel");
            wall.transform.SetParent(transform, false);
            var wallCollider = wall.AddComponent<BoxCollider>();
            wallCollider.center = new Vector3(Ledge + .51f, .80f, .95f);
            wallCollider.size = new Vector3(1.02f, LedgeHeight + .19f, 8.02f);

            var cargo = Instantiate(crateAsset, StartCrate, Quaternion.identity, transform);
            cargo.name = "Caja empujable";
            foreach (MeshRenderer part in cargo.GetComponentsInChildren<MeshRenderer>())
                part.sharedMaterial = part.name == "Herrajes oxidados" ? iron : part.name == "Barro con musgo" ? soil : wood;

            crateContact = new PhysicsMaterial("Contacto de la caja con el suelo")
            {
                dynamicFriction = .26f, staticFriction = .34f, frictionCombine = PhysicsMaterialCombine.Minimum
            };
            var shape = cargo.AddComponent<BoxCollider>();
            shape.center = Vector3.up * (CrateHeight * .5f);
            shape.size = new Vector3(CrateWidth, CrateHeight, CrateDepth);
            shape.sharedMaterial = crateContact;
            crate = cargo.AddComponent<Rigidbody>();
            crate.mass = 22f;
            crate.collisionDetectionMode = CollisionDetectionMode.ContinuousDynamic;
            crate.interpolation = RigidbodyInterpolation.Interpolate;
            crate.constraints = RigidbodyConstraints.FreezeRotation;

            AddLight("Reflejo · Primera llegada", new Vector3(-23.56f + WestShift, .94f, .62f), .64f, 2.35f);
            AddLight("Reflejo · Segunda llegada", new Vector3(-19.31f + WestShift, 1.04f, .35f), .56f, 2.15f);
            AddLight("Reflejo · Raíces del árbol grande", new Vector3(-48.03f, 1.44f, 3.66f), .51f, 3.62f);
            AddLight("Reflejo · Salida sobre el musgo", new Vector3(-22.55f, 2.86f, -.40f), 1.04f, 3.66f);
            AddLight("Reflejo · Estratos de la repisa", new Vector3(-23.62f, 1.26f, -2.39f), .61f, 3.18f);
        }

        void ExtendWakeForest()
        {
            Vector3 offset = Vector3.right * WakeShift;
            var oldEdge = transform.parent.Find("Límite oeste");
            if (oldEdge) oldEdge.position += offset;
            var west = GameObject.Find("Senda oeste · Antes del despertar");
            var openingGrass = GameObject.Find("Grama del despertar");
            if (west)
            {
                GameObject copy = Instantiate(west, west.transform.position + offset, west.transform.rotation, transform);
                copy.name = "Senda oeste · Nueva llegada de Nilo";
                foreach (Transform piece in copy.transform)
                    if (piece.name.StartsWith("Troncos") || piece.name.StartsWith("Árboles") || piece.name.StartsWith("Ramas"))
                        piece.position -= Vector3.right * 1.24f;
                west.SetActive(false);
            }
            if (openingGrass)
            {
                Instantiate(openingGrass, openingGrass.transform.position + offset,
                    openingGrass.transform.rotation, transform).name = "Grama · Al despertar de Nilo";
                openingGrass.SetActive(false);
            }
            Physics.SyncTransforms();
        }

        void AddLight(string title, Vector3 position, float brightness, float range)
        {
            var point = new GameObject(title).AddComponent<Light>();
            point.transform.SetParent(transform, false);
            point.transform.position = position;
            point.color = new Color(.72f, .83f, .96f);
            point.intensity = brightness;
            point.range = range;
            point.shadows = LightShadows.None;
        }

        internal bool Recover(Vector3 position, out Vector3 safePosition)
        {
            safePosition = position.x < -23.10f + WestShift ? FirstTakeoff : SecondTakeoff;
            return position.y < -2.25f && position.x > -27f + WestShift && position.x < -18.8f + WestShift;
        }

        internal void Frame(Vector3 player, ref Vector3 position, ref Quaternion rotation)
        {
            float x = player.x - WestShift;
            float blend = Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(-28.1f, -26.1f, x)) *
                (1f - Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(-19.45f, -17.25f, x)));
            if (blend <= 0f) return;

            var crossView = new Vector3(player.x + .82f, 2.85f, -9.65f);
            var focus = new Vector3(player.x + 1.54f, .42f, .16f);
            position = Vector3.Lerp(position, crossView, blend);
            rotation = Quaternion.Slerp(rotation, Quaternion.LookRotation(focus - crossView), blend);
        }

        bool FindPushFace(LaundryDoll doll, out Vector3 inward)
        {
            Vector3 offset = doll.Position - crate.position;
            float x = Mathf.Abs(offset.x) / CrateWidth;
            float z = Mathf.Abs(offset.z) / CrateDepth;
            bool alongX = x >= z;
            inward = alongX ? Vector3.left * Mathf.Sign(offset.x) : Vector3.back * Mathf.Sign(offset.z);
            float reach = alongX ? Mathf.Abs(offset.x) - CrateWidth * .5f : Mathf.Abs(offset.z) - CrateDepth * .5f;
            float across = alongX ? Mathf.Abs(offset.z) : Mathf.Abs(offset.x);
            float faceWidth = alongX ? CrateDepth : CrateWidth;
            return doll.Grounded && reach >= .08f && reach < .81f && across < faceWidth * .5f + .26f &&
                Mathf.Abs(offset.y) < .36f;
        }

        internal string ActionLabel(LaundryDoll doll)
        {
            if (Gripped) return Localize("Soltar caja", "Let go of the crate");
            return FindPushFace(doll, out _) ? Localize("Empujar caja", "Push the crate") : null;
        }

        internal void TryGrip(LaundryDoll doll)
        {
            if (FindPushFace(doll, out pushDirection)) Gripped = true;
        }

        internal void Push(LaundryDoll doll, Vector2 input, bool release, float delta)
        {
            if (release)
            {
                Stop(doll);
                return;
            }
            var at = crate.position;
            float half = pushDirection.x != 0f ? CrateWidth * .5f : CrateDepth * .5f;
            Vector3 stance = at - pushDirection * (half + .27f);
            Vector3 distance = doll.Position - stance;
            distance.y = 0f;
            Vector3 intent = new Vector3(input.x, 0f, input.y);
            float request = Vector3.Dot(intent, pushDirection);
            float remaining = DistanceAvailable(at);
            float speed = distance.sqrMagnitude < .030f && request > .12f
                ? Mathf.Clamp(remaining / Mathf.Max(delta, Time.fixedDeltaTime), 0f, PushSpeed) : 0f;
            var brace = at + pushDirection * (.265f - half) + Vector3.up * .38f;
            doll.PushCrate(stance + pushDirection * (speed * delta), brace, pushDirection, 1.70f, delta);
            crate.linearVelocity = pushDirection * speed + Vector3.up * crate.linearVelocity.y;
        }

        float DistanceAvailable(Vector3 at)
        {
            if (pushDirection.x > 0f) return Ledge - CrateWidth * .5f - .022f - at.x;
            if (pushDirection.x < 0f) return at.x - (-39.60f);
            return pushDirection.z > 0f ? 3.06f - at.z : at.z - (-1.43f);
        }

        internal void Stop(LaundryDoll doll)
        {
            if (!Gripped) return;
            Gripped = false;
            crate.linearVelocity = new Vector3(0f, crate.linearVelocity.y, 0f);
            doll.EndBracedPush();
        }

        void OnDestroy()
        {
            Destroy(soil);
            Destroy(rock);
            Destroy(grass);
            Destroy(bark);
            Destroy(wood);
            Destroy(iron);
            Destroy(haze);
            Destroy(crateContact);
        }
    }
}
