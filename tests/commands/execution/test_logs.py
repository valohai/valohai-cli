from tests.commands.execution.utils import get_execution_data_mock
from tests.fixtures.data import EXECUTION_DETAIL_DATA
from valohai_cli.commands.execution.logs import logs


def test_logs(runner, logged_in_and_linked):
    counter = EXECUTION_DETAIL_DATA["counter"]

    with get_execution_data_mock():
        output = runner.invoke(logs, [str(counter)], catch_exceptions=False).output
        assert "temmie" in output and "oh no" in output
        output = runner.invoke(logs, ["--no-stderr", str(counter)], catch_exceptions=False).output
        assert "temmie" in output and "oh no" not in output


def test_logs_stream_reports_final_status(runner, logged_in_and_linked):
    project_id = EXECUTION_DETAIL_DATA["project"]["id"]
    counter = EXECUTION_DETAIL_DATA["counter"]

    with get_execution_data_mock() as m:
        m.get(
            f"https://app.valohai.com/api/v0/executions/{project_id}:{counter}/",
            json={**EXECUTION_DETAIL_DATA, "status": "started"},
        )
        output = runner.invoke(logs, ["--stream", str(counter)], catch_exceptions=False).output
    assert "The execution has finished (status complete)" in output
