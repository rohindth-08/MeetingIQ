import sqlite3
import json
from pathlib import Path
from datetime import datetime

class DatabaseService:
    def __init__(self, db_path="data/database/meetings.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_db()

    def get_connection(self):
        return sqlite3.connect(str(self.db_path))

    def init_db(self):
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            # Meetings table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS meetings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    filename TEXT,
                    created_at TEXT,
                    duration_sec REAL,
                    summary TEXT,
                    raw_analysis TEXT,
                    speaker_stats TEXT,
                    master_transcript TEXT
                )
            ''')
            
            conn.commit()

    def save_meeting(self, filename: str, duration: float, analysis: dict, speaker_stats: dict, master_transcript: list) -> int:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            created_at = datetime.now().isoformat()
            
            cursor.execute('''
                INSERT INTO meetings (filename, created_at, duration_sec, summary, raw_analysis, speaker_stats, master_transcript)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (
                filename,
                created_at,
                duration,
                analysis.get("summary", ""),
                json.dumps(analysis),
                json.dumps(speaker_stats),
                json.dumps(master_transcript)
            ))
            
            conn.commit()
            return cursor.lastrowid

    def get_all_meetings(self) -> list:
        with self.get_connection() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute('SELECT id, filename, created_at, duration_sec, summary FROM meetings ORDER BY created_at DESC')
            return [dict(row) for row in cursor.fetchall()]

    def get_meeting(self, meeting_id: int) -> dict:
        with self.get_connection() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM meetings WHERE id = ?', (meeting_id,))
            row = cursor.fetchone()
            
            if not row:
                return None
                
            data = dict(row)
            data["raw_analysis"] = json.loads(data["raw_analysis"])
            data["speaker_stats"] = json.loads(data["speaker_stats"])
            data["master_transcript"] = json.loads(data["master_transcript"])
            return data

    def get_global_stats(self) -> dict:
        with self.get_connection() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute('SELECT raw_analysis, speaker_stats FROM meetings')
            rows = cursor.fetchall()
            
            total_meetings = len(rows)
            total_actions = 0
            total_decisions = 0
            unique_speakers = set()
            
            for row in rows:
                raw_analysis = json.loads(row['raw_analysis'])
                speaker_stats = json.loads(row['speaker_stats'])
                
                total_actions += len(raw_analysis.get("action_items", []))
                total_decisions += len(raw_analysis.get("decisions", []))
                
                stats_list = speaker_stats.get("speaker_stats", [])
                for stat in stats_list:
                    unique_speakers.add(stat.get("speaker"))
                    
            return {
                "meetings": total_meetings,
                "actions": total_actions,
                "decisions": total_decisions,
                "speakers": len(unique_speakers)
            }

    def update_meeting_analysis(self, meeting_id: int, analysis: dict):
        """Updates the raw_analysis and summary for an existing meeting."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                UPDATE meetings 
                SET raw_analysis = ?, summary = ?
                WHERE id = ?
            ''', (
                json.dumps(analysis),
                analysis.get("summary", ""),
                meeting_id
            ))
            conn.commit()

