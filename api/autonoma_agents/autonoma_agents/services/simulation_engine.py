from collections import Counter


class SimulationEngine:
    def compute_consensus(self, predictions: list[dict]) -> dict:
        directions = [p["direction"] for p in predictions]
        counts = Counter(directions)
        majority_dir = counts.most_common(1)[0][0]

        aligned = [p for p in predictions if p["direction"] == majority_dir]
        total_conf = sum(p["confidence"] for p in predictions)

        weighted_magnitude = sum(
            p["magnitude"] * p["confidence"] for p in aligned
        ) / sum(p["confidence"] for p in aligned) if aligned else 0.0

        weighted_confidence = sum(
            p["confidence"] for p in aligned
        ) / total_conf if total_conf > 0 else 0.0

        return {
            "direction": majority_dir,
            "magnitude": round(weighted_magnitude, 2),
            "confidence": round(weighted_confidence, 2),
        }

    def detect_disagreement(
        self, predictions: list[dict]
    ) -> tuple[float, str, list[str]]:
        directions = [p["direction"] for p in predictions]
        counts = Counter(directions)
        majority_dir = counts.most_common(1)[0][0]

        minority_count = sum(
            1 for d in directions if d != majority_dir
        )
        disagreement = minority_count / len(directions)

        dissenters = []
        if disagreement > 0.3:
            dissenters = [
                p["agent_name"] for p in predictions
                if p["direction"] != majority_dir
            ]

        return disagreement, majority_dir, dissenters

    def merge_revised_predictions(
        self, original: list[dict], revised: list[dict]
    ) -> list[dict]:
        revised_map = {r["agent_name"]: r for r in revised}
        return [
            revised_map.get(p["agent_name"], p) for p in original
        ]
