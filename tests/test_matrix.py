from collections import Counter

from agentvar.runner.matrix import build_schedule


def test_schedule_blocks_shuffled_deterministic_and_complete():
    tasks = ["a", "b", "c"]
    cells = ["D0S0E0", "D1S1E1"]
    s1 = build_schedule("pilot", tasks, cells, [0, 1, 2])
    assert s1 == build_schedule("pilot", tasks, cells, [0, 1, 2])
    assert len(s1) == 3 * 2 * 3
    # blocks in order, each block contains every (task, cell) once
    assert [u["block"] for u in s1] == sorted(u["block"] for u in s1)
    for r in range(3):
        blk = [(u["task_id"], u["cell"]) for u in s1 if u["block"] == r]
        assert Counter(blk) == Counter((t, c) for t in tasks for c in cells)
    # domain changes the order
    assert build_schedule("main", tasks, cells, [0]) != build_schedule("pilot", tasks, cells, [0]) or len(tasks) < 2
