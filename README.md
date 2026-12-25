# Plataforma de Gestión — Restaurante El Mirador de Kilimanjaro

Aplicación web completa para la gestión de **facturación y proformas de catering**,
**menús/insumos con cálculo automático de consumo**, **análisis y estimaciones**,
**nóminas** (mensual fija y pagos por evento) y **reportes PDF/CSV** — con el
logotipo corporativo visible en toda la interfaz y en todos los PDF.

- Restaurante: **El Mirador de Kilimanjaro** (Bata, Litoral, Guinea Ecuatorial)
- Teléfono: **00240 222 23 17 10**
- Moneda: **Franco CFA (FCFA)** con formato `3.000.000`
- Interfaz en español, responsiva (PC, tablet y móvil), sin internet: Bootstrap 5,
  HTMX y Chart.js van incluidos localmente (`static/vendor/`).

---

## 1. Acceso inicial

El usuario **Juan Antonio** se crea como superusuario la primera vez que se
inicializa la aplicación. La contraseña inicial es aleatoria y se muestra una
sola vez en la salida del comando `seed` (o en `docker compose logs web`).
Guárdela de forma segura e inicie sesión para cambiarla.
En instalaciones anteriores, el comando no cambia la contraseña de un usuario
root ya existente: cámbiela manualmente antes de exponer la aplicación.

El usuario root **Juan Antonio** puede: crear otros usuarios y contraseñas,
asignarles roles, configurar la empresa (logo, sello, firma) y generar respaldos.
**Cambie su contraseña en "Cambiar contraseña" del menú de usuario** la primera
vez que entre.

Roles disponibles (los asigna el root en *Usuarios y roles*):

| Rol | Módulos que ve |
|---|---|
| Administrador | Todo |
| Cajero/Facturación | Clientes, Facturas/Proformas, Estimaciones, Dashboard, Reportes |
| Cocina/Inventario | Insumos, Menús y recetas, Consumo, Dashboard, Reportes |
| RRHH/Nómina | Empleados, Nómina mensual, Nómina por catering, Reportes |

---

## 2. Despliegue con Docker (recomendado)

Requisitos: Docker 20+ y Docker Compose v2.

Copie `.env.example` como `.env`, genere una clave secreta nueva y configure
`ALLOWED_HOSTS` con la IP o el nombre DNS usados para entrar al servidor. En
Windows puede copiar el archivo con `Copy-Item .env.example .env`; en Linux/macOS,
con `cp .env.example .env`. Genere la clave con:

```bash
python -c "import secrets; print(secrets.token_urlsafe(64))"
```

Pegue el resultado en `SECRET_KEY` dentro de `.env`; no comparta ni reutilice esa
clave.

```bash
cd mirador                    # carpeta del proyecto
docker compose up -d --build  # primera vez tarda ~2 min
docker compose logs -f web    # ver arranque y, al primer inicio, contraseña root
```

Abra en el navegador: **http://127.0.0.1:8001**

- La base de datos SQLite y las imágenes subidas (logo, sello, firma) viven en
  `./data/` del host (volumen montado): **copie esa carpeta para respaldar todo**.
- El comando de entrada aplica migraciones, crea el usuario root y arranca
  Gunicorn automáticamente.
- Para actualizar tras cambiar código: `docker compose up -d --build`.
- Docker publica por defecto solo en el equipo local, en el puerto 8001. Cambie
  `MIRADOR_PORT` en `.env` si ese puerto ya está ocupado.

### Desde la red local (intranet del restaurante)
1. Instale Docker en el PC-servidor (o Raspberry/mini-PC encendido siempre).
2. En `.env`, cambie `MIRADOR_BIND=0.0.0.0` y añada la IP/nombre del servidor a
   `ALLOWED_HOSTS` (por ejemplo, `localhost,127.0.0.1,192.168.1.20`).
3. Ejecute `docker compose up -d --build` y permita el puerto configurado en el
   firewall del servidor.
4. En los otros equipos/tablets abra `http://<ip-servidor>:8001` (averigüe la IP
   con `ip addr` o `hostname -I`). Opcional: fije una IP en el router.

