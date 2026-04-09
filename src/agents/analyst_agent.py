from typing import Optional,Dict,List,Any
from dataclasses import dataclass
import logging
from datetime import datetime
import json

from src.agents.base_agent import BaseAgent, AgentRole
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

from config.prompt_loader import load_prompt

logger = logging.getLogger(__name__)


def _safe_json_dumps(obj, **kwargs) -> str:
    """JSON dumps that handles numpy float32/int64 types"""
    def default(o):
        try:
            return float(o)
        except (TypeError, ValueError):
            return str(o)
    return json.dumps(obj, default=default, **kwargs)

@dataclass
class AnalysisResult:
    """Structured analysis result"""
    input_data:Dict[str, Any]
    patterns: List[str]
    trends: List[str]
    insights: List[str]
    recommendations: List[str]
    confidence_score: float
    analysis_type: str
    metadata: Dict[str,Any]
    timestamp: Optional[datetime]= None 

    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now()

    def to_dict(self)-> Dict:
        return{
            "input_data": self.input_data,
            "patterns": self.patterns,
            "trends": self.trends,
            "insights": self.insights,
            "recommendations": self.recommendations,
            "confidence_score": self.confidence_score,
            "analysis_type": self.analysis_type,
            "metadata": self.metadata,
            "timestamp": self.timestamp.isoformat()
        }
    
