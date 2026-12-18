# Montaña Lab

Instalá Python y ejecutá `python -m pip install -r requirements.txt`. Iniciá con `python server.py` para desarrollo y abrí http://localhost:5000. Usá un servidor WSGI con HTTPS en producción.

## Panel privado

Configurá CRM_PASSWORD con una clave aleatoria larga y SECRET_KEY con otro valor aleatorio estable. Abrí /crm con el usuario admin. Sin contraseña el panel devuelve 404. La autenticación básica persiste en el navegador. Usá una ventana privada y cerrala al terminar.

Cada consulta se guarda en SQLite antes del aviso de Gmail. Definí CRM_DB con la ruta absoluta a un archivo dentro de un volumen persistente con permisos de escritura, fuera del directorio público. Por defecto usa instance/crm.sqlite. Usá una sola instancia y mantené copias de seguridad. Configurá límites de solicitudes en el proxy para /crm y /api/contact.

Para activar avisos y confirmaciones configurá GMAIL_APP_PASSWORD para la cuenta de Rodrigo indicada en server.py. Nunca guardes claves en Git. Verificá la recepción con un envío controlado y comprobá que los datos sobrevivan a un reinicio antes de lanzar.

## MONTI

1. En el entorno del servidor agregá GEMINI_API_KEY y reiniciá el servicio. El modelo por defecto es gemini-3.1-flash-lite. Podés cambiarlo con GEMINI_MODEL. La aplicación lee variables de entorno directamente.
2. Entrá a /crm con el usuario admin y elegí Configurar MONTI. Editá el tono, la información comercial y las respuestas rápidas. Solo incluí datos públicos.
3. Guardá un borrador y probá preguntas. Marcá Probar directamente con Gemini para verificar la clave incluso con una pregunta rápida. Comprobá que la fuente indicada sea Gemini.
4. Publicá cuando estés conforme. Recargá la página pública y abrí el chat. Las preguntas rápidas usan coincidencia exacta sin tildes ni puntuación. Las demás consultas usan Gemini y pueden generar costos. Si falta la clave, solo funcionan las rápidas.
5. El botón Pedir propuesta lleva al formulario. La última pregunta queda como texto editable. El historial de hasta tres intercambios se adjunta solo si el visitante da su consentimiento. El acceso directo a WhatsApp no genera una ficha.

El panel administra instrucciones y contenido de referencia sin modificar los pesos del modelo. Gemini recibe la configuración pública y hasta tres intercambios previos. MONTI no recibe las notas internas. Tratá el historial compartido como texto aportado por el visitante. Configurá cuotas de Gemini y límites de solicitudes en el proxy para /api/chat. El límite interno por IP aplica por proceso.

La presentación con audio se reproduce a pedido en Ver con sonido. Los ejemplos de servicio siguen disponibles por separado.

Ejecutá python -m unittest -v test_monti para verificar la publicación, el consentimiento y la integración simulada.

## Uso privado en esta PC

Con las dependencias instaladas, ejecutá `python local_monti.py`. El iniciador abre http://127.0.0.1:5087/crm/monti. Usá admin y la clave que podés consultar con `python local_monti.py --mostrar` desde el mismo perfil de Windows. La clave se guarda cifrada con DPAPI en %LOCALAPPDATA%\MontanaLab\admin.dpapi. Mantené la consola abierta. Al cerrar el navegador, las credenciales básicas pueden permanecer activas hasta cerrar todas sus ventanas. No expongas el servidor a la red.

En Conectar Gemini en esta PC, pegá una clave de Google AI Studio y pulsá Conectar y probar. Una prueba correcta indica Gemini respondió correctamente. Para terminar elegí Desconectar y cerrá la consola. La clave que pegues dura solo hasta la desconexión o el cierre. Los datos y borradores de esta PC quedan en %LOCALAPPDATA%\MontanaLab\pruebas.sqlite. No se sincronizan automáticamente con el servidor público. Los avisos de correo quedan desactivados en este modo.
