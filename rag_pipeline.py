"""RAG pipeline: retrieve relevant travel chunks, then generate an answer."""

from __future__ import annotations

from answer_generator import AnswerGenerator
from retriever import Retriever


class RAGPipeline:
    def __init__(self, top_k: int = 5):
        self.retriever = Retriever(top_k=top_k)
        self.generator = AnswerGenerator()

    def ask(self, question: str) -> str:
        chunks = self.retriever.search(question)
        if not chunks:
            return (
                "I could not find travel information about that in my "
                "knowledge base. Please check the official GB tourism "
                "website: https://visitgilgitbaltistan.gov.pk/"
            )
        answer = self.generator.generate(question, chunks)
        sources = []
        for chunk in chunks:
            url = chunk["source_url"]
            if url not in sources:
                sources.append(url)
        if sources:
            answer += "\n\n**Sources:** " + " · ".join(
                f"[{url.split('/')[2]}]({url})" for url in sources[:3])
        return answer
