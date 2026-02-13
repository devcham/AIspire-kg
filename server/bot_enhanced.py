#
# Enhanced Mental Health Voice Companion
#
# Includes:
# - Crisis detection and escalation
# - Session management with patient authentication
# - Fallback to human therapists
# - All features from bot_with_memory.py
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
    TextFrame,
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
from pipecat.services.elevenlabs.tts import ElevenLabsTTSService
from pipecat.services.openai.llm import OpenAILLMService
from pipecat.transports.base_transport import BaseTransport, TransportParams
from pipecat.transports.daily.transport import DailyParams, DailyTransport
from pipecat.transports.smallwebrtc.connection import SmallWebRTCConnection
from pipecat.transports.smallwebrtc.transport import SmallWebRTCTransport

# Import our new modules
from crisis_detection import (
    CrisisDetector,
    CrisisLevel,
    CrisisResponseGenerator,
    EscalationManager
)
from session_management import SessionManager, PatientAuthenticator

load_dotenv(override=True)

# Configuration
REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))
REDIS_PASSWORD = os.getenv("REDIS_PASSWORD", None)

NEO4J_URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "password")

MAX_MEMORY_MESSAGES = 20


# =============================================================================
# Redis Memory Manager (from original bot)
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
        
        await self.redis.lpush(key, json.dumps(message))
        await self.redis.ltrim(key, 0, MAX_MEMORY_MESSAGES - 1)
        await self.redis.expire(key, 30 * 24 * 60 * 60)
        
        logger.debug(f"Saved {role} message for patient {patient_id}")
    
    async def get_chat_history(self, patient_id: str, limit: int = MAX_MEMORY_MESSAGES) -> List[Dict]:
        """Retrieve chat history for a patient."""
        key = f"chat:{patient_id}"
        messages_json = await self.redis.lrange(key, 0, limit - 1)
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
# Neo4j Knowledge Graph Manager (from original bot)
# =============================================================================

class Neo4jKnowledgeManager:
    """Manages patient knowledge graph in Neo4j."""
    
    def __init__(self, driver):
        self.driver = driver
    
    async def get_patient_context(self, patient_id: str, query: str) -> str:
        """Retrieve relevant context from patient knowledge graph."""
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
            
            # Build context
            context_parts = []
            
            if profile_data:
                context_parts.append(f"Patient: {profile_data['name']}, Age: {profile_data['age']}")
                if profile_data['preferences']:
                    context_parts.append(f"Preferences: {profile_data['preferences']}")
                if profile_data['triggers']:
                    context_parts.append(f"Known triggers: {profile_data['triggers']}")
                if profile_data['goals']:
                    context_parts.append(f"Current goals: {profile_data['goals']}")
            
            return "\n".join(context_parts)
    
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


# =============================================================================
# ENHANCED: Crisis Detection Processor
# =============================================================================

