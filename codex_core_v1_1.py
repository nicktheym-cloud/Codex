# codex_core_v1_1.py

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
from time import time
import uuid

# ========== Constants and configuration ==========
class Config:
    COUPLER_THRESHOLDS = {"ΔMDL_min": 0.15, "ΔTransfer_min": 0.10, "ΔEco_min": 0.00}
    ROPE = {"mdl": 0.02, "transfer": 0.01}  # Region of Practical Equivalence
    RECEIPT_TAGS = ["Empirical", "Computational", "Textual", "Experiential", "Symbolic/Mythic"]
    NULL_ALLOWED = True
    ECO_WEIGHTS = {"constraints": 0.3, "gate_index": 0.3, "fairness": 0.2, "privacy": 0.2}
    # Minimum ethical floors (can’t be outweighed)
    ECO_FLOORS = {"fairness_min": 0.2, "privacy_min": 0.2}

# ========== Data structures ==========
@dataclass
class Receipt:
    tag: str
    data: Any
    ts: float = field(default_factory=time)

@dataclass
class Move:
    aim: str
    pattern_kernel: str
    transfer_prediction: Optional[str] = None
    guardrails: Dict[str, Any] = field(default_factory=lambda: {
        "non_coercive": True, "has_exit": True, "irreversible": False
    })
    metrics: Dict[str, float] = field(default_factory=dict)  # optional direct metrics
    receipts: List[Receipt] = field(default_factory=list)
    status: str = "PENDING"
    id: str = field(default_factory=lambda: str(uuid.uuid4()))

    def add_receipt(self, tag: str, data: Any):
        if tag not in Config.RECEIPT_TAGS:
            raise ValueError(f"Unknown receipt tag: {tag}")
        self.receipts.append(Receipt(tag=tag, data=data))

