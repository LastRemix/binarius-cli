# Binarius CLI · Alias locales / Local aliases

## Español

Registro cada alias en `Store(root)` con el nombre, la ruta absoluta del archivo y las opciones de inferencia. Uso Python 3.10 o posterior con el módulo estándar `sqlite3`. El registro local queda en `root/aliases.sqlite3`. Guardá esa carpeta en un lugar privado. Las rutas y los textos de configuración se almacenan sin cifrar.

### Ejemplo de Modelfile

Guardá el siguiente archivo en UTF-8 junto a un GGUF compatible. Reemplazá el nombre de ejemplo por el del archivo local.

```text
FROM "./mi modelo.gguf"
SYSTEM """Respondé en español."""
PARAMETER temperature 0.3
PARAMETER stop "<fin>"
MESSAGE user Hola
MESSAGE assistant ¡Hola!
```

Desde Python, con el directorio de trabajo en la carpeta del ejemplo, podés crear un alias, copiar sus opciones y eliminar la copia.

```python
from pathlib import Path
from binarius_cli.store import Store

store = Store(Path("registry"))
store.create_file("equipo/demo:v1", Path("Modelfile"))
store.copy("equipo/demo:v1", "demo")
entry = store.get("demo")
assert entry["options"]["temperature"] == 0.3
store.remove(["demo"])
```

También acepto `FROM equipo/demo:v1` para heredar el archivo y las opciones de un alias local. El nuevo alias conserva esa configuración aunque después cambie o elimine el original.

### Contrato

- `create(name, source, options=...)` registra o reemplaza un alias. `source` es un `Path` a un archivo regular `.gguf` o `.binarius`. Compruebo su cabecera, sin validar el contenido completo ni la compatibilidad con un motor.
- `get(name)` vuelve a comprobar la cabecera y devuelve `{"name": str, "path": str, "options": dict}`. `list()` devuelve los registros ordenados por nombre sin abrir los modelos, incluso si se movieron.
- `copy(source, dest)` registra una copia independiente de los metadatos. `remove(names)` recibe una lista no vacía. Si falta un alias, revierto todo el lote. Las escrituras se confirman por transacción. Nunca copio ni borro los pesos.
- Distingo mayúsculas y minúsculas. Admito nombres como `demo`, `demo:v1` y `equipo/demo:v1`. Cada parte empieza con una letra ASCII o un dígito y puede incluir puntos, guiones y guiones bajos. Rechazo puntos al final, `..`, rutas en los nombres y referencias a directorios superiores.
- `create_file(name, modelfile)` exige un único `FROM` al principio, con un alias o una ruta local absoluta o relativa al Modelfile. Las terminaciones `.gguf` y `.binarius` indican un archivo. Ignoro líneas vacías y comentarios de línea completa con `#`. Uso comillas dobles para texto literal y triples para varias líneas.
- Guardo `SYSTEM` y `TEMPLATE` como `system` y `template` sin evaluar el texto. Cada `PARAMETER` se guarda directamente en `options` con clave en minúsculas. Reconozco números y booleanos sin comillas. El último valor reemplaza al anterior, salvo `stop`, que acumula cadenas. `MESSAGE` agrega a `messages` un objeto con `role` (`system`, `user` o `assistant`) y `content`. El registro conserva las opciones. Su aplicación depende del consumidor.

## English

I store each alias in `Store(root)` with its name, absolute file path and inference options. This requires Python 3.10 or later with the standard `sqlite3` module. The local registry lives in `root/aliases.sqlite3`. Keep this directory private. Paths and configuration text are stored unencrypted.

### Modelfile example

Save the [example above](#ejemplo-de-modelfile) as UTF-8 beside a compatible GGUF file. Replace the sample name with your local filename. Run the Python example from that directory to create an alias, copy its settings and remove the copy.

You can also use `FROM equipo/demo:v1` to inherit the file and settings of a local alias. The new alias retains that configuration even if you change or remove the original later.

### Contract

- `create(name, source, options=...)` registers or replaces an alias. Pass a `Path` to a regular `.gguf` or `.binarius` file as `source`. I check the header only. Full file integrity and engine compatibility are outside this check.
- `get(name)` rechecks the header and returns `{"name": str, "path": str, "options": dict}`. `list()` returns records sorted by name without opening the models, even if the files have moved.
- `copy(source, dest)` stores an independent copy of the metadata. `remove(names)` takes a nonempty list. If an alias is missing, I roll back the entire batch. Each write is transactional. I never copy or delete weights.
- Names are case-sensitive. Examples include `demo`, `demo:v1` and `equipo/demo:v1`. Each part starts with an ASCII letter or digit and can include dots, hyphens and underscores. I reject trailing dots, `..`, paths as names and parent-directory traversal.
- `create_file(name, modelfile)` requires one initial `FROM` with an alias or a local path, absolute or relative to the Modelfile. The `.gguf` and `.binarius` extensions indicate a file. I ignore blank lines and full-line comments starting with `#`. Use double quotes for literal text and triple quotes for multiline text.
- I store `SYSTEM` and `TEMPLATE` as `system` and `template` without evaluating their contents. Each `PARAMETER` goes directly into `options` with a lowercase key. Unquoted numbers and booleans are typed. The last value wins except for `stop`, which collects strings. Each `MESSAGE` appends an object with `role` (`system`, `user` or `assistant`) and `content` to `messages`. The registry stores these options. The consumer determines how to apply them.
