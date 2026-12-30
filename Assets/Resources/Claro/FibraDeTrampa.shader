Shader "Game 2/Fibra húmeda de la trampa"
{
    Properties
    {
        _MainTex ("UV", 2D) = "white" {}
        _BumpStrength ("Relieve de la fibra", Range(0, .5)) = .18
        _Exposure ("Fibra bajo las hojas", Range(0, 1)) = .25
        _Coverage ("Visibilidad de la cuerda", Range(0, 1)) = 1
    }
    SubShader
    {
        Tags { "RenderType"="Opaque" }
        CGPROGRAM
        #pragma target 3.0
        #pragma surface surf Standard addshadow

        half _BumpStrength, _Exposure, _Coverage;

        struct Input
        {
            float2 uv_MainTex;
            float3 viewDir;
            float4 screenPos;
            fixed4 color : COLOR;
        };

        half fiber(float2 uv)
        {
            half twist = sin((uv.x * 17 + uv.y * 3.7) * 6.283);
            half strand = sin((uv.x * 49 + uv.y * 8.7) * 6.283 + twist * .84);
            return .48 * twist + .34 * strand +
                .18 * sin(uv.y * 34 + uv.x * 19 + .8 * sin(uv.y * 18));
        }

        void surf(Input i, inout SurfaceOutputStandard o)
        {
            if (_Coverage < 1)
            {
                float2 pixel = i.screenPos.xy * _ScreenParams.xy / i.screenPos.w;
                float stipple = frac(52.9829189 * frac(dot(pixel,float2(.06711056,.00583715))));
                clip(_Coverage - stipple);
            }
            float2 uv = i.uv_MainTex;
            half weave = fiber(uv);
            half du = fiber(uv + float2(.0028, 0)) - weave;
            half dv = fiber(uv + float2(0, .005)) - weave;
            half stain = .87 + .13 * sin(uv.y * 17 + 1.2 * sin(uv.x * 14));
            o.Albedo = i.color.rgb * (stain + .15 * weave) * lerp(.42h, 1.0h, _Exposure);
            o.Normal = normalize(half3(-du * _BumpStrength, -dv * _BumpStrength, 1));
            o.Smoothness = .13;
            half rim = pow(1 - saturate(dot(normalize(i.viewDir), o.Normal)), 3);
            o.Emission = half3(.14, .27, .34) * (.098 * rim + .023) * _Exposure;
            o.Alpha = 1;
        }
        ENDCG
    }
    Fallback "Diffuse"
}
