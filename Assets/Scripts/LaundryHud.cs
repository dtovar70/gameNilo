using UnityEngine;
using static GameTwo.GameLanguage;

namespace GameTwo
{
    internal sealed class LaundryHud
    {
        public Vector2 Motion { get; private set; }
        public bool Jump { get; private set; }
        public bool Action { get; private set; }
        public bool Pause { get; private set; }
        public bool Replay { get; private set; }
        public bool Quiet { get; private set; }
        public bool Run { get; private set; }

        const float Width = 960f, Height = 540f;
        const int MouseFinger = -2;
        readonly bool touch;
        readonly Rect stick = new Rect(53, 368, 128, 128);
        readonly Rect use = new Rect(749, 395, 80, 80);
        readonly Rect jump = new Rect(853, 377, 84, 84);
        readonly Rect quiet = new Rect(853, 472, 84, 42);
        readonly Rect pause = new Rect(895, 21, 43, 41);
        readonly Rect continueButton = new Rect(370, 293, 220, 48);
        readonly Rect replayButton = new Rect(370, 352, 220, 48);
        readonly Color gold = new Color32(230, 190, 113, 255);
        readonly Color gray = new Color32(180, 199, 193, 255);
        readonly Color ink = new Color32(13, 24, 30, 235);
        int stickFinger = -1;
        Vector2 analog;
        bool touchQuiet;
        GUIStyle title, subtitle, help, centered, caption;
        Texture2D disk, outline, white;
        Matrix4x4 previous;

        public LaundryHud(bool touch) => this.touch = touch;

        static Rect Layout()
        {
            Rect inset = Screen.safeArea;
            float scale = Mathf.Min(inset.width / Width, inset.height / Height);
            return new Rect(inset.center.x - Width * scale / 2f,
                Screen.height - inset.center.y - Height * scale / 2f, Width * scale, Height * scale);
        }

        static Vector2 ToUi(Vector2 screen)
        {
            Rect r = Layout();
            return new Vector2((screen.x - r.x) * Width / Mathf.Max(1, r.width),
                (Screen.height - screen.y - r.y) * Height / Mathf.Max(1, r.height));
        }

        public void Read(bool modal, bool interactive = true, bool canReplay = false, bool showPause = true)
        {
            Vector2 keys = new Vector2(Input.GetAxisRaw("Horizontal"), Input.GetAxisRaw("Vertical"));
            Jump = Input.GetKeyDown(KeyCode.Space) || Input.GetKeyDown(KeyCode.JoystickButton0);
            Action = Input.GetKeyDown(KeyCode.E) || Input.GetKeyDown(KeyCode.JoystickButton2);
            Pause = Input.GetKeyDown(KeyCode.Escape) || Input.GetKeyDown(KeyCode.JoystickButton7);
            Replay = canReplay && Input.GetKeyDown(KeyCode.R);
            Run = Input.GetKey(KeyCode.LeftShift) || Input.GetKey(KeyCode.JoystickButton5);
            bool found = false;

            if (touch)
            {
                for (int i = 0; i < Input.touchCount; i++)
                {
                    Touch finger = Input.GetTouch(i);
                    Vector2 p = ToUi(finger.position);
                    if (finger.phase == TouchPhase.Began)
                        PressControl(p, finger.fingerId, modal, interactive, canReplay, showPause);
                    if (finger.fingerId != stickFinger || modal || finger.phase == TouchPhase.Ended ||
                        finger.phase == TouchPhase.Canceled) continue;
                    found = true;
                    MoveStick(p);
                }
            }

            if (!Application.isMobilePlatform && Input.touchCount == 0)
            {
                Vector2 p = ToUi(Input.mousePosition);
                if (Input.GetMouseButtonDown(0))
                    PressControl(p, MouseFinger, modal, interactive && touch, canReplay, showPause);
                if (!modal && stickFinger == MouseFinger && Input.GetMouseButton(0))
                {
                    found = true;
                    MoveStick(p);
                }
            }

            if (!found)
            {
                stickFinger = -1;
                analog = Vector2.zero;
            }
            Quiet = touchQuiet || Input.GetKey(KeyCode.C) || Input.GetKey(KeyCode.LeftControl) ||
                Input.GetKey(KeyCode.JoystickButton1);
            Run |= touch && analog.sqrMagnitude > .96f && !Quiet;
            Motion = Vector2.ClampMagnitude(found ? analog : keys, 1f);
        }

        void PressControl(Vector2 point, int finger, bool modal, bool interactive, bool canReplay, bool showPause)
        {
            if (modal)
            {
                Action |= continueButton.Contains(point);
                Replay |= canReplay && replayButton.Contains(point);
            }
            else if (showPause && pause.Contains(point)) Pause = true;
            else if (touch && showPause)
            {
                if (interactive && use.Contains(point)) Action = true;
                else if (jump.Contains(point)) Jump = true;
                else if (quiet.Contains(point)) touchQuiet = !touchQuiet;
                else if (stick.Contains(point) && stickFinger == -1) stickFinger = finger;
            }
        }

