using System;
using UnityEngine;
using Object = UnityEngine.Object;
using static GameTwo.GameLanguage;

namespace GameTwo
{
    internal sealed class ForestServiceChapter : IDisposable
    {
        enum Boss { Unseen, Watching, Lured, OnDeck, Returning, Striking, Defeat, Falling, Gone }
        enum Cart { Parked, Moving, DeadEnd, Returning, Docked }
        enum Control { None, Bell, Bridge, Radio, Switch, Brake, Crank, Knock }

        const float SpanStart = 7.81f;
        const float SpanEnd = 12.51f;
        const float GateX = 30.06f;
        const float GateClearance = 1.045f;
        static readonly Vector3 ChapterStart = new Vector3(116f, 7.80f, 0f);
        static readonly Vector3 Bell = new Vector3(6.94f, 0f, -.98f);
        static readonly Vector3 BridgeLever = new Vector3(13.36f, 0f, -1.21f);
        static readonly Vector3 Watch = new Vector3(17.88f, 0f, 1.10f);
        static readonly Vector3 Deck = new Vector3(10.30f, 0f, 1.10f);
        static readonly Vector3 Radio = new Vector3(16.37f, 0f, 1.14f);
        static readonly Vector3 TrackSwitch = new Vector3(22.78f, 0f, -.52f);
        static readonly Vector3 Crank = new Vector3(28.76f, 0f, -1.34f);
        static readonly Vector3 Booth = new Vector3(34.10f, 0f, 1.88f);
        static readonly string[] RadioSpanish = {
            "Control, 23:17. Última niña fuera. Cierre la salida de servicio.",
            "Puesto de carga, 23:18. Alto. Hay una niña junto a la noria.",
            "Repita su nombre. La salida ya está cerrada."
        };
        static readonly string[] RadioEnglish = {
            "Control, 11:17 p.m. Last girl out. Close the service gate.",
            "Loading yard, 11:18 p.m. Wait. There is a girl by the Ferris wheel.",
            "Repeat her name. The gate is already locked."
        };

        readonly Transform root, deck, bridgeLever, cart, gate, switchHandle;
        readonly Vector3 cartStart, gateStart, switchStart;
        readonly Quaternion deckRest, leverRest, switchRest;
        readonly BoxCollider deckFloor, bossStop, lampStop, gateStop, opening, cartBody;
        readonly Light radioLamp, boothLamp, switchLamp;
        readonly AudioSource effects, radio;
        readonly AudioClip knock, bell, metal, collapse, radioNoise;
        readonly AudioClip[][] transmissions;
        readonly LumberjackEncounter lumberjack;
        readonly Transform ghost;
        readonly Light ghostLight;
        readonly Material eyeMaterial, wheelMaterial;
        Boss boss;
        Cart wagon;
        float bossTime, cartTime, gateHeight, gateTrial, hitFade, noticeTime, radioTime, reveal;
        float peekTime, answerTime;
        int radioLine = -1;
        int knocks;
        bool radioHeard, straightTrack, brakeReleased, gateRaised, revealed, answered;
        string notice;
        Vector3 fallOrigin, cartFrom;
        Quaternion fallFacing;

