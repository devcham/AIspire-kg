# Mental Health Voice Companion with Pipecat + Redis + Neo4j

> An AI-powered voice companion for mental health support using Pipecat, Redis for conversation memory, and Neo4j for patient knowledge graphs.

---

## 🎯 Overview

This project implements a **production-ready voice AI bot** for mental health support with:

- 🎤 **Real-time Voice Interaction** - Natural conversation with voice input/output
- 🧠 **Persistent Memory** - Redis stores conversation history across sessions
- 📊 **Knowledge Graph** - Neo4j maintains patient profiles, insights, and relationships
- 💬 **Context-Aware Responses** - LLM enriched with patient history and knowledge
- 🎨 **Animated Avatar** - Visual feedback with talking animations
- 🔒 **Privacy-Focused** - Local deployment on your EC2 instance

---

## 📋 Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    Voice Companion Bot                   │
│                       (Pipecat)                         │
├──────────────┬──────────────┬──────────────┬───────────┤
│   Deepgram   │   OpenAI     │  Cartesia    │  Daily.co │
│     STT      │     LLM      │     TTS      │ Transport │
└──────────────┴──────────────┴──────────────┴───────────┘
       │                                            │
       ├────────────┬───────────────────────────────┘
       │            │
       ▼            ▼
┌──────────┐  ┌──────────┐
│  Redis   │  │  Neo4j   │
│ (Memory) │  │   (KG)   │
└──────────┘  └──────────┘
```

**Key Components:**
- **Redis**: Short-term conversation memory (last 20 messages)
- **Neo4j**: Long-term patient knowledge (profile, sessions, coping strategies)
- **Pipecat**: Real-time voice pipeline orchestration
- **OpenAI GPT-4**: Empathetic response generation
- **Deepgram**: Speech-to-text transcription
- **Cartesia**: Natural text-to-speech synthesis

---

## 🚀 Quick Start

### Prerequisites

- Ubuntu 22.04+ (AWS EC2 recommended)
- Python 3.11+
- Redis server
- Neo4j database
- API keys for: Deepgram, OpenAI, Cartesia

### Automated Setup

```bash
# 1. Clone/upload project files to your server
cd ~/mental-health-bot

# 2. Run the setup script
chmod +x setup.sh
./setup.sh

# 3. Edit .env with your API keys
nano .env

# 4. Initialize Neo4j database
source venv/bin/activate
python init_neo4j.py

# 5. Run the bot
python bot_with_memory.py
```

### Manual Setup

See **[DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md)** for detailed step-by-step instructions.

---

## 📁 Project Structure

```
mental-health-bot/
├── bot_with_memory.py          # Main bot implementation
├── init_neo4j.py               # Neo4j database initialization
├── requirements.txt            # Python dependencies
├── .env.example                # Environment variables template
├── setup.sh                    # Automated setup script
├── DEPLOYMENT_GUIDE.md         # Comprehensive deployment guide
├── ARCHITECTURE_COMPARISON.md  # Langflow to Pipecat mapping
├── assets/                     # Robot animation frames
│   ├── robot01.png
│   ├── robot02.png
│   └── ... (robot01-25.png)
└── README.md                   # This file
```

---

## 🔧 Configuration

### Environment Variables (.env)

```env
# AI Service API Keys
DEEPGRAM_API_KEY=your_deepgram_api_key
OPENAI_API_KEY=your_openai_api_key
CARTESIA_API_KEY=your_cartesia_api_key

# Redis Configuration
REDIS_HOST=localhost
REDIS_PORT=6379
REDIS_PASSWORD=

# Neo4j Configuration
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=your_neo4j_password

