"""phase2 initial schema

Revision ID: 20260417_01
Revises:
Create Date: 2026-04-17 00:00:00
"""

import sqlalchemy as sa
from alembic import op
from geoalchemy2 import Geometry
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = "20260417_01"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis")

    op.create_table(
        "circle_rate",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("zone_id", sa.String(length=64), nullable=False),
        sa.Column("city", sa.String(length=128), nullable=False),
        sa.Column("state", sa.String(length=64), nullable=False),
        sa.Column("property_type", sa.String(length=32), nullable=False),
        sa.Column("rate_psf", sa.Float(), nullable=False),
        sa.Column("snapshot_date", sa.Date(), nullable=False),
        sa.Column("source", sa.String(length=128), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "zone_id",
            "property_type",
            "snapshot_date",
            name="uq_circle_rate_snapshot",
        ),
    )
    op.create_index("ix_circle_rate_city", "circle_rate", ["city"], unique=False)
    op.create_index("ix_circle_rate_snapshot_date", "circle_rate", ["snapshot_date"], unique=False)
    op.create_index("ix_circle_rate_zone_id", "circle_rate", ["zone_id"], unique=False)

    op.create_table(
        "poi",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=256), nullable=False),
        sa.Column("city", sa.String(length=128), nullable=False),
        sa.Column("poi_type", sa.String(length=64), nullable=False),
        sa.Column("location", Geometry("POINT", srid=4326), nullable=False),
        sa.Column("source", sa.String(length=128), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name", "city", "poi_type", name="uq_poi_name_city_type"),
    )
    op.create_index("ix_poi_city", "poi", ["city"], unique=False)
    op.create_index("ix_poi_poi_type", "poi", ["poi_type"], unique=False)
    op.create_index("ix_poi_location", "poi", ["location"], unique=False, postgresql_using="gist")

    op.create_table(
        "listing_proxy",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("zone_id", sa.String(length=64), nullable=False),
        sa.Column("city", sa.String(length=128), nullable=False),
        sa.Column("listing_density_score", sa.Float(), nullable=False),
        sa.Column("absorption_proxy", sa.Float(), nullable=False),
        sa.Column("price_to_asking_ratio", sa.Float(), nullable=False),
        sa.Column("active_listings_count", sa.Integer(), nullable=False),
        sa.Column("snapshot_date", sa.Date(), nullable=False),
        sa.Column("source", sa.String(length=128), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("zone_id", "city", "snapshot_date", name="uq_listing_proxy_snapshot"),
    )
    op.create_index("ix_listing_proxy_city", "listing_proxy", ["city"], unique=False)
    op.create_index(
        "ix_listing_proxy_snapshot_date",
        "listing_proxy",
        ["snapshot_date"],
        unique=False,
    )
    op.create_index("ix_listing_proxy_zone_id", "listing_proxy", ["zone_id"], unique=False)

    op.create_table(
        "audit_record",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("request_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("caller_reference_id", sa.String(length=128), nullable=True),
        sa.Column("request_payload", sa.JSON(), nullable=False),
        sa.Column("response_payload", sa.JSON(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_unique_constraint("uq_audit_record_request_id", "audit_record", ["request_id"])
    op.create_index("ix_audit_record_request_id", "audit_record", ["request_id"], unique=False)
    op.create_index("ix_audit_record_created_at", "audit_record", ["created_at"], unique=False)
    op.create_index(
        "ix_audit_record_caller_reference_id",
        "audit_record",
        ["caller_reference_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_audit_record_caller_reference_id", table_name="audit_record")
    op.drop_index("ix_audit_record_created_at", table_name="audit_record")
    op.drop_index("ix_audit_record_request_id", table_name="audit_record")
    op.drop_constraint("uq_audit_record_request_id", "audit_record", type_="unique")
    op.drop_table("audit_record")

    op.drop_index("ix_listing_proxy_zone_id", table_name="listing_proxy")
    op.drop_index("ix_listing_proxy_snapshot_date", table_name="listing_proxy")
    op.drop_index("ix_listing_proxy_city", table_name="listing_proxy")
    op.drop_table("listing_proxy")

    op.drop_index("ix_poi_location", table_name="poi")
    op.drop_index("ix_poi_poi_type", table_name="poi")
    op.drop_index("ix_poi_city", table_name="poi")
    op.drop_table("poi")

    op.drop_index("ix_circle_rate_zone_id", table_name="circle_rate")
    op.drop_index("ix_circle_rate_snapshot_date", table_name="circle_rate")
    op.drop_index("ix_circle_rate_city", table_name="circle_rate")
    op.drop_table("circle_rate")
