using System;
using System.Linq;
using UnityEngine;
using UnityEngine.SceneManagement;
using Object = UnityEngine.Object;

namespace GameTwo
{
    internal sealed class ForestPrologue : IDisposable
    {
        const float DreamDuration = 4.6f;
        static readonly int FigureBaseY = Shader.PropertyToID("_FigureBaseY");
        static readonly int DreamVisibility = Shader.PropertyToID("_DreamVisibility");
        readonly Camera camera;
        readonly Light light;
        readonly LaundryDoll doll;
        readonly Transform figure;
        readonly Transform figureHead;
        readonly Quaternion headRest;
        readonly MeshRenderer[] silhouette;
        readonly MeshRenderer[] eyes;
        readonly MaterialPropertyBlock mist = new MaterialPropertyBlock();
        readonly Pose sideView;
        readonly float sideField, lightStrength, wakeDuration;
        readonly Color background, forestFog;
        readonly float forestFogDensity;
        float elapsed, fade;
        bool awake, complete;

        public ForestPrologue(Camera camera, Light light, LaundryDoll doll, GameObject figurePrefab, float wakeDuration)
        {
            this.camera = camera;
            this.light = light;
            this.doll = doll;
            this.wakeDuration = wakeDuration;
            figure = Object.Instantiate(figurePrefab, doll.Root.parent).transform;
            figure.name = "Figura del sueño";
            figureHead = figure.Find("Mirada");
            headRest = figureHead ? figureHead.localRotation : Quaternion.identity;
            var renderers = figure.GetComponentsInChildren<MeshRenderer>()
                .Where(renderer => renderer.sharedMaterial && renderer.sharedMaterial.HasProperty(DreamVisibility));
            silhouette = renderers.Where(renderer => !renderer.sharedMaterial.IsKeywordEnabled("_DREAM_EYES")).ToArray();
            eyes = renderers.Where(renderer => renderer.sharedMaterial.IsKeywordEnabled("_DREAM_EYES")).ToArray();
            sideView = new Pose(camera.transform.position, camera.transform.rotation);
            sideField = camera.fieldOfView;
            background = camera.backgroundColor;
            forestFog = RenderSettings.fogColor;
            forestFogDensity = RenderSettings.fogDensity;
            lightStrength = light ? light.intensity : 0;
            if (light) light.enabled = false;
            doll.Root.gameObject.SetActive(false);
            camera.backgroundColor = new Color32(8, 23, 34, 255);
            RenderSettings.fogColor = camera.backgroundColor;
            RenderSettings.fogDensity = .046f;
            PresentDream();
        }

        public bool Advance(float delta)
        {
            elapsed = Mathf.Min(elapsed + delta, DreamDuration + wakeDuration);
            if (elapsed < DreamDuration)
            {
                PresentDream();
                return false;
            }
            if (!awake)
            {
                awake = true;
                figure.gameObject.SetActive(false);
                doll.Root.gameObject.SetActive(true);
                RestoreAtmosphere();
            }
            float wakeTime = elapsed - DreamDuration;
            PresentWake(wakeTime);
            if (elapsed < DreamDuration + wakeDuration) return false;

            doll.FinishWake();
            camera.transform.SetPositionAndRotation(sideView.position, sideView.rotation);
            camera.fieldOfView = sideField;
            if (light) light.intensity = lightStrength;
            complete = true;
            return true;
        }

        void PresentDream()
        {
            float driftTime = elapsed - .50f * Mathf.Max(0, elapsed - 3.38f) * Ease(3.38f, 4.08f, elapsed);
            float motion = Ease(.18f, DreamDuration, driftTime);
            float drift = Mathf.Sin(elapsed * 2.15f) * .033f;
            figure.SetPositionAndRotation(
                new Vector3(Mathf.Lerp(-3.64f, 4.16f, motion), .01f + drift, Mathf.Lerp(12.6f, 13.65f, motion)),
                Quaternion.Euler(0, Mathf.Lerp(161f, 208f, motion), Mathf.Sin(elapsed * 1.7f) * 2.2f));
            mist.SetFloat(FigureBaseY, figure.position.y);
            mist.SetFloat(DreamVisibility, 1f - Ease(3.02f, 3.93f, elapsed));
            foreach (MeshRenderer surface in silhouette) surface.SetPropertyBlock(mist);
            mist.SetFloat(DreamVisibility, 1f - Ease(3.16f, 4.01f, elapsed));
            foreach (MeshRenderer eye in eyes) eye.SetPropertyBlock(mist);
            if (figureHead)
                figureHead.localRotation = Quaternion.Euler(0, 13f * Ease(.65f, 1.75f, elapsed), 0) * headRest;
            Vector3 position = new Vector3(Mathf.Lerp(-.94f, .09f, motion), 1.35f, -2.7f);
            Vector3 focus = new Vector3(Mathf.Lerp(-.34f, 2.45f, motion), 1.35f, 5.2f);
            camera.transform.SetPositionAndRotation(position, Quaternion.LookRotation(focus - position));
            camera.fieldOfView = 31f;
            float black = Mathf.Max(1f - Ease(0f, .85f, elapsed), Ease(4.10f, DreamDuration, elapsed));
            fade = Mathf.Lerp(.20f, 1f, black);
        }

        void PresentWake(float seconds)
        {
            doll.SampleWake(seconds);
            Vector3 start = doll.Position;
            Vector3 overheadFocus = start + new Vector3(-.33f, .13f, -.02f);
            Vector3 overheadPosition = overheadFocus + new Vector3(-.11f, 2.14f, -.15f);
            float slide = Ease(.85f, wakeDuration, seconds);
            float braceView = Ease(1.95f, 3.05f, seconds) * (1f - Ease(4.28f, wakeDuration, seconds));
            Vector3 sideFocus = sideView.position + sideView.rotation * Vector3.forward * 8.3f;
            Vector3 position = Vector3.Lerp(overheadPosition, sideView.position, slide);
            Vector3 focus = Vector3.Lerp(overheadFocus, sideFocus, slide);
            position = Vector3.Lerp(position, start + new Vector3(1.95f, 1.35f, .73f), braceView);
            focus = Vector3.Lerp(focus, start + new Vector3(.05f, .49f, 0f), braceView);
            camera.transform.SetPositionAndRotation(position, Quaternion.LookRotation(focus - position));
            camera.fieldOfView = Mathf.Lerp(36f, sideField, slide);
            if (light) light.intensity = lightStrength * Mathf.Lerp(.9f, 1f, slide);
            fade = 1f - Ease(.04f, .50f, seconds);
        }

        void RestoreAtmosphere()
        {
            camera.backgroundColor = background;
            RenderSettings.fogColor = forestFog;
            RenderSettings.fogDensity = forestFogDensity;
            if (light) light.enabled = true;
        }

        static float Ease(float start, float end, float time) => Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(start, end, time));

        public void DrawFade()
        {
            if (Event.current.type != EventType.Repaint || fade <= 0f) return;
            Color previous = GUI.color;
            GUI.color = new Color(0, 0, 0, fade);
            GUI.DrawTexture(new Rect(0, 0, Screen.width, Screen.height), Texture2D.whiteTexture);
            GUI.color = previous;
        }

        public void Dispose()
        {
            if (figure) Object.Destroy(figure.gameObject);
            if (!complete && camera && camera.gameObject.scene == SceneManager.GetActiveScene()) RestoreAtmosphere();
        }
    }
}
