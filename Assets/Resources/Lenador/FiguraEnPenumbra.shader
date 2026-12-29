Shader "Game 2/Figura en penumbra"
{
    Properties
    {
        _MainTex ("Atlas", 2D) = "white" {}
        _Color ("Color", Color) = (1, 1, 1, 1)
        _Metallic ("Metal", Range(0, 1)) = 0
        _Glossiness ("Suavidad", Range(0, 1)) = 0.23
        [HideInInspector] _ReboteEspalda ("Rebote de luz en la lona", Range(0, 1)) = 0
        [HideInInspector] _ReboteSueter ("Rebote de luz en el suéter", Range(0, 1)) = 0
        [HideInInspector] _LuzTela ("Relleno tenue de la tela", Range(0, 1)) = 0
    }

    SubShader
    {
        Tags { "RenderType"="Opaque" }
        CGPROGRAM
        #pragma target 3.0
        #pragma surface shade Standard addshadow finalcolor:ForestHaze
        sampler2D _MainTex;
        fixed4 _Color;
        half _Glossiness, _Metallic, _ReboteEspalda, _ReboteSueter, _LuzTela;
        struct Input { float2 uv_MainTex; float3 worldPos; fixed4 tela : COLOR; };

        void shade(Input IN, inout SurfaceOutputStandard surface)
        {
            surface.Albedo = tex2D(_MainTex, IN.uv_MainTex).rgb * _Color.rgb;
            half reflectedLight = _LuzTela + max(_ReboteEspalda * saturate(IN.tela.r),
                _ReboteSueter * saturate(IN.tela.g));
            surface.Emission = surface.Albedo * half3(.65, .80, 1.) * reflectedLight;
            surface.Metallic = _Metallic;
            surface.Smoothness = _Glossiness;
            surface.Alpha = 1;
        }

        void ForestHaze(Input IN, SurfaceOutputStandard surface, inout fixed4 color)
        {
            // La bruma profunda conserva las formas opacas hasta que se confunden con el fondo.
            float depth = max(0., IN.worldPos.z - 6.5);
            half transmission = exp2(-.012 * depth * depth);
            #if defined(UNITY_PASS_FORWARDADD)
                color.rgb *= transmission;
            #else
                color.rgb = lerp(unity_FogColor.rgb, color.rgb, transmission);
            #endif
        }
        ENDCG
    }
}
