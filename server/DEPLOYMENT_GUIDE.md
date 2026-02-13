# Mental Health Voice Companion - Deployment Guide

## Architecture Overview

```
┌─────────────┐      ┌──────────────┐      ┌─────────────┐
│   Patient   │ ───▶ │   Pipecat    │ ───▶ │   OpenAI    │
│   (Voice)   │ ◀─── │     Bot      │ ◀─── │     LLM     │
└─────────────┘      └──────────────┘      └─────────────┘
                            │  │
                            │  │
                    ┌───────┘  └───────┐
                    ▼                   ▼
              ┌──────────┐        ┌──────────┐
              │  Redis   │        │  Neo4j   │
              │ (Memory) │        │   (KG)   │
              └──────────┘        └──────────┘
```

**Redis**: Stores recent conversation history (short-term memory)
**Neo4j**: Stores patient profiles, sessions, insights (long-term knowledge)
**Pipecat**: Orchestrates real-time voice interaction
**OpenAI**: Generates empathetic responses

---

## Prerequisites

### 1. AWS EC2 Setup (Already Done ✓)
- Ubuntu 22.04 LTS or later
- Minimum: 4GB RAM, 2 vCPU (t3.medium or better)
- Open ports: 22 (SSH), 7687 (Neo4j), 6379 (Redis - optional if localhost only)

### 2. Install System Dependencies

```bash
# Update system
sudo apt update && sudo apt upgrade -y

# Install Python 3.11+ (if not already installed)
sudo apt install python3.11 python3.11-venv python3-pip -y

# Install Redis (if not already installed)
sudo apt install redis-server -y

# Install Neo4j (if not already installed)
wget -O - https://debian.neo4j.com/neotechnology.gpg.key | sudo apt-key add -
echo 'deb https://debian.neo4j.com stable latest' | sudo tee /etc/apt/sources.list.d/neo4j.list
sudo apt update
sudo apt install neo4j -y

# Optional: Install ffmpeg for audio processing
sudo apt install ffmpeg -y
```

---

## Installation Steps

### Step 1: Clone/Upload Your Code

```bash
# Create project directory
mkdir -p ~/mental-health-bot
cd ~/mental-health-bot

# Upload your files:
# - bot_with_memory.py
# - requirements.txt
# - .env.example
# - init_neo4j.py
# - assets/ folder (robot animation frames)
```

### Step 2: Set Up Python Environment

```bash
# Create virtual environment
python3.11 -m venv venv

# Activate environment
source venv/bin/activate

# Upgrade pip
pip install --upgrade pip

# Install dependencies
pip install -r requirements.txt
```

### Step 3: Configure Services

#### Redis Configuration

```bash
# Start Redis
sudo systemctl start redis-server
sudo systemctl enable redis-server

# Test Redis
redis-cli ping
# Should return: PONG

# Optional: Set password (recommended for production)
sudo nano /etc/redis/redis.conf
# Uncomment and set: requirepass YOUR_STRONG_PASSWORD
sudo systemctl restart redis-server
```

#### Neo4j Configuration

```bash
# Start Neo4j
sudo systemctl start neo4j
sudo systemctl enable neo4j

# Set initial password
sudo neo4j-admin dbms set-initial-password YOUR_NEO4J_PASSWORD

# Access Neo4j Browser (optional)
# Navigate to: http://your-ec2-ip:7474
# Login with: neo4j / YOUR_NEO4J_PASSWORD
```

### Step 4: Configure Environment Variables

```bash
# Copy example env file
cp .env.example .env

# Edit with your actual credentials
nano .env
```

Fill in:
```env
# AI Service API Keys
DEEPGRAM_API_KEY=<your-deepgram-key>
OPENAI_API_KEY=<your-openai-key>
CARTESIA_API_KEY=<your-cartesia-key>

# Redis (if password protected)
REDIS_HOST=localhost
REDIS_PORT=6379
REDIS_PASSWORD=<your-redis-password>

# Neo4j
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=<your-neo4j-password>
```

### Step 5: Initialize Neo4j Knowledge Graph

```bash
# Run initialization script
python init_neo4j.py
```

Expected output:
```
✓ Constraints created
✓ Indexes created
✓ Example patient created (ID: patient_001)
✓ 5 coping strategies created
✓ 4 example sessions created
✓ 3 triggers with responses created

==================================================
Database Verification:
==================================================
Patient: Alex
Coping Strategies: 5
Session History: 4
Triggers: 3
==================================================

✓ Database initialized successfully!
```

---

## Running the Bot

### Method 1: Local Development (Testing)

```bash
# Activate environment
source venv/bin/activate

# Run the bot
python bot_with_memory.py

# The bot will wait for a client connection via Daily.co or SmallWebRTC
```

### Method 2: Production Deployment with Process Manager

#### Using systemd

Create service file:
```bash
sudo nano /etc/systemd/system/mental-health-bot.service
```

Add:
```ini
[Unit]
Description=Mental Health Voice Companion Bot
After=network.target redis-server.service neo4j.service

[Service]
Type=simple
User=ubuntu
WorkingDirectory=/home/ubuntu/mental-health-bot
Environment="PATH=/home/ubuntu/mental-health-bot/venv/bin"
ExecStart=/home/ubuntu/mental-health-bot/venv/bin/python bot_with_memory.py
Restart=on-failure
RestartSec=10
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
```

Enable and start:
```bash
sudo systemctl daemon-reload
sudo systemctl enable mental-health-bot
sudo systemctl start mental-health-bot

# Check status
sudo systemctl status mental-health-bot

# View logs
sudo journalctl -u mental-health-bot -f
```

---

## Testing

### 1. Test Redis Connection

