from app.workers.tasks import ping_task


def test_celery_ping_task_execution() -> None:
    """Tests synchronous execution of the ping task."""
    result = ping_task.apply()
    output = result.get()

    assert output["pong"] is True
    assert output["status"] == "healthy"
    assert "timestamp" in output