        public ForestServiceChapter(Transform owner, LumberjackEncounter encounter, float riverOffset)
        {
            lumberjack = encounter;
            root = Object.Instantiate(Resources.Load<GameObject>("Capitulo/PuestoDeCarga"),
                ChapterStart + Vector3.right * riverOffset, Quaternion.identity, owner).transform;
            root.name = "Puesto de carga · Entrada de servicio";
            deck = Find("TableroBasculante");
            bridgeLever = Find("PalancaPuente");
            cart = Find("Vagoneta");
            gate = Find("Rastrillo");
            switchHandle = Find("Desvio");
            ForestServicePlate.Place(root, new Vector3(15.81f, .62f, 1.253f),
                Quaternion.Euler(0f, -4f, 2f), .80f);
            deckRest = deck.rotation;
            leverRest = bridgeLever.rotation;
            switchRest = switchHandle.rotation;
            switchStart = switchHandle.position;
            cartStart = cart.position;
            gateStart = gate.position;
            Bounds cartBounds = BoundsOf(cart.GetComponentsInChildren<Renderer>());
            cartBody = Solid("Colisión · Vagoneta", cartBounds.center - Origin, cartBounds.size);
            cartBody.transform.SetParent(cart, true);

            Solid("Acceso al patio", new Vector3((1.19f+SpanStart)/2f,-.19f,0f),
                new Vector3(SpanStart-1.19f,.38f,4.85f));
            Solid("Patio de servicio", new Vector3((39.80f+SpanEnd)/2f,-.19f,0f),
                new Vector3(39.80f-SpanEnd,.38f,4.85f));
            Solid("Pasadizo por debajo", new Vector3(10.11f,-.12f,-1.5f), new Vector3(5.48f,.22f,1.53f));
            Solid("Viga baja", new Vector3(8.09f,1.16f,-1.5f), new Vector3(.58f,.23f,1.61f));
            Solid("Separación del puente", new Vector3(10.40f,.69f,-.54f), new Vector3(5.30f,1.40f,.13f));
            Solid("Baranda trasera", new Vector3(10.1f,.57f,2.28f), new Vector3(5.8f,1.2f,.20f));
            Solid("Baranda junto al barranco", new Vector3(10.1f,.44f,-2.24f), new Vector3(5.8f,.96f,.16f));
            deckFloor = Solid("Tablero de carga transitable", new Vector3(10.20f,-.17f,1.03f), new Vector3(4.73f,.32f,2.14f));
            Solid("Pilares de la entrada, frente", new Vector3(GateX,1.5f,-2.05f), new Vector3(.75f,3.0f,.66f));
            Solid("Pilares de la entrada, fondo", new Vector3(GateX,1.5f,2.05f), new Vector3(.75f,3.0f,.66f));
            opening = Solid("Rastrillo", new Vector3(GateX,1.48f,0f), new Vector3(.24f,2.96f,4.06f));
            gateStop = Solid("Seguro de la entrada", new Vector3(GateX,.95f,0f), new Vector3(.24f,4.7f,5.25f));
            bossStop = Solid("Paso bloqueado por el leñador", new Vector3(14.87f,1.0f,0f), new Vector3(.25f,4.6f,5.25f));
            lampStop = Solid("Acceso oscuro", new Vector3(3.76f,1.25f,0f), new Vector3(.20f,4.75f,5.25f));
            Solid("Cerca del final del capítulo", new Vector3(37.5f,1.41f,0f), new Vector3(.26f,3.60f,5.25f));

            LightAt("Farol muerto de la cabecera", new Vector3(7.6f,2.55f,-1.42f), new Color(.42f,.62f,.80f), .77f, 5.4f);
            LightAt("Reflejo frío bajo el puente", new Vector3(10.20f,-2.4f,.84f), new Color(.28f,.50f,.70f), .53f, 6.5f);
            LightAt("Poste de llegada", new Vector3(13.3f,2.65f,-.92f), new Color(.46f,.62f,.77f), .97f, 6.3f);
            radioLamp = LightAt("Válvula de la radio", Radio + new Vector3(0,.96f,-.15f), new Color(.81f,.26f,.086f), .71f, 2.8f);
            LightAt("Reflejo del cuño de servicio", new Vector3(15.54f, 1.13f, .49f), new Color(.62f,.70f,.79f), .92f, 2.6f);
            switchLamp = LightAt("Señal de aguja", TrackSwitch + new Vector3(0,.63f,-.17f),
                new Color(.61f,.19f,.08f), .69f, 1.8f);
            boothLamp = LightAt("Taquilla cerrada", Booth + new Vector3(.05f,1.52f,-.18f),
                new Color(.49f,.62f,.72f), .71f, 3.75f);
            LightAt("Luz sobre el rastrillo", new Vector3(GateX,3.42f,-1.28f),
                new Color(.53f,.59f,.72f), .81f, 7.5f);

            wheelMaterial = new Material(Resources.Load<Shader>("Capitulo/NoriaAPenumbras"));
            var wheel = Object.Instantiate(Resources.Load<GameObject>("Portada/Noria-Maqueta"), root);
            wheel.name = "Noria inmóvil tras la taquilla";
            Vector3 site = World(new Vector3(42.4f,-.43f,10.8f));
            wheel.transform.position = site;
            wheel.transform.rotation = Quaternion.Euler(0, -14f, 0) * wheel.transform.rotation;
            Transform[] structure = wheel.GetComponentsInChildren<Transform>(true);
            Transform rotor = Array.Find(structure, part => part.name == "Rotor");
            Transform hub = Array.Find(structure, part => part.name == "DireccionEje");
            if (rotor && hub)
            {
                Vector3 axle = (hub.position - rotor.position).normalized;
                if (Mathf.Abs(axle.y) > .12f)
                {
                    Vector3 towardYard = new Vector3(-.18f,0f,-.98f);
                    if (Vector3.Dot(axle,towardYard) < 0f) towardYard = -towardYard;
                    wheel.transform.rotation = Quaternion.FromToRotation(axle,towardYard) * wheel.transform.rotation;
                }
            }
            Renderer[] wheelParts = wheel.GetComponentsInChildren<Renderer>();
            if (wheelParts.Length > 0)
            {
                Bounds bounds = BoundsOf(wheelParts);
                wheel.transform.localScale *= 11.70f / Mathf.Max(.1f, bounds.size.y);
                bounds = BoundsOf(wheelParts);
                wheel.transform.position += site - new Vector3(bounds.center.x,bounds.min.y,bounds.center.z);
                foreach (Renderer part in wheelParts)
                    part.sharedMaterials = Array.ConvertAll(part.sharedMaterials, _ => wheelMaterial);
            }

            ghost = new GameObject("Ojos tras la cortina").transform;
            ghost.SetParent(root, false);
            ghost.position = World(Booth + new Vector3(.29f,1.31f,-.19f));
            eyeMaterial = new Material(Resources.Load<Shader>("Capitulo/BrilloTaquilla"));
            for (int side = -1; side <= 1; side += 2)
            {
                GameObject eye = GameObject.CreatePrimitive(PrimitiveType.Sphere);
                eye.name = "Reflejo amarillo";
                eye.GetComponent<Collider>().enabled = false;
                Object.Destroy(eye.GetComponent<Collider>());
                eye.GetComponent<MeshRenderer>().sharedMaterial = eyeMaterial;
                eye.transform.SetParent(ghost, false);
                eye.transform.localPosition = new Vector3(side*.054f,0f,-.51f);
                eye.transform.localScale = new Vector3(.036f,.025f,.023f);
            }
            ghostLight = LightAt("Silueta detrás del cristal", Booth + new Vector3(.29f,1.29f,-.16f),
                new Color(.76f,.44f,.11f), .46f, .67f);
            ghostLight.transform.SetParent(ghost, true);
            ghost.gameObject.SetActive(false);

            effects = Source("Ecos y mecanismos", Bell);
            radio = Source("Grabación del puesto", Radio);
            knock = LaundryAudio.Grain("Toque en la madera", .295f, 203, 280, .52f, 104);
            bell = LaundryAudio.Grain("Campana del puente", 1.18f, 173, 1150, .63f, 471);
            metal = LaundryAudio.Grain("Arrastre de hierro", .72f, 513, 855, .42f, 165);
            collapse = LaundryAudio.Grain("Tablero partido", 1.52f, 637, 390, .75f, 53);
            radioNoise = LaundryAudio.Grain("Chasquido de la radio", .44f, 941, 2600, .49f, 0);
            transmissions = new AudioClip[2][];
            for (int language = 0; language < 2; language++)
            {
                transmissions[language] = new AudioClip[RadioSpanish.Length];
                for (int line = 0; line < RadioSpanish.Length; line++)
                    transmissions[language][line] = Resources.Load<AudioClip>(
                        "Capitulo/Radio-" + (language == 0 ? "es" : "en") + line);
            }
        }

