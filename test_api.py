"""
FastAPI API 测试模块
包含单元测试和 API 集成测试
"""
import json
import os
import sys
import tempfile
import shutil
from datetime import datetime
from typing import Generator

import pytest
from fastapi.testclient import TestClient

# 确保导入路径正确
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core_task import Task, create_task
from utils.config import (
    STATUS_PENDING,
    STATUS_COMPLETED,
    DEFAULT_CATEGORY,
    PRIORITY_MIN,
    PRIORITY_MAX,
)

# ============ Fixtures ============

@pytest.fixture
def temp_data_dir() -> Generator[str, None, None]:
    """创建临时数据目录"""
    temp_dir = tempfile.mkdtemp()
    yield temp_dir
    shutil.rmtree(temp_dir, ignore_errors=True)


@pytest.fixture
def mock_data_manager(temp_data_dir, monkeypatch):
    """创建使用临时目录的 DataManager"""
    # 在导入 DataManager 之前修改配置
    import utils.config as config
    monkeypatch.setattr(config, "SOURCE_DATA_DIR", temp_data_dir)
    monkeypatch.setattr(config, "OUTPUT_BUILD_DIR", os.path.join(temp_data_dir, "output"))
    monkeypatch.setattr(config, "DATA_FILE", os.path.join(temp_data_dir, "todos.json"))
    
    # 重新导入 DataManager 以使用新的配置
    import importlib
    import data_manager as dm_module
    importlib.reload(dm_module)
    
    # 创建新的 DataManager 实例
    dm = dm_module.DataManager()
    return dm


@pytest.fixture
def client(mock_data_manager, monkeypatch) -> TestClient:
    """创建测试客户端"""
    # 重新导入 api 模块以使用新的 DataManager
    import importlib
    import api as api_module
    importlib.reload(api_module)
    
    # 替换全局 data_manager
    monkeypatch.setattr(api_module, "data_manager", mock_data_manager)
    
    return TestClient(api_module.app)


@pytest.fixture
def sample_task_data() -> dict:
    """示例任务数据"""
    return {
        "description": "测试任务",
        "priority": 3,
        "due_date": "2024-12-31",
        "category": "工作",
    }


# ============ 单元测试: Task 类 ============

class TestTaskUnit:
    """Task 类单元测试"""
    
    def test_task_creation(self):
        """测试任务创建"""
        task = Task(
            task_id=1,
            description="测试任务",
            priority=3,
            due_date="2024-12-31",
            category="工作",
        )
        assert task.id == 1
        assert task.description == "测试任务"
        assert task.priority == 3
        assert task.due_date == "2024-12-31"
        assert task.category == "工作"
        assert task.status == STATUS_PENDING
        assert task.created_at is not None
    
    def test_task_default_values(self):
        """测试任务默认值"""
        task = Task(task_id=1, description="测试")
        assert task.priority == 3
        assert task.due_date == ""
        assert task.category == DEFAULT_CATEGORY
        assert task.status == STATUS_PENDING
    
    def test_task_to_dict(self):
        """测试任务转换为字典"""
        task = Task(
            task_id=1,
            description="测试任务",
            priority=5,
            due_date="2024-12-31",
            category="学习",
        )
        data = task.to_dict()
        assert data["id"] == 1
        assert data["description"] == "测试任务"
        assert data["priority"] == 5
        assert data["due_date"] == "2024-12-31"
        assert data["category"] == "学习"
        assert data["status"] == STATUS_PENDING
        assert "created_at" in data
    
    def test_task_from_dict(self):
        """测试从字典创建任务"""
        data = {
            "id": 1,
            "description": "测试任务",
            "priority": 2,
            "due_date": "2024-06-15",
            "category": "生活",
            "status": STATUS_COMPLETED,
            "created_at": "2024-01-01 10:00:00",
        }
        task = Task.from_dict(data)
        assert task.id == 1
        assert task.description == "测试任务"
        assert task.priority == 2
        assert task.due_date == "2024-06-15"
        assert task.category == "生活"
        assert task.status == STATUS_COMPLETED
        assert task.created_at == "2024-01-01 10:00:00"
    
    def test_task_update(self):
        """测试任务更新"""
        task = Task(task_id=1, description="原始描述")
        task.update(
            description="新描述",
            priority=5,
            due_date="2024-12-31",
            category="其他",
        )
        assert task.description == "新描述"
        assert task.priority == 5
        assert task.due_date == "2024-12-31"
        assert task.category == "其他"
    
    def test_task_partial_update(self):
        """测试任务部分更新"""
        task = Task(task_id=1, description="描述", priority=3, category="工作")
        task.update(priority=1)
        assert task.description == "描述"
        assert task.priority == 1
        assert task.category == "工作"
    
    def test_task_mark_completed(self):
        """测试标记任务完成"""
        task = Task(task_id=1, description="测试")
        assert task.status == STATUS_PENDING
        task.mark_completed()
        assert task.status == STATUS_COMPLETED
        assert task.is_completed() is True
    
    def test_task_mark_pending(self):
        """测试标记任务待办"""
        task = Task(task_id=1, description="测试")
        task.mark_completed()
        assert task.status == STATUS_COMPLETED
        task.mark_pending()
        assert task.status == STATUS_PENDING
        assert task.is_completed() is False
    
    def test_task_repr(self):
        """测试任务字符串表示"""
        task = Task(task_id=1, description="测试任务", priority=3)
        repr_str = repr(task)
        assert "Task" in repr_str
        assert "id=1" in repr_str
        assert "测试任务" in repr_str
        assert "priority=3" in repr_str


