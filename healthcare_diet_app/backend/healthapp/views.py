from rest_framework import generics
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status
from .models import FoodLog, SymptomLog
from .serializers import FoodLogSerializer, SymptomLogSerializer
from django.http import JsonResponse
import os
import json
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

from .medical_chatbot_api import ask_medical_question, get_chatbot_status
from .agentic_chatbot import ask_agentic_question, generate_ai_recommendations

class FoodLogListCreateView(generics.ListCreateAPIView):
    queryset = FoodLog.objects.all().order_by('-date', '-created_at')
    serializer_class = FoodLogSerializer
    
    def get_queryset(self):
        queryset = FoodLog.objects.all().order_by('-date', '-created_at')
        date_filter = self.request.query_params.get('date', None)
        if date_filter:
            queryset = queryset.filter(date=date_filter)
        return queryset

class FoodLogRetrieveUpdateDestroyView(generics.RetrieveUpdateDestroyAPIView):
    queryset = FoodLog.objects.all()
    serializer_class = FoodLogSerializer

class SymptomLogListCreateView(generics.ListCreateAPIView):
    queryset = SymptomLog.objects.all().order_by('-occurred_at', '-id')
    serializer_class = SymptomLogSerializer

class SymptomLogRetrieveUpdateDestroyView(generics.RetrieveUpdateDestroyAPIView):
    queryset = SymptomLog.objects.all()
    serializer_class = SymptomLogSerializer

@api_view(['POST'])
def chatbot_query(request):
    """
    Handle chatbot queries using Gemini API
    """
    try:
        # Get the user's question from the request
        data = request.data
        user_question = data.get('question', '').strip()
        
        if not user_question:
            return Response(
                {'error': 'Question is required'}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Chatbot is pre-warmed on server boot
        
        # Get the answer
        answer = ask_medical_question(user_question)
        
        return Response({
            'answer': answer,
            'question': user_question,
            'status': 'success'
        })
            
    except Exception as e:
        return Response(
            {'error': f'Server error: {str(e)}'}, 
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )

@api_view(['GET'])
def chatbot_status(request):
    """
    Get the status of the chatbot system
    """
    try:
        status = get_chatbot_status()
        return Response(status)
    except Exception as e:
        return Response(
            {'error': f'Error getting status: {str(e)}'}, 
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )

@api_view(['POST'])
def agentic_chatbot_query(request):
    """Agentic chatbot with Groq tool calling for personal questions."""
    try:
        question = request.data.get('question', '').strip()
        if not question:
            return Response({'error': 'Question is required'}, status=status.HTTP_400_BAD_REQUEST)
        result = ask_agentic_question(question)
        return Response({**result, 'status': 'success'})
    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['POST'])
def get_ai_recommendations(request):
    """Generate AI-powered recommendations based on user's food + symptom data."""
    try:
        from datetime import timedelta
        from django.utils.timezone import now as tz_now

        cutoff = tz_now().date() - timedelta(days=7)
        food_logs_qs = FoodLog.objects.filter(date__gte=cutoff).order_by('-date', '-created_at')
        symptoms_qs = SymptomLog.objects.filter(
            occurred_at__gte=tz_now() - timedelta(days=14)
        ).order_by('-occurred_at')

        food_logs = [
            {'food': fl.food, 'quantity': fl.quantity, 'meal': fl.meal, 'date': str(fl.date)}
            for fl in food_logs_qs
        ]

        symptoms = []
        for s in symptoms_qs:
            try:
                related_food = s.food_log.food if s.food_log else ''
            except Exception:
                related_food = ''
            symptoms.append({
                'symptom': s.symptom,
                'severity': s.severity,
                'notes': s.notes or '',
                'occurred_at': s.occurred_at.strftime('%Y-%m-%d %H:%M'),
                'related_food': related_food
            })

        food_logs_with_symptoms = FoodLog.objects.filter(date__gte=cutoff).prefetch_related('symptoms')
        relations = []
        for fl in food_logs_with_symptoms:
            fl_syms = list(fl.symptoms.all())
            if fl_syms:
                relations.append({
                    'food': fl.food,
                    'meal': fl.meal,
                    'date': str(fl.date),
                    'symptoms_after': [{'symptom': s.symptom, 'severity': s.severity} for s in fl_syms]
                })

        result = generate_ai_recommendations(food_logs, symptoms, relations)
        return Response({**result, 'status': 'success'})
    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


def api_root(request):
    return JsonResponse({"message": "Welcome to the API root!"})
