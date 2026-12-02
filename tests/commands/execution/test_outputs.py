import os

import pytest

from tests.commands.execution.utils import get_execution_data_mock
from tests.fixtures.data import EXECUTION_DETAIL_DATA, OUTPUT_DATUM_DOWNLOAD_RESPONSE_DATA
from valohai_cli.commands.execution.outputs import outputs


@pytest.mark.parametrize("download", (False, True))
def test_execution_outputs(runner, logged_in_and_linked, tmpdir, download):
    tmpdir = str(tmpdir)

    with get_execution_data_mock() as m:
        m.get(OUTPUT_DATUM_DOWNLOAD_RESPONSE_DATA["url"], content=b"0" * 100)
        params = [str(EXECUTION_DETAIL_DATA["counter"])]
        if download:
            params.append(f"--download={tmpdir}")
        output = runner.invoke(outputs, params, catch_exceptions=False).output
        assert all(o["name"] in output for o in EXECUTION_DETAIL_DATA["outputs"])
        if download:
            # See that things were downloaded
            for output in EXECUTION_DETAIL_DATA["outputs"]:
                assert os.path.exists(os.path.join(tmpdir, output["name"]))


def test_execution_outputs_sync_stops_when_finished(runner, logged_in_and_linked, tmpdir, monkeypatch):
    sleeps = []

    def fake_sleep(t):
        sleeps.append(t)
        assert len(sleeps) < 5, "--sync did not stop after the execution finished"

    monkeypatch.setattr("time.sleep", fake_sleep)
    project_id = EXECUTION_DETAIL_DATA["project"]["id"]
    counter = EXECUTION_DETAIL_DATA["counter"]
    with get_execution_data_mock() as m:
        m.get(OUTPUT_DATUM_DOWNLOAD_RESPONSE_DATA["url"], content=b"0" * 100)
        m.get(
            f"https://app.valohai.com/api/v0/executions/{project_id}:{counter}/",
            [
                {"json": {**EXECUTION_DETAIL_DATA, "status": "started"}},
                {"json": EXECUTION_DETAIL_DATA},
            ],
        )
        output = runner.invoke(
            outputs,
            [str(counter), f"--download={tmpdir}", "--sync"],
            catch_exceptions=False,
        ).output
    assert "Execution has finished." in output
    assert len(sleeps) == 1