class TestCreateTask:
    """create_task 函数测试"""
    
    def test_create_task_success(self):
        """测试成功创建任务"""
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
        assert task.id == 1
    
    def test_create_task_empty_description(self):
        """测试空描述创建任务失败"""
        success, task, error = create_task(
            task_id=1,
            description="",
            priority=3,
        )
        assert success is False
        assert task is None
        assert "不能为空" in error
    
    def test_create_task_invalid_priority_low(self):
        """测试优先级过低"""
        success, task, error = create_task(
            task_id=1,
            description="测试",
            priority=0,
        )
        assert success is False
        assert "必须在" in error
    
    def test_create_task_invalid_priority_high(self):
        """测试优先级过高"""
        success, task, error = create_task(
            task_id=1,
            description="测试",
            priority=6,
        )
        assert success is False
        assert "必须在" in error
    
    def test_create_task_boundary_priority_min(self):
        """测试最小边界优先级"""
        success, task, error = create_task(
            task_id=1,
            description="测试",
            priority=PRIORITY_MIN,
        )
        assert success is True
        assert task.priority == PRIORITY_MIN
    
    def test_create_task_boundary_priority_max(self):
        """测试最大边界优先级"""
        success, task, error = create_task(
            task_id=1,
            description="测试",
            priority=PRIORITY_MAX,
        )
        assert success is True
        assert task.priority == PRIORITY_MAX
    
    def test_create_task_invalid_date(self):
        """测试无效日期"""
        success, task, error = create_task(
            task_id=1,
            description="测试",
            due_date="invalid-date",
        )
        assert success is False
        assert "格式" in error or "无效" in error


# ============ 单元测试: DataManager 类 ============

