"""19.0.5.0.0: los enlaces para restablecer la contraseña guardan solo su huella (SHA-256).

Se borra la columna antigua con el token en claro y los enlaces pendientes (duran 30 minutos:
quien lo necesite pide uno nuevo).
"""


def migrate(cr, version):
    cr.execute("DELETE FROM kora_password_reset_token")
    cr.execute("ALTER TABLE kora_password_reset_token DROP COLUMN IF EXISTS token")
