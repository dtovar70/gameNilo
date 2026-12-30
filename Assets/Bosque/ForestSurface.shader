Shader "Game 2/Bosque"
{
    Properties
    {
        _MainTex ("UV", 2D) = "white" {}
        _Tint ("Tono", Color) = (1, 1, 1, 1)
        _Bark ("Corteza", Range(0, 1)) = 0
        _Ground ("Suelo", Range(0, 1)) = 0
        _Sendero ("Material maestro del sendero", Range(0, 1)) = 0
        _FinSendero ("Transición al terreno de ribera", Vector) = (1000, 1001, 0, 0)
        _LeafLight ("Luz dispersa", Range(0, 1)) = 0
        _Wind ("Viento", Range(0, 1)) = 0
        _Waterline ("Nivel del agua", Float) = -13.3
        _BarkAlongDepth ("Orientación de la veta", Range(0, 1)) = 0
        [Enum(UnityEngine.Rendering.CullMode)] _Cull ("Caras", Float) = 2
    }
    SubShader
    {
        Tags { "RenderType"="Opaque" }
        Cull [_Cull]
        CGPROGRAM
        #pragma target 3.0
        #pragma shader_feature_local _ FOREST_BARK FOREST_GROUND FOREST_ROCK FOREST_WET_STONE FOREST_BRIDGE_BARK FOREST_TREAD_GRASS FOREST_BOTTLE_GLASS
        #pragma surface surf Lambert vertex:sway addshadow

        fixed4 _Tint;
        half _Bark, _Ground, _LeafLight, _Wind, _Sendero;
        float4 _FinSendero;
        float _Waterline, _BarkAlongDepth;
        float4 _ForestLeftBoot, _ForestRightBoot, _ForestLanternRest;
        float4 _ForestLumberjackLeftBoot, _ForestLumberjackRightBoot, _ForestLumberjackGround;
        float4 _NetPlayerCover, _NetObjectiveCover;
        float4 _ForestLumberjackFacing;

        struct Input
        {
            float2 uv_MainTex;
            float3 worldPos;
            float3 worldNormal;
            float3 viewDir;
            float4 screenPos;
            fixed4 painted : COLOR;
        };

        #if defined(FOREST_TREAD_GRASS)
        float3 bendAtBoot(float3 world, float4 boot, float blade, float size)
        {
            float2 away = world.xz - boot.xz;
            float distance = length(away);
            float press = (1 - smoothstep(.09, .49, distance / size)) *
                (1 - smoothstep(.26, .62, abs(world.y - boot.y))) * boot.w * blade * blade;
            float2 direction = away / max(distance, .045);
            return float3(direction.x * .24, -.155, direction.y * .24) * (press * size);
        }
        #endif

        void sway(inout appdata_full vertex)
        {
            float3 position = mul(unity_ObjectToWorld, vertex.vertex).xyz;
            float phase = _Time.y * 1.7 + position.x * 1.04 + position.z * 0.53;
            float weight = saturate(vertex.texcoord.y);
            float2 displacement = float2(sin(phase) * 0.066 + sin(phase * 2.07) * 0.017,
                cos(phase * 0.71) * 0.036) * (_Wind * weight * weight);
            float3 change = float3(displacement.x, 0, displacement.y);
            #if defined(FOREST_TREAD_GRASS)
            change += bendAtBoot(position, _ForestLeftBoot, weight, 1) + bendAtBoot(position, _ForestRightBoot, weight, 1);
            change += bendAtBoot(position, _ForestLumberjackLeftBoot, weight, 1.55) +
                bendAtBoot(position, _ForestLumberjackRightBoot, weight, 1.55);
            float nearLamp = 1 - smoothstep(.18, .64, length(position.xz - _ForestLanternRest.xz));
            float lampHeight = 1 - smoothstep(.30, .75, abs(position.y - _ForestLanternRest.y));
            change.y -= .32 * nearLamp * lampHeight * _ForestLanternRest.w * weight;
            #endif
            vertex.vertex.xyz += mul((float3x3)unity_WorldToObject, change);
        }

        half grain(float2 samplePosition)
        {
            return frac(sin(dot(samplePosition, float2(127.1, 311.7))) * 43758.5453);
        }

        half noise(float2 samplePosition)
        {
            float2 cell = floor(samplePosition);
            float2 fracPoint = frac(samplePosition);
            fracPoint = fracPoint * fracPoint * (3.0 - 2.0 * fracPoint);
            return lerp(lerp(grain(cell), grain(cell + float2(1, 0)), fracPoint.x),
                lerp(grain(cell + float2(0, 1)), grain(cell + 1), fracPoint.x), fracPoint.y);
        }

        #if defined(FOREST_GROUND) || defined(FOREST_TREAD_GRASS)
        half shadowAtBoot(float3 world, float4 boot)
        {
            float2 offset = world.xz - boot.xz;
            float2 axis = _ForestLumberjackFacing.xz;
            float2 across = float2(axis.y, -axis.x);
            float2 oval = float2(dot(offset, across) * 3.9, dot(offset, axis) * 2.45);
            return (1 - smoothstep(.18, 1, dot(oval, oval))) *
                (1 - smoothstep(.14, .45, abs(world.y - boot.y))) * boot.w;
        }
        #endif

        void surf(Input IN, inout SurfaceOutput surface)
        {
            half3 paint = IN.painted.rgb * _Tint.rgb;
            half wetShine = 0;
            half diffuseFill = _LeafLight;
            #if defined(FOREST_BARK)
            #if !defined(UNITY_PASS_SHADOWCASTER)
            float playerCover = (1 - smoothstep(1.75, 2.45, distance(IN.worldPos.xz, _NetPlayerCover.xy))) *
                _NetPlayerCover.w;
            float objectiveCover = (1 - smoothstep(1.75, 2.45, distance(IN.worldPos.xz, _NetObjectiveCover.xy))) *
                _NetObjectiveCover.w;
            float fade = max(playerCover, objectiveCover) * (1 - smoothstep(-1.55, -.82, IN.worldPos.z));
            float2 pixel = IN.screenPos.xy * _ScreenParams.xy / IN.screenPos.w;
            float stipple = frac(52.9829189 * frac(dot(pixel, float2(.06711056, .00583715))));
            clip(stipple + .0001 - fade * 1.001);
            #endif
            float2 uv = IN.uv_MainTex;
            half drift = noise(float2(uv.x * 24, uv.y * 1.25));
            half splits = noise(float2(uv.x * 103 + drift * 3, uv.y * 1.8));
            half grainBark = noise(float2(uv.x * 310 + drift * 5, uv.y * 16));
            half fibers = smoothstep(.34, .7, splits);
            half grooves = smoothstep(.25, .68, noise(float2(uv.x * 52 + drift * 2, uv.y * .76)));
            half bark = .33 + grooves * .52 + fibers * .43 + grainBark * .26;
            half moss = smoothstep(.36, .65, noise(float2(uv.x * 19, uv.y * 1.8)))
                * (1 - smoothstep(.20, 2.7, uv.y));

            paint *= lerp(1, bark, _Bark);
            paint = lerp(paint, paint * half3(.72, 1.24, .62), moss * _Bark);
            #elif defined(FOREST_BRIDGE_BARK)
            float3 wood = IN.worldPos;
            float2 direction = lerp(float2(wood.x, wood.z + wood.y * .76),
                float2(wood.z * .78 - wood.y * .43, wood.x * .90 + wood.y * .36), _BarkAlongDepth);
            half knots = noise(direction * float2(.75, 2.3));
            float across = direction.y + knots * .072 + sin(direction.x * 1.9 + direction.y * 2.7) * .022;
            half fissures = noise(float2(direction.x * 1.65, across * 27));
            half splits = (1 - smoothstep(.18, .48, fissures)) *
                smoothstep(.28, .66, noise(float2(direction.x * 3.15, across * 5.7)));
            half filaments = noise(float2(direction.x * 6.1, across * 76));
            half moss = smoothstep(.44, .78, noise(wood.xz * 3.2 + knots * 1.57)) *
                smoothstep(.2, .94, normalize(IN.worldNormal).y);
            paint *= (.64 + .20 * knots + .19 * filaments) * (1 - .39 * splits);
            paint = lerp(paint, paint * half3(.62, 1.22, .60), moss * .68);
            wetShine = pow(1 - saturate(normalize(IN.viewDir).z), 3) * (.084 + .15 * filaments) * (1 - moss);
            #elif defined(FOREST_ROCK)
            float3 rock = IN.worldPos;
            half structure = noise(float2(rock.x + rock.z * .76, rock.y * 1.3) * 3.4);
            half fractures = noise(float2(rock.x - rock.z * .87, rock.y + structure * .24) * 8.2);
            half pores = noise(float2(rock.x * .64 + rock.y, rock.z - rock.y * .31) * 26);
            half seams = smoothstep(.63, .92, sin(rock.y * 27 + rock.z * 1.9 + structure * 6 + fractures));
            half grit = noise(float2(rock.x + rock.z * .92, rock.y + rock.z * .31) * 51);
            paint *= (.52 + .55 * structure + .28 * fractures + .33 * pores + .19 * grit) * (1 - .22 * seams);
            half wetMoss = smoothstep(.52, .76, noise(rock.xz * 2.4 + structure)) * smoothstep(.36, .63, pores);
            paint = lerp(paint, paint * half3(.69, 1.03, .67), wetMoss);
            #elif defined(FOREST_WET_STONE)
            float3 stone = IN.worldPos;
            half grains = noise(stone.xz * 4.8 + stone.y * .73);
            half mineral = noise(float2(stone.x + stone.z * .26, stone.y - stone.z * .74) * 14.1);
            half polish = 1 - smoothstep(.13, 1.08, stone.y - _Waterline + (grains - .5) * .28);
            paint *= (.70 + .29 * grains + .23 * mineral) * lerp(1, .74, polish);
            wetShine = pow(1 - saturate(normalize(IN.viewDir).z), 3) * polish * (.45 + .55 * grains);
            #elif defined(FOREST_BOTTLE_GLASS)
            half dirt = smoothstep(.23, .76, noise(IN.worldPos.xy * 33 + IN.worldPos.z * 41));
            half specks = noise(IN.worldPos.yz * 108 + IN.worldPos.x * 35);
            paint *= lerp(1.28, .66, dirt) * (.83 + .24 * specks);
            float3 eye = normalize(_WorldSpaceCameraPos - IN.worldPos);
            half glassEdge = pow(1 - saturate(dot(eye, normalize(IN.worldNormal))), 3);
            wetShine = glassEdge * lerp(.40, .095, dirt);
            #elif defined(FOREST_TREAD_GRASS)
            float2 blade = IN.uv_MainTex;
            half vein = 1 - smoothstep(.015, .102, abs(blade.x - .5));
            half fiber = noise(float2(blade.x * 16, blade.y * 7.5) + IN.worldPos.xz * 3.1);
            half specks = noise(IN.worldPos.xz * 39 + blade.y * 4.3);
            half mottled = noise(IN.worldPos.xz * 5.7);
            paint *= .62 + .13 * vein + .19 * fiber + .15 * specks + .22 * mottled;
            paint = lerp(paint * half3(.75, .89, .68), paint * half3(1.06, 1.04, .83), blade.y);
            #elif defined(FOREST_GROUND)
            float2 ground = IN.worldPos.xz;
            half clods = noise(ground * 5.4 + 3.1 * noise(ground * 1.95));
            half speckle = noise(ground * 66);
            half gravel = smoothstep(.60, .93, noise(ground * 28 + clods));
            half soil = .48 + .55 * clods + .29 * speckle + .52 * gravel;

            paint *= lerp(1, soil, _Ground);
            paint = lerp(paint, paint * half3(1.37, .98, .65), clods * _Ground * .51);

            // Adjacent meshes sample the same earth and moss mask in world space.
            if (_Sendero > .5)
            {
                half mask = noise(ground * .59 + .88 * noise(ground * 1.57));
                half3 earth = lerp(half3(.049, .036, .022), half3(.095, .076, .043),
                    smoothstep(.25, .52, mask));
                half3 trail = lerp(earth, half3(.088, .093, .048), smoothstep(.52, .77, mask));
                trail *= lerp(.86, 1.14, .68 * clods + .32 * speckle);
                half blend = 1 - smoothstep(_FinSendero.x, _FinSendero.y, ground.x);
                paint = lerp(paint, trail, blend);
                diffuseFill = lerp(diffuseFill, .05, blend);
            }
            #endif
            half groundFill = 0;
            #if defined(FOREST_GROUND) || defined(FOREST_TREAD_GRASS)
            if (_ForestLumberjackGround.w > 0)
            {
                float3 relative = IN.worldPos - _ForestLumberjackGround.xyz;
                groundFill = (1 - smoothstep(.30, 2.35, length(relative.xz))) *
                    (1 - smoothstep(.18, .85, abs(relative.y))) * _ForestLumberjackGround.w;
                half shadow = max(shadowAtBoot(IN.worldPos, _ForestLumberjackLeftBoot),
                    shadowAtBoot(IN.worldPos, _ForestLumberjackRightBoot));
                paint *= 1 - .68 * shadow;
            }
            #endif
            surface.Albedo = paint;
            surface.Emission = paint * (diffuseFill + groundFill * half3(.20, .25, .31)) +
                wetShine * half3(.012, .029, .039);
            surface.Alpha = 1;
        }
        ENDCG
    }
    Fallback "Diffuse"
}
