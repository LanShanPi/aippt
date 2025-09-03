from fastapi import FastAPI, HTTPException, BackgroundTasks
from pydantic import BaseModel
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
import asyncio
import uuid
import json
import redis
from datetime import datetime, timedelta
from app import generate_html  # 你的同步任务函数

# FastAPI 初始化
app = FastAPI()

# CORS 设置
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Redis 初始化（请根据需要改 host/port）
r = redis.Redis(
    host='localhost',
    port=6379,
    password='123456',
    db=1,
    decode_responses=True
)
# 并发控制
semaphore = asyncio.Semaphore(10)

# 清理时间
TASK_TTL_SECONDS = 300 * 60  # 30分钟

class PptRequest(BaseModel):
    text: str
    script_style: str
    html_style: str

def save_task(task_id: str, data: dict):
    """保存任务到 Redis，设置自动过期"""
    r.setex(f"task:{task_id}", TASK_TTL_SECONDS, json.dumps(data))

def update_task(task_id: str, updates: dict):
    """更新任务状态"""
    task_raw = r.get(f"task:{task_id}")
    if task_raw:
        task = json.loads(task_raw)
        task.update(updates)
        save_task(task_id, task)

def get_task(task_id: str):
    task_raw = r.get(f"task:{task_id}")
    if task_raw:
        return json.loads(task_raw)
    return None

@app.post("/generate_ppt")
async def create_ppt(request: PptRequest, background_tasks: BackgroundTasks):
    task_id = str(uuid.uuid4())
    task_data = {
        "status": "processing",
        "created_at": datetime.utcnow().isoformat()
    }
    save_task(task_id, task_data)

    background_tasks.add_task(run_generation_task, task_id, request.text, request.script_style, request.html_style)
    return {"task_id": task_id}

async def run_generation_task(task_id: str, text: str, script_style: str, html_style: str):
    async with semaphore:
        try:
            loop = asyncio.get_running_loop()
            result = await loop.run_in_executor(
                None, generate_html, text, script_style, html_style, task_id
            )
            update_task(task_id, {
                "status": "completed",
                "result": result,
                "finished_at": datetime.utcnow().isoformat()
            })
        except Exception as e:
            update_task(task_id, {
                "status": "failed",
                "error": str(e),
                "finished_at": datetime.utcnow().isoformat()
            })

@app.get("/tasks/{task_id}")
async def get_task_status(task_id: str):
    task = get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return task

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8010)