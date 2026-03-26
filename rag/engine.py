from langchain_community.vectorstores import FAISS
from langchain_openai import OpenAIEmbeddings
from langchain_core.documents import Document
import os

class RAGSearch:
    def __init__(self, data_path="data/resumes/"):
        self.embeddings = OpenAIEmbeddings()
        self.vector_store = None
        self.data_path = data_path
        if not os.path.exists(data_path):
            os.makedirs(data_path)

    def ingest_resumes(self, resumes: list[dict]):
        """
        Ingest resumes into FAISS.
        resumes: list of dict with 'id' and 'text'
        """
        docs = [Document(page_content=r['text'], metadata={"id": r['id']}) for r in resumes]
        self.vector_store = FAISS.from_documents(docs, self.embeddings)
        self.vector_store.save_local("faiss_index")

    def search(self, query: str, top_k=10):
        if not self.vector_store:
            if os.path.exists("faiss_index"):
                self.vector_store = FAISS.load_local("faiss_index", self.embeddings, allow_dangerous_deserialization=True)
            else:
                return []
        
        results = self.vector_store.similarity_search_with_relevance_scores(query, k=top_k)
        return [{"id": doc.metadata['id'], "content": doc.page_content, "score": score} for doc, score in results]
