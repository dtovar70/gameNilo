Shader "Game 2/Corriente del bosque"
{
    SubShader
    {
        Tags { "RenderType"="Opaque" "Queue"="Geometry" }
        Cull Off

        Pass
        {
            CGPROGRAM
            #pragma target 3.0
            #pragma vertex Vert
            #pragma fragment Frag
            #pragma multi_compile_fog
            #include "UnityCG.cginc"

            struct Varyings
            {
                float4 position : SV_POSITION;
                float3 worldPosition : TEXCOORD0;
                float channel : TEXCOORD1;
                half3 current : TEXCOORD2;
                UNITY_FOG_COORDS(3)
            };

            struct Attributes
            {
                float4 vertex : POSITION;
                float2 uv : TEXCOORD0;
                fixed4 color : COLOR;
            };

            float Hash(float2 value)
            {
                float3 cell = frac(float3(value.xyx) * .1031);
                cell += dot(cell, cell.yzx + 33.33);
                return frac((cell.x + cell.y) * cell.z);
            }

            // The value drives foam breakup, and its gradient gives the water a continuous surface normal.
            float3 NoiseSlope(float2 samplePosition)
            {
                float2 cell = floor(samplePosition);
                float2 local = frac(samplePosition);
                float2 blend = local * local * (3 - 2 * local);
                float2 slope = 6 * local * (1 - local);
                float a = Hash(cell);
                float b = Hash(cell + float2(1, 0));
                float c = Hash(cell + float2(0, 1));
                float d = Hash(cell + 1);
                return float3(lerp(lerp(a, b, blend.x), lerp(c, d, blend.x), blend.y),
                    slope.x * lerp(b - a, d - c, blend.y), slope.y * lerp(c - a, d - b, blend.x));
            }

            Varyings Vert(Attributes vertex)
            {
                Varyings output;
                float3 world = mul(unity_ObjectToWorld, vertex.vertex).xyz;
                float2 flow = float2(world.x + world.z * .17, world.z + _Time.y * 3.1);
                world.y += .042 * sin(dot(flow, float2(2.63, 1.18)));
                world.y += .028 * sin(dot(flow, float2(-4.14, 2.07)) + _Time.y * 1.78);
                output.position = UnityWorldToClipPos(world);
                output.worldPosition = world;
                output.channel = vertex.uv.x;
                output.current = vertex.color.rgb;
                UNITY_TRANSFER_FOG(output, output.position);
                return output;
            }

            half4 Frag(Varyings input) : SV_Target
            {
                float time = _Time.y;
                float2 position = input.worldPosition.xz;
                half edge = min(input.channel, 1 - input.channel);
                half wash = input.current.r;
                half shallows = input.current.g;
                half deflection = input.current.b * 2 - 1;
                float belt = sin(position.y * .20 + position.x * .29);
                float2 mainFlow = float2(position.x + .28 * belt + deflection * .59, position.y + time * 3.4);
                float3 rolling = NoiseSlope(mainFlow * float2(1.23, .79));
                float2 rippleFlow = float2(mainFlow.x * 4.3 - mainFlow.y * .39 + rolling.x * 1.35,
                    (position.y + time * 4.45) * 1.92);
                float3 ripples = NoiseSlope(rippleFlow);
                float2 eddyFlow = float2(position.x + deflection * (1.13 + .26 * sin(time * 2.1 + position.y)),
                    position.y + time * lerp(2.1, 3.18, 1 - shallows));
                float3 eddies = NoiseSlope(eddyFlow * float2(2.9, 1.88) + rolling.x * 2.1);
                float3 detail = NoiseSlope(float2(rippleFlow.x * 2.1 + 2.6 * eddies.x, rippleFlow.y * 2.42));
                float fastWave = position.x * 9.6 + position.y * 4.32 + time * 11.6 + 3.4 * rolling.x;
                float crossWave = position.x * 3.18 - position.y * 10.2 - time * 9.7 + 3.0 * eddies.x;

                float2 gradient = rolling.yz * float2(.30, .21) +
                    ripples.yz * float2(.29, .22) + eddies.yz * wash * .34 + detail.yz * .091;
                gradient += float2(.139, .082) * cos(fastWave) + float2(.065, -.132) * cos(crossWave);
                float3 normal = normalize(float3(-gradient.x, 1, -gradient.y));
                float3 eye = normalize(_WorldSpaceCameraPos - input.worldPosition);
                float3 reflected = reflect(-eye, normal);
                half grazing = pow(1 - saturate(dot(normal, eye)), 4);
                half fresnel = .025 + .77 * grazing;
                half sky = smoothstep(-.05, .46, reflected.y) * (.43 + .57 * pow(saturate(1 - abs(reflected.x)), 3));
                half lightVeil = smoothstep(.18, .85, rolling.x * .64 + ripples.x * .36);
                half3 deepWater = half3(.004, .013, .022);
                half3 shallowWater = half3(.013, .027, .030);
                half3 water = lerp(deepWater, shallowWater, shallows) * (.79 + .48 * lightVeil);
                water = lerp(water, half3(.040, .084, .113) * sky, fresnel);
                half reflection = saturate(dot(reflected, normalize(float3(-.37, .66, .59))));
                half movingGlints = pow(reflection, 19) * .66 + pow(reflection, 64) * .55;
                water += movingGlints * (.20 + .80 * lightVeil) * half3(.062, .098, .123);

                half churn = eddies.x * .46 + ripples.x * .34 + rolling.x * .20;
                half bank = (1 - smoothstep(.02, .14, edge)) * .39;
                half rockFoam = smoothstep(.55, .90, churn + wash * .43 + bank * .30) *
                    saturate(wash * 1.73 + bank);
                half strands = smoothstep(.18, .55, detail.x) * (.62 + .38 * smoothstep(.24, .90, sin(crossWave)));
                half freeCrests = smoothstep(.70, .89, rolling.x * .53 + ripples.x * .47) *
                    smoothstep(.38, .78, eddies.x) * (.14 + .58 * smoothstep(.59, .95, sin(fastWave)));
                half foam = saturate(rockFoam * (.27 + .69 * strands) + freeCrests);
                half3 color = lerp(water, half3(.172, .238, .269) * (.65 + .35 * lightVeil), foam);
                half4 output = half4(color, 1);
                UNITY_APPLY_FOG(input.fogCoord, output);
                return output;
            }
            ENDCG
        }
    }
}
