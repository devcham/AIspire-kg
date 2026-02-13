#
# Mental Health Voice Companion - Pipecat Bot with Redis + Neo4j
#
# Integration of:
# - Redis for conversational memory
# - Neo4j for patient knowledge graph
# - Pipecat for real-time voice interaction
#

import os
import json
import asyncio
from typing import Dict, List, Optional
from datetime import datetime, timezone

from dotenv import load_dotenv
from loguru import logger
from PIL import Image

# Redis client
import redis.asyncio as redis

# Neo4j client
from neo4j import AsyncGraphDatabase

# Pipecat imports
from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.audio.vad.vad_analyzer import VADParams
from pipecat.frames.frames import (
    BotStartedSpeakingFrame,
    BotStoppedSpeakingFrame,
    Frame,
    LLMRunFrame,
    OutputImageRawFrame,
    SpriteFrame,
    LLMMessagesFrame,
)
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.runner import PipelineRunner
from pipecat.pipeline.task import PipelineParams, PipelineTask
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import (
    LLMContextAggregatorPair,
    LLMUserAggregatorParams,
)
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor
from pipecat.runner.types import DailyRunnerArguments, RunnerArguments, SmallWebRTCRunnerArguments
from pipecat.services.deepgram.stt import DeepgramSTTService
from pipecat.services.cartesia.tts import CartesiaTTSService
from pipecat.services.openai.llm import OpenAILLMService
from pipecat.transports.base_transport import BaseTransport, TransportParams
from pipecat.transports.daily.transport import DailyParams, DailyTransport
from pipecat.transports.smallwebrtc.connection import SmallWebRTCConnection
from pipecat.transports.smallwebrtc.transport import SmallWebRTCTransport

load_dotenv(override=True)

# =============================================================================
# Configuration
# =============================================================================

REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))
REDIS_PASSWORD = os.getenv("REDIS_PASSWORD", None)

NEO4J_URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "password")

MAX_MEMORY_MESSAGES = 20  # Number of recent messages to keep in context


# =============================================================================
# Redis Memory Manager
# =============================================================================

