from django.core.management.base import BaseCommand
from catalog.models import Product, FAQ
from langchain_chroma import Chroma
from langchain_openai import OpenAIEmbeddings

class Command(BaseCommand):
    def handle(self, *args, **options):
        embeddings = OpenAIEmbeddings()
        store = Chroma(persist_directory="./chroma_db", embedding_function=embeddings)
        # Add products
        products = Product.objects.all()
        docs = [f"Product: {p.name}\nDescription: {p.description}\nPrice: ${p.price}\nStock: {p.stock}" for p in products]
        ids = [f"prod_{p.id}" for p in products]
        store.add_texts(docs, ids=ids)

        # Add FAQs
        faqs = FAQ.objects.all()
        docs = [f"Q: {f.question}\nA: {f.answer}" for f in faqs]
        ids = [f"faq_{f.id}" for f in faqs]
        store.add_texts(docs, ids=ids)
        self.stdout.write("Vectors loaded successfully.")