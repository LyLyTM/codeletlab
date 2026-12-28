import unittest
from fractions import Fraction

from codeletlab.core import (
    ancestors, balanced_min_cut, brent_bounds, chain_edges, critical_path,
    dag_count, descriptor_bytes, device_graph_time, diamond_edges,
    dynamic_discovery_time, expected_join_fraction, expected_struct_size,
    fork_join_edges, grid_edges, host_stream_time, join_census, join_cost,
    linear_extensions, list_schedule, marshal_bytes, observable_traces,
    padding_census, partition_census, race_census, reuse_breakeven,
    schedule_fraction, struct_size,
)


class TestDagCensus(unittest.TestCase):
    def test_dag_counts(self):
        self.assertEqual([dag_count(n) for n in range(1, 7)],
                         [1, 3, 25, 543, 29281, 3781503])

    def test_linear_extensions(self):
        self.assertEqual(linear_extensions(6, chain_edges(6)), 1)
        self.assertEqual(linear_extensions(6, []), 720)
        self.assertEqual(linear_extensions(6, fork_join_edges(4)), 24)
        self.assertEqual(linear_extensions(4, diamond_edges()), 2)
        self.assertEqual(linear_extensions(9, grid_edges(3, 3)), 42)

    def test_schedule_fraction(self):
        self.assertEqual(schedule_fraction(6, chain_edges(6)), Fraction(1, 720))
        self.assertEqual(schedule_fraction(6, fork_join_edges(4)), Fraction(1, 30))
        self.assertEqual(schedule_fraction(9, grid_edges(3, 3)), Fraction(1, 8640))


class TestWorkSpan(unittest.TestCase):
    def test_fork_join(self):
        n, e, dur = 6, fork_join_edges(4), [1] * 6
        self.assertEqual(critical_path(n, e, dur), (6, 3))
        self.assertEqual([list_schedule(n, e, dur, p) for p in (1, 2, 4, 8)],
                         [6, 4, 3, 3])

    def test_grid(self):
        n, e, dur = 9, grid_edges(3, 3), [1] * 9
        self.assertEqual(critical_path(n, e, dur), (9, 5))
        self.assertEqual([list_schedule(n, e, dur, p) for p in (1, 2, 3, 9)],
                         [9, 6, 5, 5])

    def test_brent(self):
        lo, hi = brent_bounds(6, 3, 2)
        self.assertEqual((lo, hi), (3, Fraction(9, 2)))
        self.assertTrue(lo <= 4 <= hi)


class TestHandlerJoin(unittest.TestCase):
    def test_join_costs(self):
        e = fork_join_edges(4)
        self.assertEqual(join_cost(6, e, 0), 1)
        self.assertEqual(join_cost(6, e, 2), 2)
        self.assertEqual(join_cost(6, e, 5), 6)
        self.assertEqual(ancestors(6, e, 5), {0, 1, 2, 3, 4})

    def test_join_census(self):
        self.assertEqual(join_census(6, fork_join_edges(4)), {1: 1, 2: 4, 6: 1})

    def test_expected_fraction(self):
        self.assertEqual(expected_join_fraction(6, []), Fraction(1, 6))
        self.assertEqual(expected_join_fraction(6, fork_join_edges(4)), Fraction(5, 12))
        self.assertEqual(expected_join_fraction(9, grid_edges(3, 3)), Fraction(4, 9))
        self.assertEqual(expected_join_fraction(6, chain_edges(6)), Fraction(7, 12))


class TestMarshal(unittest.TestCase):
    def test_struct_size(self):
        self.assertEqual(struct_size([8, 8]), 16)
        self.assertEqual(struct_size([1, 8]), 16)
        self.assertEqual(struct_size([8, 1]), 16)
        self.assertEqual(struct_size([1, 1, 8]), 16)

    def test_padding_census(self):
        census = padding_census([1, 8, 4, 8, 2])
        self.assertEqual(census, {24: 24, 32: 84, 40: 12})
        self.assertEqual(expected_struct_size([1, 8, 4, 8, 2]), Fraction(156, 5))

    def test_marshal_vs_descriptor(self):
        for k in range(1, 7):
            self.assertEqual(descriptor_bytes(k) - marshal_bytes([8] * k), 16)

    def test_reuse_breakeven(self):
        self.assertEqual(reuse_breakeven([8]), 4)
        self.assertEqual(reuse_breakeven([8] * 4), 2)


class TestRace(unittest.TestCase):
    def test_chain_no_race(self):
        self.assertEqual(race_census(3, 2, chain_edges(3)), (0, 729))

    def test_antichain_race(self):
        racy, total = race_census(3, 2, [])
        self.assertEqual((racy, total), (608, 729))

    def test_diamond_race(self):
        racy, total = race_census(4, 2, diamond_edges())
        self.assertEqual(Fraction(racy, total), Fraction(5, 9))

    def test_pair_single_var(self):
        self.assertEqual(race_census(2, 1, []), (3, 9))

    def test_observable_traces(self):
        self.assertEqual(
            observable_traces(6, fork_join_edges(4), [True] * 6), (24, 1))
        self.assertEqual(
            observable_traces(4, [], [True, True, False, False]), (2, 1))
        self.assertEqual(
            observable_traces(6, chain_edges(6), [True] * 6), (1, 1))


class TestControllers(unittest.TestCase):
    def test_partition_census(self):
        census = partition_census(6, fork_join_edges(4), 2)
        self.assertEqual(census, {0: 2, 2: 8, 4: 44, 6: 8, 8: 2})
        self.assertEqual(sum(census.values()), 64)

    def test_balanced_min_cut(self):
        self.assertEqual(balanced_min_cut(6, fork_join_edges(4), 2), 4)
        self.assertEqual(balanced_min_cut(6, chain_edges(6), 2), 1)
        self.assertEqual(balanced_min_cut(6, grid_edges(2, 3), 2), 3)


class TestDispatch(unittest.TestCase):
    def test_host_vs_device_independent(self):
        self.assertEqual(host_stream_time(100, 5, 1), 600)
        self.assertEqual(
            device_graph_time(100, [], [Fraction(1)] * 100, Fraction(1, 10)), 11)

    def test_device_chain(self):
        self.assertEqual(
            device_graph_time(100, chain_edges(100), [Fraction(1)] * 100,
                              Fraction(1, 10)),
            Fraction(1001, 10))

    def test_dynamic_discovery(self):
        self.assertEqual(dynamic_discovery_time(6, 2, 50, 1, 10), (360, 88))
        host, device = dynamic_discovery_time(10, 2, 50, 1, 10)
        self.assertEqual((host, device), (600, 1048))
        self.assertGreater(device, host)  # dispatch nối tiếp thành nút thắt


if __name__ == "__main__":
    unittest.main()
