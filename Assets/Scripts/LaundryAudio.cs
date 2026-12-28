using UnityEngine;

namespace GameTwo
{
    internal sealed class LaundryAudio
    {
        readonly AudioSource effects;
        readonly AudioClip step, splash, clang, latch, scrape;
        readonly AudioSource room;

        public LaundryAudio(Transform root)
        {
            effects = Source("Sonidos del recorrido", root, 1f);
            room = Source("Ventilación al fondo", root, 0f);
            step = Grain("Paso", 0.13f, 7, 43, 0.16f, 52);
            splash = Grain("Agua", 0.23f, 23, 500, 0.20f, 0);
            clang = Grain("Tubo de acero", 0.72f, 143, 900, 0.42f, 173);
            latch = Grain("Cerrojo", 0.31f, 158, 1480, 0.24f, 66);
            scrape = Grain("Arrastre", 0.62f, 289, 119, 0.28f, 0);
            room.clip = Grain("Ventilación", 4f, 53, 136, 0.10f, 0, true);
            room.loop = true;
            room.volume = 0.33f;
            room.Play();
        }

        public void Footstep(Vector3 point, bool quiet, bool wet) =>
            Play(wet ? splash : step, point, quiet ? .28f : .85f);

        public void Operation(Vector3 point, bool heavy) => Play(heavy ? clang : latch, point, 0.92f);
        public void Alarm(Vector3 point) => Play(scrape, point, 1f);

        void Play(AudioClip clip, Vector3 point, float volume)
        {
            effects.transform.position = point;
            effects.PlayOneShot(clip, volume);
        }

        static AudioSource Source(string name, Transform root, float spatial)
        {
            var obj = new GameObject(name);
            obj.transform.SetParent(root);
            var source = obj.AddComponent<AudioSource>();
            source.playOnAwake = false;
            source.spatialBlend = spatial;
            source.minDistance = 1.8f;
            source.maxDistance = 17f;
            source.dopplerLevel = 0;
            return source;
        }

        internal static AudioClip Grain(string name, float length, int seed, float cutoff, float volume, float resonance, bool loop = false)
        {
            const int rate = 22050;
            var samples = new float[Mathf.CeilToInt(length * rate)];
            var random = new System.Random(seed);
            float smooth = 0;
            float coefficient = 1f - Mathf.Exp(-6.283f * cutoff / rate);
            for (int i = 0; i < samples.Length; i++)
            {
                float t = (float)i / rate;
                smooth += ((float)random.NextDouble() * 2f - 1f - smooth) * coefficient;
                float edge = Mathf.Clamp01(t / 0.12f) * Mathf.Clamp01((length - t) / 0.12f);
                float envelope = loop ? edge : Mathf.Clamp01(t / 0.011f) * Mathf.Exp(-5.9f * t / length);
                float ring = resonance > 0 ? Mathf.Sin(6.283f * resonance * t) * 0.26f * Mathf.Exp(-4f * t / length) : 0;
                samples[i] = (smooth * 1.45f + ring) * envelope * volume;
            }
            AudioClip clip = AudioClip.Create(name, samples.Length, 1, rate, false);
            clip.SetData(samples, 0);
            return clip;
        }
    }
}
