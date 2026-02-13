# Langflow to Pipecat Architecture Mapping

## Overview

This document shows how your Langflow components map to the Pipecat implementation.

---

## Component Mapping

### Langflow Flow Architecture

```
ChatInput
    ↓
Neo4jKnowledgeBase ──────┐
    ↓                    │
TextOutput               │
    ↓                    │
Prompt ←─────────────────┤
    ↑                    │
    │                    │
CustomRedisChatMemory ───┘
    ↑                    
    │                    
    ↓                    
LanguageModel
    ↓
ChatOutput
    ↓
CustomRedisChatMemory (save)
```

### Pipecat Pipeline Architecture

```python
Pipeline([
    transport.input(),           # Voice input (replaces ChatInput)
    stt,                        # Speech-to-Text
    user_aggregator,            # Aggregates user speech
    context_enricher,           # Combines Redis + Neo4j context
    llm,                        # OpenAI LLM
    response_memory,            # Saves to Redis
    tts,                        # Text-to-Speech
    ta,                         # Animation
    transport.output(),         # Voice output
    assistant_aggregator,       # Aggregates assistant speech
])
```

---

## Detailed Component Translation

### 1. ChatInput → Voice Pipeline

**Langflow:**
```json
{
  "type": "ChatInput",
  "output": "user message as text"
}
```

**Pipecat:**
```python
# Multiple components work together:
transport.input()     # Captures audio
    ↓
DeepgramSTTService()  # Converts speech to text
    ↓
user_aggregator       # Aggregates transcribed text
```

**Key Difference:** Pipecat handles real-time streaming audio, not just text.

---

### 2. Neo4jKnowledgeBase → ContextEnrichmentProcessor

**Langflow:**
```json
{
  "type": "Neo4jKnowledgeBase",
  "inputs": {
    "user_query": "Current user question",
    "query_mode": "auto"
  },
  "output": "kb_context"
}
```

**Pipecat:**
```python
class ContextEnrichmentProcessor(FrameProcessor):
    async def process_frame(self, frame: Frame, direction: FrameDirection):
        # Get knowledge graph context
        kb_context = await self.neo4j_knowledge.get_patient_context(
            self.patient_id, 
            current_query
        )
        # Enriches system message with context
```

**Key Difference:** 
- Langflow: Separate component in flow
- Pipecat: Integrated processor that enriches context on-the-fly

---

### 3. CustomRedisChatMemory → RedisMemoryManager

**Langflow (Two instances):**
1. **Read Memory** → Input to Prompt
2. **Write Memory** → Output from ChatOutput

```json
{
  "type": "CustomRedisChatMemory",
  "operations": ["read chat history", "save new message"]
}
```

**Pipecat (Two components):**

**ContextEnrichmentProcessor** (reads):
```python
async def process_frame(self, frame, direction):
    # Read chat history
    chat_history = await self.redis_memory.get_chat_history(patient_id)
    
    # Add to context
    enriched_messages = [...] + chat_history + [current_message]
```

**ResponseMemoryProcessor** (writes):
```python
async def process_frame(self, frame, direction):
    # Accumulate response
    self._current_response += frame.text
    
    # Save when complete
    if isinstance(frame, BotStoppedSpeakingFrame):
        await self.redis_memory.save_message(
            patient_id, 
            "assistant", 
            self._current_response
        )
```

**Key Difference:**
- Langflow: Separate read/write nodes
- Pipecat: Separate processors for read (before LLM) and write (after LLM)

---

### 4. Prompt → System Message Construction

**Langflow:**
```json
{
  "type": "Prompt",
  "inputs": {
    "system_message": "base instructions",
    "memory": "chat history from Redis",
    "kb_context": "knowledge from Neo4j",
    "user_query": "current question"
  }
}
```

**Pipecat:**
```python
# In ContextEnrichmentProcessor.initialize()
base_system = """You are a compassionate mental health companion..."""
kb_context = await neo4j_knowledge.get_patient_context(patient_id)

enriched_system_message = f"{base_system}\n\n--- Patient Context ---\n{kb_context}"

# In process_frame()
enriched_messages = [
    {"role": "system", "content": enriched_system_message},
    *chat_history,  # From Redis
    current_user_message
]
```

**Key Difference:**
- Langflow: Visual prompt builder with input slots
- Pipecat: Programmatic message construction with dynamic context

---

### 5. LanguageModel → OpenAILLMService

**Langflow:**
```json
{
  "type": "LanguageModelComponent",
  "model": "gpt-4",
  "input": "enriched messages from Prompt"
}
```

**Pipecat:**
```python
llm = OpenAILLMService(
    api_key=os.getenv("OPENAI_API_KEY"),
    model="gpt-4"
)

# Automatically processes LLMMessagesFrame from context_enricher
```

**Key Difference:** 
- Langflow: Synchronous request-response
- Pipecat: Streaming responses (token by token)

---

### 6. ChatOutput → TTS + Transport Output

**Langflow:**
```json
{
  "type": "ChatOutput",
  "output": "text response to user"
}
```

**Pipecat:**
```python
# Text response from LLM flows through:
llm                    # Generates tokens
    ↓
response_memory        # Saves to Redis
    ↓
CartesiaTTSService()   # Converts text to speech
    ↓
TalkingAnimation()     # Adds visual animation
    ↓
transport.output()     # Sends audio to user
```

**Key Difference:**
- Langflow: Returns text
- Pipecat: Streams audio with synchronized animation

---

## Data Flow Comparison

### Langflow Data Flow

