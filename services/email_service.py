from openai import OpenAI
import os
from dotenv import load_dotenv

load_dotenv()

class EmailService:
    def __init__(self, default_model: str = "gpt-4o-mini"):
        self.api_key = os.getenv("OPENAI_API_KEY")
        self.default_model = default_model
        if not self.api_key:
            raise ValueError("OPENAI_API_KEY is not set in .env")
        self.client = OpenAI(api_key=self.api_key)

    def generate_followup_email(self, analysis_results: dict, model_name: str = None) -> str:
        """
        Generates a professional follow-up email draft based on the meeting's analysis.
        """
        use_model = model_name or self.default_model
        prompt = f"""
You are a professional assistant tasked with writing a post-meeting follow-up email.
Use the structured data below to generate the email.

Structured Data:
Summary: {analysis_results.get('summary', '')}
Decisions: {analysis_results.get('decisions', [])}
Action Items: {analysis_results.get('action_items', [])}

Format the email nicely with:
- A clear Subject line
- A brief greeting
- The meeting summary
- Bullet points for decisions
- A clear table or list for action items (with owners and deadlines)
- A professional sign-off

Keep it concise and professional.
"""

        try:
            response = self.client.chat.completions.create(
                model=use_model,
                messages=[
                    {"role": "system", "content": "You are an executive assistant."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.5
            )
            return response.choices[0].message.content
        except Exception as e:
            # Graceful fallback draft if API fails or quota exceeded
            dec_text = "\n".join([f"- {d.get('decision', '')}" for d in analysis_results.get('decisions', [])]) or "- None"
            act_text = "\n".join([f"- {a.get('task', '')} (Owner: {a.get('owner', 'Unassigned')}, Due: {a.get('deadline', 'N/A')})" for a in analysis_results.get('action_items', [])]) or "- None"
            return f"""Subject: Meeting Follow-up & Action Items

Hi Team,

Here is a summary of our recent meeting:

Summary:
{analysis_results.get('summary', 'Meeting completed.')}

Decisions Made:
{dec_text}

Action Items:
{act_text}

Best regards,
MeetingIQ Assistant
(Note: AI draft generated via local template: {e})"""

if __name__ == "__main__":
    svc = EmailService()
    test_data = {
        "summary": "Discussed mobile application launch target and design completion dates.",
        "decisions": [{"decision": "Target product launch for October"}],
        "action_items": [{"task": "Prepare marketing requirements", "owner": "Sarah", "deadline": "Sept 15"}]
    }
    print(svc.generate_followup_email(test_data))

