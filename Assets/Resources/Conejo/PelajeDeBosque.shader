Shader "Game 2/Pelaje del conejo"
{
    Properties
    {
        _Smoothness ("Suavidad", Range(0, 1)) = .19
        _Visibility ("Luz al salir del bosque", Range(0, 1)) = 1
    }
    SubShader
    {
        Tags { "RenderType"="Opaque" }
        CGPROGRAM
        #pragma target 3.0
        #pragma surface surf Standard addshadow
        half _Smoothness, _Visibility;

        struct Input
        {
            fixed4 paint : COLOR;
            float3 worldPos;
        };

        void surf(Input i, inout SurfaceOutputStandard o)
        {
            half grain = frac(sin(dot(floor(i.worldPos * 195), float3(17.43,45.28,113.8))) * 17321.7);
            half3 fur = i.paint.rgb * lerp(.91h, 1.08h, grain) * _Visibility;
            o.Albedo = fur;
            o.Smoothness = _Smoothness;
            o.Emission = fur * half3(.13, .145, .16);
            o.Alpha = 1;
        }
        ENDCG
    }
    Fallback "Diffuse"
}