# Patient ID (optional, can be dynamic)
PATIENT_ID=patient_001
```

### Getting API Keys

| Service | Purpose | Get Key |
|---------|---------|---------|
| **Deepgram** | Speech-to-Text | [console.deepgram.com](https://console.deepgram.com/) |
| **OpenAI** | LLM (GPT-4) | [platform.openai.com](https://platform.openai.com/) |
| **Cartesia** | Text-to-Speech | [cartesia.ai](https://cartesia.ai/) |
| **Daily.co** | WebRTC Transport (optional) | [dashboard.daily.co](https://dashboard.daily.co/) |

---

## 💾 Data Models

### Redis: Conversation Memory

```python
# Key format: chat:{patient_id}
# Value: List of messages (LIFO, max 20)

{
  "role": "user",
  "content": "I've been feeling anxious about work",
  "timestamp": "2025-02-13T10:30:00Z"
}
```

### Neo4j: Knowledge Graph

```cypher
# Nodes
(:Patient {id, name, age, preferences, triggers, goals})
(:Session {id, date, mood, topics, insights})
(:CopingStrategy {name, description, effectiveness, category})
(:Trigger {name, recommended_response})

# Relationships
(Patient)-[:HAD_SESSION]->(Session)
(Patient)-[:USES]->(CopingStrategy)
(Patient)-[:EXPERIENCES]->(Trigger)
```

---

## 🎯 Features

### ✅ Implemented

- [x] Real-time voice conversation
- [x] Redis-backed conversation memory
- [x] Neo4j patient knowledge graph
- [x] Context-aware LLM responses
- [x] Animated avatar feedback
- [x] Turn-taking management
- [x] Session persistence
- [x] Patient profile management

### 🔜 Roadmap

- [ ] Crisis detection and escalation
- [ ] Emotion analysis from voice
- [ ] Multi-modal support (text + voice)
- [ ] Progress tracking dashboard
- [ ] Integration with EHR systems
- [ ] Multi-language support
- [ ] Group therapy sessions
- [ ] Therapist oversight interface

---

## 🧪 Testing

### Test Redis Connection

```python
python -c "
import asyncio
import redis.asyncio as redis

async def test():
    r = await redis.from_url('redis://localhost:6379', decode_responses=True)
    await r.set('test', 'ok')
    val = await r.get('test')
    print(f'Redis test: {val}')
    await r.close()

asyncio.run(test())
"
```

### Test Neo4j Connection

```python
python -c "
from neo4j import GraphDatabase

driver = GraphDatabase.driver('bolt://localhost:7687', auth=('neo4j', 'password'))
with driver.session() as session:
    result = session.run('MATCH (p:Patient) RETURN count(p) as count')
    print(f'Neo4j test: {result.single()[\"count\"]} patients')
driver.close()
"
```

### Test Voice Bot

```bash
# 1. Activate environment
source venv/bin/activate

# 2. Run bot (requires Daily.co room or SmallWebRTC)
python bot_with_memory.py

# 3. Join from browser and speak
# 4. Check logs for transcription and responses
```

---

## 📊 Monitoring

### Service Status

```bash
# Check all services
sudo systemctl status redis-server
sudo systemctl status neo4j
sudo systemctl status mental-health-bot  # if using systemd

# View logs
sudo journalctl -u mental-health-bot -f
```

### Redis Monitoring

```bash
# Connect to Redis CLI
redis-cli

# View stored conversations
KEYS chat:*
LRANGE chat:patient_001 0 -1

# Monitor Redis performance
redis-cli --latency
redis-cli info
```

### Neo4j Monitoring

```bash
# Open Neo4j Browser
# Navigate to: http://your-server-ip:7474

