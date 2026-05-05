from __future__ import annotations

from decimal import Decimal

from django.core.management.base import BaseCommand

from catalog.models import FAQ, Product
from orders.models import Order


class Command(BaseCommand):
    help = "Seed a small retail dataset for demonstrating the support assistant."

    def handle(self, *args, **options):
        products = [
            {
                "name": "StormGuard Jacket",
                "description": "A lightweight waterproof jacket designed for rainy commutes and weekend hikes.",
                "price": Decimal("89.99"),
                "stock": 14,
                "category": "Outerwear",
            },
            {
                "name": "CityWalk Coat",
                "description": "A mid-length insulated coat for cool weather with a removable hood.",
                "price": Decimal("129.99"),
                "stock": 7,
                "category": "Outerwear",
            },
            {
                "name": "TrailRunner Backpack",
                "description": "A compact everyday backpack with a padded laptop sleeve and water-resistant shell.",
                "price": Decimal("64.50"),
                "stock": 22,
                "category": "Accessories",
            },
        ]

        for payload in products:
            Product.objects.update_or_create(name=payload["name"], defaults=payload)

        faqs = [
            {
                "question": "What is your return policy for online orders?",
                "answer": "Online purchases can be returned within 30 days of delivery if the item is unused and includes the original tags.",
                "category": "returns",
            },
            {
                "question": "How long does shipping take?",
                "answer": "Standard shipping usually arrives in 3 to 5 business days, while express shipping arrives in 1 to 2 business days.",
                "category": "shipping",
            },
            {
                "question": "Do you offer exchanges?",
                "answer": "Yes. Exchanges are supported for eligible items within the same 30-day window, subject to stock availability.",
                "category": "returns",
            },
        ]

        for payload in faqs:
            FAQ.objects.update_or_create(question=payload["question"], defaults=payload)

        orders = [
            {
                "order_number": "RS10001",
                "email": "customer@example.com",
                "status": "shipped",
                "total": Decimal("89.99"),
            },
            {
                "order_number": "RS10002",
                "email": "alex@example.com",
                "status": "processing",
                "total": Decimal("129.99"),
            },
        ]

        for payload in orders:
            Order.objects.update_or_create(order_number=payload["order_number"], defaults=payload)

        self.stdout.write(self.style.SUCCESS("Demo products, FAQs, and orders are ready."))