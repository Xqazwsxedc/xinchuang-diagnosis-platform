import unittest

from sql_engine.candidate_ranker import rank_candidates


class OptimizationSemanticValidationTests(unittest.TestCase):
    def assert_rejected(self, original, candidate, fragment):
        with self.assertRaisesRegex(ValueError, fragment):
            rank_candidates(
                [candidate], original_sql=original, dialect="mysql", task="optimize"
            )

    def test_rejects_changed_deep_pagination_values(self):
        original = "SELECT id, status FROM payment_order ORDER BY created_at DESC LIMIT 100000, 50"
        candidate = "SELECT id, status FROM payment_order ORDER BY created_at DESC LIMIT 10000, 5"

        self.assert_rejected(original, candidate, "LIMIT")

    def test_rejects_changed_filter_expression(self):
        original = "SELECT id FROM orders WHERE tenant_id = 17"
        candidate = "SELECT id FROM orders WHERE tenant_id = 71"

        self.assert_rejected(original, candidate, "WHERE")

    def test_rejects_changed_ordering_expression(self):
        original = "SELECT id FROM orders ORDER BY created_at DESC"
        candidate = "SELECT id FROM orders ORDER BY created_at ASC"

        self.assert_rejected(original, candidate, "ORDER BY")

    def test_rejects_removed_ordering_clause(self):
        original = "SELECT id FROM orders WHERE tenant_id = ? ORDER BY created_at DESC LIMIT 50"
        candidate = "SELECT id FROM orders WHERE tenant_id = ? LIMIT 50"

        self.assert_rejected(original, candidate, "ORDER BY")

    def test_accepts_unchanged_mysql_query(self):
        original = "SELECT id FROM orders WHERE tenant_id = ? ORDER BY created_at DESC LIMIT 50"

        candidates = rank_candidates(
            [original], original_sql=original, dialect="mysql", task="optimize"
        )

        self.assertEqual(original, candidates[0].sql)


if __name__ == "__main__":
    unittest.main()
