# Sistema de Gestión de Bunkers – Región Norte

Aplicación web para pronóstico y gestión de stock operativo en bunkers de tiendas de la región norte de México (Tamaulipas y Nuevo León).

## Requisitos previos

- Python 3.12 o superior
- `pip` y soporte para entornos virtuales (`venv`)
- Git

## Instalación y ejecución local

### 1. Clona el repositorio

```bash
git clone <url-del-repositorio>
cd inventory
```

---

### macOS / Linux

**2. Crea y activa el entorno virtual**

```bash
python3 -m venv venv
source venv/bin/activate
```

**3. Instala las dependencias**

```bash
pip install -r requirements.txt
```

**4. Ejecuta la aplicación**

```bash
streamlit run app.py
```

---

### Windows

**2. Crea y activa el entorno virtual**

```cmd
python -m venv venv
venv\Scripts\activate
```

> Si ves un error de permisos en PowerShell, ejecuta primero:
> ```powershell
> Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
> ```

**3. Instala las dependencias**

```cmd
pip install -r requirements.txt
```

**4. Ejecuta la aplicación**

```cmd
streamlit run app.py
```

---

> **Nota (Python 3.14):** Si encuentras un error al instalar `pandas`, ejecuta:
> ```bash
> pip install --pre pandas
> ```

La primera vez que se inicia, el sistema genera automáticamente la base de datos SQLite en `data/inventario.db` y la pobla con 6 meses de datos sintéticos (tiendas, SKUs, tickets y órdenes).

Abre tu navegador en **http://localhost:8501**.

## Módulos

| Módulo | Descripción |
|--------|-------------|
| 🏠 Panel Principal | KPIs de inventario, alertas críticas y tendencia de incidentes |
| 📋 Inventario Bunkers | Consulta y ajuste manual de stock por tienda y SKU |
| 🎫 Tickets de Soporte | Registro de incidentes P1/P2/P3 con descuento automático del bunker |
| 📈 Pronóstico | Proyección Poisson + Monte Carlo a 14-30 días por bunker/SKU |
| 🚨 Alertas | Detección de riesgo de desabasto y gestión de órdenes al almacén Monterrey |

## Estructura del proyecto

```
inventory/
├── app.py                  # Punto de entrada
├── requirements.txt
├── .streamlit/
│   └── config.toml         # Tema visual
├── src/
│   ├── db/
│   │   ├── models.py       # Modelos SQLAlchemy
│   │   └── database.py     # Conexión SQLite
│   ├── data/
│   │   └── seed.py         # Generador de datos sintéticos
│   └── forecast/
│       └── engine.py       # Motor de pronóstico
├── pages/
│   ├── 1_panel.py
│   ├── 2_inventario.py
│   ├── 3_tickets.py
│   ├── 4_pronostico.py
│   └── 5_alertas.py
└── data/
    └── inventario.db       # Base de datos SQLite (generada al iniciar)
```

## Reiniciar la base de datos

Para regenerar los datos sintéticos desde cero:

**macOS / Linux**
```bash
rm data/inventario.db
streamlit run app.py
```

**Windows**
```cmd
del data\inventario.db
streamlit run app.py
```

O ejecuta el seed directamente:

```bash
python -m src.data.seed
```
