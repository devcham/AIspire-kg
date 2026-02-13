"""
Neo4j Knowledge Graph Schema Initialization for Mental Health Companion

This script creates:
1. Database constraints and indexes
2. Example patient profile
3. Sample session data
4. Coping strategies and their relationships

Run this once to initialize your Neo4j database.
"""

from neo4j import GraphDatabase
import os
from dotenv import load_dotenv

load_dotenv()

NEO4J_URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "password")


class Neo4jInitializer:
    def __init__(self, uri, user, password):
        self.driver = GraphDatabase.driver(uri, auth=(user, password))
    
    def close(self):
        self.driver.close()
    
    def create_constraints(self):
        """Create uniqueness constraints."""
        with self.driver.session() as session:
            # Patient ID must be unique
            session.run(
                "CREATE CONSTRAINT patient_id_unique IF NOT EXISTS "
                "FOR (p:Patient) REQUIRE p.id IS UNIQUE"
            )
            
            # Session ID must be unique
            session.run(
                "CREATE CONSTRAINT session_id_unique IF NOT EXISTS "
                "FOR (s:Session) REQUIRE s.id IS UNIQUE"
            )
            
            print("✓ Constraints created")
    
    def create_indexes(self):
        """Create indexes for performance."""
        with self.driver.session() as session:
            # Index on patient name for searching
            session.run(
                "CREATE INDEX patient_name_index IF NOT EXISTS "
                "FOR (p:Patient) ON (p.name)"
            )
            
            # Index on session date
            session.run(
                "CREATE INDEX session_date_index IF NOT EXISTS "
                "FOR (s:Session) ON (s.date)"
            )
            
            print("✓ Indexes created")
    
    def create_example_patient(self):
        """Create an example patient profile."""
        with self.driver.session() as session:
            # Check if patient exists
            result = session.run(
                "MATCH (p:Patient {id: 'patient_001'}) RETURN p"
            )
            
            if result.single():
                print("⊘ Example patient already exists")
                return
            
            # Create patient node
            session.run("""
                CREATE (p:Patient {
                    id: 'patient_001',
                    name: 'Alex',
                    age: 28,
                    preferences: 'Prefers structured conversations, responds well to CBT techniques',
                    triggers: 'Work stress, social situations',
                    goals: 'Reduce anxiety, improve sleep quality, build social confidence',
                    created_at: datetime()
                })
            """)
            
            print("✓ Example patient created (ID: patient_001)")
    
    def create_coping_strategies(self):
        """Create coping strategies for the example patient."""
        with self.driver.session() as session:
            strategies = [
                {
                    "name": "Deep Breathing (4-7-8)",
                    "description": "Breathe in for 4, hold for 7, exhale for 8",
                    "effectiveness": 8.5,
                    "category": "Relaxation"
                },
                {
                    "name": "Progressive Muscle Relaxation",
                    "description": "Systematically tense and relax muscle groups",
                    "effectiveness": 7.8,
                    "category": "Relaxation"
                },
                {
                    "name": "Journaling",
                    "description": "Write thoughts and feelings daily",
                    "effectiveness": 8.0,
                    "category": "Cognitive"
                },
                {
                    "name": "5-Minute Mindfulness",
                    "description": "Brief mindfulness meditation",
                    "effectiveness": 7.5,
                    "category": "Mindfulness"
                },
                {
                    "name": "Positive Self-Talk",
                    "description": "Challenge negative thoughts with evidence",
                    "effectiveness": 7.2,
                    "category": "Cognitive"
                }
            ]
            
            for strategy in strategies:
                session.run("""
                    MATCH (p:Patient {id: 'patient_001'})
                    MERGE (cs:CopingStrategy {name: $name})
                    SET cs.description = $description,
                        cs.effectiveness = $effectiveness,
                        cs.category = $category
                    MERGE (p)-[:USES]->(cs)
                """, **strategy)
            
            print(f"✓ {len(strategies)} coping strategies created")
    
    def create_example_sessions(self):
        """Create example session history."""
        with self.driver.session() as session:
            sessions = [
                {
                    "id": "session_001",
                    "mood": "anxious",
                    "topics": ["work stress", "upcoming presentation"],
                    "insights": "Patient worried about public speaking. Discussed preparation strategies.",
                    "days_ago": 7
                },
                {
                    "id": "session_002",
                    "mood": "calm",
                    "topics": ["sleep improvement", "relaxation"],
                    "insights": "Reported better sleep after implementing bedtime routine. Progressive muscle relaxation helpful.",
                    "days_ago": 5
                },
                {
                    "id": "session_003",
                    "mood": "stressed",
                    "topics": ["work deadline", "time management"],
                    "insights": "Feeling overwhelmed with deadlines. Practiced breaking tasks into smaller steps.",
                    "days_ago": 3
                },
                {
                    "id": "session_004",
                    "mood": "hopeful",
                    "topics": ["progress reflection", "social goals"],
                    "insights": "Patient noticed improvement in managing anxiety. Set goal to attend social event.",
                    "days_ago": 1
                }
            ]
            
            for sess in sessions:
                session.run("""
                    MATCH (p:Patient {id: 'patient_001'})
                    CREATE (s:Session {
                        id: $id,
                        date: datetime() - duration({days: $days_ago}),
                        mood: $mood,
                        topics: $topics,
                        insights: $insights
                    })
                    CREATE (p)-[:HAD_SESSION]->(s)
                """, **sess)
            
            print(f"✓ {len(sessions)} example sessions created")
    
    def create_triggers_and_responses(self):
        """Create trigger nodes and recommended responses."""
        with self.driver.session() as session:
            triggers = [
                {
                    "name": "Work Stress",
                    "response": "Take a 5-minute break, practice deep breathing, prioritize tasks"
                },
                {
                    "name": "Social Anxiety",
                    "response": "Use positive self-talk, arrive early to acclimatize, have an exit strategy"
                },
                {
                    "name": "Insomnia",
                    "response": "Avoid screens 1hr before bed, practice PMR, maintain consistent sleep schedule"
                }
            ]
            
            for trigger in triggers:
                session.run("""
                    MATCH (p:Patient {id: 'patient_001'})
                    MERGE (t:Trigger {name: $name})
                    SET t.recommended_response = $response
                    MERGE (p)-[:EXPERIENCES]->(t)
                """, **trigger)
            
            print(f"✓ {len(triggers)} triggers with responses created")
    
    def verify_setup(self):
        """Verify the database setup."""
        with self.driver.session() as session:
            # Count nodes
            result = session.run("""
                MATCH (p:Patient {id: 'patient_001'})
                OPTIONAL MATCH (p)-[:USES]->(cs:CopingStrategy)
                OPTIONAL MATCH (p)-[:HAD_SESSION]->(s:Session)
                OPTIONAL MATCH (p)-[:EXPERIENCES]->(t:Trigger)
                RETURN 
                    p.name as patient_name,
                    count(DISTINCT cs) as strategies_count,
                    count(DISTINCT s) as sessions_count,
                    count(DISTINCT t) as triggers_count
            """)
            
            data = result.single()
            if data:
                print("\n" + "="*50)
                print("Database Verification:")
                print("="*50)
                print(f"Patient: {data['patient_name']}")
                print(f"Coping Strategies: {data['strategies_count']}")
                print(f"Session History: {data['sessions_count']}")
                print(f"Triggers: {data['triggers_count']}")
                print("="*50 + "\n")
                print("✓ Database initialized successfully!")
            else:
                print("⚠ Warning: Could not verify database setup")


def main():
    """Main initialization function."""
    print("\nInitializing Neo4j Mental Health Knowledge Graph...\n")
    
    initializer = Neo4jInitializer(NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD)
    
    try:
        initializer.create_constraints()
        initializer.create_indexes()
        initializer.create_example_patient()
        initializer.create_coping_strategies()
        initializer.create_example_sessions()
        initializer.create_triggers_and_responses()
        initializer.verify_setup()
        
    except Exception as e:
        print(f"\n❌ Error during initialization: {e}")
        raise
    finally:
        initializer.close()


if __name__ == "__main__":
    main()
