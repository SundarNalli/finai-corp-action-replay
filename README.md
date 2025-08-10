# Corporate Actions Replay with AI

A Python simulation tool for replaying corporate actions on investment portfolios with detailed tracking, invariant checking, and AI-powered explanations.

## Overview

This tool simulates how corporate actions (stock splits, dividends, mergers, spinoffs) affect investment portfolios. It maintains detailed audit trails, validates financial invariants, and can optionally use local LLM models to provide human-readable explanations of the changes.

## Features

- **Complete Corporate Actions Support**: Handles stock splits, cash dividends, cash mergers, and spinoffs
- **Portfolio Management**: Tracks positions with shares and total cost basis
- **Invariant Checking**: Validates that corporate actions preserve expected financial relationships
- **Idempotent Processing**: Prevents duplicate application of the same corporate action
- **Detailed Audit Trail**: Maintains complete before/after snapshots for each action
- **Price Simulation**: Includes simulated price adjustments for realistic market value calculations
- **AI Explanations**: Optional integration with local Llama models via Ollama for natural language summaries
- **Machine-Readable Output**: Exports results to JSON for further analysis
- **Interactive Web UI**: Streamlit-based interface for easy portfolio analysis and simulation control

## Corporate Actions Supported

### Stock Splits
- Adjusts share count by specified ratio (e.g., 3:2 split)
- Preserves total cost basis while adjusting per-share basis
- Validates market value conservation

### Cash Dividends
- Credits cash to portfolio based on shares owned
- Simulates ex-dividend price drop
- Validates correct cash distribution

### Cash Mergers
- Converts position to cash at specified price per share
- Removes position from portfolio
- Records acquisition proceeds

### Spinoffs
- Creates new position for spun-off entity
- Redistributes cost basis between parent and child
- Validates basis conservation across entities

## Installation

```bash
# Clone the repository
git clone <repository-url>
cd ai-building-blocks

# Install dependencies
pip install -r requirements.txt

# Optional: For AI explanations
pip install ollama
```

## Usage

### Command Line Usage

```bash
python corp-act-twin-replay.py
```

This runs a complete simulation with data loaded from JSON files:
- Starting portfolio loaded from `start_portfolio.json`
- Corporate actions loaded from `corporate_actions.json`
- Complete audit trail and final portfolio state

### Streamlit Web Interface

For an interactive web-based interface:

```bash
streamlit run streamlit_app.py
```

The Streamlit app provides:
- **Interactive Portfolio View**: Visual display of starting portfolio with metrics
- **Corporate Action Selection**: Choose which actions to apply in the simulation
- **Real-time Results**: See before/after portfolio states for each action
- **Step-by-step Analysis**: Detailed comparison of portfolio changes
- **AI Explanations**: LLM-generated summaries of the simulation results
- **Download Results**: Export simulation data as JSON for further analysis

### Configuration Files

The program uses two JSON configuration files:

#### `start_portfolio.json`
Contains the initial portfolio state:
```json
{
  "positions": {
    "ACME": {"symbol": "ACME", "shares": 120.0, "total_cost_basis": 6000.0},
    "OGRE": {"symbol": "OGRE", "shares": 200.0, "total_cost_basis": 4000.0},
    "CASHM": {"symbol": "CASHM", "shares": 80.0, "total_cost_basis": 2800.0},
    "SPIN": {"symbol": "SPIN", "shares": 160.0, "total_cost_basis": 4000.0}
  },
  "cash": 1000.0
}
```

#### `corporate_actions.json`
Contains the sequence of corporate actions:
```json
[
  {
    "id": "A1",
    "date": "2025-08-15",
    "symbol": "ACME",
    "type": "split",
    "ratio_num": 3,
    "ratio_den": 2
  }
]
```

**Note**: If these files are missing, the program will fall back to hard-coded default values and display warnings.

### Customizing the Simulation

To run different scenarios, simply modify the JSON files:

1. **Change Portfolio**: Edit `start_portfolio.json` to add/remove positions or modify cash
2. **Modify Actions**: Edit `corporate_actions.json` to change the sequence, dates, or parameters
3. **Add New Actions**: Follow the JSON schema for each action type

The program will automatically load your changes on the next run.

### Sample Output

The tool produces:
1. **Starting Portfolio**: Initial positions and cash
2. **Ending Portfolio**: Final state after all corporate actions
3. **Ledger Events**: Detailed log of each action with invariant checks
4. **LLM Summary**: AI-generated explanation of changes (if Ollama available)
5. **JSON Artifacts**: Machine-readable export in `replay_artifacts.json`

## Data Models

### Core Classes

- **`Position`**: Represents a stock position with symbol, shares, and total cost basis
- **`Portfolio`**: Container for multiple positions plus cash balance
- **`CorporateAction`**: Base class for all corporate actions with common fields
- **`LedgerEvent`**: Audit record capturing before/after state and invariant checks

### Corporate Action Types

- **`Split`**: Stock split with numerator/denominator ratio
- **`Dividend`**: Cash dividend with amount per share
- **`CashMerger`**: Acquisition for cash with price per share
- **`SpinOff`**: Corporate spinoff with child entity details

## Configuration

The `ReplayConfig` class allows customization:

```python
config = ReplayConfig(
    max_retries=2  # For handling flaky operations
)
```

## AI Integration

The tool can integrate with local Llama models via Ollama for natural language explanations:

1. Install Ollama: https://ollama.ai/
2. Pull a model: `ollama pull llama3.2`
3. Install Python client: `pip install ollama`

The tool automatically falls back to rule-based summaries if Ollama is unavailable.

## Example Simulation

The default simulation includes:

1. **Starting Portfolio** ($17,800 total value):
   - ACME: 120 shares @ $50/share basis
   - OGRE: 200 shares @ $20/share basis  
   - CASHM: 80 shares @ $35/share basis
   - SPIN: 160 shares @ $25/share basis
   - Cash: $1,000

2. **Corporate Actions**:
   - Aug 15: ACME 3:2 stock split
   - Aug 20: OGRE $0.50/share dividend
   - Aug 25: CASHM acquired for $42/share
   - Aug 30: SPIN spinoff creating NEWCO

## Financial Invariants

The system validates key financial principles:

- **Stock Splits**: Market value conservation (shares × price)
- **Dividends**: Correct cash distribution calculation
- **Mergers**: Proper cash proceeds calculation
- **Spinoffs**: Cost basis conservation across parent/child

## Output Files

- **`replay_artifacts.json`**: Complete machine-readable record including:
  - Starting portfolio state
  - Ending portfolio state
  - Full ledger with all events and invariant checks

## Architecture

The system follows clean architecture principles:

- **Domain Models**: Pure data classes with business logic
- **Engine**: Stateful processor handling action application and validation
- **Utilities**: Helper functions for display and export
- **Integration**: Optional AI explanation service

## Error Handling

The system includes robust error handling:
- Graceful degradation when positions don't exist
- Recovery from application failures
- Detailed error logging in audit trail
- Fallback explanations when AI services unavailable

## Use Cases

- **Portfolio Accounting**: Track corporate action impacts on investment portfolios
- **Financial Testing**: Validate corporate action processing systems
- **Audit Trails**: Maintain detailed records for compliance
- **Education**: Demonstrate corporate action mechanics
- **Analysis**: Generate insights about portfolio changes over time
