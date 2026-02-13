"""
System Validation Script for Mental Health Voice Companion

This script tests all components without starting the bot:
- Redis connection and operations
- Neo4j connection and queries
- Environment variables
- Python dependencies
- API key validation (connectivity test)

Run this before deploying to production.
"""

import os
import sys
import asyncio
from typing import Dict, List, Tuple
from dotenv import load_dotenv

# Colors for terminal output
class Colors:
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    END = '\033[0m'

def print_success(msg: str):
    print(f"{Colors.GREEN}✓ {msg}{Colors.END}")

def print_error(msg: str):
    print(f"{Colors.RED}✗ {msg}{Colors.END}")

def print_warning(msg: str):
    print(f"{Colors.YELLOW}⚠ {msg}{Colors.END}")

def print_info(msg: str):
    print(f"{Colors.BLUE}ℹ {msg}{Colors.END}")

print("="*60)
print("Mental Health Voice Companion - System Validation")
print("="*60)
print()

# Load environment variables
load_dotenv()

# Track test results
test_results: List[Tuple[str, bool, str]] = []

# ============================================================================
# Test 1: Environment Variables
# ============================================================================
print("Test 1: Checking environment variables...")

required_vars = {
    'DEEPGRAM_API_KEY': 'Deepgram API Key',
    'OPENAI_API_KEY': 'OpenAI API Key',
    'CARTESIA_API_KEY': 'Cartesia API Key',
    'REDIS_HOST': 'Redis Host',
    'REDIS_PORT': 'Redis Port',
    'NEO4J_URI': 'Neo4j URI',
    'NEO4J_USER': 'Neo4j Username',
    'NEO4J_PASSWORD': 'Neo4j Password',
}

env_ok = True
for var, description in required_vars.items():
    value = os.getenv(var)
    if value and value != f"your_{var.lower()}_here":
        print_success(f"{description} is set")
    else:
        print_error(f"{description} is missing or not configured")
        env_ok = False

if env_ok:
    print_success("All environment variables configured")
    test_results.append(("Environment Variables", True, "All required vars set"))
else:
    print_error("Some environment variables are missing")
    test_results.append(("Environment Variables", False, "Missing or unconfigured vars"))

print()

# ============================================================================
# Test 2: Python Dependencies
# ============================================================================
print("Test 2: Checking Python dependencies...")

dependencies = {
    'redis': 'Redis client',
    'neo4j': 'Neo4j driver',
    'openai': 'OpenAI client',
    'pipecat': 'Pipecat framework',
}

deps_ok = True
for module, description in dependencies.items():
    try:
        __import__(module)
        print_success(f"{description} installed")
    except ImportError:
        print_error(f"{description} not installed")
        deps_ok = False

if deps_ok:
    test_results.append(("Python Dependencies", True, "All dependencies installed"))
else:
    test_results.append(("Python Dependencies", False, "Missing dependencies"))

print()

# ============================================================================
# Test 3: Redis Connection
# ============================================================================
print("Test 3: Testing Redis connection...")

async def test_redis():
    try:
        import redis.asyncio as redis
        
        redis_host = os.getenv('REDIS_HOST', 'localhost')
        redis_port = int(os.getenv('REDIS_PORT', 6379))
        redis_password = os.getenv('REDIS_PASSWORD', None)
        
        # Connect
        client = await redis.from_url(
            f"redis://{redis_host}:{redis_port}",
            password=redis_password if redis_password else None,
            decode_responses=True
        )
        
        # Test write
        test_key = "health_check_test"
        await client.set(test_key, "ok")
        
        # Test read
        value = await client.get(test_key)
        
        # Cleanup
        await client.delete(test_key)
        await client.close()
        
        if value == "ok":
            print_success("Redis read/write operations successful")
            return True, "Connected and operational"
        else:
            print_error("Redis read/write test failed")
            return False, "Read/write test failed"
            
    except Exception as e:
        print_error(f"Redis connection failed: {str(e)}")
        return False, str(e)

