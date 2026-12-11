"""El ejecutor de SQL no puede cortar una sentencia donde no debe."""
import pytest

from sql_utils import dividir_sentencias, ejecutar_archivo, es_error_ya_existe, sustituir


def test_divide_por_punto_y_coma():
    sentencias = dividir_sentencias('SELECT 1;\nSELECT 2;')
    assert [s.sql for s in sentencias] == ['SELECT 1', 'SELECT 2']


def test_respeta_punto_y_coma_en_cadenas_y_comentarios():
    texto = "SELECT 'a;b' AS x; -- comentario; con punto y coma\nSELECT \"c;d\";"
    assert len(dividir_sentencias(texto)) == 2


def test_respeta_bloque_dolar_de_metric_view():
    texto = "CREATE VIEW v WITH METRICS LANGUAGE YAML AS $$\nversion: 1.1\nx: a;b\n$$;\nSELECT 1;"
    sentencias = dividir_sentencias(texto)
    assert len(sentencias) == 2
    assert sentencias[0].sql.endswith('$$')


def test_comilla_duplicada_y_barra_invertida():
    texto = "SELECT 'it''s; ok', 'a\\'b;c';SELECT 2;"
    assert len(dividir_sentencias(texto)) == 2


def test_ignora_bloques_solo_de_comentarios():
    assert dividir_sentencias('-- nada\n/* tampoco */\n;') == []


def test_marca_tolerar_existente_solo_afecta_a_la_siguiente():
    texto = '-- @tolerar_existente\nCREATE GOVERNED TAG x VALUES (\'a\');\nALTER GOVERNED TAG x SET VALUES (\'a\');'
    primera, segunda = dividir_sentencias(texto)
    assert primera.tolerar_existente and not segunda.tolerar_existente


def test_sustituir_falla_si_queda_una_variable():
    assert sustituir('USE CATALOG ${catalogo};', {'catalogo': 'olist_dev'}) == 'USE CATALOG olist_dev;'
    with pytest.raises(ValueError):
        sustituir('${landing}', {'catalogo': 'x'})


class SparkFalso:
    def __init__(self, falla_con=None):
        self.ejecutado, self.falla_con = [], falla_con

    def sql(self, sentencia):
        if self.falla_con and self.falla_con in sentencia:
            raise RuntimeError('[TAG_ALREADY_EXISTS] The tag already exists')
        self.ejecutado.append(sentencia)


def test_ejecutar_archivo_tolera_solo_lo_marcado(tmp_path):
    archivo = tmp_path / 'x.sql'
    archivo.write_text('-- @tolerar_existente\nCREATE GOVERNED TAG t VALUES (\'a\');\nSELECT 1;', encoding='utf-8')
    spark = SparkFalso(falla_con='CREATE GOVERNED TAG')
    assert ejecutar_archivo(spark, str(archivo), {}, registrar=lambda _: None) == 1

    archivo.write_text('CREATE GOVERNED TAG t VALUES (\'a\');', encoding='utf-8')
    with pytest.raises(RuntimeError):
        ejecutar_archivo(SparkFalso(falla_con='CREATE'), str(archivo), {}, registrar=lambda _: None)


def test_reconoce_errores_de_ya_existe():
    assert es_error_ya_existe(RuntimeError('[POLICY_ALREADY_EXISTS] ...'))
    assert not es_error_ya_existe(RuntimeError('PERMISSION_DENIED'))


# --- Reintentos ante limites de frecuencia del servicio --------------------

class SparkConLimite:
    """Responde RESOURCE_EXHAUSTED las primeras `fallos` veces y luego ejecuta."""
    def __init__(self, fallos, mensaje='RESOURCE_EXHAUSTED: Too many requests. Please wait a moment'):
        self.fallos, self.mensaje, self.ejecutado = fallos, mensaje, []

    def sql(self, sentencia):
        if self.fallos:
            self.fallos -= 1
            raise RuntimeError(self.mensaje)
        self.ejecutado.append(sentencia)


def test_reintenta_ante_limite_de_frecuencia():
    from sql_utils import ejecutar_con_reintentos
    spark, pausas = SparkConLimite(fallos=2), []
    ejecutar_con_reintentos(spark, 'ALTER GOVERNED TAG pii SET VALUES (1)', dormir=pausas.append, registrar=lambda _: None)
    assert spark.ejecutado == ['ALTER GOVERNED TAG pii SET VALUES (1)']
    assert pausas == [5.0, 10.0]


def test_se_rinde_tras_agotar_los_intentos():
    import pytest
    from sql_utils import ejecutar_con_reintentos
    spark, pausas = SparkConLimite(fallos=10), []
    with pytest.raises(RuntimeError, match='RESOURCE_EXHAUSTED'):
        ejecutar_con_reintentos(spark, 'SELECT 1', dormir=pausas.append, registrar=lambda _: None)
    assert len(pausas) == 4


def test_no_reintenta_errores_permanentes():
    import pytest
    from sql_utils import ejecutar_con_reintentos
    spark, pausas = SparkConLimite(fallos=1, mensaje='[UNRESOLVED_COLUMN] d.date_entrega_sk'), []
    with pytest.raises(RuntimeError, match='UNRESOLVED_COLUMN'):
        ejecutar_con_reintentos(spark, 'SELECT 1', dormir=pausas.append, registrar=lambda _: None)
    assert pausas == []