        internal bool BlocksMovement => boss == Boss.Defeat || wagon is Cart.Moving or Cart.Returning;
        internal bool Danger => boss is Boss.Lured or Boss.OnDeck or Boss.Striking;
        internal float HitFade => hitFade;
        internal float Reveal => reveal;

        internal string ActionLabel(Vector3 position) => FindControl(position - Origin) switch
        {
            Control.Bell => Localize("Tocar campana", "Ring bell"),
            Control.Bridge => Localize("Bascular puente", "Tip bridge"),
            Control.Radio => Localize("Escuchar radio", "Listen to radio"),
            Control.Switch => Localize("Mover aguja", "Switch track"),
            Control.Brake => Localize("Soltar freno", "Release brake"),
            Control.Crank => Localize("Girar manivela", "Turn crank"),
            Control.Knock => Localize("Responder los golpes", "Knock back"),
            _ => null
        };

        internal string Caption(Vector3 position)
        {
            if (radioLine >= 0) return (IsEnglish ? RadioEnglish : RadioSpanish)[radioLine];
            if (noticeTime > 0f) return notice;
            Vector3 point = position - Origin;
            if (!lumberjack.Carrying && point.x > 1.80f && point.y > -.50f)
                return Localize("La farola quedó junto al refugio.", "The lantern is still by the shelter.");
            if (boss is Boss.Lured or Boss.OnDeck && point.x > 5.4f && point.x < 12.7f && point.z < -.57f)
                return Localize("Pasa agachado bajo la viga.", "Crouch beneath the beam.");
            if (boss == Boss.Gone && point.x > 14.5f && point.x < 19f && !radioHeard)
                return Localize("Hay una grabación en el puesto.", "There is a recording in the booth.");
            if (gateRaised && point.x > 28.1f && point.x < 31f)
                return Localize("Pasa agachado bajo el rastrillo.", "Crouch beneath the gate.");
            return null;
        }

