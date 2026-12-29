using System;
using UnityEngine;
using Object = UnityEngine.Object;

namespace GameTwo
{
    internal sealed class ForestRabbitLesson : IDisposable
    {
        const float CueX = -7.08f;
        const float RunStart = .12f;
        const float RunSpeed = 8.4f;
        const float RunBend = -.58f;
        static readonly int Visibility = Shader.PropertyToID("_Visibility");
        static readonly Vector3 Entrance = new Vector3(-9.18f, 0f, 4.82f);
        static readonly Vector3 Bed = new Vector3(-.47f, 0f, 1.47f);
        static readonly float RunEnd = RunStart + Vector3.Distance(Entrance, Bed) / RunSpeed;
        readonly TrapCapture trap;
        readonly Transform rabbit, pose;
        readonly Vector3 finish;
        readonly Material scenery, pelage, eyes;
        readonly Renderer[] coat;
        readonly MaterialPropertyBlock coatProperties = new MaterialPropertyBlock();
        readonly AudioSource audio;
        readonly AudioClip springSound;
        readonly Light passingLight;
        bool started;
        float elapsed;

        internal static ForestRabbitLesson Create(ForestOpening forest, LaundryDoll player, Mesh leafMesh, Material leaves)
        {
            var animal = Resources.Load<GameObject>("Conejo/Conejo-del-bosque");
            var net = Resources.Load<GameObject>("Claro/RedDeCaptura");
            if (!animal || !net) return null;
            return new ForestRabbitLesson(forest, player, leafMesh, leaves, animal, net);
        }

        ForestRabbitLesson(ForestOpening forest, LaundryDoll player, Mesh leafMesh, Material leaves,
            GameObject rabbitAsset, GameObject trapAsset)
        {
            finish = WithGround(Bed);
            var scene = new GameObject("Claro · Huida y captura del conejo").transform;
            scene.SetParent(forest.transform, false);
            Transform net = Object.Instantiate(trapAsset, finish, Quaternion.identity, scene).transform;
            net.name = "Red furtiva bajo las hojas";
            net.localScale = Vector3.one * .85f;
            net.Find("Rodada").gameObject.SetActive(false);
            scenery = new Material(Resources.Load<Shader>("Claro/CortezaDelClaro"));
            foreach (Renderer part in net.GetComponentsInChildren<Renderer>())
                part.sharedMaterial = scenery;

            audio = net.gameObject.AddComponent<AudioSource>();
            audio.playOnAwake = false;
            audio.spatialBlend = .83f;
            audio.minDistance = 1.6f;
            audio.maxDistance = 13f;
            springSound = LaundryAudio.Grain("Hojas y cuerda del conejo", .45f, 694, 1830, .39f, 89);
            trap = net.gameObject.AddComponent<TrapCapture>();
            trap.Configure(forest, player, net, finish, leafMesh, leaves, _ => audio.PlayOneShot(springSound), staged: true);

            var holder = new GameObject("Conejo · carrera provisional");
            rabbit = holder.transform;
            rabbit.SetParent(scene, false);
            pose = new GameObject("Impulso de los saltos").transform;
            pose.SetParent(rabbit, false);
            var animal = Object.Instantiate(rabbitAsset, pose, false);
            animal.transform.localScale = Vector3.one * 1.25f;
            var shader = Resources.Load<Shader>("Conejo/PelajeDeBosque");
            pelage = new Material(shader);
            eyes = new Material(shader);
            eyes.SetFloat("_Smoothness", .53f);
            coat = animal.GetComponentsInChildren<Renderer>();
            foreach (Renderer part in coat)
                part.sharedMaterial = part.name.StartsWith("Ojo", StringComparison.Ordinal) ? eyes : pelage;
            var visible = new GameObject("Reflejo tenue del conejo");
            visible.transform.SetParent(rabbit, false);
            visible.transform.localPosition = new Vector3(-.09f, .65f, -.55f);
            passingLight = visible.AddComponent<Light>();
            passingLight.color = new Color(.67f, .78f, .93f);
            passingLight.range = 1.33f;
            passingLight.shadows = LightShadows.None;
            passingLight.intensity = 0f;
            holder.SetActive(false);
        }

