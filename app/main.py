from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from app.core.database import init_db
from app.api import chat, dashboard

app = FastAPI(title='IT Helpdesk AI Assistant', version='0.1.0')
STATIC = Path(__file__).parent / 'static'
app.mount('/static', StaticFiles(directory=STATIC), name='static')
app.include_router(chat.router, prefix='/api')
app.include_router(dashboard.router, prefix='/api')

@app.on_event('startup')
def startup():
    init_db()

@app.get('/')
def index():
    return FileResponse(STATIC / 'index.html')

@app.get('/health')
def health():
    return {'status':'ok','mode':'mock','database':'sqlite'}
