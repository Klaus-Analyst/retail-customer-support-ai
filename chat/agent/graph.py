from __future__ import annotations

import json
import re
from functools import lru_cache
from typing import Any, Dict, List, Literal, TypedDict

from django.conf import settings
from langgraph.graph import END, StateGraph
from pydantic import BaseModel, Field

from catalog.models import FAQ, Product
from orders.models import Order

from .knowledge_base import list_products, search_documents, search_faqs, search_products


class AgentState(TypedDict):
    messages: List[Dict[str, str]]
    last_intent: str
    entities: Dict[str, Any]
    sentiment: str
    needs_clarification: bool
    clarification_question: str
    response: str


ORDER_NUMBER_PATTERN = re.compile(r"\b(?:[A-Z]{2,}-?\d{3,}|\d{5,})\b", re.IGNORECASE)
PRICE_PATTERN = re.compile(r"(?:under|below|less than)\s*\$?(\d+(?:\.\d{1,2})?)|\$\s*(\d+(?:\.\d{1,2})?)")
SEVERE_COMPLAINT_MARKERS = {"human", "agent", "manager", "terrible", "awful", "furious", "unacceptable"}
MILD_COMPLAINT_MARKERS = {"frustrated", "upset", "annoyed", "disappointed", "angry"}
GREETING_MARKERS = {"hi", "hello", "hey", "good morning", "good afternoon", "good evening"}


class IntentPayload(BaseModel):
    intent: Literal[
        "greeting",
        "order_status",
        "return_request",
        "shipping_question",
        "product_search",
        "catalog_browse",
        "store_locator",
        "complaint",
        "general",
    ]
    sentiment: Literal["neutral", "mild", "high"] = "neutral"
    needs_clarification: bool = False
    clarification_question: str = ""
    entities: Dict[str, Any] = Field(default_factory=dict)


@lru_cache(maxsize=1)
def _get_llm():
    api_key = getattr(settings, "OPENAI_API_KEY", "")
    if not api_key:
        return None

    from langchain_openai import ChatOpenAI

    return ChatOpenAI(api_key=api_key, model=getattr(settings, "OPENAI_MODEL", "gpt-4o-mini"), temperature=0.2)


def _latest_user_message(state: AgentState) -> str:
    for message in reversed(state["messages"]):
        if message.get("role") == "user":
            return message.get("content", "")
    return ""


def _history_text(state: AgentState) -> str:
    return "\n".join(f"{message['role']}: {message['content']}" for message in state["messages"][-6:])


def _extract_order_number(text: str) -> str:
    match = ORDER_NUMBER_PATTERN.search(text)
    return match.group(0).upper() if match else ""


def _extract_budget(text: str) -> float | None:
    match = PRICE_PATTERN.search(text.lower())
    if not match:
        return None

    price = match.group(1) or match.group(2)
    return float(price) if price else None


def _extract_product_name(text: str) -> str:
    lowered = text.lower()
    for product in Product.objects.all().only("name"):
        if product.name.lower() in lowered:
            return product.name
    return ""


def _looks_like_greeting(text: str) -> bool:
    normalized = text.strip().lower()
    return normalized in GREETING_MARKERS or normalized.startswith(tuple(GREETING_MARKERS))


def _llm_intent(state: AgentState) -> IntentPayload | None:
    llm = _get_llm()
    if llm is None:
        return None

    history = _history_text(state)
    query = _latest_user_message(state)
    structured = llm.with_structured_output(IntentPayload, method="function_calling")
    prompt = (
        "You are classifying a retail support message. "
        "Use the full conversation to infer the best intent and any useful entities. "
        "Allowed intents: greeting, order_status, return_request, shipping_question, product_search, "
        "catalog_browse, store_locator, complaint, general. "
        "Mark needs_clarification true only when essential information is missing. "
        "For entities, include product_name, order_number, max_price, or topic when present.\n\n"
        f"Conversation:\n{history}\n\nLatest user message: {query}"
    )
    try:
        return structured.invoke(prompt)
    except Exception:
        return None