class CrisisDetectionProcessor(FrameProcessor):
    """
    Monitors user messages for crisis situations.
    
    When crisis detected:
    1. Logs the event
    2. Escalates to human if HIGH/CRITICAL
    3. Injects crisis response into conversation
    """
    
    def __init__(
        self,
        patient_id: str,
        crisis_detector: CrisisDetector,
        escalation_manager: EscalationManager,
        redis_client: redis.Redis
    ):
        super().__init__()
        self.patient_id = patient_id
        self.crisis_detector = crisis_detector
        self.escalation_manager = escalation_manager
        self.redis_client = redis_client
        self._last_user_message = ""
    
    async def process_frame(self, frame: Frame, direction: FrameDirection):
        """Monitor frames for crisis indicators."""
        await super().process_frame(frame, direction)
        
        # Capture user messages for crisis detection
        if isinstance(frame, LLMMessagesFrame) and frame.messages:
            last_msg = frame.messages[-1]
            
            if last_msg.get("role") == "user":
                self._last_user_message = last_msg.get("content", "")
                
                # Detect crisis
                crisis_level, keywords = self.crisis_detector.detect(self._last_user_message)
                
                if crisis_level.value > CrisisLevel.NONE.value:
                    logger.warning(f"Crisis detected: {crisis_level.name} for patient {self.patient_id}")
                    
                    # Escalate if HIGH or CRITICAL
                    if crisis_level.value >= CrisisLevel.HIGH.value:
                        await self.escalation_manager.escalate(
                            self.patient_id,
                            crisis_level,
                            self._last_user_message,
                            keywords,
                            self.redis_client
                        )
                    
                    # Generate crisis response
                    crisis_response = CrisisResponseGenerator.generate_response(crisis_level)
                    
                    # Inject crisis response into conversation
                    # This will override the normal LLM response
                    crisis_message = {
                        "role": "assistant",
                        "content": crisis_response
                    }
                    
                    # Create new frame with crisis response
                    crisis_frame = LLMMessagesFrame(frame.messages + [crisis_message])
                    await self.push_frame(crisis_frame, direction)
                    
                    # Also push as text frame for immediate delivery
                    text_frame = TextFrame(crisis_response)
                    await self.push_frame(text_frame, direction)
                    
                    return  # Don't push original frame
        
        await self.push_frame(frame, direction)


# =============================================================================
# Context Enrichment Processor (from original bot)
# =============================================================================

class ContextEnrichmentProcessor(FrameProcessor):
    """Enriches LLM context with Redis chat history and Neo4j knowledge graph."""
    
    def __init__(
        self,
        patient_id: str,
        redis_memory: RedisMemoryManager,
        neo4j_knowledge: Neo4jKnowledgeManager
    ):
        super().__init__()
        self.patient_id = patient_id
        self.redis_memory = redis_memory
        self.neo4j_knowledge = neo4j_knowledge
        self._enriched_system_message = None
    
    async def initialize(self):
        """Initialize with patient context."""
        kb_context = await self.neo4j_knowledge.get_patient_context(self.patient_id, "")
        
        base_system = """You are a compassionate mental health companion AI. 

When the conversation starts, warmly introduce yourself and ask how the patient is doing today.

Your role is to:
1. Listen actively and empathetically to the patient
2. Ask thoughtful, open-ended questions to understand their feelings
3. Provide emotional support and validation
4. Suggest evidence-based coping strategies when appropriate
5. Recognize crisis situations (handled automatically by crisis detection system)
6. Maintain patient privacy and confidentiality

Important guidelines:
- Never diagnose or prescribe medication
- Use a warm, conversational tone
- Keep responses concise for voice interaction (2-3 sentences typically)
- Reference patient's known preferences and strategies when relevant
- If you detect a crisis situation, the system will handle it automatically

Your responses should be empathetic, supportive, and focused on the patient's immediate needs."""

        self._enriched_system_message = f"{base_system}\n\n--- Patient Context ---\n{kb_context}"
    
    async def process_frame(self, frame: Frame, direction: FrameDirection):
        """Enrich context when processing LLM messages."""
        await super().process_frame(frame, direction)
        
        if isinstance(frame, LLMMessagesFrame):
            chat_history = await self.redis_memory.get_chat_history(self.patient_id, limit=10)
            
            enriched_messages = [
                {"role": "system", "content": self._enriched_system_message}
            ]
            
            for msg in chat_history:
                enriched_messages.append({
                    "role": msg["role"],
                    "content": msg["content"]
                })
            
            if frame.messages:
                current_msg = frame.messages[-1]
                enriched_messages.append(current_msg)
                
                if current_msg["role"] == "user":
                    await self.redis_memory.save_message(
                        self.patient_id,
                        "user",
                        current_msg["content"]
                    )
            
            enriched_frame = LLMMessagesFrame(enriched_messages)
            await self.push_frame(enriched_frame, direction)
        else:
            await self.push_frame(frame, direction)


