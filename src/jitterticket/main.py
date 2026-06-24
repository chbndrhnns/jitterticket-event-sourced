from fastapi import FastAPI

from jitterticket.adapters.in_web.routes import router
from jitterticket.bootstrap import create_container
from jitterticket.settings import Settings


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    app = FastAPI(title="JitterTicket")
    app.state.container = create_container(settings)
    app.include_router(router)
    return app


app = create_app()