class TestDataManagerUnit:
    """DataManager 类单元测试"""
    
    def test_add_task_success(self, mock_data_manager):
        """测试成功添加任务"""
        dm = mock_data_manager
        success, task_id, error = dm.add_task(
            description="新任务",
            priority=3,
            due_date="2024-12-31",
            category="工作",
        )
        assert success is True
        assert task_id is not None
        assert error == ""
        assert dm.task_exists(task_id)
    
    def test_add_task_empty_description(self, mock_data_manager):
        """测试添加空描述任务失败"""
        dm = mock_data_manager
        success, task_id, error = dm.add_task(description="")
        assert success is False
        assert task_id is None
        assert "不能为空" in error
    
    def test_get_task_by_id(self, mock_data_manager):
        """测试根据ID获取任务"""
        dm = mock_data_manager
        dm.add_task(description="任务1")
        dm.add_task(description="任务2")
        
        task = dm.get_task_by_id(1)
        assert task is not None
        assert task.description == "任务1"
        
        task = dm.get_task_by_id(2)
        assert task is not None
        assert task.description == "任务2"
        
        task = dm.get_task_by_id(999)
        assert task is None
    
    def test_get_all_tasks(self, mock_data_manager):
        """测试获取所有任务"""
        dm = mock_data_manager
        assert len(dm.get_all_tasks()) == 0
        
        dm.add_task(description="任务1")
        dm.add_task(description="任务2")
        
        tasks = dm.get_all_tasks()
        assert len(tasks) == 2
    
    def test_delete_task_success(self, mock_data_manager):
        """测试成功删除任务"""
        dm = mock_data_manager
        dm.add_task(description="待删除任务")
        
        success, error = dm.delete_task(1)
        assert success is True
        assert error == ""
        assert dm.get_task_by_id(1) is None
    
    def test_delete_task_not_found(self, mock_data_manager):
        """测试删除不存在的任务"""
        dm = mock_data_manager
        success, error = dm.delete_task(999)
        assert success is False
        assert "不存在" in error
    
    def test_update_task_success(self, mock_data_manager):
        """测试成功更新任务"""
        dm = mock_data_manager
        dm.add_task(description="原始描述", priority=3)
        
        success, error = dm.update_task(
            task_id=1,
            description="新描述",
            priority=5,
        )
        assert success is True
        
        task = dm.get_task_by_id(1)
        assert task.description == "新描述"
        assert task.priority == 5
    
    def test_update_task_not_found(self, mock_data_manager):
        """测试更新不存在的任务"""
        dm = mock_data_manager
        success, error = dm.update_task(task_id=999, description="新描述")
        assert success is False
        assert "不存在" in error
    
    def test_update_task_empty_description(self, mock_data_manager):
        """测试更新为空描述失败"""
        dm = mock_data_manager
        dm.add_task(description="原始描述")
        
        success, error = dm.update_task(task_id=1, description="")
        assert success is False
        assert "不能为空" in error
    
    def test_mark_completed(self, mock_data_manager):
        """测试标记任务完成"""
        dm = mock_data_manager
        dm.add_task(description="测试任务")
        
        success, error = dm.mark_completed(1)
        assert success is True
        
        task = dm.get_task_by_id(1)
        assert task.status == STATUS_COMPLETED
    
    def test_mark_completed_not_found(self, mock_data_manager):
        """测试标记不存在的任务完成"""
        dm = mock_data_manager
        success, error = dm.mark_completed(999)
        assert success is False
        assert "不存在" in error
    
    def test_task_exists(self, mock_data_manager):
        """测试任务存在性检查"""
        dm = mock_data_manager
        assert dm.task_exists(1) is False
        
        dm.add_task(description="测试任务")
        assert dm.task_exists(1) is True
    
    def test_auto_increment_id(self, mock_data_manager):
        """测试ID自动递增"""
        dm = mock_data_manager
        _, id1, _ = dm.add_task(description="任务1")
        _, id2, _ = dm.add_task(description="任务2")
        _, id3, _ = dm.add_task(description="任务3")
        
        assert id2 == id1 + 1
        assert id3 == id2 + 1


# ============ API 集成测试 ============

class TestAPICreate:
    """创建任务 API 测试"""
    
    def test_create_task_success(self, client, sample_task_data):
        """测试成功创建任务"""
        response = client.post("/tasks", json=sample_task_data)
        assert response.status_code == 201
        
        data = response.json()
        assert data["description"] == sample_task_data["description"]
        assert data["priority"] == sample_task_data["priority"]
        assert data["category"] == sample_task_data["category"]
        assert data["status"] == STATUS_PENDING
        assert "id" in data
        assert "created_at" in data
    
    def test_create_task_minimal(self, client):
        """测试最小数据创建任务"""
        response = client.post("/tasks", json={"description": "简单任务"})
        assert response.status_code == 201
        
        data = response.json()
        assert data["description"] == "简单任务"
        assert data["priority"] == 3  # 默认值
        assert data["category"] == DEFAULT_CATEGORY
    
    def test_create_task_empty_description(self, client):
        """测试空描述创建任务失败"""
        response = client.post("/tasks", json={"description": ""})
        assert response.status_code == 422
    
    def test_create_task_missing_description(self, client):
        """测试缺少描述字段"""
        response = client.post("/tasks", json={"priority": 3})
        assert response.status_code == 422
    
    def test_create_task_invalid_priority_low(self, client):
        """测试优先级过低"""
        response = client.post("/tasks", json={
            "description": "测试",
            "priority": 0,
        })
        assert response.status_code == 422
    
    def test_create_task_invalid_priority_high(self, client):
        """测试优先级过高"""
        response = client.post("/tasks", json={
            "description": "测试",
            "priority": 6,
        })
        assert response.status_code == 422
    
    def test_create_task_boundary_priority(self, client):
        """测试边界优先级"""
        # 最小值
        response = client.post("/tasks", json={
            "description": "测试1",
            "priority": PRIORITY_MIN,
        })
        assert response.status_code == 201
        assert response.json()["priority"] == PRIORITY_MIN
        
        # 最大值
        response = client.post("/tasks", json={
            "description": "测试2",
            "priority": PRIORITY_MAX,
        })
        assert response.status_code == 201
        assert response.json()["priority"] == PRIORITY_MAX
    
    def test_create_task_invalid_date(self, client):
        """测试无效日期"""
        response = client.post("/tasks", json={
            "description": "测试",
            "due_date": "invalid-date",
        })
        assert response.status_code == 422