        internal void Advance(LaundryDoll player, Vector2 input, bool use, float dt)
        {
            if (dt <= 0f) return;
            Vector3 point = player.Position - Origin;
            noticeTime = Mathf.Max(0f, noticeTime - dt);
            if (lumberjack.Carrying && lampStop.enabled) lampStop.enabled = false;
            if (boss == Boss.Unseen && point.x > 3.05f && point.y > -.4f &&
                lumberjack.BeginBridge(World(Watch)))
            {
                Enter(Boss.Watching);
                Tell("Algo se mueve al otro lado del puente.", "Something moves beyond the bridge.", 2.7f);
                Play(knock, Deck);
            }

            if (use && player.Grounded)
                Operate(FindControl(point));
            TryPushCart(player, input);
            TickBoss(player, point, dt);
            TickCart(player, dt);
            TickGate(dt);
            TickRadio(dt);
            TickReveal(point, dt);
            if (point.x > 3.8f && point.y < -3.0f && boss != Boss.Defeat)
                player.Teleport(World(boss == Boss.Gone ? new Vector3(15.28f,.045f,-1.15f) : new Vector3(4.67f,.045f,-1.25f)));
        }

        Control FindControl(Vector3 point)
        {
            if (point.y is < -.20f or > 1.20f || BlocksMovement) return Control.None;
            if (boss is Boss.Watching or Boss.Returning && Within(point, Bell, 1.05f)) return Control.Bell;
            if (boss is Boss.Lured or Boss.OnDeck && Within(point, BridgeLever, .92f)) return Control.Bridge;
            if (boss != Boss.Gone) return Control.None;
            if (radioLine < 0 && Within(point,Radio,1.05f)) return Control.Radio;
            if (!gateRaised && wagon != Cart.Docked && Within(point, TrackSwitch, .91f)) return Control.Switch;
            if (!brakeReleased && wagon == Cart.Parked && Within(point, cart.position - Origin, 1.05f))
                return Control.Brake;
            if (!gateRaised && Within(point,Crank,.95f)) return Control.Crank;
            if (revealed && !answered && peekTime > 2.25f && Within(point, Booth + Vector3.back*.85f, 1.18f))
                return Control.Knock;
            return Control.None;
        }

