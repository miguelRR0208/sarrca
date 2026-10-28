from django.db import migrations

# La base rechaza UPDATE, DELETE y TRUNCATE en las tablas de solo inserción, aunque los intente
# el dueño. La única excepción es la supresión de datos personales, que activa
# `sarrca.supresion` solo dentro de su propia transacción. Cada tabla de solo inserción agrega
# sus disparadores en su migración, con esta misma función.
FUNCION = """
CREATE FUNCTION rechazar_cambios() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF current_setting('sarrca.supresion', true) = 'on' THEN
        RETURN CASE WHEN TG_OP = 'DELETE' THEN OLD ELSE NEW END;
    END IF;
    RAISE EXCEPTION 'La tabla % es de solo inserción: % no permitido', TG_TABLE_NAME, TG_OP
        USING ERRCODE = 'insufficient_privilege';
END;
$$;
"""

DISPARADORES = """
CREATE TRIGGER lectura_solo_insercion BEFORE UPDATE OR DELETE ON lectura
    FOR EACH ROW EXECUTE FUNCTION rechazar_cambios();
CREATE TRIGGER lectura_sin_truncate BEFORE TRUNCATE ON lectura
    FOR EACH STATEMENT EXECUTE FUNCTION rechazar_cambios();
"""


class Migration(migrations.Migration):
    dependencies = [
        ("lecturas", "0001_initial"),
    ]

    operations = [
        migrations.RunSQL(FUNCION, "DROP FUNCTION rechazar_cambios();"),
        migrations.RunSQL(
            DISPARADORES,
            """
            DROP TRIGGER lectura_sin_truncate ON lectura;
            DROP TRIGGER lectura_solo_insercion ON lectura;
            """,
        ),
    ]
