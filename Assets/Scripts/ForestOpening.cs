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
        [SerializeField] AnimationClip wakeClip;
        [SerializeField] Texture2D sleepingFace;
        [SerializeField] GameObject dreamFigure;
        [SerializeField] bool simulateMobile;

        static readonly Vector3 Start = new Vector3(0f, .08f, -.15f);
        LaundryDoll doll;
        LaundryHud hud;
        ForestLeaves leaves;
        ForestPrologue prologue;
        Vector2 cameraOffset, cameraVelocity;
        Vector3 lightOffset;
        bool paused;
        bool reloading;
        ShadowQuality previousShadows;
        int previousFrameRate;

        void Awake()
        {
            doll = new LaundryDoll(transform, wakeClip, sleepingFace);
            doll.Teleport(Start);
            if (playerLight) lightOffset = playerLight.transform.position - new Vector3(Start.x, 0f, Start.z);
            hud = new LaundryHud(Application.isMobilePlatform || simulateMobile);
            leaves = new ForestLeaves(transform, leafMesh, leafMaterial);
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
        }

        void Update()
        {
            if (reloading) return;
            bool canReplay = wakeClip && dreamFigure;
            hud.Read(paused, false, canReplay, prologue == null);
            if (hud.Replay)
            {
                ReplayOpening();
                return;
            }
            if (hud.Pause || (paused && hud.Action))
            {
                paused = !paused;
                hud.Clear();
                return;
            }
            if (paused) return;
            if (prologue != null)
            {
                leaves.Advance(doll.Position, Time.deltaTime);
                if (prologue.Advance(Time.deltaTime))
                {
                    prologue.Dispose();
                    prologue = null;
                }
                return;
            }
            Advance(hud.Motion, hud.Jump, hud.Quiet, hud.Run, Time.deltaTime);
        }

        void ReplayOpening()
        {
            int index = gameObject.scene.buildIndex;
            if (reloading || index < 0) return;
            reloading = SceneManager.LoadSceneAsync(index, LoadSceneMode.Single) != null;
        }

        void Advance(Vector2 input, bool jump, bool quiet, bool run, float delta)
        {
            doll.Move(input, jump, quiet, run, false, delta);
            if (doll.Position.y < -4f) doll.Teleport(Start);
            Vector3 position = doll.Position;
            // Keep the pool on the ground when Nilo jumps.
            if (playerLight) playerLight.transform.position = new Vector3(position.x, 0f, position.z) + lightOffset;
            leaves.Advance(position, delta);
            Vector3 travel = position - Start;
            Vector2 target = new Vector2(Mathf.Max(0f, travel.x - .40f), travel.z * .38f);
            Vector2 offset = Vector2.SmoothDamp(cameraOffset, target, ref cameraVelocity, .48f,
                Mathf.Infinity, delta);
            Vector2 change = offset - cameraOffset;
            view.transform.position += new Vector3(change.x, 0f, change.y);
            cameraOffset = offset;
        }

        void OnGUI()
        {
            prologue?.DrawFade();
            if (prologue == null || paused) hud?.DrawExploration(paused, wakeClip && dreamFigure);
        }

        void OnDestroy()
        {
            prologue?.Dispose();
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

        readonly Leaf[] pool = new Leaf[24];
        readonly System.Random random = new System.Random(1327);
        float next = .65f;

        public ForestLeaves(Transform parent, Mesh mesh, Material material)
        {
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

        public void Advance(Vector3 player, float delta)
        {
            next -= delta;
            if (next <= 0f)
            {
                Spawn(new Vector3(player.x + Range(-2.8f, 5.1f), Range(2.7f, 4.6f), Range(-1.55f, 6.2f)));
                next = Range(.74f, 1.22f);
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
                if (point.y < 1.4f && Physics.Raycast(new Vector3(point.x, 1.45f, point.z), Vector3.down,
                    out RaycastHit hit, 2.1f, 1, QueryTriggerInteraction.Ignore) && point.y <= hit.point.y + .021f)
                {
                    leaf.Landed = delta;
                    leaf.Body.SetPositionAndRotation(hit.point + hit.normal * .018f,
                        Quaternion.FromToRotation(Vector3.up, hit.normal) * Quaternion.Euler(0f, wave * 32f, 0f));
                }
                else if (point.y < -2f) leaf.Body.gameObject.SetActive(false);
                else leaf.Body.SetPositionAndRotation(point, Quaternion.Euler(39f * Mathf.Sin(wave),
                    wave * 38f, 45f * Mathf.Cos(wave * .77f)));
            }
        }
    }
}
