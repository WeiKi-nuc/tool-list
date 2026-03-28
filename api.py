"""
FastAPI REST API 服务
提供 Todo List 管理的 RESTful 接口
"""
from fastapi import FastAPI, HTTPException, Query, Path
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field, field_validator
from typing import List, Optional, Dict, Any
from datetime import datetime

from utils.config import (
    DEFAULT_CATEGORY,
    STATUS_PENDING,
    STATUS_COMPLETED,
    PRIORITY_MIN,
    PRIORITY_MAX,
    VALID_CATEGORIES,
    DATETIME_FORMAT,
)
from data_manager import DataManager
from utils.validators import validate_date


class TaskBase(BaseModel):
    """任务基础模型"""
    description: str = Field(..., min_length=1, description="任务描述")
    priority: int = Field(3, ge=PRIORITY_MIN, le=PRIORITY_MAX, description="优先级 (1-5)")
    due_date: str = Field("", description="截止日期 (YYYY-MM-DD)")
    category: str = Field(DEFAULT_CATEGORY, description="类别")

    @field_validator("due_date")
    def check_due_date(cls, v: str) -> str:
        """验证截止日期格式"""
        if v:
            valid, formatted_date, error = validate_date(v)
            if not valid:
                raise ValueError(error)
            return formatted_date
        return v

    @field_validator("category")
    def check_category(cls, v: str) -> str:
        """验证类别"""
        if v and v.strip() and v not in VALID_CATEGORIES:
            return DEFAULT_CATEGORY
        return v.strip() if v and v.strip() else DEFAULT_CATEGORY


class TaskCreate(TaskBase):
    """创建任务请求模型"""
    pass


class TaskUpdate(TaskBase):
    """更新任务请求模型"""
    description: Optional[str] = Field(None, min_length=1, description="任务描述")
    priority: Optional[int] = Field(None, ge=PRIORITY_MIN, le=PRIORITY_MAX, description="优先级 (1-5)")
    due_date: Optional[str] = Field(None, description="截止日期 (YYYY-MM-DD)")
    category: Optional[str] = Field(None, description="类别")


class TaskResponse(TaskBase):
    """任务响应模型"""
    id: int = Field(..., description="任务ID")
    status: str = Field(..., description="状态")
    created_at: str = Field(..., description="创建时间")

    class Config:
        orm_mode = True
        from_attributes = True


class MessageResponse(BaseModel):
    """消息响应模型"""
    message: str
    task_id: Optional[int] = None


app = FastAPI(
    title="Todo List API",
    description="一个用于管理任务的 RESTful API 服务",
    version="1.0.0",
)

# 数据管理器实例
data_manager = DataManager()


def task_to_response(task) -> TaskResponse:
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


@app.post("/tasks", response_model=TaskResponse, status_code=201, summary="创建新任务")
def create_task(task: TaskCreate):
    """
    创建一个新的待办任务
    
    - **description**: 任务描述，不能为空
    - **priority**: 优先级，范围 1-5，默认为 3
    - **due_date**: 截止日期，格式为 YYYY-MM-DD，可选
    - **category**: 任务类别，可选值：工作/学习/生活/其他/未分类
    """
    success, task_id, error = data_manager.add_task(
        description=task.description,
        priority=task.priority,
        due_date=task.due_date,
        category=task.category,
    )
    
    if not success:
        raise HTTPException(status_code=400, detail=error)
    
    new_task = data_manager.get_task_by_id(task_id)
    return task_to_response(new_task)


@app.get("/tasks", response_model=List[TaskResponse], summary="获取任务列表")
def get_tasks(
    category: Optional[str] = Query(None, description="按类别筛选"),
    status: Optional[str] = Query(None, description="按状态筛选 (pending/completed)"),
    sort_by: Optional[str] = Query(None, description="排序方式 (id/priority/due_date/created_at)"),
):
    """
    获取任务列表，支持筛选和排序
    
    - **category**: 可选，按类别筛选
    - **status**: 可选，按状态筛选，可选值：pending/completed
    - **sort_by**: 可选，排序方式，可选值：id/priority/due_date/created_at
    """
    tasks = data_manager.get_all_tasks()
    
    # 按类别筛选
    if category:
        tasks = [t for t in tasks if t.category == category]
    
    # 按状态筛选
    if status:
        if status not in [STATUS_PENDING, STATUS_COMPLETED]:
            raise HTTPException(status_code=400, detail=f"无效的状态值，必须是 {STATUS_PENDING} 或 {STATUS_COMPLETED}")
        tasks = [t for t in tasks if t.status == status]
    
    # 排序
    if sort_by:
        if sort_by == "id":
            tasks.sort(key=lambda x: x.id)
        elif sort_by == "priority":
            tasks.sort(key=lambda x: x.priority)
        elif sort_by == "due_date":
            tasks.sort(key=lambda x: x.due_date if x.due_date else "9999-99-99")
        elif sort_by == "created_at":
            tasks.sort(key=lambda x: x.created_at)
        else:
            raise HTTPException(status_code=400, detail="无效的排序字段")
    
    return [task_to_response(t) for t in tasks]