        void Operate(Control control)
        {
            switch (control)
            {
                case Control.Bell:
                    Play(bell, Bell);
                    Enter(Boss.Lured);
                    break;
                case Control.Bridge:
                    if (boss != Boss.OnDeck)
                    {
                        Tell("Espera a que pise el tablero.", "Wait for him to step onto the deck.");
                        break;
                    }
                    fallOrigin = lumberjack.BridgePosition;
                    fallFacing = lumberjack.BridgeFacing;
                    deckFloor.enabled = false;
                    Enter(Boss.Falling);
                    Play(collapse, Deck);
                    break;
                case Control.Radio:
                    BeginRadioLine(0);
                    break;
                case Control.Switch:
                    straightTrack = !straightTrack;
                    switchLamp.color = straightTrack ? new Color(.40f,.64f,.51f) : new Color(.61f,.19f,.08f);
                    switchHandle.SetPositionAndRotation(switchStart, Quaternion.AngleAxis(straightTrack ? -15f : 0f,
                        Vector3.up) * switchRest);
                    Play(metal, TrackSwitch, .49f);
                    if (straightTrack) Tell("La vía recta pasa bajo el rastrillo.", "The straight track runs under the gate.");
                    else Tell("El desvío termina contra el muro.", "The siding ends at the wall.");
                    break;
                case Control.Brake:
                    brakeReleased = true;
                    Play(metal, cart.position - Origin, .55f);
                    break;
                case Control.Crank:
                    if (wagon == Cart.Docked && !radioHeard)
                        Tell("Vuelve al puesto. La radio sigue encendida.", "Go back to the booth. The radio is still on.", 3f);
                    else if (wagon == Cart.Docked)
                    {
                        gateRaised = true;
                        Play(metal, Crank);
                    }
                    else
                    {
                        gateTrial = 1.4f;
                        Play(metal, Crank);
                        Tell("El rastrillo cae al soltar la manivela.", "The gate drops when the crank is released.", 2.9f);
                    }
                    break;
                case Control.Knock:
                    answered = true;
                    answerTime = .32f;
                    Play(knock, Booth + Vector3.back*.85f);
                    break;
            }
        }

        void TickBoss(LaundryDoll player, Vector3 point, float dt)
        {
            bossTime += dt;
            hitFade = Mathf.MoveTowards(hitFade, boss == Boss.Defeat && bossTime > 1.20f ? 1f : 0f, dt * 2.35f);
            if (boss is Boss.Watching or Boss.Lured or Boss.OnDeck or Boss.Returning &&
                point.x > 7.55f && point.x < 14.5f && point.z > -.38f && point.y > -.45f &&
                Within(lumberjack.BridgePosition - Origin, point, 3.55f))
            {
                Enter(Boss.Striking);
                return;
            }

            switch (boss)
            {
                case Boss.Watching:
                    lumberjack.ListenOnBridge(World(Deck), dt);
                    break;
                case Boss.Lured:
                    if (bossTime < .65f) lumberjack.ListenOnBridge(World(Bell), dt);
                    else if (lumberjack.ApproachBridge(World(Deck), true, dt)) Enter(Boss.OnDeck);
                    break;
                case Boss.OnDeck:
                    lumberjack.ListenOnBridge(World(Bell), dt);
                    if (bossTime > 6.8f) Enter(Boss.Returning);
                    break;
                case Boss.Returning:
                    if (lumberjack.ApproachBridge(World(Watch), false, dt)) Enter(Boss.Watching);
                    break;
                case Boss.Striking:
                    if (lumberjack.AttackOnBridge(player.Position, dt) &&
                        point.z > -.38f && point.y > -.45f && Within(lumberjack.BridgePosition - Origin, point, 3.8f))
                    {
                        player.BeginKnockdown(lumberjack.BridgePosition);
                        Enter(Boss.Defeat);
                    }
                    else if (lumberjack.BridgeAttackEnded) Enter(Boss.Returning);
                    break;
                case Boss.Defeat:
                    player.SampleKnockdown(bossTime, dt);
                    if (bossTime > player.KnockdownDuration + .25f)
                    {
                        player.Teleport(World(new Vector3(4.67f,.042f,-1.37f)));
                        Enter(Boss.Returning);
                    }
                    break;
                case Boss.Falling:
                    deck.rotation = Quaternion.AngleAxis(Mathf.SmoothStep(0f, 87f, Mathf.Clamp01(bossTime / .85f)),
                        Vector3.forward) * deckRest;
                    bridgeLever.rotation = Quaternion.AngleAxis(-40f, Vector3.forward) * leverRest;
                    lumberjack.FallFromBridge(fallOrigin, fallFacing, bossTime, dt);
                    if (bossTime > 1.56f)
                    {
                        bossStop.enabled = false;
                        Enter(Boss.Gone);
                    }
                    break;
            }
        }

