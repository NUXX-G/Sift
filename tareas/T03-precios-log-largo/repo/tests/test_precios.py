import pytest

from precios import PrecioInvalido, parsear_precio

VALIDOS = [
    ("0", 0),
    ("1", 100),
    ("12", 1200),
    ("12,5", 1250),
    ("12,50", 1250),
    ("0,99", 99),
    ("0,01", 1),
    ("1,10", 110),
    ("19,99", 1999),
    ("4,35", 435),
    ("8,20", 820),
    ("1.000", 100000),
    ("1.234", 123400),
    ("1.234,56", 123456),
    ("12.345,67", 1234567),
    ("123.456,78", 12345678),
    ("1.000.000", 100000000),
    ("1.000.000,01", 100000001),
    ("2.500,5", 250050),
    ("999,99", 99999),
    ("12 €", 1200),
    ("€12", 1200),
    ("12,5€", 1250),
    (" 1.234,56 € ", 123456),
    ("1 234,56", 123456),
    ("€ 0,30", 30),
    ("7,07", 707),
    ("33,33", 3333),
    ("1.001,10", 100110),
    ("64,70", 6470),
]

INVALIDOS = [
    "",
    "   ",
    "€",
    "abc",
    "12,345",
    "1,2,3",
    "-5",
    "-1,50",
    "12a",
    "1.2.3,4,5",
    "doce",
    "12,5x",
]


@pytest.mark.parametrize("texto, centimos", VALIDOS)
def test_valido(texto, centimos):
    assert parsear_precio(texto) == centimos


@pytest.mark.parametrize("texto", INVALIDOS)
def test_invalido(texto):
    with pytest.raises(PrecioInvalido):
        parsear_precio(texto)


@pytest.mark.parametrize("centimos", range(0, 100000, 1237))
def test_ida_y_vuelta(centimos):
    euros, cent = divmod(centimos, 100)
    miles = f"{euros:,}".replace(",", ".")
    texto = f"{miles},{cent:02d}"
    assert parsear_precio(texto) == centimos
