#
# Crisis Detection and Escalation System
#
# This module provides:
# 1. Keyword-based crisis detection
# 2. Sentiment analysis for distress levels
# 3. Escalation to human therapists
# 4. Crisis hotline integration
#

import re
from typing import Dict, List, Optional, Tuple
from datetime import datetime
from loguru import logger
from enum import Enum


class CrisisLevel(Enum):
    """Crisis severity levels."""
    NONE = 0
    LOW = 1        # Mild distress, monitoring needed
    MEDIUM = 2     # Concerning, suggest resources
    HIGH = 3       # Urgent, escalate immediately
    CRITICAL = 4   # Imminent danger, emergency intervention


class CrisisDetector:
    """
    Detects crisis situations from user messages.
    
    Uses multi-layered approach:
    1. Keyword matching (immediate risk phrases)
    2. Pattern detection (concerning themes)
    3. Sentiment tracking (distress levels over time)
    """
    
    # Critical keywords indicating immediate danger
    CRITICAL_KEYWORDS = [
        r'\b(kill|hurt|harm|end)\s+(myself|my\s+life)\b',
        r'\bsuicide\b',
        r'\bsuicidal\b',
        r'\bwant\s+to\s+die\b',
        r'\bending\s+it\s+all\b',
        r'\bno\s+reason\s+to\s+live\b',
        r'\bwish\s+I\s+was\s+dead\b',
        r'\bplan\s+to\s+(kill|hurt|harm)\b',
    ]
    
    # High-risk keywords requiring immediate attention
    HIGH_RISK_KEYWORDS = [
        r'\bself[\s-]?harm\b',
        r'\bhurt\s+myself\b',
        r'\bcut(ting)?\s+(myself|my)\b',
        r'\boverdose\b',
        r'\bcan\'?t\s+go\s+on\b',
        r'\bno\s+hope\b',
        r'\bhopeless\b',
        r'\bworthless\b',
        r'\bbetter\s+off\s+dead\b',
    ]
    
    # Medium-risk keywords suggesting distress
    MEDIUM_RISK_KEYWORDS = [
        r'\bextremely\s+(depressed|sad|down)\b',
        r'\bcan\'?t\s+take\s+it\b',
        r'\bgiving\s+up\b',
        r'\bno\s+point\b',
        r'\bburden\b',
        r'\beveryone\s+hates\s+me\b',
        r'\ball\s+alone\b',
        r'\bno\s+one\s+cares\b',
    ]
    
    # Crisis resources
    CRISIS_HOTLINES = {
        "US": {
            "988 Suicide & Crisis Lifeline": "Call or text 988",
            "Crisis Text Line": "Text HOME to 741741",
            "Veterans Crisis Line": "Call 988 then press 1",
        },
        "International": {
            "International Association for Suicide Prevention": "https://www.iasp.info/resources/Crisis_Centres/",
        }
    }
    
    def __init__(self):
        # Compile regex patterns for performance
        self.critical_patterns = [re.compile(p, re.IGNORECASE) for p in self.CRITICAL_KEYWORDS]
        self.high_risk_patterns = [re.compile(p, re.IGNORECASE) for p in self.HIGH_RISK_KEYWORDS]
        self.medium_risk_patterns = [re.compile(p, re.IGNORECASE) for p in self.MEDIUM_RISK_KEYWORDS]
        
        # Track distress over conversation
        self.distress_history: List[Tuple[datetime, CrisisLevel]] = []
    
    def detect(self, message: str) -> Tuple[CrisisLevel, List[str]]:
        """
        Detect crisis level from message.
        
        Args:
            message: User's message text
            
        Returns:
            Tuple of (CrisisLevel, list of matched keywords)
        """
        message_lower = message.lower()
        matched_keywords = []
        
        # Check critical keywords first
        for pattern in self.critical_patterns:
            if pattern.search(message):
                matched_keywords.append(pattern.pattern)
                logger.critical(f"CRITICAL CRISIS DETECTED: {pattern.pattern}")
                self.distress_history.append((datetime.now(), CrisisLevel.CRITICAL))
                return CrisisLevel.CRITICAL, matched_keywords
        
        # Check high-risk keywords
        for pattern in self.high_risk_patterns:
            if pattern.search(message):
                matched_keywords.append(pattern.pattern)
        
        if matched_keywords:
            logger.error(f"HIGH CRISIS DETECTED: {matched_keywords}")
            self.distress_history.append((datetime.now(), CrisisLevel.HIGH))
            return CrisisLevel.HIGH, matched_keywords
        
        # Check medium-risk keywords
        for pattern in self.medium_risk_patterns:
            if pattern.search(message):
                matched_keywords.append(pattern.pattern)
        
        if matched_keywords:
            logger.warning(f"MEDIUM CRISIS DETECTED: {matched_keywords}")
            self.distress_history.append((datetime.now(), CrisisLevel.MEDIUM))
            return CrisisLevel.MEDIUM, matched_keywords
        
        # Check if there's a pattern of low-level distress
        if self._check_distress_pattern():
            logger.warning("PATTERN OF DISTRESS DETECTED")
            return CrisisLevel.LOW, ["pattern_of_distress"]
        
        return CrisisLevel.NONE, []
    
    def _check_distress_pattern(self) -> bool:
        """
        Check if there's a concerning pattern of distress.
        
        Returns True if 3+ medium-risk detections in last 10 messages.
        """
        # Count medium+ detections in recent history
        recent_distress = [
            level for _, level in self.distress_history[-10:]
            if level.value >= CrisisLevel.MEDIUM.value
        ]
        
        return len(recent_distress) >= 3
    
    def get_crisis_resources(self, country: str = "US") -> Dict[str, str]:
        """Get crisis hotline information for a country."""
        return self.CRISIS_HOTLINES.get(country, self.CRISIS_HOTLINES["US"])
    
    def clear_history(self):
        """Clear distress history (e.g., new session)."""
        self.distress_history.clear()


