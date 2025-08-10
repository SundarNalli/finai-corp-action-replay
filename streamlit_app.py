import streamlit as st
import json
import datetime as dt
from typing import Dict, List, Optional
import pandas as pd
from corp_act_replay import (
    Portfolio, Position, CorporateAction, Split, Dividend, CashMerger, SpinOff,
    ReplayEngine, ReplayConfig, load_starting_portfolio, load_corporate_actions,
    explain_diffs_with_llama
)

# Page configuration
st.set_page_config(
    page_title="A tool to replay corporate actions with AI",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for better styling
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        color: #1f77b4;
        text-align: center;
        margin-bottom: 2rem;
    }
    .portfolio-card {
        background-color: #f8f9fa;
        padding: 1rem;
        border-radius: 0.5rem;
        border-left: 4px solid #1f77b4;
        margin: 1rem 0;
    }
    .action-card {
        background-color: #fff3cd;
        padding: 1rem;
        border-radius: 0.5rem;
        border-left: 4px solid #ffc107;
        margin: 1rem 0;
    }
    .result-card {
        background-color: #d1ecf1;
        padding: 1rem;
        border-radius: 0.5rem;
        border-left: 4px solid #17a2b8;
        margin: 1rem 0;
    }
    .metric-box {
        background-color: white;
        padding: 1rem;
        border-radius: 0.5rem;
        border: 1px solid #dee2e6;
        text-align: center;
        margin: 0.5rem;
    }