```python
# test_redis.py
import asyncio
import redis.asyncio as redis

async def test_redis():
    client = await redis.from_url(
        "redis://localhost:6379",
        decode_responses=True
    )
    
    # Test write
    await client.set("test_key", "test_value")
    
    # Test read
    value = await client.get("test_key")
    print(f"Redis test: {value}")
    
    await client.close()

asyncio.run(test_redis())
```

### 2. Test Neo4j Connection

```python
# test_neo4j.py
from neo4j import GraphDatabase

driver = GraphDatabase.driver(
    "bolt://localhost:7687",
    auth=("neo4j", "YOUR_PASSWORD")
)

with driver.session() as session:
    result = session.run(
        "MATCH (p:Patient {id: 'patient_001'}) RETURN p.name as name"
    )
    record = result.single()
    if record:
        print(f"Neo4j test: Found patient {record['name']}")

driver.close()
```

### 3. Test Voice Bot (Manual)

1. Set up Daily.co room (or use SmallWebRTC)
2. Update environment with room credentials
3. Run bot: `python bot_with_memory.py`
4. Join from browser/app and speak
5. Verify:
   - Bot responds appropriately
   - Check Redis for stored messages:
     ```bash
     redis-cli
     LRANGE chat:patient_001 0 -1
     ```
   - Check Neo4j browser for session updates

---

## Monitoring & Maintenance

### Check Service Status

```bash
# Bot status
sudo systemctl status mental-health-bot

# Redis status
sudo systemctl status redis-server

# Neo4j status
sudo systemctl status neo4j
```

### View Logs

```bash
# Bot logs
sudo journalctl -u mental-health-bot -f

# Redis logs
sudo tail -f /var/log/redis/redis-server.log

# Neo4j logs
sudo tail -f /var/log/neo4j/neo4j.log
```

### Monitor Resources

```bash
# CPU & Memory
htop

# Disk usage
df -h

# Redis info
redis-cli info

# Neo4j info (from browser at http://ip:7474)
```

---

## Security Best Practices

### 1. Network Security

```bash
# Configure firewall (UFW)
sudo ufw allow 22/tcp   # SSH
sudo ufw allow 80/tcp   # HTTP (if needed)
sudo ufw allow 443/tcp  # HTTPS (if needed)
sudo ufw enable

# Redis - only local access (no external port needed)
# Neo4j - only local access (no external port needed)
```

### 2. Data Protection

- **HIPAA Compliance**:
  - Enable Redis persistence with encryption at rest
  - Use SSL/TLS for Neo4j connections
  - Encrypt backups
  - Implement access logging

```bash
# Enable Redis AOF (Append Only File) for persistence
sudo nano /etc/redis/redis.conf
```
Add:
```
appendonly yes
appendfilename "appendonly.aof"
```

### 3. API Key Security

```bash
# Restrict .env file permissions
chmod 600 .env

# Never commit .env to git
echo ".env" >> .gitignore
```

### 4. Patient Data Privacy

- Implement patient ID validation
- Use encryption for sensitive fields in Neo4j
- Set data retention policies
- Regular security audits

---

## Scaling Considerations

### For Production at Scale

1. **Redis Clustering**
   - Use Redis Sentinel for high availability
   - Consider Redis Cluster for horizontal scaling

2. **Neo4j Clustering**
   - Deploy Neo4j Causal Cluster for read replicas
   - Use separate analytics database for reporting

3. **Load Balancing**
   - Multiple bot instances behind load balancer
   - Session affinity to maintain patient context

4. **Monitoring**
   - Prometheus + Grafana for metrics
   - Sentry for error tracking
   - CloudWatch for AWS metrics

---

## Troubleshooting

### Bot Won't Start

```bash
# Check logs
sudo journalctl -u mental-health-bot -n 50

# Common issues:
# 1. Missing API keys → Check .env file
# 2. Redis connection failed → Check Redis status
# 3. Neo4j connection failed → Check credentials
# 4. Missing animation files → Check assets/ folder
```

### Redis Connection Issues

```bash
# Test connection
redis-cli ping

# Check if password is required
redis-cli
> AUTH your_password
> PING
```

### Neo4j Connection Issues

```bash
# Check if running
sudo systemctl status neo4j

# Test with cypher-shell
cypher-shell -u neo4j -p YOUR_PASSWORD
> MATCH (n) RETURN count(n);
```

### High Latency

1. Check CPU/Memory usage: `htop`
2. Monitor Redis: `redis-cli --latency`
3. Check Neo4j query performance in browser
4. Consider upgrading EC2 instance size

---

## Next Steps

### Enhanced Features to Add

1. **Crisis Detection**
   ```python
   # Add sentiment analysis
   # Trigger alerts for concerning patterns
   # Auto-escalation to human therapists
   ```

2. **Voice Emotion Analysis**
   ```python
   # Integrate emotion detection from voice
   # Track mood patterns over time
   # Adjust response style based on emotional state
   ```

3. **Multi-modal Support**
   ```python
   # Add text chat fallback
   # Video support for visual cues
   # Screen sharing for guided exercises
   ```

4. **Analytics Dashboard**
   - Patient progress tracking
   - Session summaries
   - Effectiveness metrics

5. **Integration with EHR**
   - Export session notes
   - Sync with existing health records
   - Secure provider access

---

## Support & Resources

- **Pipecat Docs**: https://docs.pipecat.ai/
- **Redis Docs**: https://redis.io/docs/
- **Neo4j Docs**: https://neo4j.com/docs/
- **Daily.co Docs**: https://docs.daily.co/

---

## License & Compliance

⚠️ **Important**: Ensure compliance with:
- HIPAA (Health Insurance Portability and Accountability Act)
- GDPR (if serving EU patients)
- Local healthcare regulations

Consult with legal/compliance team before production deployment.
