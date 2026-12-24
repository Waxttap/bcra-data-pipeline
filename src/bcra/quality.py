"""Controles de calidad que frenan el pipeline antes de cargar al warehouse."""

import pandas as pd


class CalidadError(ValueError):
    """Los datos no pasaron un control de calidad."""


def validar(df: pd.DataFrame, nombre: str, claves: list[str],
            no_negativas: tuple[str, ...] = ()) -> None:
    """Controla nulos, duplicados por clave y valores negativos; lanza CalidadError si falla.

    Un DataFrame vacío es válido: los días no hábiles el BCRA no publica datos.
    """
    problemas = []
    for columna in [*claves, *no_negativas]:
        nulos = int(df[columna].isna().sum())
        if nulos:
            problemas.append(f"{nulos} nulos en {columna}")
    duplicados = int(df.duplicated(subset=claves).sum())
    if duplicados:
        problemas.append(f"{duplicados} filas duplicadas por {claves}")
    for columna in no_negativas:
        negativos = int((df[columna] < 0).sum())
        if negativos:
            problemas.append(f"{negativos} valores negativos en {columna}")
    if problemas:
        raise CalidadError(f"{nombre}: " + "; ".join(problemas))
