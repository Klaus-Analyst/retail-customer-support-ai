from __future__ import annotations

import os
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from chat.agent.knowledge_base import build_documents, save_snapshot


class Command(BaseCommand):
    help = "Build the demo knowledge snapshot and, when configured, persist embeddings to Chroma."

    def handle(self, *args, **options):
        documents = build_documents()
        if not documents:
            self.stdout.write(self.style.WARNING("No products or FAQs found. Nothing to load."))
            return

        snapshot_path = save_snapshot(documents)
        self.stdout.write(self.style.SUCCESS(f"Saved local knowledge snapshot to {snapshot_path}"))

        api_key = getattr(settings, "OPENAI_API_KEY", "") or os.environ.get("OPENAI_API_KEY")
        if not api_key:
            self.stdout.write(
                self.style.WARNING(
                    "OPENAI_API_KEY is not set. Skipping Chroma embedding generation and keeping the local snapshot only."
                )
            )
            return

        try:
            from langchain_chroma import Chroma
            from langchain_openai import OpenAIEmbeddings
        except Exception as exc:
            self.stdout.write(self.style.WARNING(f"Chroma/OpenAI libraries unavailable: {exc}"))
            return

        persist_directory = Path(settings.BASE_DIR) / "chroma_db"
        store = Chroma(
            collection_name="retail_support",
            persist_directory=str(persist_directory),
            embedding_function=OpenAIEmbeddings(),
        )

        ids = [document["id"] for document in documents]
        texts = [document["text"] for document in documents]
        metadatas = [document["metadata"] | {"kind": document["kind"], "title": document["title"]} for document in documents]

        try:
            store.delete(ids=ids)
        except Exception:
            pass

        store.add_texts(texts=texts, metadatas=metadatas, ids=ids)
        self.stdout.write(self.style.SUCCESS(f"Loaded {len(documents)} documents into Chroma at {persist_directory}"))