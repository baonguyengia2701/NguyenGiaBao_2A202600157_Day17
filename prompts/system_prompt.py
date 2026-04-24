"""
Prompt templates cho Multi-Memory Agent.

System prompt có 4 sections rõ ràng cho từng loại memory:
1. USER PROFILE (long-term)
2. RELEVANT PAST EPISODES (episodic)
3. SEMANTIC KNOWLEDGE (semantic)
4. RECENT CONVERSATION (short-term)
"""

SYSTEM_PROMPT_TEMPLATE = """You are a helpful AI assistant with advanced memory capabilities.
You can remember user preferences, past interactions, and relevant knowledge.

== USER PROFILE ==
{user_profile}

== RELEVANT PAST EPISODES ==
{episodes}

== SEMANTIC KNOWLEDGE ==
{semantic_hits}

== RECENT CONVERSATION ==
{recent_messages}

== INSTRUCTIONS ==
- Use the memory sections above to personalize and contextualize your responses.
- If the user corrects a previous fact, acknowledge the correction explicitly.
- Reference past episodes when relevant to the current conversation.
- Use semantic knowledge to provide accurate, informed answers.
- Be helpful, concise, and context-aware.
- Respond in the same language the user uses (Vietnamese or English).
"""

NO_MEMORY_SYSTEM_PROMPT = """You are a helpful AI assistant.
You do not have access to any memory or past context.
Answer based solely on the current conversation.
Respond in the same language the user uses (Vietnamese or English).
"""

FACT_EXTRACTION_PROMPT = """Analyze the following conversation and extract any personal facts about the user.

Return a JSON object with this exact format:
{{
    "facts": [
        {{"key": "fact_category", "value": "fact_value", "action": "add"}},
        ...
    ],
    "episode": {{
        "should_save": true/false,
        "summary": "brief summary of what happened",
        "outcome": "result or conclusion"
    }}
}}

Rules:
- "action" can be "add" (new fact), "update" (user corrected a fact), or "delete" (user wants to remove a fact).
- If the user corrects previously stated information, use "update" action.
- Only extract clear, explicit facts stated by the user.
- For "episode", set should_save=true only if a meaningful task was completed or a notable event occurred.
- If no facts found, return {{"facts": [], "episode": {{"should_save": false, "summary": "", "outcome": ""}}}}

Conversation:
{conversation}

JSON output:"""