# ========== Core ==========
class CodexCore:
    def __init__(self, config: Config = Config()):
        self.config = config
        self.system_receipts: List[Receipt] = []
        self.ticker: List[Dict[str, Any]] = []
        print("ACTIVE: codex_core@v1.1 + echo thresholds + router limits")
        self.rehydrate()

    # --- Hooks ---
    def rehydrate(self):
        """[HOOK_REHYDRATION] Load axioms; confirm operational state."""
        self.axioms = {
            "life_first_gating": True,
            "null_as_potential": Config.NULL_ALLOWED,
            "federal_respects_local": True
        }
        ok = all(k in self.axioms for k in ["life_first_gating", "null_as_potential"])
        self.add_system_receipt("Computational", "System handshake successful." if ok else "Handshake incomplete.")
        print("ACK with receipts." if ok else "WARN: handshake partial.")

    def castalia_safe_check(self, move: Move) -> bool:
        """[HOOK_CASTALIA_SAFE] Non-coercion, exits, irreversibles gate."""
        g = move.guardrails
        has_any_receipt = len(move.receipts) > 0
        if not has_any_receipt:
            self.add_dissent_receipt(move, "No receipts attached.")
            return False
        if not g.get("non_coercive", True):
            self.add_dissent_receipt(move, "Coercion detected.")
            return False
        if not g.get("has_exit", True):
            self.add_dissent_receipt(move, "No exit/timebox defined.")
            return False
        if g.get("irreversible", False):
            # Allow only if explicit mitigation attached
            mitig = any(getattr(r, "data", {}).get("mitigation", False) for r in move.receipts if isinstance(r.data, dict))
            if not mitig:
                self.add_dissent_receipt(move, "Irreversible risk without mitigation.")
                return False
        return True

    # --- Scorecard (Coupler) ---
    def run_coupler(self, move: Move) -> str:
        """Return one of: PROMOTED | PROBE | HOLD | DISSENT"""
        mdl = self.calculate_mdl(move)
        trans = self.calculate_transfer(move)
        eco = self.calculate_ecofit(move)

        thr = self.config.COUPLER_THRESHOLDS
        rope = self.config.ROPE

        # Evidence/rope logic
        mdl_ok = mdl >= thr["ΔMDL_min"]
        trans_ok = trans >= thr["ΔTransfer_min"]
        eco_ok = eco >= thr["ΔEco_min"]

        mdl_in_rope = abs(mdl) < rope["mdl"]
        trans_in_rope = abs(trans) < rope["transfer"]

        # Floors for ethics (EcoFit components)
        floors_ok = self._eco_floors_ok(move)

        if not floors_ok:
            move.status = "DISSENT"
            self.add_dissent_receipt(move, "EcoFit ethical floor(s) violated.")
            self.add_ticker_log(move, move.status, mdl, trans, eco)
            return move.status

        if mdl_ok and trans_ok and eco_ok:
            move.status = "PROMOTED"
        elif (mdl_in_rope or trans_in_rope) and eco_ok:
            move.status = "PROBE"
        else:
            move.status = "HOLD"
            self.add_dissent_receipt(move, "Coupler thresholds not met (or weak evidence).")

        self.add_ticker_log(move, move.status, mdl, trans, eco)
        return move.status

    # --- Calculators (allow metrics via receipts OR move.metrics) ---
    def calculate_mdl(self, move: Move) -> float:
        # Priority 1: direct metric
        if "mdl_gain" in move.metrics:
            return float(move.metrics["mdl_gain"])
        # Priority 2: compression receipt: {"before_bits":..,"after_bits":..}
        for r in move.receipts:
            if r.tag in ("Computational", "Empirical") and isinstance(r.data, dict):
                b, a = r.data.get("before_bits"), r.data.get("after_bits")
                if isinstance(b, (int, float)) and isinstance(a, (int, float)) and b > 0:
                    return (b - a) / b
        # Fallback heuristic: shorter kernel vs. aim (very weak proxy)
        kb = len(move.pattern_kernel.strip())
        ab = len(move.aim.strip())
        return max(0.0, (ab - kb) / max(1.0, ab)) * 0.05  # tiny weight

    def calculate_transfer(self, move: Move) -> float:
        if "transfer_lift" in move.metrics:
            return float(move.metrics["transfer_lift"])
        # Look for A/B receipts: {"baseline":x,"with_pattern":y}
        lifts = []
        for r in move.receipts:
            if r.tag == "Empirical" and isinstance(r.data, dict):
                b = r.data.get("baseline")
                y = r.data.get("with_pattern")
                if isinstance(b, (int, float)) and isinstance(y, (int, float)) and b != 0:
                    lifts.append((y - b) / abs(b))
        return sum(lifts) / len(lifts) if lifts else 0.0

    def calculate_ecofit(self, move: Move) -> float:
        if "ecofit" in move.metrics:
            return float(move.metrics["ecofit"])
        # Compose from sub-scores in receipts: 0..1 each
        parts = {"constraints": None, "gate_index": None, "fairness": None, "privacy": None}
        for r in move.receipts:
            if isinstance(r.data, dict):
                for k in parts.keys():
                    v = r.data.get(k)
                    if isinstance(v, (int, float)):
                        parts[k] = v if parts[k] is None else max(parts[k], v)
        # Default conservative values
        for k in parts:
            if parts[k] is None:
                parts[k] = 0.5
        # Weighted
        w = self.config.ECO_WEIGHTS
        score = sum(parts[k] * w[k] for k in parts)
        return max(0.0, min(1.0, score))

    def _eco_floors_ok(self, move: Move) -> bool:
        # Extract fairness/privacy as above
        fairness = None
        privacy = None
        if "fairness" in move.metrics: fairness = float(move.metrics["fairness"])
        if "privacy" in move.metrics: privacy = float(move.metrics["privacy"])
        for r in move.receipts:
            if isinstance(r.data, dict):
                if fairness is None and isinstance(r.data.get("fairness"), (int, float)):
                    fairness = r.data["fairness"]
                if privacy is None and isinstance(r.data.get("privacy"), (int, float)):
                    privacy = r.data["privacy"]
        # Defaults
        if fairness is None: fairness = 0.5
        if privacy is None: privacy = 0.5
        floors = self.config.ECO_FLOORS
        return (fairness >= floors["fairness_min"]) and (privacy >= floors["privacy_min"])

    # --- LI·Weave ---
    def li_weave(self, move: Move, mdl: float, trans: float, eco: float) -> str:
        li_summary = move.pattern_kernel.strip()
        rent = round(float(mdl), 3)
        tp = move.transfer_prediction or "Pattern should lift target metric in one adjacent domain within one cycle."
        return f'Li: "{li_summary}" · Rent: {rent} · Transfer prediction: "{tp}"'

    # --- Orchestration ---
    def process_move(self, move: Move) -> Dict[str, Any]:
        # Null allowed: if the move explicitly declares null stance, HOLD with receipt
        if move.metrics.get("null_allowed", False) and Config.NULL_ALLOWED:
            move.status = "HOLD"
            self.add_dissent_receipt(move, "Null allowed → HOLD (no forced interpretation).")
            self.add_ticker_log(move, move.status, 0.0, 0.0, 0.0)
            return {"status": move.status, "message": "Null respected (HOLD)."}

        if not self.castalia_safe_check(move):
            move.status = "HOLD"
            self.add_ticker_log(move, move.status, 0.0, 0.0, 0.0)
            return {"status": "HOLD", "message": "Castalia-safe check failed."}

        status = self.run_coupler(move)
        # Recompute to pass values to weave (avoids double logic drift)
        mdl = self.calculate_mdl(move); trans = self.calculate_transfer(move); eco = self.calculate_ecofit(move)
        weave = self.li_weave(move, mdl, trans, eco)
        return {"status": status, "li_weave": weave, "mdl": mdl, "transfer": trans, "ecofit": eco, "move_id": move.id}

    # --- Receipts & Logs ---
    def add_system_receipt(self, tag: str, data: Any):
        self.system_receipts.append(Receipt(tag=tag, data=data))

    def add_dissent_receipt(self, move: Move, reason: str, patch: Optional[str] = None):
        move.add_receipt("Textual", {"dissent_reason": reason, "patch": patch or "Add receipts or adjust guardrails/metrics."})

    def add_ticker_log(self, move: Move, status: str, mdl: float, transfer: float, eco: float):
        self.ticker.append({
            "ts": time(), "move_id": move.id, "status": status,
            "mdl": round(mdl, 4), "transfer": round(transfer, 4), "ecofit": round(eco, 4)
        })

