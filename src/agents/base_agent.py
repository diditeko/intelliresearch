from abc import ABC, abstractmethod
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field
from enum import Enum
import logging
from datetime import datetime

from src.core.cost_tracker import CostCallbackHandler, get_tracker

logger = logging.getLogger(__name__)

class AgentRole(Enum):
    """Enumeration of agent roles"""
    ORCHESTRATOR = "orchestrator"
    RESEARCH = "research"
    ANALYST = "analyst"
    WRITER = "writer"
    FACT_CHECKER = "fact_checker"
    VISUALIZER = "visualizer"

class AgentStatus(Enum):
    """Agent execution status"""
    IDLE = "idle"
    THINKING = "thinking"
    ACTING = "acting"
    COMPLETED = "completed"
    FAILED = "failed"

@dataclass
class AgentMessage:
    """Message format for inter-agent communication"""
    sender:str
    receiver: str
    content:str
    message_type:str
    metadata: Dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.now)

    def to_dict(self)-> Dict:
        """convert to dict"""
        return {
            "sender": self.sender,
            "receiver": self.receiver,
            "content": self.content,
            "message_type": self.message_type,
            "metadata": self.metadata,
            "timestamp": self.timestamp.isoformat()
        }

@dataclass
class AgentState:
    """Agent internal state"""
    status: AgentStatus= AgentStatus.IDLE #status kerja skng
    current_task: Optional[str] = None #lgi ngerjain apa 
    observations: List[str] = field(default_factory=list) #apa yg diliat agent
    thoughts: List[str] = field(default_factory=list)# apa yg dipikirkan
    actions: List[Dict] = field(default_factory=list)#apa yg dilakukan
    memory: Dict[str, Any] = field(default_factory=dict) #apa yg di ingaat

    def update_status(self, new_status:AgentStatus):
        self.status = new_status
        logger.info(f"agent status updated:{new_status.value}")

    def add_observation(self, observation: str):
        """Add observation"""
        self.observations.append(observation)
        logger.debug(f"Observation added: {observation[:100]}...")

    def add_thought(self, thought:str):
        """add thought"""
        self.thoughts.append(thought)
        logger.debug(f"Thought recorded: {thought[:100]}...")
    
    def add_action(self, action: Dict):
        """Record action taken"""
        self.actions.append(action)
        logger.debug(f"Action recorded: {action.get('type', 'unknown')}")


