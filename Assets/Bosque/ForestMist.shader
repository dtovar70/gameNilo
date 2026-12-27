Shader "Game 2/Bruma del bosque"
{
    Properties
    {
        _Color ("Tono de la bruma", Color) = (.078, .27, .38, .30)
    }

    SubShader
    {
        Tags { "Queue"="Transparent" "RenderType"="Transparent" }
        Blend SrcAlpha OneMinusSrcAlpha
        Cull Off
        ZWrite Off

        Pass
        {
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "UnityCG.cginc"

            fixed4 _Color;

            struct Varyings
            {
                float4 clipPosition : SV_POSITION;
                float2 uv : TEXCOORD0;
                float2 worldXZ : TEXCOORD1;
            };

            Varyings vert(appdata_base vertex)
            {
                Varyings output;
                output.clipPosition = UnityObjectToClipPos(vertex.vertex);
                output.uv = vertex.texcoord;
                output.worldXZ = mul(unity_ObjectToWorld, vertex.vertex).xz;
                return output;
            }

            fixed4 frag(Varyings input) : SV_Target
            {
                float x = input.worldXZ.x;
                float depth = input.worldXZ.y;
                float drift = _Time.y * .12;
                float height = input.uv.y + .09 * sin(x * .38 + depth * .71 - drift);
                float vertical = smoothstep(.20, .47, height) * (1.0 - smoothstep(.47, .95, height));
                float horizontal = smoothstep(0, .16, input.uv.x) * (1.0 - smoothstep(.84, 1, input.uv.x));
                float driftDensity = .66 + .20 * sin(x * .21 + drift + depth)
                    + .14 * sin(x * .54 - drift * .7 + depth * 1.5);
                return fixed4(_Color.rgb, _Color.a * vertical * horizontal * driftDensity);
            }
            ENDCG
        }
    }
}