try:
    redis_ok, redis_msg = asyncio.run(test_redis())
    test_results.append(("Redis Connection", redis_ok, redis_msg))
except Exception as e:
    print_error(f"Redis test error: {e}")
    test_results.append(("Redis Connection", False, str(e)))

print()

# ============================================================================
# Test 4: Neo4j Connection
# ============================================================================
print("Test 4: Testing Neo4j connection...")

def test_neo4j():
    try:
        from neo4j import GraphDatabase
        
        uri = os.getenv('NEO4J_URI', 'bolt://localhost:7687')
        user = os.getenv('NEO4J_USER', 'neo4j')
        password = os.getenv('NEO4J_PASSWORD', 'password')
        
        # Connect
        driver = GraphDatabase.driver(uri, auth=(user, password))
        
        # Test query
        with driver.session() as session:
            result = session.run("RETURN 1 as test")
            record = result.single()
            
            if record and record['test'] == 1:
                print_success("Neo4j connection and query successful")
                
                # Check for patient data
                patient_result = session.run(
                    "MATCH (p:Patient) RETURN count(p) as count"
                )
                patient_count = patient_result.single()['count']
                
                if patient_count > 0:
                    print_info(f"Found {patient_count} patient(s) in database")
                else:
                    print_warning("No patient data found. Run init_neo4j.py to initialize.")
                
                driver.close()
                return True, f"Connected, {patient_count} patients found"
            else:
                print_error("Neo4j query test failed")
                driver.close()
                return False, "Query test failed"
                
    except Exception as e:
        print_error(f"Neo4j connection failed: {str(e)}")
        return False, str(e)

try:
    neo4j_ok, neo4j_msg = test_neo4j()
    test_results.append(("Neo4j Connection", neo4j_ok, neo4j_msg))
except Exception as e:
    print_error(f"Neo4j test error: {e}")
    test_results.append(("Neo4j Connection", False, str(e)))

print()

# ============================================================================
# Test 5: API Key Connectivity (Optional)
# ============================================================================
print("Test 5: Testing API connectivity (optional)...")

def test_openai():
    """Test OpenAI API key with a minimal request."""
    try:
        from openai import OpenAI
        
        api_key = os.getenv('OPENAI_API_KEY')
        if not api_key or api_key.startswith('your_'):
            print_warning("OpenAI API key not configured, skipping connectivity test")
            return None, "API key not configured"
        
        client = OpenAI(api_key=api_key)
        
        # Minimal test: list models
        models = client.models.list()
        
        print_success("OpenAI API connection successful")
        return True, "API key valid"
        
    except Exception as e:
        print_error(f"OpenAI API test failed: {str(e)}")
        return False, str(e)

try:
    openai_result = test_openai()
    if openai_result[0] is not None:
        test_results.append(("OpenAI API", openai_result[0], openai_result[1]))
except Exception as e:
    print_warning(f"OpenAI API test skipped: {e}")

print()

# ============================================================================
# Summary
# ============================================================================
print("="*60)
print("Test Summary")
print("="*60)
print()

all_passed = True
for test_name, passed, message in test_results:
    status = "PASS" if passed else "FAIL"
    color = Colors.GREEN if passed else Colors.RED
    print(f"{color}{status:6}{Colors.END} {test_name:25} {message}")
    if not passed:
        all_passed = False

print()
print("="*60)

if all_passed:
    print_success("All tests passed! System is ready.")
    print()
    print_info("Next steps:")
    print("  1. Run: uv run init_neo4j.py (if not already done)")
    print("  2. Run: uv run bot_with_memory.py")
    sys.exit(0)
else:
    print_error("Some tests failed. Please fix the issues above.")
    print()
    print_info("Common fixes:")
    print("  - Missing env vars: Edit .env file")
    print("  - Redis not running: sudo systemctl start redis-server")
    print("  - Neo4j not running: sudo systemctl start neo4j")
    print("  - Missing deps: uv sync")
    sys.exit(1)
