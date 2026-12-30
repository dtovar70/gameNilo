using System;
using System.IO;
using UnityEngine;
using UnityEngine.Animations;
using UnityEngine.Playables;

namespace GameTwo
{
    internal sealed class RabbitRescueMotion
    {
        internal struct NetPose
        {
            public Quaternion swing;
            public float tension, left, right, vibration, opening, close, lift, flutter;

            internal static NetPose Blend(NetPose a, NetPose b, float t) => new NetPose
            {
                swing = Quaternion.Slerp(a.swing, b.swing, t),
                tension = Mathf.Lerp(a.tension, b.tension, t),
                left = Mathf.Lerp(a.left, b.left, t), right = Mathf.Lerp(a.right, b.right, t),
                vibration = Mathf.Lerp(a.vibration, b.vibration, t), opening = Mathf.Lerp(a.opening, b.opening, t),
                close = Mathf.Lerp(a.close,b.close,t), lift = Mathf.Lerp(a.lift,b.lift,t), flutter = Mathf.Lerp(a.flutter,b.flutter,t)
            };
        }

        internal struct FallPose
        {
            public Vector3 point;
            public Quaternion turn;
        }

        readonly int fps, impactFrame, loosenFrame;
        internal readonly Vector3 anchor, nest;
        readonly NetPose[] struggle, opening, capture, wind;
        readonly FallPose[] fall;

        internal static RabbitRescueMotion Read(byte[] rescueBytes, byte[] captureBytes, byte[] windBytes)
        {
            using var stream = new MemoryStream(rescueBytes, false);
            using var reader = new BinaryReader(stream);
            using var captureStream = new MemoryStream(captureBytes, false);
            using var captureReader = new BinaryReader(captureStream);
            using var windStream = new MemoryStream(windBytes, false);
            using var windReader = new BinaryReader(windStream);
            return new RabbitRescueMotion(reader, captureReader, windReader);
        }

        RabbitRescueMotion(BinaryReader reader, BinaryReader captureReader, BinaryReader windReader)
        {
            if (reader.ReadInt32() != 1) throw new InvalidDataException("Versión del movimiento de rescate desconocida.");
            fps = reader.ReadInt32();
            impactFrame = reader.ReadInt32();
            loosenFrame = reader.ReadInt32();
            anchor = Point(reader);
            nest = Point(reader);
            struggle = ReadNet(reader);
            opening = ReadNet(reader);
            fall = new FallPose[reader.ReadInt32()];
            for (int i = 0; i < fall.Length; i++)
                fall[i] = new FallPose { point = Point(reader), turn = Rotation(reader) };

            if (captureReader.ReadInt32() != 1 || captureReader.ReadInt32() != fps)
                throw new InvalidDataException("Versión del movimiento de captura desconocida.");
            capture = new NetPose[captureReader.ReadInt32()];
            for (int i = 0; i < capture.Length; i++)
                capture[i] = new NetPose
                {
                    swing = Rotation(captureReader),
                    close = captureReader.ReadSingle(),
                    lift = captureReader.ReadSingle(),
                    vibration = captureReader.ReadSingle()
                };

            if (windReader.ReadInt32() != 1 || windReader.ReadInt32() != fps)
                throw new InvalidDataException("Versión del movimiento de viento desconocida.");
            wind = new NetPose[windReader.ReadInt32()];
            for (int i = 0; i < wind.Length; i++)
                wind[i] = new NetPose { swing = Rotation(windReader), flutter = windReader.ReadSingle() };
        }

        static NetPose[] ReadNet(BinaryReader reader)
        {
            var poses = new NetPose[reader.ReadInt32()];
            for (int i = 0; i < poses.Length; i++)
                poses[i] = new NetPose
                {
                    swing = Rotation(reader),
                    tension = reader.ReadSingle(),
                    left = reader.ReadSingle(),
                    right = reader.ReadSingle(),
                    vibration = reader.ReadSingle(),
                    opening = reader.ReadSingle()
                };
            return poses;
        }

        static Vector3 Point(BinaryReader reader) =>
            new Vector3(reader.ReadSingle(), reader.ReadSingle(), reader.ReadSingle());

        static Quaternion Rotation(BinaryReader reader) =>
            new Quaternion(reader.ReadSingle(), reader.ReadSingle(), reader.ReadSingle(), reader.ReadSingle());

