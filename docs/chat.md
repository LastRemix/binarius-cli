# Chat · Python 3.10+ · Linux / Windows

[Español](#español) · [English](#english)

```python
from binarius_cli.chat import chat

history = []
status = chat(url, model, question, history=history,
              options={"max_tokens": 256, "temperature": 0.2})
```

## Español

Usá la URL base HTTP(S) del servidor, el identificador del modelo y una pregunta de texto. También podés pasar una URL que termine en `/v1` o en `/v1/chat/completions`. El ejemplo supone que definiste `url`, `model` y `question`. Solo hace falta la biblioteca estándar.

Con `question=None` en una terminal, escribí una pregunta por línea. Con entrada redirigida, el texto completo forma una sola consulta, incluso si empieza con una barra. Si además pasás una pregunta, se agrega en la línea siguiente. La entrada en blanco se rechaza en modo de una sola consulta.

| Comando interactivo | Efecto |
| --- | --- |
| `/?`, `/help` | Ver los comandos. |
| `/bye`, `/exit` o fin de entrada | Terminar con código 0. |
| `/clear` | Vaciar el historial y conservar la configuración. |
| `/set system Respondé en español` | Cambiar la instrucción de sistema. Usá `/set system` para quitarla. |
| `/set parameter temperature 0.2`, `/set max_tokens 256` | Ajustar una opción para los próximos turnos. Los valores se interpretan como JSON o texto. |
| `/show info`, `/show system`, `/show parameters`, `/show history` | Consultar el modelo seleccionado, la instrucción, las opciones o los mensajes. |
| `/list` | Mostrar los identificadores que devuelve `models()`. |
| `/load ejemplo` | Seleccionar ese identificador para la próxima consulta y vaciar los mensajes. Si hay catálogo, primero comprueba que exista. |
| `/save copia` | Entregar una copia del estado a `save(name, model, history, options, system)`. |

El razonamiento se solicita de forma predeterminada. Usá `/set enable_thinking false` o `options={"enable_thinking": False}` para desactivarlo. Se imprime la primera respuesta por partes desde `delta.content`. Los campos de razonamiento separados quedan fuera de la salida y del historial. Solo se agrega el intercambio a la lista `history` al recibir texto y el cierre `[DONE]`. Si la conexión se corta, podés haber visto una respuesta parcial.

`system` se antepone al historial en cada pedido. Pasá las opciones de la API en `options`. La función controla `model`, `messages` y `stream`. Los cambios de opciones duran hasta salir. Sin las funciones correspondientes, listar y guardar quedan deshabilitados. La selección cambia el identificador enviado al servidor. El almacenamiento depende de la función de guardado.

La función devuelve 0 si termina bien. Los errores de entrada, conexión o respuesta se informan con `ValueError`, `RuntimeError` u `OSError`. Los errores de comandos se muestran por la salida de error y permiten seguir escribiendo.

## English

Supply the HTTP(S) server base URL, model ID and a text question. URLs ending in `/v1` or `/v1/chat/completions` also work. The example assumes you defined `url`, `model` and `question`. Only the standard library is required.

With `question=None` in a terminal, enter one question per line. Redirected input becomes one message, even when it starts with a slash. If you also supply a question, it follows on the next line. Single requests reject blank input.

| Interactive command | Effect |
| --- | --- |
| `/?`, `/help` | Show commands. |
| `/bye`, `/exit` or end of input | Exit with code 0. |
| `/clear` | Clear history and keep settings. |
| `/set system Answer in English` | Change the system instruction. Use `/set system` to remove it. |
| `/set parameter temperature 0.2`, `/set max_tokens 256` | Set a request option for subsequent turns. Values are parsed as JSON or text. |
| `/show info`, `/show system`, `/show parameters`, `/show history` | Inspect the selected model, instruction, options or messages. |
| `/list` | Display the IDs returned by `models()`. |
| `/load example` | Select an ID for the next request and clear messages. If a catalog is available, check membership first. |
| `/save copy` | Pass a snapshot to `save(name, model, history, options, system)`. |

Reasoning is requested by default. Use `/set enable_thinking false` or `options={"enable_thinking": False}` to disable it. The client prints `delta.content` incrementally for the first choice. Separate reasoning fields stay out of both output and history. The exchange is appended to the supplied `history` list only after text and the final `[DONE]` arrive. A broken connection can leave partial output on screen.

`system` precedes history on each request. Pass API parameters in `options`. The function controls `model`, `messages` and `stream`. Option changes last until exit. Listing and saving require their respective callbacks. Selection changes the ID sent to the server. Persistence depends on the save callback.

The function returns 0 on success. Input, connection and response failures raise `ValueError`, `RuntimeError` or `OSError`. Command errors go to standard error and leave the terminal ready for another command.

## Pruebas sin servidor / Offline tests

```sh
# Linux
python3 -B -m unittest discover -s tests -p test_chat.py -v

# Windows
py -3 -B -m unittest discover -s tests -p test_chat.py -v
```
