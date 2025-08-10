# ca_shadow_replayer.py
# Corporate Actions Shadow Replayer — Simulated data + local Llama explanations
# Run:  python ca_shadow_replayer.py

from __future__ import annotations
from typing import Dict, List, Literal, Optional, Tuple
from dataclasses import dataclass
from pydantic import BaseModel, Field
import math
import json
import datetime as dt

# ---------- Domain Models ----------

class Position(BaseModel):
    symbol: str
    shares: float
    total_cost_basis: float  # total dollars (not per-share) for robust CA handling

    def clone(self) -> "Position":
        return Position(symbol=self.symbol, shares=self.shares, total_cost_basis=self.total_cost_basis)

class Portfolio(BaseModel):
    positions: Dict[str, Position] = Field(default_factory=dict)
    cash: float = 0.0

    def clone(self) -> "Portfolio":
        return Portfolio(
            positions={k: v.clone() for k, v in self.positions.items()},
            cash=self.cash
        )

    def ensure_position(self, symbol: str) -> Position:
        if symbol not in self.positions:
            self.positions[symbol] = Position(symbol=symbol, shares=0.0, total_cost_basis=0.0)
        return self.positions[symbol]

    def remove_position_if_zero(self, symbol: str):
        p = self.positions.get(symbol)
        if p and abs(p.shares) < 1e-9:
            # keep total_cost_basis for audit? in trading you'd realize gain/loss at sale/merger.
            # Here we drop the position record when shares go to zero.
            del self.positions[symbol]

# ---- Corporate Actions ----

class CorporateAction(BaseModel):
    id: str
    date: dt.date
    symbol: str
    type: Literal["split", "dividend", "cash_merger", "spinoff"]

class Split(CorporateAction):
    type: Literal["split"] = "split"
    ratio_num: int
    ratio_den: int

class Dividend(CorporateAction):
    type: Literal["dividend"] = "dividend"
    amount_per_share: float  # cash dividend

class CashMerger(CorporateAction):
    type: Literal["cash_merger"] = "cash_merger"
    cash_per_share: float     # e.g., acquired for $42/share

class SpinOff(CorporateAction):
    type: Literal["spinoff"] = "spinoff"
    child_symbol: str
    # how many child shares distributed per 1 parent share (e.g., 0.25 = 1-for-4)
    child_shares_per_parent: float
    # percent of parent's cost basis re-assigned to child (e.g., 0.25 for 25%)
    basis_pct_to_child: float

# ---- Event & Ledger ----

class LedgerEvent(BaseModel):
    action_id: str
    action_type: str
    date: dt.date
    description: str
    before_snapshot: Portfolio
    after_snapshot: Portfolio
    invariants_ok: bool
    invariants_note: str

# ---- Price Book (Simulated) ----

class PriceBook(BaseModel):
    """Very simple simulated price book by (symbol, date)."""
    prices: Dict[str, Dict[str, float]] = Field(default_factory=dict)  # prices[symbol][YYYY-MM-DD] = price

    def set(self, symbol: str, date: dt.date, price: float):
        self.prices.setdefault(symbol, {})[date.isoformat()] = price

    def get(self, symbol: str, date: dt.date) -> Optional[float]:
        return self.prices.get(symbol, {}).get(date.isoformat())

# ---------- Engine ----------

@dataclass
class ReplayConfig:
    max_retries: int = 2  # for flaky LLM, etc.

