using System.Collections.Generic;
using UnityEngine;
using static GameTwo.GameLanguage;

namespace GameTwo
{
    internal sealed class LaundrySet
    {
        internal sealed class Station
        {
            public StationKind Kind;
            public Vector3 Point;
            public Transform Art;
        }

        public const float GapNear = 48.1f;
        public const float GapFar = 49.62f;
        public readonly List<Station> Stations = new List<Station>();
        public readonly List<Light> WorkLights = new List<Light>();
        public readonly Transform Root;
        public readonly Material Iron, Brass, Alert;
        readonly Material stone, tile, seam, wall, plaster, pipe, water, ripple, cloth, warning, lamp, rubber, rust;
        readonly bool mobile;
        Shader shader;
        public Transform Gate { get; private set; }
        public Transform Fuse { get; private set; }
        public Transform Key { get; private set; }
        public Transform ExitDoor { get; private set; }

        static Color32 Swatch(byte r, byte g, byte b) => new Color32(r, g, b, 255);

        public LaundrySet(Transform parent, bool mobile)
        {
            this.mobile = mobile;
            Root = Pivot(parent, "Lavandería", Vector3.zero);
            shader = Resources.Load<Shader>("LaundrySurface") ?? Shader.Find("Standard");
            Iron = Clay("Acero húmedo", Swatch(64, 78, 80), .43f);
            Brass = Clay("Latón gastado", Swatch(167, 119, 62), .37f);
            Alert = Glow("Brasa del visor", Swatch(246, 103, 40), 1.6f);
            stone = Clay("Cemento oscuro", Swatch(65, 72, 68), .16f);
            tile = Clay("Cerámica gris verdosa", Swatch(101, 112, 106), .34f);
            seam = Clay("Juntas de la cerámica", Swatch(50, 65, 60));
            wall = Clay("Pared húmeda", Swatch(66, 84, 81));
            plaster = Clay("Pintura descascarada", Swatch(122, 129, 116));
            pipe = Clay("Tuberías de cobre", Swatch(107, 87, 72), .28f);
            water = Clay("Agua estancada", Swatch(57, 104, 111), .89f);
            ripple = Clay("Vetas de agua", Swatch(91, 136, 139), .72f);
            cloth = Clay("Lona envejecida", Swatch(106, 121, 109));
            warning = Clay("Pintura de seguridad", Swatch(191, 143, 68), .25f);
            lamp = Glow("Pantalla ámbar", Swatch(255, 200, 110), 1.55f);
            rubber = Clay("Goma oscura", Swatch(37, 52, 50));
            rust = Clay("Manchas de óxido", Swatch(97, 61, 48));
            Build();
        }

        public Material Clay(string name, Color color, float gloss = .08f)
        {
            var material = new Material(shader) { name = name, color = color, enableInstancing = true };
            if (mobile) material.EnableKeyword("LAUNDRY_MOBILE");
            if (material.HasProperty("_Glossiness")) material.SetFloat("_Glossiness", gloss);
            if (material.HasProperty("_Smoothness")) material.SetFloat("_Smoothness", gloss);
            return material;
        }

        Material Glow(string name, Color color, float strength)
        {
            Material material = Clay(name, color);
            material.EnableKeyword("_EMISSION");
            material.SetColor("_EmissionColor", color * strength);
            return material;
        }

        public Transform Pivot(Transform parent, string name, Vector3 point)
        {
            var entity = new GameObject(name);
            entity.transform.SetParent(parent, false);
            entity.transform.localPosition = point;
            return entity.transform;
        }

        public Transform Form(Transform parent, string name, PrimitiveType shape, Vector3 position, Vector3 size,
            Material material, bool solid = false)
        {
            var entity = GameObject.CreatePrimitive(shape);
            entity.name = name;
            entity.transform.SetParent(parent, false);
            entity.transform.localPosition = position;
            entity.transform.localScale = size;
            entity.GetComponent<Renderer>().sharedMaterial = material;
            if (!solid)
            {
                var collider = entity.GetComponent<Collider>();
                collider.enabled = false;
                Object.Destroy(collider);
            }
            return entity.transform;
        }

