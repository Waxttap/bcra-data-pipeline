"""Carga y modelado en Redshift. Las credenciales salen de variables de entorno (.env)."""

import os
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd
import psycopg2
from psycopg2 import sql
from psycopg2.extras import execute_values

CARPETA_SQL = Path(__file__).resolve().parents[2] / "sql"


def conectar() -> Any:
    """Abre una conexión a Redshift parada en nuestro schema."""
    conexion = psycopg2.connect(
        host=os.environ["REDSHIFT_HOST"],
        port=os.environ.get("REDSHIFT_PORT", "5439"),
        dbname=os.environ["REDSHIFT_DB"],
        user=os.environ["REDSHIFT_USER"],
        password=os.environ["REDSHIFT_PASSWORD"],
        connect_timeout=30,
    )
    with conexion.cursor() as cursor:
        cursor.execute(
            sql.SQL("SET search_path TO {}").format(sql.Identifier(os.environ["REDSHIFT_SCHEMA"]))
        )
    return conexion


def ejecutar_sql(archivo: str, parametros: dict | None = None) -> None:
    """Corre un archivo de la carpeta sql/ entero, en una sola transacción."""
    consulta = (CARPETA_SQL / archivo).read_text()
    conexion = conectar()
    try:
        with conexion, conexion.cursor() as cursor:
            cursor.execute(consulta, parametros)
    finally:
        conexion.close()


def reemplazar(tabla: str, df: pd.DataFrame, desde: date | None = None,
               hasta: date | None = None) -> int:
    """Carga idempotente: borra lo que había y lo inserta de nuevo, en una transacción.

    Con fechas borra solo esa ventana (carga incremental); sin fechas, la tabla entera.
    Si se corre dos veces para el mismo día, el resultado es el mismo y no hay duplicados.
    """
    nombre = sql.Identifier(tabla)
    columnas = sql.SQL(", ").join(map(sql.Identifier, df.columns))
    filas = list(df.astype(object).itertuples(index=False, name=None))
    conexion = conectar()
    try:
        with conexion, conexion.cursor() as cursor:
            if desde is None:
                cursor.execute(sql.SQL("DELETE FROM {}").format(nombre))
            else:
                cursor.execute(
                    sql.SQL("DELETE FROM {} WHERE fecha BETWEEN %s AND %s").format(nombre),
                    (desde, hasta),
                )
            if filas:
                execute_values(
                    cursor, sql.SQL("INSERT INTO {} ({}) VALUES %s").format(nombre, columnas), filas
                )
    finally:
        conexion.close()
    return len(filas)
