from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from catalog.models import FAQ, Product
from orders.models import Order


@override_settings(OPENAI_API_KEY="")
class ChatFlowTests(TestCase):
	@classmethod
	def setUpTestData(cls):
		Product.objects.create(
			name="StormGuard Jacket",
			description="A lightweight waterproof jacket designed for rainy commutes and weekend hikes.",
			price="89.99",
			stock=14,
			category="Outerwear",
		)
		Product.objects.create(
			name="CityWalk Coat",
			description="A mid-length insulated coat for cool weather with a removable hood.",
			price="129.99",
			stock=7,
			category="Outerwear",
		)
		FAQ.objects.create(
			question="Do you offer exchanges?",
			answer="Yes. Exchanges are supported for eligible items within the same 30-day window, subject to stock availability.",
			category="returns",
		)
		FAQ.objects.create(
			question="How long does shipping take?",
			answer="Standard shipping usually arrives in 3 to 5 business days, while express shipping arrives in 1 to 2 business days.",
			category="shipping",
		)
		FAQ.objects.create(
			question="What is your return policy for online orders?",
			answer="Online purchases can be returned within 30 days of delivery if the item is unused and includes the original tags.",
			category="returns",
		)
		Order.objects.create(
			email="customer@example.com",
			order_number="RS10001",
			status="shipped",
			total="89.99",
		)

	def setUp(self):
		self.client = APIClient()

	def test_greeting_does_not_dump_catalog(self):
		response = self.client.post("/api/chat/", {"message": "hi"}, format="json")
		self.assertEqual(response.status_code, 200)
		body = response.json()
		self.assertEqual(body["intent"], "greeting")
		self.assertNotIn("FAQ:", body["response"])
		self.assertIn("help", body["response"].lower())

	def test_shipping_question_returns_shipping_answer(self):
		response = self.client.post("/api/chat/", {"message": "how long does shipping take"}, format="json")
		self.assertEqual(response.status_code, 200)
		body = response.json()
		self.assertEqual(body["intent"], "shipping_question")
		self.assertIn("3 to 5 business days", body["response"])

	def test_catalog_browse_returns_products(self):
		response = self.client.post("/api/chat/", {"message": "which products do you have"}, format="json")
		self.assertEqual(response.status_code, 200)
		body = response.json()
		self.assertEqual(body["intent"], "catalog_browse")
		self.assertIn("StormGuard Jacket", body["response"])
		self.assertNotIn("Do you offer exchanges", body["response"])

	def test_budget_product_search_prefers_matching_products(self):
		response = self.client.post("/api/chat/", {"message": "Do you have a waterproof jacket under $100?"}, format="json")
		self.assertEqual(response.status_code, 200)
		body = response.json()
		self.assertEqual(body["intent"], "product_search")
		self.assertIn("StormGuard Jacket", body["response"])
		self.assertNotIn("How long does shipping take", body["response"])
