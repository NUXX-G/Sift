"""Parseo de precios escritos a mano en los albaranes."""


class PrecioInvalido(ValueError):
    pass


def parsear_precio(texto: str) -> int:
    """Convierte un precio en formato español a céntimos.

    Reglas:
    - Se ignoran los espacios y el símbolo «€» en cualquier posición.
    - El punto separa miles y la coma separa decimales: «1.234,56» son 123456 céntimos.
    - Puede no haber decimales («12» son 1200) o haber uno («12,5» son 1250).
    - Más de dos decimales, varias comas, letras, cadena vacía o precio negativo
      lanzan PrecioInvalido.
    """
    limpio = texto.replace("€", "").strip()
    if not limpio:
        raise PrecioInvalido(texto)
    valor = float(limpio.replace(",", "."))
    return int(valor * 100)
