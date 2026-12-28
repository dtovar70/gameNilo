Shader "Game 2/Figuras de la niebla"
{
    Properties
    {
        _Dye ("Tono", Color) = (1,1,1,1)
        _Paint ("Pintura de vértices", Range(0,1)) = 1
        _Rim ("Recorte frío", Range(0,1)) = .25
        _CoreShade ("Sombra en el centro", Range(0,1)) = .24
        _Grain ("Escala de la fibra", Float) = 22
    }

    SubShader
    {
        Tags { "RenderType"="Opaque" }
        Pass
        {
            CGPROGRAM
            #pragma target 3.0
            #pragma vertex Vert
            #pragma fragment Frag
            #pragma multi_compile_fog
            #include "UnityCG.cginc"

            half4 _Dye;
            half _Paint, _Rim, _CoreShade;
            float _Grain;

            struct Attributes
            {
                float4 vertex : POSITION;
                float3 normal : NORMAL;
                fixed4 paint : COLOR;
            };

            struct Varyings
            {
                float4 position : SV_POSITION;
                float3 worldPosition : TEXCOORD0;
                half3 normal : TEXCOORD1;
                half3 paint : COLOR;
                UNITY_FOG_COORDS(2)
            };

            float Hash3(float3 p)
            {
                p = frac(p * .1031);
                p += dot(p, p.yxz + 33.33);
                return frac((p.x + p.y) * p.z);
            }

            float Noise(float3 p)
            {
                float3 cell = floor(p);
                float3 blend = frac(p);
                blend = blend * blend * (3 - 2 * blend);
                float a = lerp(Hash3(cell), Hash3(cell + float3(1,0,0)), blend.x);
                float b = lerp(Hash3(cell + float3(0,1,0)), Hash3(cell + float3(1,1,0)), blend.x);
                float c = lerp(Hash3(cell + float3(0,0,1)), Hash3(cell + float3(1,0,1)), blend.x);
                float d = lerp(Hash3(cell + float3(0,1,1)), Hash3(cell + 1), blend.x);
                return lerp(lerp(a,b,blend.y), lerp(c,d,blend.y), blend.z);
            }

            Varyings Vert(Attributes vertex)
            {
                Varyings output;
                output.position = UnityObjectToClipPos(vertex.vertex);
                output.worldPosition = mul(unity_ObjectToWorld, vertex.vertex).xyz;
                output.normal = UnityObjectToWorldNormal(vertex.normal);
                output.paint = vertex.paint.rgb;
                UNITY_TRANSFER_FOG(output, output.position);
                return output;
            }

            half4 Frag(Varyings input) : SV_Target
            {
                float3 eye = normalize(_WorldSpaceCameraPos - input.worldPosition);
                half3 normal = normalize(input.normal);
                float3 samplePosition = input.worldPosition * float3(1.27, .74, 1.53) * _Grain;
                half fiber = Noise(samplePosition);
                half folds = Noise(samplePosition * .20);
                half fill = saturate(dot(normal, normalize(half3(-.69, .36, -.45))));
                half back = saturate(dot(normal, normalize(half3(.32, .18, .91))));
                half edge = pow(1 - saturate(dot(normal, eye)), 3.7);
                half3 cloth = lerp(half3(1,1,1), input.paint, _Paint) * _Dye.rgb;
                cloth *= (.14 + .40 * fill) * (.71 + .31 * folds + .18 * fiber);
                half3 coolEdge = half3(.039, .076, .119) * (edge * _Rim * (.27 + .73 * back));
                half4 output = half4(cloth + coolEdge, 1);
                UNITY_APPLY_FOG(input.fogCoord, output);
                float depth = distance(_WorldSpaceCameraPos, input.worldPosition);
                half clearShape = 1 - smoothstep(24, 56, depth);
                output.rgb *= 1 - _CoreShade * clearShape * (1 - .62 * edge);
                half distantVeil = smoothstep(19, 46, depth) * .24;
                output.rgb = lerp(output.rgb, unity_FogColor.rgb, distantVeil);
                return output;
            }
            ENDCG
        }
    }
}