        internal void Advance(Vector3 player, float delta)
        {
            if (!started)
            {
                if (player.x < CueX) return;
                started = true;
            }
            elapsed += delta;
            if (elapsed < RunStart) return;

            if (trap.Armed)
            {
                float progress = Mathf.InverseLerp(RunStart, RunEnd, elapsed);
                StepRun(progress);
                if (!rabbit.gameObject.activeSelf) rabbit.gameObject.SetActive(true);
                if (progress >= 1f)
                {
                    pose.localPosition = Vector3.zero;
                    pose.localRotation = Quaternion.identity;
                    pose.localScale = Vector3.one;
                    trap.CatchStaged(rabbit, .125f);
                }
            }
            else
            {
                float settling = 1f - Ease(RunEnd + .18f, RunEnd + 1.32f, elapsed);
                passingLight.intensity = .31f * settling;
                pose.localRotation = Quaternion.AngleAxis(
                    Mathf.Sin((elapsed - RunEnd) * 17f) * 6f * settling, Vector3.forward);
            }
            trap.Advance(delta);
        }

        void StepRun(float progress)
        {
            float curve = progress * Mathf.PI;
            Vector3 path = Vector3.Lerp(Entrance, Bed, progress) + Vector3.forward * (Mathf.Sin(curve) * RunBend);
            Vector3 direction = Bed - Entrance + Vector3.forward * (Mathf.Cos(curve) * RunBend * Mathf.PI);
            rabbit.SetPositionAndRotation(WithGround(path), Quaternion.LookRotation(direction));
            float intoClearing = Ease(.035f, .42f, progress);
            coatProperties.SetFloat(Visibility, Mathf.Lerp(.10f, 1f, intoClearing));
            foreach (Renderer part in coat) part.SetPropertyBlock(coatProperties);
            passingLight.intensity = .31f * intoClearing;

            float phase = Mathf.Repeat((elapsed - RunStart) * 4.25f, 1f);
            float landing = 1f - Ease(.84f, 1f, progress);
            float arc = Mathf.Sin(phase * Mathf.PI) * landing;
            pose.localPosition = Vector3.up * (.123f * arc);
            pose.localScale = new Vector3(1f, 1f - .085f * landing + .15f * arc, 1f + .095f * arc);
            pose.localRotation = Quaternion.AngleAxis(
                Mathf.Sin(phase * Mathf.PI * 2f) * -11f * landing, Vector3.right);
        }

        internal void Frame(Vector3 player, ref Vector3 camera, ref Quaternion rotation)
        {
            float attention = Ease(.03f, .43f, elapsed) * (1f - Ease(RunEnd + 1.67f, RunEnd + 3.28f, elapsed)) *
                (1f - Ease(1.95f, 3.56f, player.x));
            if (attention <= 0f) return;
            Vector3 forward = rotation * Vector3.forward;
            Vector3 focus = camera + forward * Mathf.Max(3f, Vector3.Dot(player - camera, forward));
            float lift = Ease(RunEnd, RunEnd + 1.31f, elapsed);
            Vector3 sceneFocus = finish + new Vector3(Mathf.Lerp(-2.14f, -.91f, lift), Mathf.Lerp(.60f, 1.47f, lift), -.21f);
            camera += new Vector3(.55f, .43f, -.62f) * attention;
            rotation = Quaternion.LookRotation(Vector3.Lerp(focus, sceneFocus, .67f * attention) - camera);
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
            Object.Destroy(scenery);
            Object.Destroy(pelage);
            Object.Destroy(eyes);
            Object.Destroy(springSound);
        }
    }
}
