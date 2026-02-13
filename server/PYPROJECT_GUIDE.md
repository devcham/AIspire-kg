# Using pyproject.toml Instead of requirements.txt

## Overview

Your project uses `pyproject.toml` for dependency management, which is the modern Python standard (PEP 517/518). This is better than `requirements.txt` because:

✅ Single source of truth for project metadata  
✅ Lock files for reproducible builds  
✅ Faster dependency resolution  
✅ Better for package distribution

---

## Installation Commands

### If Using `uv` (Recommended - Fast!)

```bash
# Install uv if you don't have it
curl -LsSf https://astral.sh/uv/install.sh | sh

# Sync dependencies (RECOMMENDED - creates venv + installs + locks)
uv sync

# Run the bot
uv run bot_enhanced.py
```

**What `uv sync` does:**

- ✅ Creates virtual environment automatically
- ✅ Installs all dependencies from pyproject.toml
- ✅ Generates uv.lock file for reproducible builds
- ✅ Much faster than pip install

**Legacy pip-compatible method (not recommended):**

```bash
uv pip install -e .  # Works but doesn't use uv's full power
```

### If Using Standard `pip`

```bash
# Create virtual environment
python3.11 -m venv venv
source venv/bin/activate

# Install project with dependencies
pip install -e .

# Run the bot
python bot_enhanced.py
```

### If Using `poetry`

```bash
# Install poetry if needed
curl -sSL https://install.python-poetry.org | python3 -

# Install dependencies
poetry install

# Run the bot
poetry run python bot_enhanced.py
```

---

## What's Included in pyproject.toml

### Core Dependencies

```toml
dependencies = [
    # Pipecat with all extras for voice AI
    "pipecat-ai[daily,deepgram,elevenlabs,cartesia,...]>=0.0.101",

    # Redis for conversation memory
    "redis[hiredis]>=5.0.0",

    # Neo4j for patient knowledge graph
    "neo4j>=5.14.0",

    # Utilities
    "python-dotenv>=1.0.0",  # Environment variables
    "loguru>=0.7.0",         # Logging
    "Pillow>=10.0.0",        # Image processing (for avatar)
]
```

### Dev Dependencies

```toml
[dependency-groups]
dev = [
    "pyright>=1.1.404,<2",   # Type checking
    "ruff>=0.12.11,<1",      # Linting/formatting
]
```

---

## Updated Setup Script

Here's an updated `setup.sh` that works with `pyproject.toml`:

```bash
#!/bin/bash
set -e

echo "Mental Health Voice Companion - Setup"
echo "======================================"

# Install uv if not present
if ! command -v uv &> /dev/null; then
    echo "Installing uv..."
    curl -LsSf https://astral.sh/uv/install.sh | sh
    export PATH="$HOME/.cargo/bin:$PATH"
fi

# Sync dependencies (creates venv + installs + locks)
echo "Syncing dependencies..."
uv sync

echo ""
echo "✓ Setup complete!"
echo ""
echo "Next steps:"
echo "  1. Configure .env file"
echo "  2. Initialize Neo4j: uv run init_neo4j.py"
echo "  3. Run bot: uv run bot_enhanced.py"
```

---

## Migrating from requirements.txt

### Option 1: Keep Both (Transitional)

You can keep both files during transition:

```bash
# Generate requirements.txt from pyproject.toml
uv pip compile pyproject.toml -o requirements.txt

# Or the reverse - update pyproject.toml from requirements.txt
# (manual, as we just did)
```

### Option 2: Use Only pyproject.toml (Recommended)

Delete `requirements.txt` and use only `pyproject.toml`:

```bash
rm requirements.txt
```

Everyone uses:

```bash
uv pip install -e .
# or
pip install -e .
```

---

## Project Structure with pyproject.toml

```
mental-health-bot/
├── pyproject.toml              # ← Dependencies and project metadata
├── bot_enhanced.py
├── crisis_detection.py
├── session_management.py
├── init_neo4j.py
├── .env.example
├── assets/
│   └── robot*.png
└── .venv/                      # Created by uv venv
    └── ...
```

---

## Common Commands Reference

### Using uv (Recommended - Fastest)