        void MoveStick(Vector2 point)
        {
            Vector2 offset = point - stick.center;
            analog = Vector2.ClampMagnitude(new Vector2(offset.x, -offset.y) / 51f, 1f);
        }

        public void Clear() { stickFinger = -1; analog = Vector2.zero; touchQuiet = false; }

        public void Draw(LaundryRules rules, string alert, string hint, bool hidden, bool paused, float blackout,
            float time, LaundryWarden.Mood mood)
        {
            BeginDrawing();
            Box(new Rect(20, 20, 388, 72), ink);
            Box(new Rect(20, 20, 3, 72), gold);
            Label(new Rect(33, 23, 345, 25), Localize("LA LAVANDERÍA SUMERGIDA", "THE FLOODED LAUNDRY"), caption);
            Label(new Rect(33, 53, 357, 27), rules.Objective, subtitle);

            if (rules.Powered && mood != LaundryWarden.Mood.Patrol)
            {
                string detection = mood == LaundryWarden.Mood.Chase ? Localize("TE HA VISTO", "YOU'VE BEEN SEEN") :
                    Localize("INVESTIGA UN RUIDO", "CHECKING A NOISE");
                Banner(new Rect(420, 24, 184, 36), detection, mood == LaundryWarden.Mood.Chase ?
                    new Color32(149, 57, 37, 239) : new Color32(112, 84, 44, 239));
            }
            Banner(pause, "Ⅱ", ink);
            if (time < 12f && !rules.Powered)
            {
                string controls = touch
                    ? Localize("Arrastra el control · Acércate al fusible y toca Usar",
                        "Drag the stick · Approach the fuse and tap Use")
                    : Localize("A/D o flechas · W/S para el fondo · Espacio saltar · E usar · C sigilo",
                        "A/D or arrows · W/S for depth · Space to jump · E to use · C to sneak");
                Label(new Rect(28, 102, 760, 32), controls, help);
            }

            if (!string.IsNullOrEmpty(alert))
                Banner(new Rect(225, 152, 510, 32), alert, new Color32(19, 30, 33, 226));
            if (!string.IsNullOrEmpty(hint))
                Banner(new Rect(295, 419, 370, 39), hidden ? Localize("A resguardo · ", "Hidden · ") + hint : hint, ink);
            if (touch && !paused && !rules.Finished) DrawTouchControls(true);

            if (blackout > 0f)
                Box(new Rect(-960, -540, Width * 3, Height * 3), new Color(0.024f, 0.041f, 0.05f, blackout));
            if (paused || rules.Finished)
            {
                Box(new Rect(-960, -540, Width * 3, Height * 3), new Color32(5, 11, 15, 204));
                Box(new Rect(239, 134, 482, 239), ink);
                Box(new Rect(239, 134, 482, 3), gold);
                Label(new Rect(249, 156, 462, 56), paused ? Localize("Pausa", "Paused") :
                    Localize("A salvo", "Safe"), title);
                string message = paused ? Localize("El frío sigue al otro lado.", "It's still cold out there.") :
                    Localize("Fin de la escena · ", "End of scene · ") + FormatTime(time);
                Label(new Rect(249, 225, 462, 38), message, centered);
                Banner(continueButton, paused ? Localize("Continuar", "Continue") :
                    Localize("Jugar otra vez", "Play again"), new Color32(63, 90, 81, 255));
            }
            GUI.color = Color.white;
            GUI.matrix = previous;
        }

        public void DrawExploration(bool paused, bool canReplay, bool canClimb, bool climbing, bool canTakeLantern,
            bool canHide, bool canExitCover, string chapterAction = null, string chapterCaption = null)
        {
            BeginDrawing();
            Banner(pause, "Ⅱ", ink);
            if (paused)
            {
                Box(new Rect(-960, -540, Width * 3, Height * 3), new Color32(5, 11, 15, 204));
                Box(new Rect(295, 176, 370, canReplay ? 245 : 187), ink);
                Label(new Rect(305, 196, 350, 65), Localize("Pausa", "Paused"), title);
                Banner(continueButton, Localize("Continuar", "Continue"), new Color32(63, 90, 81, 255));
                if (canReplay)
                    Banner(replayButton, Localize("Repetir apertura", "Replay opening"), new Color32(42, 61, 68, 255));
            }
            else
            {
                string useLabel = canHide ? Localize("Ocultarse", "Hide") : canExitCover ? Localize("Salir", "Leave") : null;
                if (touch) DrawTouchControls(canTakeLantern || canHide || canExitCover || chapterAction != null,
                    canClimb ? Localize("Trepar", "Climb") : climbing ? Localize("Soltar", "Let go") : null, useLabel);
                if (canTakeLantern || canClimb || climbing || canHide || canExitCover)
                {
                    string tip = canHide
                        ? (touch ? Localize("Escóndete entre las rocas", "Hide between the rocks") :
                            Localize("E o ↑ · Esconderse", "E or ↑ · Hide"))
                        : canExitCover
                        ? (touch ? Localize("Salir del refugio", "Leave the shelter") : Localize("E o ↓ · Salir", "E or ↓ · Leave"))
                        : canTakeLantern
                        ? (touch ? Localize("Recoger farola", "Pick up lantern") :
                            Localize("E o X · Recoger farola", "E or X · Pick up lantern"))
                        : climbing
                        ? Localize("↑ Subir     ↓ Bajar", "↑ Climb up     ↓ Climb down")
                        : touch ? Localize("Trepa por los salientes", "Climb the ledges")
                            : Localize("↑ o Espacio para trepar", "↑ or Space to climb");
                    Box(new Rect(320, 459, 320, 40), ink);
                    Label(new Rect(320, 459, 320, 40), tip, centered);
                }
                else if (chapterAction != null)
                    Banner(new Rect(333, 454, 294, 37), touch ? chapterAction : "E · " + chapterAction, ink);
                if (chapterCaption != null)
                    Banner(new Rect(128, 392, 704, 42), chapterCaption, new Color32(11, 17, 21, 219));
            }
            GUI.color = Color.white;
            GUI.matrix = previous;
        }

