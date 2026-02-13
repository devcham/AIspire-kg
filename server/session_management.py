#
# Session Management System
#
# Handles:
# 1. Patient authentication/identification
# 2. Session creation and tracking
# 3. Active session management
# 4. Session persistence across reconnections
#

import json
import secrets
from typing import Dict, Optional
from datetime import datetime, timedelta
from loguru import logger


class SessionManager:
    """
    Manages patient sessions for the voice companion.
    
    In production, this would integrate with:
    - Authentication system (OAuth, JWT)
    - Patient database
    - Session store (Redis)
    """
    
    def __init__(self, redis_client):
        self.redis = redis_client
        self.active_sessions: Dict[str, Dict] = {}
    
    async def create_session(
        self,
        patient_id: str,
        metadata: Optional[Dict] = None
    ) -> str:
        """
        Create a new session for a patient.
        
        Args:
            patient_id: Unique patient identifier
            metadata: Additional session metadata (IP, device, etc.)
            
        Returns:
            session_token: Unique session token
        """
        # Generate session token
        session_token = secrets.token_urlsafe(32)
        
        # Create session data
        session_data = {
            "patient_id": patient_id,
            "session_token": session_token,
            "created_at": datetime.now().isoformat(),
            "last_active": datetime.now().isoformat(),
            "metadata": metadata or {},
            "message_count": 0,
            "status": "active"
        }
        
        # Store in memory
        self.active_sessions[session_token] = session_data
        
        # Store in Redis with expiry (24 hours)
        await self._save_session_to_redis(session_token, session_data)
        
        logger.info(f"Created session for patient {patient_id}: {session_token[:16]}...")
        
        return session_token
    
    async def get_patient_id(self, session_token: str) -> Optional[str]:
        """
        Get patient ID from session token.
        
        Args:
            session_token: Session token
            
        Returns:
            patient_id or None if session invalid
        """
        # Check memory first
        if session_token in self.active_sessions:
            session = self.active_sessions[session_token]
            await self._update_last_active(session_token)
            return session["patient_id"]
        
        # Check Redis
        session_data = await self._load_session_from_redis(session_token)
        if session_data:
            self.active_sessions[session_token] = session_data
            await self._update_last_active(session_token)
            return session_data["patient_id"]
        
        logger.warning(f"Invalid session token: {session_token[:16]}...")
        return None
    
    async def validate_session(self, session_token: str) -> bool:
        """
        Validate if session is active and not expired.
        
        Args:
            session_token: Session token to validate
            
        Returns:
            True if valid, False otherwise
        """
        session_data = await self._get_session(session_token)
        
        if not session_data:
            return False
        
        # Check if expired (24 hours of inactivity)
        last_active = datetime.fromisoformat(session_data["last_active"])
        if datetime.now() - last_active > timedelta(hours=24):
            logger.warning(f"Session expired: {session_token[:16]}...")
            await self.end_session(session_token)
            return False
        
        return session_data["status"] == "active"
    
    async def end_session(self, session_token: str):
        """
        End a session (logout or timeout).
        
        Args:
            session_token: Session to end
        """
        session_data = await self._get_session(session_token)
        
        if session_data:
            session_data["status"] = "ended"
            session_data["ended_at"] = datetime.now().isoformat()
            
            # Save final state to Redis
            await self._save_session_to_redis(session_token, session_data)
            
            # Remove from active sessions
            self.active_sessions.pop(session_token, None)
            
            logger.info(f"Ended session: {session_token[:16]}...")
    
    async def increment_message_count(self, session_token: str):
        """Track number of messages in session."""
        session_data = await self._get_session(session_token)
        if session_data:
            session_data["message_count"] += 1
            await self._save_session_to_redis(session_token, session_data)
    
    async def get_session_info(self, session_token: str) -> Optional[Dict]:
        """Get full session information."""
        return await self._get_session(session_token)
    
    # Helper methods
    
    async def _get_session(self, session_token: str) -> Optional[Dict]:
        """Get session from memory or Redis."""
        if session_token in self.active_sessions:
            return self.active_sessions[session_token]
        
        return await self._load_session_from_redis(session_token)
    
    async def _update_last_active(self, session_token: str):
        """Update last active timestamp."""
        if session_token in self.active_sessions:
            self.active_sessions[session_token]["last_active"] = datetime.now().isoformat()
            await self._save_session_to_redis(
                session_token,
                self.active_sessions[session_token]
            )
    
    async def _save_session_to_redis(self, session_token: str, session_data: Dict):
        """Save session to Redis."""
        try:
            key = f"session:{session_token}"
            await self.redis.set(key, json.dumps(session_data))
            await self.redis.expire(key, 24 * 60 * 60)  # 24 hours
        except Exception as e:
            logger.error(f"Failed to save session to Redis: {e}")
    
    async def _load_session_from_redis(self, session_token: str) -> Optional[Dict]:
        """Load session from Redis."""
        try:
            key = f"session:{session_token}"
            data = await self.redis.get(key)
            if data:
                return json.loads(data)
        except Exception as e:
            logger.error(f"Failed to load session from Redis: {e}")
        
        return None