        Transform Box(Transform parent, string name, float x, float y, float z, float width, float height, float depth,
            Material material, bool solid = false)
        {
            return Form(parent, name, PrimitiveType.Cube, new Vector3(x, y, z),
                new Vector3(width, height, depth), material, solid);
        }

        public Light Lamp(Transform parent, Vector3 position, Color color, float range, float intensity)
        {
            var source = Pivot(parent, "Luz", position).gameObject.AddComponent<Light>();
            source.type = LightType.Point;
            source.color = color;
            source.range = range;
            source.intensity = intensity;
            return source;
        }

        void Build()
        {
            var masonry = Pivot(Root, "Estructura y baldosas", Vector3.zero);
            Slab(masonry, -5, GapNear);
            Slab(masonry, GapFar, 98);
            Box(masonry, "Foso de mantenimiento", 49.1f, -3.6f, 0, 4f, 1f, 5.8f, tile, true);
            Box(masonry, "Muro trasero", 46.5f, 2.25f, 3.1f, 103f, 4.5f, .26f, wall);
            Box(masonry, "Rodapié de cerámica", 46.5f, .24f, 2.95f, 103f, .49f, .09f, seam);
            Box(masonry, "Cenefa pálida", 46.5f, 2.24f, 2.94f, 103f, .13f, .12f, plaster);
            Box(masonry, "Canaleta", 46.5f, 3.56f, 2.78f, 102f, .13f, .14f, pipe);
            Box(masonry, "Tubo de retorno", 46.5f, 3.78f, 2.70f, 102f, .15f, .13f, Iron);
            for (int x = 0; x < 100; x += 5)
            {
                Box(masonry, "Costilla húmeda", x, 2.24f, 2.95f, .28f, 4.48f, .35f, stone);
                Box(masonry, "Puntal exterior", x - .6f, -.78f, -2.75f, .28f, 1.1f, .25f, Iron);
                Box(masonry, "Óxido del anclaje", x + .38f, .44f, 2.959f, .32f, .54f, .015f, rust);
            }
            Box(masonry, "Pared de entrada", -2.3f, 1.6f, 0, .25f, 3.2f, 5.4f, stone, true);

            Window(3.8f);
            Window(25.7f);
            Window(51.2f);
            Window(78.2f);
            CeilingLight(7f, false);
            CeilingLight(17.6f, false);
            CeilingLight(28.5f, true);
            CeilingLight(42.8f, true);
            CeilingLight(57f, true);
            CeilingLight(72.1f, true);
            CeilingLight(89f, true);
            Lamp(Root, new Vector3(7, 2.3f, -3), Swatch(139, 198, 233), 14, .51f);
            Lamp(Root, new Vector3(49, 1.6f, -1.6f), Swatch(69, 134, 142), 6.8f, .70f);

            for (int i = 0; i < 11; i++)
                Washer(i < 6 ? 26.1f + 3.42f * i : 54f + 3.25f * (i - 6), 2.05f, i);
            Workbench(13.3f, -.9f);
            Workbench(32f, -.9f);
            Workbench(41.7f, -.95f);
            Workbench(56.8f, -.95f);
            HangingLaundry(35f, 1.25f);
            HangingLaundry(63f, 1.55f);
            HangingLaundry(76f, 1.15f);
            Marking(18.72f, Localize("01 / T A B L E R O", "01 / F U S E  B O X"));
            Marking(44.3f, Localize("02 / C A N A L", "02 / C H A N N E L"));
            Marking(92.4f, Localize("03 / S A L I D A", "03 / E X I T"));
            Puddle(27f, 34.9f);
            Puddle(36.85f, 46.45f);
            Puddle(74.2f, 82.2f);
            for (int i = 0; i < 2; i++)
                Box(Root, "Franja del borde", i == 0 ? GapNear - .17f : GapFar + .17f,
                    .013f, -.94f, .18f, .022f, 3.15f, warning);

            MakeStations();
            RenderSettings.fog = true;
            RenderSettings.fogMode = FogMode.Linear;
            RenderSettings.fogColor = Swatch(25, 39, 49);
            RenderSettings.fogStartDistance = 8.5f;
            RenderSettings.fogEndDistance = mobile ? 31f : 40f;
            RenderSettings.ambientMode = UnityEngine.Rendering.AmbientMode.Flat;
            RenderSettings.ambientLight = Swatch(111, 128, 145);
            RenderSettings.reflectionIntensity = .18f;
            var fill = Pivot(Root, "Luz fría difusa", Vector3.zero).gameObject.AddComponent<Light>();
            fill.type = LightType.Directional;
            fill.color = Swatch(160, 198, 218);
            fill.intensity = mobile ? .55f : .64f;
            fill.transform.rotation = Quaternion.Euler(33f, 48f, 0);
            fill.shadows = mobile ? LightShadows.None : LightShadows.Hard;
        }

