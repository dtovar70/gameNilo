using UnityEngine;
using UnityEngine.SceneManagement;
using static GameTwo.GameLanguage;

namespace GameTwo
{
    public sealed class ParkTitle : MonoBehaviour
    {
        static readonly Color Night = new Color32(8, 16, 25, 255);
        static readonly Color ArtworkTint = new Color32(147, 168, 191, 255);
        static readonly Color Ivory = new Color32(225, 229, 221, 255);
        static readonly Color QuietText = new Color32(159, 176, 187, 255);
        static readonly Color SelectedText = new Color32(241, 248, 244, 255);
        static readonly Color Panel = new Color32(11, 22, 32, 245);
        static readonly Color SelectedFill = new Color32(44, 66, 78, 255);
        Texture2D backdrop, dusk, wordmark;
        Font menuFont;
        ParkWheel wheel;
        GUIStyle buttonStyle, settingsLabel;
        bool loading, settingsOpen;
        int selection, heldDirection;

        int MainCount => Application.isMobilePlatform ? 2 : 3;

        void Awake()
        {
            backdrop = Resources.Load<Texture2D>("Portada/Parque-Maqueta");
            wordmark = Resources.Load<Texture2D>("Portada/Nilo");
            menuFont = Resources.Load<Font>("Portada/Nilo-Tallado");
            dusk = CreateDusk();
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
                int count = settingsOpen ? 3 : MainCount;
                selection = (selection + count + movement) % count;
            }

            if (Input.GetKeyDown(KeyCode.Return) || Input.GetKeyDown(KeyCode.KeypadEnter) ||
                Input.GetKeyDown(KeyCode.Space) || Input.GetKeyDown(KeyCode.JoystickButton0))
                Activate();
        }

        void Activate()
        {
            if (settingsOpen)
            {
                if (selection == 2) CloseSettings();
                else ChooseLanguage(selection == 1);
            }
            else if (selection == 1) OpenSettings();
            else if (selection == 2) Application.Quit();
            else Play();
        }

        void OnGUI()
        {
            PrepareStyles();
            DrawArtwork();

            Rect safe = Screen.safeArea;
            float scale = Mathf.Min(safe.width / 720f, safe.height / 540f);
            float top = Screen.height - safe.yMax;
            DrawWordmark(safe.center.x, top + safe.height * .326f, scale);

            float menuWidth = 256f * scale;
            float rowHeight = 48f * scale;
            Rect row = new Rect(safe.center.x - menuWidth * .5f, top + safe.height * .52f, menuWidth, rowHeight);
            buttonStyle.fontSize = Mathf.RoundToInt(24f * scale);

            bool wasEnabled = GUI.enabled;
            GUI.enabled = wasEnabled && !settingsOpen && !loading;
            string openingLabel = loading ? Localize("Cargando…", "Loading…") : Localize("Nueva partida", "New game");
            if (MenuButton(row, openingLabel, 0)) Play();
            row.y += rowHeight;
            if (MenuButton(row, Localize("Ajustes", "Settings"), 1)) OpenSettings();
            row.y += rowHeight;
            if (MainCount == 3 && MenuButton(row, Localize("Salir", "Quit"), 2)) Application.Quit();
            GUI.enabled = wasEnabled;

            if (settingsOpen) DrawSettings(safe, scale);
        }

        void DrawArtwork()
        {
            if (Event.current.type != EventType.Repaint || !backdrop) return;
            Vector2 screenSize = new Vector2(Screen.width, Screen.height);
            float fill = Mathf.Max(screenSize.x / backdrop.width, screenSize.y / backdrop.height);
            Vector2 size = new Vector2(backdrop.width, backdrop.height) * fill;
            var artwork = new Rect((screenSize - size) * .5f, size);
            Color previous = GUI.color;
            GUI.color = ArtworkTint;
            GUI.DrawTexture(artwork, backdrop);
            wheel.Draw(artwork);
            GUI.color = Color.white;
            GUI.DrawTexture(new Rect(Vector2.zero, screenSize), dusk);
            GUI.color = previous;
        }

