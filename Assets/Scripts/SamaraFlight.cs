using UnityEngine;
using UnityEngine.Animations;
using UnityEngine.Playables;

namespace GameTwo
{
    public sealed class SamaraFlight : MonoBehaviour
    {
        [SerializeField] ForestOpening opening;
        [SerializeField] Camera view;
        [SerializeField] GameObject figure;
        [SerializeField] AnimationClip idle;
        [SerializeField] AnimationClip run;
        [SerializeField] float entrance = 67.6f;

        const float PeekTime = 1.07f;
        const float RunTime = 1.72f;
        static readonly Vector2 Cover = new Vector2(71.42f, 10.27f);
        static readonly Vector2 TrunkEdge = new Vector2(72.19f, 9.57f);
        static readonly Vector2 NearTurn = new Vector2(71.90f, 1.55f);
        static readonly Vector2 FarTurn = new Vector2(76.80f, 1.10f);
        static readonly Vector2 DarkTrees = new Vector2(78.30f, 10.90f);
        static readonly int FigureBaseY = Shader.PropertyToID("_FigureBaseY");
        static readonly int Visibility = Shader.PropertyToID("_DreamVisibility");
        static readonly int ForestShadow = Shader.PropertyToID("_ForestShadow");

        Transform samara, chest, head;
        Renderer[] surfaces;
        bool[] eyeSurfaces;
        MaterialPropertyBlock shade;
        PlayableGraph motion;
        AnimationMixerPlayable mixer;
        AnimationClipPlayable idlePose, runPose;
        float elapsed;
        bool started;
        internal bool Completed { get; private set; }

        void Start()
        {
            Prepare();
            // Evalúa las dos poses durante el prólogo para cargar sus curvas antes de la aparición.
            SamplePose(PeekTime + .24f, .24f / RunTime, 1f);
            Present(0f);
        }

        void LateUpdate()
        {
            if (!opening.CanAdvanceWorld) return;
            if (!started)
            {
                Vector3 player = opening.PlayerPosition;
                if (player.x < entrance + opening.RiverOffset || player.y < 7.4f) return;
                started = true;
            }

            elapsed = Mathf.Min(elapsed + Time.deltaTime, PeekTime + RunTime);
            Present(elapsed);
            if (elapsed >= PeekTime + RunTime)
            {
                Completed = true;
                samara.gameObject.SetActive(false);
                motion.Stop();
                enabled = false;
            }
        }

        void Prepare()
        {
            samara = Instantiate(figure, transform).transform;
            samara.name = "Samara detrás del tronco";
            var animator = samara.GetComponentInChildren<Animator>();
            animator.runtimeAnimatorController = null;
            animator.applyRootMotion = false;
            animator.cullingMode = AnimatorCullingMode.AlwaysAnimate;
            foreach (Transform bone in animator.GetComponentsInChildren<Transform>())
            {
                if (bone.name == "Pecho") chest = bone;
                if (bone.name == "Cabeza") head = bone;
            }

            shade = new MaterialPropertyBlock();
            surfaces = samara.GetComponentsInChildren<Renderer>();
            eyeSurfaces = System.Array.ConvertAll(surfaces, part => part.sharedMaterial.IsKeywordEnabled("_DREAM_EYES"));
            motion = PlayableGraph.Create("Huida de Samara");
            motion.SetTimeUpdateMode(DirectorUpdateMode.Manual);
            mixer = AnimationMixerPlayable.Create(motion, 2);
            idlePose = BindPose(idle, 0);
            runPose = BindPose(run, 1);
            var output = AnimationPlayableOutput.Create(motion, "Samara", animator);
            output.SetSourcePlayable(mixer);
            motion.Play();
        }

        AnimationClipPlayable BindPose(AnimationClip clip, int input)
        {
            var pose = AnimationClipPlayable.Create(motion, clip);
            pose.SetApplyFootIK(false);
            pose.SetSpeed(0);
            motion.Connect(pose, 0, mixer, input);
            return pose;
        }

        void Present(float seconds)
        {
            float peek = Ease(.10f, .61f, seconds);
            float running = Mathf.Clamp01((seconds - PeekTime) / RunTime);
            float runBlend = Ease(0, .12f, running);
            float path = running * (1f - .20f * (1f - running) * (1f - running));
            Vector2 runPosition = Route(path);
            Vector2 place = running > 0f ? runPosition : Vector2.Lerp(Cover, TrunkEdge, peek);
            Vector3 origin = new Vector3(place.x + opening.RiverOffset, 8f, place.y);
            if (Physics.Raycast(origin + Vector3.up * 3f, Vector3.down, out RaycastHit ground,
                6f, 1, QueryTriggerInteraction.Ignore))
                origin.y = ground.point.y + .016f;

            Vector3 gaze = view.transform.position - origin;
            gaze.y = 0;
            Vector2 direction = Route(path + .006f) - Route(path - .006f);
            Quaternion lookout = Quaternion.LookRotation(gaze);
            Quaternion sprint = Quaternion.LookRotation(new Vector3(direction.x, 0f, direction.y));
            samara.SetPositionAndRotation(origin, Quaternion.Slerp(lookout, sprint, Ease(0, .22f, running)));

            SamplePose(seconds, running, runBlend);

            float lean = peek * (1f - runBlend);
            if (chest) chest.rotation = Quaternion.AngleAxis(-12f * lean, Vector3.forward) * chest.rotation;
            if (head) head.rotation = Quaternion.AngleAxis(5f * lean, Vector3.forward) * head.rotation;

            float visibility = Ease(.12f, .60f, seconds) * (1f - Ease(.52f, .98f, running));
            float eyes = visibility * Ease(.03f, .57f, Vector3.Dot(gaze.normalized, samara.forward));
            shade.SetFloat(FigureBaseY, origin.y);
            shade.SetFloat(ForestShadow, 1f);
            for (int i = 0; i < surfaces.Length; i++)
            {
                shade.SetFloat(Visibility, eyeSurfaces[i] ? eyes : visibility);
                surfaces[i].SetPropertyBlock(shade);
            }
        }

        void SamplePose(float seconds, float running, float blend)
        {
            idlePose.SetTime(.44f + .35f * seconds);
            runPose.SetTime(Mathf.Repeat(.16f + running * RunTime * 1.85f, run.length));
            mixer.SetInputWeight(0, 1f - blend);
            mixer.SetInputWeight(1, blend);
            motion.Evaluate(0f);
        }

        static Vector2 Route(float progress)
        {
            float t = Mathf.Clamp01(progress);
            float s = 1f - t;
            return (s * s * s) * TrunkEdge + (3f * s * s * t) * NearTurn
                + (3f * s * t * t) * FarTurn + (t * t * t) * DarkTrees;
        }

        static float Ease(float start, float end, float t) =>
            Mathf.SmoothStep(0, 1, Mathf.InverseLerp(start, end, t));

        void OnDestroy()
        {
            if (motion.IsValid()) motion.Destroy();
        }
    }
}
