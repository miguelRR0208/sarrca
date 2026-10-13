# Traviesos.py — Sistema de Monitoreo de Calidad del Aire 🍃☁️

Repositorio central para el desarrollo, control de versiones y documentación del sistema de monitoreo comunitario de la calidad del aire.

---

## Estructura del Repositorio

El proyecto utiliza una organización limpia de carpetas para separar el código, las pruebas y la documentación:

```text
Traviesos.py/
├── backend/        # Servidor y lógica del sistema (NestJS + TypeScript)
├── frontend/       # Interfaz web de usuario (React + TypeScript)
├── docs/           # Documentación oficial del proyecto y diagramas
├── scripts/        # Herramientas y scripts de apoyo
├── .env.example    # Plantilla de variables de entorno seguras
├── .gitignore      # Archivos ignorados por Git
└── README.md       # Guía de instalación y uso del proyecto
```

---

## Requisitos Previos

Antes de comenzar a trabajar en el equipo, asegúrate de tener instalado en tu computadora:
* **Node.js** (Versión LTS recomendada)
* **Git** (Para el control de versiones)
* **PostgreSQL** (Para la base de datos local)

---

## Guía de Instalación Rápida para el Equipo

Sigue estos pasos sencillos para descargar el proyecto y configurarlo en tu entorno local:

### 1. Clonar el Repositorio
Abre tu terminal y ejecuta el siguiente comando:
```bash
git clone [https://github.com/TU-USUARIO/Traviesos.py.git](https://github.com/TU-USUARIO/Traviesos.py.git)
cd Traviesos.py
```

### 2. Cambiar a la Rama de Desarrollo
Nunca trabajes directamente sobre `main`. Cámbiate a la rama de integración del equipo:
```bash
git switch develop
```

### 3. Configurar tus Variables de Entorno
Copia el archivo de ejemplo `.env.example` y renómbralo como `.env` en tu entorno local:
* **En Windows (PowerShell):**
  ```powershell
  Copy-Item .env.example .env
  ```
* **En Mac / Linux / Git Bash:**
  ```bash
  cp .env.example .env
  ```
> *Abre el archivo `.env` con cualquier editor de texto (como VS Code o el Bloc de notas) y ajusta los datos de tu base de datos local de PostgreSQL (usuario y contraseña).*

### 4. Instalar Dependencias
Entra a las carpetas correspondientes e instala las librerías necesarias:
* **Para el Backend:**
  ```bash
  cd backend
  npm install
  ```
* **Para el Frontend:**
  ```bash
  cd frontend
  npm install
  ```

---

## Flujo de Trabajo con Git (Resumen de Reglas)

Para mantener el orden en el equipo y cumplir con los estándares de la materia:
1. **Partir de `develop`:** Antes de empezar una tarea, actualiza tu repositorio local (`git pull origin develop`).
2. **Crear rama personal:** Crea tu rama de trabajo siguiendo el formato establecido por el equipo (ej: `Nombre — desarrollador`).
3. **Formato de Commits:** Utiliza *Conventional Commits* (ej: `feat: agregar componente de mapa`, `fix: corregir conexión a base de datos`).
4. **Pull Request (PR):** Al terminar tu tarea, sube tu rama a GitHub y abre una Pull Request hacia `develop` para que un compañero realice la revisión cruzada obligatoria antes de integrar los cambios.

---
*Proyecto académico SARRCA — Administración de Proyectos de Software / Universidad Autónoma de Zacatecas.*