        void BeginDrawing()
        {
            Prepare();
            Rect layout = Layout();
            previous = GUI.matrix;
            GUI.matrix = Matrix4x4.TRS(new Vector3(layout.x, layout.y), Quaternion.identity,
                new Vector3(layout.width / Width, layout.height / Height, 1));
        }

        void DrawTouchControls(bool interactive, string jumpLabel = null, string useLabel = null)
        {
            Disc(stick, new Color32(18, 28, 32, 160), true);
            Rect knob = new Rect(stick.center.x + analog.x * 44 - 24, stick.center.y - analog.y * 44 - 24, 48, 48);
            Disc(knob, new Color32(141, 169, 163, 196), false);
            if (interactive)
            {
                Disc(use, new Color32(25, 39, 43, 219), true);
                Label(use, useLabel ?? Localize("Usar", "Use"), centered);
            }
            Disc(jump, new Color32(25, 39, 43, 219), true);
            Label(jump, jumpLabel ?? Localize("Saltar", "Jump"), centered);
            string stealth = Localize("Sigilo", "Sneak");
            Banner(quiet, Quiet ? stealth + " ✓" : stealth, Quiet ? new Color32(68, 100, 85, 235) : ink);
        }

        static string FormatTime(float time)
        {
            int seconds = Mathf.FloorToInt(time);
            return (seconds / 60).ToString("00") + ":" + (seconds % 60).ToString("00");
        }

        void Prepare()
        {
            if (white != null) return;
            white = Texture2D.whiteTexture;
            disk = Circle(false);
            outline = Circle(true);
            title = Style(38, gold, TextAnchor.MiddleCenter, FontStyle.Bold);
            subtitle = Style(17, gray, TextAnchor.MiddleLeft);
            help = Style(15, gray, TextAnchor.MiddleLeft);
            centered = Style(17, Color.white, TextAnchor.MiddleCenter, FontStyle.Bold);
            caption = Style(17, gold, TextAnchor.MiddleLeft, FontStyle.Bold);
        }

        static GUIStyle Style(int size, Color tone, TextAnchor alignment, FontStyle font = FontStyle.Normal)
        {
            return new GUIStyle(GUI.skin.label)
            {
                alignment = alignment, fontSize = size, fontStyle = font, clipping = TextClipping.Clip,
                normal = { textColor = tone }
            };
        }

        static Texture2D Circle(bool hollow)
        {
            const int size = 64;
            var texture = new Texture2D(size, size, TextureFormat.RGBA32, false) { filterMode = FilterMode.Bilinear };
            var pixels = new Color32[size * size];
            for (int y = 0; y < size; y++)
            for (int x = 0; x < size; x++)
            {
                float radius = new Vector2(x - 31.5f, y - 31.5f).magnitude;
                float alpha = Mathf.Clamp01(31.5f - radius);
                if (hollow) alpha *= Mathf.Clamp01(radius - 28.7f);
                pixels[y * size + x] = new Color32(255, 255, 255, (byte)(alpha * 255));
            }
            texture.SetPixels32(pixels);
            texture.Apply(false, true);
            return texture;
        }

        void Disc(Rect r, Color color, bool stroke)
        {
            GUI.color = color;
            GUI.DrawTexture(r, disk);
            if (stroke)
            {
                GUI.color = gold;
                GUI.DrawTexture(r, outline);
            }
            GUI.color = Color.white;
        }

        void Box(Rect r, Color color)
        {
            GUI.color = color;
            GUI.DrawTexture(r, white);
            GUI.color = Color.white;
        }

        void Banner(Rect r, string text, Color color)
        {
            Box(r, color);
            Label(r, text, centered);
        }

        static void Label(Rect r, string text, GUIStyle style) => GUI.Label(r, text, style);

        public void Release()
        {
            if (disk != null) Object.Destroy(disk);
            if (outline != null) Object.Destroy(outline);
        }
    }
}
