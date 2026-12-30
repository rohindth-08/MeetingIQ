class AnalyticsService:
    @staticmethod
    def _union_duration(intervals: list[tuple[float, float]]) -> float:
        """Measure interval union so overlapping segments are not double-counted."""
        valid = sorted((start, end) for start, end in intervals if end > start)
        if not valid:
            return 0.0

        total = 0.0
        current_start, current_end = valid[0]
        for start, end in valid[1:]:
            if start <= current_end:
                current_end = max(current_end, end)
            else:
                total += current_end - current_start
                current_start, current_end = start, end
        return total + current_end - current_start

    @classmethod
    def calculate_speaker_stats(cls, master_transcript: list) -> dict:
        """Calculate per-speaker union talk time and total recording coverage."""
        intervals_by_speaker: dict[str, list[tuple[float, float]]] = {}
        all_intervals: list[tuple[float, float]] = []
        turns_by_speaker: dict[str, int] = {}

        for segment in master_transcript:
            try:
                start = float(segment["start"])
                end = float(segment["end"])
                speaker = str(segment.get("speaker") or "Unknown")
            except (KeyError, TypeError, ValueError):
                continue
            if end <= start:
                continue

            intervals_by_speaker.setdefault(speaker, []).append((start, end))
            turns_by_speaker[speaker] = turns_by_speaker.get(speaker, 0) + 1
            all_intervals.append((start, end))

        total_duration = cls._union_duration(all_intervals)
        formatted_stats = []
        for speaker, intervals in intervals_by_speaker.items():
            talk_time = cls._union_duration(intervals)
            percentage = round(talk_time / total_duration * 100, 1) if total_duration else 0.0
            formatted_stats.append({
                "speaker": speaker,
                "talk_time_sec": talk_time,
                "percentage": percentage,
                "turns": turns_by_speaker[speaker],
            })

        formatted_stats.sort(key=lambda item: item["talk_time_sec"], reverse=True)
        return {"total_duration_sec": total_duration, "speaker_stats": formatted_stats}
