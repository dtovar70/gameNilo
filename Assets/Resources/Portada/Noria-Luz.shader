Shader "GameTwo/Portada/Noria"
{
    Properties { _Color ("Pigmento", Color) = (.25, .3, .31, 1) }
    SubShader
    {
        Tags { "RenderType" = "Opaque" }
        Pass
        {
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "UnityCG.cginc"

            fixed4 _Color;
            float4 _ArtworkBounds;

            struct Vertex
            {
                float4 position : POSITION;
                float3 normal : NORMAL;
            };

            struct Surface
            {
                float4 clip : SV_POSITION;
                float3 local : TEXCOORD0;
                float3 world : TEXCOORD1;
                float3 normal : TEXCOORD2;
                float4 screen : TEXCOORD3;
            };

            Surface vert(Vertex input)
            {
                Surface output;
                output.clip = UnityObjectToClipPos(input.position);
                output.local = input.position.xyz;
                output.world = mul(unity_ObjectToWorld, input.position).xyz;
                output.normal = UnityObjectToWorldNormal(input.normal);
                output.screen = ComputeScreenPos(output.clip);
                return output;
            }

            float SurfaceGrain(float2 cell)
            {
                float3 seed = frac(cell.xyx * float3(.1031, .1030, .0973));
                seed += dot(seed, seed.yzx + 33.33);
                return frac((seed.x + seed.y) * seed.z);
            }

            float Patina(float2 position)
            {
                float2 cell = floor(position);
                float2 blend = smoothstep(0, 1, frac(position));
                float lower = lerp(SurfaceGrain(cell), SurfaceGrain(cell + float2(1, 0)), blend.x);
                float upper = lerp(SurfaceGrain(cell + float2(0, 1)), SurfaceGrain(cell + 1), blend.x);
                return lerp(lower, upper, blend.y);
            }

            fixed4 frag(Surface input) : SV_Target
            {
                float3 normal = normalize(input.normal);
                float moon = saturate(dot(normal, normalize(float3(-.6, .85, -.32))));
                float2 surface = input.local.xz + input.local.y * float2(.58, .36);
                float patches = Patina(surface * 6);
                float grit = SurfaceGrain(floor(surface * 65));
                float wear = .58 + .53 * patches + .22 * grit;
                float3 tint = _Color.rgb * wear * (.19 + .28 * moon);
                tint += float3(.001, .003, .005) * moon;
                float hazeHeight = input.world.y + .24 * sin(input.world.x * 1.2 + input.world.z);
                float groundMist = 1 - smoothstep(.65, 2.65, hazeHeight);
                float3 mist = float3(.010, .018, .026);
                tint = lerp(tint, mist, .13 + .60 * groundMist);

                // The child's head and shoulders in the painting are in front of the ride.
                float2 uv = input.screen.xy / input.screen.w;
                float2 artPoint = _ArtworkBounds.xy + float2(uv.x, 1 - uv.y) * _ArtworkBounds.zw;
                float head = length((artPoint - float2(1189, 530)) / float2(43, 46));
                float shoulders = length((artPoint - float2(1192, 598)) / float2(48, 27));
                float behindChild = smoothstep(.84, 1.10, min(head, shoulders));
                return fixed4(tint, (.93 - .92 * groundMist) * behindChild);
            }
            ENDCG
        }
    }
}
