using System;
using UnityEngine;
using Object = UnityEngine.Object;

namespace GameTwo
{
    internal sealed class ForestAxeChips : IDisposable
    {
        readonly ParticleSystem particles;
        readonly Mesh splinter;
        readonly Material wood;
        readonly System.Random jitter = new System.Random(885);

        public ForestAxeChips(Transform parent)
        {
            var holder = new GameObject("Astillas de la corteza");
            holder.transform.SetParent(parent, false);
            particles = holder.AddComponent<ParticleSystem>();
            particles.Stop(true, ParticleSystemStopBehavior.StopEmittingAndClear);
            var main = particles.main;
            main.playOnAwake = false;
            main.loop = false;
            main.maxParticles = 84;
            main.simulationSpace = ParticleSystemSimulationSpace.World;
            main.gravityModifier = 1f;
            main.startLifetime = new ParticleSystem.MinMaxCurve(.31f, .73f);
            main.startSize = new ParticleSystem.MinMaxCurve(.045f, .135f);
            main.startRotation = new ParticleSystem.MinMaxCurve(0f, 6.28f);
            main.startColor = new ParticleSystem.MinMaxGradient(new Color(.48f, .25f, .106f), new Color(.81f, .53f, .24f));
            var emission = particles.emission;
            emission.enabled = false;
            var shape = particles.shape;
            shape.enabled = false;
            var spin = particles.rotationOverLifetime;
            spin.enabled = true;
            spin.z = new ParticleSystem.MinMaxCurve(-15f, 20f);

            splinter = new Mesh { name = "Astilla irregular", vertices = new[]
            {
                new Vector3(-.33f,-.15f,0f),new Vector3(.67f,.23f,.11f),
                new Vector3(-.38f,.28f,0f),new Vector3(-.10f,.03f,.31f)
            }, triangles = new[] { 0,2,1, 0,1,3, 1,2,3, 2,0,3 } };
            splinter.RecalculateNormals();
            wood = new Material(Resources.Load<Shader>("Lenador/Astillas")) { name = "Fragmentos de madera seca" };
            var renderer = holder.GetComponent<ParticleSystemRenderer>();
            renderer.renderMode = ParticleSystemRenderMode.Mesh;
            renderer.mesh = splinter;
            renderer.sharedMaterial = wood;
            renderer.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            particles.Play();
        }

        public void Scatter(Vector3 bark, Vector3 away)
        {
            Vector3 side = Vector3.Cross(Vector3.up, away).normalized;
            for (int i = 0; i < 23; i++)
            {
                float lateral = Range(-1f, 1f);
                particles.Emit(new ParticleSystem.EmitParams
                {
                    position = bark + away * Range(.028f, .11f) + side * (lateral * .13f) + Vector3.up * Range(-.09f, .13f),
                    velocity = away * Range(1.3f, 3.65f) + side * (lateral * 2.55f) + Vector3.up * Range(.67f, 3.31f)
                }, 1);
            }
        }

        float Range(float a, float b) => a + (b - a) * (float)jitter.NextDouble();

        public void Dispose()
        {
            Object.Destroy(splinter);
            Object.Destroy(wood);
        }
    }
}
