"""
API 集成测试模块
测试所有 REST API 端点
"""
import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock

from api import app, dm
from utils.config import STATUS_PENDING, STATUS_COMPLETED, VALID_CATEGORIES


@pytest.fixture
def client():
    """创建测试客户端"""
    return TestClient(app)


@pytest.fixture
def clean_data_manager():
    """清理数据管理器"""
    dm.tasks = []
    dm._next_id = 1
    dm._save_data()
    yield dm
    dm.tasks = []
    dm._next_id = 1
    dm._save_data()


class TestCreateTaskAPI:
    """创建任务 API 测试"""
    
    def test_create_task_success(self, client, clean_data_manager):
        """测试成功创建任务"""
        response = client.post(
            "/tasks",
            json={
                "description": "测试任务",
                "priority": 3,
                "due_date": "2024-12-31",
                "category": "工作",
            },
        )
        
        assert response.status_code == 201
        data = response.json()
        assert data["description"] == "测试任务"
        assert data["priority"] == 3
        assert data["due_date"] == "2024-12-31"
        assert data["category"] == "工作"
        assert data["status"] == STATUS_PENDING
        assert "id" in data
        assert "created_at" in data
    
    def test_create_task_minimal(self, client, clean_data_manager):
        """测试最小参数创建任务"""
        response = client.post(
            "/tasks",
            json={"description": "最小任务"},
        )
        
        assert response.status_code == 201
        data = response.json()
        assert data["description"] == "最小任务"
        assert data["priority"] == 3
        assert data["category"] == "未分类"
    
    def test_create_task_empty_description(self, client, clean_data_manager):
        """测试空描述创建任务"""
        response = client.post(
            "/tasks",
            json={"description": ""},
        )
        
        assert response.status_code == 422
    
    def test_create_task_invalid_priority_low(self, client, clean_data_manager):
        """测试无效优先级（过低）"""
        response = client.post(
            "/tasks",
            json={
                "description": "低优先级",
                "priority": 0,
            },
        )
        
        assert response.status_code == 422
    
    def test_create_task_invalid_priority_high(self, client, clean_data_manager):
        """测试无效优先级（过高）"""
        response = client.post(
            "/tasks",
            json={
                "description": "高优先级",
                "priority": 6,
            },
        )
        
        assert response.status_code == 422
    
    def test_create_task_invalid_category(self, client, clean_data_manager):
        """测试无效类别"""
        response = client.post(
            "/tasks",
            json={
                "description": "无效类别",
                "category": "无效类别名",
            },
        )
        
        assert response.status_code == 422
    
    def test_create_task_invalid_date_format(self, client, clean_data_manager):
        """测试无效日期格式"""
        response = client.post(
            "/tasks",
            json={
                "description": "日期格式测试",
                "due_date": "2024/12/31",
            },
        )
        
        assert response.status_code == 400