class ReplayEngine:
    def __init__(self, config: ReplayConfig):
        self.config = config
        self.applied_ids: set[str] = set()
        self.ledger: List[LedgerEvent] = []
        self.pricebook = PriceBook()

    # --- Idempotent apply ---
    def apply(self, portfolio: Portfolio, action: CorporateAction) -> Portfolio:
        if action.id in self.applied_ids:
            # Idempotent: skip if already applied
            return portfolio

        before = portfolio.clone()
        invariants_ok = True
        note = "ok"

        try:
            if action.type == "split":
                portfolio = self._apply_split(portfolio, action)  # type: ignore
                invariants_ok, note = self._check_split_invariant(before, portfolio, action)  # type: ignore

            elif action.type == "dividend":
                portfolio = self._apply_dividend(portfolio, action)  # type: ignore
                invariants_ok, note = self._check_dividend_note(before, portfolio, action)  # type: ignore

            elif action.type == "cash_merger":
                portfolio = self._apply_cash_merger(portfolio, action)  # type: ignore
                # No strict invariant, but we record a note
                invariants_ok, note = True, "position removed; cash credited"

            elif action.type == "spinoff":
                portfolio = self._apply_spinoff(portfolio, action)  # type: ignore
                invariants_ok, note = self._check_spinoff_basis(before, portfolio, action)  # type: ignore

            else:
                raise ValueError(f"Unknown CA type: {action.type}")

            self.applied_ids.add(action.id)
            evt = LedgerEvent(
                action_id=action.id,
                action_type=action.type,
                date=action.date,
                description=self._describe_action(action),
                before_snapshot=before,
                after_snapshot=portfolio.clone(),
                invariants_ok=invariants_ok,
                invariants_note=note
            )
            self.ledger.append(evt)

        except Exception as e:
            # Recovery: don't crash; record failure
            evt = LedgerEvent(
                action_id=action.id,
                action_type=action.type,
                date=action.date,
                description=f"ERROR applying action: {e}",
                before_snapshot=before,
                after_snapshot=portfolio.clone(),
                invariants_ok=False,
                invariants_note=f"exception:{e}"
            )
            self.ledger.append(evt)
            # in a real system you'd re-raise selectively or send to DLQ
        return portfolio

    # --- Actions ---

    def _apply_split(self, portfolio: Portfolio, action: Split) -> Portfolio:
        p = portfolio.positions.get(action.symbol)
        if not p:
            return portfolio  # nothing to do
        ratio = action.ratio_num / action.ratio_den
        p.shares *= ratio
        # Total cost basis unchanged; per-share basis will be implicit
        # Price adjustment is tracked in pricebook for invariant checks
        # Simulate price: after split, price should drop by the ratio
        pre = self.pricebook.get(action.symbol, action.date) or 100.0
        self.pricebook.set(action.symbol, action.date, pre / ratio)
        return portfolio

    def _apply_dividend(self, portfolio: Portfolio, action: Dividend) -> Portfolio:
        p = portfolio.positions.get(action.symbol)
        if not p or p.shares <= 0:
            return portfolio
        cash_delta = p.shares * action.amount_per_share
        portfolio.cash += cash_delta
        # Simulate ex-div price drop
        pre = self.pricebook.get(action.symbol, action.date) or 100.0
        self.pricebook.set(action.symbol, action.date, max(pre - action.amount_per_share, 0.01))
        return portfolio

    def _apply_cash_merger(self, portfolio: Portfolio, action: CashMerger) -> Portfolio:
        p = portfolio.positions.get(action.symbol)
        if not p or p.shares <= 0:
            return portfolio
        cash_delta = p.shares * action.cash_per_share
        portfolio.cash += cash_delta
        # Remove position (shares go to zero)
        p.shares = 0.0
        portfolio.remove_position_if_zero(action.symbol)
        # Simulate price goes to 0 post-close
        self.pricebook.set(action.symbol, action.date, 0.0)
        return portfolio

    def _apply_spinoff(self, portfolio: Portfolio, action: SpinOff) -> Portfolio:
        parent = portfolio.positions.get(action.symbol)
        if not parent or parent.shares <= 0:
            return portfolio

        # Determine child shares
        child_shares = parent.shares * action.child_shares_per_parent
        child = portfolio.ensure_position(action.child_symbol)
        child.shares += child_shares

        # Re-allocate parent's total cost basis
        move = parent.total_cost_basis * action.basis_pct_to_child
        parent.total_cost_basis -= move
        child.total_cost_basis += move

        # Simulate prices: set child price so that value roughly equals moved basis (arbitrary for demo)
        parent_price_pre = self.pricebook.get(action.symbol, action.date) or 100.0
        parent_price_post = parent_price_pre * (1.0 - action.basis_pct_to_child)  # rough split of value
        self.pricebook.set(action.symbol, action.date, max(parent_price_post, 0.01))

        child_price = (move / max(child.shares, 1e-9)) if child.shares > 0 else 10.0
        self.pricebook.set(action.child_symbol, action.date, max(child_price, 0.01))
        return portfolio

    # --- Invariant checks / notes ---

    def _check_split_invariant(self, before: Portfolio, after: Portfolio, action: Split) -> Tuple[bool, str]:
        bpos = before.positions.get(action.symbol)
        apos = after.positions.get(action.symbol)
        if not bpos or not apos:
            return True, "no position to check"
        ratio = action.ratio_num / action.ratio_den
        # Shares multiplied by ratio
        shares_ok = math.isclose(apos.shares, bpos.shares * ratio, rel_tol=1e-9)
        # Price adjusted by inverse ratio (based on pricebook at action date)
        price_post = self.pricebook.get(action.symbol, action.date)
        price_pre = price_post * ratio if price_post else None
        # Market value invariant (approx): shares*price stays similar
        if price_post and price_pre:
            mv_before = bpos.shares * price_pre
            mv_after = apos.shares * price_post
            mv_ok = abs(mv_after - mv_before) / max(mv_before, 1e-6) < 0.02  # within 2%
        else:
            mv_ok = True
        ok = shares_ok and mv_ok
        note = f"shares_ok={shares_ok}, mv_ok={mv_ok}"
        return ok, note

    def _check_dividend_note(self, before: Portfolio, after: Portfolio, action: Dividend) -> Tuple[bool, str]:
        # Cash increased by shares * amount
        bpos = before.positions.get(action.symbol)
        if not bpos:
            return True, "no position to check"
        expected = bpos.shares * action.amount_per_share
        cash_inc = after.cash - before.cash
        ok = abs(cash_inc - expected) < 1e-6
        note = f"cash_delta={cash_inc:.2f}, expected={expected:.2f}"
        return ok, note

    def _check_spinoff_basis(self, before: Portfolio, after: Portfolio, action: SpinOff) -> Tuple[bool, str]:
        # Parent + child total basis equals previous parent basis
        b_parent = before.positions.get(action.symbol)
        a_parent = after.positions.get(action.symbol)
        a_child = after.positions.get(action.child_symbol)
        if not b_parent or not a_parent or not a_child:
            return True, "no positions to check"
        ok = math.isclose(b_parent.total_cost_basis, a_parent.total_cost_basis + a_child.total_cost_basis, rel_tol=1e-6)
        note = f"basis_conserved={ok}"
        return ok, note

    def _describe_action(self, action: CorporateAction) -> str:
        if action.type == "split":
            a: Split = action  # type: ignore
            return f"{a.symbol} split {a.ratio_num}:{a.ratio_den}"
        if action.type == "dividend":
            a: Dividend = action  # type: ignore
            return f"{a.symbol} dividend ${a.amount_per_share:.2f}/sh"
        if action.type == "cash_merger":
            a: CashMerger = action  # type: ignore
            return f"{a.symbol} cash merger ${a.cash_per_share:.2f}/sh"
        if action.type == "spinoff":
            a: SpinOff = action  # type: ignore
            return f"{a.symbol} spinoff {a.child_symbol} ({a.child_shares_per_parent:.4f} sh/parent, {a.basis_pct_to_child*100:.1f}% basis)"
        return f"{action.type}"

