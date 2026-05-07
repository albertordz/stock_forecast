"""Populate the database with reference data and 6 months of synthetic incidents."""
import random
import string
from datetime import datetime, timedelta
import numpy as np
from sqlalchemy.orm import Session
from ..db import init_db, get_session, Estado, Tienda, SKU, Inventario, Ticket, Orden
from ..db.models import PrioridadEnum, EstatusTicketEnum, EstatusOrdenEnum

ESTADOS = [
    {"id": 1, "nombre": "Tamaulipas"},
    {"id": 2, "nombre": "Nuevo León"},
]

TIENDAS = [
    {"numero": 2987, "nombre": "Reynosa Norte", "ciudad": "Reynosa", "estado_id": 1},
    {"numero": 2960, "nombre": "Reynosa Sur", "ciudad": "Reynosa", "estado_id": 1},
    {"numero": 9107, "nombre": "Reynosa Oriente", "ciudad": "Reynosa", "estado_id": 1},
    {"numero": 2972, "nombre": "Matamoros Centro", "ciudad": "Matamoros", "estado_id": 1},
    {"numero": 3010, "nombre": "Tampico Las Américas", "ciudad": "Tampico", "estado_id": 1},
    {"numero": 3025, "nombre": "Nuevo Laredo Norte", "ciudad": "Nuevo Laredo", "estado_id": 1},
    {"numero": 4001, "nombre": "Monterrey San Nicolás", "ciudad": "San Nicolás de los Garza", "estado_id": 2},
    {"numero": 4012, "nombre": "Monterrey Cumbres", "ciudad": "Monterrey", "estado_id": 2},
    {"numero": 4033, "nombre": "Guadalupe Peñitas", "ciudad": "Guadalupe", "estado_id": 2},
    {"numero": 4044, "nombre": "Apodaca Sendero", "ciudad": "Apodaca", "estado_id": 2},
    {"numero": 4055, "nombre": "Escobedo Gran Plaza", "ciudad": "General Escobedo", "estado_id": 2},
    {"numero": 4066, "nombre": "Santa Catarina Centro", "ciudad": "Santa Catarina", "estado_id": 2},
    {"numero": 4077, "nombre": "Cadereyta Carretera", "ciudad": "Cadereyta Jiménez", "estado_id": 2},
    {"numero": 4088, "nombre": "Linares Plaza", "ciudad": "Linares", "estado_id": 2},
]

SKUS = [
    {"codigo": "PINPAD-ING-L7000", "descripcion": "Pinpad", "fabricante": "Ingenico", "modelo": "Lane 7000", "categoria": "Punto de venta"},
    {"codigo": "IMPR-BIZ-XC115E", "descripcion": "Carrito impresor Bizerba", "fabricante": "Bizerba", "modelo": "XC115E", "categoria": "Impresión"},
    {"codigo": "TOUCH-BIZ-XC115E", "descripcion": "Touch Bizerba", "fabricante": "Bizerba", "modelo": "XC115E", "categoria": "Impresión"},
    {"codigo": "ESCANER-ZEB-DS2208", "descripcion": "Escáner de precio", "fabricante": "Zebra", "modelo": "DS2208", "categoria": "Punto de venta"},
    {"codigo": "BATERIA-ZEB-MC93", "descripcion": "Batería MC93", "fabricante": "Zebra", "modelo": "MC93", "categoria": "Movilidad"},
    {"codigo": "BATERIA-ZEB-QLN320", "descripcion": "Batería Zebra QLn320", "fabricante": "Zebra", "modelo": "QLn320", "categoria": "Movilidad"},
    {"codigo": "TECLADO-HP-GEN", "descripcion": "Teclado HP", "fabricante": "HP", "modelo": "HP", "categoria": "Periférico"},
    {"codigo": "RATON-HP-GEN", "descripcion": "Ratón HP", "fabricante": "HP", "modelo": "HP", "categoria": "Periférico"},
    {"codigo": "TELEF-PAN-GEN", "descripcion": "Teléfono análogo", "fabricante": "Panasonic", "modelo": "Panasonic", "categoria": "Comunicación"},
    {"codigo": "FUSOR-HP-806", "descripcion": "Fusor HP 806", "fabricante": "HP", "modelo": "HP 806", "categoria": "Impresión"},
    {"codigo": "CABEZAL-BIZ-XC115E", "descripcion": "Cabezal Bizerba", "fabricante": "Bizerba", "modelo": "XC115E", "categoria": "Impresión"},
    {"codigo": "ADAPT-ING-PINPAD", "descripcion": "Adaptador corriente Ingenico", "fabricante": "Ingenico", "modelo": "Lane 7000", "categoria": "Accesorio"},
    {"codigo": "ADAPT-EPS-GEN", "descripcion": "Adaptador corriente Epson", "fabricante": "Epson", "modelo": "General", "categoria": "Accesorio"},
    {"codigo": "BASE-ZEB-SCAN", "descripcion": "Base escáner Zebra", "fabricante": "Zebra", "modelo": "Accesorios Scanner", "categoria": "Accesorio"},
    {"codigo": "TILL-GEN", "descripcion": "Till (caja registradora)", "fabricante": "NA", "modelo": "NA", "categoria": "Punto de venta"},
]