# Example queries
MATCH (p:Patient {id: 'patient_001'})-[:HAD_SESSION]->(s:Session)
RETURN s.date, s.mood, s.topics
ORDER BY s.date DESC
LIMIT 10
```

---

## 🔒 Security & Compliance

### HIPAA Considerations

⚠️ **Important**: This is a reference implementation. For production use with real patients:

1. **Enable encryption**
   - Redis: Enable TLS and encrypt at rest
   - Neo4j: Use SSL/TLS connections
   - Backups: Encrypt all backups

2. **Access controls**
   - Implement strong authentication
   - Use separate databases per environment
   - Limit network access (firewall rules)

3. **Audit logging**
   - Log all patient data access
   - Monitor for unusual patterns
   - Retain logs per HIPAA requirements

4. **Data retention**
   - Implement automatic data expiry
   - Secure deletion procedures
   - Patient data export capabilities

5. **Legal review**
   - Consult with legal/compliance team
   - Obtain Business Associate Agreements (BAAs)
   - Regular security audits

---

## 🤝 From Langflow to Pipecat

If you're migrating from Langflow (as mentioned in your setup):

### Your Langflow Flow

✓ Redis chat memory component  
✓ Neo4j knowledge base component  
✓ OpenAI LLM component  
✗ Text-only I/O  
✗ No voice support  

### Pipecat Enhancement

✓ All Langflow features  
✓ **Plus**: Real-time voice I/O  
✓ **Plus**: Streaming responses  
✓ **Plus**: Visual animations  
✓ **Plus**: Production-ready architecture  

**See [ARCHITECTURE_COMPARISON.md](ARCHITECTURE_COMPARISON.md)** for detailed mapping.

---

## 📚 Documentation

- **[DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md)** - Complete deployment instructions
- **[ARCHITECTURE_COMPARISON.md](ARCHITECTURE_COMPARISON.md)** - Langflow vs Pipecat architecture
- **[Pipecat Docs](https://docs.pipecat.ai/)** - Official Pipecat documentation
- **[Redis Docs](https://redis.io/docs/)** - Redis documentation
- **[Neo4j Docs](https://neo4j.com/docs/)** - Neo4j documentation

---

## ❓ Troubleshooting

### Bot won't start

```bash
# Check logs
sudo journalctl -u mental-health-bot -n 50

# Common issues:
# 1. Missing API keys → Check .env file
# 2. Redis not running → sudo systemctl start redis-server
# 3. Neo4j not running → sudo systemctl start neo4j
```

### No audio output

```bash
# Check TTS service
# Verify Cartesia API key
# Check network connectivity
# Review Pipecat logs for TTS errors
```

### High latency

```bash
# Check system resources
htop

# Monitor Redis performance
redis-cli --latency

# Check Neo4j query performance
# Use Neo4j Browser query profiler
```

---

## 🤝 Contributing

This is a reference implementation for mental health voice AI. Contributions welcome:

1. Fork the repository
2. Create feature branch
3. Test thoroughly
4. Submit pull request

---

## ⚖️ License

This project is for educational and research purposes. Ensure compliance with:
- HIPAA (if handling real patient data)
- GDPR (if serving EU patients)
- Local healthcare regulations

---

## 🙏 Acknowledgments

Built with:
- [Pipecat](https://github.com/pipecat-ai/pipecat) - Real-time voice AI framework
- [Redis](https://redis.io/) - In-memory data store
- [Neo4j](https://neo4j.com/) - Graph database
- [OpenAI](https://openai.com/) - GPT-4 LLM
- [Deepgram](https://deepgram.com/) - Speech recognition
- [Cartesia](https://cartesia.ai/) - Text-to-speech

---

## 📧 Support

- Review documentation in `/docs`
- Check deployment guide for common issues
- Consult Pipecat community for framework questions

---

## ⚡ Quick Reference

```bash
# Start services
sudo systemctl start redis-server neo4j

# Activate environment
source venv/bin/activate

# Initialize database
python init_neo4j.py

# Run bot
python bot_with_memory.py

# Monitor logs
sudo journalctl -u mental-health-bot -f

# Check Redis
redis-cli LRANGE chat:patient_001 0 -1

# Check Neo4j
# Browser: http://localhost:7474
```

---

**Ready to deploy?** Follow the [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md) for step-by-step instructions! 🚀
