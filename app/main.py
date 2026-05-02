from dotenv import load_dotenv
from pathlib import Path
import os

env_path = Path(__file__).parent / ".env"
load_dotenv(dotenv_path=env_path)
print("PMS_API_KEY loaded:", bool(os.getenv("PMS_API_KEY")))
from contextlib import asynccontextmanager
from fastapi import FastAPI
from sqlalchemy import text
from app.db.config import engine, Base
from fastapi.middleware.cors import CORSMiddleware


# import models so Base knows about them
from app.lwp_interactive import models  # noqa: F401
from app.lwp_interactive.routes import router


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.execute(text("SELECT 1"))
        print("✅ Connected to PostgreSQL successfully!")

    yield

    await engine.dispose()
    print("🔌 Database disconnected.")


# ✅ Create app FIRST
app = FastAPI(lifespan=lifespan)

# ✅ Then add middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ✅ Then include routes
app.include_router(router, prefix="/api/v1")