# Game 2 · Pesadilla en el parque

Prototipo jugable de terror en 2.5D. Nilo sueña con una figura de ojos amarillos y despierta en un bosque de árboles gigantes, hierba alta y hojas que caen sobre el sendero. El control empieza cuando Nilo termina de levantarse y la cámara llega al plano lateral. El escenario es editable en [Bosque.blend](Arte/Bosque/Bosque.blend).

En la prueba de la lavandería industrial inundada, busca un fusible, devuelve la corriente, cruza la sala del vigilante y encuentra la llave de la salida. Los pasos sobre los charcos atraen al vigilante. Las mesas permiten esconderse.

## Abrir en Unity

1. En Unity Hub, agrega esta carpeta como proyecto local. Usa **Unity 6.3 LTS**. El proyecto se fijó en **6000.3.0f1**.
2. Abre **Game 2 → Abrir portada** y pulsa **Play**. El botón **Jugar** abre el bosque. Puedes abrir cada escena desde **Game 2 → Abrir bosque** o **Game 2 → Abrir lavandería**.
3. Para probar los controles táctiles con el ratón, activa **Simulate Mobile** en el objeto **Primer plano** del bosque o **Prototipo de la lavandería** y pulsa Play.

Para repetir la apertura con el juego en marcha, haz clic en la pestaña **Game** y pulsa **R**. También puedes abrir la pausa con **Esc** y elegir **Repetir apertura**. En el editor, el botón **Ⅱ** de la barra superior congela la toma para revisar un fotograma.

| Acción | PC | Android |
| --- | --- | --- |
| Moverse | WASD, flechas o joystick izquierdo | Joystick táctil |
| Correr | Mayús o RB | Llevar el joystick al borde |
| Saltar | Espacio o A | Saltar |
| Usar o esconderse | E o X | Usar |
| Moverse en sigilo | C, Control o B | Sigilo |
| Pausa | Esc o Start | Botón de pausa |

En la lavandería, activa el tablero antes de acercarte al vigilante. Al pisar el charco a velocidad normal se oye el chapoteo. Si te alcanza o caes al canal, reapareces en el último punto de control.

## Compilar

En Unity Hub instala el módulo **Windows Build Support** para compilar Windows desde un editor Linux. Para Android instala **Android Build Support**, **Android SDK & NDK Tools** y **OpenJDK**.

- **Game 2 → Compilar → Windows x64** genera **Builds/Windows/Lavanderia.exe**.
- **Game 2 → Compilar → Android APK** genera **Builds/Android/Lavanderia.apk** para Android 8 o posterior con procesador de 64 bits.

El primer prototipo usa una escena compartida en C#, el renderizador integrado de Unity y sonido procedural. En Android limita el objetivo a 30 fps, reduce las luces por objeto y desactiva las sombras dinámicas.
