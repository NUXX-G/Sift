"""Utilidades de fechas para el calendario de guardias."""

from datetime import date


def es_bisiesto(anio: int) -> bool:
    """Devuelve True si el año es bisiesto en el calendario gregoriano."""
    return anio % 4 == 0


def dias_entre(inicio: str, fin: str) -> int:
    """Días que hay desde la fecha de inicio hasta la de fin (formato AAAA-MM-DD).

    El resultado es negativo si fin es anterior a inicio, y 0 si son la misma fecha.
    """
    a = date.fromisoformat(inicio)
    b = date.fromisoformat(fin)
    return (b - a).days + 1


def dias_del_mes(anio: int, mes: int) -> int:
    """Número de días del mes indicado."""
    if mes == 2:
        return 29 if es_bisiesto(anio) else 28
    if mes in (4, 6, 9, 11):
        return 30
    return 31