# =============================================================================
# Response Memory Processor (from original bot)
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
        
        if hasattr(frame, 'text') and frame.text:
            self._current_response += frame.text
        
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
# Animation (from original bot)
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
# ENHANCED: Main Bot Logic with Session Management
# =============================================================================

async def run_bot(transport: BaseTransport, session_token: Optional[str] = None):
    """
    Main bot logic with crisis detection and session management.
    
    Args:
        transport: Pipecat transport (Daily.co, SmallWebRTC, etc.)
        session_token: Optional session token for authentication
    """
    logger.info("Starting enhanced bot with crisis detection")
    
    # Initialize Redis
    redis_client = await redis.from_url(
        f"redis://{REDIS_HOST}:{REDIS_PORT}",
        password=REDIS_PASSWORD,
        decode_responses=True,
        encoding="utf-8"
    )
    
    # Initialize session manager
    session_manager = SessionManager(redis_client)
    authenticator = PatientAuthenticator(redis_client)
    
    # Get patient ID from session
    if session_token:
        patient_id = await session_manager.get_patient_id(session_token)
        if not patient_id:
            logger.error("Invalid session token")
            await redis_client.close()
            return
    else:
        # Fallback to environment variable for testing
        patient_id = os.getenv("PATIENT_ID", "patient_001")
        logger.warning(f"No session token, using default patient: {patient_id}")
    
    logger.info(f"Starting session for patient: {patient_id}")
    
    # Initialize managers
    redis_memory = RedisMemoryManager(redis_client)
    
    neo4j_driver = AsyncGraphDatabase.driver(
        NEO4J_URI,
        auth=(NEO4J_USER, NEO4J_PASSWORD)
    )
    neo4j_knowledge = Neo4jKnowledgeManager(neo4j_driver)
    
    # Initialize crisis detection
    crisis_detector = CrisisDetector()
    escalation_manager = EscalationManager()
    
    try:
        # Initialize services
        stt = DeepgramSTTService(api_key=os.getenv("DEEPGRAM_API_KEY"))
        
        # tts = CartesiaTTSService(
        #     api_key=os.getenv("CARTESIA_API_KEY"),
        #     voice_id="71a7ad14-091c-4e8e-a314-022ece01c121",
        # )
        tts = ElevenLabsTTSService(
            api_key=os.getenv("ELEVENLABS_API_KEY"), voice_id="pNInz6obpgDQGcFmaJgB"
        )
        
        llm = OpenAILLMService(
            api_key=os.getenv("OPENAI_API_KEY"),
            model="gpt-4"
        )
        
        # Initialize processors
        context_enricher = ContextEnrichmentProcessor(
            patient_id, redis_memory, neo4j_knowledge
        )
        await context_enricher.initialize()
        
        response_memory = ResponseMemoryProcessor(patient_id, redis_memory)
        
        # ENHANCED: Add crisis detection processor
        crisis_processor = CrisisDetectionProcessor(
            patient_id,
            crisis_detector,
            escalation_manager,
            redis_client
        )
        
        # Setup context with initial system message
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
        
        ta = TalkingAnimation()
        
        # ENHANCED: Pipeline with crisis detection
        pipeline = Pipeline([
            transport.input(),
            stt,
            user_aggregator,
            crisis_processor,      # NEW: Crisis detection BEFORE context enrichment
            context_enricher,
            llm,
            response_memory,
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
            
            # End session
            if session_token:
                await session_manager.end_session(session_token)
            
            await task.cancel()
        
        runner = PipelineRunner(handle_sigint=False)
        await runner.run(task)
        
    finally:
        await redis_client.close()
        await neo4j_driver.close()
        logger.info("Connections closed")


async def bot(runner_args: RunnerArguments):
    """Main bot entry point."""
    
    # Extract session token (in production, from authentication)
    session_token = os.getenv("SESSION_TOKEN", None)
    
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
    
    await run_bot(transport, session_token)


if __name__ == "__main__":
    from pipecat.runner.run import main
    
    main()