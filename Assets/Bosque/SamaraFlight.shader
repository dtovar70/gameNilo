Shader "Game 2/Samara en la bruma"
{
    Properties
    {
        _MainTex ("Textura de Samara", 2D) = "white" {}
        _Visibility ("Visibilidad", Range(0,1)) = 0
        _Erosion ("Disolución", Range(0,1)) = 0
        _FlightTime ("Tiempo de la aparición", Float) = 0
        _BodyOrigin ("Origen de la figura", Vector) = (0,0,0,0)
    }
    SubShader
    {
        Tags { "Queue"="Transparent-2" "RenderType"="Transparent" }
        Cull Back

        CGINCLUDE
        #include "UnityCG.cginc"

        sampler2D _MainTex;
        half _Visibility, _Erosion;
        float _FlightTime;
        float3 _BodyOrigin;

        struct Attributes
        {
            float4 vertex : POSITION;
            float3 normal : NORMAL;
            float2 uv : TEXCOORD0;
        };

        struct Varyings
        {
            float4 position : SV_POSITION;
            float2 uv : TEXCOORD0;
            float3 world : TEXCOORD1;
            half3 normal : TEXCOORD2;
        };

        Varyings Vert(Attributes vertex)
        {
            Varyings output;
            output.position = UnityObjectToClipPos(vertex.vertex);
            output.uv = vertex.uv;
            output.world = mul(unity_ObjectToWorld, vertex.vertex).xyz;
            output.normal = UnityObjectToWorldNormal(vertex.normal);
            return output;
        }

        float Hash(float3 cell)
        {
            cell = frac(cell * .1031);
            cell += dot(cell, cell.yxz + 33.33);
            return frac((cell.x + cell.y) * cell.z);
        }

        float Noise(float3 p)
        {
            float3 cell = floor(p);
            float3 f = frac(p);
            f = f*f*(3 - 2*f);
            float a = lerp(Hash(cell), Hash(cell + float3(1,0,0)), f.x);
            float b = lerp(Hash(cell + float3(0,1,0)), Hash(cell + float3(1,1,0)), f.x);
            float c = lerp(Hash(cell + float3(0,0,1)), Hash(cell + float3(1,0,1)), f.x);
            float d = lerp(Hash(cell + float3(0,1,1)), Hash(cell + float3(1,1,1)), f.x);
            return lerp(lerp(a,b,f.y), lerp(c,d,f.y), f.z);
        }

        half Shape(Varyings input, out half rim, out half fringe)
        {
            float3 relative = input.world - _BodyOrigin;
            float3 cloud = relative * float3(8.7, 12.2, 8.7) + float3(.7,-.4,.5)*_FlightTime;
            float grain = .73 * Noise(cloud) + .27 * Noise(cloud*2.64);
            float falloff = .74*grain + .20*saturate(relative.y);
            half veil = smoothstep(_Erosion-.13, _Erosion+.13, falloff);
            fringe = (1-smoothstep(.015,.105,abs(falloff-_Erosion))) * veil;
            float3 gaze = _WorldSpaceCameraPos-input.world;
            rim = pow(1 - saturate(dot(normalize(input.normal), normalize(gaze))), 2.55);
            half depth = 1 - .52*smoothstep(8,24,length(gaze));
            half knees = lerp(.67,1,smoothstep(.05,.54,relative.y));
            return _Visibility * depth * knees * veil * (.17 + .36*rim);
        }

        half4 Depth(Varyings input) : SV_Target
        {
            half rim, fringe;
            clip(Shape(input, rim, fringe) - .012);
            return 0;
        }

        half4 Color(Varyings input) : SV_Target
        {
            half rim, fringe;
            half alpha = Shape(input, rim, fringe);
            clip(alpha - .012);
            half3 original = tex2D(_MainTex,input.uv).rgb;
            half tone = dot(original, half3(.24,.56,.20));
            half grazing = saturate(dot(normalize(input.normal),normalize(half3(-.41,.59,-.58))));
            half3 interior = lerp(half3(.16,.26,.34),half3(.49,.63,.71),saturate(.28+.60*tone+.16*grazing));
            half3 contour = half3(.45,.67,.81);
            return half4(lerp(interior, contour, .48*rim+.29*fringe), alpha);
        }
        ENDCG

        Pass
        {
            ZWrite On
            ColorMask 0
            CGPROGRAM
            #pragma target 3.0
            #pragma vertex Vert
            #pragma fragment Depth
            ENDCG
        }
        Pass
        {
            ZWrite Off
            ZTest Equal
            Blend SrcAlpha OneMinusSrcAlpha
            CGPROGRAM
            #pragma target 3.0
            #pragma vertex Vert
            #pragma fragment Color
            ENDCG
        }
    }
}
