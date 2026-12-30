using System.IO;
using UnityEngine;

namespace GameTwo
{
    internal sealed class StakePullMotion
    {
        internal readonly struct Pose
        {
            internal readonly Vector3 offset;
            internal readonly Quaternion rotation;
            internal readonly float tension;

            internal Pose(Vector3 offset, Quaternion rotation, float tension)
            {
                this.offset = offset;
                this.rotation = rotation;
                this.tension = tension;
            }
        }

        readonly Pose[] frames;
        readonly int frameRate;
        internal readonly float Stance, Pry, Open;
        internal float Duration => (frames.Length - 1f) / frameRate;

        internal StakePullMotion(TextAsset asset)
        {
            using var source = new MemoryStream(asset.bytes, false);
            using var stream = new BinaryReader(source);
            if (stream.ReadInt32() != 1) throw new InvalidDataException("Versión de la animación de la estaca desconocida.");
            frameRate = stream.ReadInt32();
            Stance = stream.ReadSingle();
            frames = new Pose[stream.ReadInt32()];
            Pry = (stream.ReadInt32() - 1f) / frameRate;
            Open = (stream.ReadInt32() - 1f) / frameRate;
            for (int i = 0; i < frames.Length; i++)
            {
                var offset = new Vector3(stream.ReadSingle(), stream.ReadSingle(), stream.ReadSingle());
                var rotation = new Quaternion(stream.ReadSingle(), stream.ReadSingle(), stream.ReadSingle(), stream.ReadSingle());
                frames[i] = new Pose(offset, rotation, stream.ReadSingle());
            }
        }

        internal Pose At(float seconds)
        {
            float frame = Mathf.Clamp(seconds * frameRate, 0f, frames.Length - 1f);
            int last = Mathf.Min((int)frame, frames.Length - 2);
            float mix = frame - last;
            Pose from = frames[last], to = frames[last + 1];
            return new Pose(Vector3.Lerp(from.offset, to.offset, mix), Quaternion.Slerp(from.rotation, to.rotation, mix),
                Mathf.Lerp(from.tension, to.tension, mix));
        }
    }
}
