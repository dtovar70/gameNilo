Shader "Game 2/Pátina de la placa"
{
    SubShader
    {
        Tags { "RenderType"="Opaque" }
        CGPROGRAM
        #pragma target 3.0
        #pragma surface surf Standard

        struct Input
        {
            float3 worldPos;
            fixed4 color : COLOR;
        };

        half speckle(float3 position)
        {
            position = frac(position * .1031);
            position += dot(position, position.yzx + 33.33);
            return frac((position.x + position.y) * position.z);
        }

        void surf(Input i, inout SurfaceOutputStandard surface)
        {
            half pits = speckle(floor(i.worldPos * 93.0));
            half stains = speckle(floor(i.worldPos * 32.0));
            half wear = smoothstep(.18, .46, i.color.r);
            surface.Albedo = i.color.rgb * (.86 + pits * .14 + stains * .13);
            surface.Metallic = .08 + wear * .13;
            surface.Smoothness = .20 + wear * .14 - pits * .063;
            surface.Occlusion = .82 + stains * .18;
            surface.Alpha = 1.0;
        }
        ENDCG
    }
    Fallback "Diffuse"
}