        void Enter(Boss state)
        {
            boss = state;
            bossTime = 0f;
        }

        void TryPushCart(LaundryDoll player, Vector2 input)
        {
            if (boss != Boss.Gone || !brakeReleased || wagon is not (Cart.Parked or Cart.DeadEnd))
                return;

            bool reverse = wagon == Cart.DeadEnd;
            if (!player.Presses(cartBody, input, reverse ? Vector3.left : Vector3.right)) return;
            cartFrom = cart.position;
            cartTime = 0f;
            wagon = reverse ? Cart.Returning : Cart.Moving;
            Play(metal, cart.position - Origin, .75f);
        }

        void TickCart(LaundryDoll player, float dt)
        {
            if (wagon is not (Cart.Moving or Cart.Returning)) return;
            cartTime += dt;
            bool reverse = wagon == Cart.Returning;
            float distance = reverse || !straightTrack ? 5.80f : 9.55f;
            float progress = Mathf.Clamp01(cartTime * 1.30f / distance);
            Vector3 destination = reverse ? cartStart :
                World(straightTrack ? new Vector3(GateX,0f,.91f) : new Vector3(26.53f,0f,1.74f));
            if (!reverse && straightTrack)
                destination.y = cartStart.y;
            cart.position = Vector3.Lerp(cartFrom,destination,progress);
            Vector3 beside = cart.position + new Vector3(reverse ? .48f : -.57f,0f,-.97f);
            player.MoveInCover(beside,false,dt);
            if (progress < 1f) return;
            wagon = reverse ? Cart.Parked : straightTrack ? Cart.Docked : Cart.DeadEnd;
            Play(metal, cart.position - Origin, .63f);
            if (wagon == Cart.Docked) Tell("La vagoneta sostendrá el rastrillo.", "The cart will hold the gate.", 3f);
            if (wagon == Cart.DeadEnd) Tell("La vía equivocada. Puedes regresar la vagoneta.",
                "Wrong track. You can roll the cart back.", 3f);
        }

        void TickGate(float dt)
        {
            gateTrial = Mathf.Max(0f, gateTrial - dt);
            float target = gateRaised ? GateClearance : gateTrial > .43f ? 1.28f : 0f;
            gateHeight = Mathf.MoveTowards(gateHeight, target, (gateTrial > 0f || gateRaised ? 1.07f : 4.1f) * dt);
            gate.position = gateStart + Vector3.up * gateHeight;
            opening.center = Vector3.up * gateHeight;
            if (gateRaised && gateHeight >= GateClearance - .01f)
                gateStop.enabled = false;
        }

        void TickRadio(float dt)
        {
            if (radioLine < 0) return;
            radioTime -= dt;
            radioLamp.intensity = .37f + .31f * Mathf.Abs(Mathf.Sin(radioTime*23f));
            if (radioTime > 0f) return;
            if (radioLine + 1 < RadioSpanish.Length) BeginRadioLine(radioLine+1);
            else
            {
                radioLine = -1;
                radioHeard = true;
                radioLamp.intensity = .35f;
                Play(knock, Radio, .32f);
            }
        }

