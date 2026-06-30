"""初始数据库结构

Revision ID: 001
Revises:
Create Date: 2026-06-26
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 船舶表
    op.create_table(
        "vessels",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("imo", sa.String(10), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("vessel_type", sa.String(20), nullable=False),
        sa.Column("capacity_teu", sa.Float(), nullable=False),
        sa.Column("capacity_ton", sa.Float(), nullable=False),
        sa.Column("length_m", sa.Float(), nullable=True),
        sa.Column("beam_m", sa.Float(), nullable=True),
        sa.Column("draft_m", sa.Float(), nullable=True),
        sa.Column("design_speed_knots", sa.Float(), nullable=True),
        sa.Column("max_speed_knots", sa.Float(), nullable=True),
        sa.Column("min_speed_knots", sa.Float(), nullable=True),
        sa.Column("fuel_consumption_at_design", sa.Float(), nullable=True),
        sa.Column("fuel_consumption_at_berth", sa.Float(), nullable=True),
        sa.Column("fuel_consumption_at_idle", sa.Float(), nullable=True),
        sa.Column("charter_rate_per_day", sa.Float(), nullable=True),
        sa.Column("reefer_plugs", sa.Integer(), nullable=True),
        sa.Column("total_slots", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(20), nullable=True),
        sa.Column("eedi", sa.Float(), nullable=True),
        sa.Column("cii_rating", sa.String(5), nullable=True),
        sa.Column("current_port_code", sa.String(10), nullable=True),
        sa.Column("current_lat", sa.Float(), nullable=True),
        sa.Column("current_lon", sa.Float(), nullable=True),
        sa.Column("current_speed", sa.Float(), nullable=True),
        sa.Column("total_voyages", sa.Integer(), nullable=True),
        sa.Column("total_distance_nm", sa.Float(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("imo"),
    )
    op.create_index("ix_vessels_imo", "vessels", ["imo"])

    # 港口表
    op.create_table(
        "ports",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("code", sa.String(10), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("name_cn", sa.String(50), nullable=True),
        sa.Column("region", sa.String(30), nullable=False),
        sa.Column("country", sa.String(50), nullable=True),
        sa.Column("latitude", sa.Float(), nullable=False),
        sa.Column("longitude", sa.Float(), nullable=False),
        sa.Column("total_berths", sa.Integer(), nullable=True),
        sa.Column("max_draft_m", sa.Float(), nullable=True),
        sa.Column("yard_capacity_teu", sa.Integer(), nullable=True),
        sa.Column("port_charge_per_move", sa.Float(), nullable=True),
        sa.Column("berth_charge_per_hour", sa.Float(), nullable=True),
        sa.Column("congestion_factor", sa.Float(), nullable=True),
        sa.Column("avg_moves_per_hour_per_crane", sa.Float(), nullable=True),
        sa.Column("rail_connectivity", sa.Boolean(), nullable=True),
        sa.Column("road_connectivity", sa.Boolean(), nullable=True),
        sa.Column("hinterland_population", sa.Integer(), nullable=True),
        sa.Column("hinterland_gdp_billion", sa.Float(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
    )
    op.create_index("ix_ports_code", "ports", ["code"])

    # 航线表
    op.create_table(
        "routes",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("route_id", sa.String(20), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("route_type", sa.String(20), nullable=False),
        sa.Column("operator", sa.String(50), nullable=True),
        sa.Column("rotation", sa.Text(), nullable=True),
        sa.Column("weekly_frequency", sa.Integer(), nullable=True),
        sa.Column("round_trip_weeks", sa.Integer(), nullable=True),
        sa.Column("avg_utilization_rate", sa.Float(), nullable=True),
        sa.Column("avg_on_time_performance", sa.Float(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("route_id"),
    )
    op.create_index("ix_routes_route_id", "routes", ["route_id"])

    # 航段表
    op.create_table(
        "legs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("route_db_id", sa.Integer(), nullable=False),
        sa.Column("origin_port", sa.String(10), nullable=False),
        sa.Column("destination_port", sa.String(10), nullable=False),
        sa.Column("distance_nm", sa.Float(), nullable=False),
        sa.Column("transit_time_hours", sa.Float(), nullable=False),
        sa.Column("passes_suez", sa.Boolean(), nullable=True),
        sa.Column("passes_panama", sa.Boolean(), nullable=True),
        sa.Column("canal_transit_hours", sa.Float(), nullable=True),
        sa.ForeignKeyConstraint(["route_db_id"], ["routes.id"]),
        sa.PrimaryKeyConstraint("id"),
    )

    # 仿真状态表
    op.create_table(
        "simulation_states",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("sim_id", sa.String(50), nullable=False),
        sa.Column("status", sa.String(20), nullable=True),
        sa.Column("start_time", sa.DateTime(), nullable=True),
        sa.Column("end_time", sa.DateTime(), nullable=True),
        sa.Column("sim_time_hours", sa.Float(), nullable=True),
        sa.Column("speed_factor", sa.Float(), nullable=True),
        sa.Column("config", sa.JSON(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("sim_id"),
    )

    # 仿真事件表
    op.create_table(
        "simulation_events",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("sim_id", sa.String(50), nullable=False),
        sa.Column("timestamp", sa.Float(), nullable=False),
        sa.Column("event_type", sa.String(50), nullable=False),
        sa.Column("source", sa.String(50), nullable=True),
        sa.Column("data", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_simulation_events_sim_id", "simulation_events", ["sim_id"])

    # 运算器注册表
    op.create_table(
        "operators",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("operator_type", sa.String(50), nullable=False),
        sa.Column("version", sa.String(20), nullable=True),
        sa.Column("endpoint", sa.String(200), nullable=True),
        sa.Column("status", sa.String(20), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("last_heartbeat", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )


def downgrade() -> None:
    op.drop_table("operators")
    op.drop_table("simulation_events")
    op.drop_table("simulation_states")
    op.drop_table("legs")
    op.drop_table("routes")
    op.drop_table("ports")
    op.drop_table("vessels")
