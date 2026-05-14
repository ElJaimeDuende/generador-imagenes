import sys
sys.stdout.reconfigure(encoding='utf-8')

import openai
import base64
import json
import os
import requests
import subprocess
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")

API_KEY = os.environ.get("OPENAI_API_KEY")
if not API_KEY:
    print("ERROR: OPENAI_API_KEY no encontrada. Agrega tu key al archivo .env")
    sys.exit(1)

client = openai.OpenAI(api_key=API_KEY)

# ── LEER CONFIGURACIÓN ────────────────────────────────────────────
SCRIPT_DIR = Path(__file__).parent

with open(SCRIPT_DIR / "lista_imagenes.json", encoding="utf-8") as f:
    imagenes = json.load(f)

with open(SCRIPT_DIR / "estilo.json", encoding="utf-8") as f:
    estilo = json.load(f)

OUTPUT_DIR = SCRIPT_DIR / estilo.get("output_dir", "output_images")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

SIZE     = estilo.get("size", "1024x1024")
QUALITY  = estilo.get("quality", "standard")
SUFIJO   = estilo.get("sufijo", "")

VALID_SIZES = {"1024x1024", "1536x1024", "1024x1536", "auto"}
if SIZE not in VALID_SIZES:
    print(f"⚠ Tamaño '{SIZE}' no válido para gpt-image-1. Usando 1536x1024.")
    SIZE = "1536x1024"

# ── RETRY: prompts alternativos si safety filter rechaza ──────────
FALLBACK_SUFIJO = ", minimalist Japanese art style, no people, serene nature scene"

def build_prompts(descripcion, nombre):
    base = f"{descripcion}, {SUFIJO}" if SUFIJO else descripcion
    return [
        base,
        f"{descripcion}{FALLBACK_SUFIJO}, {SUFIJO}",
        f"Serene peaceful scene representing the concept of {nombre}, minimalist, no people, {SUFIJO}",
    ]

# ── GENERAR ───────────────────────────────────────────────────────
skipped   = 0
generated = 0
failed    = []

print(f"Estilo:  {SUFIJO or '(ninguno)'}")
print(f"Tamaño:  {SIZE}  |  Calidad: {QUALITY}")
print(f"Salida:  {OUTPUT_DIR}")
print(f"Total:   {len(imagenes)} imágenes\n")

for i, img in enumerate(imagenes):
    nombre      = img["nombre"]
    # Prefer descripcion2 (whimsical) when available; fall back to literal descripcion.
    descripcion = img.get("descripcion2") or img["descripcion"]
    png_path    = OUTPUT_DIR / f"{nombre}.png"
    webp_path   = OUTPUT_DIR / f"{nombre}.webp"

    # Resume: saltar si ya existe
    if png_path.exists() or webp_path.exists():
        print(f"[{i+1}/{len(imagenes)}] Ya existe, saltando: {nombre}")
        skipped += 1
        continue

    print(f"[{i+1}/{len(imagenes)}] Generando: {nombre}...")

    prompts = build_prompts(descripcion, nombre)
    success = False

    for attempt, prompt in enumerate(prompts, 1):
        try:
            response = client.images.generate(
                model="gpt-image-1",
                prompt=prompt,
                size=SIZE,
                quality=QUALITY,
                n=1,
            )
            # gpt-image-1 returns base64-encoded image data, not URL.
            datum = response.data[0]
            if getattr(datum, "b64_json", None):
                image_data = base64.b64decode(datum.b64_json)
            elif getattr(datum, "url", None):
                image_data = requests.get(datum.url).content
            else:
                raise RuntimeError("Response had neither b64_json nor url field")

            with open(png_path, "wb") as f:
                f.write(image_data)

            suffix = f" (intento {attempt})" if attempt > 1 else ""
            print(f"  Guardada: {png_path.name}{suffix}")

            # Comprimir a WebP con ImageMagick
            result = subprocess.run(
                ["magick", str(png_path), "-quality", "80", str(webp_path)],
                capture_output=True,
            )
            if result.returncode == 0:
                png_path.unlink()
                print(f"  -> WebP: {webp_path.name}")
            else:
                print(f"  ! ImageMagick fallo, conservando PNG: {result.stderr.decode()}")

            generated += 1
            success = True
            break

        except openai.BadRequestError as e:
            if "content_policy_violation" in str(e):
                if attempt < len(prompts):
                    print(f"  ! Safety filter (intento {attempt}), reintentando con prompt simplificado...")
                else:
                    print(f"  X FALLO despues de {len(prompts)} intentos: {nombre}")
                    failed.append(nombre)
            else:
                print(f"  X Error en {nombre}: {e}")
                failed.append(nombre)
                break
        except Exception as e:
            print(f"  X Error inesperado en {nombre}: {e}")
            failed.append(nombre)
            break

# ── RESUMEN ───────────────────────────────────────────────────────
print(f"\n{'='*50}")
print(f"Generadas : {generated}")
print(f"Saltadas  : {skipped}  (ya existian)")
print(f"Fallidas  : {len(failed)}" + (f"  -> {', '.join(failed)}" if failed else "  OK"))
print(f"Total     : {len(imagenes)}")
print(f"Imagenes en {OUTPUT_DIR}")
