"""
测试文件
包含单元测试、API 集成测试、边界测试和错误处理测试
"""
import os
import json
import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock

from api import app
from core_task import Task, create_task
from data_manager import DataManager
from utils.config import (
    DEFAULT_CATEGORY,
    STATUS_PENDING,
    STATUS_COMPLETED,
    PRIORITY_MIN,
    PRIORITY_MAX,
    DATA_FILE,
)

client = TestClient(app)


# ==================== 单元测试 ====================

class TestTaskClass:
    """测试 Task 类"""

    def test_task_creation_defaults(self):
        """测试使用默认值创建任务"""
        task = Task(task_id=1, description="测试任务")
        assert task.id == 1
        assert task.description == "测试任务"
        assert task.priority == 3
        assert task.due_date == ""
        assert task.category == DEFAULT_CATEGORY
        assert task.status == STATUS_PENDING
        assert task.created_at is not None

    def test_task_creation_with_params(self):
        """测试使用参数创建任务"""
        task = Task(
            task_id=2,
            description="完整测试任务",
            priority=5,
            due_date="2024-12-31",
            category="工作",
            status=STATUS_PENDING,
            created_at="2024-01-01 10:00:00",
        )
        assert task.id == 2
        assert task.description == "完整测试任务"
        assert task.priority == 5
        assert task.due_date == "2024-12-31"
        assert task.category == "工作"
        assert task.status == STATUS_PENDING
        assert task.created_at == "2024-01-01 10:00:00"

    def test_task_to_dict(self):
        """测试任务转换为字典"""
        task = Task(task_id=1, description="测试任务", priority=2, category="学习")
        task_dict = task.to_dict()
        assert task_dict["id"] == 1
        assert task_dict["description"] == "测试任务"
        assert task_dict["priority"] == 2
        assert task_dict["category"] == "学习"

    def test_task_from_dict(self):
        """测试从字典创建任务"""
        task_data = {
            "id": 3,
            "description": "从字典创建的任务",
            "priority": 4,
            "due_date": "2024-06-01",
            "category": "生活",
            "status": STATUS_COMPLETED,
            "created_at": "2024-01-15 08:30:00",
        }
        task = Task.from_dict(task_data)
        assert task.id == 3
        assert task.description == "从字典创建的任务"
        assert task.priority == 4
        assert task.category == "生活"
        assert task.status == STATUS_COMPLETED

    def test_task_update(self):
        """测试更新任务"""
        task = Task(task_id=1, description="原始描述")
        task.update(description="新描述", priority=5, category="工作")
        assert task.description == "新描述"
        assert task.priority == 5
        assert task.category == "工作"

    def test_mark_completed(self):
        """测试标记任务完成"""
        task = Task(task_id=1, description="测试任务")
        assert not task.is_completed()
        task.mark_completed()
        assert task.is_completed()
        assert task.status == STATUS_COMPLETED

    def test_mark_pending(self):
        """测试标记任务待办"""
        task = Task(task_id=1, description="测试任务", status=STATUS_COMPLETED)
        assert task.is_completed()
        task.mark_pending()
        assert not task.is_completed()


class TestCreateTaskFunction:
    """测试 create_task 函数"""

    def test_create_valid_task(self):
        """测试创建有效任务"""
        success, task, error = create_task(
            task_id=1,
            description="有效任务",
            priority=3,
            due_date="2024-12-31",
            category="工作",
        )
        assert success is True
        assert task is not None
        assert error == ""
        assert task.description == "有效任务"

    def test_create_task_empty_description(self):
        """测试创建任务时描述为空"""
        success, task, error = create_task(
            task_id=1,
            description="",
            priority=3,
        )
        assert success is False
        assert task is None
        assert "不能为空" in error

    def test_create_task_invalid_priority(self):
        """测试创建任务时优先级无效"""
        success, task, error = create_task(
            task_id=1,
            description="测试任务",
            priority=10,  # 无效优先级
        )
        assert success is False
        assert task is None
        assert "优先级必须在" in error

    def test_create_task_invalid_date(self):
        """测试创建任务时日期无效"""
        success, task, error = create_task(
            task_id=1,
            description="测试任务",
            due_date="2024/12/31",  # 错误格式
        )
        assert success is False
        assert task is None
        assert "日期格式" in error


