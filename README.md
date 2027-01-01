<p align="center"><img src="docs/assets/cover.svg" width="100%" alt="Binarius CLI v1"></p>

<p align="center">
  <a href="https://binarius.ai/#getbin"><img height="28" alt="Release v1" src="docs/assets/badge-v1.svg"></a>
  <a href="https://binarius.ai/downloads/v1/binarius-cli-v1.1.0-linux-x86_64.tar.gz"><img height="28" alt="Linux x64" src="docs/assets/badge-linux.svg"></a>
  <a href="#build-and-test"><img height="28" alt="C++ 17" src="docs/assets/badge-cpp.svg"></a>
  <a href="https://binarius.ai/downloads/v1/binarius-cli-v1.1.0-windows-x64.zip"><img height="28" alt="Windows x64" src="docs/assets/badge-windows.svg"></a>
  <a href="LICENSE"><img height="28" alt="License MIT" src="docs/assets/badge-mit.svg"></a>
</p>

<p align="center"><a href="https://github.com/LastRemix/binarius-cli"><strong>★ Star this CLI / Dejá una estrella</strong></a> &nbsp; · &nbsp; <a href="https://discord.gg/VUFTh97VzU">Join Discord / Sumate a Discord</a> &nbsp; · &nbsp; <a href="https://binarius.ai/docs/">Docs EN</a> / <a href="https://binarius.ai/docs/es/">ES</a></p>

<p align="center">
<a href="#infinity"><img src="docs/assets/features/infinity.svg" width="100%" alt="Infinity"></a>
<a href="#looped"><img src="docs/assets/features/looped.svg" width="100%" alt="Looped"></a>
<a href="#remix"><img src="docs/assets/features/remix.svg" width="100%" alt="Remix"></a>
<a href="#uncensor"><img src="docs/assets/features/uncensor.svg" width="100%" alt="Uncensor"></a>
<a href="#translate"><img src="docs/assets/features/translate.svg" width="100%" alt="Translate"></a>
<a href="#flow"><img src="docs/assets/features/flow.svg" width="100%" alt="Flow"></a>
<a href="#constellation"><img src="docs/assets/features/constellation.svg" width="100%" alt="Constellation"></a>
<a href="#ressonance"><img src="docs/assets/features/ressonance.svg" width="100%" alt="Ressonance"></a>
<a href="#nitro"><img src="docs/assets/features/nitro.svg" width="100%" alt="Nitro"></a>
<a href="#self-destruct"><img src="docs/assets/features/self-destruct.svg" width="100%" alt="Self-destruct"></a>
</p>

# Binarius CLI · Linux & Windows x64

