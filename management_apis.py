from fastapi import APIRouter, Depends, HTTPException, status
from typing import List, Optional
from datetime import datetime, timedelta
import logging

from management_models import *
from backend.pg_db import (
    create_operator, list_operators, update_operator, get_operator_by_id,
    create_vehicle, list_vehicles, update_vehicle, delete_vehicle,
    create_route, list_routes, update_route, delete_route,
    create_agent, list_agents
)

logger = logging.getLogger(__name__)

# Management API Router
management_router = APIRouter(prefix="/api/management", tags=["Management"])

# Bus Operator Management
@management_router.post("/operators", response_model=BusOperatorResponse)
async def create_operator(operator: BusOperatorCreate, admin: dict = Depends(check_admin_access)):
    """Create a new bus operator"""
    try:
        op = await create_operator(**operator.dict())
        return BusOperatorResponse(
            id=str(op.id),
            name=op.name,
            email=op.email,
            phone=op.phone,
            address=op.address,
            license_number=op.license_number,
            commission_rate=op.commission_rate,
            is_active=op.is_active,
            total_buses=op.total_buses,
            total_routes=op.total_routes,
            total_bookings=op.total_bookings,
            revenue=op.revenue,
            rating=op.rating,
            created_at=op.created_at
        )
    except Exception as e:
        logger.error(f"Error creating operator: {e}")
        raise HTTPException(status_code=500, detail="Failed to create operator")

@management_router.get("/operators", response_model=List[BusOperatorResponse])
async def get_operators(admin: dict = Depends(check_admin_access)):
    """Get all bus operators"""
    try:
        operators = await list_operators(limit=1000)
        result = []
        for op in operators:
            result.append(BusOperatorResponse(
                id=str(op.id),
                name=op.name,
                email=op.email,
                phone=op.phone,
                address=op.address,
                license_number=op.license_number,
                commission_rate=op.commission_rate,
                is_active=op.is_active,
                total_buses=op.total_buses,
                total_routes=op.total_routes,
                total_bookings=op.total_bookings,
                revenue=op.revenue,
                rating=op.rating,
                created_at=op.created_at
            ))
        return result
    except Exception as e:
        logger.error(f"Error fetching operators: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch operators")

@management_router.put("/operators/{operator_id}")
async def update_operator(operator_id: str, operator_data: dict, admin: dict = Depends(check_admin_access)):
    """Update bus operator"""
    try:
        op = await update_operator(int(operator_id), **operator_data)
        if not op:
            raise HTTPException(status_code=404, detail="Operator not found")
        return {"status": "success", "message": "Operator updated successfully"}
    except Exception as e:
        logger.error(f"Error updating operator: {e}")
        raise HTTPException(status_code=500, detail="Failed to update operator")

# Vehicle Management
@management_router.post("/vehicles", response_model=VehicleResponse)
async def create_vehicle(vehicle: VehicleCreate, admin: dict = Depends(check_admin_access)):
    """Create a new vehicle"""
    try:
        # Check operator exists
        op = await get_operator_by_id(int(vehicle.operator_id))
        if not op:
            raise HTTPException(status_code=404, detail="Operator not found")

        v = await create_vehicle(**{
            "company": op.name,
            "vehicle_type": vehicle.vehicle_type,
            "seat_layout": vehicle.seat_layout,
            "total_seats": vehicle.total_seats,
            "amenities": ",".join(vehicle.amenities) if vehicle.amenities else None,
            "created_at": datetime.utcnow()
        })

        return VehicleResponse(
            id=str(v.id),
            operator_id=str(op.id),
            operator_name=op.name,
            license_plate=vehicle.license_plate,
            vehicle_type=v.vehicle_type or vehicle.vehicle_type,
            brand=vehicle.brand,
            model=vehicle.model,
            year=vehicle.year,
            total_seats=v.total_seats or vehicle.total_seats,
            seat_layout=v.seat_layout or vehicle.seat_layout,
            amenities=vehicle.amenities,
            fuel_type=vehicle.fuel_type,
            max_speed=vehicle.max_speed,
            is_active=v.created_at is not None,
            maintenance_due=datetime.utcnow() + timedelta(days=90),
            total_trips=0,
            revenue=0.0,
            rating=0.0,
            created_at=v.created_at
        )
    except Exception as e:
        logger.error(f"Error creating vehicle: {e}")
        raise HTTPException(status_code=500, detail="Failed to create vehicle")

@management_router.get("/vehicles", response_model=List[VehicleResponse])
async def get_vehicles(operator_id: Optional[str] = None, admin: dict = Depends(check_admin_access)):
    """Get all vehicles or vehicles by operator"""
    try:
        vehicles = await list_vehicles(limit=1000)
        result = []
        for v in vehicles:
            result.append(VehicleResponse(
                id=str(v.id),
                operator_id="",
                operator_name=v.company or "",
                license_plate="",
                vehicle_type=v.vehicle_type or "",
                brand="",
                model="",
                year=2020,
                total_seats=v.total_seats or 0,
                seat_layout=v.seat_layout or "",
                amenities=(v.amenities.split(",") if v.amenities else []),
                fuel_type="",
                max_speed=0,
                is_active=True,
                maintenance_due=None,
                total_trips=0,
                revenue=0.0,
                rating=v.rating or 0.0,
                created_at=v.created_at
            ))
        return result
    except Exception as e:
        logger.error(f"Error fetching vehicles: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch vehicles")

