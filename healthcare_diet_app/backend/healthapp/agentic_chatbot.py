#!/usr/bin/env python3

import os
import json
import re
from datetime import datetime, timedelta
from dotenv import load_dotenv

load_dotenv()

# ---------------------------------------------------------------------------
# Personal question detection
# ---------------------------------------------------------------------------
_PERSONAL_TRIGGERS = [
    r'\bmy\b', r'\bi\b', r'\bam i\b', r'\bdid i\b', r'\bwhat did i\b',
    r'\bhave i\b', r'\bi ate\b', r'\bi logged\b', r'\bi feel\b',
    r'\byesterday\b', r'\blast week\b', r'\bmy diet\b', r'\bmy food\b',
    r'\bmy symptoms?\b', r'\bmy meal\b', r'\bmy breakfast\b',
    r'\bmy lunch\b', r'\bmy dinner\b', r'\bmy health\b', r'\bmy log\b',
    r'\bmy data\b', r'\bmy history\b', r'\bcausing my\b', r'\bfor me\b',
    r'\bshould i avoid\b', r'\bwhat should i eat\b', r'\bmy intake\b',
    r'\bam i eating\b', r'\bmy calorie\b', r'\bdo i eat\b',
]

_PERSONAL_RE = [re.compile(p, re.IGNORECASE) for p in _PERSONAL_TRIGGERS]


def is_personal_question(question: str) -> bool:
    """Return True if the question is about the user's own health/data."""
    return any(pat.search(question) for pat in _PERSONAL_RE)


# ---------------------------------------------------------------------------
# Tool definitions (passed to Groq)
# ---------------------------------------------------------------------------
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "fetch_user_food_logs",
            "description": (
                "Fetches the user's food log entries from the database. "
                "Returns a list of meals (food item, quantity, meal type, date) "
                "for a given number of past days. Use this when the user asks "
                "about what they ate, their diet, meals, calorie intake, etc."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "days": {
                        "type": "integer",
                        "description": "Number of past days to include (default: 7, max: 30).",
                        "default": 7
                    },
                    "meal": {
                        "type": "string",
                        "description": "Filter by meal type: breakfast, lunch, dinner, snack. Omit for all meals.",
                        "enum": ["breakfast", "lunch", "dinner", "snack"]
                    }
                },
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "fetch_user_symptoms",
            "description": (
                "Fetches the user's logged symptoms from the database. "
                "Returns a list of symptoms (name, severity 1-10, notes, timestamp) "
                "for a given number of past days. Use this when the user asks about "
                "their symptoms, health complaints, how they felt, etc."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "days": {
                        "type": "integer",
                        "description": "Number of past days to include (default: 14, max: 60).",
                        "default": 14
                    },
                    "min_severity": {
                        "type": "integer",
                        "description": "Only return symptoms with severity >= this value (1-10).",
                        "minimum": 1,
                        "maximum": 10
                    }
                },
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "fetch_food_symptom_relations",
            "description": (
                "Fetches correlations between the user's food intake and symptoms. "
                "Returns a list of (food eaten, meal, date, symptoms that followed within 24h). "
                "Use this when the user asks if their food is causing symptoms, "
                "wants to know what to avoid, or asks about food-symptom patterns."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "days": {
                        "type": "integer",
                        "description": "Number of past days to analyze (default: 7, max: 30).",
                        "default": 7
                    }
                },
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "fetch_nutritional_summary",
            "description": (
                "Fetches a summary of the user's nutritional patterns: "
                "meal frequency per type, most common foods, days logged vs. missed. "
                "Use this when the user asks about their overall diet habits, "
                "consistency, meal variety, or general eating patterns."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "days": {
                        "type": "integer",
                        "description": "Number of past days to summarize (default: 7).",
                        "default": 7
                    }
                },
                "required": []
            }
        }
    }
]