class TestGetTasksAPI:
    """获取任务列表 API 测试"""
    
    def test_get_tasks_empty(self, client, clean_data_manager):
        """测试空任务列表"""
        response = client.get("/tasks")
        
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 0
        assert data["tasks"] == []
    
    def test_get_tasks_with_data(self, client, clean_data_manager):
        """测试获取任务列表"""
        client.post("/tasks", json={"description": "任务A", "priority": 3})
        client.post("/tasks", json={"description": "任务B", "priority": 1})
        
        response = client.get("/tasks")
        
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 2
        assert len(data["tasks"]) == 2
    
    def test_get_tasks_filter_by_category(self, client, clean_data_manager):
        """测试按类别过滤"""
        client.post("/tasks", json={"description": "工作任务", "category": "工作"})
        client.post("/tasks", json={"description": "学习任务", "category": "学习"})
        
        response = client.get("/tasks?category=工作")
        
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1
        assert data["tasks"][0]["category"] == "工作"
    
    def test_get_tasks_filter_by_status(self, client, clean_data_manager):
        """测试按状态过滤"""
        resp1 = client.post("/tasks", json={"description": "待办任务"})
        resp2 = client.post("/tasks", json={"description": "已完成任务"})
        task_id = resp2.json()["id"]
        client.patch(f"/tasks/{task_id}/complete")
        
        response = client.get("/tasks?status=completed")
        
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1
        assert data["tasks"][0]["status"] == STATUS_COMPLETED
    
    def test_get_tasks_invalid_status(self, client, clean_data_manager):
        """测试无效状态参数"""
        response = client.get("/tasks?status=invalid")
        
        assert response.status_code == 400
    
    def test_get_tasks_sort_by_priority(self, client, clean_data_manager):
        """测试按优先级排序"""
        client.post("/tasks", json={"description": "低优先级", "priority": 5})
        client.post("/tasks", json={"description": "高优先级", "priority": 1})
        client.post("/tasks", json={"description": "中优先级", "priority": 3})
        
        response = client.get("/tasks?sort_by=priority")
        
        assert response.status_code == 200
        data = response.json()
        priorities = [t["priority"] for t in data["tasks"]]
        assert priorities == sorted(priorities)
    
    def test_get_tasks_sort_by_priority_desc(self, client, clean_data_manager):
        """测试按优先级降序排序"""
        client.post("/tasks", json={"description": "低优先级", "priority": 5})
        client.post("/tasks", json={"description": "高优先级", "priority": 1})
        
        response = client.get("/tasks?sort_by=priority&sort_order=desc")
        
        assert response.status_code == 200
        data = response.json()
        priorities = [t["priority"] for t in data["tasks"]]
        assert priorities == sorted(priorities, reverse=True)
    
    def test_get_tasks_sort_by_due_date(self, client, clean_data_manager):
        """测试按截止日期排序"""
        client.post("/tasks", json={"description": "远期", "due_date": "2024-12-31"})
        client.post("/tasks", json={"description": "近期", "due_date": "2024-01-15"})
        
        response = client.get("/tasks?sort_by=due_date")
        
        assert response.status_code == 200
        data = response.json()
        assert data["tasks"][0]["due_date"] == "2024-01-15"
    
    def test_get_tasks_invalid_sort_field(self, client, clean_data_manager):
        """测试无效排序字段"""
        response = client.get("/tasks?sort_by=invalid")
        
        assert response.status_code == 400


class TestGetSingleTaskAPI:
    """获取单个任务 API 测试"""
    
    def test_get_task_success(self, client, clean_data_manager):
        """测试成功获取任务"""
        create_resp = client.post("/tasks", json={"description": "查找任务"})
        task_id = create_resp.json()["id"]
        
        response = client.get(f"/tasks/{task_id}")
        
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == task_id
        assert data["description"] == "查找任务"
    
    def test_get_task_not_found(self, client, clean_data_manager):
        """测试获取不存在的任务"""
        response = client.get("/tasks/999")
        
        assert response.status_code == 404
    
    def test_get_task_invalid_id(self, client, clean_data_manager):
        """测试无效任务ID"""
        response = client.get("/tasks/0")
        
        assert response.status_code == 400
    
    def test_get_task_negative_id(self, client, clean_data_manager):
        """测试负数任务ID"""
        response = client.get("/tasks/-1")
        
        assert response.status_code == 400