@app.get("/tasks/search", response_model=List[TaskResponse], summary="搜索任务")
def search_tasks(
    keyword: str = Query(..., min_length=1, description="搜索关键词"),
    category: Optional[str] = Query(None, description="按类别筛选"),
):
    """
    搜索包含指定关键词的任务
    
    - **keyword**: 搜索关键词
    - **category**: 可选，按类别筛选
    """
    tasks = data_manager.get_all_tasks()
    
    # 按关键词搜索
    keyword_lower = keyword.lower()
    tasks = [t for t in tasks if keyword_lower in t.description.lower()]
    
    # 按类别筛选
    if category:
        tasks = [t for t in tasks if t.category == category]
    
    return [task_to_response(t) for t in tasks]


@app.get("/tasks/export", response_class=PlainTextResponse, summary="导出任务为 Markdown")
def export_tasks():
    """
    将所有任务导出为 Markdown 格式
    """
    tasks = data_manager.get_all_tasks()
    
    if not tasks:
        return "# Todo List\n\n暂无任务\n"
    
    # 按类别分组
    category_tasks: Dict[str, List] = {}
    for task in tasks:
        if task.category not in category_tasks:
            category_tasks[task.category] = []
        category_tasks[task.category].append(task)
    
    # 生成 Markdown
    markdown = "# Todo List\n\n"
    markdown += f"生成时间: {datetime.now().strftime(DATETIME_FORMAT)}\n\n"
    
    for category, category_tasks_list in category_tasks.items():
        markdown += f"## {category}\n\n"
        
        pending_tasks = [t for t in category_tasks_list if not t.is_completed()]
        completed_tasks = [t for t in category_tasks_list if t.is_completed()]
        
        if pending_tasks:
            markdown += "### 进行中\n\n"
            for task in pending_tasks:
                priority_str = "⭐" * task.priority
                due_date_str = f" (截止: {task.due_date})" if task.due_date else ""
                markdown += f"- [ ] **{task.description}** (ID: {task.id}) [{priority_str}]{due_date_str}\n"
            markdown += "\n"
        
        if completed_tasks:
            markdown += "### 已完成\n\n"
            for task in completed_tasks:
                priority_str = "⭐" * task.priority
                markdown += f"- [x] ~~{task.description}~~ (ID: {task.id}) [{priority_str}]\n"
            markdown += "\n"
    
    return markdown


@app.get("/tasks/{task_id}", response_model=TaskResponse, summary="获取单个任务详情")
def get_task(task_id: int = Path(..., gt=0, description="任务ID")):
    """
    根据任务ID获取单个任务的详细信息
    
    - **task_id**: 任务ID，必须是正整数
    """
    task = data_manager.get_task_by_id(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail=f"任务ID {task_id} 不存在")
    
    return task_to_response(task)


@app.put("/tasks/{task_id}", response_model=TaskResponse, summary="更新任务")
def update_task(task_id: int, task_update: TaskUpdate):
    """
    更新指定任务的信息
    
    - **task_id**: 任务ID
    - **description**: 新的任务描述（可选）
    - **priority**: 新的优先级（可选）
    - **due_date**: 新的截止日期（可选）
    - **category**: 新的类别（可选）
    """
    task = data_manager.get_task_by_id(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail=f"任务ID {task_id} 不存在")
    
    success, error = data_manager.update_task(
        task_id=task_id,
        description=task_update.description,
        priority=task_update.priority,
        due_date=task_update.due_date,
        category=task_update.category,
    )
    
    if not success:
        raise HTTPException(status_code=400, detail=error)
    
    updated_task = data_manager.get_task_by_id(task_id)
    return task_to_response(updated_task)


@app.delete("/tasks/{task_id}", response_model=MessageResponse, summary="删除任务")
def delete_task(task_id: int = Path(..., gt=0, description="任务ID")):
    """
    删除指定的任务
    
    - **task_id**: 任务ID
    """
    success, error = data_manager.delete_task(task_id)
    if not success:
        raise HTTPException(status_code=404, detail=error)
    
    return MessageResponse(message=f"任务ID {task_id} 已成功删除", task_id=task_id)


@app.patch("/tasks/{task_id}/complete", response_model=TaskResponse, summary="标记任务完成")
def mark_task_completed(task_id: int = Path(..., gt=0, description="任务ID")):
    """
    将指定任务标记为已完成状态
    
    - **task_id**: 任务ID
    """
    task = data_manager.get_task_by_id(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail=f"任务ID {task_id} 不存在")
    
    if task.is_completed():
        raise HTTPException(status_code=400, detail="任务已经是已完成状态")
    
    success, error = data_manager.mark_completed(task_id)
    if not success:
        raise HTTPException(status_code=400, detail=error)
    
    completed_task = data_manager.get_task_by_id(task_id)
    return task_to_response(completed_task)