        static Texture2D CreateDusk()
        {
            const int size = 48;
            var texture = new Texture2D(size, size, TextureFormat.RGBA32, false)
            {
                name = "Penumbra de la portada",
                wrapMode = TextureWrapMode.Clamp,
                filterMode = FilterMode.Bilinear,
                hideFlags = HideFlags.HideAndDontSave
            };
            var pixels = new Color32[size * size];
            for (int y = 0; y < size; y++)
            {
                float height = y / (size - 1f);
                for (int x = 0; x < size; x++)
                {
                    float side = Mathf.Abs(x / (size - 1f) - .5f) * 2f;
                    float edges = Mathf.SmoothStep(0f, 1f, (side - .26f) / .74f);
                    float foreground = 1f - Mathf.SmoothStep(0f, 1f, height / .53f);
                    float opacity = .36f + .27f * edges + .20f * foreground;
                    pixels[y * size + x] = new Color32(5, 13, 24, (byte)Mathf.RoundToInt(255f * opacity));
                }
            }
            texture.SetPixels32(pixels);
            texture.Apply(false, true);
            return texture;
        }

        void DrawWordmark(float center, float middle, float scale)
        {
            if (Event.current.type != EventType.Repaint || !wordmark) return;
            float width = 276f * scale;
            float height = width * wordmark.height / wordmark.width;
            GUI.DrawTexture(new Rect(center - width * .5f, middle - height * .5f, width, height), wordmark);
        }

        void DrawSettings(Rect safe, float scale)
        {
            Paint(new Rect(0, 0, Screen.width, Screen.height), new Color32(3, 8, 15, 180));

            float width = 340f * scale;
            float height = 274f * scale;
            float x = safe.center.x - width * .5f;
            float y = Screen.height - safe.center.y - height * .5f;
            Paint(new Rect(x, y, width, height), Panel);

            Rect inner = new Rect(x + 28f * scale, y + 21f * scale, width - 56f * scale, 38f * scale);
            settingsLabel.fontSize = Mathf.RoundToInt(28f * scale);
            GUI.Label(inner, Localize("Ajustes", "Settings").ToUpperInvariant(), settingsLabel);
            inner.y += 48f * scale;
            inner.height = 26f * scale;
            settingsLabel.fontSize = Mathf.RoundToInt(16f * scale);
            GUI.Label(inner, Localize("Idioma", "Language").ToUpperInvariant(), settingsLabel);

            buttonStyle.fontSize = Mathf.RoundToInt(21f * scale);
            inner.y += 33f * scale;
            inner.height = 43f * scale;
            if (MenuButton(inner, "Español", 0, current: !IsEnglish)) ChooseLanguage(false);
            inner.y += 49f * scale;
            if (MenuButton(inner, "English", 1, current: IsEnglish)) ChooseLanguage(true);
            inner.y += 63f * scale;
            if (MenuButton(inner, Localize("Volver", "Back"), 2)) CloseSettings();
        }

        bool MenuButton(Rect bounds, string text, int index, bool current = false)
        {
            if (GUI.enabled && Event.current.type == EventType.MouseMove && bounds.Contains(Event.current.mousePosition))
                selection = index;

            bool focused = GUI.enabled && selection == index;
            if (current) Paint(bounds, SelectedFill);
            buttonStyle.normal.textColor = focused || current ? SelectedText : index == 0 && !settingsOpen ? Ivory : QuietText;
            return GUI.Button(bounds, text.ToUpperInvariant(), buttonStyle);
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
            if (buttonStyle != null) return;
            settingsLabel = new GUIStyle(GUI.skin.label)
            {
                font = menuFont,
                alignment = TextAnchor.MiddleLeft,
                padding = new RectOffset(),
                normal = { textColor = Ivory }
            };
            buttonStyle = new GUIStyle
            {
                font = menuFont,
                alignment = TextAnchor.MiddleCenter,
                hover = { textColor = SelectedText },
                active = { textColor = SelectedText }
            };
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
            loading = SceneManager.LoadSceneAsync("Bosque") != null;
        }

        void OnDestroy()
        {
            wheel?.Release();
            if (dusk) Destroy(dusk);
        }
    }
}
