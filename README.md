# Generador de Imagenes

Genera imagenes con DALL-E y las comprime con ImageMagick.

## Requisitos
- Python 3
- ImageMagick instalado y en PATH
- API key de OpenAI

## Setup
```bash
cp .env.example .env   # set your OpenAI API key
pip install -r requirements.txt  # si aplica
```

## Uso
```bash
python generate.py        # generador general
python generate_e4.py     # variante E4
```

Estilos y listas configurables en `estilo.json` / `lista_imagenes.json`.

## Licencia
MIT - ver [LICENSE](LICENSE).
