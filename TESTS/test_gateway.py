import unittest
from unittest.mock import patch

from LLM_GATEWAY import gateway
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

    def test_chat_model_uses_answer_token_budget(self):
        with (
            patch.dict("os.environ", {"GROQ_API_KEY": "test-key"}),
            patch.object(gateway, "ChatGroq") as chat_model,
        ):
            gateway.get_chat_model("standard")

        self.assertEqual(
            chat_model.call_args.kwargs["max_tokens"],
            6080,
        )


if __name__ == "__main__":
    unittest.main()
