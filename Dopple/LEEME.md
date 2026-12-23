# DOPPLE

Estudio 3D fácil para Windows. Abre **Dopple.exe** (o Dopple.bat si usas tu propio Python). Nace de Shlender (el original no se toca) y usa los personajes y el modelado de Doppel.
Los menús, botones y listas son los de Windows: cogen el tema que tengas puesto. No usa Electron; es Python con Qt y OpenGL.

Doppel y Dopple son ya una sola app (idea de Delia). Arriba hay dos pestañas: **Estudio 3D** y **En vivo: cámara y VTuber**.

- **Personajes:** los 13 de Doppel, con 9 poses y 7 caras. Se cambian a la derecha, en Pose y Cara. También está el iPhone 18 Pro Max suelto.
- **Esculpir (B):** pasa el ratón por la arcilla para añadir, quitar o pintar, por los dos lados a la vez si quieres. Sirve con bolas nuevas, formas sencillas y las esculturas de Plantillas. Los personajes no se esculpen.
- **Huesos (H):** anima a los personajes. Arrastra los puntos: los cuadrados llevan manos y pies, los redondos doblan el hueso, el rombo mueve la cadera con los pies quietos y el óvalo del suelo mueve el cuerpo entero. El hueso elegido se gira también con los anillos. De cerca salen los dedos.
  - Cada cambio se guarda como clave en el fotograma en el que estés. Ve a otro, cambia la postura y Dopple rellena lo de en medio. Las claves se arrastran en la línea de tiempo; con el botón derecho se copian, se pegan o se cambia cómo se mueven.
  - **Movimientos** trae hechos respirar, saludar, andar, correr, bailar, saltar y decir sí o no, para usarlos tal cual o retocarlos.
  - Espacio reproduce, K pone una clave, coma y punto pasan de fotograma en fotograma. **Pelo suelto** mueve solos el pelo, las orejas y la cola al reproducir y al exportar.
  - **Guardar vídeo** hace un MP4 sin sonido con la vista que tengas puesta.
- **En vivo:** es Doppel dentro de esta ventana. La cámara se enciende solo al pulsar un botón y se apaga con Apagar o al cerrar. Puedes poner detrás la escena que has montado, ver un personaje sin cámara o sacarlo a una ventana aparte para OBS. Al volver a Estudio 3D el dibujo se para, pero la cámara sigue encendida hasta que pulses Apagar. Los personajes que mandas a Dopple aparecen solos en Personajes.
- **Tu cielo y tu suelo (pestaña Ambiente):** pon un skybox tuyo: panorama de 360 grados (el doble de ancho que de alto) o cruz de seis caras. Una foto normal queda fija detrás. El suelo puede ser cualquier textura, una imagen tuya o un color. Todo se guarda con la escena.
- **Texturas a tu manera:** en Material eliges cómo se pega (por los lados, como un planeta, como una lata o de frente), la mueves, la giras y cambias su tamaño.
- **Zoom hasta los átomos (Z, o la rueda encima de una cosa):** células o superficie, moléculas, átomo, núcleo, quarks y vuelta a empezar. Cada material tiene su átomo. Es una recreación, no una simulación. Esc vuelve. El zumbido de reactor se quita en Ver.
- **Dopple Player (Jugar, F5):** entra a jugar en tu escena con el personaje que quieras, o abre `Dopple Player.exe`. Trae Obby de colores, Parque de la física y Ciudad. WASD mueve, Mayúsculas corre, Espacio salta, arrastrar el ratón gira la cámara, E coge y lanza, del 1 al 7 son gestos, R vuelve al último punto y Esc abre el menú. Para hacer tu propio mundo, en Física y juego dile a cada cosa qué papel tiene: Salida, Meta, Moneda, Lava, Trampolín... Es para una persona: no tiene multijugador.
- **Tiempo real (P):** el mismo editor, con física. Las cosas caen, chocan y se apilan; las coges y las lanzas con el ratón y con X explotan. Al parar todo vuelve a su sitio, o puedes dejarlo donde ha caído. Los arcos, tubos y escaleras chocan como si fueran macizos.
- **Ropa con física:** faldas, corbatas, bufandas, colas y cascabeles caen, siguen el movimiento y chocan con el cuerpo, con otros personajes y con cubos y esferas. No hay que hacer nada. El pelo y el aro del sombrero no chocan.
- **Desde abajo no se ve:** si la cámara mira a un personaje desde abajo, se desvanece. Sube la cámara y vuelve.
- **Se actualiza sola** (solo la versión con .exe): baja la versión nueva y la pone la próxima vez que abras. Se quita en Archivo.
- **Cámara:** WASD y Q/E vuelan por la escena, y arrastrar con el botón derecho mira alrededor.
- **Ctrl+clic:** elige varias cosas o varios huesos y muévelos a la vez.
- **Caras:** muchas nuevas, como >:D y -w-, y **Crear una cara** para hacer la tuya con ojos, cejas, boca y extras. Sirven en personajes y en objetos.
- **Taller de texturas:** retoca los colores, el relieve y el dibujo de una textura, tuya o de las que vienen.
- **Luz:** en Ambiente cambias de dónde viene, su fuerza y su color. Las lámparas de la escena también alumbran.
- **Aspecto (menú Ver):** Windows 98, XP, 7, oscuro o el de tu Windows. También puedes cambiar los iconos por los tuyos.
- **Exportar:** GLB (Blender, Unity, Godot), STL y OBJ. Los personajes animados salen en el GLB con sus huesos y su animación, pero con una sola cara, la de la primera clave. Los que no tienen animación salen en la pose elegida, sin huesos.
- **Windows:** Ctrl+C copia una foto de la escena, Ctrl+V pega una imagen como textura, puedes arrastrar archivos a la ventana y crear un acceso directo desde Archivo.
- **Archivos:** las escenas de Shlender (.shl) se abren aquí. Las que lleven personajes no se abren en Shlender.

Sona y Katie son personajes de @NosiaDelia.
