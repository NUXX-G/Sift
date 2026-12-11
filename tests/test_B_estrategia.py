"""Tests del punto de carga de estrategias.

Cubre: RF-10, EC-08.
"""

import pytest


# ---------------------------------------------------------------------------
# Import
# ---------------------------------------------------------------------------

def test_B_import():
    """B-import: existen las funciones y excepción de estrategia."""
    from sift.estrategia import cargar, pasaje_mensajes, EstrategiaDesconocida
    assert callable(cargar)
    assert callable(pasaje_mensajes)
    assert isinstance(EstrategiaDesconocida(""), Exception)


def test_B_import_estrategia_ninguna():
    """B-import: existe la estrategia 'ninguna'."""
    from sift.estrategia_ninguna import pasaje_ninguna
    assert callable(pasaje_ninguna)


# ---------------------------------------------------------------------------
# RF-10: pasaje_mensajes con 'ninguna' devuelve lista idéntica
# ---------------------------------------------------------------------------

def test_B_RF10_pasaje_identico():
    """B-RF-10: pasaje_mensajes con 'ninguna' devuelve la lista idéntica."""
    from sift.estrategia import cargar, pasaje_mensajes

    estrategia = cargar("ninguna")
    mensajes_orig = [
        {"role": "system", "content": "Eres un asistente."},
        {"role": "user", "content": "Hola"},
        {"role": "assistant", "content": "¡Hola!"},
    ]

    resultado = pasaje_mensajes(estrategia, mensajes_orig)

    assert resultado == mensajes_orig  # misma lista (ninguna copia ni modificación)


def test_B_RF10_pasaje_vacia():
    """B-RF-10: pasaje_mensajes con lista vacía devuelve lista vacía."""
    from sift.estrategia import cargar, pasaje_mensajes

    estrategia = cargar("ninguna")
    resultado = pasaje_mensajes(estrategia, [])
    assert resultado == []


def test_B_RF10_pasaje_no_mutante():
    """B-RF-10: el resultado no se ve afectado por mutaciones posteriores."""
    from sift.estrategia import cargar, pasaje_mensajes

    estrategia = cargar("ninguna")
    mensajes = [{"role": "user", "content": "x"}]
    resultado = pasaje_mensajes(estrategia, mensajes)

    # Mutar el resultado no debe afectar al original
    resultado.append({"role": "assistant", "content": "y"})
    assert len(mensajes) == 1


# ---------------------------------------------------------------------------
# EC-08: cargar con nombre desconocido → EstrategiaDesconocida
# ---------------------------------------------------------------------------

def test_B_EC08_cargar_desconocida():
    """B-EC-08: cargar('zlib') lanza EstrategiaDesconocida con código y mensaje."""
    from sift.estrategia import cargar, EstrategiaDesconocida

    with pytest.raises(EstrategiaDesconocida) as exc_info:
        cargar("zlib")

    exc = exc_info.value
    assert exc.codigo == "estrategia_desconocida"
    assert exc.mensaje == "La estrategia zlib no existe"


def test_B_EC08_cargar_vacia():
    """B-EC-08: cargar('') lanza EstrategiaDesconocida con código y mensaje."""
    from sift.estrategia import cargar, EstrategiaDesconocida

    with pytest.raises(EstrategiaDesconocida) as exc_info:
        cargar("")

    exc = exc_info.value
    assert exc.codigo == "estrategia_desconocida"
    assert exc.mensaje == "La estrategia  no existe"


# ---------------------------------------------------------------------------
# RF-10: pasaje_mensajes es una función pura (determinista)
# ---------------------------------------------------------------------------

def test_B_RF10_determinismo():
    """B-RF-10: pasaje_mensajes es determinista, mismas entradas → mismos resultados."""
    from sift.estrategia import cargar, pasaje_mensajes

    estrategia = cargar("ninguna")
    mensajes = [
        {"role": "user", "content": "x"},
        {"role": "assistant", "content": "y"},
    ]

    r1 = pasaje_mensajes(estrategia, list(mensajes))
    r2 = pasaje_mensajes(estrategia, list(mensajes))

    assert r1 == r2


# ---------------------------------------------------------------------------
# RF-10: pasaje_mensajes delega a la estrategia
# ---------------------------------------------------------------------------

def test_B_RF10_delega_estrategia():
    """B-RF-10: pasaje_mensajes llama a la función devuelta por cargar()."""
    from sift.estrategia import cargar, pasaje_mensajes

    estrategia = cargar("ninguna")
    assert callable(estrategia)

    mensajes = [{"role": "user", "content": "prueba"}]
    resultado = pasaje_mensajes(estrategia, mensajes)

    assert resultado == mensajes
