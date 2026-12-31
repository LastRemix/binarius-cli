# Transferencias de archivos / File transfers

## Español

Desde Python 3.10 o posterior, uso `pull(origen, directorio)` para guardar un archivo y obtener su ruta. La carpeta se crea si falta. Si el nombre ya existe, la descarga falla y conserva el archivo anterior.

```python
from pathlib import Path
from binarius_cli.registry import pull, push

folder = Path("models")
# pull("hf://team/demo@v1/files/example.binarius", folder)
# pull("ollama://team/demo:small", folder)
# push(folder / "example.binarius", "hf://team/demo@main/files/example.binarius")
# push(folder / "team-demo-small.gguf", "ollama://team/demo:next")
```

Los nombres son ilustrativos. Cada operación está comentada para evitar transferencias al copiar el ejemplo.

* **Hugging Face** admite `hf://owner/repo[@rev]/ruta` con extensión `.gguf` o `.binarius`. Instalo el paquete opcional con `python -m pip install huggingface_hub`. Sin revisión uso la predeterminada del repositorio. La descarga pasa por la caché del paquete y conserva solo el nombre del archivo en destino. Para subir necesito acceso de escritura y un repositorio existente. Uso una rama escribible y la misma extensión que el archivo local.
* **Ollama** admite `ollama://[namespace/]model[:tag]`. Si omito esos datos uso `library` y `latest`. Descargo del registro público una sola capa de archivo GGUF, sin plantilla ni parámetros del registro. Verifico su tamaño y SHA-256 contra el manifiesto. Rechazo capas múltiples de pesos, adaptadores, proyectores y tipos de capa desconocidos. El archivo se llama `namespace-model-tag.gguf`.
* **Comprobación local**. Verifico la extensión y la firma inicial. Esta comprobación no garantiza que el contenido completo se pueda ejecutar. Para finalizar una descarga en Linux necesito que el destino admita enlaces duros.

**Solo `push(archivo, destino)` inicia una subida.** Puede actualizar el archivo o la etiqueta remota. En Ollama necesito el servicio ya iniciado en `127.0.0.1:11434` y permiso para publicar en el destino. Consulto el nombre local antes de enviar el GGUF y otra vez antes de crearlo. Solo continúo si el servicio indica que falta ese nombre exacto. Evito operaciones simultáneas sobre el mismo nombre porque la consulta y la creación son pasos separados. Si falla la publicación, pueden quedar datos o una etiqueta en el servicio local. No los borro automáticamente.

## English

With Python 3.10 or newer, I use `pull(source, directory)` to save one file and get its path. The directory is created if needed. Existing files are preserved and cause the download to fail. The example above uses illustrative names. All transfers are commented out to prevent accidental requests.

* **Hugging Face** accepts `hf://owner/repo[@rev]/path` ending in `.gguf` or `.binarius`. I install the optional package with `python -m pip install huggingface_hub`. Omitting the revision selects the repository default. Downloads use the package cache and keep only the filename in the output directory. Uploads require an existing repository, write access, a writable branch and matching local and remote extensions.
* **Ollama** accepts `ollama://[namespace/]model[:tag]`. The defaults are `library` and `latest`. I download a single GGUF layer from the public registry without its template or parameters. I check its size and SHA-256 against the manifest and reject multiple weight layers, adapters, projectors and unknown layer types. The output name is `namespace-model-tag.gguf`.
* **Local validation** checks the extension and file signature. It does not guarantee that the complete file will run. Completing a download on Linux requires a destination with hard link support.

**Only `push(path, target)` starts an upload.** It can update a remote file or tag. For Ollama I need a running service at `127.0.0.1:11434` and permission to publish to the target. I check the local name before uploading the GGUF and again before creating the tag. I proceed only if the service reports that exact name as missing. I avoid concurrent changes to that name because checking and creating are separate steps. Failed publication can leave data or a tag in the local service. I do not delete these automatically.