class PatientAuthenticator:
    """
    Handles patient authentication.
    
    In production, integrate with:
    - OAuth provider (Auth0, Okta)
    - Hospital authentication system
    - SSO (Single Sign-On)
    - MFA (Multi-Factor Authentication)
    """
    
    def __init__(self, redis_client):
        self.redis = redis_client
    
    async def authenticate_by_code(self, access_code: str) -> Optional[str]:
        """
        Authenticate patient using access code.
        
        Args:
            access_code: Patient's unique access code
            
        Returns:
            patient_id or None if invalid
        """
        # In production, validate against secure patient database
        # For now, simple Redis lookup
        
        try:
            key = f"patient_code:{access_code}"
            patient_id = await self.redis.get(key)
            
            if patient_id:
                logger.info(f"Authenticated patient: {patient_id}")
                return patient_id
            else:
                logger.warning(f"Invalid access code: {access_code}")
                return None
        except Exception as e:
            logger.error(f"Authentication error: {e}")
            return None
    
    async def register_patient_code(self, patient_id: str, access_code: str):
        """
        Register an access code for a patient.
        
        Args:
            patient_id: Patient identifier
            access_code: Access code to assign
        """
        try:
            key = f"patient_code:{access_code}"
            await self.redis.set(key, patient_id)
            
            # Also store reverse mapping
            reverse_key = f"patient_codes:{patient_id}"
            await self.redis.sadd(reverse_key, access_code)
            
            logger.info(f"Registered access code for patient {patient_id}")
        except Exception as e:
            logger.error(f"Failed to register access code: {e}")
    
    async def authenticate_by_token(self, jwt_token: str) -> Optional[str]:
        """
        Authenticate using JWT token (production implementation).
        
        Args:
            jwt_token: JWT authentication token
            
        Returns:
            patient_id or None if invalid
        """
        # Production: Validate JWT signature, expiry, claims
        # Example with PyJWT:
        # import jwt
        # try:
        #     payload = jwt.decode(jwt_token, SECRET_KEY, algorithms=["HS256"])
        #     return payload.get("patient_id")
        # except jwt.InvalidTokenError:
        #     return None
        
        logger.warning("JWT authentication not implemented in demo")
        return None


# Simple in-memory patient database for demo
class PatientRegistry:
    """
    Maintains registry of known patients.
    
    In production, this would be your EHR system or patient database.
    """
    
    # Demo patients (in production, load from database)
    DEMO_PATIENTS = {
        "patient_001": {
            "id": "patient_001",
            "name": "Alex",
            "access_code": "DEMO001",
            "status": "active"
        },
        "patient_002": {
            "id": "patient_002",
            "name": "Jordan",
            "access_code": "DEMO002",
            "status": "active"
        }
    }
    
    @classmethod
    async def initialize_demo_patients(cls, authenticator: PatientAuthenticator):
        """Register demo patients in Redis."""
        for patient_id, patient_data in cls.DEMO_PATIENTS.items():
            await authenticator.register_patient_code(
                patient_id,
                patient_data["access_code"]
            )
        
        logger.info(f"Initialized {len(cls.DEMO_PATIENTS)} demo patients")
    
    @classmethod
    def get_patient_info(cls, patient_id: str) -> Optional[Dict]:
        """Get patient information."""
        return cls.DEMO_PATIENTS.get(patient_id)


# Example usage
if __name__ == "__main__":
    import asyncio
    import redis.asyncio as redis
    
    async def demo():
        # Initialize Redis
        redis_client = await redis.from_url(
            "redis://localhost:6379",
            decode_responses=True
        )
        
        # Initialize authenticator
        authenticator = PatientAuthenticator(redis_client)
        
        # Register demo patients
        await PatientRegistry.initialize_demo_patients(authenticator)
        
        # Create session manager
        session_manager = SessionManager(redis_client)
        
        # Demo: Authenticate and create session
        patient_id = await authenticator.authenticate_by_code("DEMO001")
        
        if patient_id:
            session_token = await session_manager.create_session(
                patient_id,
                metadata={"device": "web", "ip": "192.168.1.100"}
            )
            
            print(f"Session created: {session_token}")
            print(f"Patient ID: {patient_id}")
            
            # Validate session
            is_valid = await session_manager.validate_session(session_token)
            print(f"Session valid: {is_valid}")
            
            # Get patient ID from session
            retrieved_id = await session_manager.get_patient_id(session_token)
            print(f"Retrieved patient ID: {retrieved_id}")
        
        await redis_client.close()
    
    asyncio.run(demo())
