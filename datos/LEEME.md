# Carpeta de datos

Contenido esperado antes de ejecutar el sistema:

```
datos/
├── resultados.sqlite     resultados del experimento; se versiona (12.9 MB)
├── pdf/                  corpus; solo se versionan las tres páginas destacadas
├── xml/                  metadatos oficiales; no se versiona
└── escaneos/             corpus B; no se versiona
```

## Consolidación previa a la publicación

SQLite en modo de registro anticipado mantiene las últimas escrituras en el
archivo auxiliar `resultados.sqlite-wal`. Si la base se versiona sin
consolidar, el repositorio queda con registros incompletos. La consolidación
se realiza con:

```bash
python scripts/consolidar_base.py
```

El script consolida, compacta y verifica que el número de registros coincida
con el esperado. Únicamente `resultados.sqlite` se versiona; los archivos
auxiliares y las copias de respaldo figuran en `.gitignore`.

## Reposición del corpus

```bash
python scripts/descargar_corpus.py
```

Descarga el PDF y el XML de cada disposición de las fechas del experimento
desde la API abierta del Boletín Oficial del Estado. No modifica la base de
resultados.
