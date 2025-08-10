# 🚀 Streamlit UI Quick Start Guide

## Overview

The Corporate Actions Simulator now includes a beautiful, interactive web interface built with Streamlit. This guide will help you get started with the web UI.

## 🚀 Quick Start

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Launch the App

```bash
streamlit run streamlit_app.py
```

Your browser will automatically open to `http://localhost:8501`

## 🎯 What You'll See

### Main Dashboard
- **Portfolio Overview**: Visual display of your starting portfolio with key metrics
- **Corporate Actions List**: All available actions that can be applied
- **Interactive Controls**: Sidebar with simulation options

### Key Features
- 📊 **Portfolio Metrics**: Cash, positions count, total shares, total cost basis
- 📋 **Action Selection**: Choose which corporate actions to apply
- 🔄 **Real-time Simulation**: See results as you run the simulation
- 📈 **Before/After Comparison**: Side-by-side portfolio state comparison
- 🤖 **AI Explanations**: LLM-generated summaries of changes
- 💾 **Download Results**: Export simulation data as JSON

## 🎮 How to Use

### Step 1: Review Your Portfolio
- View the starting portfolio with interactive metrics
- See all positions with shares and cost basis
- Check cash balance and total portfolio value

### Step 2: Select Actions
- Use the sidebar to choose which corporate actions to apply
- You can select all actions or just specific ones
- Actions are applied in chronological order

### Step 3: Run Simulation
- Click the "🚀 Run Simulation" button
- Watch real-time results appear
- See step-by-step portfolio changes

### Step 4: Analyze Results
- Compare before/after portfolio states
- Review the detailed ledger of events
- Check invariant validation results
- Read AI-generated explanations

### Step 5: Export Data
- Download complete simulation results as JSON
- Use the data for further analysis or reporting

## 📱 UI Components

### Portfolio Cards
- **Blue borders**: Portfolio information
- **Yellow borders**: Corporate actions
- **Cyan borders**: Simulation results

### Metrics Display
- **Cash**: Current cash balance
- **Positions**: Number of active positions
- **Total Shares**: Sum of all position shares
- **Total Cost Basis**: Sum of all position cost bases

### Data Tables
- **Portfolio Positions**: Symbol, shares, cost basis, per-share basis
- **Corporate Actions**: ID, date, type, description
- **Ledger Events**: Date, action, type, invariant status, notes

## 🔧 Customization

### Modify Portfolio
Edit `start_portfolio.json` to change:
- Stock positions and shares
- Cost basis values
- Cash balance

### Modify Actions
Edit `corporate_actions.json` to change:
- Action types and parameters
- Dates and sequences
- Company symbols

### Add New Actions
Follow the JSON schema for each action type:
- **Split**: `ratio_num` and `ratio_den`
- **Dividend**: `amount_per_share`
- **Cash Merger**: `cash_per_share`
- **Spin-off**: `child_symbol`, `child_shares_per_parent`, `basis_pct_to_child`

## 🚨 Troubleshooting

### Common Issues

**Streamlit not found:**
```bash
pip install streamlit
```

**Import errors:**
- Ensure all Python files are in the same directory
- Check that `corp_act_twin_replay.py` exists and is named correctly

**Data loading errors:**
- Verify JSON files exist and have valid syntax
- Check file permissions and encoding

**LLM not working:**
- Install Ollama: https://ollama.ai/
- Pull a model: `ollama pull llama3.2`
- Install Python client: `pip install ollama`

### Performance Tips

- **Large portfolios**: The app handles portfolios with hundreds of positions
- **Many actions**: Simulations with 50+ actions run smoothly
- **Browser**: Use Chrome or Firefox for best performance

## 📚 Advanced Features

### Batch Processing
- Select multiple actions to apply in sequence
- See cumulative effects across multiple corporate actions

### Invariant Validation
- Automatic checking of financial principles
- Detailed notes on validation results
- Error handling for failed validations

### Audit Trail
- Complete before/after snapshots
- Detailed event logging
- Machine-readable export format

## 🎨 Custom Styling

The app includes custom CSS for professional appearance:
- Color-coded cards for different data types
- Responsive layout for various screen sizes
- Professional typography and spacing
- Interactive hover effects

## 🔗 Integration

### Command Line
The Streamlit app works alongside the existing command-line tool:
- Same data files and models
- Compatible output formats
- Shared validation logic

### Data Export
Download results in JSON format for:
- Further analysis in Python/R/Excel
- Integration with other systems
- Compliance and audit requirements

## 📞 Support

For issues or questions:
1. Check the main README.md for technical details
2. Verify all dependencies are installed
3. Ensure JSON files have valid syntax
4. Check console output for error messages

---

**Happy Simulating! 🎉**
