"""
FastAPI REST API 服务
提供 Todo List 的 RESTful API 接口
"""
from datetime import datetime
from typing import List, Optional
from enum import Enum

from fastapi import FastAPI, HTTPException, Query, status
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field, field_validator, ConfigDict

from core_task import Task
from data_manager import DataManager
from utils.config import (
    PRIORITY_MIN,
    PRIORITY_MAX,
    STATUS_PENDING,
    STATUS_COMPLETED,
    VALID_CATEGORIES,
    DEFAULT_CATEGORY,
)

app = FastAPI(
    title="Todo List API",
    description="Todo List 管理工具的 REST API 服务",
    version="1.0.0",
)

# 全局数据管理器实例
data_manager = DataManager()


# ============ Pydantic 模型 ============

class TaskStatus(str, Enum):
    """任务状态枚举"""
    PENDING = STATUS_PENDING
    COMPLETED = STATUS_COMPLETED


class TaskCategory(str, Enum):
    """任务类别枚举"""
    WORK = "工作"
    STUDY = "学习"
    LIFE = "生活"
    OTHER = "其他"
    UNCATEGORIZED = DEFAULT_CATEGORY


class TaskBase(BaseModel):
    """任务基础模型"""
    description: str = Field(..., min_length=1, description="任务描述")
    priority: int = Field(default=3, ge=PRIORITY_MIN, le=PRIORITY_MAX, description=f"优先级 ({PRIORITY_MIN}-{PRIORITY_MAX})")
    due_date: Optional[str] = Field(default="", description="截止日期 (YYYY-MM-DD)")
    category: str = Field(default=DEFAULT_CATEGORY, description="任务类别")

    @field_validator("due_date")
    @classmethod
    def validate_due_date(cls, v: Optional[str]) -> Optional[str]:
        """验证日期格式"""
        if not v or v.strip() == "":
            return ""
        try:
            datetime.strptime(v, "%Y-%m-%d")
            return v
        except ValueError:
            raise ValueError("日期格式必须为 YYYY-MM-DD")


class TaskCreate(TaskBase):
    """创建任务请求模型"""
    pass


class TaskUpdate(BaseModel):
    """更新任务请求模型"""
    description: Optional[str] = Field(default=None, min_length=1, description="任务描述")
    priority: Optional[int] = Field(default=None, ge=PRIORITY_MIN, le=PRIORITY_MAX, description=f"优先级 ({PRIORITY_MIN}-{PRIORITY_MAX})")
    due_date: Optional[str] = Field(default=None, description="截止日期 (YYYY-MM-DD)")
    category: Optional[str] = Field(default=None, description="任务类别")

    @field_validator("due_date")
    @classmethod
    def validate_due_date(cls, v: Optional[str]) -> Optional[str]:
        """验证日期格式"""
        if v is None or v.strip() == "":
            return v
        try:
            datetime.strptime(v, "%Y-%m-%d")
            return v
        except ValueError:
            raise ValueError("日期格式必须为 YYYY-MM-DD")


class TaskResponse(BaseModel):
    """任务响应模型"""
    model_config = ConfigDict(from_attributes=True)
    
    id: int = Field(..., description="任务ID")
    description: str = Field(..., description="任务描述")
    priority: int = Field(..., description="优先级")
    due_date: str = Field(..., description="截止日期")
    category: str = Field(..., description="类别")
    status: str = Field(..., description="状态")
    created_at: str = Field(..., description="创建时间")


class TaskListResponse(BaseModel):
    """任务列表响应模型"""
    total: int = Field(..., description="任务总数")
    tasks: List[TaskResponse] = Field(..., description="任务列表")


class ErrorResponse(BaseModel):
    """错误响应模型"""
    detail: str = Field(..., description="错误详情")


class SuccessResponse(BaseModel):
    """成功响应模型"""
    message: str = Field(..., description="成功消息")
    task_id: Optional[int] = Field(default=None, description="任务ID")


# ============ 辅助函数 ============

