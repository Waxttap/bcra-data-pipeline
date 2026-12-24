-- De raw al esquema estrella. Los hechos se recalculan solo para la ventana de la corrida.
DELETE FROM dim_moneda;
INSERT INTO dim_moneda (codigo_moneda, descripcion)
SELECT codigo_moneda, descripcion
FROM (SELECT codigo_moneda, descripcion,
             ROW_NUMBER() OVER (PARTITION BY codigo_moneda ORDER BY fecha DESC) AS orden
      FROM raw_cotizaciones) ultimas
WHERE orden = 1;

DELETE FROM fact_cotizacion WHERE fecha BETWEEN %(desde)s AND %(hasta)s;
INSERT INTO fact_cotizacion (fecha, codigo_moneda, tipo_pase, tipo_cotizacion)
SELECT fecha, codigo_moneda, tipo_pase, tipo_cotizacion
FROM raw_cotizaciones
WHERE fecha BETWEEN %(desde)s AND %(hasta)s;

-- Cada valor se engancha con la versión de la variable que regía ese día.
DELETE FROM fact_variable WHERE fecha BETWEEN %(desde)s AND %(hasta)s;
INSERT INTO fact_variable (fecha, variable_sk, valor)
SELECT r.fecha, d.variable_sk, r.valor
FROM raw_variables r
JOIN dim_variable d
  ON d.id_variable = r.id_variable
 AND r.fecha >= d.valido_desde
 AND r.fecha < d.valido_hasta
WHERE r.fecha BETWEEN %(desde)s AND %(hasta)s;

DELETE FROM dim_fecha;
INSERT INTO dim_fecha (fecha, anio, mes, dia, dia_semana)
SELECT fecha, EXTRACT(year FROM fecha), EXTRACT(month FROM fecha), EXTRACT(day FROM fecha),
       EXTRACT(dow FROM fecha)
FROM (SELECT fecha FROM fact_cotizacion UNION SELECT fecha FROM fact_variable) fechas;