# Expected monthly incident rate per store per SKU (Poisson lambda)
INCIDENT_RATES = {
    "PINPAD-ING-L7000": 3.5,
    "IMPR-BIZ-XC115E": 1.2,
    "TOUCH-BIZ-XC115E": 0.8,
    "ESCANER-ZEB-DS2208": 2.8,
    "BATERIA-ZEB-MC93": 2.0,
    "BATERIA-ZEB-QLN320": 1.5,
    "TECLADO-HP-GEN": 1.0,
    "RATON-HP-GEN": 1.2,
    "TELEF-PAN-GEN": 0.4,
    "FUSOR-HP-806": 0.5,
    "CABEZAL-BIZ-XC115E": 0.6,
    "ADAPT-ING-PINPAD": 0.8,
    "ADAPT-EPS-GEN": 0.7,
    "BASE-ZEB-SCAN": 0.5,
    "TILL-GEN": 0.3,
}

PRIORITY_WEIGHTS = {"P1": 0.15, "P2": 0.40, "P3": 0.45}
RESOLUTION_HOURS = {"P1": 1, "P2": 2, "P3": 72}

INITIAL_STOCK = {
    "PINPAD-ING-L7000": 10,
    "IMPR-BIZ-XC115E": 2,
    "TOUCH-BIZ-XC115E": 2,
    "ESCANER-ZEB-DS2208": 8,
    "BATERIA-ZEB-MC93": 6,
    "BATERIA-ZEB-QLN320": 6,
    "TECLADO-HP-GEN": 5,
    "RATON-HP-GEN": 5,
    "TELEF-PAN-GEN": 3,
    "FUSOR-HP-806": 2,
    "CABEZAL-BIZ-XC115E": 2,
    "ADAPT-ING-PINPAD": 8,
    "ADAPT-EPS-GEN": 8,
    "BASE-ZEB-SCAN": 6,
    "TILL-GEN": 2,
}

STOCK_MINIMO = {
    "PINPAD-ING-L7000": 3,
    "IMPR-BIZ-XC115E": 1,
    "TOUCH-BIZ-XC115E": 1,
    "ESCANER-ZEB-DS2208": 2,
    "BATERIA-ZEB-MC93": 2,
    "BATERIA-ZEB-QLN320": 2,
    "TECLADO-HP-GEN": 2,
    "RATON-HP-GEN": 2,
    "TELEF-PAN-GEN": 1,
    "FUSOR-HP-806": 1,
    "CABEZAL-BIZ-XC115E": 1,
    "ADAPT-ING-PINPAD": 2,
    "ADAPT-EPS-GEN": 2,
    "BASE-ZEB-SCAN": 2,
    "TILL-GEN": 1,
}

INGENIEROS = [
    "Carlos Méndez", "Ana Martínez", "Luis Torres", "Diana Flores",
    "Roberto Sánchez", "Paola Reyes", "Javier Morales", "Sofía Garza",
]


def _folio_ticket(n: int) -> str:
    return f"TKT-{n:06d}"


def _folio_orden(n: int) -> str:
    return f"ORD-{n:06d}"