class TestAPIGet:
    """获取任务 API 测试"""
    
    def test_get_empty_tasks(self, client):
        """测试获取空任务列表"""
        response = client.get("/tasks")
        assert response.status_code == 200
        
        data = response.json()
        assert data["total"] == 0
        assert data["tasks"] == []
    
    def test_get_tasks(self, client):
        """测试获取任务列表"""
        # 创建几个任务
        client.post("/tasks", json={"description": "任务1", "priority": 1})
        client.post("/tasks", json={"description": "任务2", "priority": 3})
        client.post("/tasks", json={"description": "任务3", "priority": 5})
        
        response = client.get("/tasks")
        assert response.status_code == 200
        
        data = response.json()
        assert data["total"] == 3
        assert len(data["tasks"]) == 3
    
    def test_get_tasks_filter_by_category(self, client):
        """测试按类别筛选"""
        client.post("/tasks", json={"description": "工作1", "category": "工作"})
        client.post("/tasks", json={"description": "学习1", "category": "学习"})
        client.post("/tasks", json={"description": "工作2", "category": "工作"})
        
        response = client.get("/tasks?category=工作")
        assert response.status_code == 200
        
        data = response.json()
        assert data["total"] == 2
        for task in data["tasks"]:
            assert task["category"] == "工作"
    
    def test_get_tasks_filter_by_status(self, client):
        """测试按状态筛选"""
        client.post("/tasks", json={"description": "任务1"})
        client.post("/tasks", json={"description": "任务2"})
        client.patch("/tasks/1/complete")
        
        response = client.get("/tasks?status=pending")
        assert response.status_code == 200
        
        data = response.json()
        assert data["total"] == 1
        assert data["tasks"][0]["status"] == STATUS_PENDING
        
        response = client.get("/tasks?status=completed")
        data = response.json()
        assert data["total"] == 1
        assert data["tasks"][0]["status"] == STATUS_COMPLETED
    
    def test_get_tasks_sort_by_priority(self, client):
        """测试按优先级排序"""
        client.post("/tasks", json={"description": "任务1", "priority": 3})
        client.post("/tasks", json={"description": "任务2", "priority": 1})
        client.post("/tasks", json={"description": "任务3", "priority": 5})
        
        # 升序
        response = client.get("/tasks?sort_by=priority&order=asc")
        data = response.json()
        priorities = [t["priority"] for t in data["tasks"]]
        assert priorities == [1, 3, 5]
        
        # 降序
        response = client.get("/tasks?sort_by=priority&order=desc")
        data = response.json()
        priorities = [t["priority"] for t in data["tasks"]]
        assert priorities == [5, 3, 1]
    
    def test_get_single_task(self, client):
        """测试获取单个任务"""
        client.post("/tasks", json={"description": "测试任务", "priority": 4})
        
        response = client.get("/tasks/1")
        assert response.status_code == 200
        
        data = response.json()
        assert data["description"] == "测试任务"
        assert data["priority"] == 4
    
    def test_get_task_not_found(self, client):
        """测试获取不存在的任务"""
        response = client.get("/tasks/999")
        assert response.status_code == 404
        assert "不存在" in response.json()["detail"]