def task_to_response(task: Task) -> TaskResponse:
    """将 Task 对象转换为响应模型"""
    return TaskResponse(
        id=task.id,
        description=task.description,
        priority=task.priority,
        due_date=task.due_date,
        category=task.category,
        status=task.status,
        created_at=task.created_at,
    )


def get_task_or_404(task_id: int) -> Task:
    """获取任务，不存在则抛出 404"""
    task = data_manager.get_task_by_id(task_id)
    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"任务ID {task_id} 不存在"
        )
    return task


# ============ API 端点 ============
# 注意：特定路由（如 /tasks/search）必须在动态路由（如 /tasks/{task_id}）之前定义

@app.post(
    "/tasks",
    response_model=TaskResponse,
    status_code=status.HTTP_201_CREATED,
    summary="创建新任务",
    description="创建一个新的待办任务",
    responses={
        201: {"description": "任务创建成功"},
        400: {"model": ErrorResponse, "description": "请求参数错误"},
        422: {"model": ErrorResponse, "description": "验证错误"},
    }
)
async def create_task(task_data: TaskCreate):
    """
    创建新任务
    
    - **description**: 任务描述（必填）
    - **priority**: 优先级，1-5，默认3
    - **due_date**: 截止日期，格式 YYYY-MM-DD
    - **category**: 任务类别
    """
    success, task_id, error = data_manager.add_task(
        description=task_data.description,
        priority=task_data.priority,
        due_date=task_data.due_date or "",
        category=task_data.category,
    )
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=error
        )
    
    task = data_manager.get_task_by_id(task_id)
    return task_to_response(task)


@app.get(
    "/tasks/search",
    response_model=TaskListResponse,
    summary="搜索任务",
    description="根据关键词搜索任务",
)
async def search_tasks(
    q: str = Query(..., min_length=1, description="搜索关键词"),
):
    """
    搜索任务
    
    - **q**: 搜索关键词（在描述和类别中搜索）
    """
    if not q or not q.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="搜索关键词不能为空"
        )
    
    keyword = q.lower()
    tasks = data_manager.get_all_tasks()
    matched_tasks = [
        t for t in tasks
        if keyword in t.description.lower() or keyword in t.category.lower()
    ]
    
    return TaskListResponse(
        total=len(matched_tasks),
        tasks=[task_to_response(t) for t in matched_tasks]
    )