def seed(force: bool = False):
    init_db()
    session = get_session()

    if not force and session.query(Tienda).count() > 0:
        session.close()
        return

    # Clear existing data
    for table in [Orden, Ticket, Inventario, SKU, Tienda, Estado]:
        session.query(table).delete()
    session.commit()

    # Insert estados
    estado_objs = {}
    for e in ESTADOS:
        obj = Estado(id=e["id"], nombre=e["nombre"])
        session.add(obj)
        estado_objs[e["id"]] = obj
    session.commit()

    # Insert tiendas
    tienda_objs = {}
    for t in TIENDAS:
        obj = Tienda(
            numero=t["numero"], nombre=t["nombre"],
            ciudad=t["ciudad"], estado_id=t["estado_id"]
        )
        session.add(obj)
        session.flush()
        tienda_objs[t["numero"]] = obj
    session.commit()

    # Insert SKUs
    sku_objs = {}
    for s in SKUS:
        obj = SKU(
            codigo=s["codigo"], descripcion=s["descripcion"],
            fabricante=s["fabricante"], modelo=s["modelo"], categoria=s["categoria"]
        )
        session.add(obj)
        session.flush()
        sku_objs[s["codigo"]] = obj
    session.commit()

    # Insert initial inventory per store per SKU
    for tienda in tienda_objs.values():
        for sku_code, sku in sku_objs.items():
            inv = Inventario(
                tienda_id=tienda.id,
                sku_id=sku.id,
                cantidad=INITIAL_STOCK[sku_code],
                stock_minimo=STOCK_MINIMO[sku_code],
                ultima_actualizacion=datetime.utcnow(),
            )
            session.add(inv)
    session.commit()

    # Generate 6 months of synthetic tickets and orders
    random.seed(42)
    np.random.seed(42)

    start_date = datetime.utcnow() - timedelta(days=180)
    ticket_counter = 1
    orden_counter = 1

    # Simulate stock movements day by day for realism
    # stock_sim[tienda_id][sku_id] = current quantity
    stock_sim = {}
    inv_map = {}
    for inv in session.query(Inventario).all():
        stock_sim.setdefault(inv.tienda_id, {})[inv.sku_id] = inv.cantidad
        inv_map[(inv.tienda_id, inv.sku_id)] = inv

    tickets_to_add = []
    orders_to_add = []

    for day_offset in range(180):
        current_date = start_date + timedelta(days=day_offset)

        for tienda in tienda_objs.values():
            for sku_code, sku in sku_objs.items():
                lam = INCIDENT_RATES[sku_code] / 30.0
                n_incidents = np.random.poisson(lam)

                for _ in range(n_incidents):
                    hour = random.randint(7, 20)
                    minute = random.randint(0, 59)
                    fecha_apertura = current_date.replace(hour=hour, minute=minute, second=0)

                    prioridad = random.choices(
                        list(PRIORITY_WEIGHTS.keys()),
                        weights=list(PRIORITY_WEIGHTS.values())
                    )[0]

                    res_hours = RESOLUTION_HOURS[prioridad]
                    fecha_cierre = fecha_apertura + timedelta(hours=res_hours + random.randint(0, res_hours))

                    consumio = 0
                    current_stock = stock_sim[tienda.id][sku.id]
                    if current_stock > 0:
                        consumio = 1
                        stock_sim[tienda.id][sku.id] -= 1

                    ticket = Ticket(
                        folio=_folio_ticket(ticket_counter),
                        tienda_id=tienda.id,
                        sku_id=sku.id,
                        prioridad=PrioridadEnum(prioridad),
                        estatus=EstatusTicketEnum.cerrado,
                        fecha_apertura=fecha_apertura,
                        fecha_cierre=fecha_cierre,
                        descripcion=f"Falla de {sku.descripcion} reportada en tienda {tienda.nombre}",
                        ingeniero=random.choice(INGENIEROS),
                        consumio_bunker=consumio,
                    )
                    tickets_to_add.append(ticket)
                    ticket_counter += 1

                # Trigger reorder if stock dropped below minimum
                stock_now = stock_sim[tienda.id][sku.id]
                min_stock = STOCK_MINIMO[sku_code]
                if stock_now <= min_stock and random.random() < 0.7:
                    qty = INITIAL_STOCK[sku_code] - stock_now
                    if qty > 0:
                        dias_envio = random.randint(1, 3)
                        fecha_solicitud = current_date
                        fecha_estimada = fecha_solicitud + timedelta(days=dias_envio)
                        orden = Orden(
                            folio_orden=_folio_orden(orden_counter),
                            tienda_id=tienda.id,
                            sku_id=sku.id,
                            cantidad_solicitada=qty,
                            cantidad_recibida=qty,
                            estatus=EstatusOrdenEnum.entregado,
                            fecha_solicitud=fecha_solicitud,
                            fecha_estimada_entrega=fecha_estimada,
                            fecha_entrega_real=fecha_estimada + timedelta(hours=random.randint(0, 12)),
                            dias_envio=dias_envio,
                        )
                        orders_to_add.append(orden)
                        orden_counter += 1
                        stock_sim[tienda.id][sku.id] += qty

    session.bulk_save_objects(tickets_to_add)
    session.bulk_save_objects(orders_to_add)
    session.commit()

    # Update inventory to current simulated stock
    for (tienda_id, sku_id), inv in inv_map.items():
        inv.cantidad = max(0, stock_sim[tienda_id][sku_id])
        inv.ultima_actualizacion = datetime.utcnow()
    session.commit()

    session.close()
    print(f"Seed completado: {ticket_counter-1} tickets, {orden_counter-1} órdenes generadas.")


if __name__ == "__main__":
    seed(force=True)