</style>
""", unsafe_allow_html=True)

def display_portfolio(portfolio: Portfolio, title: str):
    """Display portfolio information in a formatted way"""
    st.markdown(f"<div class='portfolio-card'><h3>{title}</h3></div>", unsafe_allow_html=True)
    
    # Portfolio summary metrics
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric("Cash", f"${portfolio.cash:,.2f}")
    
    with col2:
        total_positions = len(portfolio.positions)
        st.metric("Positions", total_positions)
    
    with col3:
        total_shares = sum(pos.shares for pos in portfolio.positions.values())
        st.metric("Total Shares", f"{total_shares:,.0f}")
    
    with col4:
        total_basis = sum(pos.total_cost_basis for pos in portfolio.positions.values())
        st.metric("Total Cost Basis", f"${total_basis:,.2f}")
    
    # Positions table
    if portfolio.positions:
        positions_data = []
        for symbol, pos in sorted(portfolio.positions.items()):
            per_share_basis = pos.total_cost_basis / pos.shares if pos.shares > 0 else 0
            positions_data.append({
                "Symbol": symbol,
                "Shares": f"{pos.shares:,.6f}",
                "Total Cost Basis": f"${pos.total_cost_basis:,.2f}",
                "Per-Share Basis": f"${per_share_basis:,.4f}"
            })
        
        df = pd.DataFrame(positions_data)
        st.dataframe(df, use_container_width=True, hide_index=True)
    else:
        st.info("No positions in portfolio")

def display_corporate_actions(actions: List[CorporateAction]):
    """Display corporate actions in a formatted way"""
    st.markdown("<div class='action-card'><h3>📋 Corporate Actions</h3></div>", unsafe_allow_html=True)
    
    if not actions:
        st.info("No corporate actions defined")
        return
    
    # Actions table
    actions_data = []
    for action in actions:
        if isinstance(action, Split):
            description = f"{action.symbol} {action.ratio_num}:{action.ratio_den} Split"
        elif isinstance(action, Dividend):
            description = f"{action.symbol} ${action.amount_per_share:.2f}/share Dividend"
        elif isinstance(action, CashMerger):
            description = f"{action.symbol} ${action.cash_per_share:.2f}/share Cash Merger"
        elif isinstance(action, SpinOff):
            description = f"{action.symbol} → {action.child_symbol} Spinoff ({action.child_shares_per_parent:.4f} shares, {action.basis_pct_to_child*100:.1f}% basis)"
        else:
            description = f"{action.symbol} {action.type}"
        
        actions_data.append({
            "ID": action.id,
            "Date": action.date.strftime("%Y-%m-%d"),
            "Type": action.type.replace("_", " ").title(),
            "Description": description
        })
    
    df = pd.DataFrame(actions_data)
    st.dataframe(df, use_container_width=True, hide_index=True)

def display_ledger_events(ledger: List):
    """Display ledger events from the simulation"""
    st.markdown("<div class='result-card'><h3>📊 Simulation Results</h3></div>", unsafe_allow_html=True)
    
    if not ledger:
        st.info("No ledger events to display")
        return
    
    # Ledger table
    ledger_data = []
    for evt in ledger:
        ledger_data.append({
            "Date": evt.date.strftime("%Y-%m-%d"),
            "Action ID": evt.action_id,
            "Type": evt.action_type.replace("_", " ").title(),
            "Description": evt.description,
            "Invariants OK": "✅" if evt.invariants_ok else "❌",
            "Notes": evt.invariants_note
        })
    
    df = pd.DataFrame(ledger_data)
    st.dataframe(df, use_container_width=True, hide_index=True)

def display_portfolio_comparison(before: Portfolio, after: Portfolio, action_description: str):
    """Display before/after portfolio comparison"""
    st.markdown(f"<h4>🔄 {action_description}</h4>", unsafe_allow_html=True)
    
    col1, col2 = st.columns(2)
    
    with col1:
        display_portfolio(before, "Before")
    
    with col2:
        display_portfolio(after, "After")
    
    # Calculate changes
    st.markdown("**📈 Changes Summary:**")
    
    # Cash change
    cash_change = after.cash - before.cash
    if cash_change != 0:
        st.info(f"Cash: {('+' if cash_change > 0 else '')}${cash_change:,.2f}")
    
    # Position changes
    all_symbols = set(before.positions.keys()) | set(after.positions.keys())
    
    for symbol in sorted(all_symbols):
        before_pos = before.positions.get(symbol)
        after_pos = after.positions.get(symbol)
        
        if before_pos and after_pos:
            # Position exists in both
            shares_change = after_pos.shares - before_pos.shares
            basis_change = after_pos.total_cost_basis - before_pos.total_cost_basis
            
            if shares_change != 0 or basis_change != 0:
                changes = []
                if shares_change != 0:
                    changes.append(f"Shares: {('+' if shares_change > 0 else '')}{shares_change:,.6f}")
                if basis_change != 0:
                    changes.append(f"Basis: {('+' if basis_change > 0 else '')}${basis_change:,.2f}")
                
                if changes:
                    st.write(f"**{symbol}:** {', '.join(changes)}")
        
        elif before_pos and not after_pos:
            # Position removed
            st.write(f"**{symbol}:** Position removed")
        
        elif not before_pos and after_pos:
            # Position added
            st.write(f"**{symbol}:** New position - {after_pos.shares:,.6f} shares, ${after_pos.total_cost_basis:,.2f} basis")

def main():
    st.markdown("<h1 class='main-header'>🏢 Corporate Actions Simulator</h1>", unsafe_allow_html=True)
    
    # Sidebar for controls
    st.sidebar.header("🎛️ Controls")
    
    # Load data
    try:
        portfolio = load_starting_portfolio()
        actions = load_corporate_actions()
        st.sidebar.success("✅ Data loaded successfully")
    except Exception as e:
        st.sidebar.error(f"❌ Error loading data: {e}")
        st.error("Failed to load portfolio or corporate actions data")
        return
    
    # Simulation options
    st.sidebar.subheader("Simulation Options")
    
    # Action selection
    selected_actions = st.sidebar.multiselect(
        "Select actions to apply:",
        options=[(f"{a.id}: {a.symbol} {a.type}", a) for a in actions],
        format_func=lambda x: x[0],
        default=[(f"{a.id}: {a.symbol} {a.type}", a) for a in actions]
    )
    
    # Extract selected actions
    selected_corporate_actions = [action for _, action in selected_actions]
    
    # Run simulation button
    if st.sidebar.button("🚀 Run Simulation", type="primary"):
        if not selected_corporate_actions:
            st.warning("Please select at least one corporate action to apply")
            return
        
        # Initialize simulation
        engine = ReplayEngine(config=ReplayConfig())
        current_portfolio = portfolio.clone()
        
        # Seed reference prices
        for sym in current_portfolio.positions.keys():
            engine.pricebook.set(sym, dt.date(2025, 8, 1), 100.0)
        
        # Store snapshots for comparison
        snapshots = []
        
        # Apply selected actions
        for action in selected_corporate_actions:
            before_snapshot = current_portfolio.clone()
            current_portfolio = engine.apply(current_portfolio, action)
            after_snapshot = current_portfolio.clone()
            
            snapshots.append({
                'action': action,
                'before': before_snapshot,
                'after': after_snapshot
            })
        
        # Display results
        st.success(f"✅ Simulation completed! Applied {len(selected_corporate_actions)} actions.")
        
        # Display final portfolio
        display_portfolio(current_portfolio, "Final Portfolio")
        
        # Display ledger events
        display_ledger_events(engine.ledger)
        
        # Display step-by-step changes
        st.markdown("## 📊 Step-by-Step Changes")
        for i, snapshot in enumerate(snapshots):
            action = snapshot['action']
            before = snapshot['before']
            after = snapshot['after']
            
            if isinstance(action, Split):
                description = f"{action.symbol} {action.ratio_num}:{action.ratio_den} Split"
            elif isinstance(action, Dividend):
                description = f"{action.symbol} ${action.amount_per_share:.2f}/share Dividend"
            elif isinstance(action, CashMerger):
                description = f"{action.symbol} ${action.cash_per_share:.2f}/share Cash Merger"
            elif isinstance(action, SpinOff):
                description = f"{action.symbol} → {action.child_symbol} Spinoff"
            else:
                description = f"{action.symbol} {action.type}"
            
            display_portfolio_comparison(before, after, description)
            st.divider()
        
        # LLM explanation
        st.markdown("## 🤖 AI Explanation")
        with st.spinner("Generating AI explanation..."):
            explanation = explain_diffs_with_llama(engine.ledger)
            st.markdown(explanation)
        
        # Download results
        st.markdown("## 💾 Download Results")
        
        # Create artifacts for download
        artifacts = {
            "starting": portfolio.model_dump(),
            "ending": current_portfolio.model_dump(),
            "ledger": [json.loads(e.model_dump_json()) for e in engine.ledger],
        }
        
        artifacts_json = json.dumps(artifacts, indent=2, default=str)
        st.download_button(
            label="📥 Download Simulation Results (JSON)",
            data=artifacts_json,
            file_name="simulation_results.json",
            mime="application/json"
        )
    
    # Display initial state
    st.markdown("## 📈 Initial Portfolio")
    display_portfolio(portfolio, "Starting Portfolio")
    
    # Display corporate actions
    display_corporate_actions(actions)
    
    # Instructions
    st.markdown("## 📖 How to Use")
    st.markdown("""
    1. **Review the starting portfolio** above to see your initial positions
    2. **Select corporate actions** from the sidebar that you want to apply
    3. **Click 'Run Simulation'** to see how the actions affect your portfolio
    4. **View the results** including before/after comparisons and AI explanations
    5. **Download the results** for further analysis
    """)
    
    # Footer
    st.markdown("---")
    st.markdown("*Corporate Actions Simulator - Built with Streamlit*")

if __name__ == "__main__":
    main()
