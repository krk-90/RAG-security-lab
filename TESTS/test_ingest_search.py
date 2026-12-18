import unittest
from unittest.mock import patch

from PROCESSING.ingest import search_documents


class IngestSearchTests(unittest.TestCase):
    @patch("PROCESSING.ingest.search_hybrid_rows")
    def test_search_uses_shared_hybrid_retrieval(self, search_hybrid_rows):
        search_hybrid_rows.return_value = [{"id": 12}]

        results = search_documents("PL SQL query", match_count=3)

        self.assertEqual(results, [{"id": 12}])
        search_hybrid_rows.assert_called_once_with("PL SQL query", 3)


if __name__ == "__main__":
    unittest.main()
