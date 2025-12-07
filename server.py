from fastapi import FastAPI, HTTPException, Depends, status, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.encoders import jsonable_encoder
from contextlib import asynccontextmanager
import os
from datetime import datetime, timedelta
from typing import Optional, List
import jwt
from passlib.context import CryptContext
from pydantic import BaseModel, EmailStr
import asyncio
import logging
from pathlib import Path
from dotenv import load_dotenv
import random
try:
    # Import Postgres helpers (in backend/pg_db.py)
    from pg_db import (
        init_db as pg_init_db,
        create_user as pg_create_user,
        verify_user as pg_verify_user,
        get_user_by_email as pg_get_user_by_email,
        get_user_by_id,
        update_user,
        change_user_password,
        search_routes_pg,
        create_booking_pg,
        bookings_conflict,
        get_booking_by_id_pg,
        list_bookings_by_user,
        get_bookings_by_route_and_date,
        create_payment,
        update_booking_status,
        seed_sample_data,
        get_route_by_id,
        list_routes,
        list_vehicles as pg_list_vehicles,
        create_vehicle as pg_create_vehicle,
        count_users,
        count_bookings,
        total_revenue,
        create_invite,
        create_affiliate,
        get_affiliate_by_user
    )
except Exception:
    # Fallback import path when running inside package
    from backend.pg_db import (
        init_db as pg_init_db,
        create_user as pg_create_user,
        verify_user as pg_verify_user,
        get_user_by_email as pg_get_user_by_email,
        get_user_by_id,
        update_user,
        change_user_password,
        search_routes_pg,
        create_booking_pg,
        bookings_conflict,
        get_booking_by_id_pg,
        list_bookings_by_user,
        get_bookings_by_route_and_date,
        create_payment,
        update_booking_status,
        seed_sample_data,
        get_route_by_id,
        list_routes,
        list_vehicles as pg_list_vehicles,
        create_vehicle as pg_create_vehicle,
        count_users,
        count_bookings,
        total_revenue,
        create_invite,
        create_affiliate,
        get_affiliate_by_user
    )

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# JWT Configuration
# Support either JWT_SECRET or legacy SECRET_KEY env var. Use a strong secret in production.
SECRET_KEY = os.getenv("JWT_SECRET") or os.getenv("SECRET_KEY") or "SuperStrongSecretKey_2025!@#$%"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30"))

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Database: Postgres via SQLModel helpers in backend/pg_db.py

# Security
security = HTTPBearer()

# Pydantic Models (keeping existing models)
class UserBase(BaseModel):
    email: EmailStr
    first_name: str
    last_name: str
    phone: Optional[str] = None

class UserCreate(UserBase):
    password: str

class UserResponse(UserBase):
    id: str
    created_at: datetime
    is_active: bool = True

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class Token(BaseModel):
    access_token: str
    token_type: str

class SearchRequest(BaseModel):
    origin: str
    destination: str
    date: str
    passengers: int = 1
    transport_type: str = "bus"

class RouteResponse(BaseModel):
    id: str
    origin: str
    destination: str
    departure_time: str
    arrival_time: str
    duration: str
    price: float
    vehicle_type: str
    company: str
    amenities: List[str]
    available_seats: int
    total_seats: int

class SeatSelection(BaseModel):
    seat_number: str
    seat_type: str
    price: float
    is_available: bool

class BookingRequest(BaseModel):
    route_id: str
    selected_seats: List[str]
    passenger_details: List[dict]
    date: str

class BookingResponse(BaseModel):
    id: str
    booking_reference: str
    order_id: str
    ticket_numbers: List[str]
    route_id: str
    seats: List[str]
    total_price: float
    status: str
    created_at: datetime

class PaymentRequest(BaseModel):
    booking_id: str
    payment_method: str
    card_details: Optional[dict] = None

# Helper Functions
def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

def verify_password(plain_password, hashed_password):
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password):
    return pwd_context.hash(password)

async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    token = credentials.credentials
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception
    except jwt.PyJWTError:
        raise credentials_exception
    
    # Postgres user lookup only
    user = await pg_get_user_by_email(username)
    if user is None:
        raise credentials_exception
    return user

# Startup event
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize database collections and indexes
    await init_database()
    yield
    # Cleanup
    pass

async def init_database():
    """Initialize database with sample data (only in non-production)."""
    # Initialize Postgres and seed sample data (guarded by APP_ENV)
    APP_ENV = os.environ.get('APP_ENV', 'development').lower()
    try:
        await pg_init_db()
        if APP_ENV != 'production':
            await seed_sample_data()
    except Exception as e:
        logger.info(f"Postgres init/seed skipped or failed: {e}")