class TestDataManager:
    """测试 DataManager 类"""

    @pytest.fixture(autouse=True)
    def setup_and_teardown(self):
        """测试前后清理数据文件"""
        # 测试前删除数据文件
        if os.path.exists(DATA_FILE):
            os.remove(DATA_FILE)
        yield
        # 测试后删除数据文件
        if os.path.exists(DATA_FILE):
            os.remove(DATA_FILE)

    def test_initialization(self):
        """测试 DataManager 初始化"""
        dm = DataManager()
        assert dm.tasks == []
        assert dm._next_id == 1

    def test_add_task(self):
        """测试添加任务"""
        dm = DataManager()
        success, task_id, error = dm.add_task(description="测试任务")
        assert success is True
        assert task_id == 1
        assert error == ""
        assert len(dm.tasks) == 1

    def test_get_task_by_id(self):
        """测试通过ID获取任务"""
        dm = DataManager()
        dm.add_task(description="任务1")
        dm.add_task(description="任务2")
        task = dm.get_task_by_id(1)
        assert task is not None
        assert task.description == "任务1"
        assert dm.get_task_by_id(999) is None

    def test_get_all_tasks(self):
        """测试获取所有任务"""
        dm = DataManager()
        dm.add_task(description="任务1")
        dm.add_task(description="任务2")
        tasks = dm.get_all_tasks()
        assert len(tasks) == 2

    def test_delete_task(self):
        """测试删除任务"""
        dm = DataManager()
        dm.add_task(description="要删除的任务")
        success, error = dm.delete_task(1)
        assert success is True
        assert error == ""
        assert len(dm.tasks) == 0

    def test_delete_nonexistent_task(self):
        """测试删除不存在的任务"""
        dm = DataManager()
        success, error = dm.delete_task(999)
        assert success is False
        assert "不存在" in error

    def test_update_task(self):
        """测试更新任务"""
        dm = DataManager()
        dm.add_task(description="原始任务")
        success, error = dm.update_task(1, description="更新后的任务", priority=5)
        assert success is True
        assert error == ""
        task = dm.get_task_by_id(1)
        assert task.description == "更新后的任务"
        assert task.priority == 5

    def test_mark_completed(self):
        """测试标记任务完成"""
        dm = DataManager()
        dm.add_task(description="待完成任务")
        success, error = dm.mark_completed(1)
        assert success is True
        assert error == ""
        task = dm.get_task_by_id(1)
        assert task.is_completed()

    def test_task_exists(self):
        """测试任务存在检查"""
        dm = DataManager()
        dm.add_task(description="测试任务")
        assert dm.task_exists(1) is True
        assert dm.task_exists(999) is False

    def test_persistence(self):
        """测试数据持久化"""
        dm1 = DataManager()
        dm1.add_task(description="持久化测试任务")
        
        # 创建新的 DataManager 实例，应该加载相同的数据
        dm2 = DataManager()
        assert len(dm2.tasks) == 1
        assert dm2.tasks[0].description == "持久化测试任务"


# ==================== API 集成测试 ====================

class TestAPIBasics:
    """API 基础测试"""

    @pytest.fixture(autouse=True)
    def setup_and_teardown(self):
        """测试前后清理数据文件"""
        if os.path.exists(DATA_FILE):
            os.remove(DATA_FILE)
        # 重新初始化数据管理器
        from api import data_manager
        data_manager.__init__()
        yield
        if os.path.exists(DATA_FILE):
            os.remove(DATA_FILE)

    def test_root_endpoint(self):
        """测试根端点（应该重定向到文档）"""
        response = client.get("/")
        assert response.status_code in [200, 307, 404]  # FastAPI 根端点默认行为

    def test_api_docs(self):
        """测试 API 文档"""
        response = client.get("/docs")
        assert response.status_code == 200
        response = client.get("/openapi.json")
        assert response.status_code == 200


