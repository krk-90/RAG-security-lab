import unittest

from LLM_GATEWAY.gateway import get_model_for_importance


class GatewayRoutingTests(unittest.TestCase):
    def test_importance_tiers_select_configured_models(self):
        self.assertEqual(get_model_for_importance("low"), "allam-2-7b")
        self.assertEqual(
            get_model_for_importance("standard"), "openai/gpt-oss-20b"
        )
        self.assertEqual(
            get_model_for_importance("high"), "openai/gpt-oss-120b"
        )

    def test_unknown_importance_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Importance must be one of"):
            get_model_for_importance("urgent")


if __name__ == "__main__":
    unittest.main()