        void Slab(Transform parent, float from, float to)
        {
            Box(parent, "Forjado", (from + to) * .5f, -.36f, 0, to - from, .72f, 5.5f, stone, true);
            for (float x = from + .9f; x < to - .25f; x += 1.8f)
            {
                float w = Mathf.Min(1.76f, 2f * (to - x - .016f));
                for (int j = -1; j <= 1; j++)
                    Box(parent, "Baldosa", x, .002f, j * 1.76f, w, .015f, 1.73f, ((int)(x + 11) + j) % 5 == 0 ? seam : tile);
            }
        }

        void Window(float x)
        {
            var frame = Pivot(Root, "Ventana alta", new Vector3(x, 3.34f, 2.91f));
            Material frost = Glow("Cristal de noche", Swatch(131, 192, 213), .69f);
            Box(frame, "Alféizar", 0, -.71f, -.16f, 2.01f, .15f, .44f, stone);
            Box(frame, "Marco", 0, 0, -.045f, 1.85f, 1.39f, .10f, Iron);
            Box(frame, "Vidrio", 0, 0, -.103f, 1.65f, 1.19f, .021f, frost);
            for (int i = -1; i <= 1; i++)
                Box(frame, "Montante", i * .42f, 0, -.129f, .049f, 1.23f, .044f, Iron);
            Box(frame, "Travesaño", 0, .09f, -.129f, 1.72f, .053f, .042f, Iron);
        }

        void CeilingLight(float x, bool circuit)
        {
            Transform fixture = Pivot(Root, "Lámpara de trabajo", new Vector3(x, 3.57f, -.25f));
            Form(fixture, "Campana", PrimitiveType.Cylinder, Vector3.zero, new Vector3(.64f, .10f, .64f), Iron);
            Form(fixture, "Difusor", PrimitiveType.Sphere, Vector3.down * .095f, new Vector3(.40f, .16f, .40f), lamp);
            Light point = Lamp(fixture, new Vector3(0, -.31f, 0), Swatch(255, 188, 114), 7.3f, mobile ? 1.29f : 1.63f);
            if (circuit)
            {
                point.enabled = false;
                WorkLights.Add(point);
            }
        }

