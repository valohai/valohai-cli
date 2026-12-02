import pytest
import requests_mock

from tests.fixtures.data import EXECUTION_DETAIL_DATA
from valohai_cli.commands.execution.stop import stop


def test_stop_requires_arg(runner, logged_in_and_linked):
    output = runner.invoke(stop, catch_exceptions=False).output
    assert "Nothing to stop" in output


@pytest.mark.parametrize("latest", (False, True))
def test_stop(runner, logged_in_and_linked, latest):
    counter = EXECUTION_DETAIL_DATA["counter"]

    with requests_mock.mock() as m:
        m.get(
            f'https://app.valohai.com/api/v0/executions/{EXECUTION_DETAIL_DATA["project"]["id"]}:{"latest" if latest else counter}/',
            json=EXECUTION_DETAIL_DATA,
        )
        m.post(EXECUTION_DETAIL_DATA["urls"]["stop"], json={"message": "OK"})

        args = ["latest"] if latest else [str(counter)]
        output = runner.invoke(stop, args, catch_exceptions=False).output
        assert f"Stopping #{counter}" in output


def test_stop_several(runner, logged_in_and_linked):
    project_id = EXECUTION_DETAIL_DATA["project"]["id"]

    with requests_mock.mock() as m:
        # The list endpoint returns only one execution for several `counter`s.
        m.get(
            "https://app.valohai.com/api/v0/executions/",
            json={"results": [{**EXECUTION_DETAIL_DATA, "counter": 3}]},
        )
        for counter in (1, 2, 3):
            stop_url = f"https://app.valohai.com/api/v0/executions/{counter}/stop/"
            m.get(
                f"https://app.valohai.com/api/v0/executions/{project_id}:{counter}/",
                json={**EXECUTION_DETAIL_DATA, "counter": counter, "urls": {"stop": stop_url}},
            )
            m.post(stop_url, json={"message": "OK"})

        output = runner.invoke(stop, ["1-2", "3"], catch_exceptions=False).output
        assert [r.url for r in m.request_history if r.method == "POST"] == [
            f"https://app.valohai.com/api/v0/executions/{counter}/stop/" for counter in (1, 2, 3)
        ]
        assert all(f"Stopping #{counter}" in output for counter in (1, 2, 3))