```
User Input (text)
    ↓
[Read Redis History] → [Get Neo4j Context]
    ↓                         ↓
    └──────► [Prompt Builder] ◄───┘
                ↓
           [OpenAI LLM]
                ↓
           [Text Output]
                ↓
        [Save to Redis]
```

**Characteristics:**
- Synchronous, request-response
- Text-based I/O
- Visual flow builder
- Good for prototyping

### Pipecat Data Flow

```
Voice Input (audio stream)
    ↓
[Deepgram STT] → (real-time transcription)
    ↓
[User Aggregator] → (accumulates until silence)
    ↓
[Context Enricher]
    ├─ Read Redis History
    ├─ Get Neo4j Context
    └─ Build enriched messages
    ↓
[OpenAI LLM] → (streaming tokens)
    ↓
[Response Memory] → (saves to Redis)
    ↓
[Cartesia TTS] → (streaming audio)
    ↓
[Animation] → (visual feedback)
    ↓
Voice Output (audio stream)
```

**Characteristics:**
- Asynchronous, streaming
- Audio-based I/O
- Frame-based processing
- Production-ready for voice

---

## Key Architectural Differences

### 1. **Synchronous vs Asynchronous**

**Langflow:**
- Each component runs sequentially
- Waits for previous component to complete
- Simple mental model

**Pipecat:**
- Processors run concurrently
- Frames flow through pipeline
- Optimized for real-time streaming

### 2. **State Management**

**Langflow:**
- State managed by individual components
- Redis component handles memory
- Neo4j component handles knowledge

**Pipecat:**
- Custom processors manage state
- `RedisMemoryManager` encapsulates Redis logic
- `Neo4jKnowledgeManager` encapsulates Neo4j logic
- Processors coordinate state updates

### 3. **Context Building**

**Langflow:**
- Explicit connections between components
- Visual representation of data flow
- Template-based prompt construction

**Pipecat:**
- Implicit frame passing between processors
- Programmatic context enrichment
- Dynamic message assembly

### 4. **Error Handling**

**Langflow:**
- Component-level error handling
- Limited retry logic
- Visual debugging

**Pipecat:**
- Pipeline-level error handling
- Frame-level error propagation
- Programmatic debugging with logging

---

## Migration Benefits

### Why Move from Langflow to Pipecat?

✅ **Real-time Voice:** Native voice I/O with streaming
✅ **Low Latency:** Optimized for conversational AI
✅ **Production Ready:** Battle-tested for live deployments
✅ **Scalability:** Handles concurrent sessions efficiently
✅ **Flexibility:** Full control over business logic
✅ **Turn Management:** Built-in turn-taking for natural conversations

### What Langflow Does Better?

✅ **Visual Builder:** Easier for non-developers
✅ **Rapid Prototyping:** Faster to test ideas
✅ **Component Library:** Pre-built integrations
✅ **No Code Required:** Accessible to wider team

---

## Hybrid Approach (Recommended)

**Use Langflow for:**
- Initial prototyping
- Testing LLM prompts
- Experimenting with RAG strategies
- Demonstrating concepts to stakeholders

**Use Pipecat for:**
- Production voice bot
- Real-time patient interactions
- Scalable deployment
- Custom business logic

**Integration Strategy:**
1. Prototype conversation flow in Langflow
2. Test Redis and Neo4j integration
3. Migrate proven logic to Pipecat
4. Deploy Pipecat for production
5. Keep Langflow for experimentation

---

## Feature Parity Checklist

| Feature | Langflow | Pipecat | Status |
|---------|----------|---------|--------|
| Chat Memory (Redis) | ✓ | ✓ | ✅ Complete |
| Knowledge Graph (Neo4j) | ✓ | ✓ | ✅ Complete |
| LLM Integration | ✓ | ✓ | ✅ Complete |
| Voice Input/Output | ✗ | ✓ | ✅ Pipecat Only |
| Real-time Streaming | ✗ | ✓ | ✅ Pipecat Only |
| Visual Flow Builder | ✓ | ✗ | ⚠️ Langflow Only |
| Turn Management | ✗ | ✓ | ✅ Pipecat Only |
| Animation/Avatar | ✗ | ✓ | ✅ Pipecat Only |

---

## Code Examples: Side-by-Side

### Saving Messages to Redis

**Langflow (automatic):**
```
ChatOutput → CustomRedisChatMemory
(visual connection, no code)
```

**Pipecat (explicit):**
```python
class ResponseMemoryProcessor(FrameProcessor):
    async def process_frame(self, frame, direction):
        if hasattr(frame, 'text'):
            self._current_response += frame.text
        
        if isinstance(frame, BotStoppedSpeakingFrame):
            await self.redis_memory.save_message(
                self.patient_id,
                "assistant",
                self._current_response
            )
```

### Retrieving Neo4j Context

**Langflow (component config):**
```json
{
  "query_mode": "auto",
  "user_query": "{user_input}"
}
```

**Pipecat (method call):**
```python
kb_context = await self.neo4j_knowledge.get_patient_context(
    patient_id="patient_001",
    query=current_user_message
)
```

---

## Conclusion

Your Langflow flow provides an excellent **proof of concept** for:
- ✓ Redis conversation memory
- ✓ Neo4j knowledge graph integration
- ✓ Context-aware LLM responses

The Pipecat implementation builds on these concepts to provide:
- ✓ Production-grade voice interaction
- ✓ Real-time streaming
- ✓ Professional UX with animations
- ✓ Scalable architecture

**Recommendation:** Keep both systems:
- Langflow: For rapid experimentation
- Pipecat: For production deployment

This gives you the best of both worlds! 🎯