        internal float ImpactTime => (impactFrame - 1f) / fps;
        internal float LoosenTime => (loosenFrame - 1f) / fps;
        internal float FallTime => (fall.Length - 1f) / fps;
        internal float CaptureTime => (capture.Length - 1f) / fps;

        internal NetPose Capture(float seconds) => SampleNet(capture, seconds * fps);
        internal NetPose Wind(float seconds) => SampleNet(wind, Mathf.Repeat(seconds * fps, wind.Length - 1f));
        internal NetPose Struggle(float seconds) => SampleNet(struggle, Mathf.Repeat(seconds * fps, struggle.Length - 1f));
        internal NetPose Opening(float seconds) => SampleNet(opening, seconds * fps);

        internal FallPose Fall(float seconds)
        {
            Frame(fall.Length, seconds * fps, out int first, out float mix);
            return new FallPose
            {
                point = Vector3.Lerp(fall[first].point, fall[first + 1].point, mix),
                turn = Quaternion.Slerp(fall[first].turn, fall[first + 1].turn, mix)
            };
        }

        static NetPose SampleNet(NetPose[] frames, float time)
        {
            Frame(frames.Length, time, out int first, out float mix);
            return NetPose.Blend(frames[first], frames[first + 1], mix);
        }

        static void Frame(int count, float time, out int first, out float mix)
        {
            time = Mathf.Clamp(time, 0f, count - 1f);
            first = Mathf.Min((int)time, count - 2);
            mix = time - first;
        }
    }

    internal sealed class RabbitAnimation : IDisposable
    {
        internal enum Move { Run, Trapped, Fall, Thank, Attentive, Flee }

        internal const string AssetPath = "Conejo/ConejoAnimado";
        static readonly string[] Names = { "Conejo_Correr", "Conejo_Atrapado", "Conejo_Caida_TrampaRota", "Conejo_Agradecer",
            "Conejo_Atento", "Conejo_Huir" };
        readonly PlayableGraph graph;
        readonly AnimationMixerPlayable mixer;
        readonly AnimationClipPlayable[] motions = new AnimationClipPlayable[Names.Length];

        internal RabbitAnimation(GameObject actor)
        {
            var imported = Resources.LoadAll<AnimationClip>(AssetPath);
            var animator = actor.GetComponent<Animator>();
            if (!animator) animator = actor.AddComponent<Animator>();
            animator.applyRootMotion = false;
            animator.cullingMode = AnimatorCullingMode.AlwaysAnimate;
            graph = PlayableGraph.Create("Acciones del conejo");
            graph.SetTimeUpdateMode(DirectorUpdateMode.Manual);
            mixer = AnimationMixerPlayable.Create(graph, Names.Length);
            for (int i = 0; i < Names.Length; i++)
            {
                var clip = Array.Find(imported, value => value.name == Names[i]);
                if (!clip)
                {
                    graph.Destroy();
                    throw new InvalidOperationException("Falta la acción del conejo " + Names[i]);
                }
                motions[i] = AnimationClipPlayable.Create(graph, clip);
                motions[i].SetApplyFootIK(false);
                motions[i].SetSpeed(0d);
                graph.Connect(motions[i], 0, mixer, i);
            }
            AnimationPlayableOutput.Create(graph, "Conejo", animator).SetSourcePlayable(mixer);
            graph.Play();
        }

        internal float Duration(Move move) => motions[(int)move].GetAnimationClip().length;

        internal void Sample(Move move, float time) => Blend(move, time, move, time, 1f);

        internal void Blend(Move from, float fromTime, Move to, float toTime, float weight)
        {
            for (int i = 0; i < motions.Length; i++)
            {
                float influence = i == (int)to ? weight : 0f;
                if (i == (int)from) influence += 1f - weight;
                mixer.SetInputWeight(i, influence);
                if (influence <= 0f) continue;
                var clip = motions[i].GetAnimationClip();
                float seconds = i == (int)to ? toTime : fromTime;
                bool loop = i <= (int)Move.Trapped || i == (int)Move.Attentive;
                motions[i].SetTime(loop ? Mathf.Repeat(seconds, clip.length) : Mathf.Min(seconds, clip.length));
            }
            graph.Evaluate(0f);
        }

        public void Dispose()
        {
            if (graph.IsValid()) graph.Destroy();
        }
    }
}
