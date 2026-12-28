"""Bảng số liệu codeletlab: chạy `python3 -m benchmarks.bench`."""
import time
from fractions import Fraction

from codeletlab.core import (
    balanced_min_cut, chain_edges, critical_path, dag_count, device_graph_time,
    diamond_edges, dynamic_discovery_time, expected_join_fraction,
    expected_struct_size, fork_join_edges, grid_edges, host_stream_time,
    linear_extensions, list_schedule, observable_traces, padding_census,
    race_census, reuse_breakeven, schedule_fraction,
)


def main():
    t0 = time.time()
    print("1. Số DAG có nhãn n=1..6:", [dag_count(n) for n in range(1, 7)])
    for name, n, e in [("chuỗi 6", 6, chain_edges(6)), ("fork-join 4", 6, fork_join_edges(4)),
                       ("kim cương", 4, diamond_edges()), ("lưới 3x3", 9, grid_edges(3, 3))]:
        print(f"2. {name}: lịch hợp lệ {linear_extensions(n, e)}, "
              f"tỉ lệ hoán vị {schedule_fraction(n, e)}")
    for name, n, e in [("độc lập 6", 6, []), ("fork-join 4", 6, fork_join_edges(4)),
                       ("lưới 3x3", 9, grid_edges(3, 3)), ("chuỗi 6", 6, chain_edges(6))]:
        print(f"3. Join handler ngẫu nhiên {name}: chờ trung bình "
              f"{expected_join_fraction(n, e)} đồ thị")
    n, e, dur = 6, fork_join_edges(4), [1] * 6
    print("4. Fork-join T1/Tinf:", critical_path(n, e, dur),
          "makespan p=1,2,4,8:", [str(list_schedule(n, e, dur, p)) for p in (1, 2, 4, 8)])
    print("5. Padding census [1,8,4,8,2]:", dict(padding_census([1, 8, 4, 8, 2])),
          "kỳ vọng", expected_struct_size([1, 8, 4, 8, 2]),
          "reuse hoà vốn [8]:", reuse_breakeven([8]))
    for name, n, e in [("chuỗi 3", 3, chain_edges(3)), ("độc lập 3", 3, []),
                       ("kim cương", 4, diamond_edges())]:
        racy, total = race_census(n, 2, e)
        print(f"6. Race {name} (2 biến): {racy}/{total} = {Fraction(racy, total)}")
    print("7. Vết side-effect fork-join 4 (async, sync):",
          observable_traces(6, fork_join_edges(4), [True] * 6))
    print("8. Cắt cân bằng 2 controller: fork-join",
          balanced_min_cut(6, fork_join_edges(4), 2), "chuỗi",
          balanced_min_cut(6, chain_edges(6), 2), "lưới 2x3",
          balanced_min_cut(6, grid_edges(2, 3), 2))
    print("9. 100 việc độc lập: host", host_stream_time(100, 5, 1),
          "device", device_graph_time(100, [], [Fraction(1)] * 100, Fraction(1, 10)))
    print("10. Phát hiện động sâu 6/10 (host, device):",
          dynamic_discovery_time(6, 2, 50, 1, 10),
          dynamic_discovery_time(10, 2, 50, 1, 10))
    print(f"({time.time() - t0:.2f} giây)")


if __name__ == "__main__":
    main()
