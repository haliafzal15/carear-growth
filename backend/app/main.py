from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from pathlib import Path

from .routers import health, auth, student, university, chat, application
import importlib
import pkgutil

from . import pages

# Every app/page_*.py module registers its server-rendered routes on pages.router when imported.
for _module in pkgutil.iter_modules([str(Path(__file__).parent)]):
    if _module.name.startswith("page_"):
        importlib.import_module(f"{__package__}.{_module.name}")

app = FastAPI()
app.add_exception_handler(pages.LoginRequired, pages.login_required_handler)

# Include routers
app.include_router(health.router)
app.include_router(auth.router)
app.include_router(student.router)
app.include_router(university.router)
app.include_router(university.scholarships_router)
app.include_router(chat.router)
app.include_router(application.router)

app.include_router(pages.router)
app.include_router(pages.legacy_router)

# Serve frontend static files (web directory)
frontend_path = Path(__file__).parent.parent / "web"
app.mount("/", StaticFiles(directory=frontend_path, html=True), name="frontend")