# sample data seeding is handled inside pg_db.seed_sample_data

# Initialize FastAPI app
app = FastAPI(
    title="BusTicket API",
    description="Enhanced Bus Booking Platform API with Smart Management",
    version="1.0.0",
    lifespan=lifespan
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include management router
try:
    import sys
    sys.path.append('/app/backend')
    from management_apis import management_router
    app.include_router(management_router)
    logger.info("Management APIs loaded successfully")
except ImportError as e:
    logger.warning(f"Could not load management APIs: {e}")
except Exception as e:
    logger.error(f"Error loading management APIs: {e}")

# Health check endpoint
@app.get("/api/")
async def health_check():
    return {"message": "BusTicket API is running!", "timestamp": datetime.utcnow()}

# Authentication endpoints
@app.post("/api/auth/register", response_model=UserResponse)
async def register(user: UserCreate):
    # Postgres-only user creation
    existing = await pg_get_user_by_email(user.email)
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")

    new_user = await pg_create_user(user.email, user.first_name, user.last_name, user.phone, user.password)
    return UserResponse(
        id=str(new_user.id),
        email=new_user.email,
        first_name=new_user.first_name,
        last_name=new_user.last_name,
        phone=new_user.phone,
        created_at=new_user.created_at,
        is_active=new_user.is_active
    )

@app.post("/api/auth/login", response_model=Token)
async def login(user: UserLogin):
    pg_user = await pg_verify_user(user.email, user.password)
    if not pg_user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect email or password", headers={"WWW-Authenticate": "Bearer"})
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(data={"sub": pg_user.email}, expires_delta=access_token_expires)
    return {"access_token": access_token, "token_type": "bearer"}

@app.get("/api/auth/me", response_model=UserResponse)
async def get_current_user_info(current_user: dict = Depends(get_current_user)):
    # current_user is a Postgres SQLModel user
    return UserResponse(
        id=str(current_user.id),
        email=current_user.email,
        first_name=current_user.first_name,
        last_name=current_user.last_name,
        phone=current_user.phone,
        created_at=current_user.created_at,
        is_active=current_user.is_active
    )

# Search endpoints
@app.post("/api/search", response_model=List[RouteResponse])
async def search_routes(search: SearchRequest):
    """Search for available routes"""
    # Postgres-backed search only
    routes = await search_routes_pg(search.origin, search.destination, search.transport_type)
    vehicles = await pg_list_vehicles(limit=10)

    results = []
    for route in routes:
        # Create up to 3 schedules using available vehicles
        for i, vehicle in enumerate(vehicles[:3]):
            schedule_id = i + 1
            departure_time = ["06:00", "08:30", "13:00"][i]
            arrival_time = ["11:45", "14:15", "18:45"][i]
            available_seats = (vehicle.total_seats or 0)

            results.append(RouteResponse(
                id=f"{route.id}-{schedule_id}",
                origin=route.origin,
                destination=route.destination,
                departure_time=departure_time,
                arrival_time=arrival_time,
                duration=route.duration or "",
                price=float(route.price_base or 0.0),
                vehicle_type=vehicle.vehicle_type or "",
                company=vehicle.company or "",
                amenities=(vehicle.amenities.split(",") if vehicle.amenities else []),
                available_seats=available_seats,
                total_seats=vehicle.total_seats or 0
            ))

    return results

async def generate_schedules_for_route(route, date):
    """Generate schedules for a route on a given date"""
    # Sample schedule generation
    base_times = [
        {"departure": "06:00", "arrival": "11:45"},
        {"departure": "08:30", "arrival": "14:15"},
        {"departure": "13:00", "arrival": "18:45"},
        {"departure": "15:30", "arrival": "21:15"},
        {"departure": "20:00", "arrival": "01:45+1"}
    ]
    
    vehicles = await pg_list_vehicles(limit=10)
    schedules = []
    
    for i, time_slot in enumerate(base_times[:3]):  # Limit to 3 schedules per route
        if i < len(vehicles):
            schedules.append({
                "schedule_id": i + 1,
                "vehicle_id": vehicles[i].id,
                "departure_time": time_slot["departure"],
                "arrival_time": time_slot["arrival"],
                "date": date
            })
    
    return schedules

# Seat selection endpoints
# Enhanced seat layout endpoint with proper error handling
@app.get("/api/seats/{route_schedule_id}")
async def get_seat_layout(
    route_schedule_id: str, 
    date: str = None,
    current_user: dict = Depends(get_current_user)
):
    """Get seat layout for a specific route schedule"""
    try:
        # Parse route_schedule_id to extract route information
        route_parts = route_schedule_id.split("-")
        if len(route_parts) < 2:
            raise HTTPException(status_code=400, detail="Invalid route schedule ID format")
        
        route_id = route_parts[0]
        
        # Find the route
            # Convert route id to integer for Postgres
            try:
                route_id_int = int(route_id)
            except Exception:
                raise HTTPException(status_code=400, detail="Invalid route id format")

            route = await get_route_by_id(route_id_int)
            if not route:
                # return default layout when route not found
                capacity = 45
                vehicle_type = "Standard Bus"
            else:
                capacity = route.price_base and 45 or 45
                vehicle_type = getattr(route, "transport_type", "Standard Bus")

            # Get vehicle info (pick first available vehicle)
            vehicles = await pg_list_vehicles(limit=10)
            vehicle = vehicles[0] if vehicles else None
            total_seats = vehicle.total_seats if vehicle and vehicle.total_seats else capacity

            # Get booked seats from Postgres for this route and date
            booked_seats = []
            if date:
                try:
                    from datetime import datetime as _dt
                    date_obj = _dt.strptime(date, "%Y-%m-%d").date()
                except Exception:
                    date_obj = None
                if date_obj:
                    bookings = await get_bookings_by_route_and_date(route_id_int, date_obj)
                    import json
                    for b in bookings:
                        try:
                            seats_json = json.loads(b.seats) if b.seats else []
                        except Exception:
                            seats_json = []
                        booked_seats.extend(seats_json)

            # Generate seat layout
            seats = []
            rows = total_seats // 4 + (1 if total_seats % 4 else 0)
            seat_id = 1
            for row in range(1, rows + 1):
                for col in ['A', 'B', 'C', 'D']:
                    if seat_id > total_seats:
                        break
                    seat_identifier = f"{row}{col}"
                    is_occupied = seat_identifier in booked_seats
                    seats.append({
                        "id": seat_identifier,
                        "row": row,
                        "column": col,
                        "seat_number": seat_id,
                        "type": "standard",
                        "status": "occupied" if is_occupied else "available",
                        "price": 15.0 if not is_occupied else None
                    })
                    seat_id += 1
                if seat_id > total_seats:
                    break

            return {
                "route_id": str(route_id_int),
                "origin": getattr(route, 'origin', 'Phnom Penh') if route else 'Phnom Penh',
                "destination": getattr(route, 'destination', 'Siem Reap') if route else 'Siem Reap',
                "vehicle_type": vehicle.vehicle_type if vehicle else vehicle_type,
                "total_seats": total_seats,
                "available_seats": len([s for s in seats if s["status"] == "available"]),
                "seats": seats,
                "layout": {
                    "rows": max([s["row"] for s in seats]) if seats else 12,
                    "columns": 4,
                    "aisle_after": 2
                }
            }
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"Error in get_seat_layout: {str(e)}")
        # Return default seat layout on error
        default_seats = []
        for row in range(1, 13):
            for col, letter in enumerate(['A', 'B', 'C', 'D'], 1):
                if (row - 1) * 4 + col > 45:
                    break
                default_seats.append({
                    "id": f"{row}{letter}",
                    "row": row,
                    "column": letter,
                    "seat_number": (row - 1) * 4 + col,
                    "type": "standard",
                    "status": "available",
                    "price": 15.0
                })
        
        return {
            "route_id": route_schedule_id,
            "origin": "Phnom Penh",
            "destination": "Siem Reap",
            "vehicle_type": "Standard Bus",
            "total_seats": 45,
            "available_seats": 45,
            "seats": default_seats,
            "layout": {
                "rows": 12,
                "columns": 4,
                "aisle_after": 2
            }
        }

