"""Optional LLM-as-judge adapters. Import and provider work happen only when enabled."""
from __future__ import annotations
import os
import asyncio

def ragas_scores(*, question: str, answer: str, contexts: list[str], reference: str | None = None) -> dict:
    """RAGAS 0.4 collections API; caller explicitly opts into judge calls."""
    try:
        from ragas.metrics.collections import Faithfulness, AnswerRelevancy, ContextPrecision, ContextRecall, AnswerCorrectness
        from ragas.embeddings import BaseRagasEmbedding
        from langchain_groq import ChatGroq
        from ragas.llms import LangchainLLMWrapper
    except ImportError as exc:
        raise RuntimeError("Install the optional evaluation dependencies to enable RAGAS") from exc
    if not os.getenv("GROQ_API_KEY"):
        raise RuntimeError("GROQ_API_KEY is required when LLM judge metrics are enabled")
    llm=LangchainLLMWrapper(ChatGroq(model=os.getenv("EVAL_JUDGE_MODEL","openai/gpt-oss-20b"),temperature=0,max_retries=1,timeout=30))
    from LLM_GATEWAY.hf_model import get_hf_embeddings
    class LocalMiniLM(BaseRagasEmbedding):
        def embed_text(self, text: str, **kwargs):
            return get_hf_embeddings().embed_query(text)
        async def aembed_text(self, text: str, **kwargs):
            return await asyncio.to_thread(get_hf_embeddings().embed_query, text)
    embeddings=LocalMiniLM()
    scores={}
    try: scores["faithfulness"]=Faithfulness(llm=llm).score(user_input=question,response=answer,retrieved_contexts=contexts).value
    except Exception as exc: scores["faithfulness"]={"unavailable":type(exc).__name__}
    try: scores["answer_relevance"]=AnswerRelevancy(llm=llm,embeddings=embeddings).score(user_input=question,response=answer).value
    except Exception as exc: scores["answer_relevance"]={"unavailable":type(exc).__name__}
    if reference:
        try: scores["answer_correctness"]=AnswerCorrectness(llm=llm,embeddings=embeddings).score(user_input=question,response=answer,reference=reference).value
        except Exception as exc: scores["answer_correctness"]={"unavailable":type(exc).__name__}
        for name,cls in (("context_precision",ContextPrecision),("context_recall",ContextRecall)):
            try:
                scorer=cls(llm=llm)
                payload={"user_input":question,"retrieved_contexts":contexts,"reference":reference}
                scores[name]=scorer.score(**payload).value
            except Exception as exc: scores[name]={"unavailable":type(exc).__name__}
    return scores

def deepeval_scores(*, question: str, answer: str, contexts: list[str], reference: str | None = None) -> dict:
    """Optional DeepEval RAG metrics (LLM judge; requires its configured provider)."""
    try:
        from deepeval.test_case import LLMTestCase
        from deepeval.metrics import FaithfulnessMetric, AnswerRelevancyMetric, ContextualRelevancyMetric
    except ImportError as exc:
        raise RuntimeError("Install deepeval to enable optional DeepEval metrics") from exc
    case=LLMTestCase(input=question,actual_output=answer,retrieval_context=contexts,expected_output=reference)
    result={}
    for name,metric in (("faithfulness",FaithfulnessMetric),("answer_relevance",AnswerRelevancyMetric),("context_relevance",ContextualRelevancyMetric)):
        try:
            scorer=metric(async_mode=False,verbose_mode=False); scorer.measure(case); result[name]=scorer.score
        except Exception as exc: result[name]={"unavailable":type(exc).__name__}
    return result