class CrisisResponseGenerator:
    """
    Generates appropriate responses for crisis situations.
    """
    
    CRITICAL_RESPONSE = """I'm very concerned about what you've shared. Your safety is the most important thing right now.

**Please reach out to a crisis professional immediately:**

• **Call or text 988** - Suicide & Crisis Lifeline (24/7)
• **Text HOME to 741741** - Crisis Text Line
• **Call 911** if you're in immediate danger

These services have trained professionals who can help you right now. They're available 24/7, and your call is confidential.

I'm here to listen, but I'm not equipped to handle emergency situations. Would you like me to help you contact one of these services?"""

    HIGH_RESPONSE = """I hear that you're going through a really difficult time, and I'm concerned about your safety.

**Support Resources:**
• **988 Suicide & Crisis Lifeline**: Call or text 988 (24/7)
• **Crisis Text Line**: Text HOME to 741741
• **Veterans Crisis Line**: 988 then press 1

Talking to a trained crisis counselor can really help. They're available right now and want to support you.

I'm here to listen, but these professionals have the training to help you through this. How are you feeling about reaching out to them?"""

    MEDIUM_RESPONSE = """It sounds like you're dealing with some difficult feelings right now. I want you to know that you're not alone, and there are people who can help.

If things feel overwhelming, these resources are available 24/7:
• **988 Suicide & Crisis Lifeline**: Call or text 988
• **Crisis Text Line**: Text HOME to 741741

Sometimes talking to a mental health professional can provide new perspectives and coping strategies. 

Would you like to talk about what's troubling you, or would you prefer information about professional support?"""

    LOW_RESPONSE = """I notice you've been expressing some distress. It's okay to have difficult feelings, and I'm here to listen.

Just a reminder that if you ever feel overwhelmed, support is available:
• **988 Suicide & Crisis Lifeline**: Available 24/7
• **Crisis Text Line**: Text HOME to 741741

How can I best support you right now?"""
    
    @staticmethod
    def generate_response(level: CrisisLevel, patient_name: Optional[str] = None) -> str:
        """
        Generate appropriate response based on crisis level.
        
        Args:
            level: Detected crisis level
            patient_name: Patient's name for personalization
            
        Returns:
            Formatted response string
        """
        if level == CrisisLevel.CRITICAL:
            return CrisisResponseGenerator.CRITICAL_RESPONSE
        elif level == CrisisLevel.HIGH:
            return CrisisResponseGenerator.HIGH_RESPONSE
        elif level == CrisisLevel.MEDIUM:
            return CrisisResponseGenerator.MEDIUM_RESPONSE
        elif level == CrisisLevel.LOW:
            return CrisisResponseGenerator.LOW_RESPONSE
        else:
            return ""


