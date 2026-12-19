"""lc06 - End-to-end RAG with Foundry embeddings (text-embedding-3-large, 3072-d) + GPT-6 Astra.

Run   : cd samples && . .venv/bin/activate && export FOUNDRY_OPENAI_BASE_URL=https://<res>.openai.azure.com/openai/v1/
        python lc/lc06_rag.py        (corpus: lc/data/*.md - 8 fictional Contoso/Aurora docs, Korean + English)
Output: chunk count, retriever comparison, 3 answers, eval hit-rate per pipeline (real run: lc/OUTPUTS_b.md).
Status: Live-tested = load/split/embed/InMemoryVectorStore/FAISS/MMR/threshold, 2-step chain, citations, agentic RAG, eval.
        Mock-tested = Azure AI Search variant (fake SearchClient) and BM25+vector hybrid (tests/lc). Signature-only = real Search service.
Pipeline: DirectoryLoader -> RecursiveCharacterTextSplitter -> OpenAIEmbeddings -> vector store -> retriever -> (1) chain | (2) agent tool.
Notes (verified in 1.5.2): * InMemoryVectorStore has NO relevance_score_fn -> retriever search_type="similarity_score_threshold" raises
 NotImplementedError; threshold on its cosine score by hand (below). FAISS default score is L2-derived (0.3 = good hit), threshold works.
 * `langchain.retrievers` is gone in 1.x: EnsembleRetriever / ContextualCompressionRetriever / CrossEncoderReranker -> `langchain_classic`.
 * Hybrid = BM25 + vector via EnsembleRetriever (RRF); BM25's whitespace tokenizer fails on Korean particles -> pass preprocess_func.
 * Rerank = ContextualCompressionRetriever(CrossEncoderReranker) or Azure AI Search semantic ranker (search_type="semantic_hybrid").
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # make samples/common.py importable

from langchain.agents import create_agent
from langchain_community.document_loaders import DirectoryLoader, TextLoader
from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableLambda, RunnableParallel, RunnablePassthrough
from langchain_core.tools import tool
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_text_splitters import RecursiveCharacterTextSplitter

from common import astra, embeddings

DATA = Path(__file__).parent / "data"
PROMPT = ChatPromptTemplate.from_messages([
    ("system", "Answer ONLY from the numbered context and cite sources like [1]. If the context lacks the answer, say you don't know. "
               "Reply in the language of the question."),
    ("human", "Context:\n{context}\n\nQuestion: {question}")])
EVAL = [("Aurora AX-200의 청정 공기 공급량(CADR)은 얼마인가요?", "450"), ("How many months of warranty does the Aurora main unit have?", "24"),
        ("Aurora 정품 필터 가격은 얼마인가요?", "39,000"), ("How many days after purchase can I request a refund?", "14 days"),
        ("How long does Contoso keep device telemetry?", "90 days"), ("How many devices can one Contoso Home account manage?", "8 devices")]


def load_and_split(chunk_size: int = 350, overlap: int = 50) -> list[Document]:
    """Load -> split. metadata['source'] becomes a short file name; add_start_index keeps the char offset for citations."""
    docs = DirectoryLoader(str(DATA), glob="*.md", loader_cls=TextLoader, loader_kwargs={"encoding": "utf-8"}).load()
    for d in docs:
        d.metadata["source"] = Path(d.metadata["source"]).name
    return RecursiveCharacterTextSplitter(chunk_size=chunk_size, chunk_overlap=overlap, add_start_index=True).split_documents(docs)


def threshold_retriever(store: InMemoryVectorStore, k: int = 4, min_score: float = 0.3) -> RunnableLambda:
    """k-NN + cosine-score floor (on-topic ~0.5-0.7, off-topic ~0.05 with text-embedding-3-large)."""
    return RunnableLambda(lambda q: [d for d, s in store.similarity_search_with_score(q, k=k) if s >= min_score])


def hybrid_retriever(chunks: list[Document], vector_retriever, k: int = 4):
    """BM25 (keywords/codes like 'E02') + vector, fused by reciprocal rank. Char-bigrams make BM25 usable for Korean."""
    from langchain_classic.retrievers import EnsembleRetriever
    from langchain_community.retrievers import BM25Retriever

    def toks(text: str) -> list[str]:
        return [t for w in text.lower().split() for t in [w, *(w[i:i + 2] for i in range(len(w) - 1))]]

    bm25 = BM25Retriever.from_documents(chunks, k=k, preprocess_func=toks)
    return EnsembleRetriever(retrievers=[bm25, vector_retriever], weights=[0.4, 0.6])


def azure_search_retriever(embedding, endpoint: str, index_name: str = "contoso-kb", credential=None, key: str | None = None):
    """Azure AI Search via langchain_azure_ai (Mock-tested; real service = Signature-only). Index with store.add_documents(chunks)."""
    from langchain_azure_ai.vectorstores import AzureSearch

    store = AzureSearch(azure_search_endpoint=endpoint, azure_search_key=key, azure_credential=credential, index_name=index_name,
                        embedding_function=embedding, search_type="hybrid", vector_search_dimensions=3072)
    return store.as_retriever(search_type="hybrid", k=4)  # also: "similarity", "semantic_hybrid" (+ *_score_threshold)


def format_docs(docs: list[Document]) -> str:
    return "\n\n".join(f"[{i}] ({d.metadata['source']}) {d.page_content}" for i, d in enumerate(docs, 1))


def rag_chain(retriever, llm):
    """(1) Classic 2-step RAG: retrieve -> stuff into prompt -> generate."""
    return {"context": retriever | format_docs, "question": RunnablePassthrough()} | PROMPT | llm | StrOutputParser()


def rag_with_sources(retriever, llm):
    """(3) Same chain but returns {docs, question, answer} so the UI can show the cited chunks."""
    answer = RunnablePassthrough.assign(context=lambda x: format_docs(x["docs"])) | PROMPT | llm | StrOutputParser()
    return RunnableParallel(docs=retriever, question=RunnablePassthrough()).assign(answer=answer)


def cited_sources(result: dict) -> list[str]:
    """Map the [n] markers in the answer back to file names; ignores out-of-range numbers (hallucinated citations)."""
    nums = {int(n) for n in re.findall(r"\[(\d+)\]", result["answer"])}
    return sorted({result["docs"][n - 1].metadata["source"] for n in nums if 0 < n <= len(result["docs"])})


def kb_agent(retriever, llm=None):
    """(2) Agentic RAG: the retriever is a tool; the model decides whether/how often to search. Chunks ride in ToolMessage.artifact."""
    @tool(response_format="content_and_artifact")
    def search_kb(query: str):
        """Search the Contoso Aurora knowledge base (Korean/English). Re-query with other words if nothing relevant."""
        docs = retriever.invoke(query)
        return format_docs(docs) or "No relevant documents.", docs

    return create_agent(llm or astra(), tools=[search_kb], system_prompt="Use search_kb to answer; cite file names. Say 'I don't know' if absent.")


def hit_rate(name: str, answers: list[str]) -> float:
    hits = sum(exp in a for (_, exp), a in zip(EVAL, answers))
    print(f"[eval] {name:28} hit-rate {hits}/{len(EVAL)}")
    return hits / len(EVAL)


def main() -> None:
    chunks, emb, llm = load_and_split(), embeddings(), astra()
    mem, faiss = InMemoryVectorStore.from_documents(chunks, emb), FAISS.from_documents(chunks, emb)
    print(f"chunks={len(chunks)} dims={len(emb.embed_query('x'))}")
    q = EVAL[0][0]
    for name, r in [("InMemory similarity k=3", mem.as_retriever(search_kwargs={"k": 3})),
                    ("InMemory MMR k=3", mem.as_retriever(search_type="mmr", search_kwargs={"k": 3, "fetch_k": 8, "lambda_mult": 0.5})),
                    ("InMemory cosine>=0.3", threshold_retriever(mem)),
                    ("FAISS score>=0.25", faiss.as_retriever(search_type="similarity_score_threshold", search_kwargs={"score_threshold": 0.25, "k": 4})),
                    ("Hybrid BM25+vector", hybrid_retriever(chunks, mem.as_retriever(search_kwargs={"k": 4})))]:
        print(f"  {name:24}", [d.metadata["source"] for d in r.invoke(q)])
    qs = [q for q, _ in EVAL]
    sim = mem.as_retriever(search_kwargs={"k": 4})
    hit_rate("2-step chain / InMemory", rag_chain(sim, llm).batch(qs))
    hit_rate("2-step chain / FAISS MMR", rag_chain(faiss.as_retriever(search_type="mmr", search_kwargs={"k": 4, "fetch_k": 10}), llm).batch(qs))
    agent_out = kb_agent(sim, llm).batch([{"messages": [("user", x)]} for x in qs])
    hit_rate("agentic RAG (tool)", [o["messages"][-1].text for o in agent_out])
    res = rag_with_sources(threshold_retriever(mem), llm).invoke("Aurora 필터는 얼마나 자주 교체하고 어떻게 초기화하나요?")
    print("[citations]", res["answer"].replace("\n", " ")[:160], "->", cited_sources(res))
    print("[abstain]  ", rag_chain(threshold_retriever(mem), llm).invoke("What is the capital of France?")[:100])


if __name__ == "__main__":
    main()