# ---------------------------------------------------------------------------
# Tool execution (calls Django ORM directly via imports)
# ---------------------------------------------------------------------------
def _execute_tool(name: str, args: dict) -> str:
    """Execute the named tool with args and return a JSON string result."""
    try:
        # Import here to avoid circular imports when module loads at startup
        import django
        from django.conf import settings
        if not settings.configured:
            os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'healthproject.settings')
            django.setup()

        from healthapp.models import FoodLog, SymptomLog
        from django.utils.timezone import now as tz_now

        today = tz_now().date()

        # ── fetch_user_food_logs ────────────────────────────────────────────
        if name == "fetch_user_food_logs":
            days = min(int(args.get("days", 7)), 30)
            meal = args.get("meal")
            cutoff = today - timedelta(days=days)
            qs = FoodLog.objects.filter(date__gte=cutoff).order_by("-date", "-created_at")
            if meal:
                qs = qs.filter(meal__iexact=meal)
            logs = [
                {"food": fl.food, "quantity": fl.quantity, "meal": fl.meal, "date": str(fl.date)}
                for fl in qs[:50]
            ]
            if not logs:
                return json.dumps({"message": f"No food logs found in the last {days} days.", "logs": []})
            return json.dumps({"logs": logs, "total": len(logs), "days_requested": days})

        # ── fetch_user_symptoms ─────────────────────────────────────────────
        elif name == "fetch_user_symptoms":
            days = min(int(args.get("days", 14)), 60)
            min_sev = args.get("min_severity")
            cutoff = tz_now() - timedelta(days=days)
            qs = SymptomLog.objects.filter(occurred_at__gte=cutoff).order_by("-occurred_at")
            if min_sev:
                qs = qs.filter(severity__gte=int(min_sev))
            syms = [
                {
                    "symptom": s.symptom,
                    "severity": s.severity,
                    "notes": s.notes or "",
                    "occurred_at": s.occurred_at.strftime("%Y-%m-%d %H:%M"),
                    "related_food_log_id": s.food_log_id
                }
                for s in qs[:50]
            ]
            if not syms:
                return json.dumps({"message": f"No symptoms logged in the last {days} days.", "symptoms": []})
            return json.dumps({"symptoms": syms, "total": len(syms), "days_requested": days})

        # ── fetch_food_symptom_relations ────────────────────────────────────
        elif name == "fetch_food_symptom_relations":
            days = min(int(args.get("days", 7)), 30)
            cutoff = today - timedelta(days=days)
            food_logs = FoodLog.objects.filter(date__gte=cutoff).prefetch_related("symptoms").order_by("-date")
            relations = []
            for fl in food_logs[:30]:
                symptoms = list(fl.symptoms.all())
                if symptoms:
                    relations.append({
                        "food": fl.food,
                        "quantity": fl.quantity,
                        "meal": fl.meal,
                        "date": str(fl.date),
                        "symptoms_after": [
                            {"symptom": s.symptom, "severity": s.severity, "occurred_at": s.occurred_at.strftime("%Y-%m-%d %H:%M")}
                            for s in symptoms
                        ]
                    })
            if not relations:
                # Also include unlinked foods to show no correlations
                all_foods = [
                    {"food": fl.food, "meal": fl.meal, "date": str(fl.date), "symptoms_after": []}
                    for fl in food_logs[:10]
                ]
                return json.dumps({
                    "message": "No direct food-symptom correlations found in this period.",
                    "relations": all_foods,
                    "days_requested": days
                })
            return json.dumps({"relations": relations, "total": len(relations), "days_requested": days})

        # ── fetch_nutritional_summary ───────────────────────────────────────
        elif name == "fetch_nutritional_summary":
            days = min(int(args.get("days", 7)), 30)
            cutoff = today - timedelta(days=days)
            food_logs = FoodLog.objects.filter(date__gte=cutoff)
            from django.db.models import Count
            meal_counts = {}
            foods_freq = {}
            days_logged = set()
            for fl in food_logs:
                meal_counts[fl.meal] = meal_counts.get(fl.meal, 0) + 1
                key = fl.food.lower().strip()
                foods_freq[key] = foods_freq.get(key, 0) + 1
                days_logged.add(str(fl.date))
            top_foods = sorted(foods_freq.items(), key=lambda x: -x[1])[:5]
            return json.dumps({
                "total_entries": food_logs.count(),
                "days_with_logs": len(days_logged),
                "days_missing": days - len(days_logged),
                "meal_distribution": meal_counts,
                "top_foods": [{"food": f, "times": t} for f, t in top_foods],
                "period_days": days
            })

        else:
            return json.dumps({"error": f"Unknown tool: {name}"})

    except Exception as e:
        return json.dumps({"error": f"Tool execution error: {str(e)}"})


# ---------------------------------------------------------------------------
# Model fallback helper
# ---------------------------------------------------------------------------
AGENTIC_MODELS = [
    "openai/gpt-oss-120b",
    "qwen/qwen3.8-27b",
    "openai/gpt-oss-20b",
]


def _chat_with_fallback(client, **kwargs):
    """Call Groq chat completions with automatic model fallback on 404/unavailable errors."""
    last_err = None
    for model_name in AGENTIC_MODELS:
        try:
            return client.chat.completions.create(model=model_name, **kwargs)
        except Exception as e:
            last_err = e
            err_str = str(e).lower()
            if "model_not_found" in err_str or "404" in err_str or "does not exist" in err_str or "rate_limit" in err_str or "429" in err_str:
                continue
            raise
    raise last_err