def _heuristic_intent(state: AgentState) -> IntentPayload:
    query = _latest_user_message(state)
    lowered = query.lower()

    order_number = _extract_order_number(query)
    product_name = _extract_product_name(query)
    budget = _extract_budget(query)

    intent = "general"
    if _looks_like_greeting(query):
        intent = "greeting"
    elif any(term in lowered for term in ["track", "where is", "order status", "order update", "shipping status"]):
        intent = "order_status"
    elif any(term in lowered for term in ["return", "refund", "exchange"]):
        intent = "return_request"
    elif any(term in lowered for term in ["shipping", "delivery", "ship", "arrive"]):
        intent = "shipping_question"
    elif any(term in lowered for term in ["which products", "what products", "what do you have", "show products", "catalog"]):
        intent = "catalog_browse"
    elif any(term in lowered for term in ["store", "location", "nearest branch", "opening hours"]):
        intent = "store_locator"
    elif any(term in lowered for term in ["issue", "problem", "complaint", "unhappy", "bad service"]):
        intent = "complaint"
    elif product_name or any(term in lowered for term in ["product", "price", "stock", "available", "recommend", "jacket", "coat", "backpack"]):
        intent = "product_search"

    if intent == "general" and any(term in lowered for term in SEVERE_COMPLAINT_MARKERS | MILD_COMPLAINT_MARKERS):
        intent = "complaint"

    sentiment = "neutral"
    if any(term in lowered for term in SEVERE_COMPLAINT_MARKERS):
        sentiment = "high"
    elif any(term in lowered for term in MILD_COMPLAINT_MARKERS):
        sentiment = "mild"

    entities: Dict[str, Any] = {}
    if order_number:
        entities["order_number"] = order_number
    if product_name:
        entities["product_name"] = product_name
    if budget is not None:
        entities["max_price"] = budget

    needs_clarification = intent == "order_status" and not order_number
    clarification_question = "Please share your order number and I will check the latest status for you." if needs_clarification else ""
    return IntentPayload(
        intent=intent,
        sentiment=sentiment,
        needs_clarification=needs_clarification,
        clarification_question=clarification_question,
        entities=entities,
    )


def _answer_with_llm(query: str, context: str, history: str) -> str | None:
    llm = _get_llm()
    if llm is None:
        return None

    prompt = (
        "You are a retail support assistant. Write a concise, natural answer using only the provided context. "
        "If the context does not answer the question, say what is missing and ask one useful follow-up. "
        "Do not invent products, policies, or order details.\n\n"
        f"Conversation:\n{history}\n\n"
        f"Context:\n{context or 'No external context available.'}\n\n"
        f"Latest user message: {query}"
    )
    try:
        response = llm.invoke(prompt)
        return response.content.strip()
    except Exception:
        return None


def extract_intent(state: AgentState) -> AgentState:
    heuristic = _heuristic_intent(state)
    llm_payload = _llm_intent(state)
    payload = heuristic

    if llm_payload is not None:
        merged_entities = {**heuristic.entities, **llm_payload.entities}
        if heuristic.intent == "general":
            payload = llm_payload.model_copy(update={"entities": merged_entities})
        elif llm_payload.intent == heuristic.intent:
            payload = llm_payload.model_copy(
                update={
                    "entities": merged_entities,
                    "needs_clarification": heuristic.needs_clarification and llm_payload.needs_clarification,
                    "clarification_question": heuristic.clarification_question or llm_payload.clarification_question,
                }
            )
        else:
            payload = heuristic.model_copy(update={"entities": merged_entities})

    state["last_intent"] = payload.intent
    state["entities"] = payload.entities
    state["sentiment"] = payload.sentiment
    state["needs_clarification"] = payload.needs_clarification
    state["clarification_question"] = payload.clarification_question
    return state


def ask_clarification(state: AgentState) -> AgentState:
    if state["last_intent"] == "order_status":
        state["clarification_question"] = "Please share your order number and I will check the latest status for you."
    else:
        state["clarification_question"] = "Could you clarify what you need help with so I can route this correctly?"
    state["response"] = state["clarification_question"]
    return state


def lookup_order(state: AgentState) -> AgentState:
    order_number = state["entities"].get("order_number")
    order = Order.objects.filter(order_number__iexact=order_number).first()
    if not order:
        state["response"] = (
            f"I could not find order {order_number}. Please confirm the order number or share the email used at checkout."
        )
        return state

    state["response"] = (
        f"Order {order.order_number} is currently {order.status}. "
        f"It was placed on {order.created_at:%Y-%m-%d} and the order total is ${order.total}."
    )
    return state


def _grounding_context(query: str) -> str:
    documents = search_documents(query, limit=3)
    return "\n\n".join(document["text"] for document in documents)


def _format_products(products: List[Product]) -> str:
    return "\n".join(
        f"- {product.name}: ${product.price} ({product.stock} in stock). {product.description}"
        for product in products
    )


def _format_faqs(faqs: List[FAQ]) -> str:
    return "\n".join(f"- {faq.question} {faq.answer}" for faq in faqs)


