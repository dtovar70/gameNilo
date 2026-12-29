Shader "Game 2/Pátina del claro"
{
    Properties
    {
        _Grain ("Grano", Range(0,1)) = .43
    }
    SubShader
    {
        Tags { "RenderType"="Opaque" }
        Cull Off
        CGPROGRAM
        #pragma target 3.0
        #pragma surface surf Lambert addshadow

        half _Grain;
        struct Input
        {
            float3 worldPos;
            fixed4 color : COLOR;
        };

        half fleck(float3 samplePosition)
        {
            float3 cell = frac(samplePosition * .1031);
            cell += dot(cell,cell.yzx+33.33);
            return frac((cell.x+cell.y)*cell.z);
        }

        void surf(Input i, inout SurfaceOutput output)
        {
            half fine = fleck(floor(i.worldPos * 108.0));
            half rough = fleck(floor(i.worldPos * float3(29.0,17.0,27.0)));
            half streak = sin(i.worldPos.x * 17.0 + i.worldPos.z * 24.0 + rough * 4.5) * .5 + .5;
            half wear = lerp(1.0,.72 + fine*.29 + rough*.26 + streak*.14,_Grain);
            output.Albedo = saturate(i.color.rgb * wear * 1.23);
            output.Alpha = 1.0;
        }
        ENDCG
    }
    Fallback "Diffuse"
}
