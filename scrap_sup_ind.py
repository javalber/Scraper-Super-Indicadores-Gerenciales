import requests
from bs4 import BeautifulSoup
import smtplib
from email.mime.text import MIMEText
import os
import sys
import re
import unicodedata

# --- Configuración ---
URL = "https://www.superfinanciera.gov.co/publicaciones/10084493/informes-y-cifrascifrasestablecimientos-de-creditoinformacion-periodicamensualindicadores-gerenciales-niif-10084493/"
GMAIL_USER = "javalber2@gmail.com"
# Google muestra la contraseña de aplicación en grupos de 4; el valor real son
# 16 caracteres sin espacios. Los quitamos por si el secret se pegó con espacios.
GMAIL_APP_PASSWORD = (os.environ.get("GMAIL_APP_PASSWORD") or "").replace(" ", "").strip()
DESTINO = "jflor35@bancodebogota.com.co"

ARCHIVO_MESES = "ultimo_mes.txt"

# --- Funciones ---
MESES_NUMERO = {
    "enero": 1,
    "febrero": 2,
    "marzo": 3,
    "abril": 4,
    "mayo": 5,
    "junio": 6,
    "julio": 7,
    "agosto": 8,
    "septiembre": 9,
    "setiembre": 9,
    "octubre": 10,
    "noviembre": 11,
    "diciembre": 12,
}

MESES_NOMBRE = {
    1: "Enero",
    2: "Febrero",
    3: "Marzo",
    4: "Abril",
    5: "Mayo",
    6: "Junio",
    7: "Julio",
    8: "Agosto",
    9: "Septiembre",
    10: "Octubre",
    11: "Noviembre",
    12: "Diciembre",
}


def normalizar_texto(texto):
    texto = unicodedata.normalize("NFD", texto)
    texto = "".join(c for c in texto if unicodedata.category(c) != "Mn")
    return texto.strip().casefold()


def extraer_periodo(texto):
    texto_normalizado = normalizar_texto(texto)

    match = re.search(
        r"\b(enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|setiembre|octubre|noviembre|diciembre)\b\D*(\d{4})",
        texto_normalizado,
    )
    if not match:
        return None

    mes = MESES_NUMERO[match.group(1)]
    anio = int(match.group(2))
    return anio, mes


def construir_titulo_periodo(periodo):
    anio, mes = periodo
    return f"Indicadores Gerenciales – {MESES_NOMBRE[mes]} {anio}"


def obtener_ultimo_mes():
    r = requests.get(URL, timeout=30)
    soup = BeautifulSoup(r.text, "html.parser")

    candidatos = []
    for a in soup.find_all("a"):
        txt = a.get_text(" ", strip=True)
        item_lista = a.find_parent("li")
        texto_contexto = item_lista.get_text(" ", strip=True) if item_lista else txt

        contexto_norm = normalizar_texto(texto_contexto)
        if "indicadores gerenciales" not in contexto_norm:
            continue

        periodo = extraer_periodo(texto_contexto)
        if periodo is not None:
            candidatos.append(periodo)

    if not candidatos:
        return None

    # Escoge el periodo más reciente, sin depender del orden de los links en la página.
    ultimo_periodo = max(candidatos)
    return construir_titulo_periodo(ultimo_periodo)


def leer_ultimo_guardado():
    if not os.path.exists(ARCHIVO_MESES):
        return None
    with open(ARCHIVO_MESES, "r", encoding="utf-8") as f:
        return f.read().strip()


def guardar_mes(mes):
    with open(ARCHIVO_MESES, "w", encoding="utf-8") as f:
        f.write(mes)


def marcar_salida_github(nombre, valor):
    """Escribe una salida para GitHub Actions (si está disponible)."""
    github_output = os.environ.get("GITHUB_OUTPUT")
    if github_output:
        with open(github_output, "a", encoding="utf-8") as f:
            f.write(f"{nombre}={valor}\n")


def enviar_correo(nuevo_mes):
    if not GMAIL_APP_PASSWORD:
        raise RuntimeError(
            "Falta la contraseña de aplicación de Gmail. "
            "Define el secret GMAIL_APP_PASSWORD en el repositorio."
        )

    asunto = f"Nuevo informe disponible: {nuevo_mes}"
    cuerpo = f"Se ha publicado un nuevo mes en Superfinanciera:\n\n{nuevo_mes}\n\n{URL}"

    msg = MIMEText(cuerpo)
    msg["Subject"] = asunto
    msg["From"] = GMAIL_USER
    msg["To"] = DESTINO

    try:
        with smtplib.SMTP("smtp.gmail.com", 587) as server:
            server.starttls()
            server.login(GMAIL_USER, GMAIL_APP_PASSWORD)
            server.sendmail(GMAIL_USER, DESTINO, msg.as_string())
    except smtplib.SMTPAuthenticationError as e:
        raise RuntimeError(
            f"Gmail rechazó el login de {GMAIL_USER} (código {e.smtp_code}). "
            "Genera una NUEVA contraseña de aplicación en "
            "https://myaccount.google.com/apppasswords (con verificación en 2 pasos "
            "activada) y actualiza el secret GMAIL_APP_PASSWORD (16 caracteres, sin espacios)."
        ) from e


# --- Lógica principal ---
ultimo_mes_actual = obtener_ultimo_mes()
ultimo_guardado = leer_ultimo_guardado()

if ultimo_mes_actual is None:
    print("No se pudo extraer ningún mes.")
    sys.exit(0)

if ultimo_guardado != ultimo_mes_actual:
    print(f"Detectado nuevo mes: {ultimo_mes_actual}")
    enviar_correo(ultimo_mes_actual)
    guardar_mes(ultimo_mes_actual)
    # Señal para que GitHub Actions haga el commit automático de ultimo_mes.txt
    marcar_salida_github("nuevo", "true")
else:
    print("No hay nuevo mes.")
    marcar_salida_github("nuevo", "false")

sys.exit(0)
