# Retomar Game 2

Este proyecto vive en `/home/dtovar/game 2`. Trabaja desde esta carpeta en su propia ventana de Visual Studio Code. El juego de las arqueras vive en `/home/dtovar/game` y tiene su propio espacio de trabajo.

## Qué queremos hacer

Crear desde cero un juego original de terror en 2.5D con cámara lateral, escenarios inquietantes, personajes estilizados, exploración y sigilo. *Little Nightmares* es una referencia para la atmósfera. La historia, el mundo y los personajes se definirán con el usuario.

El mismo proyecto de Unity y C# sirve para Windows y Android. En PC se usa teclado o mando. En Android hay controles táctiles en horizontal y una configuración gráfica más ligera. La jugabilidad de Android también está escrita en C#.

## Qué hay ahora

- **El bosque** es la apertura jugable y transcurre de noche. La escena `Assets/Scenes/Bosque.unity` usa el modelo actual de Nilo, una cámara baja y una luz suave que lo acompaña e ilumina un tramo corto del sendero. Los árboles gigantes quedan en sombra, los troncos del fondo se distinguen en la bruma azul y la hierba cubre las botas al inicio. El arbolado se edita en [Bosque.blend](Arte/Bosque/Bosque.blend). El botón **Jugar** de la portada abre esta escena.
- **El sueño y el despertar** ocurren antes de que el jugador tome el control. En el sueño, una figura espectral de pelo corto y ojos amarillos se desliza entre los árboles y se disuelve en la bruma antes del corte a Nilo. Es la figura que Nilo perseguirá durante el juego y su diseño sigue siendo provisional. La cámara muestra a Nilo dormido desde arriba y baja hasta el plano lateral mientras se pone de pie. Nilo apoya una mano en el suelo para sentarse y sujeta la rodilla izquierda con la otra antes de cargar el peso para levantarse. La acción instalada en Unity se edita en [Nilo-Despertar-Agarre.blend](Arte/Personajes/Nilo/Nilo-Despertar-Agarre.blend).
- **Pesadilla en el parque** es el título provisional de la portada. El parque abandonado y el niño protagonista, llamado Nilo por ahora, siguen una dirección de maquetas de stop motion con tela, arcilla y pintura gastada. En la portada, los bombillos son tenues, la luna queda velada y Nilo aparece de espaldas con el suéter tejido y el bolso cruzado de su referencia. La noria animada es editable en `Arte/Portada/Noria-Maqueta.blend` y su acabado azul oscuro toma como referencia la montaña rusa del fondo.
- La [referencia de Nilo](Arte/Personajes/Nilo/Referencias/Nilo-vistas.jpeg) muestra de frente, de perfil y de espaldas al niño que servirá de base para el personaje jugable del inicio. Sus rasgos principales son el pelo oscuro en mechones, el suéter tejido con parches en los codos, el bolso de cuero cruzado, el pantalón remangado y las botas gastadas. La vista de perfil guía la silueta para la cámara lateral en 2.5D.
- El [GLB de TRELLIS](Arte/Personajes/Nilo/glb/nilo_trellis.glb) tiene una [copia base en Blender](Arte/Personajes/Nilo/Nilo.blend). [Nilo-Animado.blend](Arte/Personajes/Nilo/Nilo-Animado.blend) incorpora el retoque de la espalda a partir de la ficha, un esqueleto de 23 huesos, pesos corregidos en el bolso y una caminata de prueba en bucle. La textura está incluida en el archivo.
- [Nilo-Movimientos.blend](Arte/Personajes/Nilo/Nilo-Movimientos.blend) reúne las pruebas de caminar, correr, agacharse, avanzar con sigilo y recoger un objeto con la mano izquierda. Las cinco acciones siguen siendo editables por separado. En la demostración se reproducen en ese orden y el marcador «Contacto» indica cuándo podría sujetarse un objeto en Unity.
- [Nilo-Pulido.blend](Arte/Personajes/Nilo/Nilo-Pulido.blend) modifica la trayectoria del brazo derecho para despejar el bolso y añade levantar, caminar y correr con farola. El hueso `Farola.Anclaje` sigue la mano izquierda y sirve para montar el accesorio cuando se modele.
- [Nilo-Curvas.blend](Arte/Personajes/Nilo/Nilo-Curvas.blend) es el modelo vigente. Las acciones de caminar y correr tienen curvas Bézier con manijas `AUTO_CLAMPED`, modificadores `CYCLES`, transferencia de peso desde la cadera y movimientos secundarios en la cabeza y las manos. La respiración de 3,5 segundos está en una pista propia de Blender y tiene su propio reloj en Unity. El archivo conserva los ciclos anteriores de caminar y correr, las demás acciones y la duración de los clips a 24 fps. Parte de [Nilo-Sigilo.blend](Arte/Personajes/Nilo/Nilo-Sigilo.blend), con balanceo cruzado en sigilo, torso inclinado durante la marcha normal, mochila de lona oliva, rostro refinado y dedos índice y medio articulados.
- **La lavandería sumergida** es una escena de prueba pensada para unos dos minutos. Nilo ya es el personaje jugable. El modelo y sus clips están en `Assets/Resources/Nilo`. La cámara lateral permite revisar su silueta mientras camina, corre, se agacha, se mueve en sigilo, salta y recoge objetos. La lavandería y el vigilante sirven para probar el juego mientras definimos el inicio en el parque.
- El recorrido consiste en encontrar un fusible, activar el tablero, pasar por el área del vigilante, saltar un canal, recoger la llave y abrir la salida. Los chapoteos atraen al vigilante y las mesas sirven de escondite. Hay puntos de control y una opción de volver a jugar.
- La escena está en `Assets/Scenes/Lavanderia.unity`. El código que construye el escenario y arranca la partida está en `Assets/Scripts`. El menú de compilación está en `Assets/Editor/LaundryBuild.cs`.
- En Unity, la marcha normal arranca y frena de manera gradual. El ciclo de pasos avanza con la distancia recorrida y cada contacto dispara el sonido de pisada. Se comprobó el apoyo en marcha recta, la carrera, el sigilo, agacharse, el salto sobre el canal y la recogida del fusible. Quedan por revisar el recorrido completo y el rendimiento de esta versión en Android.

## Cómo seguir

1. Abre esta carpeta con Unity 6.3 LTS. El proyecto está configurado con `6000.3.0f1`.
2. Sigue el [README](README.md) para probar la escena, simular los controles táctiles y compilar para Windows y Android.
3. Después de ver y jugar la escena, usa lo aprendido para empezar a definir la historia con el usuario.

Para continuar en otro chat, abre Codex en la ventana de **game 2**, inicia una conversación nueva y pega este mensaje.

> Lee CONTEXTO.md y README.md para retomar Game 2. Trabaja en /home/dtovar/game 2. Revisa el primer plano jugable del bosque con Nilo antes de definir qué sucede después.