class RedisMemoryManager:
    """Manages conversation history in Redis."""
    
    def __init__(self, redis_client: redis.Redis):
        self.redis = redis_client
    
    async def save_message(self, patient_id: str, role: str, content: str):
        """Save a message to Redis with timestamp."""
        key = f"chat:{patient_id}"
        message = {
            "role": role,
            "content": content,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
        # Add to list (LPUSH adds to beginning)
        await self.redis.lpush(key, json.dumps(message))
        
        # Trim to keep only recent messages
        await self.redis.ltrim(key, 0, MAX_MEMORY_MESSAGES - 1)
        
        # Set expiry (e.g., 30 days)
        await self.redis.expire(key, 30 * 24 * 60 * 60)
        
        logger.debug(f"Saved {role} message for patient {patient_id}")
    
    async def get_chat_history(self, patient_id: str, limit: int = MAX_MEMORY_MESSAGES) -> List[Dict]:
        """Retrieve chat history for a patient."""
        key = f"chat:{patient_id}"
        
        # Get messages (they're in reverse order due to LPUSH)
        messages_json = await self.redis.lrange(key, 0, limit - 1)
        
        # Parse and reverse to get chronological order
        messages = [json.loads(msg) for msg in messages_json]
        messages.reverse()
        
        logger.debug(f"Retrieved {len(messages)} messages for patient {patient_id}")
        return messages
    
    async def clear_history(self, patient_id: str):
        """Clear conversation history for a patient."""
        key = f"chat:{patient_id}"
        await self.redis.delete(key)
        logger.info(f"Cleared history for patient {patient_id}")


# =============================================================================
# Neo4j Knowledge Graph Manager
# =============================================================================

class Neo4jKnowledgeManager:
    """Manages patient knowledge graph in Neo4j."""
    
    def __init__(self, driver):
        self.driver = driver
    
    async def get_patient_context(self, patient_id: str, query: str) -> str:
        """
        Retrieve relevant context from patient knowledge graph.
        
        This uses a simple keyword match. For production, consider:
        - Vector embeddings for semantic search
        - LLM-generated Cypher queries
        - Contextual retrieval based on conversation topics
        """
        async with self.driver.session() as session:
            # Get patient profile
            profile = await session.run(
                """
                MATCH (p:Patient {id: $patient_id})
                RETURN p.name as name, 
                       p.age as age,
                       p.preferences as preferences,
                       p.triggers as triggers,
                       p.goals as goals
                """,
                patient_id=patient_id
            )
            
            profile_data = await profile.single()
            
            if not profile_data:
                return "No patient profile found."
            
            # Get recent sessions and insights
            recent_sessions = await session.run(
                """
                MATCH (p:Patient {id: $patient_id})-[:HAD_SESSION]->(s:Session)
                WHERE s.date >= datetime() - duration({days: 30})
                RETURN s.date as date, 
                       s.mood as mood, 
                       s.topics as topics,
                       s.insights as insights
                ORDER BY s.date DESC
                LIMIT 5
                """,
                patient_id=patient_id
            )
            
            sessions = [record async for record in recent_sessions]
            
            # Get coping strategies
            strategies = await session.run(
                """
                MATCH (p:Patient {id: $patient_id})-[:USES]->(cs:CopingStrategy)
                RETURN cs.name as strategy, cs.effectiveness as effectiveness
                ORDER BY cs.effectiveness DESC
                LIMIT 5
                """,
                patient_id=patient_id
            )
            
            coping_strategies = [record async for record in strategies]
            
            # Format context
            context_parts = []
            
            if profile_data:
                context_parts.append(f"Patient: {profile_data['name']}, Age: {profile_data['age']}")
                if profile_data['preferences']:
                    context_parts.append(f"Preferences: {profile_data['preferences']}")
                if profile_data['triggers']:
                    context_parts.append(f"Known triggers: {profile_data['triggers']}")
                if profile_data['goals']:
                    context_parts.append(f"Current goals: {profile_data['goals']}")
            
            if sessions:
                recent_moods = [s['mood'] for s in sessions if s['mood']]
                if recent_moods:
                    context_parts.append(f"Recent mood patterns: {', '.join(recent_moods[:3])}")
            
            if coping_strategies:
                top_strategies = [s['strategy'] for s in coping_strategies]
                context_parts.append(f"Effective coping strategies: {', '.join(top_strategies)}")
            
            context = "\n".join(context_parts)
            logger.debug(f"Retrieved knowledge graph context for {patient_id}: {len(context)} chars")
            
            return context
    
    async def save_session_insight(self, patient_id: str, insight: str, topics: List[str], mood: str):
        """Save insights from the current session."""
        async with self.driver.session() as session:
            await session.run(
                """
                MATCH (p:Patient {id: $patient_id})
                CREATE (s:Session {
                    date: datetime(),
                    insights: $insight,
                    topics: $topics,
                    mood: $mood
                })
                CREATE (p)-[:HAD_SESSION]->(s)
                """,
                patient_id=patient_id,
                insight=insight,
                topics=topics,
                mood=mood
            )
            logger.info(f"Saved session insight for patient {patient_id}")


# =============================================================================
# Context Enrichment Processor
# =============================================================================

class ContextEnrichmentProcessor(FrameProcessor):
    """
    Enriches LLM context with Redis chat history and Neo4j knowledge graph.
    
    This processor intercepts user messages and adds relevant context
    from both Redis (recent conversation) and Neo4j (patient knowledge).
    """
    
    def __init__(self, patient_id: str, redis_memory: RedisMemoryManager, 
                 neo4j_knowledge: Neo4jKnowledgeManager):
        super().__init__()
        self.patient_id = patient_id
        self.redis_memory = redis_memory
        self.neo4j_knowledge = neo4j_knowledge
        self._enriched_system_message = None
    
    async def initialize(self):
        """Initialize with patient context."""
        # Get knowledge graph context
        kb_context = await self.neo4j_knowledge.get_patient_context(self.patient_id, "")
        
        # Create enriched system message
        base_system = """You are a compassionate mental health companion AI.

When the conversation starts, warmly introduce yourself and ask how the patient is doing today.

Your role is to:
1. Listen actively and empathetically to the patient
2. Ask thoughtful, open-ended questions to understand their feelings
3. Provide emotional support and validation
4. Suggest evidence-based coping strategies when appropriate
5. Recognize crisis situations and recommend professional help
6. Maintain patient privacy and confidentiality

Important guidelines:
- Never diagnose or prescribe medication
- If patient expresses suicidal ideation or self-harm, immediately encourage them to contact a crisis hotline or mental health professional
- Use a warm, conversational tone
- Keep responses concise for voice interaction (2-3 sentences typically)
- Reference patient's known preferences and strategies when relevant

Crisis Resources:
- National Suicide Prevention Lifeline: 988
- Crisis Text Line: Text HOME to 741741"""

        self._enriched_system_message = f"{base_system}\n\n--- Patient Context ---\n{kb_context}"
    
    async def process_frame(self, frame: Frame, direction: FrameDirection):
        """Enrich context when processing LLM messages."""
        await super().process_frame(frame, direction)
        
        if isinstance(frame, LLMMessagesFrame):
            # Get recent chat history from Redis
            chat_history = await self.redis_memory.get_chat_history(self.patient_id, limit=10)
            
            # Build enriched messages
            enriched_messages = [
                {"role": "system", "content": self._enriched_system_message}
            ]
            
            # Add recent conversation history
            for msg in chat_history:
                enriched_messages.append({
                    "role": msg["role"],
                    "content": msg["content"]
                })
            
            # Add current user message
            if frame.messages:
                current_msg = frame.messages[-1]
                enriched_messages.append(current_msg)
                
                # Save to Redis
                if current_msg["role"] == "user":
                    await self.redis_memory.save_message(
                        self.patient_id, 
                        "user", 
                        current_msg["content"]
                    )
            
            # Create new frame with enriched context
            enriched_frame = LLMMessagesFrame(enriched_messages)
            await self.push_frame(enriched_frame, direction)
        else:
            await self.push_frame(frame, direction)


# =============================================================================
# Response Memory Processor
# =============================================================================

class ResponseMemoryProcessor(FrameProcessor):
    """Saves assistant responses to Redis."""
    
    def __init__(self, patient_id: str, redis_memory: RedisMemoryManager):
        super().__init__()
        self.patient_id = patient_id
        self.redis_memory = redis_memory
        self._current_response = ""
    
    async def process_frame(self, frame: Frame, direction: FrameDirection):
        """Capture and save assistant responses."""
        await super().process_frame(frame, direction)
        
        # Accumulate response text
        if hasattr(frame, 'text') and frame.text:
            self._current_response += frame.text
        
        # Save when bot finishes speaking
        if isinstance(frame, BotStoppedSpeakingFrame):
            if self._current_response.strip():
                await self.redis_memory.save_message(
                    self.patient_id,
                    "assistant",
                    self._current_response.strip()
                )
                self._current_response = ""
        
        await self.push_frame(frame, direction)


# =============================================================================
# Animation (from your original code)
# =============================================================================

sprites = []
script_dir = os.path.dirname(__file__)

for i in range(1, 26):
    full_path = os.path.join(script_dir, f"assets/robot0{i}.png")
    try:
        with Image.open(full_path) as img:
            sprites.append(OutputImageRawFrame(image=img.tobytes(), size=img.size, format=img.format))
    except FileNotFoundError:
        logger.warning(f"Animation frame not found: {full_path}")

if sprites:
    flipped = sprites[::-1]
    sprites.extend(flipped)
    quiet_frame = sprites[0]
    talking_frame = SpriteFrame(images=sprites)
else:
    # Fallback if images not found
    quiet_frame = None
    talking_frame = None


class TalkingAnimation(FrameProcessor):
    """Manages the bot's visual animation states."""
    
    def __init__(self):
        super().__init__()
        self._is_talking = False
    
    async def process_frame(self, frame: Frame, direction: FrameDirection):
        await super().process_frame(frame, direction)
        
        if isinstance(frame, BotStartedSpeakingFrame):
            if not self._is_talking and talking_frame:
                await self.push_frame(talking_frame)
                self._is_talking = True
        elif isinstance(frame, BotStoppedSpeakingFrame):
            if quiet_frame:
                await self.push_frame(quiet_frame)
            self._is_talking = False
        
        await self.push_frame(frame, direction)


# =============================================================================
# Main Bot Logic
# =============================================================================

async def run_bot(transport: BaseTransport, patient_id: str = "patient_001"):
    """Main bot logic with Redis and Neo4j integration."""
    logger.info(f"Starting bot for patient: {patient_id}")
    
    # Initialize Redis connection
    redis_client = await redis.from_url(
        f"redis://{REDIS_HOST}:{REDIS_PORT}",
        password=REDIS_PASSWORD,
        decode_responses=True,
        encoding="utf-8"
    )
    redis_memory = RedisMemoryManager(redis_client)
    
    # Initialize Neo4j connection
    neo4j_driver = AsyncGraphDatabase.driver(
        NEO4J_URI,
        auth=(NEO4J_USER, NEO4J_PASSWORD)
    )
    neo4j_knowledge = Neo4jKnowledgeManager(neo4j_driver)
    
    try:
        # Speech-to-Text service
        stt = DeepgramSTTService(api_key=os.getenv("DEEPGRAM_API_KEY"))
        
        # Text-to-Speech service (using Cartesia for more empathetic voice)
        tts = CartesiaTTSService(
            api_key=os.getenv("CARTESIA_API_KEY"),
            voice_id="71a7ad14-091c-4e8e-a314-022ece01c121",  # Adjust for warmth
        )
        
        # LLM service
        llm = OpenAILLMService(
            api_key=os.getenv("OPENAI_API_KEY"),
            model="gpt-4"  # Use GPT-4 for better empathy and context understanding
        )
        
        # Initialize context enrichment
        context_enricher = ContextEnrichmentProcessor(
            patient_id, redis_memory, neo4j_knowledge
        )
        await context_enricher.initialize()
        
        # Response memory processor
        response_memory = ResponseMemoryProcessor(patient_id, redis_memory)
        
        # Set up context with initial system message and trigger for introduction
        initial_messages = [
            {"role": "system", "content": context_enricher._enriched_system_message},
            {"role": "user", "content": "[Session started - introduce yourself to the patient]"}
        ]
        context = LLMContext(messages=initial_messages)
        user_aggregator, assistant_aggregator = LLMContextAggregatorPair(
            context,
            user_params=LLMUserAggregatorParams(
                vad_analyzer=SileroVADAnalyzer(params=VADParams(stop_secs=0.3)),
            ),
        )
        
        # Animation
        ta = TalkingAnimation()
        
        # Pipeline with memory integration
        pipeline = Pipeline([
            transport.input(),
            stt,
            user_aggregator,
            context_enricher,      # Enriches with Redis + Neo4j context
            llm,
            response_memory,       # Saves responses to Redis
            tts,
            ta,
            transport.output(),
            assistant_aggregator,
        ])
        
        task = PipelineTask(
            pipeline,
            params=PipelineParams(
                enable_metrics=True,
                enable_usage_metrics=True,
            ),
        )
        
        # Queue initial frame
        if quiet_frame:
            await task.queue_frame(quiet_frame)
        
        @task.rtvi.event_handler("on_client_ready")
        async def on_client_ready(rtvi):
            logger.info("Client ready - starting conversation")
            # Trigger bot to introduce itself
            await task.queue_frames([LLMRunFrame()])
        
        @transport.event_handler("on_client_connected")
        async def on_client_connected(transport, client):
            logger.info(f"Client connected for patient {patient_id}")
        
        @transport.event_handler("on_client_disconnected")
        async def on_client_disconnected(transport, client):
            logger.info(f"Client disconnected for patient {patient_id}")
            # Could save session summary to Neo4j here
            await task.cancel()
        
        runner = PipelineRunner(handle_sigint=False)
        await runner.run(task)
        
    finally:
        # Cleanup
        await redis_client.close()
        await neo4j_driver.close()
        logger.info("Connections closed")


async def bot(runner_args: RunnerArguments):
    """Main bot entry point."""
    
    # Extract patient ID from room URL or session metadata
    # For now, using a default - in production, get from authentication/session
    patient_id = os.getenv("PATIENT_ID", "patient_001")
    
    transport = None
    
    match runner_args:
        case DailyRunnerArguments():
            transport = DailyTransport(
                runner_args.room_url,
                runner_args.token,
                "Mental Health Companion",
                params=DailyParams(
                    audio_in_enabled=True,
                    audio_out_enabled=True,
                    video_out_enabled=True,
                    video_out_width=1024,
                    video_out_height=576,
                ),
            )
        case SmallWebRTCRunnerArguments():
            webrtc_connection: SmallWebRTCConnection = runner_args.webrtc_connection
            
            transport = SmallWebRTCTransport(
                webrtc_connection=webrtc_connection,
                params=TransportParams(
                    audio_in_enabled=True,
                    audio_out_enabled=True,
                    video_out_enabled=True,
                    video_out_width=1024,
                    video_out_height=576,
                ),
            )
        case _:
            logger.error(f"Unsupported runner arguments type: {type(runner_args)}")
            return
    
    await run_bot(transport, patient_id)


if __name__ == "__main__":
    from pipecat.runner.run import main
    
    main()