---

## 3. Despliegue sin Docker (servidor local o VPS)

### En Windows: acceso directo en el escritorio

Mirador puede arrancarse sin abrir VS Code:

1. Instale Python 3.11 o superior y compruebe que `python` está disponible en
   el PATH.
2. Ejecute `crear_acceso_directo_windows.ps1` desde PowerShell. Si Windows
   bloquea el script, use:
   `powershell -NoProfile -ExecutionPolicy Bypass -File .\crear_acceso_directo_windows.ps1`.
3. Abra **Restaurante El Mirador** desde el escritorio. El iniciador prepara el
   entorno la primera vez, aplica migraciones y abre el navegador.

La aplicación local usa Waitress en `127.0.0.1:8001`, por lo que no interfiere
con otra aplicación que use el puerto 8000 ni queda expuesta a otros equipos.
Si el puerto 8001 ya está ocupado, cambie `MIRADOR_PORT` en
`iniciar_windows.bat` y `abrir_mirador_windows.ps1`.
No arranque Docker y el iniciador de Windows a la vez en la misma carpeta:
comparten la base de datos y el puerto por defecto.

También puede iniciar `iniciar_windows.bat` manualmente. En una instalación
nueva, ejecútelo directamente para ver la contraseña inicial que genere el
comando `seed`. La base de datos y los archivos subidos permanecen en `data/`;
conserve esa carpeta al actualizar o trasladar la aplicación. Los registros del
iniciador están en `data/logs/`.

### Linux, macOS y otros servidores

Requisitos: Python 3.11+ (probado con 3.12). En Debian/Ubuntu instale antes las
librerías de WeasyPrint:

```bash
sudo apt install libpango-1.0-0 libpangocairo-1.0-0 libgdk-pixbuf-2.0-0 fonts-dejavu-core
```

Luego:

```bash
cd mirador
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export DEBUG=1

python manage.py migrate
python manage.py seed --solo-estructura   # crea grupos, root aleatorio y empresa (+logo)
# opcional: datos de ejemplo ficticios para probar todo
python manage.py seed --demo

python manage.py runserver 0.0.0.0:8000   # modo pruebas en red local
```

En Windows, si WeasyPrint no encuentra sus bibliotecas nativas GTK/Pango,
la generación de PDF usa automáticamente xhtml2pdf, incluido en los requisitos.

Los scripts `iniciar_windows.bat` e `iniciar_linux_mac.sh` generan una clave
local persistente en `.secret-key` si no existe; ese archivo está excluido de
Git. No lo copie a otro servidor ni lo comparta.

### Producción en VPS (con Gunicorn + Nginx)

```bash
gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 3 --threads 2
```

Nginx (sirviendo estáticos y media, y proxy a Gunicorn):

```nginx
server {
    listen 80;
    server_name su-dominio.com;          # o la IP pública
    client_max_body_size 10M;

    location /static/  { alias /ruta/mirador/staticfiles/; }
    location /media/   { alias /ruta/mirador/data/media/; }
    location / { proxy_pass http://127.0.0.1:8000; proxy_set_header Host $host;
                 proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for; }
}
```

Recuerde: `DEBUG=0`, `ALLOWED_HOSTS=su-dominio.com`, `SECRET_KEY` única y privada, y
`HTTPS` con certbot si el acceso es desde internet.

---

## 4. Módulos de la plataforma

- **Configuración de empresa** (Admin): nombre, teléfono, ubicación, moneda,
  margen sugerido y **subida de logo, sello y firma (PNG/JPG)**. Todo lo que se
  sube se refleja al instante en la web y en **todos** los PDF.
- **Clientes**: catálogo con búsqueda instantánea (HTMX).
- **Facturas/Proformas**: correlativo automático (N° 001…), estados
  *Borrador → Proforma → Factura Final → Pagada*, líneas por **día × concepto**
  (DIAS / Comensales / CONCEPTO / PRECIO-COMENSAL / TOTAL), subtotal por día y
  TOTAL GENERAL con importe en letras. Acciones: **PDF**, **Convertir a Factura
  Final**, **Registrar pago** (marca "Pagada" al cubrir el saldo), **Duplicar
  evento**, exportar CSV. También se puede emitir una factura final directamente
  (estado en el formulario) cuando el cliente la pide tras el servicio.