# ---------- LLM Explainer (Local Llama via Ollama, optional) ----------

def explain_diffs_with_llama(ledger: List[LedgerEvent]) -> str:
    """
    Try to use a local llama model via Ollama to summarize changes.
    Falls back to a rule-based summary if Ollama or the model isn't available.
    """
    try:
        import ollama  # pip install ollama
        # Prepare compact JSON diff for the model
        diffs = []
        for evt in ledger:
            diffs.append({
                "date": evt.date.isoformat(),
                "action": evt.description,
                "invariants_ok": evt.invariants_ok,
                "note": evt.invariants_note,
                "cash_before": round(evt.before_snapshot.cash, 2),
                "cash_after": round(evt.after_snapshot.cash, 2),
                "positions_before": {s: {"sh": round(p.shares, 6), "basis": round(p.total_cost_basis, 2)}
                                    for s, p in evt.before_snapshot.positions.items()},
                "positions_after": {s: {"sh": round(p.shares, 6), "basis": round(p.total_cost_basis, 2)}
                                    for s, p in evt.after_snapshot.positions.items()},
            })
        prompt = (
            "You are a portfolio accounting expert. Summarize the key portfolio effects of the "
            "following corporate-action replays for a non-quant stakeholder. Focus on share counts, "
            "cash movements, and cost-basis conservation. Highlight any invariant issues succinctly.\n\n"
            f"Diffs JSON:\n{json.dumps(diffs, indent=2)}\n\n"
            "Return concise bullet points."
        )
        resp = ollama.chat(model="llama3.2", messages=[{"role": "user", "content": prompt}], options={"num_ctx": 4096})
        return resp.get("message", {}).get("content", "").strip() or "(empty LLM response)"
    except Exception as e:
        # Fallback: rule-based mini summary
        lines = ["(Fallback summary; local Llama unavailable)"]
        for evt in ledger:
            b = evt.before_snapshot
            a = evt.after_snapshot
            cash_delta = a.cash - b.cash
            lines.append(
                f"- {evt.date.isoformat()} {evt.description}: "
                f"cash {('+' if cash_delta>=0 else '')}{cash_delta:.2f}; "
                f"positions {len(b.positions)}→{len(a.positions)}; "
                f"invariants_ok={evt.invariants_ok} ({evt.invariants_note})"
            )
        return "\n".join(lines)

