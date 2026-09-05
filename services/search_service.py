from openai import OpenAI
import os

class SearchService:
    def __init__(self):
        self.client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

    def search_meetings(self, question: str, meetings_data: list) -> str:
        """
        Takes a list of past meetings (summaries, decisions, action items) 
        and uses OpenAI to answer a specific question across all of them.
        """
        if not meetings_data:
            return "No past meetings available to search."

        # Build context from meetings
        context = "Here is the data from our previous meetings:\n\n"
        for meeting in meetings_data:
            context += f"--- Meeting: {meeting['filename']} (Date: {meeting['created_at']}) ---\n"
            context += f"Summary: {meeting['summary']}\n"
            
            # include decisions and actions if available
            raw = meeting.get("raw_analysis", {})
            decisions = [d.get("decision", "") for d in raw.get("decisions", [])]
            actions = [f"{a.get('task', '')} ({a.get('owner', '')})" for a in raw.get("action_items", [])]
            
            if decisions:
                context += f"Decisions: {', '.join(decisions)}\n"
            if actions:
                context += f"Action Items: {', '.join(actions)}\n"
            context += "\n"

        prompt = f"""
You are an AI assistant for a team. You have access to the summaries, decisions, and action items of past meetings.
Answer the user's question based ONLY on the provided meeting context.
If the answer is not in the context, say "I cannot find the answer in the past meeting logs."

Context:
{context}

Question: {question}
"""

        try:
            response = self.client.chat.completions.create(
                model="gpt-4o",
                messages=[
                    {"role": "system", "content": "You are a helpful AI assistant that searches meeting histories."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3
            )
            return response.choices[0].message.content
        except Exception as e:
            return f"Error during search: {str(e)}"