```bash
# Sync dependencies (creates venv + installs + locks)
uv sync

# Run scripts
uv run bot_enhanced.py
uv run init_neo4j.py
uv run test_system.py

# Add new dependency (edit pyproject.toml, then:)
uv sync

# Update all dependencies
uv sync --upgrade

# Install with dev dependencies
uv sync --all-groups
```

**Legacy pip-compatible commands (not recommended):**

```bash
uv venv                    # Create venv manually
uv pip install -e .        # Install like pip
uv pip install -e . --upgrade  # Upgrade packages
```

### Using pip

```bash
# Create environment
python -m venv venv
source venv/bin/activate

# Install dependencies
pip install -e .

# Run scripts
python bot_enhanced.py

# Add new dependency
# Edit pyproject.toml, then:
pip install -e .
```

---

## Adding New Dependencies

### To Add a Runtime Dependency

Edit `pyproject.toml`:

```toml
dependencies = [
    # ... existing ...
    "new-package>=1.0.0",
]
```

Then sync:

```bash
uv sync
```

### To Add a Dev Dependency

Edit `pyproject.toml`:

```toml
[dependency-groups]
dev = [
    # ... existing ...
    "pytest>=7.0.0",
]
```

Then sync with dev dependencies:

```bash
uv sync --all-groups
```

---

## Lock Files (Optional but Recommended)

### Using uv

Generate a lock file for reproducible builds:

```bash
# Create uv.lock file
uv lock

# Install from lock file
uv sync
```

### Using pip-tools

```bash
# Install pip-tools
pip install pip-tools

# Generate requirements.lock from pyproject.toml
pip-compile pyproject.toml -o requirements.lock

# Install from lock
pip-sync requirements.lock
```

---

## Benefits of pyproject.toml Over requirements.txt

| Feature              | requirements.txt  | pyproject.toml         |
| -------------------- | ----------------- | ---------------------- |
| Project metadata     | ❌ No             | ✅ Yes                 |
| Editable installs    | ⚠️ Manual         | ✅ `pip install -e .`  |
| Extras/optional deps | ⚠️ Multiple files | ✅ One file            |
| Version ranges       | ✅ Yes            | ✅ Yes (better syntax) |
| Lock files           | ⚠️ Separate tool  | ✅ Built-in (uv)       |
| Build system         | ❌ No             | ✅ Yes                 |
| Standard             | ❌ Informal       | ✅ PEP 517/518         |

---

## Deployment with pyproject.toml

### Docker

```dockerfile
FROM python:3.11-slim

WORKDIR /app

# Copy project files
COPY pyproject.toml .
COPY bot_enhanced.py .
COPY crisis_detection.py .
COPY session_management.py .
# ... etc

# Install dependencies
RUN pip install -e .

CMD ["python", "bot_enhanced.py"]
```

### Systemd Service

```ini
[Service]
ExecStart=/home/ubuntu/mental-health-bot/.venv/bin/python bot_enhanced.py
```

Or with uv:

```ini
[Service]
ExecStart=/home/ubuntu/.cargo/bin/uv run bot_enhanced.py
```

---

## Troubleshooting

### "No module named 'redis'"

Make sure you installed with `-e .`:

```bash
uv pip install -e .
# or
pip install -e .
```

### uv not found

Install uv:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
export PATH="$HOME/.cargo/bin:$PATH"
```

### Wrong Python version

Specify Python version:

```bash
uv venv --python 3.11
```

---

## Quick Start with pyproject.toml

```bash
# 1. Install uv (if needed)
curl -LsSf https://astral.sh/uv/install.sh | sh

# 2. Sync dependencies (creates venv + installs + locks)
uv sync

# 3. Configure
cp .env.example .env
nano .env

# 4. Initialize database
uv run init_neo4j.py

# 5. Run bot
uv run bot_enhanced.py
```

---

## Summary

✅ **Your `pyproject.toml` is now updated with all dependencies**  
✅ **Use `uv` for fastest installation** (`uv pip install -e .`)  
✅ **Standard `pip` also works** (`pip install -e .`)  
✅ **No need for `requirements.txt`** (but you can generate it if needed)

The modern Python ecosystem is moving to `pyproject.toml`, and you're already using it - great choice! 🚀
