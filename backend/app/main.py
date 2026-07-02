from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from app.core.database import SessionLocal
from app.modules.catalog.router import router as catalog_router
from app.modules.scheduling.router import router as scheduling_router
from app.modules.tenancy.router import router as tenancy_router
from app.modules.booking.router import router as booking_router
from app.modules.identity.router import router as identity_router
from app.modules.identity.auth_router import router as auth_router
from app.modules.conversation.router import router as webhook_router

app = FastAPI(title="MediBook API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(tenancy_router)
app.include_router(catalog_router)
app.include_router(scheduling_router)
app.include_router(booking_router)
app.include_router(identity_router)
app.include_router(webhook_router)


@app.get("/health")
async def health():
    async with SessionLocal() as db:
        await db.execute(text("SELECT 1"))
    return {"status": "ok", "database": "connected"}
