class AnalyticsService:
    @staticmethod
    def calculate_speaker_stats(master_transcript: list) -> dict:
        """
        Calculates speaker talk time and speaking turns from the master transcript.
        """
        stats = {}
        total_duration = 0.0
        
        for segment in master_transcript:
            speaker = segment["speaker"]
            duration = segment["end"] - segment["start"]
            
            if speaker not in stats:
                stats[speaker] = {
                    "talk_time_sec": 0.0,
                    "turns": 0
                }
                
            stats[speaker]["talk_time_sec"] += duration
            stats[speaker]["turns"] += 1
            total_duration += duration
            
        # Calculate percentages
        if total_duration > 0:
            for speaker, data in stats.items():
                data["percentage"] = round((data["talk_time_sec"] / total_duration) * 100, 1)
        else:
            for speaker, data in stats.items():
                data["percentage"] = 0.0
                
        # Format for output
        formatted_stats = []
        for speaker, data in stats.items():
            formatted_stats.append({
                "speaker": speaker,
                "talk_time_sec": data["talk_time_sec"],
                "percentage": data["percentage"],
                "turns": data["turns"]
            })
            
        # Sort by talk time descending
        formatted_stats.sort(key=lambda x: x["talk_time_sec"], reverse=True)
        
        return {
            "total_duration_sec": total_duration,
            "speaker_stats": formatted_stats
        }
