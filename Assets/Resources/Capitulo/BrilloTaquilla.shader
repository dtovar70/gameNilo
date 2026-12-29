Shader "Game 2/Ojos de la taquilla"
{
    SubShader
    {
        Tags { "RenderType"="Opaque" }
        Pass
        {
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile_fog
            #include "UnityCG.cginc"
            struct Vertex { float4 vertex : POSITION; };
            struct Fragment { float4 position : SV_POSITION; UNITY_FOG_COORDS(0) };
            Fragment vert(Vertex input)
            {
                Fragment output;
                output.position = UnityObjectToClipPos(input.vertex);
                UNITY_TRANSFER_FOG(output, output.position);
                return output;
            }
            fixed4 frag(Fragment input) : SV_Target
            {
                fixed4 color = fixed4(.94, .63, .19, 1);
                UNITY_APPLY_FOG(input.fogCoord, color);
                return color;
            }
            ENDCG
        }
    }
}