class BaseAgent(ABC):
    """
    Abstract Base Agent Class
    
    All specialized agents inherit from this class and implement:
    - _process_task() - Core task processing logic
    - _validate_input() - Input validation
    - get_capabilities() - Agent capabilities description
    """
    
    def __init__(
        self,
        name: str,
        role: AgentRole,
        llm,  # LLM instance
        retriever=None,  # Optional RAG retriever
        tools: Optional[List] = None,
        config: Optional[Dict] = None
    ):
        """
        Initialize base agent
        
        Args:
            name: Agent name (e.g., "Research Agent #1")
            role: Agent role from AgentRole enum
            llm: Language model instance
            retriever: Optional Hybrid Retriever for RAG
            tools: List of tools agent can use
            config: Additional configuration
        """
        self.name = name
        self.role = role
        self.llm = llm
        self.retriever = retriever
        self.tools = tools or []
        self.config = config or {}
        
        # Internal state
        self.state = AgentState()
        self.message_history: List[AgentMessage] = []
        
        # Performance tracking
        self.task_count = 0
        self.success_count = 0
        self.failure_count = 0
        
        logger.info(f"✅ {self.name} initialized (Role: {self.role.value})")

    # ========================================================================
    # ABSTRACT METHODS - Must be implemented by child classes
    # ========================================================================
    @abstractmethod
    def _process_task(self, task: str, context: Dict = None) -> Dict:
        """
        Core task processing logic - MUST BE IMPLEMENTED
        
        Args:
            task: Task description
            context: Additional context
            
        Returns:
            Dict with 'result', 'metadata', 'success' keys
        """
        pass

    @abstractmethod
    def _validate_input(self, task: str) -> bool:
        """
        Validate input task - MUST BE IMPLEMENTED
        
        Args:
            task: Task to validate
            
        Returns:
            True if valid, False otherwise
        """
        pass

    @abstractmethod
    def get_capabilities(self) -> List[str]:
        """
        Return list of agent capabilities - MUST BE IMPLEMENTED
        
        Returns:
            List of capability descriptions
        """
        pass

    # ========================================================================
    # CORE METHODS - Available to all agents
    # ========================================================================
    def execute(self, task: str, context: Dict = None) -> Dict:
        """
        Main execution method - Follows ReAct pattern
        
        Args:
            task: Task to execute
            context: Additional context
            
        Returns:
            Execution result
        """

        self.task_count += 1
        self.state.current_task = task
        self.state.update_status(AgentStatus.THINKING)

        # Attach cost-tracking callback when a session_id is present in context
        session_id = (context or {}).get("session_id")
        if session_id:
            cb = CostCallbackHandler(session_id=session_id, agent=self.role.value)
            if hasattr(self.llm, "callbacks") and self.llm.callbacks is not None:
                if cb not in self.llm.callbacks:
                    self.llm.callbacks.append(cb)
            else:
                try:
                    self.llm.callbacks = [cb]
                except AttributeError:
                    pass  # read-only callbacks attr — skip

        logger.info(f"\n{'='*60}")
        logger.info(f"{self.name}) - Executing Task #{self.task_count}")
        logger.info(f"Task: {task}")
        logger.info(f"\n{'='*60}")

        try:
            #1 : validate input
            if not self._validate_input(task):
                raise ValueError(f"Invalid input: {task}")

            #2 observe (gather information)
            self.state.update_status(AgentStatus.THINKING)
            observations = self._observe(task,context)

            #3: Think (reason about what to do)
            thoughts = self._think(task, observations, context)

            #4: Act (execute the task)
            self.state.update_status(AgentStatus.ACTING)
            result = self._process_task(task, context)
            
            #5: Mark as completed
            self.state.update_status(AgentStatus.COMPLETED)
            self.success_count += 1
            
            logger.info(f"✅ {self.name} - Task completed successfully")
            
            return {
                "success": True,
                "result": result,
                "agent": self.name,
                "role": self.role.value,
                "task": task,
                "observations": observations,
                "thoughts": thoughts,
                "metadata": {
                    "task_number": self.task_count,
                    "success_rate": self.success_count / self.task_count
                }
            }
        except Exception as e:
            self.state.update_status(AgentStatus.FAILED)
            self.failure_count += 1
            
            logger.error(f"❌ {self.name} - Task failed: {str(e)}")
            
            return {
                "success": False,
                "error": str(e),
                "agent": self.name,
                "role": self.role.value,
                "task": task,
                "metadata": {
                    "task_number": self.task_count,
                    "success_rate": self.success_count / self.task_count if self.task_count > 0 else 0
                }
            }
            
    def _observe(self, task: str, context: Dict = None) -> List[str]:
        """
        Observe - Gather relevant information
        
        This is where the agent uses its retriever to get context
        """
        observations = []
        
        # If agent has retriever, use it to get relevant context
        if self.retriever:
            try:
                logger.info(f"🔍 {self.name} - Gathering context from knowledge base...")
                
                # Get relevant documents
                docs = self.retriever.retrieve_documents_only(task)
                
                for i, doc in enumerate(docs, 1):
                    observation = f"Document {i}: {doc.page_content[:200]}..."
                    observations.append(observation)
                    self.state.add_observation(observation)
                
                logger.info(f"  ✓ Found {len(docs)} relevant documents")
                
            except Exception as e:
                logger.warning(f"  ⚠ Retrieval failed: {str(e)}")
        
        # Add context from previous steps if available
        if context:
            context_obs = f"Previous context: {str(context)[:200]}..."
            observations.append(context_obs)
            self.state.add_observation(context_obs)
        
        return observations
    
    def _think(self, task: str, observations: List[str], context: Dict = None) -> List[str]:
        """
        Think - Reason about the task and observations
        
        This is where agent decides strategy using LLM
        """
        thoughts = []
        
        try:
            logger.info(f"🧠 {self.name} - Analyzing task and planning approach...")
            
            # Create thinking prompt
            thinking_prompt = f"""
        You are {self.name}, a {self.role.value} agent.

        Task: {task}

        Observations:
        {chr(10).join(observations) if observations else "No prior observations"}

        Based on this task and observations, think through:
        1. What is being asked?
        2. What information do I have?
        3. What approach should I take?
        4. What are potential challenges?

        Provide concise reasoning in 2-3 sentences.
        """
                    
            # Use LLM to generate thoughts
            response = self.llm.invoke(thinking_prompt)
            thought = response.content if hasattr(response, 'content') else str(response)
            
            thoughts.append(thought)
            self.state.add_thought(thought)
            
            logger.info(f"  ✓ Strategy planned")
            logger.debug(f"  Thought: {thought[:150]}...")
            
        except Exception as e:
            logger.warning(f"  ⚠ Thinking step failed: {str(e)}")
            default_thought = f"Proceeding with standard approach for {self.role.value} task"
            thoughts.append(default_thought)
            self.state.add_thought(default_thought)
        
        return thoughts
    
    # ========================================================================
    # COMMUNICATION METHODS
    # ========================================================================
    
    def send_message(self, receiver: str, content: str, message_type: str = "info") -> AgentMessage:
        """
        Send message to another agent
        
        Args:
            receiver: Receiver agent name
            content: Message content
            message_type: Type of message
            
        Returns:
            AgentMessage object
        """
        message = AgentMessage(
            sender=self.name,
            receiver=receiver,
            content=content,
            message_type=message_type
        )
        
        self.message_history.append(message)
        logger.info(f"📨 {self.name} → {receiver}: {message_type}")
        
        return message
    
    def receive_message(self, message: AgentMessage):
        """
        Receive message from another agent
        
        Args:
            message: AgentMessage object
        """
        self.message_history.append(message)
        logger.info(f"📬 {self.name} ← {message.sender}: {message.message_type}")
        
        # Add to observations
        self.state.add_observation(
            f"Message from {message.sender}: {message.content[:100]}..."
        )
    
    # ========================================================================
    # UTILITY METHODS
    # ========================================================================
    
    def use_tool(self, tool_name: str, **kwargs) -> Any:
        """
        Use a tool if available
        
        Args:
            tool_name: Name of tool to use
            **kwargs: Tool arguments
            
        Returns:
            Tool result
        """
        for tool in self.tools:
            if tool.name == tool_name:
                logger.info(f"🔧 {self.name} - Using tool: {tool_name}")
                
                result = tool.invoke(**kwargs)
                
                self.state.add_action({
                    "type": "tool_use",
                    "tool": tool_name,
                    "args": kwargs,
                    "timestamp": datetime.now().isoformat()
                })
                
                return result
        
        raise ValueError(f"Tool '{tool_name}' not available")
    
    def get_status(self) -> Dict:
        """Get current agent status"""
        return {
            "name": self.name,
            "role": self.role.value,
            "status": self.state.status.value,
            "current_task": self.state.current_task,
            "tasks_completed": self.task_count,
            "success_rate": f"{(self.success_count / self.task_count * 100):.1f}%" if self.task_count > 0 else "N/A"
        }
    
    def reset(self):
        """Reset agent state"""
        self.state = AgentState()
        logger.info(f"🔄 {self.name} - State reset")
    
    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(name='{self.name}', role='{self.role.value}')"
