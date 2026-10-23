"""Script de prueba de envío de correo para el Spike SPK-012 / Task T-179.

Permite probar el envío de un correo de prueba utilizando credenciales SMTP
leídas desde el entorno (.env) o ingresadas por argumentos de línea de comandos.

Uso:
    py scripts/probar_envio_correo.py destino@ejemplo.com
    py scripts/probar_envio_correo.py destino@ejemplo.com --host smtp.gmail.com --user mi_cuenta@gmail.com --password "xxxx xxxx xxxx xxxx"
"""

import argparse
import os
import smtplib
import sys
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def cargar_env(archivo: Path) -> None:
    """Carga variables desde el archivo .env si existe."""
    if not archivo.exists():
        return
    for linea in archivo.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#") or "=" not in linea:
            continue
        k, v = linea.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip())


def main() -> int:
    cargar_env(BASE_DIR / ".env")

    parser = argparse.ArgumentParser(
        description="Prueba de envío de correo para SARRCA (Spike T-179)"
    )
    parser.add_argument(
        "destinatario",
        nargs="?",
        default=os.environ.get("EMAIL_TEST_RECIPIENT", ""),
        help="Dirección de correo de destino",
    )
    parser.add_argument(
        "--host",
        default=os.environ.get("EMAIL_HOST", "smtp.gmail.com"),
        help="Servidor SMTP (por defecto: $EMAIL_HOST o smtp.gmail.com)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.environ.get("EMAIL_PORT", 587)),
        help="Puerto SMTP (por defecto: $EMAIL_PORT o 587)",
    )
    parser.add_argument(
        "--user",
        default=os.environ.get("EMAIL_HOST_USER", ""),
        help="Usuario/Correo SMTP (por defecto: $EMAIL_HOST_USER)",
    )
    parser.add_argument(
        "--password",
        default=os.environ.get("EMAIL_HOST_PASSWORD", ""),
        help="Contraseña SMTP o App Password (por defecto: $EMAIL_HOST_PASSWORD)",
    )
    parser.add_argument(
        "--remitente",
        default=os.environ.get("DEFAULT_FROM_EMAIL", ""),
        help="Correo del remitente",
    )
    parser.add_argument(
        "--tls",
        action="store_true",
        default=True,
        help="Usar STARTTLS (por defecto: True)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Solo simular el envío mostrando el contenido sin conectar al servidor",
    )

    args = parser.parse_args()

    if not args.destinatario:
        print("[-] Error: Especifica un correo destinatario.")
        print("    Ejemplo: py scripts/probar_envio_correo.py tu_correo@ejemplo.com")
        return 1

    remitente = args.remitente or args.user or "notificaciones@sarrca.local"

    print("=" * 60)
    print(" SARRCA - PRUEBA DE ENVÍO DE CORREO (T-179 / SPK-012)")
    print("=" * 60)
    print(f" Servidor SMTP : {args.host}:{args.port}")
    print(f" Usuario SMTP  : {args.user or '(sin usuario)'}")
    print(f" Remitente     : {remitente}")
    print(f" Destinatario  : {args.destinatario}")
    print("=" * 60)

    # Construcción del correo MIME
    mensaje = MIMEMultipart("alternative")
    mensaje["Subject"] = "SARRCA - Correo de prueba de servicio (Spike T-179)"
    mensaje["From"] = remitente
    mensaje["To"] = args.destinatario

    texto_plano = (
        "Hola,\n\n"
        "Este es un correo de prueba generado por el sistema SARRCA (Monitoreo de Calidad del Aire).\n"
        "Valida la conclusión satisfactoria del Spike Técnico SPK-012 (Task T-179).\n\n"
        "Equipo: Traviesos.py\n"
    )

    texto_html = f"""
    <html>
      <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
        <div style="max-width: 600px; margin: 0 auto; border: 1px solid #e0e0e0; border-radius: 8px; padding: 24px;">
          <h2 style="color: #1e40af; border-bottom: 2px solid #3b82f6; padding-bottom: 8px;">
            SARRCA &bull; Sistema de Monitoreo de Calidad del Aire
          </h2>
          <p>Hola,</p>
          <p>Este es un correo de verificación generado durante la ejecución de la <strong>Task T-179</strong> (Spike SPK-012: <em>Servicio de correo</em>).</p>
          <div style="background-color: #f0fdf4; border-left: 4px solid #22c55e; padding: 12px; margin: 16px 0;">
            <p style="margin: 0; color: #15803d; font-weight: bold;">✔ Prueba de conexión y entrega exitosa</p>
          </div>
          <p style="font-size: 13px; color: #64748b;">
            Proyecto Traviesos.py &bull; Responsable: Paul Rivera Salas
          </p>
        </div>
      </body>
    </html>
    """

    mensaje.attach(MIMEText(texto_plano, "plain", "utf-8"))
    mensaje.attach(MIMEText(texto_html, "html", "utf-8"))

    if args.dry_run:
        print("[i] Modo --dry-run activado: El correo NO fue enviado por red.")
        print("[i] Mensaje generado correctamente listo para transmisión.")
        return 0

    if not args.user or not args.password:
        print("[!] No se detectaron credenciales completas (EMAIL_HOST_USER o EMAIL_HOST_PASSWORD).")
        print("    Para enviar un correo real a tu bandeja, ejecuta:")
        print(f"    py scripts/probar_envio_correo.py {args.destinatario} --user tu_correo@gmail.com --password \"tu_password_de_aplicacion\"")
        print("\n    O define las variables en tu archivo .env local:")
        print("    EMAIL_HOST_USER=tu_correo@gmail.com")
        print("    EMAIL_HOST_PASSWORD=tu_password_de_aplicacion")
        return 2

    try:
        print(f"[*] Conectando a {args.host}:{args.port}...")
        with smtplib.SMTP(args.host, args.port, timeout=15) as servidor:
            if args.tls:
                print("[*] Iniciando canal seguro STARTTLS...")
                servidor.starttls()
            print(f"[*] Autenticando usuario '{args.user}'...")
            servidor.login(args.user, args.password)
            print(f"[*] Enviando mensaje a {args.destinatario}...")
            servidor.sendmail(remitente, [args.destinatario], mensaje.as_string())
        print("[+] ¡CORREO ENVIADO CON ÉXITO!")
        print(f"    Revisa la bandeja de entrada o spam de: {args.destinatario}")
        return 0
    except Exception as e:
        print(f"[-] Error durante el envío del correo: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
