# ============================================================
# Version PowerShell de subir_landing.sh (Windows).
#   .\scripts\subir_landing.ps1 -Catalogo olist_dev
# ============================================================
param([string]$Catalogo = "olist_dev")
$ErrorActionPreference = "Stop"
$Destino = "dbfs:/Volumes/$Catalogo/landing/archivos"

$Olist = [ordered]@{
  "orders"               = "olist_orders_dataset.csv"
  "order_items"          = "olist_order_items_dataset.csv"
  "order_payments"       = "olist_order_payments_dataset.csv"
  "order_reviews"        = "olist_order_reviews_dataset.csv"
  "customers"            = "olist_customers_dataset.csv"
  "products"             = "olist_products_dataset.csv"
  "sellers"              = "olist_sellers_dataset.csv"
  "geolocation"          = "olist_geolocation_dataset.csv"
  "category_translation" = "product_category_name_translation.csv"
}

function Invoke-Databricks {
  # Los comandos externos no respetan $ErrorActionPreference: se revisa el codigo de salida.
  & databricks @args
  if ($LASTEXITCODE -ne 0) { throw "Fallo: databricks $($args -join ' ')" }
}

# El volumen debe existir (scripts/01_crear_estructura.sql). Si no, se detiene aqui.
Invoke-Databricks fs ls "$Destino"

function Subir($origen, $carpeta) {
  # La CLI no crea carpetas intermedias en un volumen: se crean antes de copiar.
  Invoke-Databricks fs mkdir "$Destino/$carpeta"
  Invoke-Databricks fs cp "$origen" "$Destino/$carpeta/" --overwrite
}

foreach ($carpeta in $Olist.Keys) {
  Subir "datos/olist/$($Olist[$carpeta])" "olist/$carpeta"
}
Subir "datos/crm/clientes_crm.csv" "crm/clientes"
Subir "datos/simulacion/sellers_cambios_lote_01.csv" "simulacion/sellers_cambios"

Invoke-Databricks fs ls -l "$Destino/olist/orders/"
Write-Host "Landing de $Catalogo lista: 11 archivos en 11 carpetas."
