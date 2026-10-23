# AR-023: Spike Técnico - Servicio de Envío de Correo Electrónico
**ID del Spike:** SPK-012  
**Task Asociada:** T-179  
**Responsable:** Paul Rivera Salas  
**Sprint:** Sprint Incremento 1  
**Fecha:** Octubre 2026  
**Estado:** Decidido / Aprobado  

---

## 1. Contexto y Objetivos

El sistema **SARRCA** (Sistema de Monitoreo de Calidad del Aire - Traviesos.py) requiere capacidades de notificación por correo electrónico para los siguientes flujos de negocio del Incremento 1:
1. **HU-002**: Invitación a vecinos para activar su cuenta mediante enlace único.
2. **HU-005**: Notificación al vecino sobre la aprobación o rechazo de su registro sin sensor.
3. **HU-012**: Recuperación y reseteo de contraseñas.
4. **HU-044 / HU-045**: Avisos y alertas ante superación de umbrales normativos de contingencia ambiental.

### Objetivos del Spike:
* Evaluar servicios de correo con niveles gratuitos aptos para la fase piloto y operativa.
* Comparar límites diarios y mensuales contra el volumen proyectado de usuarios y alertas.
* Definir la arquitectura de configuración desacoplada (fuera del repositorio, mediante variables de entorno en `.env`).
* Realizar una prueba de concepto (PoC) de envío real.

---

## 2. Estimación del Volumen de Envíos en SARRCA

* **Usuarios estimados iniciales:** 20 a 50 vecinos registrados y 2 administradores.
* **Frecuencia de invitaciones/activaciones:** Picos de 10 a 20 correos al dar de alta una colonia, luego menos de 5 por semana.
* **Alertas por contingencia:** Ocurren solo ante eventos atípicos de mala calidad del aire (estimado máximo de 50 a 100 correos por evento).
* **Volumen mensual proyectado:** 150 - 500 correos/mes en fase operativa inicial.

---

## 3. Comparativa de Opciones Evaluadas

| Criterio | Brevo (Sendinblue) | Gmail SMTP (App Password) | Resend | SendGrid |
| :--- | :--- | :--- | :--- | :--- |
| **Límite Gratuito** | **300 correos/día** (~9,000/mes) | 500 correos/día (~15,000/mes) | 100 correos/día (3,000/mes) | 100 correos/día (~3,000/mes) |
| **Protocolo de Integración** | **SMTP Estándar** y API REST | **SMTP Estándar** | API REST / SMTP | API REST / SMTP |
| **Facilidad con Django** | Nativo (`smtp.EmailBackend`) | Nativo (`smtp.EmailBackend`) | Requiere paquete tercero o SMTP | Requiere SMTP o SDK |
| **Requisito de Dominio Propio** | No obligatorio para pruebas | No obligatorio (usa `@gmail.com`) | Obligatorio para remitente personalizado | Recomendado (SPF/DKIM) |
| **Manejo de Credenciales** | Usuario y API Key SMTP | Usuario y Contraseña de Aplicación (2FA) | API Token | API Key |
| **Riesgo / Restricciones** | Ninguno significativo para el volumen de SARRCA | **Descartado:** Google restringió y bloqueó la creación de contraseñas de aplicación para cuentas personales estándar ("No disponible para tu cuenta") | Límite diario estricto (100/día) | Proceso de verificación de cuenta riguroso |

---

> [!WARNING]
> **Hallazgo crítico de la investigación (Google Accounts):**
> Durante la prueba de concepto con cuentas personales de Google, se constató que la función de *Contraseñas de aplicaciones* (`apppasswords`) muestra el error *"La opción de configuración que buscas no está disponible para tu cuenta"*. Google ha venido retirando esta opción para cuentas estándar sin Google Workspace empresarial. Esto descarta definitivamente a Gmail SMTP personal como solución viable para el equipo.

---

## 4. Decisión Técnica Adoptada

1. **Protocolo y Backend Estándar de Django:**
   Se utilizará el backend nativo de Django `django.core.mail.backends.smtp.EmailBackend`. Esto permite cambiar de proveedor en cualquier momento (Brevo, Gmail, SES, Mailgun) sin modificar una sola línea de código, alterando únicamente las variables de entorno.

2. **Proveedor para Pruebas Reales y Producción:**
   * **Opción Principal:** **Brevo (Sendinblue)** por su margen de 300 correos diarios gratuitos, soporte SMTP directo y sin riesgo de asociar cuentas personales.
   * **Opción Alternativa Directa:** **Gmail SMTP** con contraseña de aplicación de 16 caracteres para pruebas rápidas entre desarrolladores.

3. **Entorno de Pruebas Unitarias y Desarrollo Local:**
   * Cuando `DEBUG=True` o en ejecución de `pytest`, se usará el backend de consola (`django.core.mail.backends.console.EmailBackend`) o en memoria (`locmem`), garantizando que no se consuman cuotas de envío ni se requiera conexión a internet en la suite de CI.

4. **Seguridad y Credenciales:**
   * **Cero credenciales en el repositorio:** Todas las credenciales sensibles (`EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, etc.) se leen exclusivamente desde variables de entorno inyectadas por Docker o el archivo local `.env`.
   * El archivo `.env` se encuentra explícitamente ignorado en `.gitignore`.
   * Las variables quedan documentadas como plantilla en `.env.example`.

---

## 5. Esquema de Variables de Entorno

```env
# Correo electrónico (RT-015 / SPK-012)
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=smtp-relay.brevo.com
EMAIL_PORT=587
EMAIL_USE_TLS=1
EMAIL_HOST_USER=
EMAIL_HOST_PASSWORD=
DEFAULT_FROM_EMAIL=notificaciones@sarrca.local
```

---

## 6. Conclusión y Pasos Siguientes

El Spike **SPK-012 (T-179)** queda **COMPLETADO**.
Permite proceder de inmediato a la tarea **T-180** (implementación del módulo de correo con plantillas HTML/texto plano en Django) y **T-181** (pruebas unitarias asociadas).
