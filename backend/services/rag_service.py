import os
import torch
from iLogger import Logger
from langchain_community.document_loaders import PyPDFLoader, TextLoader
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_postgres import PGVector
from langchain_core.documents import Document as LC_Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from database import SQLALCHEMY_DATABASE_URL
from sqlalchemy.orm import Session
from models.document import Document as DB_Document
import psycopg2

logger = Logger("MindFlow:backend")

# Use HuggingFace sentence-transformers and torch for local embeddings
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
device = 'cuda' if torch.cuda.is_available() else 'cpu'
embeddings = HuggingFaceEmbeddings(model_name=EMBEDDING_MODEL, model_kwargs={'device': device})

def get_vector_with_embedding(collection_name):
    """
    Initialize PGVector with the specified collection name.
    """
    try:
        return PGVector(
            connection=SQLALCHEMY_DATABASE_URL,
            collection_name=collection_name,
            embeddings=embeddings,
            use_jsonb=True
        )
    except Exception as ex:
        logger.error(f"Error in vector embedding: {ex}")
        raise

from services.llm_service import extract_topics_from_text, extract_connections_from_context
from services.topic_utils import deduplicate_topics, embeddings
import requests
import json
from sqlalchemy.orm import Session
from models.topic import Topic
import numpy as np



def save_topics_to_db(topics: list[dict], doc_id: int, db: Session):
    """Saves the extracted topics and their connections to the database."""
    if not db or not topics:
        return

    # Deduplicate by topic name, merging connections
    temp: dict[str, dict] = {}
    for t_data in topics:
        name = t_data.get("topic")
        if not name:
            continue
        if name not in temp:
            temp[name] = {
                "to": set(t_data.get("connections_to", [])),
                "from": set(t_data.get("connections_from", []))
            }
        else:
            temp[name]["to"].update(t_data.get("connections_to", []))
            temp[name]["from"].update(t_data.get("connections_from", []))

    try:
        for name, data in temp.items():
            topic_obj = Topic(
                document_id=doc_id,
                topic_name=name,
                connected_to=", ".join(sorted(data["to"])) if data["to"] else None,
                connected_from=", ".join(sorted(data["from"])) if data["from"] else None,
            )
            db.add(topic_obj)

        db.commit()
        logger.info(f"Saved {len(temp)} topics for doc {doc_id}")
    except Exception as e:
        logger.error(f"Error saving topics to DB: {e}")
        db.rollback()

def process_file_and_embed(file_path: str, filename: str, doc_id: int, db: Session):
    """
    Two-phase topic extraction and embedding pipeline:
      Phase 1 - Extract all main topic names from text chunks (no connections).
      Phase 2 - For each topic, fetch RAG context from the embedded vectors,
                then ask the LLM to determine connections from that grounded context.
    """
    if filename.endswith('.pdf'):
        loader = PyPDFLoader(file_path)
    else:
        loader = TextLoader(file_path, autodetect_encoding=True)

    documents = loader.load()
    text_splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
    splits = text_splitter.split_documents(documents)

    # Add metadata to splits
    for split in splits:
        split.metadata['filename'] = filename
        split.metadata['document_id'] = doc_id

    # Embed documents first so we can do RAG queries in Phase 2
    collection_name = f"doc_{doc_id}_embeddings"
    vectorstore = get_vector_with_embedding(collection_name)
    vectorstore.add_documents(documents=splits)
    logger.info(f"Embedded {len(splits)} splits for doc {doc_id}")

    # ── Phase 1: Extract main topics from each chunk, deduplicate globally ──
    raw_topic_names: list[str] = []
    for split in splits:
        chunk_topics = extract_topics_from_text(split.page_content)
        raw_topic_names.extend(chunk_topics)

    # Deduplicate using semantic similarity
    unique_topics = deduplicate_topics(raw_topic_names)
    logger.info(f"Phase 1 complete: {len(unique_topics)} unique topics for doc {doc_id}")

    if not unique_topics:
        return True

    # ── Phase 2: For each topic, RAG → LLM → connections ──
    enriched_topics: list[dict] = []
    for topic in unique_topics:
        try:
            # Query the already-embedded vectorstore for context about this topic
            rag_results = vectorstore.similarity_search(topic, k=4)
            context = "\n".join(r.page_content for r in rag_results) if rag_results else ""

            # Ask LLM to find connections using the RAG context and full topic list
            topic_with_connections = extract_connections_from_context(topic, unique_topics, context)
            enriched_topics.append(topic_with_connections)
        except Exception as e:
            logger.error(f"Phase 2 failed for topic '{topic}': {e}")
            enriched_topics.append({"topic": topic, "connections_to": [], "connections_from": []})

    logger.info(f"Phase 2 complete: connections resolved for {len(enriched_topics)} topics")

    # Save enriched topics (with connections) to DB
    if db and doc_id:
        save_topics_to_db(enriched_topics, doc_id, db)

    return True


def fetch_related_files(user_question, document_id: int, top_k=5, db: Session = None):
    """
    Retrieve top-k relevant documents from PGVector based on user query and document_id.
    """
    if not user_question:
        raise ValueError("User question cannot be empty")

    docs = []
    try:
        collection_name = f"doc_{document_id}_embeddings"

        try:
            vectordb = get_vector_with_embedding(collection_name)
            # similarity_search returns LC_Document objects
            results = vectordb.similarity_search(user_question, k=top_k)
            docs.extend(results)
        except Exception as e:
            logger.error(f"Failed fetching from collection {collection_name}: {e}", exc_info=True)

        return docs

    except Exception as e:
        logger.error(f"Error fetching related files: {e}", exc_info=True)
        raise

def delete_related_files(filename: str, document_id: int):
    """
    Delete all stored embeddings for a given document using raw SQL.
    """
    try:
        # LangChain usually wants postgresql+psycopg2 but the base URL is often just postgresql
        conn_str = SQLALCHEMY_DATABASE_URL
        
        with psycopg2.connect(conn_str) as conn:
            with conn.cursor() as cursor:
                query = """
                DELETE FROM langchain_pg_embedding
                WHERE cmetadata->>'filename' = %s
                  AND cmetadata->>'document_id' = %s
                """
                params = [filename, str(document_id)]
                cursor.execute(query, params)
                conn.commit()
        return True
    except Exception as e:
        logger.error(f"Error in deleting PgVector files: {e}")
        return False