# ---------- Simulation ----------

def load_starting_portfolio() -> Portfolio:
    """
    Load starting portfolio from start_portfolio.json file.
    """
    try:
        with open("start_portfolio.json", "r", encoding="utf-8") as f:
            data = json.load(f)
        
        # Convert JSON data to Portfolio object
        positions = {}
        for symbol, pos_data in data["positions"].items():
            positions[symbol] = Position(
                symbol=pos_data["symbol"],
                shares=pos_data["shares"],
                total_cost_basis=pos_data["total_cost_basis"]
            )
        
        return Portfolio(positions=positions, cash=data["cash"])
    except FileNotFoundError:
        print("Warning: start_portfolio.json not found. Using default portfolio.")
        # Fallback to default portfolio
        return Portfolio(
            positions={
                "ACME": Position(symbol="ACME", shares=120.0, total_cost_basis=120 * 50.0),
                "OGRE": Position(symbol="OGRE", shares=200.0, total_cost_basis=200 * 20.0),
                "CASHM": Position(symbol="CASHM", shares=80.0, total_cost_basis=80 * 35.0),
                "SPIN": Position(symbol="SPIN", shares=160.0, total_cost_basis=160 * 25.0),
            },
            cash=1000.00
        )
    except Exception as e:
        print(f"Error loading start_portfolio.json: {e}. Using default portfolio.")
        # Fallback to default portfolio
        return Portfolio(
            positions={
                "ACME": Position(symbol="ACME", shares=120.0, total_cost_basis=120 * 50.0),
                "OGRE": Position(symbol="OGRE", shares=200.0, total_cost_basis=200 * 20.0),
                "CASHM": Position(symbol="CASHM", shares=80.0, total_cost_basis=80 * 35.0),
                "SPIN": Position(symbol="SPIN", shares=160.0, total_cost_basis=160 * 25.0),
            },
            cash=1000.00
        )

