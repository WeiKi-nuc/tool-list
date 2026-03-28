"""
FastAPI REST API 服务模块
提供 Todo List 的 REST API 接口
"""
from typing import Optional, List
from fastapi import FastAPI, HTTPException, Query, status
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field, field_validator

from data_manager import DataManager
from utils.config import VALID_CATEGORIES, STATUS_PENDING, STATUS_COMPLETED
from utils.helpers import (
    filter_tasks_by_category,
    filter_tasks_by_status,
    sort_tasks_by_priority,
    sort_tasks_by_due_date,
    search_tasks,
    format_markdown_report,
)


app = FastAPI(
    title="Todo List API",
    description="Todo List 管理 REST API 服务",
    version="1.0.0",
)


class TaskCreate(BaseModel):
    description: str = Field(..., min_length=1, max_length=500, description="任务描述")
    priority: int = Field(default=3, ge=1, le=5, description="优先级 (1-5)")
    due_date: str = Field(default="", description="截止日期 (YYYY-MM-DD)")
    category: str = Field(default="", description="类别")

    @field_validator("category")
    @classmethod
    def validate_category(cls, v: str) -> str:
        if v and v not in VALID_CATEGORIES:
            raise ValueError(f"类别必须是以下之一: {VALID_CATEGORIES}")
        return v


class TaskUpdate(BaseModel):
    description: Optional[str] = Field(None, min_length=1, max_length=500, description="任务描述")
    priority: Optional[int] = Field(None, ge=1, le=5, description="优先级 (1-5)")
    due_date: Optional[str] = Field(None, description="截止日期 (YYYY-MM-DD)")
    category: Optional[str] = Field(None, description="类别")

    @field_validator("category")
    @classmethod
    def validate_category(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and v not in VALID_CATEGORIES:
            raise ValueError(f"类别必须是以下之一: {VALID_CATEGORIES}")
        return v


class TaskResponse(BaseModel):
    id: int
    description: str
    priority: int
    due_date: str
    category: str
    status: str
    created_at: str


class TaskListResponse(BaseModel):
    total: int
    tasks: List[TaskResponse]


class ErrorResponse(BaseModel):
    error: str
    detail: str


dm = DataManager()


@app.post(
    "/tasks",
    response_model=TaskResponse,
    status_code=status.HTTP_201_CREATED,
    summary="创建新任务",
    description="创建一个新的待办任务",
    responses={
        201: {"description": "任务创建成功"},
        400: {"model": ErrorResponse, "description": "请求参数无效"},
    },
)
def create_task(task: TaskCreate) -> TaskResponse:
    success, task_id, error = dm.add_task(
        description=task.description,
        priority=task.priority,
        due_date=task.due_date,
        category=task.category,
    )
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=error,
        )
    created_task = dm.get_task_by_id(task_id)
    return TaskResponse(**created_task.to_dict())


@app.get(
    "/tasks",
    response_model=TaskListResponse,
    summary="获取任务列表",
    description="获取所有任务列表，支持按类别、状态过滤和排序",
)
def get_tasks(
    category: Optional[str] = Query(None, description="按类别过滤"),
    status_filter: Optional[str] = Query(None, alias="status", description="按状态过滤 (pending/completed)"),
    sort_by: Optional[str] = Query(None, description="排序字段 (priority/due_date)"),
    sort_order: Optional[str] = Query("asc", description="排序顺序 (asc/desc)"),
) -> TaskListResponse:
    tasks = dm.get_tasks_as_dicts()
    
    if category:
        tasks = filter_tasks_by_category(tasks, category)
    
    if status_filter:
        if status_filter not in [STATUS_PENDING, STATUS_COMPLETED]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"状态必须是 '{STATUS_PENDING}' 或 '{STATUS_COMPLETED}'",
            )
        tasks = filter_tasks_by_status(tasks, status_filter)
    
    if sort_by:
        if sort_by == "priority":
            descending = sort_order == "desc"
            tasks = sort_tasks_by_priority(tasks, descending=descending)
        elif sort_by == "due_date":
            ascending = sort_order == "asc"
            tasks = sort_tasks_by_due_date(tasks, ascending=ascending)
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="排序字段必须是 'priority' 或 'due_date'",
            )
    
    task_responses = [TaskResponse(**task) for task in tasks]
    return TaskListResponse(total=len(task_responses), tasks=task_responses)


