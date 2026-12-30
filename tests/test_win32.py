import os
import sys

import pytest

from make_me_online.win32 import ProcessGroup, ProcessList

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="needs Windows")


def test_reads_usage_of_this_process() -> None:
    process_ids = ProcessList().with_launcher(os.getpid())
    assert os.getpid() in process_ids
    usage = ProcessGroup(process_ids).read()
    assert usage.processes == len(process_ids)
    assert usage.cpu_seconds > 0
    assert usage.cpu_cycles > 0
    assert usage.private_bytes > 1024**2
    assert usage.working_set_bytes > 1024**2
