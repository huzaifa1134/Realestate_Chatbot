import uvicorn
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from app.api import endpoints
from dotenv import load_dotenv
import logging
import time
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded


load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('chatbot.log')
    ]
)
logger = logging.getLogger(__name__)

limiter = Limiter(key_func=get_remote_address)

app= FastAPI(
    title="Real Estate ChatBot Microservice",
    description="A secure and professional Chatbot service powered by Gemini and FastAPI.",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://localhost:8080",
        "http://127.0.0.1:3000"
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
    max_age=3600
)

@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Log all requests with timing info"""
    start_time = time.time()

    logger.info(f"incoming request: {request.method} {request.url.path} from {request.client.host}")

    response = await call_next(request)

    process_time = time.time() - start_time
    logger.info(f"Response status: {response.status_code} | Time: {process_time:.2f}s")

    return response

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Handle all unhaldled exceptions"""
    logger.error(f"Unhandled exception: {type(exc).__name__} - {str(exc)}")
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "message": "An unexpected error occured. Please try again later."
        }
    )


app.include_router(
    endpoints.router,
    prefix="/api/v1",
    tags=['Chatbot']
)

@app.get("/", tags=['Health'])
def read_root():
    return {"status": "ok",
            "service": "UAE Real Estate AI Chatbot API",
            "version": "1.0.0",
            "message": "Chatbot service is running successfully",
            "endpoints": {
                "chat": "/api/v1/chat",
                "health": "/health",
                "docs": "/docs"
            }
    }

@app.get("/health", tags=["Health"])
def health_check():
    """
    Detailed health check endpoint
    check if all services are operational
    """
    try:
        from app.services import db_service

        conn = db_service.get_db_connection()
        db_status = "connected" if conn else "disconnected"
        if conn:
            conn.close()
        return {
            "status": "healthy",
            "timestamp": time.time(),
            "services": {
                "api": "operational",
                "database": db_status,
                "llm_service": "operational"
            }
        }
    except Exception as e:
        logger.error(f"Health check failed {e}")
        return JSONResponse(
            status_code=500,
            content={
                "status": "unhealthy",
                "error": str(e)
            }
        )

@app.on_event("startup")
async def startup_event():
    """Run on application startup"""
    logger.info("Starting UAE real estate chatbot service...")
    logger.info("Server started successfully")

@app.on_event("shutdown")
async def shutdown_event():
    """Run on application shutdown"""
    logger.info("Shutting down UAE real estate chatbot service...")
    logger.info("Service shutdown complete")

if __name__ == "__main__":
    logger.info("Starting server...")
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )