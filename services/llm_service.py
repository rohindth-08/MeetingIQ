import os
import json
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

class LLMService:
    def __init__(self, default_model: str = "gpt-4o-mini"):
        self.api_key = os.getenv("OPENAI_API_KEY")
        self.default_model = default_model
        if not self.api_key:
            raise ValueError("OPENAI_API_KEY is not set in .env")
            
        self.client = OpenAI(api_key=self.api_key)
        
    def analyze_meeting(self, formatted_transcript: str, model_name: str = None) -> dict:
        """
        Passes the formatted transcript to OpenAI and expects a structured JSON response
        containing summary, key_notes, decisions, action_items, open_questions, and speaker_sentiment.
        """
        use_model = model_name or self.default_model

        system_prompt = """You are an AI meeting assistant. Analyze the provided meeting transcript.
You must return your analysis strictly as a JSON object with the following schema:
{
  "summary": "Overall meeting summary",
  "key_notes": [
    {
      "topic": "Concise topic or theme",
      "point": "Short, clear, understandable takeaway (1-2 sentences max)",
      "timestamp": "Time from transcript (e.g. 00:05)"
    }
  ],
  "decisions": [
    {
      "decision": "What was decided",
      "speaker": "Who proposed/confirmed it",
      "timestamp": "Time from transcript",
      "evidence": "Quote or context from transcript"
    }
  ],
  "action_items": [
    {
      "task": "Task description",
      "owner": "Person assigned (or 'Unassigned')",
      "deadline": "Deadline if mentioned (or null)",
      "timestamp": "Time from transcript",
      "priority": "high/medium/low"
    }
  ],
  "open_questions": [
    {
      "question": "Question left unresolved",
      "timestamp": "Time from transcript"
    }
  ],
  "speaker_sentiment": [
    {
      "speaker": "Speaker name",
      "sentiment": "positive/neutral/negative"
    }
  ]
}

CRITICAL RULES:
- For "key_notes", produce 3 to 7 crisp, short, and highly understandable bullet points covering the main topics and takeaways.
- DO NOT invent decisions, deadlines, or task owners.
- If owner is unknown, use "Unassigned".
- If deadline is unknown, use null.
- If there are no decisions, return an empty list [].
- If there are no action items, return an empty list [].
- If sentiment cannot be determined, use "Neutral".
- ONLY output valid JSON.
"""

        print(f"Sending transcript to LLM ({use_model}) for analysis...")
        try:
            response = self.client.chat.completions.create(
                model=use_model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": formatted_transcript}
                ],
                response_format={"type": "json_object"},
                temperature=0.2
            )
            result_content = response.choices[0].message.content
            parsed = json.loads(result_content)
            if "key_notes" not in parsed or not parsed["key_notes"]:
                parsed["key_notes"] = self._generate_extractive_fallback_notes(formatted_transcript)
            return parsed
        except Exception as e:
            print(f"[LLMService] API call with {use_model} failed ({e}). Generating graceful fallback summary and notes...")
            lines = [line for line in formatted_transcript.split("\n") if line.strip() and not line.startswith("MEETING TRANSCRIPT")]
            summary_preview = " ".join(lines[:6]) if lines else "Meeting transcript successfully processed."
            return {
                "summary": f"Meeting Transcript Processed. (Note: OpenAI API Notice: {e})\n\nTranscript Snippet: {summary_preview}",
                "key_notes": self._generate_extractive_fallback_notes(formatted_transcript),
                "decisions": [],
                "action_items": [],
                "open_questions": [],
                "speaker_sentiment": []
            }

    def generate_quick_notes(self, formatted_transcript: str, model_name: str = None) -> list:
        """
        Generates short, concise, and understandable key notes directly from the transcript.
        Used for on-demand notes generation or legacy meetings.
        """
        use_model = model_name or self.default_model
        system_prompt = """You are an AI meeting assistant.
Extract 3 to 7 short, clear, and highly understandable key notes/takeaways from the meeting transcript.
Each note must be concise (1-2 sentences maximum) so any user can quickly grasp what was discussed without reading the full transcript.
Schema:
{
  "key_notes": [
    {
      "topic": "Concise Topic Title",
      "point": "Short, clear takeaway (1-2 sentences)",
      "timestamp": "Time from transcript (e.g. 00:04)"
    }
  ]
}
Return valid JSON only.
"""
        try:
            response = self.client.chat.completions.create(
                model=use_model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": formatted_transcript}
                ],
                response_format={"type": "json_object"},
                temperature=0.2
            )
            data = json.loads(response.choices[0].message.content)
            notes = data.get("key_notes", [])
            if notes:
                return notes
        except Exception as e:
            print(f"[LLMService] generate_quick_notes fallback triggered: {e}")

        return self._generate_extractive_fallback_notes(formatted_transcript)

    def _generate_extractive_fallback_notes(self, formatted_transcript: str) -> list:
        """
        Heuristic / extractive notes generator for offline or fallback mode.
        Converts transcript utterances into concise, readable topic points with timestamps.
        """
        notes = []
        lines = [l.strip() for l in formatted_transcript.split("\n") if l.strip() and not l.startswith("MEETING TRANSCRIPT")]
        
        current_time = "00:00"
        current_speaker = "Team"
        buffer_text = []

        import re
        time_speaker_pattern = re.compile(r"^\[(\d{2}:\d{2})\]\s*([^:]+):?")

        for line in lines:
            m = time_speaker_pattern.match(line)
            if m:
                if buffer_text:
                    full_text = " ".join(buffer_text).strip()
                    if len(full_text) > 15:
                        first_sentence = full_text.split(".")[0].strip()
                        if len(first_sentence) > 120:
                            first_sentence = first_sentence[:117] + "..."
                        topic = f"{current_speaker} discussion"
                        notes.append({
                            "topic": topic,
                            "point": first_sentence if first_sentence.endswith(".") else f"{first_sentence}.",
                            "timestamp": current_time
                        })
                current_time = m.group(1)
                current_speaker = m.group(2).strip()
                buffer_text = []
            else:
                buffer_text.append(line)

        if buffer_text:
            full_text = " ".join(buffer_text).strip()
            if len(full_text) > 15:
                first_sentence = full_text.split(".")[0].strip()
                if len(first_sentence) > 120:
                    first_sentence = first_sentence[:117] + "..."
                notes.append({
                    "topic": f"{current_speaker} update",
                    "point": first_sentence if first_sentence.endswith(".") else f"{first_sentence}.",
                    "timestamp": current_time
                })

        # Cap notes between 3 and 7 items for conciseness
        if len(notes) > 7:
            step = len(notes) // 6 or 1
            curated = [notes[i] for i in range(0, len(notes), step)][:7]
            return curated
        elif not notes:
            return [{
                "topic": "Meeting Overview",
                "point": "Discussion processed. Review the transcript for in-depth details.",
                "timestamp": "00:00"
            }]
        return notes

