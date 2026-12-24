"""Transformaciones en pandas: del JSON de la API a tablas limpias."""

import pandas as pd

COLUMNAS_COTIZACIONES = ["fecha", "codigo_moneda", "descripcion", "tipo_pase", "tipo_cotizacion"]
COLUMNAS_VARIABLES = ["fecha", "id_variable", "valor"]
COLUMNAS_CATALOGO = [
    "id_variable", "descripcion", "categoria", "tipo_serie", "periodicidad", "unidad", "moneda",
]


def _limpiar_texto(serie: pd.Series) -> pd.Series:
    """Saca espacios duros (nbsp), espacios repetidos y espacios en las puntas."""
    return serie.fillna("").astype(str).str.replace(r"\s+", " ", regex=True).str.strip()


def cotizaciones_a_df(resultado: dict) -> pd.DataFrame:
    """Aplana las cotizaciones de un día: una fila por moneda.

    Los fines de semana y feriados la API devuelve el detalle vacío: sale un DataFrame sin filas.
    """
    df = pd.DataFrame(resultado.get("detalle") or [])
    if df.empty:
        return pd.DataFrame(columns=COLUMNAS_COTIZACIONES)
    df = df.rename(columns={"codigoMoneda": "codigo_moneda", "tipoPase": "tipo_pase",
                            "tipoCotizacion": "tipo_cotizacion"})
    df["fecha"] = pd.to_datetime(resultado["fecha"]).date()
    df["codigo_moneda"] = _limpiar_texto(df["codigo_moneda"]).str.upper()
    df["descripcion"] = _limpiar_texto(df["descripcion"])
    df = df.drop_duplicates(subset=["fecha", "codigo_moneda"])
    return df[COLUMNAS_COTIZACIONES].reset_index(drop=True)


def variables_a_df(resultados: list[dict]) -> pd.DataFrame:
    """Aplana las series de variables: una fila por variable y fecha."""
    filas = [
        {"fecha": punto["fecha"], "id_variable": serie["idVariable"], "valor": punto["valor"]}
        for serie in resultados
        for punto in serie.get("detalle") or []
    ]
    if not filas:
        return pd.DataFrame(columns=COLUMNAS_VARIABLES)
    df = pd.DataFrame(filas)
    df["fecha"] = pd.to_datetime(df["fecha"]).dt.date
    df["id_variable"] = df["id_variable"].astype(int)
    df = df.drop_duplicates(subset=["fecha", "id_variable"])
    return df[COLUMNAS_VARIABLES].sort_values(["id_variable", "fecha"]).reset_index(drop=True)


def catalogo_a_df(catalogo: list[dict], ids: list[int]) -> pd.DataFrame:
    """Deja del catálogo solo las variables pedidas, con los textos limpios."""
    df = pd.DataFrame(catalogo)
    df = df[df["idVariable"].isin(ids)].rename(
        columns={"idVariable": "id_variable", "tipoSerie": "tipo_serie",
                 "unidadExpresion": "unidad"}
    )
    for columna in COLUMNAS_CATALOGO[1:]:
        df[columna] = _limpiar_texto(df[columna])
    df = df.drop_duplicates(subset=["id_variable"])
    return df[COLUMNAS_CATALOGO].sort_values("id_variable").reset_index(drop=True)