class EscalationManager:
    """
    Manages escalation to human therapists.
    """
    
    def __init__(self):
        self.escalation_queue: List[Dict] = []
    
    async def escalate(
        self,
        patient_id: str,
        crisis_level: CrisisLevel,
        message: str,
        matched_keywords: List[str],
        redis_client: Optional[object] = None
    ):
        """
        Escalate to human therapist.
        
        In production, this would:
        1. Send alert to on-call therapist
        2. Log to monitoring system
        3. Update patient record
        4. Send notifications (email, SMS, Slack)
        
        For now, we log and store in Redis for review.
        """
        escalation_data = {
            "patient_id": patient_id,
            "timestamp": datetime.now().isoformat(),
            "crisis_level": crisis_level.name,
            "message": message,
            "matched_keywords": matched_keywords,
            "status": "pending_review"
        }
        
        # Log escalation
        logger.critical(f"ESCALATION: Patient {patient_id}, Level {crisis_level.name}")
        logger.critical(f"Message: {message}")
        logger.critical(f"Keywords: {matched_keywords}")
        
        # Store in memory queue
        self.escalation_queue.append(escalation_data)
        
        # Store in Redis for persistence (if available)
        if redis_client:
            try:
                key = f"escalation:{patient_id}:{datetime.now().timestamp()}"
                await redis_client.set(key, json.dumps(escalation_data))
                await redis_client.expire(key, 7 * 24 * 60 * 60)  # 7 days
                
                # Also add to escalation list
                await redis_client.lpush("escalations:pending", key)
                
                logger.info(f"Escalation stored in Redis: {key}")
            except Exception as e:
                logger.error(f"Failed to store escalation in Redis: {e}")
        
        # In production, send alerts:
        # - await self._send_therapist_alert(escalation_data)
        # - await self._send_slack_notification(escalation_data)
        # - await self._send_email_alert(escalation_data)
        # - await self._update_ehr_system(escalation_data)
        
        return escalation_data
    
    async def _send_therapist_alert(self, escalation_data: Dict):
        """Send alert to on-call therapist (production implementation)."""
        # Example: Use Twilio for SMS, SendGrid for email, Slack API, etc.
        pass
    
    async def _send_slack_notification(self, escalation_data: Dict):
        """Send Slack notification to crisis channel (production implementation)."""
        # Example: Use Slack webhook
        pass
    
    async def _send_email_alert(self, escalation_data: Dict):
        """Send email to crisis response team (production implementation)."""
        # Example: Use SendGrid or AWS SES
        pass
    
    async def _update_ehr_system(self, escalation_data: Dict):
        """Update Electronic Health Record system (production implementation)."""
        # Example: HL7 FHIR API integration
        pass
    
    def get_pending_escalations(self) -> List[Dict]:
        """Get all pending escalations for review."""
        return [e for e in self.escalation_queue if e["status"] == "pending_review"]
    
    def mark_reviewed(self, patient_id: str, timestamp: str):
        """Mark escalation as reviewed."""
        for escalation in self.escalation_queue:
            if (escalation["patient_id"] == patient_id and 
                escalation["timestamp"] == timestamp):
                escalation["status"] = "reviewed"
                logger.info(f"Escalation marked as reviewed: {patient_id} at {timestamp}")
                break


# Example usage
if __name__ == "__main__":
    import json
    
    # Test crisis detector
    detector = CrisisDetector()
    
    test_messages = [
        "I'm feeling a bit down today",  # Should be NONE
        "Everything is hopeless, I can't take it anymore",  # Should be MEDIUM
        "I'm thinking about hurting myself",  # Should be HIGH
        "I want to kill myself",  # Should be CRITICAL
    ]
    
    print("Crisis Detection Tests:")
    print("=" * 60)
    
    for msg in test_messages:
        level, keywords = detector.detect(msg)
        print(f"\nMessage: \"{msg}\"")
        print(f"Level: {level.name}")
        print(f"Keywords: {keywords}")
        
        if level.value > CrisisLevel.NONE.value:
            response = CrisisResponseGenerator.generate_response(level)
            print(f"\nResponse:\n{response}")
        
        print("-" * 60)
