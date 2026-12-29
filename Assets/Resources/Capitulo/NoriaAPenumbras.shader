Shader "Game 2/Noria al fondo"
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
            struct Vertex { float4 vertex : POSITION; float3 normal : NORMAL; };
            struct Fragment
            {
                float4 position : SV_POSITION;
                float3 normal : TEXCOORD0;
                UNITY_FOG_COORDS(1)
            };
            Fragment vert(Vertex input)
            {
                Fragment output;
                output.position = UnityObjectToClipPos(input.vertex);
                output.normal = UnityObjectToWorldNormal(input.normal);
                UNITY_TRANSFER_FOG(output,output.position);
                return output;
            }
            fixed4 frag(Fragment input) : SV_Target
            {
                half light = saturate(dot(normalize(input.normal),half3(-.25,.83,-.49)));
                fixed3 metal = lerp(fixed3(.006,.014,.022), fixed3(.038,.056,.070), light*.62);
                fixed4 color = fixed4(metal,1);
                UNITY_APPLY_FOG(input.fogCoord,color);
                return color;
            }
            ENDCG
        }
    }
}
