# Retail Support AI Agent

Retail Support AI Agent is a Django-based customer support assistant designed for retail scenarios such as order tracking, shipping questions, return requests, product discovery, and escalation to a human agent when needed.

The goal of the project is to show how AI can improve the customer experience by handling common support questions faster, more consistently, and with better context than a simple rule-based chatbot.

## What This Project Does

This project simulates an intelligent retail support workspace where a customer can chat naturally and get help with tasks such as:

- checking an order status
- asking about shipping timelines
- understanding return or exchange policies
- searching for products by need or budget
- escalating urgent complaints to a human support path

Instead of relying only on fixed responses, the assistant combines structured retail data with AI-driven intent understanding and response generation.

## Why This Is Useful In Retail

Retail customer support teams spend a large amount of time answering repeated questions such as:

- Where is my order?
- How long does shipping take?
- Can I return this item?
- Do you have this product in stock?

An AI assistant like this can reduce that load by handling routine queries automatically and consistently.

Business value in a retail scenario:

- faster first-response time for customers
- reduced workload for human support staff
- better handling of high-volume repetitive questions
- improved consistency in policy-based answers
- more natural product assistance for shoppers
- quicker escalation when a human should take over

In practice, this means support teams can focus more on complex cases while customers get useful answers immediately.

## How AI Is Used

This project uses AI in a practical, layered way rather than treating every message as a generic chatbot prompt.

### 1. Intent Recognition

The assistant determines what the user is trying to do, for example:

- greeting
- order status
- return request
- shipping question
- product search
- catalog browse
- complaint

It uses a hybrid approach:

- deterministic heuristics for clear, obvious requests
- optional OpenAI-assisted classification for more natural or ambiguous inputs

This makes the system more reliable than a pure prompt-only approach.

### 2. Entity Extraction

The assistant extracts useful details from the user message, such as:

- order number
- product name
- budget or price limit

That allows the system to respond more accurately and route requests correctly.

### 3. Grounded Responses

The assistant does not answer only from general model knowledge. It is grounded on project data such as:

- product catalog data
- FAQ and policy entries
- order records

This helps reduce hallucination and makes the answers more useful in a real retail context.

### 4. Optional LLM Response Enhancement

When an OpenAI API key is available, the system can use the model to:

- improve intent parsing for natural language inputs
- turn grounded data into more natural customer-friendly responses

If no key is configured, the project still works using the local logic and knowledge snapshot.

## Core Features

- Django backend with a browser-based support chat UI
- LangGraph workflow for routing and conversation logic
- SQLite-backed demo data for products, FAQs, and orders
- product search with budget-aware matching
- return and exchange support using stored FAQ/policy content
- order lookup using sample order records
- human handoff flow for urgent complaints
- seeded demo data for quick setup
- demo screenshot gallery in the `demo/` folder

## High-Level Architecture

The project is organized into a few simple apps:

- `catalog/` stores products and FAQs
- `orders/` stores order data
- `chat/` handles the support conversation, API, agent workflow, and management commands
- `templates/` contains the chat interface

Important pieces:

- `chat/agent/graph.py`: routing, intent handling, clarification, order lookup, product search, escalation, and AI-assisted response flow
- `chat/agent/knowledge_base.py`: builds and searches the local knowledge snapshot
- `chat/management/commands/seed_demo_data.py`: loads demo products, FAQs, and orders
- `chat/management/commands/load_vectors.py`: builds the local knowledge snapshot and optional Chroma embeddings

### Architecture Diagram

```mermaid
flowchart LR
	U[Customer in Web UI] --> T[Django Template Chat Interface]
	T --> V[/api/chat/]
	V --> G[LangGraph Agent Workflow]

	G --> I[Intent and Entity Detection]
	G --> O[Order Lookup]
	G --> K[Knowledge Search]
	G --> E[Escalation Path]

	O --> DB[(SQLite Orders)]
	K --> C[(Catalog and FAQ Data)]
	K --> S[(Local Knowledge Snapshot)]

	G -. optional .-> LLM[OpenAI Model]
	S -. optional embeddings .-> CH[Chroma Vector Store]

	DB --> G
	C --> G
	S --> G
	LLM --> G
	CH --> G

	G --> R[Grounded Support Response]
	R --> T
```

## Demo Scenarios Covered

This build supports scenarios such as:

- `Where is my order RS10001?`
- `How long does shipping take?`
- `Do you offer exchanges?`
- `Can I return a coat bought online last month?`
- `Do you have a waterproof jacket under $100?`
- `Which products do you have?`
- `I want to speak to a human agent right now.`

## Setup

### Requirements

- Python 3.12+
- pip
- optional OpenAI API key for stronger AI-assisted responses and embeddings

### Install Dependencies

```bash
pip install -r requirements.txt
```

### Run Migrations

```bash
python manage.py migrate
```

### Seed Demo Data

```bash
python manage.py seed_demo_data
```

### Build the Knowledge Snapshot

```bash
python manage.py load_vectors
```

If an OpenAI API key is available, this step can also build embeddings for Chroma.

### Start the App

```bash
python manage.py runserver
```

Then open:

```text
http://127.0.0.1:8000/
```

## OpenAI API Key

The project can run without an API key, but adding one improves some AI-assisted parts of the flow.

Benefits of using an API key:

- better handling of natural, less structured customer inputs
- more natural final responses
- optional embedding generation for retrieval

Without a key, the assistant still works using heuristic routing, local data, and the knowledge snapshot.

## Testing

Run the focused chat tests with:

```bash
python manage.py test chat.tests
```

These tests cover the improved chat behavior for greetings, shipping questions, catalog browsing, and budget-based product search.

## Demo Screenshots

The `demo/` folder contains screenshots of the interface and responses.

### Dashboard View

![Retail Support UI](demo/screenshot1.PNG)

### Chat Responses

![Retail Support Conversation](demo/screenshot2.PNG)

### Additional Scenario View

![Retail Support Demo Scenario](demo/screenshot3.PNG)

## Retail Impact Summary

This project demonstrates how AI can support a real retail operation by combining:

- customer-friendly chat interactions
- grounded business data
- faster resolution for routine support requests
- reduced manual effort for repetitive questions
- clearer escalation when human intervention is necessary

In a real business setting, this kind of system can help save time, improve response quality, and provide a more scalable support experience.

## Future Improvements

Possible next steps for the project:

- store locator support with real location data
- true support ticket creation for escalations
- conversation analytics and feedback capture
- authentication for customer history and account-linked order lookup
- more advanced product recommendation logic
- deployment configuration for production use

## Summary

Retail Support AI Agent is a practical portfolio-style example of how AI can be used in retail support, not just as a chatbot, but as a grounded assistant that can understand intent, use business data, and improve customer service efficiency.