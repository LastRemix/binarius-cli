# Binarius CLI 1.2 · Infinity

[Español](#español) · [English](#english) · [CLI](commands.md)

## Español

Infinity persigue un objetivo siguiendo un plan. Guarda el progreso para que puedas retomar la tarea donde la dejaste. En la vista previa 1.2 prepara un plan para una tarea de texto y espera tu aprobación. El texto generado nunca se ejecuta.

**Terminal 1.** Con el alias `demo` ya registrado y un motor compatible, iniciá el servidor aparte. Dejalo abierto. El nombre que anuncia es `local`.

```sh
binarius serve demo --model-id local --port 8080
```

**Terminal 2.** En una carpeta privada existente, elegí un `--workdir` que todavía no exista. Pedí el plan y leelo en estado `waiting`. Podés volver a verlo con `--show` sin consultar al servidor.

```sh
binarius infinity local "¿Cuánto es 19 por 17? Respondé solo con el número." --workdir ./producto-19-17 --url http://127.0.0.1:8080 --expect 323 --no-thinking
binarius infinity --show --workdir ./producto-19-17
```

Si aprobás el plan, usá `--start`. Al reabrir la tarea, indicá solo una acción y el mismo `--workdir`.

```sh
binarius infinity --start --workdir ./producto-19-17
```

Si se interrumpe la conexión, restablecé el servidor y usá `--resume`. Reintenta la etapa pendiente (`planning`, `working` o `reviewing`). En `waiting`, `blocked` o `complete` solo muestra lo guardado.

```sh
binarius infinity --resume --workdir ./producto-19-17
```

### Cómo leer el resultado

- `--expect` es opcional. Si la respuesta difiere de `323` al quitar espacios en los extremos, la tarea queda en `blocked` sin pedir revisión.
- Si coincide o no usaste `--expect`, el mismo modelo local revisa la respuesta. Solo acepta `PASS` exacto tras recortar espacios para marcar `complete`. Es una revisión local sin verificación externa. Si queda en `blocked` (código 1), leé `review` y usá `--start` para reintentar con el mismo plan.
- Infinity admite solo `http://127.0.0.1:PUERTO` (1–65535, 8080 por defecto). Los topes son 1024 tokens para el plan, 2048 para la respuesta y 512 para la revisión. El razonamiento está activo por defecto. El ejemplo lo desactiva para las tres etapas.
- **Privacidad.** El archivo `task.sqlite3` de la carpeta elegida con `--workdir` guarda sin cifrar el objetivo, la configuración, la respuesta esperada, el plan, el resultado y la revisión. Protegé la carpeta y la salida de la terminal. `binarius self-destruct` no borra estos archivos.

## English

Keep working toward a goal across sessions. Infinity follows a plan and saves progress so you can pick up where you left off. The 1.2 preview drafts a plan for a text task and waits for your approval. It never executes generated text.

**Terminal 1.** With the `demo` alias already registered and a compatible engine installed, start the server separately. Leave it running. It advertises the name `local`.

```sh
binarius serve demo --model-id local --port 8080
```

**Terminal 2.** In an existing private directory, choose a `--workdir` that does not yet exist. Request the plan and read it in the `waiting` state. Use `--show` to read it again without contacting the server.

```sh
binarius infinity local "What is 19 times 17? Reply with the number only." --workdir ./product-19-17 --url http://127.0.0.1:8080 --expect 323 --no-thinking
binarius infinity --show --workdir ./product-19-17
```

If you approve the plan, use `--start`. When reopening a task, supply only one action and the same `--workdir`.

```sh
binarius infinity --start --workdir ./product-19-17
```

If the connection drops, restore the server and use `--resume`. It retries the pending stage (`planning`, `working` or `reviewing`). In `waiting`, `blocked` or `complete`, it only displays saved progress.

```sh
binarius infinity --resume --workdir ./product-19-17
```

### Reading the result

- `--expect` is optional. If the answer differs from `323` after trimming surrounding whitespace, the task becomes `blocked` without requesting a review.
- If the answer matches or you omitted `--expect`, the same local model reviews the answer. Only an exact `PASS` after trimming whitespace marks the task `complete`. This local review provides no external verification. If the task is `blocked` (exit code 1), read `review` and use `--start` to retry with the same plan.
- Infinity accepts only `http://127.0.0.1:PORT` (1–65535, default 8080). Token limits are 1024 for the plan, 2048 for the answer and 512 for the review. Thinking is on by default. The example disables it for all three stages.
- **Privacy.** The `task.sqlite3` file in the directory selected with `--workdir` stores the goal, settings, expected answer, plan, result and review unencrypted. Keep the directory and terminal output private. `binarius self-destruct` leaves these files in place.
