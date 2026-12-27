using UnityEngine;
using UnityEngine.SceneManagement;
using static GameTwo.GameLanguage;

namespace GameTwo
{
    public sealed class ParkTitle : MonoBehaviour
    {
        [SerializeField] string titleMain = "PESADILLA";
        [SerializeField] string titleSubtitle = "EN EL PARQUE";
        [SerializeField] string titleMainEnglish = "NIGHTMARE";
        [SerializeField] string titleSubtitleEnglish = "AT THE PARK";

        static readonly Color Night = new Color32(13, 24, 29, 255);
        static readonly Color Ivory = new Color32(239, 232, 211, 255);
        static readonly Color Lilac = new Color32(171, 153, 181, 255);
        static readonly Color MutedBorder = new Color32(99, 115, 126, 255);
        static readonly Color Highlight = new Color32(215, 205, 226, 255);
        static readonly Color Plum = new Color32(51, 43, 61, 255);
        static readonly Color HoverFill = new Color32(29, 42, 50, 255);
        static readonly Color Panel = new Color32(19, 26, 34, 255);

        Texture2D backdrop;
        Font displayFont;
        ParkWheel wheel;
        GUIStyle titleStyle, buttonStyle, settingsLabel;
        bool loading, settingsOpen, navigationFocus;
        int selection, heldDirection;

        void Awake()
        {
            backdrop = Resources.Load<Texture2D>("Portada/Parque-Maqueta");
            displayFont = Resources.Load<Font>("Portada/DejaVuSerif");
            wheel = new ParkWheel(transform);

            var camera = gameObject.AddComponent<Camera>();
            camera.clearFlags = CameraClearFlags.SolidColor;
            camera.backgroundColor = Night;
            camera.cullingMask = 0;
            gameObject.AddComponent<AudioListener>();
            Application.targetFrameRate = Application.isMobilePlatform ? 30 : 60;
        }

        void Update()
        {
            wheel.Advance(Time.unscaledTime);
            if (loading) return;

            if (settingsOpen && (Input.GetKeyDown(KeyCode.Escape) || Input.GetKeyDown(KeyCode.JoystickButton1)))
            {
                CloseSettings();
                return;
            }
            float vertical = Input.GetAxisRaw("Vertical");
            int direction = vertical > .55f ? -1 : vertical < -.55f ? 1 : 0;
            int movement = direction == heldDirection ? 0 : direction;
            heldDirection = direction;
            if (Input.GetKeyDown(KeyCode.Tab))
                movement = Input.GetKey(KeyCode.LeftShift) || Input.GetKey(KeyCode.RightShift) ? -1 : 1;

            if (movement != 0)
            {
                int count = settingsOpen ? 3 : 2;
                selection = (selection + count + movement) % count;
                navigationFocus = true;
            }

            if (Input.GetKeyDown(KeyCode.Return) || Input.GetKeyDown(KeyCode.KeypadEnter) ||
                Input.GetKeyDown(KeyCode.Space) || Input.GetKeyDown(KeyCode.JoystickButton0))
            {
                if (settingsOpen)
                {
                    if (selection == 2) CloseSettings();
                    else ChooseLanguage(selection == 1);
                }
                else if (selection == 1) OpenSettings();
                else Play();
            }
        }

        void OnGUI()
        {
            PrepareStyles();
            if (Event.current.type == EventType.Repaint && backdrop != null)
            {
                float fill = Mathf.Max(Screen.width / (float)backdrop.width, Screen.height / (float)backdrop.height);
                Vector2 size = new Vector2(backdrop.width, backdrop.height) * fill;
                var artwork = new Rect((new Vector2(Screen.width, Screen.height) - size) * .5f, size);
                GUI.DrawTexture(artwork, backdrop);
                wheel.Draw(artwork);
            }

            Rect safe = Screen.safeArea;
            float scale = Mathf.Min(safe.width / 960f, safe.height / 540f);
            float x = safe.xMin + 60f * scale;
            float y = Screen.height - safe.center.y - 90f * scale;

            titleStyle.fontSize = Mathf.RoundToInt(60f * scale);
            GUI.Label(new Rect(x, y, 490f * scale, 77f * scale), Localize(titleMain, titleMainEnglish), titleStyle);
            titleStyle.fontSize = Mathf.RoundToInt(29f * scale);
            GUI.Label(new Rect(x + 3f * scale, y + 69f * scale, 380f * scale, 39f * scale),
                Localize(titleSubtitle, titleSubtitleEnglish), titleStyle);

            buttonStyle.fontSize = Mathf.RoundToInt(19f * scale);
            bool wasEnabled = GUI.enabled;
            GUI.enabled = wasEnabled && !settingsOpen && !loading;
            string playLabel = loading ? Localize("Cargando…", "Loading…") : Localize("Jugar", "Play");
            if (Button(new Rect(x + 4f * scale, y + 139f * scale, 168f * scale, 51f * scale),
                playLabel, scale, 0, primary: true)) Play();
            if (Button(new Rect(x + 4f * scale, y + 201f * scale, 168f * scale, 46f * scale),
                Localize("Configuración", "Settings"), scale, 1)) OpenSettings();
            GUI.enabled = wasEnabled;

            if (settingsOpen) DrawSettings(safe, scale);
        }

