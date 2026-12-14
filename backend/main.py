import os
import time
from contextlib import asynccontextmanager
from typing import Optional
import psycopg2
from psycopg2.extras import RealDictCursor
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel


def get_db_connection():
    return psycopg2.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=os.getenv("DB_PORT", "5432"),
        dbname=os.getenv("DB_NAME", "taskflow_db"),
        user=os.getenv("DB_USER", "taskflow_user"),
        password=os.getenv("DB_PASSWORD", ""),
        cursor_factory=RealDictCursor,
    )


def init_db():
    for _ in range(10):
        try:
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute("""
                CREATE TABLE IF NOT EXISTS tasks (
                    id SERIAL PRIMARY KEY,
                    title VARCHAR(200) NOT NULL,
                    description TEXT DEFAULT '',
                    status VARCHAR(50) DEFAULT 'Gözləyir',
                    assignee VARCHAR(100) DEFAULT '',
                    due_date VARCHAR(20) DEFAULT '',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)
            conn.commit()
            cur.close()
            conn.close()
            print("Verilənlər bazası hazırdır!")
            return
        except Exception as e:
            print(f"Baza gözlənilir... Xəta: {e}")
            time.sleep(2)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="TaskFlow API", lifespan=lifespan)


class TaskIn(BaseModel):
    title: str
    description: Optional[str] = ""
    status: Optional[str] = "Gözləyir"
    assignee: Optional[str] = ""
    due_date: Optional[str] = ""


@app.get("/api/health")
def health():
    try:
        conn = get_db_connection()
        conn.close()
        return {"status": "ok", "database": "connected"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/tasks")
def list_tasks():
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM tasks ORDER BY id DESC;")
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return rows


@app.post("/api/tasks", status_code=201)
def create_task(task: TaskIn):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO tasks (title, description, status, assignee, due_date)
        VALUES (%s, %s, %s, %s, %s) RETURNING *;
        """,
        (task.title, task.description, task.status, task.assignee, task.due_date),
    )
    created = cur.fetchone()
    conn.commit()
    cur.close()
    conn.close()
    return created


@app.put("/api/tasks/{task_id}")
def update_task(task_id: int, task: TaskIn):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(
        """
        UPDATE tasks
        SET title=%s, description=%s, status=%s, assignee=%s, due_date=%s
        WHERE id=%s RETURNING *;
        """,
        (task.title, task.description, task.status, task.assignee, task.due_date, task_id),
    )
    updated = cur.fetchone()
    conn.commit()
    cur.close()
    conn.close()
    if not updated:
        raise HTTPException(status_code=404, detail="Tapşırıq tapılmadı")
    return updated


@app.delete("/api/tasks/{task_id}")
def delete_task(task_id: int):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM tasks WHERE id=%s RETURNING id;", (task_id,))
    deleted = cur.fetchone()
    conn.commit()
    cur.close()
    conn.close()
    if not deleted:
        raise HTTPException(status_code=404, detail="Tapşırıq tapılmadı")
    return {"deleted_id": deleted["id"]}