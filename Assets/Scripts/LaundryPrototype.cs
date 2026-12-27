using UnityEngine;
using UnityEngine.SceneManagement;
using static GameTwo.GameLanguage;

namespace GameTwo
{
    public sealed class LaundryPrototype : MonoBehaviour
    {
        [SerializeField] bool simulateMobile;
        LaundryRules rules;
        LaundrySet set;
        LaundryDoll doll;
        LaundryWarden warden;
        LaundryHud hud;
        LaundryAudio audio;
        Camera view;
        Vector3 cameraVelocity;
        LaundrySet.Station nearby, refuge;
        bool jumpNotice;
        float elapsed, blackout, alertTime, gateAmount, exitAmount, catchTime;
        string alert = "";
        bool paused, hidden;
        LaundryWarden.Mood lastMood;

        void Awake()
        {
            bool mobile = Application.isMobilePlatform || simulateMobile;
            Application.targetFrameRate = mobile ? 30 : 60;
            QualitySettings.vSyncCount = mobile ? 0 : 1;
            QualitySettings.pixelLightCount = mobile ? 2 : 5;
            QualitySettings.shadowDistance = mobile ? 0f : 18f;
            QualitySettings.shadows = mobile ? ShadowQuality.Disable : ShadowQuality.HardOnly;
            if (Application.isMobilePlatform)
            {
                Screen.autorotateToLandscapeLeft = Screen.autorotateToLandscapeRight = true;
                Screen.autorotateToPortrait = Screen.autorotateToPortraitUpsideDown = false;
                Screen.orientation = ScreenOrientation.AutoRotation;
            }

            rules = new LaundryRules();
            set = new LaundrySet(transform, mobile);
            doll = new LaundryDoll(transform);
            warden = new LaundryWarden(transform, set);
            hud = new LaundryHud(mobile);
            audio = new LaundryAudio(transform);
            doll.Teleport(new Vector3(rules.CheckpointX, .05f, -.2f));

            var camera = new GameObject("Cámara de escena") { tag = "MainCamera" };
            camera.transform.SetParent(transform);
            view = camera.AddComponent<Camera>();
            view.fieldOfView = mobile ? 46f : 40f;
            view.clearFlags = CameraClearFlags.SolidColor;
            view.backgroundColor = RenderSettings.fogColor;
            view.nearClipPlane = .15f;
            view.farClipPlane = mobile ? 37f : 48f;
            view.allowHDR = false;
            view.allowMSAA = false;
            camera.AddComponent<AudioListener>();
            Track(1f, true);
        }

        void Update()
        {
            float dt = Mathf.Min(Time.deltaTime, .05f);
            hud.Read(paused || rules.Finished);
            if (rules.Finished)
            {
                exitAmount = Mathf.MoveTowards(exitAmount, 1, dt * .75f);
                set.ExitDoor.localPosition = new Vector3(94.8f, 1.52f + exitAmount * 3.1f, 0f);
                if (hud.Action || hud.Jump) SceneManager.LoadScene(SceneManager.GetActiveScene().buildIndex);
                return;
            }
            if (hud.Pause || paused && hud.Action)
            {
                paused = !paused;
                hud.Clear();
                return;
            }
            if (paused) return;

            elapsed += dt;
            alertTime -= dt;
            gateAmount = Mathf.MoveTowards(gateAmount, rules.Powered ? 1f : 0f, dt * .73f);
            set.Gate.localPosition = new Vector3(22.3f, 1.49f + gateAmount * 3f, 0f);
            if (catchTime > 0f)
            {
                catchTime -= dt;
                blackout = Mathf.Sin(Mathf.Clamp01(catchTime / 1.25f) * Mathf.PI);
                if (catchTime < .62f && catchTime + dt >= .62f) RestoreCheckpoint();
                return;
            }
            blackout = 0f;

            nearby = FindStation();
            if (hud.Action) Interact();
            if (rules.Finished) return;

            bool quiet = hud.Quiet && doll.Grounded;
            Vector2 move = hidden ? Vector2.zero : hud.Motion;
            bool step = doll.Move(move, hud.Jump, quiet, hud.Run, hidden, dt);
            if (doll.Position.y < -1.8f)
            {
                RestartBeat(Localize("La corriente te arrastró.", "The current swept you away."));
                return;
            }
            if (!jumpNotice && doll.Position.x > 44f)
            {
                jumpNotice = true;
                Notice(Localize("Salta para cruzar el canal de mantenimiento.", "Jump across the maintenance channel."));
            }

            if (step)
            {
                bool wet = LaundrySet.Wet(doll.Position);
                audio.Footstep(doll.Position, quiet, wet);
                if (rules.Powered)
                {
                    float range = wet ? (quiet ? 2.7f : 8.1f) : (quiet ? .95f : hud.Run ? 5.2f : 2.5f);
                    warden.Hear(doll.Position, range);
                }
            }
            if (warden.Advance(doll.Position, hidden, quiet, dt))
            {
                RestartBeat(Localize("El vigilante te encontró.", "The warden found you."));
                return;
            }
            if (warden.State == LaundryWarden.Mood.Chase && lastMood != LaundryWarden.Mood.Chase)
                audio.Alarm(warden.Position);
            lastMood = warden.State;
        }