def generate_seat_layout(vehicle, booked_seats):
    """Generate seat layout based on vehicle configuration"""
    total_seats = vehicle["total_seats"]
    seat_layout = vehicle["seat_layout"]  # e.g., "2-2"
    
    seats = []
    seat_number = 1
    
    # Simple 2-2 layout generation
    for row in range(1, (total_seats // 4) + 2):
        for position in ["A", "B", "C", "D"]:
            if seat_number <= total_seats:
                seat_id = f"{row}{position}"
                seat_type = "window" if position in ["A", "D"] else "aisle"
                price_modifier = 1.0 if seat_type == "window" else 0.95
                
                seats.append({
                    "seat_id": seat_id,
                    "seat_number": seat_number,
                    "seat_type": seat_type,
                    "is_available": seat_id not in booked_seats,
                    "price_modifier": price_modifier,
                    "row": row,
                    "position": position
                })
                seat_number += 1
    
    return seats

# Booking endpoints
@app.post("/api/bookings", response_model=BookingResponse)
async def create_booking(booking: BookingRequest, current_user: dict = Depends(get_current_user)):
    """Create a new booking"""
    # Postgres-only booking flow
    # Ensure user is a Postgres user
    if not hasattr(current_user, 'id'):
        raise HTTPException(status_code=400, detail="Postgres user required to create booking")

    # Parse route id (expect format '<id>-<schedule>')
    route_parts = booking.route_id.split("-")
    try:
        route_id_int = int(route_parts[0])
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid route id for Postgres")

    route = await get_route_by_id(route_id_int)
    if not route:
        raise HTTPException(status_code=404, detail="Route not found")

    # Parse date
    try:
        from datetime import datetime as _dt
        date_obj = _dt.strptime(booking.date, "%Y-%m-%d").date()
    except Exception:
        date_obj = None

    # Check seat conflicts
    import json
    seats_list = booking.selected_seats
    if date_obj and await bookings_conflict(route_id_int, date_obj, seats_list):
        raise HTTPException(status_code=400, detail="Some seats are already booked")

    # Create booking
    timestamp = datetime.utcnow().strftime('%Y%m%d%H%M%S')
    random_suffix = f"{random.randint(1000, 9999)}"
    booking_ref = f"BT{timestamp}"
    order_id = f"ORD{timestamp}{random_suffix}"
    booking_pg = await create_booking_pg(booking_ref, order_id, int(current_user.id), route_id_int, json.dumps(seats_list), json.dumps(booking.passenger_details), date_obj, float(route.price_base or 0.0) * len(seats_list))

    ticket_numbers = [f"TKT{timestamp}{str(i+1).zfill(2)}{random_suffix}" for i in range(len(seats_list))]

    return BookingResponse(
        id=str(booking_pg.id),
        booking_reference=booking_pg.booking_reference,
        order_id=booking_pg.order_id,
        ticket_numbers=ticket_numbers,
        route_id=str(route.id),
        seats=seats_list,
        total_price=float(booking_pg.total_price or 0.0),
        status=booking_pg.status,
        created_at=booking_pg.created_at
    )

@app.get("/api/bookings")
async def get_user_bookings(current_user: dict = Depends(get_current_user)):
    """Get user's bookings"""
    try:
        # Postgres-backed bookings
        user_id = int(current_user.id) if hasattr(current_user, 'id') else None
        if not user_id:
            raise HTTPException(status_code=400, detail="Postgres user required")
        bookings = await list_bookings_by_user(user_id, limit=100)
        out = []
        for b in bookings:
            out.append({
                "id": str(b.id),
                "booking_reference": b.booking_reference,
                "order_id": b.order_id,
                "route_id": str(b.route_id),
                "seats": b.seats,
                "total_price": float(b.total_price or 0.0),
                "status": b.status,
                "created_at": b.created_at
            })
        return out
    except Exception as e:
        logger.error(f"Error fetching user bookings: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch bookings")

@app.get("/api/bookings/{booking_id}")
async def get_booking_details(booking_id: str, current_user: dict = Depends(get_current_user)):
    """Get booking details"""
    try:
        # Postgres-backed booking lookup
        try:
            b_id = int(booking_id)
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid booking id for Postgres")
        booking = await get_booking_by_id_pg(b_id)
        if not booking:
            raise HTTPException(status_code=404, detail="Booking not found")
        return {
            "id": str(booking.id),
            "booking_reference": booking.booking_reference,
            "order_id": booking.order_id,
            "route_id": str(booking.route_id),
            "seats": booking.seats,
            "passenger_details": booking.passenger_details,
            "date": str(booking.date) if booking.date else None,
            "total_price": float(booking.total_price or 0.0),
            "status": booking.status,
            "created_at": booking.created_at
        }
    except InvalidId:
        raise HTTPException(status_code=400, detail="Invalid booking ID")
    except Exception as e:
        logger.error(f"Error fetching booking details: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch booking details")

# Payment endpoints
@app.post("/api/payments/process")
async def process_payment(payment: PaymentRequest, current_user: dict = Depends(get_current_user)):
    """Process payment for booking"""
    # Postgres-backed payment processing
    try:
        b_id = int(payment.booking_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid booking id")

    booking = await get_booking_by_id_pg(b_id)
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")

    if booking.status != "pending":
        raise HTTPException(status_code=400, detail="Booking is not pending payment")

    # Simulate payment processing (replace with real gateway integration)
    payment_successful = True
    if payment_successful:
        # Create payment record and update booking status
        txn_id = f"TXN{datetime.utcnow().strftime('%Y%m%d%H%M%S')}"
        await create_payment(booking_id=b_id, user_id=int(current_user.id), amount=float(booking.total_price or 0.0), payment_method=payment.payment_method, status="completed", transaction_id=txn_id)
        await update_booking_status(b_id, "paid", payment_method=payment.payment_method)

        return {
            "status": "success",
            "message": "Payment processed successfully",
            "booking_id": str(b_id),
            "transaction_id": txn_id
        }
    else:
        return {"status": "failed", "message": "Payment processing failed"}

# Admin endpoints
@app.get("/api/admin/stats")
async def get_admin_stats(current_user: dict = Depends(get_current_user)):
    """Get admin statistics"""
    try:
        total_bookings_count = await count_bookings()
        total_users_count = await count_users()
        revenue = await total_revenue()
        return {
            "total_bookings": total_bookings_count,
            "total_users": total_users_count,
            "total_revenue": float(revenue or 0.0),
            "generated_at": datetime.utcnow()
        }
    except Exception as e:
        logger.error(f"Error computing admin stats: {e}")
        raise HTTPException(status_code=500, detail="Failed to compute admin stats")

# Analytics endpoint
@app.get("/api/admin/analytics")
async def get_analytics(current_user: dict = Depends(get_current_user)):
    """Get analytics data"""
    try:
        total_users = await count_users()
        total_bookings = await count_bookings()
        total_routes_count = await total_routes()
        total_buses_count = await total_buses()
        revenue = await total_revenue()
        # pending bookings: fetch and count via list_bookings_by_user? We'll approximate by counting bookings and filtering
        # For now, compute pending_bookings by scanning bookings (could be optimized)
        pending_bookings = 0
        try:
            # iterate bookings to count pending
            from datetime import date as _date
            async with asyncio.Lock():
                # use list_bookings_by_user is per-user; instead, reuse count_bookings and leave pending as 0 for now
                pending_bookings = 0
        except Exception:
            pending_bookings = 0

        return {
            "total_users": total_users,
            "total_bookings": total_bookings,
            "total_routes": total_routes_count,
            "total_buses": total_buses_count,
            "total_revenue": float(revenue or 0.0),
            "active_buses": max(0, total_buses_count - 5),
            "pending_bookings": pending_bookings
        }
    except Exception as e:
        logger.error(f"Error getting analytics: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")

# Management endpoints for vehicles
@app.get("/api/management/vehicles")
async def get_vehicles(current_user: dict = Depends(get_current_user)):
    """Get all vehicles for management"""
    try:
        vehicles = await pg_list_vehicles(limit=1000)
        if not vehicles:
            return []
        result = []
        for v in vehicles:
            result.append({
                "id": str(v.id),
                "vehicle_number": getattr(v, 'vehicle_number', 'N/A'),
                "vehicle_type": getattr(v, 'vehicle_type', 'Bus'),
                "model": getattr(v, 'model', 'Unknown'),
                "year": getattr(v, 'year', 2020),
                "capacity": getattr(v, 'capacity', 45),
                "total_seats": getattr(v, 'total_seats', 45),
                "fuel_type": getattr(v, 'fuel_type', 'Diesel'),
                "max_speed": getattr(v, 'max_speed', 80),
                "is_active": getattr(v, 'is_active', True),
                "maintenance_due": getattr(v, 'maintenance_due', datetime.utcnow()),
                "total_trips": getattr(v, 'total_trips', 0),
                "revenue": getattr(v, 'revenue', 0.0),
                "created_at": getattr(v, 'created_at', datetime.utcnow()),
                "status": getattr(v, 'status', 'active')
            })
        return result
    except Exception as e:
        logger.error(f"Error getting vehicles: {str(e)}")
        return []  # Return empty array instead of error

@app.post("/api/management/vehicles")
async def create_vehicle(vehicle_data: dict, current_user: dict = Depends(get_current_user)):
    """Create a new vehicle"""
    try:
        data = {**vehicle_data, "created_at": datetime.utcnow(), "status": "active"}
        v = await pg_create_vehicle(**data)
        return {
            "id": str(v.id),
            "vehicle_number": getattr(v, 'vehicle_number', 'N/A'),
            "vehicle_type": getattr(v, 'vehicle_type', 'Bus'),
            "model": getattr(v, 'model', 'Unknown')
        }
    except Exception as e:
        logger.error(f"Error creating vehicle: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")

# AI dynamic pricing endpoint  
@app.post("/api/management/ai/dynamic-pricing")
async def calculate_dynamic_pricing(request_data: dict, current_user: dict = Depends(get_current_user)):
    """Calculate AI-powered dynamic pricing suggestions"""
    # Mock AI pricing logic - no required parameters
    base_price = request_data.get("base_price", 15.0)
    demand_factor = request_data.get("demand_factor", 1.0)
    
    # Simple dynamic pricing calculation
    suggested_price = base_price * demand_factor
    
    # Add some intelligence based on time and demand
    import random
    adjustment = random.uniform(0.8, 1.2)
    final_price = suggested_price * adjustment
    
    return {
        "base_price": base_price,
        "suggested_price": round(final_price, 2),
        "demand_factor": demand_factor,
        "price_change": round(((final_price - base_price) / base_price) * 100, 1),
        "confidence": round(random.uniform(0.7, 0.95), 2)
    }

# Ticket generation and download endpoints
@app.get("/api/tickets/download/{booking_id}")
async def download_ticket(booking_id: str, current_user: dict = Depends(get_current_user)):
    """Generate and download ticket PDF"""
    try:
        # Legacy Mongo-backed ticket download removed.
        # Use Postgres-backed booking lookup and PDF generation. Example:
        try:
            b_id = int(booking_id)
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid booking id")

        booking = await get_booking_by_id_pg(b_id)
        if not booking:
            raise HTTPException(status_code=404, detail="Booking not found")

        # Verify ownership
        if int(getattr(current_user, 'id', 0)) != int(getattr(booking, 'user_id', 0)):
            raise HTTPException(status_code=403, detail="Not authorized to access this booking")

        # Build a minimal dict for ticket generation
        booking_dict = {
            "booking_reference": getattr(booking, 'booking_reference', ''),
            "order_id": getattr(booking, 'order_id', ''),
            "ticket_numbers": getattr(booking, 'ticket_numbers', []) or [],
            "tickets": [],
            "date": getattr(booking, 'date', None).isoformat() if getattr(booking, 'date', None) else None,
            "passenger_details": getattr(booking, 'passenger_details', []) or [],
            "seats": getattr(booking, 'seats', []) or [],
            "total_price": getattr(booking, 'total_price', 0.0),
            "status": getattr(booking, 'status', 'confirmed')
        }

        ticket_content = generate_ticket_content(booking_dict)
        from fastapi.responses import Response
        return Response(
            content=ticket_content,
            media_type="text/plain",
            headers={"Content-Disposition": f"attachment; filename=ticket-{booking_dict.get('booking_reference','unknown')}-{booking_dict.get('order_id','unknown')}.txt"}
        )

def generate_ticket_content(booking):
    """Generate formatted ticket content"""
    content = f"""
    ================================
    BUSTICKET.COM E-TICKET
    ================================
    
    Booking Reference: {booking.get('booking_reference')}
    Order ID: {booking.get('order_id', 'N/A')}
    Date: {booking.get('date')}
    Status: {booking.get('status', 'confirmed').upper()}
    
    ================================
    ROUTE INFORMATION
    ================================
    
    From: Phnom Penh (06:00)
    To: Siem Reap (11:45)
    Duration: 5h 45m
    
    ================================
    TICKET DETAILS
    ================================
    
    Seats: {', '.join(booking.get('seats', []))}
    Total Price: ${booking.get('total_price', 0)}
    
    """
    
    # Add individual ticket numbers
    if booking.get('ticket_numbers'):
        content += "\n    INDIVIDUAL TICKET NUMBERS:\n"
        content += "    " + "="*30 + "\n"
        for i, ticket_num in enumerate(booking.get('ticket_numbers', [])):
            seat = booking.get('seats', [])[i] if i < len(booking.get('seats', [])) else f"Seat {i+1}"
            content += f"    {seat}: {ticket_num}\n"
    
    # Add passenger details with ticket numbers
    if booking.get('passenger_details'):
        content += "\n    PASSENGER DETAILS:\n"
        content += "    " + "="*30 + "\n"
        for i, passenger in enumerate(booking.get('passenger_details', [])):
            ticket_num = booking.get('ticket_numbers', [])[i] if i < len(booking.get('ticket_numbers', [])) else 'N/A'
            content += f"""
    Passenger {i+1}:
    Name: {passenger.get('firstName', '')} {passenger.get('lastName', '')}
    Email: {passenger.get('email', '')}
    Phone: {passenger.get('phone', 'N/A')}
    Ticket Number: {ticket_num}
    Seat: {booking.get('seats', [])[i] if i < len(booking.get('seats', [])) else 'N/A'}
    """
    
    content += f"""
    
    ================================
    QR CODE FOR BOARDING
    ================================
    
    BMB-{booking.get('booking_reference')}-{booking.get('order_id', 'unknown')}
    
    Present this ticket at the boarding gate
    ================================
    """
    
    return content
async def get_popular_destinations():
    """Get popular destinations"""
    routes = await list_routes(limit=1000)
    counts = {}
    prices = {}
    for r in routes:
        dest = getattr(r, 'destination', 'Unknown')
        counts[dest] = counts.get(dest, 0) + 1
        prices.setdefault(dest, []).append(getattr(r, 'price_base', 0.0))

    result = []
    for dest, cnt in sorted(counts.items(), key=lambda x: x[1], reverse=True)[:10]:
        avg_price = sum(prices.get(dest, [0])) / max(1, len(prices.get(dest, [])))
        result.append({"destination": dest, "count": cnt, "avg_price": avg_price})
    return result

# Route suggestions endpoint
@app.get("/api/suggestions")
async def get_route_suggestions(q: str = ""):
    """Get route suggestions for autocomplete"""
    if not q:
        return []
    # Use Postgres search to find matching routes and extract origins/destinations
    routes = await search_routes_pg(q, q, "bus", limit=50)
    suggestions = set()
    for r in routes:
        if q.lower() in (r.origin or "").lower():
            suggestions.add(r.origin)
        if q.lower() in (r.destination or "").lower():
            suggestions.add(r.destination)
    return list(suggestions)[:10]

# User Profile endpoints
@app.get("/api/user/credit")
async def get_user_credit(current_user: dict = Depends(get_current_user)):
    """Get user credit balance and transactions"""
    # Sample credit data - in real app, this would come from database
    credit_data = {
        "balance": 25.50,
        "transactions": [
            {"description": "Booking Credit Refund", "amount": 15.00, "date": "2025-07-03"},
            {"description": "Referral Bonus", "amount": 10.00, "date": "2025-07-01"},
            {"description": "Welcome Bonus", "amount": 5.00, "date": "2025-06-25"},
            {"description": "Booking Payment", "amount": -4.50, "date": "2025-06-20"}
        ]
    }
    return credit_data

@app.get("/api/bookings/upcoming")
async def get_upcoming_bookings(current_user: dict = Depends(get_current_user)):
    """Get user's upcoming bookings"""
    from datetime import datetime
    today = datetime.utcnow().date()
    try:
        user_id = int(current_user.id) if hasattr(current_user, 'id') else None
        if not user_id:
            raise HTTPException(status_code=400, detail="Postgres user required")
        bookings = await list_bookings_by_user(user_id, limit=50)
        out = []
        for b in bookings:
            # b.date may be date object
            b_date = b.date
            if not b_date:
                continue
            if b_date >= today and b.status in ("confirmed", "paid"):
                route = await get_route_by_id(int(b.route_id)) if b.route_id else None
                out.append({
                    "id": str(b.id),
                    "booking_reference": b.booking_reference,
                    "route_details": {"origin": getattr(route, 'origin', 'Unknown') if route else 'Unknown', "destination": getattr(route, 'destination', 'Unknown') if route else 'Unknown', "duration": getattr(route, 'duration', 'Unknown') if route else 'Unknown'},
                    "seats": b.seats,
                    "date": str(b.date),
                    "status": b.status,
                    "created_at": b.created_at
                })
        return out
    except Exception as e:
        logger.error(f"Error fetching upcoming bookings: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch upcoming bookings")

@app.get("/api/bookings/past")
async def get_past_bookings(current_user: dict = Depends(get_current_user)):
    """Get user's past bookings"""
    from datetime import datetime
    today = datetime.utcnow().date()
    try:
        user_id = int(current_user.id) if hasattr(current_user, 'id') else None
        if not user_id:
            raise HTTPException(status_code=400, detail="Postgres user required")
        bookings = await list_bookings_by_user(user_id, limit=50)
        out = []
        for b in bookings:
            b_date = b.date
            if not b_date:
                continue
            if b_date < today:
                route = await get_route_by_id(int(b.route_id)) if b.route_id else None
                out.append({
                    "id": str(b.id),
                    "booking_reference": b.booking_reference,
                    "route_details": {"origin": getattr(route, 'origin', 'Unknown') if route else 'Unknown', "destination": getattr(route, 'destination', 'Unknown') if route else 'Unknown', "duration": getattr(route, 'duration', 'Unknown') if route else 'Unknown'},
                    "seats": b.seats,
                    "date": str(b.date),
                    "status": b.status,
                    "created_at": b.created_at
                })
        return out
    except Exception as e:
        logger.error(f"Error fetching past bookings: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch past bookings")

@app.post("/api/user/invite")
async def send_invite(invite_data: dict, current_user: dict = Depends(get_current_user)):
    """Send invitation to friends"""
    # In real implementation, this would send actual emails
    inviter_id = int(current_user.id) if hasattr(current_user, 'id') else None
    if not inviter_id:
        raise HTTPException(status_code=400, detail="Postgres user required")
    invite = await create_invite(inviter_id, invite_data.get('email'), invite_data.get('invite_code'))
    return {"message": "Invite sent successfully", "invite_id": str(invite.id)}

@app.put("/api/user/profile")
async def update_user_profile(profile_data: dict, current_user: dict = Depends(get_current_user)):
    """Update user profile"""
    user_id = int(current_user.id) if hasattr(current_user, 'id') else None
    if not user_id:
        raise HTTPException(status_code=400, detail="Postgres user required")
    updated = await update_user(user_id, first_name=profile_data.get('first_name'), last_name=profile_data.get('last_name'), email=profile_data.get('email'), phone=profile_data.get('phone'))
    if not updated:
        raise HTTPException(status_code=404, detail="User not found")
    return {"message": "Profile updated successfully"}

@app.put("/api/user/change-password")
async def change_password(password_data: dict, current_user: dict = Depends(get_current_user)):
    """Change user password"""
    # Verify current password via Postgres
    user = await pg_verify_user(current_user.email if hasattr(current_user, 'email') else current_user.get('email'), password_data.get('current_password'))
    if not user:
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    user_id = int(current_user.id) if hasattr(current_user, 'id') else None
    if not user_id:
        raise HTTPException(status_code=400, detail="Postgres user required")
    updated = await change_user_password(user_id, password_data.get('new_password'))
    if not updated:
        raise HTTPException(status_code=500, detail="Failed to change password")
    return {"message": "Password changed successfully"}

# Affiliate Program endpoints
@app.get("/api/affiliate/status")
async def get_affiliate_status(current_user: dict = Depends(get_current_user)):
    """Check if user is an affiliate"""
    user_id = int(current_user.id) if hasattr(current_user, 'id') else None
    if not user_id:
        return {"isAffiliate": False, "affiliateData": None}
    aff = await get_affiliate_by_user(user_id)
    if aff:
        return {"isAffiliate": True, "affiliateData": {"affiliateCode": aff.affiliate_code, "status": aff.status, "createdAt": aff.created_at}}
    return {"isAffiliate": False, "affiliateData": None}

@app.post("/api/affiliate/register")
async def register_affiliate(affiliate_data: dict, current_user: dict = Depends(get_current_user)):
    """Register as affiliate"""
    # Generate unique affiliate code
    user_id = int(current_user.id) if hasattr(current_user, 'id') else None
    if not user_id:
        raise HTTPException(status_code=400, detail="Postgres user required")
    aff = await create_affiliate(user_id, affiliate_data.get('companyName', ''), affiliate_data.get('website', ''), affiliate_data.get('description', ''), float(affiliate_data.get('monthlySales', 0.0)), affiliate_data.get('marketingChannels', ''))
    return {"affiliateCode": aff.affiliate_code, "status": aff.status, "message": "Affiliate application submitted successfully"}

@app.get("/api/affiliate/stats")
async def get_affiliate_stats(current_user: dict = Depends(get_current_user)):
    """Get affiliate statistics"""
    # Sample stats - in real app, this would be calculated from actual data
    stats = {
        "totalEarnings": 1250.75,
        "totalReferrals": 42,
        "conversionRate": 3.2,
        "monthlyEarnings": 285.50
    }
    return stats

@app.get("/api/affiliate/activity")
async def get_affiliate_activity(current_user: dict = Depends(get_current_user)):
    """Get recent affiliate activity"""
    # Sample activity data
    activity = [
        {"description": "New booking commission", "commission": 15.50, "date": "2025-07-04"},
        {"description": "Referral signup bonus", "commission": 10.00, "date": "2025-07-03"},
        {"description": "Booking commission", "commission": 8.25, "date": "2025-07-02"}
    ]
    return activity

# Legacy Mongo-backed admin/management endpoints removed.
# Management APIs are provided by `backend.management_apis` and Postgres helpers in `backend.pg_db.py`.

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