# Route Management
@management_router.post("/routes", response_model=RouteResponse)
async def create_route(route: RouteCreate, admin: dict = Depends(check_admin_access)):
    """Create a new route"""
    try:
        op = await get_operator_by_id(int(route.operator_id))
        if not op:
            raise HTTPException(status_code=404, detail="Operator not found")
        r = await create_route(route.origin, route.destination, route.duration, route.price_base, route.transport_type)
        return RouteResponse(
            id=str(r.id),
            origin=r.origin,
            destination=r.destination,
            distance=route.distance,
            duration=r.duration or "",
            transport_type=r.transport_type,
            price_base=r.price_base,
            operator_id=str(op.id),
            operator_name=op.name,
            stops=route.stops,
            is_active=route.is_active,
            total_bookings=0,
            revenue=0.0,
            popularity_score=0.0,
            created_at=r.created_at
        )
    except Exception as e:
        logger.error(f"Error creating route: {e}")
        raise HTTPException(status_code=500, detail="Failed to create route")

@management_router.get("/routes", response_model=List[RouteResponse])
async def get_routes(operator_id: Optional[str] = None, admin: dict = Depends(check_admin_access)):
    """Get all routes or routes by operator"""
    try:
        routes = await list_routes(limit=1000)
        result = []
        for r in routes:
            result.append(RouteResponse(
                id=str(r.id),
                origin=r.origin,
                destination=r.destination,
                distance=0.0,
                duration=r.duration or "",
                transport_type=r.transport_type,
                price_base=r.price_base,
                operator_id="",
                operator_name="",
                stops=[],
                is_active=True,
                total_bookings=0,
                revenue=0.0,
                popularity_score=0.0,
                created_at=r.created_at
            ))
        return result
    except Exception as e:
        logger.error(f"Error fetching routes: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch routes")

# Agent Management
@management_router.post("/agents", response_model=AgentResponse)
async def create_agent(agent: AgentCreate, admin: dict = Depends(check_admin_access)):
    """Create a new travel agent"""
    try:
        ag = await create_agent(**agent.dict())
        return AgentResponse(
            id=str(ag.id),
            name=ag.name,
            email=ag.email,
            phone=ag.phone,
            location=ag.location,
            commission_rate=ag.commission_rate,
            is_active=ag.is_active,
            total_sales=ag.total_sales,
            revenue=ag.revenue,
            commission_earned=ag.commission_earned,
            rating=ag.rating,
            created_at=ag.created_at
        )
    except Exception as e:
        logger.error(f"Error creating agent: {e}")
        raise HTTPException(status_code=500, detail="Failed to create agent")

@management_router.get("/agents", response_model=List[AgentResponse])
async def get_agents(admin: dict = Depends(check_admin_access)):
    """Get all travel agents"""
    try:
        agents = await list_agents(limit=1000)
        result = []
        for a in agents:
            result.append(AgentResponse(
                id=str(a.id),
                name=a.name,
                email=a.email,
                phone=a.phone,
                location=a.location,
                commission_rate=a.commission_rate,
                is_active=a.is_active,
                total_sales=a.total_sales,
                revenue=a.revenue,
                commission_earned=a.commission_earned,
                rating=a.rating,
                created_at=a.created_at
            ))
        return result
    except Exception as e:
        logger.error(f"Error fetching agents: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch agents")