@app.get(
    "/tasks/export",
    response_class=PlainTextResponse,
    summary="导出任务",
    description="将所有任务导出为 Markdown 格式",
)
async def export_tasks():
    """
    导出任务为 Markdown 格式
    
    返回 Markdown 格式的任务列表
    """
    tasks = data_manager.get_all_tasks()
    
    if not tasks:
        return "# Todo List 导出\n\n暂无任务\n"
    
    lines = ["# Todo List 导出\n"]
    lines.append(f"\n导出时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
    lines.append(f"\n总计: {len(tasks)} 个任务\n")
    
    # 按状态分组
    pending_tasks = [t for t in tasks if t.status == STATUS_PENDING]
    completed_tasks = [t for t in tasks if t.status == STATUS_COMPLETED]
    
    if pending_tasks:
        lines.append("\n## 待办任务\n")
        for task in sorted(pending_tasks, key=lambda t: t.priority):
            due = f" (截止: {task.due_date})" if task.due_date else ""
            lines.append(f"- [ ] [{task.priority}] {task.description} - {task.category}{due}\n")
    
    if completed_tasks:
        lines.append("\n## 已完成任务\n")
        for task in sorted(completed_tasks, key=lambda t: t.priority):
            lines.append(f"- [x] [{task.priority}] {task.description} - {task.category}\n")
    
    return "".join(lines)


@app.get(
    "/tasks",
    response_model=TaskListResponse,
    summary="获取任务列表",
    description="获取所有任务，支持筛选和排序",
)
async def get_tasks(
    category: Optional[str] = Query(None, description="按类别筛选"),
    status: Optional[TaskStatus] = Query(None, description="按状态筛选 (pending/completed)"),
    sort_by: Optional[str] = Query("id", description="排序字段 (id/priority/due_date/created_at)"),
    order: Optional[str] = Query("asc", description="排序顺序 (asc/desc)"),
):
    """
    获取任务列表
    
    - **category**: 按类别筛选
    - **status**: 按状态筛选
    - **sort_by**: 排序字段
    - **order**: 排序顺序
    """
    tasks = data_manager.get_all_tasks()
    
    # 筛选
    if category:
        tasks = [t for t in tasks if t.category == category]
    if status:
        tasks = [t for t in tasks if t.status == status.value]
    
    # 排序
    reverse = order.lower() == "desc"
    if sort_by == "priority":
        tasks.sort(key=lambda t: t.priority, reverse=reverse)
    elif sort_by == "due_date":
        # 空日期排在最后
        tasks.sort(key=lambda t: (t.due_date == "", t.due_date), reverse=reverse)
    elif sort_by == "created_at":
        tasks.sort(key=lambda t: t.created_at, reverse=reverse)
    else:  # 默认按 id
        tasks.sort(key=lambda t: t.id, reverse=reverse)
    
    return TaskListResponse(
        total=len(tasks),
        tasks=[task_to_response(t) for t in tasks]
    )


@app.get(
    "/tasks/{task_id}",
    response_model=TaskResponse,
    summary="获取单个任务",
    description="根据ID获取任务详情",
    responses={
        200: {"description": "成功"},
        404: {"model": ErrorResponse, "description": "任务不存在"},
    }
)
async def get_task(task_id: int):
    """
    获取单个任务详情
    
    - **task_id**: 任务ID
    """
    task = get_task_or_404(task_id)
    return task_to_response(task)


@app.put(
    "/tasks/{task_id}",
    response_model=TaskResponse,
    summary="更新任务",
    description="更新任务的所有字段",
    responses={
        200: {"description": "更新成功"},
        404: {"model": ErrorResponse, "description": "任务不存在"},
        400: {"model": ErrorResponse, "description": "请求参数错误"},
    }
)
async def update_task(task_id: int, task_data: TaskUpdate):
    """
    更新任务
    
    - **task_id**: 任务ID
    - **description**: 新描述
    - **priority**: 新优先级
    - **due_date**: 新截止日期
    - **category**: 新类别
    """
    # 检查任务是否存在
    task = get_task_or_404(task_id)
    
    # 更新任务
    success, error = data_manager.update_task(
        task_id=task_id,
        description=task_data.description,
        priority=task_data.priority,
        due_date=task_data.due_date,
        category=task_data.category,
    )
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=error
        )
    
    # 重新获取更新后的任务
    updated_task = data_manager.get_task_by_id(task_id)
    return task_to_response(updated_task)


@app.delete(
    "/tasks/{task_id}",
    response_model=SuccessResponse,
    summary="删除任务",
    description="删除指定任务",
    responses={
        200: {"description": "删除成功"},
        404: {"model": ErrorResponse, "description": "任务不存在"},
    }
)
async def delete_task(task_id: int):
    """
    删除任务
    
    - **task_id**: 任务ID
    """
    # 检查任务是否存在
    get_task_or_404(task_id)
    
    # 删除任务
    success, error = data_manager.delete_task(task_id)
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=error
        )
    
    return SuccessResponse(message=f"任务 {task_id} 已删除", task_id=task_id)


@app.patch(
    "/tasks/{task_id}/complete",
    response_model=TaskResponse,
    summary="标记任务完成",
    description="将任务标记为已完成状态",
    responses={
        200: {"description": "标记成功"},
        404: {"model": ErrorResponse, "description": "任务不存在"},
    }
)
async def complete_task(task_id: int):
    """
    标记任务为已完成
    
    - **task_id**: 任务ID
    """
    # 检查任务是否存在
    get_task_or_404(task_id)
    
    # 标记完成
    success, error = data_manager.mark_completed(task_id)
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=error
        )
    
    task = data_manager.get_task_by_id(task_id)
    return task_to_response(task)


# 健康检查端点
@app.get(
    "/health",
    summary="健康检查",
    description="检查 API 服务状态",
)
async def health_check():
    """健康检查端点"""
    return {"status": "healthy", "tasks_count": len(data_manager.get_all_tasks())}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