class TestAPIUpdate:
    """更新任务 API 测试"""
    
    def test_update_task_success(self, client):
        """测试成功更新任务"""
        client.post("/tasks", json={"description": "原始描述", "priority": 3})
        
        response = client.put("/tasks/1", json={
            "description": "新描述",
            "priority": 5,
            "category": "其他",
        })
        assert response.status_code == 200
        
        data = response.json()
        assert data["description"] == "新描述"
        assert data["priority"] == 5
        assert data["category"] == "其他"
    
    def test_update_task_partial(self, client):
        """测试部分更新任务"""
        client.post("/tasks", json={
            "description": "原始描述",
            "priority": 3,
            "category": "工作",
        })
        
        response = client.put("/tasks/1", json={"priority": 1})
        assert response.status_code == 200
        
        data = response.json()
        assert data["description"] == "原始描述"
        assert data["priority"] == 1
        assert data["category"] == "工作"
    
    def test_update_task_not_found(self, client):
        """测试更新不存在的任务"""
        response = client.put("/tasks/999", json={"description": "新描述"})
        assert response.status_code == 404
    
    def test_update_task_empty_description(self, client):
        """测试更新为空描述"""
        client.post("/tasks", json={"description": "原始描述"})
        
        response = client.put("/tasks/1", json={"description": ""})
        assert response.status_code == 422
    
    def test_update_task_invalid_priority(self, client):
        """测试更新为无效优先级"""
        client.post("/tasks", json={"description": "测试"})
        
        response = client.put("/tasks/1", json={"priority": 10})
        assert response.status_code == 422


class TestAPIDelete:
    """删除任务 API 测试"""
    
    def test_delete_task_success(self, client):
        """测试成功删除任务"""
        client.post("/tasks", json={"description": "待删除"})
        
        response = client.delete("/tasks/1")
        assert response.status_code == 200
        assert "已删除" in response.json()["message"]
        
        # 确认已删除
        response = client.get("/tasks/1")
        assert response.status_code == 404
    
    def test_delete_task_not_found(self, client):
        """测试删除不存在的任务"""
        response = client.delete("/tasks/999")
        assert response.status_code == 404


class TestAPIComplete:
    """完成任务 API 测试"""
    
    def test_complete_task_success(self, client):
        """测试成功标记任务完成"""
        client.post("/tasks", json={"description": "测试任务"})
        
        response = client.patch("/tasks/1/complete")
        assert response.status_code == 200
        
        data = response.json()
        assert data["status"] == STATUS_COMPLETED
    
    def test_complete_task_not_found(self, client):
        """测试标记不存在的任务完成"""
        response = client.patch("/tasks/999/complete")
        assert response.status_code == 404
    
    def test_complete_already_completed(self, client):
        """测试重复标记完成"""
        client.post("/tasks", json={"description": "测试任务"})
        client.patch("/tasks/1/complete")
        
        # 再次标记完成
        response = client.patch("/tasks/1/complete")
        assert response.status_code == 200
        assert response.json()["status"] == STATUS_COMPLETED


class TestAPISearch:
    """搜索任务 API 测试"""
    
    def test_search_tasks(self, client):
        """测试搜索任务"""
        client.post("/tasks", json={"description": "Python 学习", "category": "学习"})
        client.post("/tasks", json={"description": "Java 工作", "category": "工作"})
        client.post("/tasks", json={"description": "Python 项目", "category": "工作"})
        
        response = client.get("/tasks/search?q=Python")
        assert response.status_code == 200
        
        data = response.json()
        assert data["total"] == 2
        for task in data["tasks"]:
            assert "Python" in task["description"]
    
    def test_search_by_category(self, client):
        """测试按类别搜索"""
        client.post("/tasks", json={"description": "任务1", "category": "学习"})
        client.post("/tasks", json={"description": "任务2", "category": "工作"})
        
        response = client.get("/tasks/search?q=学习")
        assert response.status_code == 200
        
        data = response.json()
        assert data["total"] == 1
        assert data["tasks"][0]["category"] == "学习"
    
    def test_search_empty_keyword(self, client):
        """测试空关键词搜索"""
        response = client.get("/tasks/search?q=")
        assert response.status_code == 422
    
    def test_search_no_results(self, client):
        """测试无结果搜索"""
        client.post("/tasks", json={"description": "任务1"})
        
        response = client.get("/tasks/search?q=不存在")
        assert response.status_code == 200
        
        data = response.json()
        assert data["total"] == 0
        assert data["tasks"] == []