class TestTaskEndpoints:
    """任务端点测试"""

    @pytest.fixture(autouse=True)
    def setup_and_teardown(self):
        """测试前后清理数据文件"""
        if os.path.exists(DATA_FILE):
            os.remove(DATA_FILE)
        # 重新初始化数据管理器
        from api import data_manager
        data_manager.__init__()
        yield
        if os.path.exists(DATA_FILE):
            os.remove(DATA_FILE)

    def test_create_task(self):
        """测试创建任务"""
        response = client.post(
            "/tasks",
            json={"description": "API测试任务", "priority": 3, "category": "工作"},
        )
        assert response.status_code == 201
        data = response.json()
        assert data["description"] == "API测试任务"
        assert data["id"] == 1

    def test_get_tasks(self):
        """测试获取任务列表"""
        # 创建一些测试任务
        client.post("/tasks", json={"description": "任务1"})
        client.post("/tasks", json={"description": "任务2"})
        
        response = client.get("/tasks")
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 2

    def test_get_task_by_id(self):
        """测试获取单个任务"""
        # 创建任务
        create_response = client.post("/tasks", json={"description": "单个任务测试"})
        task_id = create_response.json()["id"]
        
        # 获取任务
        response = client.get(f"/tasks/{task_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == task_id
        assert data["description"] == "单个任务测试"

    def test_update_task(self):
        """测试更新任务"""
        create_response = client.post("/tasks", json={"description": "原始描述"})
        task_id = create_response.json()["id"]
        
        response = client.put(
            f"/tasks/{task_id}",
            json={"description": "更新后的描述", "priority": 5},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["description"] == "更新后的描述"
        assert data["priority"] == 5

    def test_delete_task(self):
        """测试删除任务"""
        create_response = client.post("/tasks", json={"description": "待删除任务"})
        task_id = create_response.json()["id"]
        
        response = client.delete(f"/tasks/{task_id}")
        assert response.status_code == 200
        # 验证任务已删除
        get_response = client.get(f"/tasks/{task_id}")
        assert get_response.status_code == 404

    def test_mark_task_completed(self):
        """测试标记任务完成"""
        create_response = client.post("/tasks", json={"description": "待完成任务"})
        task_id = create_response.json()["id"]
        
        response = client.patch(f"/tasks/{task_id}/complete")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == STATUS_COMPLETED

    def test_search_tasks(self):
        """测试搜索任务"""
        client.post("/tasks", json={"description": "购买牛奶", "category": "生活"})
        client.post("/tasks", json={"description": "完成工作报告", "category": "工作"})
        client.post("/tasks", json={"description": "购买面包", "category": "生活"})
        
        # 搜索包含"购买"的任务
        response = client.get("/tasks/search?keyword=购买")
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 2
        
        # 搜索带类别筛选
        response = client.get("/tasks/search?keyword=购买&category=生活")
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 2

    def test_export_tasks(self):
        """测试导出任务"""
        client.post("/tasks", json={"description": "导出测试任务"})
        
        response = client.get("/tasks/export")
        assert response.status_code == 200
        assert response.headers["content-type"] == "text/plain; charset=utf-8"
        content = response.text
        assert "# Todo List" in content
        assert "导出测试任务" in content


class TestFilterAndSort:
    """测试筛选和排序功能"""

    @pytest.fixture(autouse=True)
    def setup_and_teardown(self):
        """测试前后清理数据文件"""
        if os.path.exists(DATA_FILE):
            os.remove(DATA_FILE)
        from api import data_manager
        data_manager.__init__()
        # 创建测试数据
        client.post("/tasks", json={"description": "工作任务1", "category": "工作", "priority": 5})
        client.post("/tasks", json={"description": "生活任务1", "category": "生活", "priority": 3})
        client.post("/tasks", json={"description": "工作任务2", "category": "工作", "priority": 1})
        yield
        if os.path.exists(DATA_FILE):
            os.remove(DATA_FILE)

    def test_filter_by_category(self):
        """测试按类别筛选"""
        response = client.get("/tasks?category=工作")
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 2
        for task in data:
            assert task["category"] == "工作"

    def test_filter_by_status(self):
        """测试按状态筛选"""
        # 标记一个任务为已完成
        client.patch("/tasks/1/complete")
        
        response = client.get("/tasks?status=completed")
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 1
        assert data[0]["status"] == STATUS_COMPLETED

    def test_sort_by_priority(self):
        """测试按优先级排序"""
        response = client.get("/tasks?sort_by=priority")
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 3
        # 优先级升序
        assert data[0]["priority"] <= data[1]["priority"] <= data[2]["priority"]


# ==================== 边界测试 ====================

class TestBoundaryConditions:
    """边界条件测试"""

    @pytest.fixture(autouse=True)
    def setup_and_teardown(self):
        """测试前后清理数据文件"""
        if os.path.exists(DATA_FILE):
            os.remove(DATA_FILE)
        from api import data_manager
        data_manager.__init__()
        yield
        if os.path.exists(DATA_FILE):
            os.remove(DATA_FILE)

    def test_priority_boundaries(self):
        """测试优先级边界值"""
        # 最小优先级
        response = client.post("/tasks", json={"description": "最低优先级", "priority": PRIORITY_MIN})
        assert response.status_code == 201
        assert response.json()["priority"] == PRIORITY_MIN
        
        # 最大优先级
        response = client.post("/tasks", json={"description": "最高优先级", "priority": PRIORITY_MAX})
        assert response.status_code == 201
        assert response.json()["priority"] == PRIORITY_MAX

    def test_empty_task_list(self):
        """测试空任务列表"""
        response = client.get("/tasks")
        assert response.status_code == 200
        assert response.json() == []
        
        # 空列表导出
        export_response = client.get("/tasks/export")
        assert export_response.status_code == 200
        assert "暂无任务" in export_response.text

    def test_invalid_task_id(self):
        """测试无效任务ID"""
        # 不存在的任务ID
        response = client.get("/tasks/999")
        assert response.status_code == 404
        
        # 负数ID
        response = client.get("/tasks/-1")
        assert response.status_code == 422  # Pydantic 验证错误

    def test_long_description(self):
        """测试长任务描述"""
        long_description = "这是一个非常长的任务描述，" * 100
        response = client.post("/tasks", json={"description": long_description})
        assert response.status_code == 201
        assert response.json()["description"] == long_description


# ==================== 错误处理测试 ====================

class TestErrorHandling:
    """错误处理测试"""

    @pytest.fixture(autouse=True)
    def setup_and_teardown(self):
        """测试前后清理数据文件"""
        if os.path.exists(DATA_FILE):
            os.remove(DATA_FILE)
        from api import data_manager
        data_manager.__init__()
        yield
        if os.path.exists(DATA_FILE):
            os.remove(DATA_FILE)

    def test_create_task_empty_description(self):
        """测试创建任务时描述为空"""
        response = client.post("/tasks", json={"description": ""})
        assert response.status_code == 422  # Pydantic 验证错误

    def test_create_task_invalid_priority(self):
        """测试创建任务时优先级无效"""
        # 优先级过低
        response = client.post("/tasks", json={"description": "测试", "priority": 0})
        assert response.status_code == 422
        
        # 优先级过高
        response = client.post("/tasks", json={"description": "测试", "priority": 10})
        assert response.status_code == 422

    def test_create_task_invalid_date_format(self):
        """测试创建任务时日期格式无效"""
        response = client.post("/tasks", json={"description": "测试", "due_date": "2024/12/31"})
        assert response.status_code == 422

    def test_get_nonexistent_task(self):
        """测试获取不存在的任务"""
        response = client.get("/tasks/999")
        assert response.status_code == 404
        assert "不存在" in response.json()["detail"]

    def test_update_nonexistent_task(self):
        """测试更新不存在的任务"""
        response = client.put("/tasks/999", json={"description": "更新"})
        assert response.status_code == 404

    def test_delete_nonexistent_task(self):
        """测试删除不存在的任务"""
        response = client.delete("/tasks/999")
        assert response.status_code == 404

    def test_complete_already_completed_task(self):
        """测试重复标记已完成的任务"""
        create_response = client.post("/tasks", json={"description": "测试"})
        task_id = create_response.json()["id"]
        
        # 第一次标记完成
        client.patch(f"/tasks/{task_id}/complete")
        
        # 第二次标记完成
        response = client.patch(f"/tasks/{task_id}/complete")
        assert response.status_code == 400
        assert "已经是已完成状态" in response.json()["detail"]

    def test_invalid_filter_status(self):
        """测试无效的状态筛选值"""
        response = client.get("/tasks?status=invalid_status")
        assert response.status_code == 400

    def test_invalid_sort_field(self):
        """测试无效的排序字段"""
        response = client.get("/tasks?sort_by=invalid_field")
        assert response.status_code == 400

    def test_search_empty_keyword(self):
        """测试搜索空关键词"""
        response = client.get("/tasks/search?keyword=")
        assert response.status_code == 422
