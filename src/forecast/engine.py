"""Forecast engine: Poisson-based demand estimation + Monte Carlo stock simulation."""
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from ..db.models import Ticket, Inventario, Orden, EstatusOrdenEnum


def _get_historical_demand(
    session: Session,
    tienda_id: int,
    sku_id: int,
    lookback_days: int = 90,
) -> float:
    """Return average daily demand (units consumed from bunker) over the lookback window."""
    since = datetime.utcnow() - timedelta(days=lookback_days)
    total = (
        session.query(Ticket)
        .filter(
            Ticket.tienda_id == tienda_id,
            Ticket.sku_id == sku_id,
            Ticket.fecha_apertura >= since,
            Ticket.consumio_bunker > 0,
        )
        .count()
    )
    return total / lookback_days


def _get_pending_replenishment(session: Session, tienda_id: int, sku_id: int) -> int:
    """Return units already ordered but not yet delivered."""
    rows = (
        session.query(Orden)
        .filter(
            Orden.tienda_id == tienda_id,
            Orden.sku_id == sku_id,
            Orden.estatus.in_([EstatusOrdenEnum.pendiente, EstatusOrdenEnum.en_transito]),
        )
        .all()
    )
    return sum(r.cantidad_solicitada - r.cantidad_recibida for r in rows)


def forecast_sku(
    session: Session,
    tienda_id: int,
    sku_id: int,
    horizon_days: int = 30,
    n_simulations: int = 1000,
    lead_time_days: int = 2,
) -> dict:
    """
    Monte Carlo stock forecast for a single store+SKU combination.

    Returns a dict with:
      - daily_mean: array[horizon_days] of mean projected stock
      - daily_p10: 10th percentile (pessimistic)
      - daily_p90: 90th percentile (optimistic)
      - stockout_probability: probability of hitting 0 within horizon
      - recommended_order_qty: units to order now to stay above min_stock
      - days_until_stockout_p50: median days until stockout (None if no risk)
    """
    inv = (
        session.query(Inventario)
        .filter(Inventario.tienda_id == tienda_id, Inventario.sku_id == sku_id)
        .first()
    )
    if inv is None:
        return {}

    current_stock = inv.cantidad
    min_stock = inv.stock_minimo
    lam_daily = _get_historical_demand(session, tienda_id, sku_id)
    pending = _get_pending_replenishment(session, tienda_id, sku_id)

    # Monte Carlo
    rng = np.random.default_rng(seed=42)
    sims = np.zeros((n_simulations, horizon_days), dtype=float)

    for sim in range(n_simulations):
        stock = float(current_stock + pending)
        for day in range(horizon_days):
            demand = rng.poisson(lam_daily) if lam_daily > 0 else 0
            stock = max(0.0, stock - demand)
            sims[sim, day] = stock

    daily_mean = sims.mean(axis=0)
    daily_p10 = np.percentile(sims, 10, axis=0)
    daily_p90 = np.percentile(sims, 90, axis=0)

    stockout_mask = (sims == 0)
    stockout_probability = float(stockout_mask.any(axis=1).mean())

    # Median day of first stockout
    days_until_stockout_p50 = None
    first_stockout_days = []
    for sim in range(n_simulations):
        zeros = np.where(sims[sim] == 0)[0]
        if len(zeros) > 0:
            first_stockout_days.append(int(zeros[0]))
    if first_stockout_days:
        days_until_stockout_p50 = int(np.median(first_stockout_days))

    # Recommended order quantity
    expected_demand = lam_daily * (horizon_days + lead_time_days)
    target_stock = min_stock + expected_demand
    recommended_order_qty = max(0, int(np.ceil(target_stock - current_stock - pending)))

    return {
        "tienda_id": tienda_id,
        "sku_id": sku_id,
        "current_stock": current_stock,
        "min_stock": min_stock,
        "pending_replenishment": pending,
        "lambda_daily": round(lam_daily, 4),
        "daily_mean": daily_mean.tolist(),
        "daily_p10": daily_p10.tolist(),
        "daily_p90": daily_p90.tolist(),
        "stockout_probability": round(stockout_probability, 4),
        "recommended_order_qty": recommended_order_qty,
        "days_until_stockout_p50": days_until_stockout_p50,
        "horizon_days": horizon_days,
    }


def forecast_all(
    session: Session,
    horizon_days: int = 30,
    n_simulations: int = 500,
) -> pd.DataFrame:
    """Run forecast for all store+SKU combinations and return a summary DataFrame."""
    inventories = session.query(Inventario).all()
    records = []
    for inv in inventories:
        result = forecast_sku(
            session,
            inv.tienda_id,
            inv.sku_id,
            horizon_days=horizon_days,
            n_simulations=n_simulations,
        )
        if result:
            records.append({
                "tienda_id": inv.tienda_id,
                "sku_id": inv.sku_id,
                "stock_actual": result["current_stock"],
                "stock_minimo": result["min_stock"],
                "reposicion_pendiente": result["pending_replenishment"],
                "demanda_diaria_avg": result["lambda_daily"],
                "prob_desabasto": result["stockout_probability"],
                "dias_hasta_desabasto": result["days_until_stockout_p50"],
                "cant_recomendada_orden": result["recommended_order_qty"],
                "alerta": result["stockout_probability"] > 0.3,
            })
    return pd.DataFrame(records)
