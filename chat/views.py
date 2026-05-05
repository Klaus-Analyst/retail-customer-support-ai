from rest_framework.views import APIView
from rest_framework.response import Response
from django.shortcuts import render
from django.views.decorators.csrf import ensure_csrf_cookie

from .models import Conversation, Message
from .agent.graph import app

class ChatView(APIView):
    def post(self, request):
        user_input = request.data.get('message')
        conv_id = request.data.get('conversation_id')

        if not user_input:
            return Response({"error": "No message provided"}, status=400)

        # Create or retrieve conversation
        if conv_id:
            conversation = Conversation.objects.filter(id=conv_id).first() or Conversation.objects.create()
        else:
            conversation = Conversation.objects.create()

        # Save user message
        Message.objects.create(conversation=conversation, sender='user', content=user_input)

        # Build state with history
        history = [
            {
                'role': 'assistant' if message.sender == 'bot' else 'user',
                'content': message.content,
            }
            for message in conversation.messages.order_by('timestamp')
        ]
        state_input = {
            "messages": history,
            "last_intent": "",
            "entities": {},
            "sentiment": "",
            "needs_clarification": False,
            "clarification_question": "",
            "response": ""
        }

        result = app.invoke(state_input)

        # Save bot response
        Message.objects.create(
            conversation=conversation,
            sender='bot',
            content=result.get('response') or result.get('clarification_question', ''),
            intent=result.get('last_intent', ''),
            entities=result.get('entities', {}),
            sentiment=result.get('sentiment', '')
        )

        return Response({
            "conversation_id": conversation.id,
            "response": result.get('response') or result.get('clarification_question', ''),
            "intent": result.get('last_intent'),
            "needs_clarification": result.get('needs_clarification'),
        })
    
@ensure_csrf_cookie
def chat_ui(request):
    return render(request, 'chat/chat.html')

