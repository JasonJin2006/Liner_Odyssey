"""种子数据 - 初始化数据库时的默认数据"""

from sqlalchemy.orm import Session
from sqlalchemy import text

from .models import VesselModel, PortModel, RouteModel, LegModel
from ..data.ports import load_default_ports
from ..data.vessels import load_default_vessels
from ..data.routes import load_default_routes


def seed_database(db: Session):
    """向数据库填充种子数据"""
    _seed_ports(db)
    _seed_vessels(db)
    _seed_routes(db)
    db.commit()


def _seed_ports(db: Session):
    """填充港口数据"""
    if db.query(PortModel).first():
        return  # 已有数据，跳过

    ports = load_default_ports()
    for p in ports:
        model = PortModel(
            code=p.code,
            name=p.name,
            name_cn=p.name_cn,
            region=p.region.value if hasattr(p.region, "value") else p.region,
            country=p.country,
            latitude=p.latitude,
            longitude=p.longitude,
            total_berths=p.total_berths,
            max_draft_m=p.max_draft_m,
            yard_capacity_teu=p.yard_capacity_teu,
            port_charge_per_move=p.port_charge_per_move,
            berth_charge_per_hour=p.berth_charge_per_hour,
            congestion_factor=p.congestion_factor,
            avg_moves_per_hour_per_crane=p.avg_moves_per_hour_per_crane,
            rail_connectivity=p.rail_connectivity,
            road_connectivity=p.road_connectivity,
            hinterland_population=p.hinterland_population,
            hinterland_gdp_billion=p.hinterland_gdp_billion,
        )
        db.add(model)


def _seed_vessels(db: Session):
    """填充船舶数据"""
    if db.query(VesselModel).first():
        return

    vessels = load_default_vessels()
    for v in vessels:
        model = VesselModel(
            imo=v.imo,
            name=v.name,
            vessel_type=v.vessel_type.value if hasattr(v.vessel_type, "value") else v.vessel_type,
            capacity_teu=v.capacity_teu,
            capacity_ton=v.capacity_ton,
            length_m=v.length_m,
            beam_m=v.beam_m,
            draft_m=v.draft_m,
            design_speed_knots=v.design_speed_knots,
            max_speed_knots=v.max_speed_knots,
            min_speed_knots=v.min_speed_knots,
            fuel_consumption_at_design=v.fuel_consumption_at_design,
            fuel_consumption_at_berth=v.fuel_consumption_at_berth,
            fuel_consumption_at_idle=v.fuel_consumption_at_idle,
            reefer_plugs=v.reefer_plugs,
            total_slots=v.total_slots,
            status=v.status.name if hasattr(v.status, "name") else v.status,
        )
        db.add(model)


def _seed_routes(db: Session):
    """填充航线数据"""
    if db.query(RouteModel).first():
        return

    routes = load_default_routes()
    for r in routes:
        rotation_str = str(r.rotation)

        model = RouteModel(
            route_id=r.id,
            name=r.name,
            route_type=r.route_type.value if hasattr(r.route_type, "value") else r.route_type,
            operator=r.operator,
            rotation=rotation_str,
            weekly_frequency=r.weekly_frequency,
            round_trip_weeks=r.round_trip_weeks,
        )
        db.add(model)
        db.flush()  # 获取 id

        # 添加航段
        for leg in r.legs:
            leg_model = LegModel(
                route_db_id=model.id,
                origin_port=leg.origin_port,
                destination_port=leg.destination_port,
                distance_nm=leg.distance_nm,
                transit_time_hours=leg.transit_time_hours,
                passes_suez=leg.passes_suez,
                passes_panama=leg.passes_panama,
                canal_transit_hours=leg.canal_transit_hours,
            )
            db.add(leg_model)
