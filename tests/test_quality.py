"""Tests unitarios de los controles de calidad."""

import pandas as pd
import pytest

from bcra.quality import CalidadError, validar

CLAVES = ["fecha", "codigo_moneda"]


def test_datos_buenos_y_tabla_vacia_pasan():
    bueno = pd.DataFrame({"fecha": ["2026-12-14"], "codigo_moneda": ["USD"], "valor": [1629.0]})
    validar(bueno, "cotizaciones", CLAVES, ("valor",))
    validar(bueno.iloc[0:0], "cotizaciones", CLAVES, ("valor",))


def test_duplicados_nulos_y_negativos_frenan():
    malo = pd.DataFrame({
        "fecha": ["2026-12-14", "2026-12-14", "2026-12-14"],
        "codigo_moneda": ["USD", "USD", "EUR"],
        "valor": [1629.0, None, -5.0],
    })
    with pytest.raises(CalidadError) as error:
        validar(malo, "cotizaciones", CLAVES, ("valor",))
    mensaje = str(error.value)
    assert "1 nulos en valor" in mensaje
    assert "1 filas duplicadas" in mensaje
    assert "1 valores negativos en valor" in mensaje
