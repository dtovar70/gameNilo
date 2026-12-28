Shader "Game 2/Estela de Samara"
{
    SubShader
    {
        Tags { "Queue"="Transparent+3" "RenderType"="Transparent" }
        Pass
        {
            Cull Off
            ZWrite Off
            Blend SrcAlpha OneMinusSrcAlpha
            CGPROGRAM
            #pragma target 2.0
            #pragma vertex Vert
            #pragma fragment Frag
            #include "UnityCG.cginc"

            struct Attributes
            {
                float4 vertex : POSITION;
                float2 uv : TEXCOORD0;
                fixed4 shade : COLOR;
            };
            struct Varyings
            {
                float4 position : SV_POSITION;
                float2 uv : TEXCOORD0;
                fixed4 color : COLOR;
            };

            Varyings Vert(Attributes vertex)
            {
                Varyings output;
                output.position = UnityObjectToClipPos(vertex.vertex);
                output.uv = vertex.uv;
                output.color = vertex.shade;
                return output;
            }

            half4 Frag(Varyings input) : SV_Target
            {
                float2 p = input.uv * 2 - 1;
                p.y += .16 * sin(p.x * 5.6 + input.color.r * 12 + input.color.g * 2);
                half shape = saturate(1 - dot(p, p));
                half swirls = .70 + .17*sin(p.x*14 + p.y*9 + 2*sin(p.y*8-p.x*3)+input.color.r*18)
                    + .12*cos(p.y*13-p.x*10+input.color.g*3);
                return half4(.30,.51,.64,shape*shape*swirls*input.color.a);
            }
            ENDCG
        }
    }
}
