from tests.commands.execution.utils import get_execution_data_mock
from tests.fixtures.data import EXECUTION_DETAIL_DATA, OUTPUT_DATUM_DATA
from valohai_cli.commands.execution.delete import delete


def test_execution_delete(runner, logged_in_and_linked):
    project_id = EXECUTION_DETAIL_DATA["project"]["id"]
    counter = EXECUTION_DETAIL_DATA["counter"]
    with get_execution_data_mock() as m:
        # The real execution detail has no `outputs`; they come from the data endpoint.
        execution_without_outputs = {k: v for k, v in EXECUTION_DETAIL_DATA.items() if k != "outputs"}
        m.get(
            f"https://app.valohai.com/api/v0/executions/{project_id}:{counter}/",
            json=execution_without_outputs,
        )
        output = runner.invoke(
            delete,
            ["--purge-outputs", str(counter)],
            catch_exceptions=False,
        ).output
        assert f"Purging output {OUTPUT_DATUM_DATA['name']}" in output
        assert any(r.method == "POST" and r.path.endswith("/purge/") for r in m.request_history)
        assert "Deleted 1" in output