# ---------------------------------------------------------------------------
# Main agentic query function
# ---------------------------------------------------------------------------
def ask_agentic_question(question: str) -> dict:
    """
    Route the question:
    - Personal → Groq native tool calling with real user data
    - General  → existing RAG medical chain
    Returns { answer, tools_used, is_personal, data_summary }
    """
    if not is_personal_question(question):
        # Fall back to RAG for general medical questions
        from healthapp.medical_chatbot_api import ask_medical_question
        answer = ask_medical_question(question)
        return {
            "answer": answer,
            "tools_used": [],
            "is_personal": False,
            "data_summary": None
        }

    # Agentic path
    groq_key = os.environ.get("GROQ_API_KEY") or os.environ.get("GEMINI_API_KEY")
    if not groq_key:
        return {"answer": "API key not configured.", "tools_used": [], "is_personal": True, "data_summary": None}

    try:
        from groq import Groq
        client = Groq(api_key=groq_key)

        SYSTEM = (
            "You are an AI health assistant for the Healthify app. "
            "You have access to tools that can read the user's real food logs and symptoms. "
            "When answering personal health questions, ALWAYS call the appropriate tool(s) first "
            "to retrieve actual data, then give a specific, data-driven answer. "
            "Be direct, compassionate, and actionable. "
            "Format your response clearly with sections when relevant. "
            "Never fabricate data — only use what the tools return. "
            "If a tool returns empty data, say so and give general guidance."
        )

        messages = [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": question}
        ]

        tools_used = []
        data_summary = {}

        # Agentic loop — keep executing tools until model gives a final answer
        MAX_ITERATIONS = 5
        for _ in range(MAX_ITERATIONS):
            response = _chat_with_fallback(
                client,
                messages=messages,
                tools=TOOLS,
                tool_choice="auto",
                temperature=0.4,
                max_tokens=800,
            )

            msg = response.choices[0].message

            # If the model wants to call tools
            if msg.tool_calls:
                # Append assistant message with tool calls
                messages.append({
                    "role": "assistant",
                    "content": msg.content or "",
                    "tool_calls": [
                        {
                            "id": tc.id,
                            "type": "function",
                            "function": {"name": tc.function.name, "arguments": tc.function.arguments}
                        }
                        for tc in msg.tool_calls
                    ]
                })

                # Execute each tool call
                for tc in msg.tool_calls:
                    fn_name = tc.function.name
                    fn_args = json.loads(tc.function.arguments) if tc.function.arguments else {}
                    result = _execute_tool(fn_name, fn_args)
                    tools_used.append(fn_name)
                    data_summary[fn_name] = json.loads(result)

                    # Append tool result
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": result
                    })

            else:
                # Final answer — model stopped calling tools
                answer = (msg.content or "").strip()
                return {
                    "answer": answer,
                    "tools_used": list(set(tools_used)),
                    "is_personal": True,
                    "data_summary": data_summary
                }

        # Fallback if loop exhausted
        return {
            "answer": "I gathered your data but couldn't formulate a complete response. Please try rephrasing.",
            "tools_used": list(set(tools_used)),
            "is_personal": True,
            "data_summary": data_summary
        }

    except Exception as e:
        return {
            "answer": f"I'm sorry, I encountered an error while accessing your data: {str(e)}",
            "tools_used": [],
            "is_personal": True,
            "data_summary": None
        }


