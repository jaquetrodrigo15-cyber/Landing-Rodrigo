# Montaña Lab

Instalá Python y ejecutá `python -m pip install -r requirements.txt`. Iniciá con `python server.py` para desarrollo y abrí http://localhost:5000. Usá un servidor WSGI con HTTPS en producción.

## Panel privado

Configurá CRM_PASSWORD con una clave aleatoria larga y SECRET_KEY con otro valor aleatorio estable. Abrí /crm con el usuario admin. Sin contraseña el panel devuelve 404. La autenticación básica persiste en el navegador. Usá una ventana privada y cerrala al terminar.

Cada consulta se guarda en SQLite antes del aviso de Gmail. Definí CRM_DB con la ruta absoluta a un archivo dentro de un volumen persistente con permisos de escritura, fuera del directorio público. Por defecto usa instance/crm.sqlite. Usá una sola instancia y mantené copias de seguridad. Configurá límites de solicitudes en el proxy para /crm y /api/contact.

Para activar avisos y confirmaciones configurá GMAIL_APP_PASSWORD para la cuenta de Rodrigo indicada en server.py. Nunca guardes claves en Git. Verificá la recepción con un envío controlado y comprobá que los datos sobrevivan a un reinicio antes de lanzar.

La selección de servicio sustituye el chat comercial anterior. Los videos de static son ejemplos animados sin audio. El acceso directo a WhatsApp abre la conversación y no crea una ficha en el CRM.