- **Insumos, Menús y Recetas**: receta por comensal (ej. Almuerzo = 0.150 kg
  cerdo + 0.100 kg arroz + 0.050 kg ensalada; Pausa Café = 0.020 kg café + 2 panes).
  Al guardar una proforma se **calcula automáticamente el consumo total por
  insumo** (comensales × días × receta) y su costo estimado; histórico por
  evento/cliente/mes en CSV.
- **Dashboard**: filtros por fecha/cliente/menú y 4 gráficos Chart.js:
  1) consumo comparativo por proteína (kg y %), 2) ingresos mensuales vs costos
  de insumos (con proyección por regresión lineal de NumPy), 3) menús más
  solicitados y clientes con mayor facturación, 4) consumo acumulado por día.
- **Estimaciones**: dado comensales + días + menús, calcula insumos, costos y
  **precio sugerido** (costo por comensal × (1 + margen)), y genera la
  **Lista de Compras** en PDF (con casillas ✓) o CSV. Puede crear la proforma
  desde la estimación con un clic.
- **Personal**: empleados (cargo, salario base, tarifa/día), **nómina mensual
  fija** (incluye automáticamente a los empleados activos y propone su salario
  base; base + bonos − deducciones, cierre/reapertura y PDF firmable con columna
  de firma) y **nómina por evento de catering** vinculada a una factura
  (empleados, rol, días trabajados en incrementos de medio día y tarifa habitual
  sugerida; **Planilla de Pago por Evento** en PDF firmable con casilla de firma
  por trabajador).
- **Reportes PDF/CSV** (mensuales, con logo y fecha de generación): ventas por
  cliente, consumo de insumos + comparativa de carnes, rentabilidad por evento
  (ingresos vs costo de receta) y nómina consolidada (fija + catering).
- **Seguridad**: sesión por usuario, 4 roles, panel `/admin/` para el root,
  **Respaldo** (descarga ZIP con `db.sqlite3` + imágenes subidas).

## 5. Copias de seguridad

- **Desde la web**: menú de usuario → *Respaldo (SQLite + archivos)* (solo Administrador).
- **Por archivo**: detenga el contenedor y copie `./data/` (o use `docker compose cp`).
- Automatización sugerida (cron): `cp -r data /respaldos/mirador-$(date +%F)`.

## 6. Datos de ejemplo (ficticios)

`python manage.py seed --demo` crea: 10 insumos, Pausa Café y Almuerzo Estándar
con recetas, clientes de prueba (FRS y otros), la proforma de ejemplo **N° 052 —
FRS, PAUSA CAFÉ Y ALMUERZO, 50 comensales × 6 días = 3.000.000 FCFA** (fechas
relativas al día actual para poblar el dashboard), facturas de meses anteriores,
6 empleados, nómina mensual del mes anterior y la planilla por evento del
catering FRS. Puede borrarlos desde la interfaz cuando empiece a usar datos reales.

## 7. Estructura del proyecto

```
mirador/
├── config/            # ajustes Django, urls raíz, WSGI
├── core/              # empresa (logo/sello/firma), usuarios, roles, respaldo, seed
├── clientes/          # catálogo de clientes
├── facturacion/       # facturas, líneas, pagos, PDF proforma/factura, señales de consumo
├── inventario/        # insumos, menús, recetas, consumo por evento, servicios de cálculo
├── analisis/          # dashboard (pandas + Chart.js), estimador, lista de compras
├── personal/          # empleados, nómina mensual, nómina por catering, PDFs firmables
├── reportes/          # reportes PDF/CSV bajo demanda
├── templates/         # plantillas web y PDF
├── static/            # CSS propio + Bootstrap/Chart.js/HTMX locales + logo
├── data/              # (se crea al arrancar) db.sqlite3 y media/
├── Dockerfile · docker-compose.yml · docker-entrypoint.sh
└── requirements.txt · .env.example
```