# ---------------------------------------------------------------------------
# AI-powered Recommendations generator (for Recommendations tab)
# ---------------------------------------------------------------------------
def generate_ai_recommendations(food_logs: list, symptoms: list, relations: list) -> dict:
    """
    Given structured user data, ask Groq to produce specific health recommendations.
    Returns a dict with insights, foods_to_avoid, foods_to_eat_more, next_steps.
    """
    groq_key = os.environ.get("GROQ_API_KEY") or os.environ.get("GEMINI_API_KEY")
    if not groq_key:
        return _fallback_recommendations(food_logs, symptoms)

    try:
        from groq import Groq
        client = Groq(api_key=groq_key)

        # Build a compact data summary to send
        data_text = []

        if food_logs:
            data_text.append("== RECENT FOOD LOGS (last 7 days) ==")
            for fl in food_logs[-30:]:  # cap at 30
                data_text.append(f"- {fl.get('date', '')}: {fl.get('meal', '').title()} — {fl.get('food', '')} ({fl.get('quantity', '')})")
        else:
            data_text.append("== FOOD LOGS: None logged in the last 7 days ==")

        if symptoms:
            data_text.append("\n== RECENT SYMPTOMS ==")
            for s in symptoms[-20:]:  # cap at 20
                related_food = s.get("related_food", "")
                linked = f" [after eating: {related_food}]" if related_food else ""
                data_text.append(f"- {s.get('occurred_at', '')}: {s.get('symptom', '')} (severity {s.get('severity', '?')}/10){linked}")
        else:
            data_text.append("\n== SYMPTOMS: No symptoms logged ==")

        if relations:
            data_text.append("\n== FOOD-SYMPTOM CORRELATIONS ==")
            for r in relations[:10]:
                syms = ", ".join([x["symptom"] for x in r.get("symptoms_after", [])])
                if syms:
                    data_text.append(f"- {r['food']} ({r['meal']}) on {r['date']} → symptoms: {syms}")

        data_str = "\n".join(data_text)

        prompt = f"""You are a clinical dietitian AI analyzing a patient's food and symptom diary.

{data_str}

Based ONLY on this real data, generate a structured health analysis. 
Return ONLY valid JSON in exactly this format (no markdown, no extra text):

{{
  "insights": [
    {{"type": "food-symptom-link", "severity": "warning", "title": "...", "detail": "..."}},
    {{"type": "nutrition", "severity": "info", "title": "...", "detail": "..."}},
    {{"type": "pattern", "severity": "success", "title": "...", "detail": "..."}}
  ],
  "foods_to_avoid": ["food1", "food2"],
  "foods_to_eat_more": ["food1", "food2"],
  "next_steps": ["action1", "action2", "action3"],
  "summary": "One-sentence overall assessment."
}}

Rules:
- "severity" must be one of: "warning", "info", "success", "critical"
- "type" must be one of: "food-symptom-link", "nutrition", "pattern", "hydration", "lifestyle"
- Include 2-5 insights, 2-4 foods_to_avoid, 2-4 foods_to_eat_more, 3-5 next_steps
- If no food was logged, say so and give general startup guidance
- If no symptoms, focus on nutritional patterns and consistency
- Be specific — name actual foods from their log, not generic advice
- Never make up data not present in the logs
"""

        response = _chat_with_fallback(
            client,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
            max_tokens=1000,
        )

        raw = response.choices[0].message.content.strip()

        # Try to extract JSON from response (sometimes model wraps in ```json)
        json_match = re.search(r'\{.*\}', raw, re.DOTALL)
        if json_match:
            result = json.loads(json_match.group())
            result["generated_by"] = "ai"
            return result

        return _fallback_recommendations(food_logs, symptoms)

    except Exception as e:
        return _fallback_recommendations(food_logs, symptoms)


def _fallback_recommendations(food_logs: list, symptoms: list) -> dict:
    """Fallback rule-based recommendations if AI is unavailable."""
    insights = []

    if not food_logs:
        insights.append({
            "type": "nutrition",
            "severity": "info",
            "title": "Start Logging Your Meals",
            "detail": "No food logs found recently. Start logging to unlock personalized AI-powered recommendations."
        })
    else:
        meal_types = [fl.get("meal", "").lower() for fl in food_logs]
        if meal_types.count("breakfast") < 3:
            insights.append({
                "type": "pattern",
                "severity": "info",
                "title": "Breakfast Consistency",
                "detail": "You're skipping breakfast on some days. A nutritious breakfast boosts metabolism and cognitive function."
            })
        insights.append({
            "type": "nutrition",
            "severity": "success",
            "title": f"Active Logging Streak",
            "detail": f"You've logged {len(food_logs)} meals recently. Keep up the consistency!"
        })

    if symptoms:
        severe = [s for s in symptoms if s.get("severity", 0) >= 7]
        if severe:
            insights.append({
                "type": "food-symptom-link",
                "severity": "warning",
                "title": "Severe Symptoms Detected",
                "detail": f"You've logged {len(severe)} severe symptom(s) recently including: {severe[0].get('symptom', '')}. Consider speaking with a healthcare provider."
            })

    return {
        "insights": insights or [{"type": "nutrition", "severity": "info", "title": "Keep Tracking", "detail": "Log more meals and symptoms to get AI-driven personalized recommendations."}],
        "foods_to_avoid": [],
        "foods_to_eat_more": ["Leafy greens", "Whole grains", "Legumes", "Water-rich foods"],
        "next_steps": [
            "Log at least 3 meals per day for 7 days",
            "Track symptoms whenever you feel unwell",
            "Drink 8 glasses of water daily",
            "Return for updated AI recommendations"
        ],
        "summary": "Start logging meals and symptoms consistently for personalized AI recommendations.",
        "generated_by": "fallback"
    }
