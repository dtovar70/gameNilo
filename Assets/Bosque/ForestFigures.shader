Shader "Game 2/Figuras de la niebla"
{
    SubShader
    {
        Tags { "RenderType"="Opaque" }
        Pass
        {
            CGPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #pragma multi_compile_fog
            #include "UnityCG.cginc"

            struct Varyings
            {
                float4 position : SV_POSITION;
                UNITY_FOG_COORDS(0)
            };

            Varyings Vert(float4 position : POSITION)
            {
                Varyings output;
                output.position = UnityObjectToClipPos(position);
                UNITY_TRANSFER_FOG(output, output.position);
                return output;
            }

            half4 Frag(Varyings input) : SV_Target
            {
                #if defined(FOG_LINEAR) || defined(FOG_EXP) || defined(FOG_EXP2)
                    half4 silhouette = half4(unity_FogColor.rgb * .33, 1);
                    UNITY_APPLY_FOG(input.fogCoord, silhouette);
                    return silhouette;
                #else
                    return half4(.005, .005, .005, 1);
                #endif
            }
            ENDCG
        }
    }
}
