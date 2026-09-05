class TranscriptMerger:
    @staticmethod
    def get_speaker_for_time(start_time, end_time, diarization_segments):
        """
        Finds the speaker that overlaps the most with the given time range.
        """
        max_overlap = 0
        best_speaker = "Unknown"
        
        for segment in diarization_segments:
            seg_start = segment["start"]
            seg_end = segment["end"]
            
            # Calculate overlap
            overlap_start = max(start_time, seg_start)
            overlap_end = min(end_time, seg_end)
            overlap = overlap_end - overlap_start
            
            if overlap > max_overlap and overlap > 0:
                max_overlap = overlap
                best_speaker = segment["speaker"]
                
        return best_speaker

    def merge(self, whisper_segments, diarization_segments) -> list:
        """
        Combines STT transcription and Pyannote diarization into a single formatted list.
        """
        master_transcript = []
        
        for w_seg in whisper_segments:
            speaker = self.get_speaker_for_time(w_seg["start"], w_seg["end"], diarization_segments)
            
            master_transcript.append({
                "speaker": speaker,
                "start": w_seg["start"],
                "end": w_seg["end"],
                "text": w_seg["text"]
            })
            
        return master_transcript

    def format_for_llm(self, master_transcript: list) -> str:
        """
        Converts the list of objects into a formatted string for the LLM.
        Example: [00:00] Speaker 1: Good morning everyone.
        """
        formatted_text = "MEETING TRANSCRIPT\n\n"
        for item in master_transcript:
            start_min = int(item["start"] // 60)
            start_sec = int(item["start"] % 60)
            timestamp = f"[{start_min:02d}:{start_sec:02d}]"
            
            formatted_text += f"{timestamp} {item['speaker']}:\n{item['text']}\n\n"
            
        return formatted_text.strip()
