Shader "Game 2/Silueta entre la bruma"
{
    Properties
    {
        _Color ("Tono", Color) = (.020, .039, .063, 1)
        [PerRendererData] _FigureBaseY ("Altura de la figura", Float) = 0
        [PerRendererData] _DreamVisibility ("Visibilidad", Range(0, 1)) = 1
        [PerRendererData] _ForestShadow ("Silueta del bosque alto", Range(0, 1)) = 0
        [Toggle(_DREAM_EYES)] _Eyes ("Ojos", Float) = 0
    }

    SubShader
    {
        Tags { "Queue"="Transparent+12" "RenderType"="Transparent" }
        Blend SrcAlpha OneMinusSrcAlpha
        Cull Back
        ZWrite Off

        Pass
        {
            CGPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #pragma shader_feature_local _DREAM_EYES
            #include "UnityCG.cginc"

            fixed4 _Color;
            float _FigureBaseY;
            half _DreamVisibility;
            half _ForestShadow;

            struct Varyings
            {
                float4 position : SV_POSITION;
                float3 worldPosition : TEXCOORD0;
                half3 worldNormal : TEXCOORD1;
            };

            Varyings Vert(appdata_base vertex)
            {
                Varyings output;
                output.position = UnityObjectToClipPos(vertex.vertex);
                output.worldPosition = mul(unity_ObjectToWorld, vertex.vertex).xyz;
                output.worldNormal = UnityObjectToWorldNormal(vertex.normal);
                return output;
            }

            fixed4 Frag(Varyings input) : SV_Target
            {
                float3 position = input.worldPosition;
                #if defined(_DREAM_EYES)
                float depth = distance(_WorldSpaceCameraPos, position) * unity_FogParams.x;
                half3 glow = lerp(unity_FogColor.rgb, _Color.rgb, exp2(-depth * depth));
                return fixed4(glow, _Color.a * _DreamVisibility);
                #else
                float height = position.y - _FigureBaseY;
                float drift = _Time.y * .88;
                float mist = .55 + .25 * sin(position.x * 11.2 + position.z * 6.5 + drift)
                    + .20 * sin(position.y * 16.3 - position.x * 8.1 - drift * .63);
                if (_ForestShadow > .5)
                {
                    half shadow = _DreamVisibility;
                    half breakup = smoothstep(.06, .51, shadow + (mist - .55) * .32);
                    half opacity = shadow * breakup * lerp(.78, .96, smoothstep(.03, .77, height));
                    half3 dark = lerp(_Color.rgb, unity_FogColor.rgb, (1 - shadow) * .62);
                    return fixed4(dark, opacity);
                }
                float face = smoothstep(1.13, 1.30, height + mist * .036);
                float body = lerp(.17, .41, smoothstep(.32, 1.10, height)) * lerp(.68, 1, mist);
                half3 view = normalize(_WorldSpaceCameraPos - position);
                half rim = smoothstep(.08, .67, saturate(dot(view, normalize(input.worldNormal))));
                half opacity = _Color.a * lerp(body * lerp(.32, 1, rim), .88 + .09 * rim, face);
                half3 contour = lerp(_Color.rgb, unity_FogColor.rgb, (1 - rim) * .30);
                half3 color = lerp(unity_FogColor.rgb, contour, lerp(.78, 1, face));
                half dissolve = _DreamVisibility * smoothstep(0, .55, _DreamVisibility + (mist - .5) * .24);
                color = lerp(color, unity_FogColor.rgb, (1 - _DreamVisibility) * .54);
                return fixed4(color, opacity * dissolve);
                #endif
            }
            ENDCG
        }
    }
}