        void Washer(float x, float z, int i)
        {
            Transform machine = Pivot(Root, "Centrífuga " + (i + 1), new Vector3(x, 0, z));
            Box(machine, "Cuerpo", 0, .87f, 0, 1.49f, 1.66f, .94f, Iron, true);
            Box(machine, "Panel esmaltado", 0, 1.38f, -.494f, 1.36f, .34f, .08f, plaster);
            Box(machine, "Zócalo", 0, .15f, -.47f, 1.52f, .20f, .12f, rubber);
            Form(machine, "Aro", PrimitiveType.Cylinder, new Vector3(.02f, .86f, -.506f),
                new Vector3(1.00f, .053f, 1.00f), Brass).Rotate(90, 0, 0);
            Form(machine, "Vidrio oscuro", PrimitiveType.Cylinder, new Vector3(.02f, .86f, -.564f),
                new Vector3(.83f, .026f, .83f), seam).Rotate(90, 0, 0);
            Form(machine, "Tambor interior", PrimitiveType.Cylinder, new Vector3(.02f, .86f, -.593f),
                new Vector3(.65f, .018f, .65f), rubber).Rotate(90, 0, 0);
            Box(machine, "Cerrojo", .49f, .88f, -.641f, .12f, .29f, .12f, pipe);
            Box(machine, "Etiqueta", -.41f, 1.39f, -.549f, .27f, .102f, .017f, rubber);
            Form(machine, "Selector", PrimitiveType.Cylinder, new Vector3(.42f, 1.4f, -.558f),
                new Vector3(.16f, .073f, .16f), Brass).Rotate(90, 0, 0);
            if (i % 2 == 0) Box(machine, "Paquete de ropa", -.37f, 1.78f, .02f, .56f, .22f, .61f, cloth).Rotate(0, 9, 0);
        }

        void Workbench(float x, float z)
        {
            var bench = Pivot(Root, "Mesa de clasificación", new Vector3(x, 0, z));
            Box(bench, "Tablero", 0, .98f, 0, 2.17f, .16f, 1.14f, pipe, true);
            Box(bench, "Refuerzo de atrás", 0, .49f, .49f, 2.05f, .86f, .13f, Iron, true);
            for (int side = -1; side <= 1; side += 2)
            {
                Box(bench, "Pata", side * .96f, .48f, -.48f, .13f, .95f, .13f, Iron, true);
                Box(bench, "Cajón pequeño", side * .74f, 1.19f, .21f, .61f, .29f, .55f, cloth);
            }
            Box(bench, "Remate frontal", 0, .88f, -.58f, 2.18f, .09f, .10f, Brass);
            Stations.Add(new Station { Kind = StationKind.Hide, Point = new Vector3(x, 0, z - .57f), Art = bench });
        }

        void HangingLaundry(float x, float z)
        {
            Box(Root, "Cuerda de colgar", x, 2.81f, z, 4.04f, .027f, .028f, rubber);
            for (int i = 0; i < 3; i++)
                Box(Root, "Sábana", x + (i - 1) * 1.25f, 2.18f + i * .07f, z,
                    .76f + i * .10f, 1.22f - i * .15f, .052f, cloth).Rotate(0, (i - 1) * 9f, (i - 1) * 3f);
        }

        void Puddle(float left, float right)
        {
            float x = (left + right) * .5f;
            Box(Root, "Charco", x, .017f, -.15f, right - left, .01f, 2.32f, water);
            int count = mobile ? 6 : 11;
            for (int i = 0; i < count; i++)
            {
                float lineX = left + (i + .46f) * (right - left) / count;
                Box(Root, "Reflejo cortado", lineX, .025f, Mathf.Sin(i * 2.1f) * .96f - .15f,
                    .48f + .30f * Mathf.Cos(i * 1.61f), .005f, .04f + i % 3 * .04f, ripple).Rotate(0, i * 8 % 23, 0);
            }
        }

        public static bool Wet(Vector3 p) => Mathf.Abs(p.z + .15f) <= 1.16f &&
            (p.x > 27f && p.x < 34.9f || p.x > 36.85f && p.x < 46.45f || p.x > 74.2f && p.x < 82.2f);

        void Marking(float x, string title)
        {
            Box(Root, "Placa de departamento", x, 1.76f, 2.883f, 2.1f, .42f, .043f, rubber);
            var plaque = Pivot(Root, "Letrero", new Vector3(x, 1.76f, 2.849f)).gameObject.AddComponent<TextMesh>();
            plaque.text = title;
            plaque.anchor = TextAnchor.MiddleCenter;
            plaque.alignment = TextAlignment.Center;
            plaque.fontSize = 40;
            plaque.characterSize = .019f;
            plaque.color = Swatch(231, 192, 120);
        }

