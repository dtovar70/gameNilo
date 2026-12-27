Shader "Game 2/Superficie húmeda"
{
    Properties
    {
        _Color ("Color", Color) = (1,1,1,1)
        _Glossiness ("Humedad", Range(0,1)) = 0.2
        _EmissionColor ("Emisión", Color) = (0,0,0,0)
    }

    SubShader
    {
        Tags { "RenderType"="Opaque" }
        LOD 210

        CGPROGRAM
        #pragma target 3.0
        #pragma surface surf Standard
        #pragma multi_compile_local __ LAUNDRY_MOBILE

        fixed4 _Color;
        fixed4 _EmissionColor;
        half _Glossiness;

        struct Input
        {
            float3 worldPos;
        };

        float grain(float3 p)
        {
            p = frac(p * 0.3183099 + float3(0.23, 0.51, 0.79)) * 17.0;
            return frac(p.x * p.y * p.z * (p.x + p.y + p.z));
        }

        void surf(Input i, inout SurfaceOutputStandard o)
        {
            float3 p = i.worldPos;
            half speckle = grain(floor(p * 64.0));
            half stain = 0.5 + 0.5 * sin(p.x * 3.92 + p.y * 6.15 + p.z * 3.4 +
                sin(p.x * 2.7 - p.y * 2.9) * 1.25);
            #if !defined(LAUNDRY_MOBILE)
            stain = stain * 0.72 + 0.28 * (0.5 + 0.5 * sin(p.z * 11.8 + p.y * 8.9));
            #endif
            half damp = lerp(0.76, 1.06, stain) * lerp(0.94, 1.045, speckle);
            o.Albedo = _Color.rgb * damp;
            o.Smoothness = saturate(_Glossiness * lerp(0.81, 1.07, stain));
            o.Metallic = _Glossiness * 0.18;
            o.Emission = _EmissionColor.rgb;
            o.Alpha = 1;
        }
        ENDCG
    }
    FallBack "Diffuse"
}
