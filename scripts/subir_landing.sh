#!/usr/bin/env bash
# ============================================================
# Sube los archivos de datos/ a la capa Landing (volumen de Unity
# Catalog). Una carpeta por fuente: Auto Loader vigila cada carpeta
# y solo procesa los archivos nuevos.
#
#   ./scripts/subir_landing.sh olist_dev
#
# El lote 02 de vendedores NO se sube aqui: se sube a mano en la
# seccion de SCD tipo 2, despues del primer refresco.
# ============================================================
set -euo pipefail
CATALOGO="${1:-olist_dev}"
DESTINO="dbfs:/Volumes/${CATALOGO}/landing/archivos"

declare -A OLIST=(
  [orders]=olist_orders_dataset.csv
  [order_items]=olist_order_items_dataset.csv
  [order_payments]=olist_order_payments_dataset.csv
  [order_reviews]=olist_order_reviews_dataset.csv
  [customers]=olist_customers_dataset.csv
  [products]=olist_products_dataset.csv
  [sellers]=olist_sellers_dataset.csv
  [geolocation]=olist_geolocation_dataset.csv
  [category_translation]=product_category_name_translation.csv
)

# El volumen debe existir (scripts/01_crear_estructura.sql). Si no, se detiene aqui.
databricks fs ls "${DESTINO}" > /dev/null

subir() {
  # La CLI no crea carpetas intermedias en un volumen: se crean antes de copiar.
  databricks fs mkdir "${DESTINO}/$2"
  databricks fs cp "$1" "${DESTINO}/$2/" --overwrite
}

for carpeta in "${!OLIST[@]}"; do
  subir "datos/olist/${OLIST[$carpeta]}" "olist/${carpeta}"
done
subir datos/crm/clientes_crm.csv crm/clientes
subir datos/simulacion/sellers_cambios_lote_01.csv simulacion/sellers_cambios

databricks fs ls -l "${DESTINO}/olist/orders/"
echo "Landing de ${CATALOGO} lista: 11 archivos en 11 carpetas."
