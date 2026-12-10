import pytest

from fechas import dias_del_mes, dias_entre, es_bisiesto


@pytest.mark.parametrize(
    "anio, esperado",
    [(2024, True), (2023, False), (2000, True), (1900, False), (2100, False), (2400, True)],
)
def test_es_bisiesto(anio, esperado):
    assert es_bisiesto(anio) is esperado


def test_dias_entre_misma_fecha():
    assert dias_entre("2026-03-01", "2026-03-01") == 0


def test_dias_entre_dias_consecutivos():
    assert dias_entre("2026-03-01", "2026-03-02") == 1


def test_dias_entre_cruza_febrero_bisiesto():
    assert dias_entre("2024-02-28", "2024-03-01") == 2


def test_dias_entre_negativo():
    assert dias_entre("2026-03-10", "2026-03-01") == -9


def test_dias_del_mes_febrero_1900():
    assert dias_del_mes(1900, 2) == 28


def test_dias_del_mes_abril():
    assert dias_del_mes(2026, 4) == 30