class AnalystAgent(BaseAgent):
    """
    Analyst Agent - Specialized in data analysis and insight generation
    
    This agent:
    1. Receives data/findings from Research Agent or raw data
    2. Performs deep analysis (patterns, trends, correlations)
    3. Uses RAG for historical context and benchmarks
    4. Generates actionable insights and recommendations
    5. Supports multiple analysis types
    """
    ANALYSIS_TYPES = [
        "market_analysis",
        "competitive_analysis",
        "trend_analysis",
        "comparative_analysis",
        "sentiment_analysis",
        "risk_analysis",
        "opportunity_analysis"
    ]

    def __init__(
        self,
        name: str = "Analyst Agent",
        llm = None,
        retriever =  None,
        enable_statistical_analysis: bool = True,
        min_data_points:int = 3,
        config: Optional[Dict] = None
    ):
        """
        Initialize Analyst Agent
        
        Args:
            name: Agent name
            llm: Language model instance
            retriever: Hybrid Retriever for RAG
            enable_statistical_analysis: Enable statistical calculations
            min_data_points: Minimum data points required for analysis
            config: Additional configuration
        """
        #initialize base agent
        super().__init__(
            name=name,
            role= AgentRole.ANALYST,
            llm =llm,
            retriever=retriever,
            tools=[],
            config=config
        )
        self.enable_statistical_analysis = enable_statistical_analysis
        self.min_data_points = min_data_points
        
        # Analysis-specific state
        self.analysis_history: List[AnalysisResult] = []
        
        logger.info(f"✅ {self.name} initialized (Statistical analysis: {enable_statistical_analysis})")

    # ========================================================================
    # IMPLEMENT ABSTRACT METHODS FROM BaseAgent
    # ========================================================================
    def _process_task(self, task: str, context: Dict = None) -> Dict:
        """
        Core analysis processing logic
        
        Process:
        1. Parse input data
        2. Determine analysis type
        3. Retrieve relevant context from RAG
        4. Perform analysis (patterns, trends, insights)
        5. Generate recommendations
        6. Calculate confidence score
        
        Args:
            task: Analysis task description
            context: Input data and parameters
            
        Returns:
            Analysis results
        """
        logger.info(f" {self.name} - Starting analysis: '{task}'")

        #step 1 parse input data
        input_data = self._parse_input_data(task,context)
        logger.info(f" parsed input data ({len(input_data)}) items")

        #step 2 Determine analysis type
        analyst_type = self._determine_analyst_type(task, input_data)
        logger.info(f"Analyst Type {analyst_type}")

        #step 3 Retrieve context from knowledge base
        kb_context = self._get_historical_context(task, analyst_type)
        logger.info(f" Retrieved {len(kb_context)} context document")
        #step 4 identify pattern
        patterns = self._identify_patterns(input_data, kb_context)
        logger.info(f"identified {len(patterns)} pattern")
        #step 5 analyze trends
        trends = self._analyze_trend(input_data, kb_context)
        logger.info(f"Analyze {len(trends)} trends")

        #step 6 generate insight
        insights = self._generate_insights(
            task = task,
            data = input_data,
            patterns = patterns,
            trends = trends,
            context = kb_context,
            analysis_type = analyst_type
        )
        logger.info(f" Generate {len(insights)} insight")

        #step 7 generata recommendation
        recommendations = self._generate_recommendation(
            insights = insights,
            analysis_type = analyst_type,
            context = kb_context
        )
        logger.info(f"Generate {len(recommendations)} Recommendation")
        # Step 8: Calculate confidence
        confidence = self._calculate_analysis_confidence(
            input_data=input_data,
            patterns=patterns,
            context=kb_context
        )
        logger.info(f"Confidence score: {confidence:.2f}")

        # Create analysis result
        result = AnalysisResult(
            input_data=input_data,
            patterns=patterns,
            trends=trends,
            insights=insights,
            recommendations=recommendations,
            confidence_score=confidence,
            analysis_type=analyst_type,
            metadata={
                "task": task,
                "num_context_docs": len(kb_context),
                "statistical_analysis": self.enable_statistical_analysis
            }
        )

        # Store in history
        self.analysis_history.append(result)
        
        logger.info(f"✅ {self.name} - Analysis completed successfully")
        
        return result.to_dict()
    
    def _validate_input(self, task: str) -> bool:
        if not task or not task.strip():
            logger.warning(" Empty analysis task")
            return False
        if len(task.strip()) < 10 :
            logger.warning("Analysis too short")
            return False
        return True
    
    def get_capabilities(self) -> List[str]:
        """
        Return agent capabilities
        
        Returns:
            List of capabilities
        """
        capabilities = [
            "Perform deep data analysis",
            "Identify patterns and trends",
            "Generate actionable insights",
            "Comparative and competitive analysis",
            "Risk and opportunity assessment",
            "Context-aware recommendations",
            "Historical data comparison via RAG"
        ]
        
        if self.enable_statistical_analysis:
            capabilities.append("Statistical analysis and metrics")
        
        if self.retriever:
            capabilities.append("Historical context retrieval from knowledge base")
        
        return capabilities
    
    # ========================================================================
    # ANALYSIS-SPECIFIC METHODS
    # ========================================================================
    
    def _parse_input_data(self, task: str, context: Dict = None) -> Dict:

        input_data = {}

        if context:
            if "research_results" in context:
                input_data["research_results"]= context["research_results"]
            if "data" in context:
                input_data["raw_data"] = context["data"]
            if "sources" in context:
                input_data["sources"] = context["sources"]

        # If no structured data, extract from task using LLM
        if not input_data:
            logger.debug("No structured data in context, extracting from task...")

            extraction_text = load_prompt("analyst_agent", "input_data")
            extraction_prompt = ChatPromptTemplate.from_template(extraction_text)

            chain = extraction_prompt | self.llm | StrOutputParser()
            result = chain.invoke({"task":task})

            try:
                input_data = json.loads(result)
            except json.JSONDecodeError:
                logger.warning("Failed to parse extracted data as JSON")
                input_data = {"task_description": task}
        
        return input_data
            

    def _determine_analyst_type(self, task:str, data: Dict) -> str:
        """
        Determine the type of analysis needed
        
        Args:
            task: Task description
            data: Input data
            
        Returns:
            Analysis type
        """
        task_lower = task.lower()

        # Keyword-based detection
        keyword_map = {
        "market_analysis": ["market", "industry", "sector"],
        "competitive_analysis": ["compare", "versus", "vs", "competitor"],
        "trend_analysis": ["trend", "pattern", "over time", "growth"],
        "risk_analysis": ["risk", "threat", "challenge"],
        "opportunity_analysis": ["opportunity", "potential", "chance"],
        "sentiment_analysis": ["sentiment", "opinion", "perception"],
        }
        for analysis_type, keywords in keyword_map.items():
            if any(keyword in task_lower for keyword in keywords):
                return analysis_type

        
        # Default to comparative if multiple entities
        if "comparison_subjects" in data and len(data.get("comparison_subjects", [])) > 1:
            return "comparative_analysis"
        
        # Default
        return "market_analysis"
    
    def _get_historical_context(self, task: str, analysis_type:str) -> List[Dict]:
        """
        Retrieve historical context from knowledge base
        
        Args:
            task: Task description
            analysis_type: Type of analysis
            
        Returns:
            List of context documents
        """
        if not self.retriever:
            logger.warning("No retriever available for context")
            return []
        
        try:

            logger.debug(f"🔍 Retrieving historical context for {analysis_type}...")
            
            # Create context query
            context_query = f"{task} historical data trends benchmarks"
            # Retrieve from knowledge base
            docs = self.retriever.retrieve_documents_only(context_query)
            # Convert to context format
            context = []
            for doc in docs:
                context.append({
                    "content": doc.page_content,
                    "metadata": doc.metadata,
                    "relevance": doc.metadata.get("score", 0.0)
                })
            
            return context
            
        except Exception as e:
            logger.error(f"Context retrieval failed: {str(e)}")
            return []
        
    def _identify_patterns(self, data: Dict, context: List[Dict]) -> List[str]:
        """
        Identify patterns in the data
        
        Args:
            data: Input data
            context: Historical context
            
        Returns:
            List of identified patterns
        """
        logger.debug("🔍 Identifying patterns...")
        
        # Prepare data summary
        data_summary = _safe_json_dumps(data, indent=2)[:1000]
        context_summary = "\n".join([
            c["content"][:200] for c in context[:3]
        ]) if context else "No historical context"
        
        pattern_text = load_prompt("analyst_agent","pattern")
        pattern_prompt = ChatPromptTemplate.from_template(pattern_text)
        
        chain = pattern_prompt | self.llm | StrOutputParser()
        patterns_text = chain.invoke({
            "data": data_summary,
            "context": context_summary
        })
        
        # Parse patterns
        patterns = [
            p.strip() 
            for p in patterns_text.split("\n") 
            if p.strip() and len(p.strip()) > 20
        ]
        
        return patterns[:5]

    def _analyze_trend(self, data:Dict, context:List[Dict]) -> List[str]:
        """
        Analyze trends in the data
        
        Args:
            data: Input data
            context: Historical context
            
        Returns:
            List of identified trends
        """
        logger.debug("📈 Analyzing trends...")

        #prepare data summary
        data_summary = _safe_json_dumps(data, indent=2)[:1000]
        context_summary="\n".join([
            c["content"][:200] for c in  context[:3]
        ]) if  context else "No Historical Context"

        prompt_text = load_prompt("analyst_agent","trend")
        trend_prompt = ChatPromptTemplate.from_template(prompt_text)
        chain = trend_prompt | self.llm | StrOutputParser()
        trends_text = chain.invoke({
            "data": data_summary,
            "context": context_summary
        })
        # Parse trends
        trends = [
            t.strip() 
            for t in trends_text.split("\n") 
            if t.strip() and len(t.strip()) > 20
        ]
        
        return trends[:5]
    
    def _generate_insights(
        self,
        task: str,
        data: Dict,
        patterns:List[str],
        trends:List[str],
        context:List[Dict],
        analysis_type:str
    ) -> list[str]:
        """
        Generate actionable insights from analysis
        
        Args:
            task: Original task
            data: Input data
            patterns: Identified patterns
            trends: Identified trends
            context: Historical context
            analysis_type: Type of analysis
            
        Returns:
            List of insights
        """
        logger.debug("Generating insights...")

        patterns_text = "\n".join([f"- {p}" for p in patterns])
        trends_text = "\n".join([f"- {t}" for t in trends])

        insight_text = load_prompt("analyst_agent", "insight")
        insight_prompt = ChatPromptTemplate.from_template(insight_text)

        chain = insight_prompt | self.llm | StrOutputParser()
        insight_texts = chain.invoke({
            "task":task,
            "analysis_type":analysis_type,
            "patterns":patterns_text,
            "trends":trends_text
        })

        #insight parse
        insights = [
            i.strip()
            for i in insight_texts.split("\n")
            if i.strip() and len(i.strip()) > 30
        ]

        return insights[:5]
    
    def _generate_recommendation(self, insights: List[str],analysis_type:str, context:List[Dict]) -> List[str]:
        """
        Generate actionable recommendations based on insights
        
        Args:
            insights: Generated insights
            analysis_type: Type of analysis
            context: Historical context
            
        Returns:
            List of recommendations
        """
        logger.debug("🎯 Generating recommendations...")

        insights_text = "\n".join(f"- {i}" for i in insights)

        rec_text = load_prompt("analyst_agent", "recommendation")
        rec_prompt = ChatPromptTemplate.from_template(rec_text)

        chain = rec_prompt | self.llm | StrOutputParser()
        rec_texts = chain.invoke({
            "insights": insights_text,
            "analysis_type": analysis_type
        })

        # Parse recommendations
        recommendations = [
            r.strip()
            for r in rec_texts.split("\n")
            if r.strip() and len(r.strip()) > 30
        ]
        
        return recommendations[:5]
    
    def _calculate_analysis_confidence(self, input_data:Dict,patterns: List[str],context:List[Dict]) -> float:
        """
        Calculate confidence score for analysis
        
        Args:
            input_data: Input data
            patterns: Identified patterns
            context: Historical context
            
        Returns:
            Confidence score (0-1)
        """
        
        #base_confidance
        confidence = 0.5

        # More input data = higher confidence
        data_score = min(len(str(input_data)) / 1000, 0.3)
        confidence += data_score
        
        # More patterns found = higher confidence
        pattern_score = min(len(patterns) / 5 * 0.2, 0.2)
        confidence += pattern_score
        
        # Historical context available = higher confidence
        if context and len(context) > 0:
            context_score = min(len(context) / 5 * 0.2, 0.2)
            confidence += context_score
        
        return round(min(confidence, 1.0), 2)

    # ========================================================================
    # PUBLIC UTILITY METHODS
    # ========================================================================
    
    def quick_analysis(
        self,
        data: Dict,
        analysis_type: str = "market_analysis"
    ) -> Dict:
        """
        Quick analysis without full workflow
        
        Args:
            data: Input data
            analysis_type: Type of analysis
            
        Returns:
            Quick analysis results
        """
        logger.info(f"⚡ Quick {analysis_type}...")
        
        patterns = self._identify_patterns(data, [])
        trends = self._analyze_trends(data, [])
        
        return {
            "patterns": patterns,
            "trends": trends,
            "analysis_type": analysis_type
        }
    
    def get_analysis_history(self, limit: int = 10) -> List[Dict]:
        """
        Get recent analysis history
        
        Args:
            limit: Number of recent results
            
        Returns:
            List of analysis results
        """
        return [a.to_dict() for a in self.analysis_history[-limit:]]