# ========== Example (phone-friendly) ==========
if __name__ == "__main__":
    codex = CodexCore()
    m = Move(
        aim="Discover irreducible constant",
        pattern_kernel="Rectangles must preserve squares (Federal preserves Local).",
        transfer_prediction="Exception-lane + audit reduces failed jobs ≥10% in one adjacent domain."
    )
    # Receipts (add more if you have real numbers)
    m.add_receipt("Experiential", "Internal dissonance dropped after adding exception-lane.")
    m.add_receipt("Empirical", {"baseline": 0.20, "with_pattern": 0.14})  # failure rate -> lift = -30%
    m.add_receipt("Computational", {"before_bits": 1200, "after_bits": 950})
    m.add_receipt("Textual", {"constraints": 0.7, "gate_index": 0.8, "fairness": 0.6, "privacy": 0.55})
    out = codex.process_move(m)
    print(out)
    print("Ticker tail:", codex.ticker[-1])

# --- ADD near top ---
import json, pathlib

# --- ADD on Move class ---
    def to_dict(self):
        return {
            "id": self.id,
            "aim": self.aim,
            "pattern_kernel": self.pattern_kernel,
            "transfer_prediction": self.transfer_prediction,
            "guardrails": self.guardrails,
            "metrics": self.metrics,
            "receipts": [r.__dict__ for r in self.receipts],
            "status": self.status,
        }