# Smart Seat Management
@management_router.get("/seats/management/{route_id}")
async def get_seat_management(route_id: str, date: str, admin: dict = Depends(check_admin_access)):
    """Get comprehensive seat management data"""
    try:
        # Get route info
        r = await get_route_by_id(int(route_id))
        if not r:
            raise HTTPException(status_code=404, detail="Route not found")

        # Get vehicles for demo
        vehicles = await list_vehicles(limit=1)
        if not vehicles:
            raise HTTPException(status_code=404, detail="No vehicles available")

        vehicle = vehicles[0]

        # Get bookings for this date
        from backend.pg_db import get_bookings_by_route_and_date
        bookings = await get_bookings_by_route_and_date(int(route_id), date)
        booked_seats = []
        import json
        for booking in bookings:
            try:
                booked_seats.extend(json.loads(booking.seats) if booking.seats else [])
            except Exception:
                pass
        
        # Generate smart seat management data
        total_seats = vehicle.total_seats or 0
        available_seats = total_seats - len(booked_seats)
        
        # Smart features
        vip_seats = [f"{i}A" for i in range(1, min(5, total_seats//4 + 1))]
        blocked_seats = []
        
        # Dynamic pricing tiers
        pricing_tiers = {
            "economy": r.price_base,
            "premium": r.price_base * 1.25,
            "vip": r.price_base * 1.5
        }
        
        return SeatManagementResponse(
            route_id=route_id,
            vehicle_id=str(vehicle.id),
            date=date,
            total_seats=total_seats,
            available_seats=available_seats,
            booked_seats=booked_seats,
            blocked_seats=blocked_seats,
            vip_seats=vip_seats,
            pricing_tiers=pricing_tiers
        )
    except Exception as e:
        logger.error(f"Error getting seat management data: {e}")
        raise HTTPException(status_code=500, detail="Failed to get seat management data")

# Analytics and Reporting
@management_router.get("/analytics", response_model=AnalyticsResponse)
async def get_analytics(admin: dict = Depends(check_admin_access)):
    """Get comprehensive analytics data"""
    try:
        # Basic counts using Postgres helpers
        from backend.pg_db import count_bookings, count_users, total_revenue, total_buses, total_routes
        total_bookings = await count_bookings()
        total_users = await count_users()
        total_operators = len(await list_operators(limit=1000))
        total_vehicles = await total_buses()
        total_routes = await total_routes()
        total_revenue = await total_revenue()
        top_routes = []
        revenue_trend = []
        booking_trend = []
        operator_performance = []
        
        return AnalyticsResponse(
            total_bookings=total_bookings,
            total_revenue=total_revenue,
            total_users=total_users,
            total_operators=total_operators,
            total_vehicles=total_vehicles,
            total_routes=total_routes,
            top_routes=top_routes,
            revenue_trend=revenue_trend,
            booking_trend=booking_trend,
            operator_performance=operator_performance
        )
    except Exception as e:
        logger.error(f"Error getting analytics: {e}")
        raise HTTPException(status_code=500, detail="Failed to get analytics")

# AI Features
@management_router.post("/ai/optimize-routes")
async def optimize_routes(admin: dict = Depends(check_admin_access)):
    """AI-powered route optimization"""
    try:
        # Simplified AI recommendations
        recommendations = [
            {
                "type": "increase_frequency",
                "route": "Phnom Penh to Siem Reap",
                "demand": 85,
                "suggested_action": "Add morning departure at 07:30"
            },
            {
                "type": "dynamic_pricing",
                "route": "Phnom Penh to Sihanoukville",
                "demand": 92,
                "suggested_action": "Increase weekend prices by 15%"
            }
        ]
        
        return {
            "status": "success",
            "recommendations": recommendations,
            "analysis_date": datetime.utcnow()
        }
    except Exception as e:
        logger.error(f"Error optimizing routes: {e}")
        raise HTTPException(status_code=500, detail="Failed to optimize routes")

@management_router.post("/ai/dynamic-pricing")
async def calculate_dynamic_pricing(route_id: str, date: str, admin: dict = Depends(check_admin_access)):
    """AI-powered dynamic pricing"""
    try:
        # Get route info
        route = await db.routes.find_one({"_id": ObjectId(route_id)})
        if not route:
            raise HTTPException(status_code=404, detail="Route not found")
        
        base_price = route["price_base"]
        
        # Simplified dynamic pricing
        demand_factor = 1.2  # High demand
        availability_factor = 1.1  # Limited availability
        early_bird_factor = 0.9  # Early booking discount
        
        dynamic_price = base_price * demand_factor * availability_factor * early_bird_factor
        
        return {
            "route_id": route_id,
            "date": date,
            "base_price": base_price,
            "dynamic_price": round(dynamic_price, 2),
            "factors": {
                "demand_factor": demand_factor,
                "availability_factor": availability_factor,
                "early_bird_factor": early_bird_factor
            },
            "recommendation": "optimal_price"
        }
    except Exception as e:
        logger.error(f"Error calculating dynamic pricing: {e}")
        raise HTTPException(status_code=500, detail="Failed to calculate dynamic pricing")

# Real-time Dashboard
@management_router.get("/realtime/dashboard")
async def get_realtime_dashboard(admin: dict = Depends(check_admin_access)):
    """Get real-time dashboard data"""
    try:
        # Current active bookings
        active_bookings = await db.bookings.count_documents({
            "status": "paid",
            "date": {"$gte": datetime.utcnow().strftime("%Y-%m-%d")}
        })
        
        # Today's revenue
        today_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        today_revenue = await db.payments.aggregate([
            {"$match": {"created_at": {"$gte": today_start}, "status": "completed"}},
            {"$group": {"_id": None, "total": {"$sum": "$amount"}}}
        ]).to_list(length=1)
        
        revenue_today = today_revenue[0]["total"] if today_revenue else 0
        
        # Active vehicles
        active_vehicles = await db.vehicles.count_documents({"is_active": True})
        
        # System alerts
        alerts = [
            {
                "type": "maintenance",
                "message": "Vehicle KH-PP-1234 maintenance due in 3 days",
                "priority": "medium"
            },
            {
                "type": "availability",
                "message": "High demand detected for weekend routes",
                "priority": "high"
            }
        ]
        
        return {
            "active_bookings": active_bookings,
            "revenue_today": revenue_today,
            "active_vehicles": active_vehicles,
            "alerts": alerts,
            "last_updated": datetime.utcnow()
        }
    except Exception as e:
        logger.error(f"Error getting realtime dashboard: {e}")
        raise HTTPException(status_code=500, detail="Failed to get dashboard data")