        void BeginRadioLine(int line)
        {
            radioLine = line;
            radio.PlayOneShot(radioNoise, .44f);
            AudioClip clip = transmissions[IsEnglish ? 1 : 0][line];
            if (clip) radio.PlayOneShot(clip, .88f);
            radioTime = clip ? clip.length + .43f : 4.7f;
        }

        void TickReveal(Vector3 point, float dt)
        {
            if (gateRaised && point.x > 31.70f) revealed = true;
            reveal = Mathf.MoveTowards(reveal, revealed ? 1f : 0f, .63f*dt);
            if (!revealed) return;
            peekTime += dt;
            if (knocks < 2 && peekTime > (knocks == 0 ? .58f : .90f))
            {
                Play(knock, Booth, .83f);
                knocks++;
            }
            bool eyes = peekTime is > .88f and < 2.38f;
            if (ghost.gameObject.activeSelf != eyes) ghost.gameObject.SetActive(eyes);
            if (eyes)
            {
                ghost.position = World(Booth + new Vector3(.29f + Mathf.SmoothStep(0f,.53f,
                    Mathf.InverseLerp(1.42f,2.38f,peekTime)),1.31f,-.19f));
                ghostLight.intensity = .45f * Mathf.Clamp01((2.38f-peekTime)*5f);
            }
            boothLamp.intensity = peekTime > 2.45f ? .23f : .55f + .21f*Mathf.Abs(Mathf.Sin(peekTime*31f));
            if (answerTime > 0f)
            {
                answerTime -= dt;
                if (answerTime <= 0f) Play(knock, Booth + Vector3.back*.85f, .91f);
            }
        }

        BoxCollider Solid(string name, Vector3 position, Vector3 size)
        {
            var holder = new GameObject(name);
            holder.transform.SetParent(root, false);
            holder.transform.SetPositionAndRotation(World(position), Quaternion.identity);
            BoxCollider box = holder.AddComponent<BoxCollider>();
            box.size = size;
            return box;
        }

        Light LightAt(string name, Vector3 position, Color color, float intensity, float range)
        {
            GameObject holder = new GameObject(name);
            holder.transform.SetParent(root, false);
            holder.transform.position = World(position);
            Light light = holder.AddComponent<Light>();
            light.type = LightType.Point;
            light.color = color;
            light.intensity = intensity;
            light.range = range;
            light.shadows = LightShadows.None;
            return light;
        }

        AudioSource Source(string name, Vector3 position)
        {
            var holder = new GameObject(name);
            holder.transform.SetParent(root, false);
            holder.transform.position = World(position);
            AudioSource source = holder.AddComponent<AudioSource>();
            source.playOnAwake = false;
            source.spatialBlend = .85f;
            source.minDistance = 2.3f;
            source.maxDistance = 23f;
            source.dopplerLevel = 0f;
            return source;
        }

        void Play(AudioClip sound, Vector3 point, float volume = 1f)
        {
            effects.transform.position = World(point);
            effects.PlayOneShot(sound, volume);
        }

        void Tell(string spanish, string english, float time = 2.3f)
        {
            notice = Localize(spanish, english);
            noticeTime = time;
        }

        Transform Find(string child) => Array.Find(root.GetComponentsInChildren<Transform>(true), item => item.name == child);
        Vector3 Origin => root.position;
        Vector3 World(Vector3 local) => Origin + local;
        static Bounds BoundsOf(Renderer[] parts)
        {
            Bounds bounds = parts[0].bounds;
            for (int i = 1; i < parts.Length; i++) bounds.Encapsulate(parts[i].bounds);
            return bounds;
        }
        static bool Within(Vector3 a, Vector3 b, float radius) =>
            new Vector2(a.x-b.x, a.z-b.z).sqrMagnitude < radius*radius;

        public void Dispose()
        {
            Object.Destroy(knock);
            Object.Destroy(bell);
            Object.Destroy(metal);
            Object.Destroy(collapse);
            Object.Destroy(radioNoise);
            Object.Destroy(eyeMaterial);
            Object.Destroy(wheelMaterial);
            if (root) Object.Destroy(root.gameObject);
        }
    }
}