        void MakeStations()
        {
            Box(Root, "Banco de herramientas", 9, .43f, 1.32f, 1.7f, .87f, .68f, pipe, true);
            Fuse = Pivot(Root, "Fusible", new Vector3(9, .98f, 1.22f));
            Form(Fuse, "Cartucho de porcelana", PrimitiveType.Cylinder, Vector3.zero,
                new Vector3(.25f, .18f, .25f), lamp).Rotate(0, 0, 90);
            Box(Fuse, "Polo izquierdo", -.19f, 0, 0, .12f, .26f, .26f, Brass);
            Box(Fuse, "Polo derecho", .19f, 0, 0, .12f, .26f, .26f, Brass);
            Lamp(Fuse, Vector3.up * .1f, Swatch(255, 201, 79), 2.4f, .62f);
            Stations.Add(new Station { Kind = StationKind.Fuse, Point = new Vector3(9, 0, .82f), Art = Fuse });
            Transform panel = Pivot(Root, "Tablero eléctrico", new Vector3(19.2f, .96f, 2.29f));
            Box(panel, "Caja", 0, 0, 0, 1.10f, 1.26f, .41f, Iron, true);
            Box(panel, "Franja de alto voltaje", 0, .5f, -.227f, .98f, .105f, .042f, warning);
            for (int i = -1; i <= 1; i++)
                Box(panel, "Interruptor", i * .24f, -.10f, -.243f, .12f, .31f, .08f, Brass);
            Box(panel, "Testigo", 0, .28f, -.268f, .31f, .11f, .035f, Alert);
            Lamp(panel, new Vector3(0, .2f, -.48f), Swatch(255, 139, 54), 3.0f, .8f);
            Stations.Add(new Station { Kind = StationKind.Power, Point = new Vector3(19.2f, 0, 1.83f), Art = panel });
            Gate = Box(Root, "Compuerta eléctrica", 22.3f, 1.49f, 0, .33f, 3.01f, 5.02f, Iron, true);
            for (int i = 0; i < 7; i++)
                Box(Gate, "Perfil de la reja", 0, 0, (i - 3) / 7f, 1.19f, 1.011f, .028f, pipe);
            for (int i = -1; i <= 1; i += 2)
                Box(Root, "Apoyo de compuerta", 22.3f, 1.58f, i * 2.49f, .64f, 3.18f, .28f, Brass);
            Box(Root, "Caja de repuestos", 68.5f, .32f, 1.4f, 1.06f, .64f, .72f, pipe, true);
            Key = Pivot(Root, "Llave de servicio", new Vector3(68.5f, .84f, 1.29f));
            Form(Key, "Cabeza de llave", PrimitiveType.Cylinder, new Vector3(-.11f, 0, 0),
                new Vector3(.24f, .029f, .24f), Brass);
            Box(Key, "Espiga", .135f, 0, 0, .39f, .053f, .084f, Brass);
            Box(Key, "Diente", .27f, 0, -.073f, .082f, .057f, .15f, Brass);
            Lamp(Key, Vector3.up * .06f, Swatch(245, 188, 48), 2.8f, 1.25f);
            Stations.Add(new Station { Kind = StationKind.Key, Point = new Vector3(68.5f, 0, .92f), Art = Key });
            Box(Root, "Bastidor final", 94.8f, 3.18f, 0, .78f, .29f, 5.62f, stone);
            ExitDoor = Box(Root, "Salida", 94.8f, 1.52f, 0, .44f, 3.04f, 5.36f, pipe, true);
            Box(ExitDoor, "Ranura de la puerta", -.55f, .18f, 0, .14f, .16f, .23f, Iron);
            Box(ExitDoor, "Etiqueta de salida", -.61f, .28f, 0, .07f, .055f, .20f, lamp);
            Stations.Add(new Station { Kind = StationKind.Exit, Point = new Vector3(93.9f, 0, 0), Art = ExitDoor });
        }
    }
}
