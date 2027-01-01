# Binarius CLI 1.2 · Terminal

[Español](#español) · [English](#english) · [Chat](chat.md) · [Modelfile](store.md) · [Transfer](registry.md)

## Español

La clave de los coordinadores es local. Quien inicia el servicio la elige y la comparte solo con sus clientes de confianza. No es una suscripción. Por ejemplo, ejecutá `export BINARIUS_COORDINATOR_KEY="$(openssl rand -hex 32)"` una vez en Linux y arrancá los procesos desde ese mismo entorno. Si generás dos valores distintos la autenticación falla.

Extraé el paquete completo. Dejá `binarius_cli/` junto a los dos ejecutables en `bin/`. Agregá ese directorio al PATH o usá `./bin/binarius` en Linux y `.\bin\binarius.exe` en PowerShell. Los subcomandos usan Python 3.10 o posterior con SQLite. Si hace falta, seleccioná la ruta absoluta del intérprete con `BINARIUS_PYTHON`. El modo directo con archivo y `binarius-inferer` siguen siendo nativos.

Para generar texto hace falta el motor compatible en el mismo directorio o un servidor en marcha. El paquete de la CLI no incluye motor, conversor ni pesos. Los comandos de archivos funcionan sin GPU.

### Primera conversación

```sh
binarius --version
binarius pull ./modelo.gguf --as demo
binarius show demo
binarius run demo "Explicá la gravedad en una frase"
binarius run demo
```

En la conversación escribí `/?` para ver los atajos y `/bye` para salir. El razonamiento está activo por defecto. Podés pedir `--no-thinking`. Para entrada por tubería usá `echo Hola | binarius run demo`. Con `--url` elegí explícitamente un servidor de confianza. Usá el ID que anuncia ese servidor. La pregunta viaja a esa dirección y no se aplican opciones ni conversaciones locales guardadas.

```sh
binarius run local "Hola" --url http://127.0.0.1:8080
binarius run demo "Hola" --max-tokens 128 --temperature 0.2
```

### Modelos y archivos

`catalog` enumera versiones fijas de LastRemix. Cada descarga usa el nombre corto o el repositorio completo. Compruebo el tamaño de todas las partes y la cabecera principal antes de registrar el alias. Los tamaños indican bytes en disco, sin contar cachés. La compatibilidad depende de la edición del motor y del equipo.

| Alias | Repositorio | Partes / Parts | Bytes |
|---|---|---:|---:|
| qwen4 | lastremix/Qwen4-35B-A3B-binarius | 1 | 35,599,101,952 |
| glm-5090 | lastremix/GLM-5.3-Flash-binarius-1x5090 | 3 | 85,990,227,968 |
| glm-6000 | lastremix/GLM-5.3-Flash-binarius-RTX-PRO-6000 | 4 | 124,946,931,712 |

Para Hugging Face y el catálogo, instalá `huggingface_hub` en un entorno virtual y apuntá `BINARIUS_PYTHON` a su intérprete. Los ejemplos con `owner` son formatos de referencia. Sustituilos por rutas existentes. Un nombre simple para `pull` consulta el registro de Ollama si no corresponde al catálogo o a un archivo. Un alias local desconocido en `run` requiere `pull` previo. Un nombre del catálogo o una URI explícita pueden iniciar la descarga al usar `run`.

```sh
binarius catalog
binarius pull qwen4
binarius pull hf://owner/repo@main/model.gguf --as demo-hf
binarius pull ollama://library/model:tag --as demo-gguf
binarius list
binarius cp demo copia
binarius create asistente -f Modelfile
binarius show asistente --modelfile
binarius rm copia
```

En GGUF dividido de Hugging Face elegí la primera parte `nombre-00001-of-00002.gguf`. Mantengo los archivos juntos en una misma revisión. Para los GLM nativos usá los alias del catálogo. Al registrar un archivo local conservá sus partes contiguas. Un archivo individual del Hub puede ocupar espacio en la caché y en el destino.

La carpeta privada es `~/.binarius` o `BINARIUS_HOME`. Los alias guardan la ruta y la configuración, incluido el historial que guardes con `/save`, sin cifrar. Al reutilizar un nombre reemplazás su registro. `cp` copia el registro y `rm` solo quita nombres. `ls` equivale a `list`. En un Modelfile se admiten FROM, SYSTEM, PARAMETER, MESSAGE y TEMPLATE. El chat aplica SYSTEM y MESSAGE, traduce num_predict a max_tokens y envía los demás parámetros a la API. Las plantillas personalizadas se pueden guardar e inspeccionar. `run` las rechaza porque el formato de chat lo controla el motor.

**Exportación y subida.** Un destino de archivo crea una copia nueva. Los destinos remotos pueden actualizar contenido y requieren acceso a la cuenta. Con un único argumento `push owner/model:tag` publica ese alias en Ollama mediante el servicio local. Para Hugging Face el repositorio tiene que existir. Solo se suben pesos de un archivo. No transfiero el Modelfile ni el historial.

```sh
binarius push demo ./copia.gguf
binarius push demo hf://owner/repo@main/model.gguf
binarius push demo ollama://owner/model:tag
```

### Infinity

Infinity persigue un objetivo siguiendo un plan. Guarda el progreso para que puedas retomar la tarea donde la dejaste.

[Plan, aprobación, reanudación y revisión](infinity.md#español). Requiere un servidor local ya activo. Las tareas se guardan en la carpeta que elegís, fuera de la base de alias.

### Autodestrucción

Self Destruct permite elegir qué datos locales borrar según la aplicación. En esta CLI el alcance es fijo y el borrado es irreversible. Revisá los elementos afectados antes de confirmar.

En la CLI 1.2, `binarius self-destruct --dry-run` muestra la base y la cantidad de alias sin borrarlos. Cerrá las otras terminales de chat y detené los servidores administrados con `binarius stop MODELO`. Ejecutá `binarius self-destruct` en una terminal y revisá la ruta. Escribí exactamente `ERASE` para confirmar. Otra respuesta cancela. El comando rechaza confirmaciones por tubería. Si usás `BINARIUS_HOME`, indicá una ruta absoluta.

Se eliminan en una transacción todos los alias de esa base, incluidos ajustes, instrucciones y conversaciones guardadas con ellos. La CLI no ofrece deshacer. Conserva los pesos, descargas, archivos exportados, credenciales, historial de tu shell y datos de otras aplicaciones. No garantiza eliminación física ni borra copias de respaldo. Ante un error, repetí la vista previa. Si cambió la base, revisala de nuevo antes de confirmar.

### Descargar y convertir

```sh
binarius fetch hf://owner/repo/model.gguf ./nuevo.binarius --as nuevo
binarius pull ollama://owner/model:tag --convert ./otro.binarius
binarius convert ./modelo.gguf ./copia.binarius --plan
binarius convert ./modelo.gguf ./copia.binarius
binarius convert ./modelo.gguf ./copia.binarius --verify
```

`fetch` y `pull --convert` comprueban antes de descargar que exista `binarius-convert` junto al cliente. Necesitás ese componente opcional compatible y espacio para origen y destino. La copia nueva requiere un nombre libre. Si la conversión falla, el origen descargado se conserva. Podés repetir con la ruta local. Para un modelo nativo usá directamente `pull`.

### Servidores y modos

`run` reutiliza un servidor gestionado que ya anuncie el ID o inicia uno temporal para el chat y lo cierra al terminar. Para conservarlo usá `serve` en otra terminal. Si omitís el modelo se usa `BINARIUS_MODEL` o el único alias registrado. Escucha en 127.0.0.1, puerto 8080 por defecto. `start` equivale a `serve`. `ps` muestra procesos listos gestionados por la CLI y `stop` pide al propietario que cierre el servidor completo, incluidas sus variantes. No administra servidores externos.

```sh
binarius serve demo --port 8080
# En otra terminal / In another terminal
binarius ps
binarius run demo "Hola"
binarius stop demo
```

Usá un modo por puerto. Los siguientes comandos son independientes. Sustituí archivos, repositorios y configuraciones por los de tu equipo. La edición del servidor determina qué modos están disponibles.

| Comando / Command | Español | English |
|---|---|---|
| `binarius flow hf://owner/repo/model.gguf` | Experimental. Flow trae desde Hugging Face las partes del modelo que vas necesitando. El objetivo es empezar la inferencia local antes de que termine la descarga completa. | Experimental. Flow fetches weights from Hugging Face on demand so local inference can start before the entire model downloads. |
| `binarius looped glm-5090 1:3:2` | Looped le da al modelo más pasadas para procesar la misma entrada. Reutiliza un bloque de capas sin agregar parámetros. Cada pasada lleva tiempo. | Give a model more passes to process the same input. Looped reuses a block of layers without adding parameters. Extra passes take time. |
| `binarius uncensor demo direction.bin` | Uncensor busca reducir los rechazos durante la inferencia sin convertir el modelo ni reescribir sus pesos. Este modo experimental requiere un archivo de dirección compatible. Alias `abliterate`. | Reduce refusals during inference without converting the model or rewriting its weights. This experimental mode needs a compatible direction file. Alias `abliterate`. |
| `binarius nitro qwen4 draft.gguf --nitro 4` | Nitro prioriza la velocidad al generar texto. Un modelo auxiliar propone varios tokens juntos para que el principal los compruebe. Compará la ganancia de velocidad con la precisión que necesitás. DFlash2, 0 auto, 1–7. Alias `volt`. | Prioritize speed when generating text. A compatible draft model proposes several tokens at once for the main model to check. Check the trade-off between speed and accuracy. DFlash2, 0 auto, 1–7. Alias `volt`. |
| `binarius constellation constellation.json` | Constellation reparte un mismo modelo entre las GPU de distintas computadoras. Así podés ejecutar modelos que quizá no entren en un solo equipo. | Run one model across GPUs on different computers. Splitting the work lets you use models that may be too large for a single machine. |
| `binarius ressonance ressonance.json` | Ressonance busca compartir inferencia entre personas combinando modelos y capacidad de GPU. Hoy el modo experimental coordina servidores configurados. La conexión entre pares por red local o Internet está prevista. | Share inference with other people by combining models and GPU capacity. The experimental version coordinates servers you configure. Local and internet peer-to-peer sharing is planned. |
| `binarius remix "Hello"` | Remix combina varios modelos para que planifiquen, redacten y revisen una misma respuesta. Usá `--route` solo si querés que se elija un único modelo. | Bring several models together to plan, draft and review one answer. Use `--route` only when you want a single model to handle the request. |
| `binarius native model.binarius` | Abre el modelo nativo en primer plano. | Serves a native model in the foreground. |
| `binarius translate model.gguf` | Translate ejecuta modelos GGUF compatibles directamente en Binarius, sin convertir los archivos originales. La generación puede ser algo más lenta. | Run supported GGUF models directly in Binarius. Skip the conversion step and keep the original files, even if generation runs a little slower. |
| `binarius perplexity model.binarius --text sample.txt` | Envía argumentos al ejecutable de evaluación. | Forwards arguments to the evaluation binary. |

Los modos Looped y Uncensor desactivan la reutilización de prefijos. Para conversar usá el ID que devuelve el servidor con el sufijo `-looped` o `-abliterated` y su URL. El rango, la dirección y el borrador de Nitro deben ser compatibles con el modelo. Flow admite referencias fijadas a una revisión. Una caché vacía puede requerir tráfico de red y espacio de disco.

Para los [coordinadores en Linux](https://github.com/LastRemix/binarius/blob/main/docs/coordinators.es.md) y Remix, definí `BINARIUS_COORDINATOR_KEY` en el entorno. Remix usa `http://127.0.0.1:8181` salvo que elijas otro puerto con `--url`. Solo admite la dirección 127.0.0.1. Los coordinadores y comandos directos se controlan en su propia terminal.

`binarius help run` explica una orden. `binarius completion bash` imprime el guion para completar los nombres principales. También acepta zsh, fish y powershell.

## English

The coordinator key is a local secret chosen by the operator and shared only with trusted clients. No subscription is needed. For example, run `export BINARIUS_COORDINATOR_KEY="$(openssl rand -hex 32)"` once on Linux and launch both processes from that environment. Generating separate values breaks authentication.

Extract the entire archive. Keep the `binarius_cli/` directory next to the two executables in `bin/`. Put that directory on PATH or run `./bin/binarius` on Linux and `.\bin\binarius.exe` in PowerShell. Subcommands use Python 3.10+ with SQLite. Set `BINARIUS_PYTHON` to the absolute interpreter path to select it. Direct file invocation and `binarius-inferer` remain native. Install a compatible engine next to the clients for local generation or connect to a running server. The CLI package excludes weights, the engine and the converter.

### First chat

Follow the [first conversation](#primera-conversación) examples with your own GGUF. Use `/?` for interactive commands or `/bye` to quit. Reasoning defaults to on. Pass `--no-thinking` to disable it. Pipe a question with `echo Hello | binarius run demo`. When using `--url`, specify the model ID advertised by a trusted server. This sends the question to that URL without applying stored local settings or history.

### Files and transfers

See the [catalog and examples](#modelos-y-archivos). Install `huggingface_hub` in a virtual environment for Hub transfers and catalog downloads. Set `BINARIUS_PYTHON` to its interpreter. Replace owner and file placeholders with real values. Use the short name or full repository name for a pinned LastRemix model. The client checks every part size and the main signature before registration. Sizes in the table exclude caches. For split Hub GGUF files choose the first part, such as `model-00001-of-00002.gguf`. All parts use one revision. Use catalog aliases for native GLM bundles. Keep local parts together. Individual Hub downloads can occupy both cache and destination space.

A plain `pull` name selects the Ollama registry after checking the catalog and local files. Use `pull` before running unknown aliases. A catalog alias or explicit URI can trigger a download on `run`. Check engine and hardware compatibility first.

Aliases in `~/.binarius` or `BINARIUS_HOME` store file paths and settings, including explicitly saved chat history, in plain text. Reusing an alias replaces its registration. `list` and `ls` show aliases. `cp` copies the record and `rm` removes names only. Use `create` with a Modelfile and `show` to inspect it. Chat applies SYSTEM and MESSAGE, maps num_predict to max_tokens and forwards other parameters to the API. Store and inspect TEMPLATE with the file commands. Custom templates are rejected by `run` because the engine controls chat formatting.

**Push transfers weights.** A file destination creates a new copy. Remote destinations can update remote content and require account access. The one-argument form `push owner/model:tag` publishes that alias to Ollama via the local service. Hub repositories must already exist. Only single-file weights are supported. History and Modelfiles stay local.

### Infinity

Keep working toward a goal across sessions. Infinity follows a plan and saves progress so you can pick up where you left off.

[Plan, approval, resume and review](infinity.md#english). Start a local server first. Tasks stay in your chosen directory, separate from the alias database.

### Self-destruct

Self Destruct lets you choose which local data to erase in supported apps. This CLI has a fixed scope. Review it carefully before confirming irreversible deletion.

In CLI 1.2, `binarius self-destruct --dry-run` shows the database path and alias count without erasing records. Close other chats and stop managed servers with `binarius stop MODEL`. Run `binarius self-destruct` in a terminal and review the path. Type exactly `ERASE` to confirm. Any other answer cancels. Piped confirmations are refused. Use an absolute path for `BINARIUS_HOME` if set.

One transaction removes every alias in that database, including settings, instructions and chats saved with those aliases. The CLI has no undo. It keeps weights, downloads, exports, credentials, shell history and other apps' data. It does not guarantee physical erasure or delete backups. After an error, preview again. If the registry changed, review it again before confirming.

### Download and convert

Use [fetch or pull --convert](#descargar-y-convertir) to download GGUF and convert it in one command. Both check for the optional compatible `binarius-convert` companion before downloading. Choose a new destination and reserve space for source and output. On failure the source remains available for a local retry. Use `convert` with `--plan` to plan or `--verify` to check an existing output. Use plain `pull` for native models.

### Servers and modes

`run` reuses a managed server advertising the requested ID or starts one for the chat and closes it on exit. Keep a server running in another terminal with `serve` or `start`. Without a model argument, set `BINARIUS_MODEL` or register exactly one alias. The default address is 127.0.0.1 on port 8080. `ps` lists ready managed servers. `stop` asks the owner to stop the entire server including variants. External servers are unaffected.

Looped and Uncensor disable prefix reuse. For chat use the server URL and the returned ID ending in `-looped` or `-abliterated`. Layer ranges, directions and Nitro drafts require compatible models. Flow supports pinned revisions. An empty cache can require network traffic and disk space.

Pick one [mode per port](#servidores-y-modos) and replace sample paths with compatible files. Availability depends on the server build. For [Linux coordinators](https://github.com/LastRemix/binarius/blob/main/docs/coordinators.md) and Remix, set `BINARIUS_COORDINATOR_KEY` in the environment. Remix defaults to `http://127.0.0.1:8181`. Use `--url` to change the port on 127.0.0.1 only. Manage coordinators and direct commands from their own terminals.

`binarius help run` explains a command. `binarius completion bash` prints top-level completions. The other shell options are zsh, fish and powershell.