def generate_response(state: AgentState) -> AgentState:
    query = _latest_user_message(state)
    intent = state["last_intent"]
    product_name = state["entities"].get("product_name")
    history = _history_text(state)

    if intent == "greeting":
        state["response"] = (
            "Hello. I can help with order updates, returns, shipping questions, product searches, and general retail support. "
            "What would you like to do today?"
        )
        return state

    if intent == "return_request":
        faqs = search_faqs(query, limit=2, categories=["returns", "shipping"])
        policy_text = _format_faqs(faqs) if faqs else _grounding_context(query)
        llm_response = _answer_with_llm(query, policy_text, history)
        if llm_response:
            state["response"] = llm_response
            return state
        if policy_text:
            state["response"] = (
                "I can help with that. "
                f"Here is the current policy guidance: {policy_text} "
                "If you share your order number, I can help you check eligibility next."
            )
        else:
            state["response"] = (
                "I can help with a return. Share the order number and the item name, and I will guide you through the next step."
            )
        return state

    if intent == "shipping_question":
        faqs = search_faqs(query, limit=2, categories=["shipping"])
        context = _format_faqs(faqs) if faqs else _grounding_context(query)
        llm_response = _answer_with_llm(query, context, history)
        if llm_response:
            state["response"] = llm_response
        elif faqs:
            state["response"] = faqs[0].answer
        else:
            state["response"] = "Shipping times depend on the option chosen at checkout. Ask about standard or express shipping and I will narrow it down."
        return state

    if intent == "catalog_browse":
        products = list_products(limit=10)
        if not products:
            state["response"] = "There are no products loaded yet. Run the demo seed command to populate the catalog."
            return state

        context = _format_products(products)
        llm_response = _answer_with_llm(query, context, history)
        if llm_response:
            state["response"] = llm_response
        else:
            state["response"] = f"Here are the products currently in the demo catalog:\n{context}"
        return state

    if intent == "product_search":
        max_price = state["entities"].get("max_price")
        products = search_products(query, limit=4, max_price=max_price)
        product = Product.objects.filter(name__iexact=product_name).first() if product_name else None
        if product:
            state["response"] = (
                f"{product.name} costs ${product.price} and we currently have {product.stock} in stock. "
                f"{product.description}"
            )
            return state

        if products:
            context = _format_products(products)
            llm_response = _answer_with_llm(query, context, history)
            if llm_response:
                state["response"] = llm_response
            else:
                lead = "Here are the closest matches I found"
                if max_price is not None:
                    lead = f"Here are the closest matches I found under ${max_price:.2f}"
                state["response"] = f"{lead}:\n{context}"
        else:
            state["response"] = "I could not find a matching product yet. Try telling me the item type, budget, or a key feature such as waterproof or insulated."
        return state

    if intent == "store_locator":
        state["response"] = (
            "Store lookup is ready for demo use, but no store dataset is loaded yet. "
            "You can extend this by adding store records and routing this intent to a store search node."
        )
        return state

    if intent == "complaint":
        if state["sentiment"] == "high":
            state["response"] = "I understand. I am escalating this to a human agent now and including the conversation context so you do not have to repeat yourself."
        elif state["sentiment"] == "mild":
            state["response"] = (
                "I understand the experience has been frustrating. Tell me what happened and I will try to resolve it before handing you off."
            )
        else:
            state["response"] = (
                "I am here to help. Share the order number or product involved and I will gather the details needed for a quick resolution."
            )
        return state

    context = _grounding_context(query)
    llm_response = _answer_with_llm(query, context, history)
    if llm_response:
        state["response"] = llm_response
    elif context:
        state["response"] = f"Here is the most relevant information I found:\n\n{context}"
    else:
        state["response"] = (
            "I can help with order status, returns, product questions, and general retail support. "
            "Try asking about an order number, a return policy, or a specific product."
        )
    return state


def escalate_to_human(state: AgentState) -> AgentState:
    summary = _history_text(state)
    state["response"] = (
        "I am escalating this to a human agent. "
        f"Conversation summary: {summary}"
    )
    return state


def route_after_intent(state: AgentState) -> str:
    if state["needs_clarification"]:
        return "clarify"
    if state["last_intent"] == "complaint" and state["sentiment"] == "high":
        return "escalate"
    if state["last_intent"] == "order_status":
        return "lookup_order"
    return "generate"


workflow = StateGraph(AgentState)
workflow.add_node("extract_intent", extract_intent)
workflow.add_node("clarify", ask_clarification)
workflow.add_node("lookup_order", lookup_order)
workflow.add_node("generate", generate_response)
workflow.add_node("escalate", escalate_to_human)
workflow.set_entry_point("extract_intent")
workflow.add_conditional_edges(
    "extract_intent",
    route_after_intent,
    {
        "clarify": "clarify",
        "lookup_order": "lookup_order",
        "generate": "generate",
        "escalate": "escalate",
    },
)
workflow.add_edge("clarify", END)
workflow.add_edge("lookup_order", END)
workflow.add_edge("generate", END)
workflow.add_edge("escalate", END)

app = workflow.compile()



