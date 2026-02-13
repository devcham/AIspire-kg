#!/bin/bash

# Mental Health Voice Companion - Quick Start Script
# Uses modern uv workflow with pyproject.toml

set -e

echo "=========================================="
echo "Mental Health Voice Companion Setup"
echo "=========================================="
echo ""

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

print_success() {
    echo -e "${GREEN}✓ $1${NC}"
}

print_error() {
    echo -e "${RED}✗ $1${NC}"
}

print_warning() {
    echo -e "${YELLOW}⚠ $1${NC}"
}

echo "Step 1: Checking for uv..."
echo ""

# Check if uv is installed
if ! command -v uv &> /dev/null; then
    print_warning "uv not found. Installing..."
    curl -LsSf https://astral.sh/uv/install.sh | sh
    
    # Add to PATH for current session
    export PATH="$HOME/.cargo/bin:$PATH"
    
    print_success "uv installed"
else
    UV_VERSION=$(uv --version)
    print_success "uv found: $UV_VERSION"
fi

echo ""
echo "Step 2: Syncing dependencies..."
echo ""

# Use uv sync to create venv + install dependencies + create lock file
uv sync

print_success "Dependencies synced"
print_success "Virtual environment created"
print_success "Lock file generated (uv.lock)"

echo ""
echo "Step 3: Checking system services..."
echo ""

# Check Redis
if command -v redis-server &> /dev/null; then
    if systemctl is-active --quiet redis-server 2>/dev/null || pgrep redis-server > /dev/null; then
        print_success "Redis is running"
    else
        print_warning "Redis installed but not running"
        echo "Start it with: sudo systemctl start redis-server"
    fi
else
    print_warning "Redis not installed"
    echo "Install with: sudo apt install redis-server"
fi

# Check Neo4j
if command -v neo4j &> /dev/null; then
    if systemctl is-active --quiet neo4j 2>/dev/null; then
        print_success "Neo4j is running"
    else
        print_warning "Neo4j installed but not running"
        echo "Start it with: sudo systemctl start neo4j"
    fi
else
    print_warning "Neo4j not installed"
    echo "See DEPLOYMENT_GUIDE.md for installation instructions"
fi

echo ""
echo "Step 4: Configuring environment..."
echo ""

# Create .env file if it doesn't exist
if [ ! -f ".env" ]; then
    if [ -f ".env.example" ]; then
        cp .env.example .env
        print_success ".env file created from template"
        
        echo ""
        print_warning "IMPORTANT: You need to edit .env with your API keys!"
        echo ""
        read -p "Press Enter to edit .env file now (or Ctrl+C to skip)..."
        
        ${EDITOR:-nano} .env
    else
        print_error ".env.example not found!"
    fi
else
    print_success ".env file already exists"
fi

echo ""
echo "Step 5: Testing installation..."
echo ""

# Quick test of imports
if uv run python -c "import redis, neo4j, pipecat" 2>/dev/null; then
    print_success "All Python packages imported successfully"
else
    print_error "Package import failed"
    echo "Try running: uv sync"
fi

echo ""
echo "=========================================="
echo "Setup Complete!"
echo "=========================================="
echo ""

print_success "Environment is ready!"
echo ""
echo "Next steps:"
echo ""
echo "1. Ensure services are running:"
echo "   sudo systemctl start redis-server"
echo "   sudo systemctl start neo4j"
echo ""
echo "2. Initialize Neo4j database:"
echo "   uv run init_neo4j.py"
echo ""
echo "3. Test the system:"
echo "   uv run test_system.py"
echo ""
echo "4. Run the bot:"
echo "   uv run bot_enhanced.py"
echo ""
echo "Documentation:"
echo "  - DEPLOYMENT_GUIDE.md - Full deployment instructions"
echo "  - CRISIS_DETECTION_GUIDE.md - Crisis features guide"
echo "  - PYPROJECT_GUIDE.md - Using pyproject.toml with uv"
echo ""

# Check for missing API keys
if [ -f ".env" ]; then
    source .env 2>/dev/null || true
    MISSING_KEYS=false

    if [ -z "$DEEPGRAM_API_KEY" ] || [ "$DEEPGRAM_API_KEY" = "your_deepgram_api_key_here" ]; then
        print_warning "DEEPGRAM_API_KEY not set"
        MISSING_KEYS=true
    fi

    if [ -z "$OPENAI_API_KEY" ] || [ "$OPENAI_API_KEY" = "your_openai_api_key_here" ]; then
        print_warning "OPENAI_API_KEY not set"
        MISSING_KEYS=true
    fi

    if [ -z "$CARTESIA_API_KEY" ] || [ "$CARTESIA_API_KEY" = "your_cartesia_api_key_here" ]; then
        print_warning "CARTESIA_API_KEY not set"
        MISSING_KEYS=true
    fi

    if [ "$MISSING_KEYS" = true ]; then
        echo ""
        print_error "Some API keys are missing or not set!"
        echo "Edit .env file and add your API keys before running the bot."
    fi
fi

echo ""
print_success "Setup script finished!"
echo ""
echo "Pro tip: All commands now use 'uv run' prefix:"
echo "  uv run python script.py"
echo "  uv run bot_enhanced.py"