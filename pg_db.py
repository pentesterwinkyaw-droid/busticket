from sqlmodel import SQLModel, Field, select
from sqlmodel.ext.asyncio.session import AsyncSession
from sqlalchemy.ext.asyncio import create_async_engine
from typing import Optional
from datetime import datetime, date
import os
from passlib.context import CryptContext

PWD_CTX = CryptContext(schemes=["bcrypt"], deprecated="auto")

DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql+asyncpg://busticket:change_me_strong_password@postgres:5432/busticket_db")

async_engine = create_async_engine(DATABASE_URL, echo=False)


class User(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    email: str = Field(index=True, nullable=False)
    first_name: str
    last_name: str
    phone: Optional[str] = None
    password_hash: str
    is_active: bool = True
    created_at: datetime = Field(default_factory=datetime.utcnow)


class Route(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    origin: str
    destination: str
    duration: Optional[str] = None
    price_base: float = 0.0
    transport_type: str = "bus"
    created_at: datetime = Field(default_factory=datetime.utcnow)


class Vehicle(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    company: Optional[str] = None
    vehicle_type: Optional[str] = None
    seat_layout: Optional[str] = None
    total_seats: Optional[int] = 0
    amenities: Optional[str] = None
    rating: Optional[float] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)


class Booking(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    booking_reference: str
    order_id: Optional[str] = None
    user_id: Optional[int] = None
    route_id: Optional[int] = None
    seats: Optional[str] = None
    passenger_details: Optional[str] = None
    date: Optional[date] = None
    total_price: Optional[float] = 0.0
    status: Optional[str] = "pending"
    created_at: datetime = Field(default_factory=datetime.utcnow)


class Payment(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    booking_id: Optional[int] = None
    user_id: Optional[int] = None
    amount: float = 0.0
    payment_method: Optional[str] = None
    status: Optional[str] = "completed"
    transaction_id: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)


class Affiliate(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: Optional[int] = None
    affiliate_code: Optional[str] = None
    company_name: Optional[str] = None
    website: Optional[str] = None
    description: Optional[str] = None
    monthly_sales: Optional[float] = 0.0
    marketing_channels: Optional[str] = None
    status: Optional[str] = "pending"
    created_at: datetime = Field(default_factory=datetime.utcnow)


class Invite(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    inviter_id: Optional[int] = None
    email: Optional[str] = None
    invite_code: Optional[str] = None
    status: Optional[str] = "sent"
    created_at: datetime = Field(default_factory=datetime.utcnow)


class Operator(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str
    email: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None
    license_number: Optional[str] = None
    commission_rate: float = 0.10
    is_active: bool = True
    total_buses: int = 0
    total_routes: int = 0
    total_bookings: int = 0
    revenue: float = 0.0
    rating: float = 0.0
    created_at: datetime = Field(default_factory=datetime.utcnow)


class Agent(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str
    email: Optional[str] = None
    phone: Optional[str] = None
    location: Optional[str] = None
    commission_rate: float = 0.05
    is_active: bool = True
    total_sales: int = 0
    revenue: float = 0.0
    commission_earned: float = 0.0
    rating: float = 0.0
    created_at: datetime = Field(default_factory=datetime.utcnow)


async def init_db():
    """Create database tables if they don't exist."""
    async with async_engine.begin() as conn:
        await conn.run_sync(SQLModel.metadata.create_all)


async def seed_sample_data():
    """Insert sample routes and vehicles if none exist."""
    async with AsyncSession(async_engine) as session:
        q = select(Route)
        result = await session.exec(q)
        routes = result.all()
        if not routes:
            sample_routes = [
                Route(origin="Phnom Penh", destination="Siem Reap", duration="5h 45m", price_base=15.0),
                Route(origin="Phnom Penh", destination="Sihanoukville", duration="4h 30m", price_base=12.0),
                Route(origin="Phnom Penh", destination="Kampot", duration="3h 15m", price_base=8.0),
            ]
            session.add_all(sample_routes)
            await session.commit()

        qv = select(Vehicle)
        vres = await session.exec(qv)
        vehicles = vres.all()
        if not vehicles:
            sample_vehicles = [
                Vehicle(company="Mekong Express", vehicle_type="VIP Bus", seat_layout="2-2", total_seats=44, amenities="WiFi,AC,USB"),
                Vehicle(company="Giant Ibis", vehicle_type="Sleeper Bus", seat_layout="2-1", total_seats=36, amenities="WiFi,AC"),
            ]
            session.add_all(sample_vehicles)
            await session.commit()


async def get_route_by_id(route_id: int):
    async with AsyncSession(async_engine) as session:
        q = select(Route).where(Route.id == route_id)
        result = await session.exec(q)
        return result.scalar_one_or_none()


async def list_routes(limit: int = 100):
    async with AsyncSession(async_engine) as session:
        q = select(Route).limit(limit)
        result = await session.exec(q)
        return result.all()


    async def create_operator(**data):
        op = Operator(**data)
        async with AsyncSession(async_engine) as session:
            session.add(op)
            await session.commit()
            await session.refresh(op)
            return op


    async def list_operators(limit: int = 100):
        async with AsyncSession(async_engine) as session:
            q = select(Operator).limit(limit)
            result = await session.exec(q)
            return result.all()


    async def get_operator_by_id(operator_id: int):
        async with AsyncSession(async_engine) as session:
            q = select(Operator).where(Operator.id == operator_id)
            result = await session.exec(q)
            return result.scalar_one_or_none()


    async def update_operator(operator_id: int, **fields):
        async with AsyncSession(async_engine) as session:
            q = select(Operator).where(Operator.id == operator_id)
            result = await session.exec(q)
            op = result.scalar_one_or_none()
            if not op:
                return None
            for k, v in fields.items():
                setattr(op, k, v)
            session.add(op)
            await session.commit()
            await session.refresh(op)
            return op


    async def create_agent(**data):
        ag = Agent(**data)
        async with AsyncSession(async_engine) as session:
            session.add(ag)
            await session.commit()
            await session.refresh(ag)
            return ag


    async def list_agents(limit: int = 100):
        async with AsyncSession(async_engine) as session:
            q = select(Agent).limit(limit)
            result = await session.exec(q)
            return result.all()


async def create_route(origin: str, destination: str, duration: Optional[str], price_base: float, transport_type: str = "bus"):
    route = Route(origin=origin, destination=destination, duration=duration, price_base=price_base, transport_type=transport_type)
    async with AsyncSession(async_engine) as session:
        session.add(route)
        await session.commit()
        await session.refresh(route)
        return route


async def update_route(route_id: int, **fields):
    async with AsyncSession(async_engine) as session:
        q = select(Route).where(Route.id == route_id)
        result = await session.exec(q)
        route = result.scalar_one_or_none()
        if not route:
            return None
        for k, v in fields.items():
            setattr(route, k, v)
        session.add(route)
        await session.commit()
        await session.refresh(route)
        return route


async def delete_route(route_id: int):
    async with AsyncSession(async_engine) as session:
        q = select(Route).where(Route.id == route_id)
        result = await session.exec(q)
        route = result.scalar_one_or_none()
        if not route:
            return False
        await session.delete(route)
        await session.commit()
        return True


async def list_vehicles(limit: int = 10):
    async with AsyncSession(async_engine) as session:
        q = select(Vehicle).limit(limit)
        result = await session.exec(q)
        return result.all()


async def create_vehicle(**data):
    vehicle = Vehicle(**data)
    async with AsyncSession(async_engine) as session:
        session.add(vehicle)
        await session.commit()
        await session.refresh(vehicle)
        return vehicle


async def update_vehicle(vehicle_id: int, **fields):
    async with AsyncSession(async_engine) as session:
        q = select(Vehicle).where(Vehicle.id == vehicle_id)
        result = await session.exec(q)
        vehicle = result.scalar_one_or_none()
        if not vehicle:
            return None
        for k, v in fields.items():
            setattr(vehicle, k, v)
        session.add(vehicle)
        await session.commit()
        await session.refresh(vehicle)
        return vehicle


async def delete_vehicle(vehicle_id: int):
    async with AsyncSession(async_engine) as session:
        q = select(Vehicle).where(Vehicle.id == vehicle_id)
        result = await session.exec(q)
        vehicle = result.scalar_one_or_none()
        if not vehicle:
            return False
        await session.delete(vehicle)
        await session.commit()
        return True


async def get_user_by_email(email: str):
    async with AsyncSession(async_engine) as session:
        q = select(User).where(User.email == email)
        result = await session.exec(q)
        return result.scalar_one_or_none()


async def get_user_by_id(user_id: int):
    async with AsyncSession(async_engine) as session:
        q = select(User).where(User.id == user_id)
        result = await session.exec(q)
        return result.scalar_one_or_none()


async def update_user(user_id: int, **fields):
    async with AsyncSession(async_engine) as session:
        q = select(User).where(User.id == user_id)
        result = await session.exec(q)
        user = result.scalar_one_or_none()
        if not user:
            return None
        for k, v in fields.items():
            if hasattr(user, k):
                setattr(user, k, v)
        session.add(user)
        await session.commit()
        await session.refresh(user)
        return user


async def change_user_password(user_id: int, new_password: str):
    pwd = PWD_CTX.hash(new_password)
    async with AsyncSession(async_engine) as session:
        q = select(User).where(User.id == user_id)
        result = await session.exec(q)
        user = result.scalar_one_or_none()
        if not user:
            return None
        user.password_hash = pwd
        session.add(user)
        await session.commit()
        await session.refresh(user)
        return user


async def create_user(email: str, first_name: str, last_name: str, phone: Optional[str], password: str):
    pwd = PWD_CTX.hash(password)
    user = User(email=email, first_name=first_name, last_name=last_name, phone=phone, password_hash=pwd)
    async with AsyncSession(async_engine) as session:
        session.add(user)
        await session.commit()
        await session.refresh(user)
        return user


async def verify_user(email: str, password: str):
    user = await get_user_by_email(email)
    if not user:
        return None
    if not PWD_CTX.verify(password, user.password_hash):
        return None
    return user


async def search_routes_pg(origin: str, destination: str, transport_type: str, limit: int = 100):
    async with AsyncSession(async_engine) as session:
        q = select(Route).where(
            Route.origin.ilike(f"%{origin}%"),
            Route.destination.ilike(f"%{destination}%"),
            Route.transport_type == transport_type
        ).limit(limit)
        result = await session.exec(q)
        return result.all()


async def create_booking_pg(booking_ref: str, order_id: str, user_id: int, route_id: int, seats: str, passenger_details: str, date_obj, total_price: float):
    booking = Booking(booking_reference=booking_ref, order_id=order_id, user_id=user_id, route_id=route_id, seats=seats, passenger_details=passenger_details, date=date_obj, total_price=total_price)
    async with AsyncSession(async_engine) as session:
        session.add(booking)
        await session.commit()
        await session.refresh(booking)
        return booking


async def get_booking_by_id_pg(booking_id: int):
    async with AsyncSession(async_engine) as session:
        q = select(Booking).where(Booking.id == booking_id)
        result = await session.exec(q)
        return result.scalar_one_or_none()


async def list_bookings_by_user(user_id: int, limit: int = 100):
    async with AsyncSession(async_engine) as session:
        q = select(Booking).where(Booking.user_id == user_id).limit(limit)
        result = await session.exec(q)
        return result.all()


async def bookings_conflict(route_id: int, date_obj, seats_list: list):
    """Return True if any seat in seats_list is already booked for route_id and date_obj."""
    async with AsyncSession(async_engine) as session:
        q = select(Booking).where(Booking.route_id == route_id, Booking.date == date_obj)
        result = await session.exec(q)
        bookings = result.all()
        import json
        for b in bookings:
            try:
                existing = json.loads(b.seats) if b.seats else []
            except Exception:
                existing = []
            for s in seats_list:
                if s in existing:
                    return True
    return False


async def get_bookings_by_route_and_date(route_id: int, date_obj):
    async with AsyncSession(async_engine) as session:
        q = select(Booking).where(Booking.route_id == route_id, Booking.date == date_obj)
        result = await session.exec(q)
        return result.all()


async def create_payment(booking_id: int, user_id: int, amount: float, payment_method: str, status: str = "completed", transaction_id: Optional[str] = None):
    payment = Payment(booking_id=booking_id, user_id=user_id, amount=amount, payment_method=payment_method, status=status, transaction_id=transaction_id)
    async with AsyncSession(async_engine) as session:
        session.add(payment)
        await session.commit()
        await session.refresh(payment)
        return payment


async def update_booking_status(booking_id: int, status: str, payment_method: Optional[str] = None):
    async with AsyncSession(async_engine) as session:
        q = select(Booking).where(Booking.id == booking_id)
        result = await session.exec(q)
        booking = result.scalar_one_or_none()
        if not booking:
            return None
        booking.status = status
        session.add(booking)
        await session.commit()
        await session.refresh(booking)
        return booking


async def count_users():
    async with AsyncSession(async_engine) as session:
        q = select(User)
        result = await session.exec(q)
        return len(result.all())


async def count_bookings():
    async with AsyncSession(async_engine) as session:
        q = select(Booking)
        result = await session.exec(q)
        return len(result.all())


async def total_revenue():
    async with AsyncSession(async_engine) as session:
        q = select(Payment)
        result = await session.exec(q)
        payments = result.all()
        return sum([p.amount for p in payments])


async def total_routes():
    async with AsyncSession(async_engine) as session:
        q = select(Route)
        result = await session.exec(q)
        return len(result.all())


async def total_buses():
    async with AsyncSession(async_engine) as session:
        q = select(Vehicle)
        result = await session.exec(q)
        return len(result.all())


async def create_affiliate(user_id: int, company_name: str, website: str, description: str, monthly_sales: float, marketing_channels: str):
    code = f"BMB{str(user_id)[-6:].zfill(6)}"
    aff = Affiliate(user_id=user_id, affiliate_code=code, company_name=company_name, website=website, description=description, monthly_sales=monthly_sales, marketing_channels=marketing_channels)
    async with AsyncSession(async_engine) as session:
        session.add(aff)
        await session.commit()
        await session.refresh(aff)
        return aff


async def get_affiliate_by_user(user_id: int):
    async with AsyncSession(async_engine) as session:
        q = select(Affiliate).where(Affiliate.user_id == user_id)
        result = await session.exec(q)
        return result.scalar_one_or_none()


async def create_invite(inviter_id: int, email: str, invite_code: str):
    inv = Invite(inviter_id=inviter_id, email=email, invite_code=invite_code)
    async with AsyncSession(async_engine) as session:
        session.add(inv)
        await session.commit()
        await session.refresh(inv)
        return inv