        LaundrySet.Station FindStation()
        {
            if (hidden) return refuge;
            if (!doll.Grounded || doll.Position.y < -.2f) return null;
            LaundrySet.Station nearest = null;
            float distance = 1.12f;
            foreach (var station in set.Stations)
            {
                if (station.Kind == StationKind.Fuse && (rules.HasFuse || rules.Powered) ||
                    station.Kind == StationKind.Power && rules.Powered ||
                    station.Kind == StationKind.Key && rules.HasKey) continue;
                float gap = Vector3.Distance(doll.Position, station.Point);
                if (gap >= distance) continue;
                nearest = station;
                distance = gap;
            }
            return nearest;
        }

        void Interact()
        {
            if (hidden)
            {
                hidden = false;
                doll.Teleport(refuge.Point + new Vector3(0, .025f, -.24f));
                refuge = null;
                return;
            }
            if (nearby == null) return;
            var station = nearby;
            if (station.Kind == StationKind.Hide)
            {
                hidden = true;
                refuge = station;
                doll.Teleport(station.Point + new Vector3(0, .025f, .34f));
                return;
            }
            if (!rules.Use(station.Kind))
            {
                Notice(rules.Prompt(station.Kind));
                return;
            }
            audio.Operation(station.Point, station.Kind == StationKind.Power || station.Kind == StationKind.Exit);
            switch (station.Kind)
            {
                case StationKind.Fuse:
                    doll.PickUp(station.Art.position);
                    set.Fuse.gameObject.SetActive(false);
                    Notice(Localize("Fusible encontrado.", "Fuse found."));
                    break;
                case StationKind.Power:
                    foreach (Light light in set.WorkLights) light.enabled = true;
                    Notice(Localize("La sala tiene corriente. El agua hace ruido.", "Power is on. Watch out for splashes."));
                    warden.Hear(new Vector3(28.2f, 0, 0), 13.5f);
                    break;
                case StationKind.Key:
                    doll.PickUp(station.Art.position);
                    set.Key.gameObject.SetActive(false);
                    Notice(Localize("Llave de servicio encontrada.", "Service key found."));
                    break;
            }
            nearby = null;
        }

        void Notice(string message)
        {
            alert = message;
            alertTime = 4.1f;
        }

        void RestartBeat(string message)
        {
            rules.RegisterCatch();
            catchTime = 1.25f;
            Notice(message);
            audio.Alarm(doll.Position);
        }

        void RestoreCheckpoint()
        {
            hidden = false;
            refuge = nearby = null;
            doll.Teleport(new Vector3(rules.CheckpointX, .045f, -.23f));
            warden.Reset();
            lastMood = warden.State;
            hud.Clear();
            Track(1, true);
        }

        void LateUpdate()
        {
            if (view != null && !paused) Track(Mathf.Min(Time.deltaTime, .08f), false);
        }

        void Track(float dt, bool cut)
        {
            Vector3 position = doll.Position;
            float crop = Mathf.Clamp(position.x, 0, 92.3f);
            float depth = Mathf.Lerp(-8.2f, -7.1f, Mathf.Approximately(view.fieldOfView, 46f) ? 1f : 0f);
            Vector3 eye = new Vector3(crop - 1.3f, 3.05f + Mathf.Max(0, position.y * .36f), depth + position.z * .22f);
            view.transform.position = cut ? eye : Vector3.SmoothDamp(view.transform.position, eye, ref cameraVelocity, .28f, 30, dt);
            if (cut) cameraVelocity = Vector3.zero;
            view.transform.LookAt(new Vector3(view.transform.position.x + 2.92f, 1.27f + Mathf.Max(0, position.y * .19f), position.z * .12f));
        }

        void OnGUI()
        {
            if (hud == null) return;
            string hint = hidden ? Localize("Salir de debajo de la mesa", "Leave your hiding spot") :
                nearby != null ? rules.Prompt(nearby.Kind) : "";
            if (!string.IsNullOrEmpty(hint))
                hint = (Application.isMobilePlatform || simulateMobile ? Localize("Usar · ", "Use · ") : "E · ") + hint;
            hud.Draw(rules, alertTime > 0f ? alert : "", hint, hidden, paused, blackout, elapsed, warden.State);
        }

        void OnDestroy()
        {
            doll?.Dispose();
            hud?.Release();
        }
    }
}