class TestAPIExport:
    """导出任务 API 测试"""
    
    def test_export_empty_tasks(self, client):
        """测试导出空任务列表"""
        response = client.get("/tasks/export")
        assert response.status_code == 200
        assert "暂无任务" in response.text
    
    def test_export_tasks(self, client):
        """测试导出任务"""
        client.post("/tasks", json={"description": "任务1", "priority": 1})
        client.post("/tasks", json={"description": "任务2", "priority": 3})
        client.patch("/tasks/1/complete")
        
        response = client.get("/tasks/export")
        assert response.status_code == 200
        
        content = response.text
        assert "# Todo List 导出" in content
        assert "任务1" in content
        assert "任务2" in content
        assert "[x]" in content  # 已完成
        assert "[ ]" in content  # 待办


class TestAPIHealth:
    """健康检查 API 测试"""
    
    def test_health_check(self, client):
        """测试健康检查端点"""
        response = client.get("/health")
        assert response.status_code == 200
        
        data = response.json()
        assert data["status"] == "healthy"
        assert "tasks_count" in data


# ============ 边界测试和错误处理测试 ============

class TestBoundaryCases:
    """边界测试"""
    
    def test_priority_boundary_values(self, client):
        """测试优先级边界值"""
        # 测试 PRIORITY_MIN (1)
        response = client.post("/tasks", json={
            "description": "最小优先级",
            "priority": PRIORITY_MIN,
        })
        assert response.status_code == 201
        
        # 测试 PRIORITY_MAX (5)
        response = client.post("/tasks", json={
            "description": "最大优先级",
            "priority": PRIORITY_MAX,
        })
        assert response.status_code == 201
        
        # 测试 PRIORITY_MIN - 1 (0)
        response = client.post("/tasks", json={
            "description": "低于最小值",
            "priority": PRIORITY_MIN - 1,
        })
        assert response.status_code == 422
        
        # 测试 PRIORITY_MAX + 1 (6)
        response = client.post("/tasks", json={
            "description": "高于最大值",
            "priority": PRIORITY_MAX + 1,
        })
        assert response.status_code == 422
    
    def test_invalid_task_id(self, client):
        """测试无效任务ID"""
        # 负数ID - FastAPI 接受负数整数，但任务不存在返回 404
        response = client.get("/tasks/-1")
        assert response.status_code == 404
        
        # 非数字ID - FastAPI 会返回 422 验证错误
        response = client.get("/tasks/abc")
        assert response.status_code == 422
    
    def test_long_description(self, client):
        """测试长描述"""
        long_desc = "A" * 1000
        response = client.post("/tasks", json={"description": long_desc})
        assert response.status_code == 201
        assert response.json()["description"] == long_desc
    
    def test_special_characters_in_description(self, client):
        """测试特殊字符描述"""
        special_desc = "任务 <script>alert('xss')</script> 测试"
        response = client.post("/tasks", json={"description": special_desc})
        assert response.status_code == 201
        assert "<script>" in response.json()["description"]
    
    def test_unicode_description(self, client):
        """测试 Unicode 描述"""
        unicode_desc = "📝 任务测试 日本語 العربية"
        response = client.post("/tasks", json={"description": unicode_desc})
        assert response.status_code == 201
        assert response.json()["description"] == unicode_desc


class TestErrorHandling:
    """错误处理测试"""
    
    def test_malformed_json(self, client):
        """测试畸形 JSON"""
        response = client.post(
            "/tasks",
            content="invalid json",
            headers={"Content-Type": "application/json"},
        )
        assert response.status_code == 422
    
    def test_invalid_method(self, client):
        """测试无效 HTTP 方法"""
        response = client.patch("/tasks", json={"description": "test"})
        assert response.status_code == 405
    
    def test_delete_then_get(self, client):
        """测试删除后立即获取"""
        client.post("/tasks", json={"description": "测试"})
        client.delete("/tasks/1")
        
        response = client.get("/tasks/1")
        assert response.status_code == 404
    
    def test_update_deleted_task(self, client):
        """测试更新已删除的任务"""
        client.post("/tasks", json={"description": "测试"})
        client.delete("/tasks/1")
        
        response = client.put("/tasks/1", json={"description": "新描述"})
        assert response.status_code == 404


# ============ 运行测试 ============

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
