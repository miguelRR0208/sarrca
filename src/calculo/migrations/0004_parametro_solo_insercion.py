from django.db import migrations

# Un límite de la norma no se corrige: se cierra su vigencia con una fila nueva.
DISPARADORES = """
CREATE TRIGGER parametro_solo_insercion BEFORE UPDATE OR DELETE ON parametro
    FOR EACH ROW EXECUTE FUNCTION rechazar_cambios();
CREATE TRIGGER parametro_sin_truncate BEFORE TRUNCATE ON parametro
    FOR EACH STATEMENT EXECUTE FUNCTION rechazar_cambios();
"""


class Migration(migrations.Migration):
    dependencies = [
        ("calculo", "0003_parametros"),
        ("lecturas", "0002_solo_insercion"),
    ]

    operations = [
        migrations.RunSQL(
            DISPARADORES,
            """
            DROP TRIGGER parametro_sin_truncate ON parametro;
            DROP TRIGGER parametro_solo_insercion ON parametro;
            """,
        ),
    ]