@app.get(
    "/tasks/search",
    response_model=TaskListResponse,
    summary="搜索任务",
    description="根据关键字搜索任务（匹配描述或类别）",
)
def search_tasks_endpoint(
    keyword: str = Query(..., min_length=1, description="搜索关键字"),
) -> TaskListResponse:
    tasks = dm.get_tasks_as_dicts()
    results = search_tasks(tasks, keyword)
    task_responses = [TaskResponse(**task) for task in results]
    return TaskListResponse(total=len(task_responses), tasks=task_responses)


@app.get(
    "/tasks/export",
    response_class=PlainTextResponse,
    summary="导出任务为 Markdown",
    description="将所有任务导出为 Markdown 格式",
)
def export_tasks(
    title: str = Query("待办事项报告", description="报告标题"),
) -> PlainTextResponse:
    tasks = dm.get_tasks_as_dicts()
    markdown_content = format_markdown_report(tasks, title)
    return PlainTextResponse(
        content=markdown_content,
        media_type="text/markdown",
        headers={"Content-Disposition": "attachment; filename=todo_report.md"},
    )


@app.get(
    "/tasks/{task_id}",
    response_model=TaskResponse,
    summary="获取单个任务详情",
    description="根据任务ID获取任务详情",
    responses={
        200: {"description": "返回任务详情"},
        404: {"model": ErrorResponse, "description": "任务不存在"},
    },
)
def get_task(task_id: int) -> TaskResponse:
    if task_id <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="任务ID必须是正整数",
        )
    
    task = dm.get_task_by_id(task_id)
    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"任务ID {task_id} 不存在",
        )
    return TaskResponse(**task.to_dict())


@app.put(
    "/tasks/{task_id}",
    response_model=TaskResponse,
    summary="更新任务",
    description="更新指定任务的信息",
    responses={
        200: {"description": "任务更新成功"},
        400: {"model": ErrorResponse, "description": "请求参数无效"},
        404: {"model": ErrorResponse, "description": "任务不存在"},
    },
)
def update_task(task_id: int, task_update: TaskUpdate) -> TaskResponse:
    if task_id <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="任务ID必须是正整数",
        )
    
    if not dm.task_exists(task_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"任务ID {task_id} 不存在",
        )
    
    success, error = dm.update_task(
        task_id=task_id,
        description=task_update.description,
        priority=task_update.priority,
        due_date=task_update.due_date,
        category=task_update.category,
    )
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=error,
        )
    
    updated_task = dm.get_task_by_id(task_id)
    return TaskResponse(**updated_task.to_dict())


@app.delete(
    "/tasks/{task_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="删除任务",
    description="删除指定的任务",
    responses={
        204: {"description": "任务删除成功"},
        404: {"model": ErrorResponse, "description": "任务不存在"},
    },
)
def delete_task(task_id: int) -> None:
    if task_id <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="任务ID必须是正整数",
        )
    
    success, error = dm.delete_task(task_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=error,
        )


@app.patch(
    "/tasks/{task_id}/complete",
    response_model=TaskResponse,
    summary="标记任务完成",
    description="将指定任务标记为已完成",
    responses={
        200: {"description": "任务标记成功"},
        404: {"model": ErrorResponse, "description": "任务不存在"},
    },
)
def complete_task(task_id: int) -> TaskResponse:
    if task_id <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="任务ID必须是正整数",
        )
    
    success, error = dm.mark_completed(task_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=error,
        )
    
    task = dm.get_task_by_id(task_id)
    return TaskResponse(**task.to_dict())


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