        void DrawSettings(Rect safe, float scale)
        {
            Paint(new Rect(0, 0, Screen.width, Screen.height), new Color32(5, 9, 14, 175));

            float x = safe.center.x - 177f * scale;
            float y = Screen.height - safe.center.y - 138f * scale;
            PaintFrame(new Rect(x, y, 354f * scale, 276f * scale), scale, MutedBorder, Panel);

            settingsLabel.fontSize = Mathf.RoundToInt(27f * scale);
            GUI.Label(new Rect(x + 24f * scale, y + 20f * scale, 306f * scale, 38f * scale),
                Localize("Configuración", "Settings"), settingsLabel);
            settingsLabel.fontSize = Mathf.RoundToInt(16f * scale);
            GUI.Label(new Rect(x + 24f * scale, y + 65f * scale, 306f * scale, 26f * scale),
                Localize("Idioma", "Language"), settingsLabel);

            float optionX = x + 24f * scale;
            float optionWidth = 306f * scale;
            if (Button(new Rect(optionX, y + 99f * scale, optionWidth, 45f * scale),
                "Español", scale, 0, current: !IsEnglish)) ChooseLanguage(false);
            if (Button(new Rect(optionX, y + 153f * scale, optionWidth, 45f * scale),
                "English", scale, 1, current: IsEnglish)) ChooseLanguage(true);
            if (Button(new Rect(optionX, y + 221f * scale, 116f * scale, 42f * scale),
                Localize("Volver", "Back"), scale, 2)) CloseSettings();
        }

        bool Button(Rect bounds, string text, float scale, int index, bool primary = false, bool current = false)
        {
            bool focused = GUI.enabled && (bounds.Contains(Event.current.mousePosition) ||
                navigationFocus && selection == index);
            Color border = focused ? Highlight : primary ? Lilac : MutedBorder;
            Color fill = current ? Plum : focused ? HoverFill : Night;
            PaintFrame(bounds, scale, border, fill);
            return GUI.Button(bounds, text, buttonStyle);
        }

        void OpenSettings()
        {
            settingsOpen = true;
            selection = IsEnglish ? 1 : 0;
        }

        void CloseSettings()
        {
            settingsOpen = false;
            selection = 1;
        }

        void ChooseLanguage(bool english)
        {
            SetEnglish(english);
            selection = english ? 1 : 0;
        }

        void PrepareStyles()
        {
            if (titleStyle != null) return;

            titleStyle = new GUIStyle(GUI.skin.label)
            {
                font = displayFont,
                alignment = TextAnchor.MiddleLeft,
                padding = new RectOffset(),
                normal = { textColor = Ivory }
            };
            settingsLabel = new GUIStyle(GUI.skin.label)
            {
                alignment = TextAnchor.MiddleLeft,
                padding = new RectOffset(),
                normal = { textColor = Ivory }
            };
            buttonStyle = new GUIStyle
            {
                font = GUI.skin.font,
                alignment = TextAnchor.MiddleCenter,
                normal = { textColor = Ivory },
                hover = { textColor = Color.white },
                active = { textColor = Highlight }
            };
        }

        static void PaintFrame(Rect bounds, float scale, Color border, Color fill)
        {
            var frame = Rect.MinMaxRect(Mathf.Round(bounds.xMin), Mathf.Round(bounds.yMin),
                Mathf.Round(bounds.xMax), Mathf.Round(bounds.yMax));
            float stroke = Mathf.Max(2f, Mathf.Round(scale * 1.5f));
            Paint(frame, border);
            Paint(new Rect(frame.x + stroke, frame.y + stroke,
                frame.width - 2f * stroke, frame.height - 2f * stroke), fill);
        }

        static void Paint(Rect bounds, Color color)
        {
            if (Event.current.type != EventType.Repaint) return;
            Color previous = GUI.color;
            GUI.color = color;
            GUI.DrawTexture(bounds, Texture2D.whiteTexture);
            GUI.color = previous;
        }

        void Play()
        {
            if (loading || settingsOpen) return;
            loading = true;
            SceneManager.LoadSceneAsync("Bosque");
        }

        void OnDestroy() => wheel?.Release();
    }
}
