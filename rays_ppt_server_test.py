from fastapi import FastAPI, HTTPException, BackgroundTasks
from pydantic import BaseModel
import uvicorn
import asyncio
from app import generate_html
import uuid
from fastapi.middleware.cors import CORSMiddleware
from datetime import datetime

app = FastAPI()

# 允许跨域请求
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 或指定你的前端地址，如 ["http://localhost:3000"]
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory storage for tasks
tasks = {}

# Concurrency control for background tasks
semaphore = asyncio.Semaphore(10)

class PptRequest(BaseModel):
    text: str
    script_style: str
    html_style: str


async def cleanup_completed_tasks():
    while True:
        await asyncio.sleep(60)  # 每60秒检查一次
        now = datetime.utcnow()
        to_delete = []
        for task_id, task in tasks.items():
            if task['status'] in ('completed', 'failed'):
                finished_at = task.get('finished_at')
                if finished_at and now - finished_at > TASK_TTL:
                    to_delete.append(task_id)
        for task_id in to_delete:
            del tasks[task_id]


async def run_generation_task(task_id: str, text: str, script_style: str, html_style: str):
    """
    A wrapper to run the synchronous generate_html function within the semaphore context
    and update the task status.
    """
    async with semaphore:
        try:
            # Run the synchronous function in a separate thread
            loop = asyncio.get_running_loop()
            result = await loop.run_in_executor(
                None, generate_html, text, script_style, html_style, task_id
            )
            tasks[task_id]['status'] = 'completed'
            tasks[task_id]['result'] = result
            tasks[task_id]['finished_at'] = datetime.utcnow()  # 设置完成时间
        except Exception as e:
            tasks[task_id]['status'] = 'failed'
            tasks[task_id]['error'] = str(e)
            tasks[task_id]['finished_at'] = datetime.utcnow()  # 设置完成时间

# 清理完成后30分钟之后的任务
TASK_TTL = timedelta(minutes=30)
@app.on_event("startup")
async def start_cleanup_task():
    asyncio.create_task(cleanup_completed_tasks())

@app.post("/generate_ppt")
async def create_ppt(request: PptRequest, background_tasks: BackgroundTasks):
    """
    Starts a background task to generate PPT and returns a task ID.
    """
    task_id = str(uuid.uuid4())
    tasks[task_id] = {"status": "processing"}
    
    background_tasks.add_task(run_generation_task, task_id, request.text, request.script_style, request.html_style)
    
    return {"task_id": task_id}

@app.get("/tasks/{task_id}")
async def get_task_status(task_id: str):
    """
    Retrieves the status and result of a task.
    """
    task = tasks.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return task

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8010)