class TestUpdateTaskAPI:
    """更新任务 API 测试"""
    
    def test_update_task_success(self, client, clean_data_manager):
        """测试成功更新任务"""
        create_resp = client.post("/tasks", json={"description": "原始任务"})
        task_id = create_resp.json()["id"]
        
        response = client.put(
            f"/tasks/{task_id}",
            json={
                "description": "更新后的任务",
                "priority": 5,
            },
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["description"] == "更新后的任务"
        assert data["priority"] == 5
    
    def test_update_task_not_found(self, client, clean_data_manager):
        """测试更新不存在的任务"""
        response = client.put(
            "/tasks/999",
            json={"description": "更新"},
        )
        
        assert response.status_code == 404
    
    def test_update_task_invalid_id(self, client, clean_data_manager):
        """测试无效任务ID更新"""
        response = client.put(
            "/tasks/0",
            json={"description": "更新"},
        )
        
        assert response.status_code == 400
    
    def test_update_task_empty_description(self, client, clean_data_manager):
        """测试更新为空描述"""
        create_resp = client.post("/tasks", json={"description": "原始任务"})
        task_id = create_resp.json()["id"]
        
        response = client.put(
            f"/tasks/{task_id}",
            json={"description": ""},
        )
        
        assert response.status_code == 422
    
    def test_update_task_invalid_priority(self, client, clean_data_manager):
        """测试更新为无效优先级"""
        create_resp = client.post("/tasks", json={"description": "原始任务"})
        task_id = create_resp.json()["id"]
        
        response = client.put(
            f"/tasks/{task_id}",
            json={"priority": 10},
        )
        
        assert response.status_code == 422


class TestDeleteTaskAPI:
    """删除任务 API 测试"""
    
    def test_delete_task_success(self, client, clean_data_manager):
        """测试成功删除任务"""
        create_resp = client.post("/tasks", json={"description": "待删除任务"})
        task_id = create_resp.json()["id"]
        
        response = client.delete(f"/tasks/{task_id}")
        
        assert response.status_code == 204
        
        get_resp = client.get(f"/tasks/{task_id}")
        assert get_resp.status_code == 404
    
    def test_delete_task_not_found(self, client, clean_data_manager):
        """测试删除不存在的任务"""
        response = client.delete("/tasks/999")
        
        assert response.status_code == 404
    
    def test_delete_task_invalid_id(self, client, clean_data_manager):
        """测试无效任务ID删除"""
        response = client.delete("/tasks/0")
        
        assert response.status_code == 400


class TestCompleteTaskAPI:
    """标记任务完成 API 测试"""
    
    def test_complete_task_success(self, client, clean_data_manager):
        """测试成功标记完成"""
        create_resp = client.post("/tasks", json={"description": "待完成任务"})
        task_id = create_resp.json()["id"]
        
        response = client.patch(f"/tasks/{task_id}/complete")
        
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == STATUS_COMPLETED
    
    def test_complete_task_not_found(self, client, clean_data_manager):
        """测试标记不存在的任务"""
        response = client.patch("/tasks/999/complete")
        
        assert response.status_code == 404
    
    def test_complete_task_invalid_id(self, client, clean_data_manager):
        """测试无效任务ID标记完成"""
        response = client.patch("/tasks/0/complete")
        
        assert response.status_code == 400
    
    def test_complete_task_already_completed(self, client, clean_data_manager):
        """测试重复标记完成"""
        create_resp = client.post("/tasks", json={"description": "任务"})
        task_id = create_resp.json()["id"]
        
        client.patch(f"/tasks/{task_id}/complete")
        response = client.patch(f"/tasks/{task_id}/complete")
        
        assert response.status_code == 200


class TestSearchTasksAPI:
    """搜索任务 API 测试"""
    
    def test_search_tasks_success(self, client, clean_data_manager):
        """测试成功搜索任务"""
        client.post("/tasks", json={"description": "完成项目报告"})
        client.post("/tasks", json={"description": "学习Python"})
        client.post("/tasks", json={"description": "项目会议"})
        
        response = client.get("/tasks/search?keyword=项目")
        
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 2
    
    def test_search_tasks_no_results(self, client, clean_data_manager):
        """测试搜索无结果"""
        client.post("/tasks", json={"description": "测试任务"})
        
        response = client.get("/tasks/search?keyword=不存在的关键字")
        
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 0
    
    def test_search_tasks_empty_keyword(self, client, clean_data_manager):
        """测试空关键字搜索"""
        response = client.get("/tasks/search?keyword=")
        
        assert response.status_code == 422
    
    def test_search_tasks_case_insensitive(self, client, clean_data_manager):
        """测试不区分大小写搜索"""
        client.post("/tasks", json={"description": "PYTHON学习"})
        
        response = client.get("/tasks/search?keyword=python")
        
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1


class TestExportTasksAPI:
    """导出任务 API 测试"""
    
    def test_export_tasks_success(self, client, clean_data_manager):
        """测试成功导出任务"""
        client.post("/tasks", json={"description": "导出测试任务"})
        
        response = client.get("/tasks/export")
        
        assert response.status_code == 200
        assert response.headers["content-type"] == "text/markdown; charset=utf-8"
        assert "导出测试任务" in response.text
    
    def test_export_tasks_empty(self, client, clean_data_manager):
        """测试导出空任务列表"""
        response = client.get("/tasks/export")
        
        assert response.status_code == 200
        assert "任务总数" in response.text
    
    def test_export_tasks_with_title(self, client, clean_data_manager):
        """测试自定义标题导出"""
        client.post("/tasks", json={"description": "任务"})
        
        response = client.get("/tasks/export?title=自定义报告")
        
        assert response.status_code == 200
        assert "自定义报告" in response.text


class TestBoundaryConditions:
    """边界条件测试"""
    
    def test_priority_boundary_min(self, client, clean_data_manager):
        """测试最小优先级边界"""
        response = client.post(
            "/tasks",
            json={"description": "最小优先级", "priority": 1},
        )
        
        assert response.status_code == 201
        assert response.json()["priority"] == 1
    
    def test_priority_boundary_max(self, client, clean_data_manager):
        """测试最大优先级边界"""
        response = client.post(
            "/tasks",
            json={"description": "最大优先级", "priority": 5},
        )
        
        assert response.status_code == 201
        assert response.json()["priority"] == 5
    
    def test_description_max_length(self, client, clean_data_manager):
        """测试描述最大长度"""
        long_description = "a" * 500
        response = client.post(
            "/tasks",
            json={"description": long_description},
        )
        
        assert response.status_code == 201
    
    def test_description_exceed_max_length(self, client, clean_data_manager):
        """测试描述超过最大长度"""
        long_description = "a" * 501
        response = client.post(
            "/tasks",
            json={"description": long_description},
        )
        
        assert response.status_code == 422
    
    def test_large_task_list(self, client, clean_data_manager):
        """测试大量任务"""
        for i in range(100):
            client.post("/tasks", json={"description": f"任务{i}"})
        
        response = client.get("/tasks")
        
        assert response.status_code == 200
        assert response.json()["total"] == 100


class TestErrorHandling:
    """错误处理测试"""
    
    def test_invalid_json(self, client, clean_data_manager):
        """测试无效JSON"""
        response = client.post(
            "/tasks",
            content="invalid json",
            headers={"Content-Type": "application/json"},
        )
        
        assert response.status_code == 422
    
    def test_missing_required_field(self, client, clean_data_manager):
        """测试缺少必填字段"""
        response = client.post("/tasks", json={})
        
        assert response.status_code == 422
    
    def test_wrong_data_type(self, client, clean_data_manager):
        """测试错误数据类型"""
        response = client.post(
            "/tasks",
            json={"description": "测试", "priority": "high"},
        )
        
        assert response.status_code == 422
    
    def test_delete_twice(self, client, clean_data_manager):
        """测试重复删除"""
        create_resp = client.post("/tasks", json={"description": "任务"})
        task_id = create_resp.json()["id"]
        
        client.delete(f"/tasks/{task_id}")
        response = client.delete(f"/tasks/{task_id}")
        
        assert response.status_code == 404
    
    def test_update_deleted_task(self, client, clean_data_manager):
        """测试更新已删除的任务"""
        create_resp = client.post("/tasks", json={"description": "任务"})
        task_id = create_resp.json()["id"]
        
        client.delete(f"/tasks/{task_id}")
        response = client.put(
            f"/tasks/{task_id}",
            json={"description": "更新"},
        )
        
        assert response.status_code == 404


class TestAllValidCategories:
    """所有有效类别测试"""
    
    def test_all_valid_categories(self, client, clean_data_manager):
        """测试所有有效类别"""
        for i, category in enumerate(VALID_CATEGORIES):
            response = client.post(
                "/tasks",
                json={"description": f"任务{i}", "category": category},
            )
            assert response.status_code == 201
            assert response.json()["category"] == category
