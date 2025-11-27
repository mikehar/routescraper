"""SQLAlchemy ORM models for route storage."""
from datetime import datetime
from typing import Optional, List

from sqlalchemy import (
    String, Text, Integer, Boolean, DECIMAL, TIMESTAMP, ARRAY,
    ForeignKey, Index
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from geoalchemy2 import Geography


class Base(DeclarativeBase):
    """Base class for all models."""
    pass


class TripModel(Base):
    """Trip database model."""
    __tablename__ = "trips"

    id: Mapped[str] = mapped_column(String(100), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    start_date: Mapped[Optional[datetime]] = mapped_column(TIMESTAMP)
    end_date: Mapped[Optional[datetime]] = mapped_column(TIMESTAMP)
    total_distance_nm: Mapped[Optional[float]] = mapped_column(DECIMAL(10, 2))
    total_days: Mapped[Optional[int]] = mapped_column(Integer)
    source_url: Mapped[Optional[str]] = mapped_column(Text)
    source_name: Mapped[Optional[str]] = mapped_column(String(100))
    author: Mapped[Optional[str]] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(TIMESTAMP, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    days: Mapped[List["DayModel"]] = relationship("DayModel", back_populates="trip", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Trip(id={self.id}, name={self.name})>"


class DayModel(Base):
    """Day database model."""
    __tablename__ = "days"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    trip_id: Mapped[str] = mapped_column(String(100), ForeignKey("trips.id", ondelete="CASCADE"))
    day_number: Mapped[int] = mapped_column(Integer, nullable=False)
    url: Mapped[Optional[str]] = mapped_column(Text)
    title: Mapped[Optional[str]] = mapped_column(String(500))
    start_location: Mapped[Optional[str]] = mapped_column(String(255))
    start_location_type: Mapped[Optional[str]] = mapped_column(String(50))
    end_location: Mapped[Optional[str]] = mapped_column(String(255))
    end_location_type: Mapped[Optional[str]] = mapped_column(String(50))
    summary: Mapped[Optional[str]] = mapped_column(Text)
    highlights: Mapped[Optional[List[str]]] = mapped_column(ARRAY(Text))
    distance_nm: Mapped[Optional[float]] = mapped_column(DECIMAL(10, 2))
    weather_conditions: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP, default=datetime.utcnow)

    # Relationships
    trip: Mapped["TripModel"] = relationship("TripModel", back_populates="days")

    __table_args__ = (
        Index("idx_days_trip_day", "trip_id", "day_number", unique=True),
    )

    def __repr__(self):
        return f"<Day(trip={self.trip_id}, day={self.day_number})>"


class POIModel(Base):
    """Point of Interest database model with PostGIS geography support."""
    __tablename__ = "poi"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # Location data
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    location = mapped_column(Geography(geometry_type="POINT", srid=4326), nullable=False)
    latitude: Mapped[float] = mapped_column(DECIMAL(10, 6), nullable=False)
    longitude: Mapped[float] = mapped_column(DECIMAL(10, 6), nullable=False)

    # Classification
    type: Mapped[Optional[str]] = mapped_column(String(50))  # waypoint, buoy, marina, etc.
    waypoint_type: Mapped[Optional[str]] = mapped_column(String(50))  # anchorage, mooring, dock, etc.
    is_route_waypoint: Mapped[bool] = mapped_column(Boolean, default=False)

    # Metadata
    notes: Mapped[Optional[str]] = mapped_column(Text)
    source_url: Mapped[Optional[str]] = mapped_column(Text)
    source_name: Mapped[Optional[str]] = mapped_column(String(100))
    author: Mapped[Optional[str]] = mapped_column(String(100))
    retrieved_at: Mapped[Optional[datetime]] = mapped_column(TIMESTAMP)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP, default=datetime.utcnow)

    # Relationships
    route_links: Mapped[List["RouteWaypointModel"]] = relationship("RouteWaypointModel", back_populates="poi", cascade="all, delete-orphan")

    __table_args__ = (
        Index("idx_poi_type", "type"),
    )

    def __repr__(self):
        return f"<POI(name={self.name}, type={self.type}, lat={self.latitude}, lon={self.longitude})>"


# Alias for backwards compatibility
WaypointModel = POIModel


class RouteModel(Base):
    """Route database model - represents a path connecting POIs."""
    __tablename__ = "routes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    trip_id: Mapped[Optional[str]] = mapped_column(String(100), ForeignKey("trips.id", ondelete="CASCADE"), nullable=True)
    day_number: Mapped[Optional[int]] = mapped_column(Integer)  # NULL for full-trip routes
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    distance_nm: Mapped[Optional[float]] = mapped_column(DECIMAL(10, 2))
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP, default=datetime.utcnow)

    # Relationships
    trip: Mapped[Optional["TripModel"]] = relationship("TripModel")
    poi_links: Mapped[List["RouteWaypointModel"]] = relationship(
        "RouteWaypointModel", back_populates="route", cascade="all, delete-orphan",
        order_by="RouteWaypointModel.sequence"
    )

    __table_args__ = (
        Index("idx_routes_trip", "trip_id"),
        Index("idx_routes_trip_day", "trip_id", "day_number"),
    )

    def __repr__(self):
        return f"<Route(id={self.id}, name={self.name})>"


class RouteWaypointModel(Base):
    """Association table linking routes to POIs with sequence order."""
    __tablename__ = "route_waypoints"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    route_id: Mapped[int] = mapped_column(Integer, ForeignKey("routes.id", ondelete="CASCADE"))
    poi_id: Mapped[int] = mapped_column(Integer, ForeignKey("poi.id", ondelete="CASCADE"))
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)

    # Relationships
    route: Mapped["RouteModel"] = relationship("RouteModel", back_populates="poi_links")
    poi: Mapped["POIModel"] = relationship("POIModel", back_populates="route_links")

    __table_args__ = (
        Index("idx_route_waypoints_route", "route_id"),
        Index("idx_route_waypoints_poi", "poi_id"),
    )