def load_corporate_actions() -> List[CorporateAction]:
    """
    Load corporate actions from corporate_actions.json file.
    """
    try:
        with open("corporate_actions.json", "r", encoding="utf-8") as f:
            actions_data = json.load(f)
        
        actions: List[CorporateAction] = []
        for action_data in actions_data:
            action_type = action_data["type"]
            
            if action_type == "split":
                action = Split(
                    id=action_data["id"],
                    date=dt.date.fromisoformat(action_data["date"]),
                    symbol=action_data["symbol"],
                    ratio_num=action_data["ratio_num"],
                    ratio_den=action_data["ratio_den"]
                )
            elif action_type == "dividend":
                action = Dividend(
                    id=action_data["id"],
                    date=dt.date.fromisoformat(action_data["date"]),
                    symbol=action_data["symbol"],
                    amount_per_share=action_data["amount_per_share"]
                )
            elif action_type == "cash_merger":
                action = CashMerger(
                    id=action_data["id"],
                    date=dt.date.fromisoformat(action_data["date"]),
                    symbol=action_data["symbol"],
                    cash_per_share=action_data["cash_per_share"]
                )
            elif action_type == "spinoff":
                action = SpinOff(
                    id=action_data["id"],
                    date=dt.date.fromisoformat(action_data["date"]),
                    symbol=action_data["symbol"],
                    child_symbol=action_data["child_symbol"],
                    child_shares_per_parent=action_data["child_shares_per_parent"],
                    basis_pct_to_child=action_data["basis_pct_to_child"]
                )
            else:
                print(f"Warning: Unknown action type '{action_type}' in corporate_actions.json")
                continue
            
            actions.append(action)
        
        # Sort by date
        actions.sort(key=lambda a: a.date)
        return actions
        
    except FileNotFoundError:
        print("Warning: corporate_actions.json not found. Using default actions.")
        # Fallback to default actions
        D = lambda s: dt.date.fromisoformat(s)
        actions: List[CorporateAction] = [
            Split(id="A1", date=D("2025-08-15"), symbol="ACME", ratio_num=3, ratio_den=2),
            Dividend(id="A2", date=D("2025-08-20"), symbol="OGRE", amount_per_share=0.50),
            CashMerger(id="A3", date=D("2025-08-25"), symbol="CASHM", cash_per_share=42.00),
            SpinOff(id="A4", date=D("2025-08-30"), symbol="SPIN",
                    child_symbol="NEWCO", child_shares_per_parent=0.25, basis_pct_to_child=0.25),
        ]
        actions.sort(key=lambda a: a.date)
        return actions
    except Exception as e:
        print(f"Error loading corporate_actions.json: {e}. Using default actions.")
        # Fallback to default actions
        D = lambda s: dt.date.fromisoformat(s)
        actions: List[CorporateAction] = [
            Split(id="A1", date=D("2025-08-15"), symbol="ACME", ratio_num=3, ratio_den=2),
            Dividend(id="A2", date=D("2025-08-20"), symbol="OGRE", amount_per_share=0.50),
            CashMerger(id="A3", date=D("2025-08-25"), symbol="CASHM", cash_per_share=42.00),
            SpinOff(id="A4", date=D("2025-08-30"), symbol="SPIN",
                    child_symbol="NEWCO", child_shares_per_parent=0.25, basis_pct_to_child=0.25),
        ]
        actions.sort(key=lambda a: a.date)
        return actions

# ---------- Utilities ----------

def print_portfolio(title: str, p: Portfolio):
    print(f"\n=== {title} ===")
    print(f"Cash: ${p.cash:,.2f}")
    if not p.positions:
        print("(no positions)")
        return
    cols = ["Symbol", "Shares", "TotalBasis", "PerShareBasis"]
    print("{:<8} {:>12} {:>14} {:>16}".format(*cols))
    for sym, pos in sorted(p.positions.items()):
        psb = (pos.total_cost_basis / pos.shares) if pos.shares > 0 else 0.0
        print("{:<8} {:>12.6f} {:>14,.2f} {:>16,.4f}".format(sym, pos.shares, pos.total_cost_basis, psb))

def print_ledger(ledger: List[LedgerEvent]):
    print("\n=== Ledger Events ===")
    for evt in ledger:
        print(f"{evt.date.isoformat()} | {evt.action_type:<11} | {evt.description} | "
              f"invariants_ok={evt.invariants_ok} ({evt.invariants_note})")

# ---------- Main ----------

def main():
    print("Corporate Actions Shadow Replayer (Simulated)")
    engine = ReplayEngine(config=ReplayConfig())

    portfolio = load_starting_portfolio()
    print_portfolio("Starting Portfolio", portfolio)

    actions = load_corporate_actions()
    # Seed some reference prices for invariants (arbitrary)
    for sym in portfolio.positions.keys():
        engine.pricebook.set(sym, dt.date(2025, 8, 1), 100.0)

    # Apply actions in order
    for a in actions:
        portfolio = engine.apply(portfolio, a)

    print_portfolio("Ending Portfolio", portfolio)
    print_ledger(engine.ledger)

    # Ask local Llama (via Ollama) to explain diffs; fallback if not available
    explanation = explain_diffs_with_llama(engine.ledger)
    print("\n=== LLM Diff Summary ===")
    print(explanation)

    # Emit machine-readable artifacts for further testing
    artifacts = {
        "starting": load_starting_portfolio().model_dump(),
        "ending": portfolio.model_dump(),
        "ledger": [json.loads(e.model_dump_json()) for e in engine.ledger],
    }
    with open("replay_artifacts.json", "w", encoding="utf-8") as f:
        json.dump(artifacts, f, indent=2)
    print("\nArtifacts saved to replay_artifacts.json")

if __name__ == "__main__":
    main()
