from sqlalchemy import (
    create_engine, Column, Integer, String, Float, DateTime, ForeignKey, Enum, Text
)
from sqlalchemy.orm import declarative_base, relationship
from datetime import datetime
import enum

Base = declarative_base()


class PrioridadEnum(str, enum.Enum):
    P1 = "P1"
    P2 = "P2"
    P3 = "P3"


class EstatusTicketEnum(str, enum.Enum):
    abierto = "Abierto"
    en_proceso = "En proceso"
    cerrado = "Cerrado"


class EstatusOrdenEnum(str, enum.Enum):
    pendiente = "Pendiente"
    en_transito = "En tránsito"
    entregado = "Entregado"


class Estado(Base):
    __tablename__ = "estados"
    id = Column(Integer, primary_key=True)
    nombre = Column(String(100), nullable=False)
    tiendas = relationship("Tienda", back_populates="estado")


class Tienda(Base):
    __tablename__ = "tiendas"
    id = Column(Integer, primary_key=True)
    numero = Column(Integer, unique=True, nullable=False)
    nombre = Column(String(150), nullable=False)
    ciudad = Column(String(100))
    estado_id = Column(Integer, ForeignKey("estados.id"))
    estado = relationship("Estado", back_populates="tiendas")
    inventario = relationship("Inventario", back_populates="tienda")
    tickets = relationship("Ticket", back_populates="tienda")
    ordenes = relationship("Orden", back_populates="tienda")


class SKU(Base):
    __tablename__ = "skus"
    id = Column(Integer, primary_key=True)
    codigo = Column(String(50), unique=True, nullable=False)
    descripcion = Column(String(200), nullable=False)
    fabricante = Column(String(100))
    modelo = Column(String(100))
    categoria = Column(String(100))
    inventario = relationship("Inventario", back_populates="sku")
    tickets = relationship("Ticket", back_populates="sku")
    ordenes = relationship("Orden", back_populates="sku")


class Inventario(Base):
    __tablename__ = "inventario"
    id = Column(Integer, primary_key=True)
    tienda_id = Column(Integer, ForeignKey("tiendas.id"), nullable=False)
    sku_id = Column(Integer, ForeignKey("skus.id"), nullable=False)
    cantidad = Column(Integer, default=0)
    stock_minimo = Column(Integer, default=1)
    ultima_actualizacion = Column(DateTime, default=datetime.utcnow)
    tienda = relationship("Tienda", back_populates="inventario")
    sku = relationship("SKU", back_populates="inventario")


class Ticket(Base):
    __tablename__ = "tickets"
    id = Column(Integer, primary_key=True)
    folio = Column(String(50), unique=True, nullable=False)
    tienda_id = Column(Integer, ForeignKey("tiendas.id"), nullable=False)
    sku_id = Column(Integer, ForeignKey("skus.id"), nullable=False)
    prioridad = Column(Enum(PrioridadEnum), nullable=False)
    estatus = Column(Enum(EstatusTicketEnum), default=EstatusTicketEnum.abierto)
    fecha_apertura = Column(DateTime, default=datetime.utcnow)
    fecha_cierre = Column(DateTime, nullable=True)
    descripcion = Column(Text)
    ingeniero = Column(String(150))
    consumio_bunker = Column(Integer, default=0)
    tienda = relationship("Tienda", back_populates="tickets")
    sku = relationship("SKU", back_populates="tickets")


class Orden(Base):
    __tablename__ = "ordenes"
    id = Column(Integer, primary_key=True)
    folio_orden = Column(String(50), unique=True, nullable=False)
    tienda_id = Column(Integer, ForeignKey("tiendas.id"), nullable=False)
    sku_id = Column(Integer, ForeignKey("skus.id"), nullable=False)
    cantidad_solicitada = Column(Integer, nullable=False)
    cantidad_recibida = Column(Integer, default=0)
    estatus = Column(Enum(EstatusOrdenEnum), default=EstatusOrdenEnum.pendiente)
    fecha_solicitud = Column(DateTime, default=datetime.utcnow)
    fecha_estimada_entrega = Column(DateTime, nullable=True)
    fecha_entrega_real = Column(DateTime, nullable=True)
    dias_envio = Column(Integer)
    tienda = relationship("Tienda", back_populates="ordenes")
    sku = relationship("SKU", back_populates="ordenes")