Two MIT clients for [Binarius Inferer](https://github.com/lastremix/binarius). `binarius` runs the engine from your terminal. `binarius-inferer` checks GGUF or `.binarius` headers and starts the local server. The engine is separate. Windows x64 clients were tested under Wine.

[Examples / Ejemplos](#ejemplos-de-terminal--terminal-examples)

[Español](#español) · [English](#english)

## CLI 1.2 preview · [Commands / Comandos](docs/commands.md)

[Linux x86-64](https://github.com/LastRemix/binarius-cli/releases/download/v1.2.0-preview.1/binarius-cli-v1.2.0-linux-x86_64.tar.gz) · [Windows x64](https://github.com/LastRemix/binarius-cli/releases/download/v1.2.0-preview.1/binarius-cli-v1.2.0-windows-x64.zip) · [SHA-256](https://github.com/LastRemix/binarius-cli/releases/download/v1.2.0-preview.1/CLI-SHA256SUMS)

Download the **complete CLI archive** from the [1.2 preview](https://github.com/LastRemix/binarius-cli/releases/tag/v1.2.0-preview.1) or [stable 1.1](https://binarius.ai/#getbin). Extract into separate folders. We tested the Windows preview under Wine. Native Windows testing is pending. Keep `bin/binarius_cli/` with the executables. The new commands need Python 3.10+ with SQLite. Install `huggingface_hub` in a virtual environment for the Hub catalog. Point `BINARIUS_PYTHON` to its interpreter. Local chat also requires a compatible server binary.

Descargá el **paquete completo** de la [vista previa 1.2](https://github.com/LastRemix/binarius-cli/releases/tag/v1.2.0-preview.1) o la [versión estable 1.1](https://binarius.ai/#getbin). Usá carpetas separadas. Probamos la vista previa para Windows con Wine. Falta probarla en Windows nativo. Conservá `bin/binarius_cli/` junto a los ejecutables. Los comandos nuevos usan Python 3.10+ con SQLite. Para el catálogo del Hub instalá `huggingface_hub` en un entorno virtual y apuntá `BINARIUS_PYTHON` a su intérprete. El chat local también necesita el servidor compatible.

```sh
binarius catalog
binarius pull ./model.gguf --as demo
binarius run demo "Hello"
binarius help run
```

[Chat](docs/chat.md) · [Modelfile](docs/store.md) · [Pull & push](docs/registry.md) · [Flow, Remix, Looped, Uncensor, Constellation, Ressonance, Nitro](docs/commands.md#servidores-y-modos)

## [Engine usage plans / Planes de uso del motor](https://binarius.ai/#plans)

- **[FREE · $0](https://binarius.ai/#getbin)** — Noncommercial personal, educational and research use. Businesses may evaluate the engine internally outside production, without providing services to third parties. Uso personal, educativo y de investigación sin fines comerciales. Las empresas pueden evaluarlo internamente sin usarlo en producción ni prestar servicios a terceros.
- **[SUPPORTER · USD 10](https://buy.stripe.com/9B628rfKfdJl8aUgYt0kE00)** — Monthly contributions are voluntary. You keep the same permissions and features as Free. Technical support is not guaranteed. El aporte mensual es voluntario. Conservás los mismos permisos y funciones que en Free, sin garantía de soporte técnico. Join our Discord and enter your Discord User ID at checkout. We manually confirm payment for the Support role and private #early-access channel for future experimental builds. Applicable taxes are extra. Cancel by email. Sumate al Discord e ingresá tu ID de usuario al pagar. Verificamos el pago manualmente para darte el rol Support y acceso al canal privado #early-access con futuras versiones experimentales. Se suman los impuestos que correspondan. Podés cancelar por correo. [Contact@lastremix.com](mailto:Contact@lastremix.com)
- **[ENTERPRISE · Contact us / Contactanos](mailto:Contact@lastremix.com?subject=Binarius%20Enterprise)** — A separate agreement is required before using the engine in commercial production or providing services to third parties. Necesitás un acuerdo previo y separado para usar el motor en producción comercial o prestar servicios a terceros.

The standalone CLI remains MIT licensed. La CLI independiente conserva la licencia MIT.

## Linux x86-64 · Install / Instalación

**Inferer v1.** The engine installer targets the original bundle. Download it directly from binarius.ai. Use the separate CLI 1.2 preview for Infinity and self-destruct.

El instalador del motor apunta al paquete original. Descargalo directamente desde binarius.ai. Para Infinity y self-destruct usá la vista previa independiente de la CLI 1.2.

Run this command only if you accept the [binary agreement](https://binarius.ai/downloads/v1/BINARY-LICENSE.md). It installs the stable release of Inferer v1 and both clients together without `sudo`. Commands go in `~/.local/bin`. Model weights are excluded. You can also install the [MIT CLI](https://binarius.ai/#getbin) separately.

Ejecutá esta orden solo si aceptás el [acuerdo binario](https://binarius.ai/downloads/v1/BINARY-LICENSE.md). Instala la versión estable de Inferer v1 junto con sus dos clientes sin usar `sudo`. Los comandos quedan en `~/.local/bin`. No incluye pesos. También podés instalar la [CLI MIT](https://binarius.ai/#getbin) por separado.

```sh
curl -fsSL https://binarius.ai/install.sh | sh
```

## Compatible with your favourite harness / Compatible con tu herramienta favorita

<img width="84" height="84" src="docs/assets/harness/hermes.png" alt="Hermes"> &nbsp; <img width="52" height="52" src="docs/assets/harness/t3.png" alt="T3 Code"> &nbsp; <img width="52" height="52" src="docs/assets/harness/orca.png" alt="Orca"> &nbsp; <img width="52" height="52" src="docs/assets/harness/rex.png" alt="Rex"> &nbsp; <img width="52" height="52" src="docs/assets/harness/opencode.png" alt="OpenCode"> &nbsp; <img width="52" height="52" src="docs/assets/harness/curl.svg" alt="cURL">

[Direct downloads / Descargas directas](https://binarius.ai/#getbin) · [Setup guides / Guías de configuración](https://binarius.ai/#harness) · [Press kit / Kit de prensa (ZIP)](https://binarius.ai/press/Binarius-press.zip)

Try local chat / Probá el chat local · `local` · `http://127.0.0.1:8080/v1`

For T3 Code and OpenCode, start the server with `--max-context 65536 --pending-timeout-ms 240000`. In Rex, the example creates a new session and keeps its output available.

Para T3 Code y OpenCode, iniciá el servidor con `--max-context 65536 --pending-timeout-ms 240000`. En Rex, el ejemplo crea una sesión nueva y deja el resultado disponible.

<details>
<summary>Hermes Agent 1.0.6 · 65,536 tokens · --max-context 65536 · Try local chat / Probá el chat local</summary>

```sh
hermes chat --safe-mode --oneshot --provider custom --base-url http://127.0.0.1:8080/v1 --model local -q "What is 19 times 17? Reply with only the number."
```

</details>

<details>
<summary>T3 Code 0.1.18 · Settings → Providers → Add provider → OpenCode 2.7 · binarius/local · Setup guides / Guías de configuración</summary>

```sh
test ! -e opencode.jsonc && test ! -e opencode.json && (set -C; printf '%s\n' '{"providers":{"binarius":{"name":"Binarius","package":"@opencode/ai/providers/openai-compatible","settings":{"baseURL":"http://127.0.0.1:8080/v1"},"models":{"local":{"name":"Binarius local"}}}}}' > opencode.json)
```

</details>

<details>
<summary>Orca 1.4.329 (Stably) · Terminal · Binarius CLI 1.1 · Setup guides / Guías de configuración</summary>

```sh
binarius run local "What is 19 times 17? Reply with only the number." --url http://127.0.0.1:8080
```

</details>

<details>
<summary>Rex 1.0.1 (Superlogical) · Linux · Binarius CLI 1.1 · Setup guides / Guías de configuración</summary>

```sh
session=$(rex new) && block=$(rex run -s "$session" --wait --keep-open --shell=none --env PATH -- binarius run local "What is 19 times 17? Reply with only the number." --url http://127.0.0.1:8080) && rex capture -s "$session" -b "$block" --trim --unwrap
```

</details>

<details>
<summary>OpenCode 2.7 · binarius/local · Setup guides / Guías de configuración</summary>

```sh
OPENCODE_CONFIG_CONTENT='{"providers":{"binarius":{"name":"Binarius","package":"@opencode/ai/providers/openai-compatible","settings":{"baseURL":"http://127.0.0.1:8080/v1"},"models":{"local":{"name":"Binarius local"}}}}}' opencode run --standalone --title 'Local check' -m binarius/local "What is 19 times 17?"
```

</details>

<details>
<summary>cURL · Chat Completions · Try local chat / Probá el chat local</summary>

```sh
curl -fsS http://127.0.0.1:8080/v1/chat/completions -H "Content-Type: application/json" -d '{"model":"local","messages":[{"role":"user","content":"What is 19 times 17? Reply with only the number."}],"max_tokens":256}'
```

</details>

## Engine speed · Velocidad del motor · Qwen4-35B-A3B

<details open>
<summary>2026-12-19 · 200 JSON objects / 200 objetos JSON · Two experimental Binarius builds / Dos versiones experimentales de Binarius</summary>

[![Binarius 896.3 · Control 715.8 tok/s](docs/assets/json-19.svg)](https://binarius.ai/benchmarks/?set=19&workload=struct)

Binarius 896.3 · Control 715.8 tok/s · [View both runs / Ver ambas corridas](https://binarius.ai/benchmarks/?set=19&workload=struct)

</details>

Mean of two runs per workload on one RTX 5090, 14 Dec 2026. Different model packages. Pre-release engine. Media de dos corridas por carga en una RTX 5090, 14/12/2026. Paquetes distintos. Motor previo al lanzamiento. [Compare runs · Comparar corridas](https://binarius.ai/benchmarks/?set=14&workload=prose)

<details open>
<summary>Prose / Prosa · 1200 tokens · Binarius +82.1% vs Strata Ultra</summary>

[![Prose / Prosa · Binarius 245.3, Strata Ultra 134.7, llama.cpp 103.5 tok/s](docs/assets/speed-2.svg)](https://binarius.ai/benchmarks/?workload=prose)

Binarius 245.3, Strata Ultra 134.7, llama.cpp 103.5 tok/s

</details>

<details>
<summary>Conversation / Conversación · 1200 tokens</summary>

[![Conversation / Conversación · Binarius 229.6, Strata Ultra 209.9, llama.cpp 53.4 tok/s](docs/assets/speed-0.svg)](https://binarius.ai/benchmarks/?workload=conv)

Binarius 229.6, Strata Ultra 209.9, llama.cpp 53.4 tok/s

</details>

<details>
<summary>Structured output / Salida estructurada · 8192 tokens</summary>

[![Structured output / Salida estructurada · Binarius 235.5, Strata Ultra 155.8, llama.cpp 105.6 tok/s](docs/assets/speed-1.svg)](https://binarius.ai/benchmarks/?workload=struct)

Binarius 235.5, Strata Ultra 155.8, llama.cpp 105.6 tok/s

</details>

## Español

Incluyo dos clientes MIT en C++17 y comandos en Python. `binarius` ejecuta el motor desde la terminal. `binarius-inferer` comprueba la cabecera de archivos GGUF o `.binarius` e inicia el servidor local. Probé los clientes de Windows x64 bajo Wine.

**Paquetes precompilados.** Para ver la ayuda sin compilar, extraé el paquete en una carpeta vacía y ejecutá desde esa carpeta `./bin/binarius-inferer --help` en Linux o `.\bin\binarius-inferer.exe --help` en Windows. Sustituí `local/bin` por `bin` en los ejemplos de uso. El motor se obtiene por separado y va en esa misma carpeta de ejecutables.

**Desde fuentes.** Para compilar los dos clientes MIT necesitás CMake 3.16 o posterior y un compilador de C++17. Obtené el motor por separado bajo sus condiciones. Instalá las herramientas compatibles junto a los clientes, en `local/bin` si usás los ejemplos de abajo.

### Compilación y pruebas

En Linux usá una terminal desde la raíz del proyecto.

```sh
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON
cmake --build build
(cd build && ctest --output-on-failure)
cmake --install build --prefix "$PWD/local"
```

En Windows usá PowerShell con las herramientas de C++ de Visual Studio y el generador de Visual Studio predeterminado.

```powershell
cmake -S . -B build-win -A x64 -DBUILD_TESTING=ON
cmake --build build-win --config Release
Push-Location build-win
ctest -C Release --output-on-failure
Pop-Location
cmake --install build-win --config Release --prefix "$PWD/local"
```

Con MinGW-w64 x64, poné el compilador y sus bibliotecas de ejecución en `PATH`. En una carpeta de compilación nueva reemplazá `-A x64` por `-G "MinGW Makefiles" -DCMAKE_BUILD_TYPE=Release`. CMake agrega `-municode` al enlazar.

Las pruebas opcionales usan Python 3.10 o posterior y archivos de ejemplo. En Windows x64 usá Python 3.10 o posterior y una carpeta temporal que admita enlaces físicos, por ejemplo en NTFS. El auxiliar de prueba se compila aparte y queda fuera de la instalación. Para compilar sin Python, elegí `-DBUILD_TESTING=OFF` y omití el paso de CTest.

### Uso

| Cliente | Comportamiento |
|---|---|
| `binarius` | Ofrece subcomandos. Con una ruta de modelo como primer argumento conserva la llamada a `binarius-core`. |
| `binarius-inferer native` | Comprueba la extensión y la firma de un archivo `.binarius` y pasa la ruta absoluta y las opciones a `binarius-serve`. |
| `binarius-inferer translate` | Comprueba la extensión y la firma de un archivo `.gguf` y lo abre de la misma manera. En modelos partidos usá la primera parte. |
| `binarius-inferer convert` | Requiere `binarius-convert`, una herramienta local opcional que no se incluye en esta entrega. Acepta un GGUF, un destino `.binarius` y, opcionalmente, `--plan` o `--verify`. |

En Windows todos los ejecutables llevan `.exe`. Los clientes abren el programa vecino sin intérprete de comandos. Conservan la entrada, la salida y los errores estándar. Si falta el programa, falla el inicio o se rechaza la entrada, el cliente devuelve 2. Una vez iniciado, rige el código de salida del programa. En Windows el cliente espera hasta que termine. El servidor queda en primer plano. Elegí una sola de las dos últimas órdenes por puerto.

### Ejemplos de terminal / Terminal examples

Linux

```sh
local/bin/binarius-inferer --help
local/bin/binarius modelo.binarius --prompt "Hola"
local/bin/binarius-inferer native modelo.binarius --host 127.0.0.1 --port 8080
local/bin/binarius-inferer translate modelo.gguf --host 127.0.0.1 --port 8080
```

Windows x64 (PowerShell)

```powershell
.\local\bin\binarius-inferer.exe --help
.\local\bin\binarius.exe "mi modelo.binarius" --prompt "Hola"
.\local\bin\binarius-inferer.exe native "mi modelo.binarius" --host 127.0.0.1 --port 8080
.\local\bin\binarius-inferer.exe translate "mi modelo.gguf" --host 127.0.0.1 --port 8080
```

## English

**Prebuilt packages.** To view help without building, extract the package into an empty directory. From there run `./bin/binarius-inferer --help` on Linux or `.\bin\binarius-inferer.exe --help` on Windows. Use `bin` in place of `local/bin` in the usage examples. Place the separately obtained engine in the same directory as the clients.

**From source.** Building the two MIT clients requires CMake 3.16 or later and a C++17 compiler. Obtain the engine separately under its own terms. Install compatible companion tools next to the clients, in `local/bin` for the examples above.

### Build and test

Run the [build commands](#compilación-y-pruebas) from the project root. Use a terminal on Linux or PowerShell with Visual Studio C++ tools and the default Visual Studio generator on Windows.

For x64 MinGW-w64, put the compiler and its runtime libraries on `PATH`. Use a fresh build directory and replace `-A x64` with `-G "MinGW Makefiles" -DCMAKE_BUILD_TYPE=Release`. CMake adds `-municode` when linking.

Optional tests use Python 3.10 or later and sample files. On Windows x64, use Python 3.10 or later and a temporary directory that supports hard links, such as one on NTFS. The test helper is built separately and excluded from installation. To build without Python, use `-DBUILD_TESTING=OFF` and skip CTest.

### Usage

| Client | Behavior |
|---|---|
| `binarius` | Offers subcommands. With a model file as the first argument it still forwards to `binarius-core`. |
| `binarius-inferer native` | Checks the extension and signature of a `.binarius` file and forwards its absolute path and options to `binarius-serve`. |
| `binarius-inferer translate` | Checks the extension and signature of a `.gguf` file and opens it the same way. For split models, use the first part. |
| `binarius-inferer convert` | Requires the optional local tool `binarius-convert`, which is absent from this release. Accepts a GGUF file, a `.binarius` destination and an optional `--plan` or `--verify` flag. |

All Windows executable names end in `.exe`. The clients start the companion directly without a shell and preserve standard input, output and error streams. A missing companion, launch failure or rejected input returns 2. Once the companion starts, its exit code applies. On Windows the client waits for it to finish. The server runs in the foreground. In the [terminal examples](#ejemplos-de-terminal--terminal-examples), run only one of the last two commands per port.

## Inside Binarius / Funciones de Binarius

Use the CLI 1.2 preview for these examples. The engine and compatible files are separate. For Remix and the Linux coordinators, you choose a private value for `BINARIUS_COORDINATOR_KEY` on your own machine. Use the same value in the client and coordinator. Remix connects only to this computer, by default at `127.0.0.1:8181`. No account or subscription is required for this key.

Usá la vista previa de la CLI 1.2 para estos ejemplos. El motor y los archivos compatibles se consiguen por separado. Para Remix y los coordinadores de Linux, vos elegís un valor privado para `BINARIUS_COORDINATOR_KEY` en tu equipo. Usá el mismo en el cliente y el coordinador. Remix se conecta solo a esta computadora, por defecto en `127.0.0.1:8181`. La clave no requiere cuenta ni suscripción.

[CLI 1.2 preview](https://github.com/LastRemix/binarius-cli/releases/tag/v1.2.0-preview.1) · [CLI 1.1 stable](https://github.com/LastRemix/binarius-cli/releases/tag/v1.1.0) · [Docs EN](https://binarius.ai/docs/#features) · [Docs ES](https://binarius.ai/docs/es/#features)

### Infinity

Keep working toward a goal across sessions. Infinity follows a plan and saves progress so you can pick up where you left off. In the CLI 1.2 preview, start a local server and give Infinity a text task in a new folder with `--workdir`. Review the plan, approve it with `--start` and use `--resume` after an interruption. The same model reviews its answer. A blocked task needs your decision.

Infinity persigue un objetivo siguiendo un plan. Guarda el progreso para que puedas retomar la tarea donde la dejaste. En la vista previa de la CLI 1.2, iniciá un servidor local y asignale una tarea de texto en una carpeta nueva con `--workdir`. Revisá el plan, aprobalo con `--start` y usá `--resume` tras un corte. El mismo modelo revisa su respuesta. Si la tarea queda bloqueada, vos decidís si reintentar.

`binarius infinity local "19 × 17?" --workdir ./task`

[Infinity · EN / ES](docs/infinity.md)

### Looped

Give a model more passes to process the same input. Looped reuses a block of layers without adding parameters. Extra passes take time. On a compatible model, `1:3:2` sets the layer range and the number of passes. Choose the server’s -looped model ID to use it. Compare the result with the base model on the same question.

Looped le da al modelo más pasadas para procesar la misma entrada. Reutiliza un bloque de capas sin agregar parámetros. Cada pasada lleva tiempo. En un modelo compatible, `1:3:2` indica el rango de capas y la cantidad de pasadas. Elegí el identificador que termina en -looped y compará la respuesta con la del modelo base para la misma pregunta.

`binarius looped glm-5090 1:3:2`

### Remix

Bring several models together to plan, draft and review one answer. Use `--route` only when you want a single model to handle the request. Use the CLI 1.2 preview with Ressonance running on this computer. Configure separate models for the different roles. Set `BINARIUS_COORDINATOR_KEY` to the local value you chose. The client connects to `127.0.0.1:8181` by default.

Remix combina varios modelos para que planifiquen, redacten y revisen una misma respuesta. Usá `--route` solo si querés que se elija un único modelo. Usá la vista previa de la CLI 1.2 con Ressonance en esta computadora. Configurá modelos distintos para los roles y definí `BINARIUS_COORDINATOR_KEY` con el valor local que elegiste. El cliente se conecta a `127.0.0.1:8181` por defecto.

`binarius remix "Hello"`

### Uncensor

Reduce refusals during inference without converting the model or rewriting its weights. This experimental mode needs a compatible direction file. Replace `direction.bin` with the file for your model. Select the -abliterated variant for a request or use the original model ID to return to normal behavior. The effect varies by model and request.

Uncensor busca reducir los rechazos durante la inferencia sin convertir el modelo ni reescribir sus pesos. Este modo experimental requiere un archivo de dirección compatible. Reemplazá `direction.bin` por el archivo de tu modelo. Elegí la variante que termina en -abliterated para la consulta o volvé al identificador original. El efecto depende del modelo y de la consulta.

`binarius uncensor demo direction.bin`

### Translate

Run supported GGUF models directly in Binarius. Skip the conversion step and keep the original files, even if generation runs a little slower. Point the engine at the GGUF file. For a split model, select the first part and keep the rest in the same folder. Other formats require a compatible reader. Translate works at the model file level.

Translate ejecuta modelos GGUF compatibles directamente en Binarius, sin convertir los archivos originales. La generación puede ser algo más lenta. Indicá la ruta del GGUF. Si está dividido, elegí la primera parte y dejá las demás en la misma carpeta. Otros formatos requieren un lector compatible. Translate trabaja con archivos de modelos.

`binarius translate model.gguf`

### Flow

Experimental. Flow fetches weights from Hugging Face on demand so local inference can start before the entire model downloads. Replace owner, repo and the file name with a valid source. Keep a connection for uncached data. A run may transfer the whole file. Our cached test did not measure how soon a fresh download can generate its first token.

Experimental. Flow trae desde Hugging Face las partes del modelo que vas necesitando. El objetivo es empezar la inferencia local antes de que termine la descarga completa. Reemplazá el propietario, el repositorio y el archivo por una fuente válida. Necesitás conexión para las partes que falten. Podés terminar transfiriendo todo el archivo. La prueba con caché no midió cuándo llega el primer token al empezar de cero.

`binarius flow hf://owner/repo/model.gguf`

### Constellation

Run one model across GPUs on different computers. Splitting the work lets you use models that may be too large for a single machine. On Linux, set your own `BINARIUS_COORDINATOR_KEY` and describe the GPUs and remote stage in `constellation.json`. We verified GLM-5.3-Flash on two computers with two GPUs on one and one on the other. Network speed affects performance.

Constellation reparte un mismo modelo entre las GPU de distintas computadoras. Así podés ejecutar modelos que quizá no entren en un solo equipo. En Linux, definí tu propia `BINARIUS_COORDINATOR_KEY` e indicá las GPU y la etapa remota en `constellation.json`. Probamos GLM-5.3-Flash con dos GPU en una computadora y una en otra. El rendimiento depende también de la red.

`binarius constellation constellation.json`

### Ressonance

Share inference with other people by combining models and GPU capacity. The experimental version coordinates servers you configure. Local and internet peer-to-peer sharing is planned. On Linux, list trusted servers in `ressonance.json` and choose a local `BINARIUS_COORDINATOR_KEY`. The goal is to combine Remix collaboration with Constellation across machines. Automatic P2P discovery and pooling are not available in this release.

Ressonance busca compartir inferencia entre personas combinando modelos y capacidad de GPU. Hoy el modo experimental coordina servidores configurados. La conexión entre pares por red local o Internet está prevista. En Linux, indicá servidores de confianza en `ressonance.json` y elegí una `BINARIUS_COORDINATOR_KEY` local. La meta es unir la colaboración de Remix con la distribución de Constellation. Esta versión aún no descubre equipos ni reúne recursos automáticamente por P2P.

`binarius ressonance ressonance.json`

### Nitro

Prioritize speed when generating text. A compatible draft model proposes several tokens at once for the main model to check. Check the trade-off between speed and accuracy. Use a compatible Qwen4 model and a DFlash2 draft in place of `draft.gguf`. With `--nitro`, 0 selects automatic mode and 1–7 cap the proposals per round. A higher limit does not guarantee faster answers.

Nitro prioriza la velocidad al generar texto. Un modelo auxiliar propone varios tokens juntos para que el principal los compruebe. Compará la ganancia de velocidad con la precisión que necesitás. Usá un Qwen4 compatible y reemplazá `draft.gguf` por un borrador DFlash2. Con `--nitro`, 0 es automático y de 1 a 7 fijás el máximo de propuestas por ronda. Un límite mayor no garantiza más velocidad.

`binarius nitro qwen4 draft.gguf --nitro 4`

### Self-destruct

Choose which local data to erase. Review your selection before confirming. Deletion is irreversible. This CLI 1.2 preview example only counts aliases. Desktop lets you select chats, history, memories, downloaded models and settings. Web separates private browser data from installed models. In the CLI 1.2 preview, `--dry-run` only shows the registry and count. Confirming `ERASE` without that flag removes aliases, their settings and saved chats. Model files, separate task folders and exported copies remain.

Self Destruct permite elegir qué datos locales borrar y revisar la selección antes de confirmar. El borrado es irreversible. El ejemplo de la CLI 1.2 solo cuenta alias. En Desktop elegís chats, historial, memorias, modelos descargados y ajustes. Web separa datos privados del navegador y modelos instalados. En la vista previa de la CLI 1.2, `--dry-run` solo muestra el registro y la cantidad. Sin esa opción, confirmar con `ERASE` elimina alias, sus ajustes y chats guardados. Conservás archivos de modelos, carpetas de tareas y copias exportadas.

`binarius self-destruct --dry-run`