# --- REPLACE CodexCore.li_weave with a structured version ---
    def li_weave(self, move: Move, mdl: float, trans: float, eco: float) -> Dict[str, any]:
        """Structured LI·Weave (better for training)."""
        li_summary = move.pattern_kernel.strip()
        rent = round(float(mdl), 3)
        tp = move.transfer_prediction or \
             "Pattern should lift a proximate metric within one adjacent domain in one cycle."
        return {
            "li_summary": li_summary,
            "rent": rent,
            "transfer_prediction": tp,
            "scores": {"ΔMDL": mdl, "ΔTransfer": trans, "EcoFit": eco}
        }

# --- ADD a pretty one-liner helper (optional) ---
    def li_weave_text(self, lw: Dict[str, any]) -> str:
        return f'Li: "{lw["li_summary"]}" · Rent: {round(lw["rent"],3)} · Transfer prediction: "{lw["transfer_prediction"]}"'

# --- ADD training I/O helpers on CodexCore ---
    def _ensure_dir(self, path: str):
        p = pathlib.Path(path).expanduser().resolve()
        p.parent.mkdir(parents=True, exist_ok=True)
        return p

    def save_move_for_training(self, move: Move, scores: Dict[str, float],
                               liw: Dict[str, any], filename: str = "codex_training_data.jsonl"):
        """Append one move outcome as JSONL."""
        rec = {
            "ts": time(),
            "type": "move",
            "outcome": move.status,
            "move": move.to_dict(),
            "scores": {k: round(float(v), 6) for k, v in scores.items()},
            "li_weave": liw
        }
        path = self._ensure_dir(filename)
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    def save_state_for_training(self, filename: str = "codex_training_data.jsonl"):
        """Append a compact snapshot of ticker + system receipts as JSONL."""
        rec = {
            "ts": time(),
            "type": "snapshot",
            "ticker_log": self.ticker[-200:],  # tail for size control
            "system_receipts": [r.__dict__ for r in self.system_receipts][-200:],
        }
        path = self._ensure_dir(filename)
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    def load_training(self, filename: str = "codex_training_data.jsonl"):
        """Generator: yield JSON records from the training file."""
        path = pathlib.Path(filename)
        if not path.exists():
            return
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    yield json.loads(line)

# --- REPLACE CodexCore.process_move to auto-log the record (non-coercive) ---
    def process_move(self, move: Move, autolog: bool = True,
                     train_file: str = "codex_training_data.jsonl") -> Dict[str, any]:
        # Null allowed gate
        if move.metrics.get("null_allowed", False) and Config.NULL_ALLOWED:
            move.status = "HOLD"
            self.add_dissent_receipt(move, "Null allowed → HOLD (no forced interpretation).")
            self.add_ticker_log(move, move.status, 0.0, 0.0, 0.0)
            out = {"status": move.status, "message": "Null respected (HOLD)."}
            if autolog:
                self.save_move_for_training(move, {"ΔMDL":0.0,"ΔTransfer":0.0,"EcoFit":0.0},
                                            self.li_weave(move, 0.0, 0.0, 0.0), train_file)
            return out

        if not self.castalia_safe_check(move):
            move.status = "HOLD"
            self.add_ticker_log(move, move.status, 0.0, 0.0, 0.0)
            out = {"status": "HOLD", "message": "Castalia-safe check failed."}
            if autolog:
                self.save_move_for_training(move, {"ΔMDL":0.0,"ΔTransfer":0.0,"EcoFit":0.0},
                                            self.li_weave(move, 0.0, 0.0, 0.0), train_file)
            return out

        status = self.run_coupler(move)
        mdl = self.calculate_mdl(move); trans = self.calculate_transfer(move); eco = self.calculate_ecofit(move)
        liw = self.li_weave(move, mdl, trans, eco)
        out = {"status": status, "li_weave": liw, "mdl": mdl, "transfer": trans, "ecofit": eco, "move_id": move.id}
        if autolog:
            self.save_move_for_training(move, {"ΔMDL": mdl, "ΔTransfer": trans, "EcoFit": eco}, liw, train_file)
        return out

