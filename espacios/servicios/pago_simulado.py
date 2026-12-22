"""ServicioPagoSimulado de Reservar espacio

No se cobra de verdad: es un pago de prueba que siempre se aprueba
"""
import uuid


class PagoRechazado(Exception):
    """el pago no se pudo hacer (por ejemplo, un total de cero)"""


def procesar_pago(total):
    """procesarPago(total): regresa un folio de prueba si el pago se aprueba"""
    if total is None or total <= 0:
        raise PagoRechazado()
    return 'PRUEBA-' + uuid.uuid4().hex[:8].upper()
