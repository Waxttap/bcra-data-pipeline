-- Data marts: vistas de consumo sobre el esquema estrella.

-- El dólar día por día: oficial, mayorista y minorista, con su variación diaria.
CREATE OR REPLACE VIEW mart_dolar_diario AS
SELECT c.fecha,
       c.tipo_cotizacion AS dolar_oficial,
       MAX(CASE WHEN d.id_variable = 5 THEN v.valor END) AS dolar_mayorista,
       MAX(CASE WHEN d.id_variable = 4 THEN v.valor END) AS dolar_minorista,
       ROUND((c.tipo_cotizacion / NULLIF(LAG(c.tipo_cotizacion) OVER (ORDER BY c.fecha), 0) - 1)
             * 100, 2) AS variacion_diaria_pct
FROM fact_cotizacion c
LEFT JOIN fact_variable v ON v.fecha = c.fecha
LEFT JOIN dim_variable d ON d.variable_sk = v.variable_sk
WHERE c.codigo_moneda = 'USD'
GROUP BY c.fecha, c.tipo_cotizacion;

-- Última cotización conocida de cada moneda.
CREATE OR REPLACE VIEW mart_ultima_cotizacion AS
SELECT m.codigo_moneda, m.descripcion, f.fecha, f.tipo_cotizacion
FROM dim_moneda m
JOIN fact_cotizacion f ON f.codigo_moneda = m.codigo_moneda
WHERE f.fecha = (SELECT MAX(fecha) FROM fact_cotizacion);
