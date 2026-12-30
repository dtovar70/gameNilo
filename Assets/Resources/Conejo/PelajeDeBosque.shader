Shader "Game 2/Pelaje del conejo"
{
    Properties
    {
        _Smoothness ("Suavidad", Range(0, 1)) = .19
        _Visibility ("Luz al salir del bosque", Range(0, 1)) = 1
        _Dissolve ("Entrada en la penumbra", Range(0, 1)) = 0
    }
    SubShader
    {
        Tags { "RenderType"="Opaque" }
        CGPROGRAM
        #pragma target 3.0
        #pragma surface surf Standard addshadow
        half _Smoothness, _Visibility, _Dissolve;

        struct Input
        {
            fixed4 paint : COLOR;
            float3 worldPos;
            float4 screenPos;
        };

        void surf(Input i, inout SurfaceOutputStandard o)
        {
            float2 pixel = floor(i.screenPos.xy / i.screenPos.w * _ScreenParams.xy);
            float threshold = frac(52.9829189 * frac(dot(pixel, float2(.06711056, .00583715))));
            clip(threshold - _Dissolve);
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
