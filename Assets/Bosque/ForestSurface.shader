Shader "Game 2/Bosque"
{
    Properties
    {
        _MainTex ("UV", 2D) = "white" {}
        _Tint ("Tono", Color) = (1, 1, 1, 1)
        _Bark ("Corteza", Range(0, 1)) = 0
        _Ground ("Suelo", Range(0, 1)) = 0
        _LeafLight ("Luz dispersa", Range(0, 1)) = 0
        _Wind ("Viento", Range(0, 1)) = 0
        [Enum(UnityEngine.Rendering.CullMode)] _Cull ("Caras", Float) = 2
    }
    SubShader
    {
        Tags { "RenderType"="Opaque" }
        Cull [_Cull]
        CGPROGRAM
        #pragma target 3.0
        #pragma shader_feature_local _ FOREST_BARK FOREST_GROUND
        #pragma surface surf Lambert vertex:sway addshadow

        fixed4 _Tint;
        half _Bark, _Ground, _LeafLight, _Wind;

        struct Input
        {
            float2 uv_MainTex;
            float3 worldPos;
            fixed4 painted : COLOR;
        };

        void sway(inout appdata_full vertex)
        {
            float3 position = mul(unity_ObjectToWorld, vertex.vertex).xyz;
            float phase = _Time.y * 1.7 + position.x * 1.04 + position.z * 0.53;
            float weight = saturate(vertex.texcoord.y);
            float2 displacement = float2(sin(phase) * 0.066 + sin(phase * 2.07) * 0.017,
                cos(phase * 0.71) * 0.036) * (_Wind * weight * weight);
            vertex.vertex.xyz += mul((float3x3)unity_WorldToObject, float3(displacement.x, 0, displacement.y));
        }

        half grain(float2 samplePosition)
        {
            return frac(sin(dot(samplePosition, float2(127.1, 311.7))) * 43758.5453);
        }

        half noise(float2 samplePosition)
        {
            float2 cell = floor(samplePosition);
            float2 fracPoint = frac(samplePosition);
            fracPoint = fracPoint * fracPoint * (3.0 - 2.0 * fracPoint);
            return lerp(lerp(grain(cell), grain(cell + float2(1, 0)), fracPoint.x),
                lerp(grain(cell + float2(0, 1)), grain(cell + 1), fracPoint.x), fracPoint.y);
        }

        void surf(Input IN, inout SurfaceOutput surface)
        {
            half3 paint = IN.painted.rgb * _Tint.rgb;
            #if defined(FOREST_BARK)
            float2 uv = IN.uv_MainTex;
            half drift = noise(float2(uv.x * 24, uv.y * 1.25));
            half splits = noise(float2(uv.x * 103 + drift * 3, uv.y * 1.8));
            half grainBark = noise(float2(uv.x * 310 + drift * 5, uv.y * 16));
            half fibers = smoothstep(.34, .7, splits);
            half grooves = smoothstep(.25, .68, noise(float2(uv.x * 52 + drift * 2, uv.y * .76)));
            half bark = .33 + grooves * .52 + fibers * .43 + grainBark * .26;
            half moss = smoothstep(.36, .65, noise(float2(uv.x * 19, uv.y * 1.8)))
                * (1 - smoothstep(.20, 2.7, uv.y));

            paint *= lerp(1, bark, _Bark);
            paint = lerp(paint, paint * half3(.72, 1.24, .62), moss * _Bark);
            #elif defined(FOREST_GROUND)
            float2 ground = IN.worldPos.xz;
            half clods = noise(ground * 5.4 + 3.1 * noise(ground * 1.95));
            half speckle = noise(ground * 66);
            half gravel = smoothstep(.60, .93, noise(ground * 28 + clods));
            half soil = .48 + .55 * clods + .29 * speckle + .52 * gravel;

            paint *= lerp(1, soil, _Ground);
            paint = lerp(paint, paint * half3(1.37, .98, .65), clods * _Ground * .51);
            #endif
            surface.Albedo = paint;
            surface.Emission = paint * _LeafLight;
            surface.Alpha = 1;
        }
        ENDCG
    }
    Fallback "Diffuse"
}
