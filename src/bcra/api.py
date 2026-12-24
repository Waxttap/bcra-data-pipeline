"""Cliente de las APIs públicas del BCRA (no requieren clave)."""

import functools
import logging
import time
from collections.abc import Callable
from datetime import date
from typing import Any

import requests

BASE = "https://api.bcra.gob.ar"
log = logging.getLogger(__name__)


def reintentar(intentos: int = 3, espera: float = 2.0) -> Callable:
    """Decorator: reintenta la función si la API falla, esperando cada vez más."""

    def decorador(funcion: Callable) -> Callable:
        @functools.wraps(funcion)
        def envoltura(*args: Any, **kwargs: Any) -> Any:
            for intento in range(1, intentos + 1):
                try:
                    return funcion(*args, **kwargs)
                except requests.RequestException as error:
                    if intento == intentos:
                        raise
                    log.warning("%s falló (intento %s): %s", funcion.__name__, intento, error)
                    time.sleep(espera * intento)

        return envoltura

    return decorador


@reintentar()
def _get(ruta: str, **parametros: Any) -> dict:
    """Hace un GET a la API y devuelve el JSON; lanza error si el status no es 2xx."""
    respuesta = requests.get(f"{BASE}{ruta}", params=parametros, timeout=30)
    respuesta.raise_for_status()
    return respuesta.json()


def cotizaciones(dia: date) -> dict:
    """Cotizaciones de todas las monedas para un día (API Estadísticas Cambiarias)."""
    return _get("/estadisticascambiarias/v1.0/Cotizaciones", fecha=dia.isoformat())["results"]


def serie_variable(id_variable: int, desde: date, hasta: date) -> list[dict]:
    """Valores de una variable monetaria entre dos fechas, ambas incluidas (API Monetarias)."""
    return _get(
        f"/estadisticas/v4.0/Monetarias/{id_variable}",
        desde=desde.isoformat(),
        hasta=hasta.isoformat(),
    )["results"]


def catalogo_variables() -> list[dict]:
    """Catálogo completo de variables monetarias (viene paginado)."""
    filas: list[dict] = []
    while True:
        pagina = _get("/estadisticas/v4.0/Monetarias", limit=3000, offset=len(filas))
        filas += pagina["results"]
        if not pagina["results"] or len(filas) >= pagina["metadata"]["resultset"]["count"]:
            return filas
